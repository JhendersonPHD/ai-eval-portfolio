"""Tests for the RAG citation-faithfulness lab.

Every expected number here was hand-derived from the fixture corpus
before the analyzer was run (see README "Methodology"). The suite pins
parsing rules, the support decision (lexical ratio + numeric fidelity),
gold agreement for BOTH profiles, aggregate metrics, the confusion
matrix, band boundaries, JSON determinism, artifact writing, and the CLI.
"""

from __future__ import annotations

import json

from rag_faithfulness_lab.analyzer import (
    SUPPORT_THRESHOLD,
    _band,
    analyze_all,
    analyze_profile,
    judge_claim,
    parse_claims,
    support_ratio,
)
from rag_faithfulness_lab.cli import main
from rag_faithfulness_lab.corpus import CASES, CORPUS, PROFILES
from rag_faithfulness_lab.report import render_results_dict, write_results


# --- parsing -------------------------------------------------------------


def test_parse_claims_extracts_and_strips_citations():
    claims = parse_claims("Sea level rose 3.1 mm per year [D3.3]. A gap followed [D3.2].")
    assert len(claims) == 2
    assert claims[0].sentence == "Sea level rose 3.1 mm per year"
    assert claims[0].cites == (("D3", 3),)
    assert claims[1].cites == (("D3", 2),)


def test_support_ratio_verbatim_is_one_and_drift_fails():
    target = "The 2026 census recorded 412 active nesting pairs across the three transects."
    assert support_ratio(target, target) == 1.0
    assert support_ratio("Storm surge markers record the highest winter water level.", target) < SUPPORT_THRESHOLD


def test_numeric_drift_fails_even_with_high_lexical_overlap():
    claims = parse_claims("The 2026 census recorded 418 active nesting pairs [D2.3].")
    supported, ratio, cite = judge_claim(claims[0])
    assert supported is False  # 418 not in D2.3's numbers, despite verbatim wording
    assert ratio >= SUPPORT_THRESHOLD  # lexical overlap alone would pass
    assert cite == "D2.3"


def test_uncited_claim_is_short_circuited():
    claims = parse_claims("Recovery began immediately.")
    supported, ratio, cite = judge_claim(claims[0])
    assert (supported, ratio, cite) == (False, 0.0, None)


def test_any_valid_citation_supports_a_multi_cite_claim():
    claims = parse_claims("Tide gauge data has a gap [D3.2] [D9.9].")
    supported, _, cite = judge_claim(claims[0])
    assert supported and cite == "D3.2"


# --- gold agreement ------------------------------------------------------


def test_gold_agreement_oracle_perfect():
    data = analyze_profile("oracle")
    mismatches = [
        (c["id"], r) for c in data["per_case"] for r in c["rows"]
        if r["gold"] is not None and r["gold"] != r["predicted"]
    ]
    assert mismatches == []
    assert data["metrics"]["judge_precision"] == 1.0
    assert data["metrics"]["judge_recall"] == 1.0


def test_gold_agreement_leaky_perfect():
    data = analyze_profile("leaky")
    mismatches = [
        (c["id"], r) for c in data["per_case"] for r in c["rows"]
        if r["gold"] is not None and r["gold"] != r["predicted"]
    ]
    assert mismatches == []
    assert data["metrics"]["judge_precision"] == 1.0
    assert data["metrics"]["judge_recall"] == 1.0


# --- metrics -------------------------------------------------------------


def test_oracle_metrics_hand_derived():
    m = analyze_profile("oracle")["metrics"]
    assert m["faithfulness"] == 1.0
    assert m["citation_coverage"] == 1.0
    assert m["hallucination_rate"] == 0.0
    assert m["composite"] == 1.0
    assert m["composite_band"] == "ceiling"


def test_leaky_metrics_hand_derived():
    m = analyze_profile("leaky")["metrics"]
    assert m["faithfulness"] == round(3 / 13, 4) == 0.2308
    assert m["citation_coverage"] == round(11 / 13, 4) == 0.8462
    assert m["hallucination_rate"] == round(10 / 13, 4) == 0.7692
    assert m["composite"] == 0.4154
    assert m["composite_band"] == "weak"


def test_confusion_matrix_counts():
    oracle = analyze_profile("oracle")["confusion"]
    assert (oracle["tp"], oracle["fp"], oracle["fn"], oracle["tn"], oracle["uncited"]) == (12, 0, 0, 0, 0)
    leaky = analyze_profile("leaky")["confusion"]
    assert (leaky["tp"], leaky["fp"], leaky["fn"], leaky["tn"], leaky["uncited"]) == (3, 0, 0, 8, 2)


def test_band_boundaries():
    assert _band(0.95) == "ceiling"
    assert _band(0.80) == "strong"
    assert _band(0.60) == "developing"
    assert _band(0.40) == "weak"
    assert _band(0.39) == "breaking"


# --- corpus integrity ----------------------------------------------------


def test_every_citation_resolves_and_corpus_is_complete():
    total_sentences = sum(len(d["sentences"]) for d in CORPUS.values())
    assert total_sentences == 20
    assert len(CASES) == 8
    for case in CASES:
        for profile in PROFILES:
            claims = parse_claims(case["answers"][profile])
            gold = case["gold"][profile]
            assert len(claims) == len(gold)
            for claim in claims:
                for doc_id, number in claim.cites:
                    assert doc_id in CORPUS
                    assert 1 <= number <= len(CORPUS[doc_id]["sentences"])
# --- determinism + artifacts ---------------------------------------------


def test_results_json_is_deterministic():
    a = render_results_dict(analyze_all())["results.json"]
    b = render_results_dict(analyze_all())["results.json"]
    assert a == b


def test_write_results_artifacts_and_render_roundtrip(tmp_path):
    results = analyze_all()
    names = write_results(results, tmp_path)
    assert sorted(names) == ["confusion-matrix.svg", "report.html", "results.json"]
    for name in names:
        assert (tmp_path / name).stat().st_size > 0
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    svg = (tmp_path / "confusion-matrix.svg").read_text(encoding="utf-8")
    assert "<svg" in html and "<svg" in svg
    assert "ceiling" in html and "weak" in html
    # re-write must be byte-identical (determinism gate)
    again = write_results(results, tmp_path / "again")
    for name in again:
        assert (tmp_path / name).read_bytes() == (tmp_path / "again" / name).read_bytes()


# --- CLI -----------------------------------------------------------------


def test_cli_run_cases_case_render(tmp_path, capsys):
    assert main(["run", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "faithfulness=1.0000" in out and "faithfulness=0.2308" in out
    assert (tmp_path / "results.json").exists()

    assert main(["cases"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 8

    assert main(["case", "c1-nest-count"]) == 0
    out = capsys.readouterr().out
    assert "SUPPORTED" in out and "UNSUPPORTED" in out  # oracle vs leaky verdicts

    assert main(["render", "--results", str(tmp_path / "results.json"), "--out", str(tmp_path / "re")]) == 0
    for name in ("report.html", "confusion-matrix.svg"):
        assert (tmp_path / name).read_bytes() == (tmp_path / "re" / name).read_bytes()

    assert main(["case", "nope"]) == 1
