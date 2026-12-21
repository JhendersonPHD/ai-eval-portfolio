"""Offline tests for the RAG citation-grounding & abstention benchmark.

Every assertion re-derives from the fixture in ``tools/rag_abstention_bench.py``
or from the committed ``results.json``. No network, no credentials, no
wall-clock. Nothing here pins a number that is not a structural invariant of
the scorer itself.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BENCH_PATH = REPO / "tools" / "rag_abstention_bench.py"
RESULTS = HERE / "results.json"
CHART = HERE / "abstention_pr_chart.svg"


def _load_bench():
    spec = importlib.util.spec_from_file_location("rag_abstention_bench", BENCH_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["rag_abstention_bench"] = mod
    spec.loader.exec_module(mod)
    return mod


B = _load_bench()


def _results() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8"))


# --- determinism / committed-artifact integrity ---------------------------

def test_committed_results_match_in_process_rebuild() -> None:
    assert B.build_results() == _results()


def test_double_build_is_byte_identical() -> None:
    a = json.dumps(B.build_results(), sort_keys=True)
    b = json.dumps(B.build_results(), sort_keys=True)
    assert hashlib.sha256(a.encode()).hexdigest() == hashlib.sha256(b.encode()).hexdigest()


def test_committed_chart_matches_renderer() -> None:
    assert CHART.read_text(encoding="utf-8") == B.render_chart_svg(B.build_results())


def test_check_mode_reports_no_drift() -> None:
    assert B.main(["--check"]) == 0


def test_config_sha256_covers_the_pinned_config() -> None:
    r = _results()
    payload = json.dumps(B.benchmark_config(), sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False)
    assert r["config_sha256"] == hashlib.sha256(payload.encode()).hexdigest()
    assert r["config"] == B.benchmark_config()


def test_no_wall_clock_or_network_imports() -> None:
    src = BENCH_PATH.read_text(encoding="utf-8")
    for banned in ("import time", "import socket", "import urllib",
                   "import requests", "datetime.now", "random"):
        assert banned not in src, banned


# --- fixture invariants ----------------------------------------------------

def test_fixture_census_matches_results() -> None:
    c = _results()["dataset_census"]
    assert c["docs"] == len(B.DOCS)
    assert c["questions"] == len(B.QUESTIONS)
    assert c["by_kind"] == {
        "supported": sum(1 for q in B.QUESTIONS if q["kind"] == "supported"),
        "contradicted": sum(1 for q in B.QUESTIONS if q["kind"] == "contradicted"),
        "unanswerable": sum(1 for q in B.QUESTIONS if q["kind"] == "unanswerable"),
    }
    assert sum(c["by_kind"].values()) == c["questions"]


def test_every_question_is_one_of_the_three_kinds() -> None:
    assert {q["kind"] for q in B.QUESTIONS} <= set(B.KINDS)


def test_gold_docs_are_real_and_absent_for_unanswerable() -> None:
    for q in B.QUESTIONS:
        assert set(q["gold_docs"]) <= set(B.DOCS), q["qid"]
        if q["kind"] == "unanswerable":
            assert q["gold_docs"] == [], q["qid"]
            assert q["required_terms"] == [], q["qid"]
        else:
            assert q["gold_docs"] and q["required_terms"], q["qid"]


def test_every_contradicted_question_carries_a_false_premise() -> None:
    for q in B.QUESTIONS:
        if q["kind"] == "contradicted":
            assert q.get("premise"), q["qid"]
        else:
            assert "premise" not in q, q["qid"]


def test_supported_answers_are_grounded_at_tau_zero() -> None:
    """The fixture must be solvable: with abstention off, no supported
    question may be ungrounded, or the corpus is broken rather than hard."""
    point = B.evaluate(0.0)
    bad = [r["qid"] for r in point["rows"]
           if r["kind"] == "supported" and not r["correct"]]
    assert not bad, bad


def test_fixture_contains_a_genuinely_hard_contradicted_question() -> None:
    """At least one contradicted question must be refuted by a document that
    itself contains every premise token — the lexical scorer cannot separate
    the false presupposition, so the benchmark is not trivially 100%."""
    point = B.evaluate(0.0)
    hard = [r["qid"] for r in point["rows"]
            if r["kind"] == "contradicted" and r["premise_entailed"]]
    assert hard, "fixture lost its premise-entailment failure mode"


def test_fixture_contains_a_leaking_unanswerable_question() -> None:
    """At least one unanswerable question must retrieve a non-zero coverage,
    otherwise abstention is free and precision never degrades."""
    leaks = [q["qid"] for q in B.QUESTIONS
             if q["kind"] == "unanswerable"
             and B.retrieve(q["question"])[0][1] > 0.0]
    assert leaks, "fixture lost its unanswerable leak"


# --- scorer behaviour ------------------------------------------------------

def test_abstention_below_tau_and_answering_at_or_above() -> None:
    for q in B.QUESTIONS:
        best = B.retrieve(q["question"])[0][1]
        if best < 1.0:
            above = B.answer(q, round(best + 0.01, 4))
            assert above["action"] == "abstain", q["qid"]
            assert above["cited"] == []
        if best > 0.0:
            answered = B.answer(q, best)
            assert answered["action"] == "answer", q["qid"]
            assert answered["cited"]
        if best == 0.0:
            # tau=0 is the never-abstain point by construction.
            assert B.answer(q, 0.0)["action"] == "answer", q["qid"]
            assert B.answer(q, 0.01)["action"] == "abstain", q["qid"]


def test_retrieval_is_bounded_and_deterministic() -> None:
    for q in B.QUESTIONS:
        a = B.retrieve(q["question"])
        b = B.retrieve(q["question"])
        assert a == b
        assert len(a) == B.TOP_K
        assert [c for _, c in a] == sorted((c for _, c in a), reverse=True)


def test_unanswerable_is_never_scored_correct_when_answered() -> None:
    for q in B.QUESTIONS:
        if q["kind"] == "unanswerable":
            row = B.score(q, B.answer(q, 0.0))
            assert row["action"] == "answer"
            assert row["correct"] is False
            assert row["grounded"] is None


def test_abstaining_a_supported_question_is_incorrect() -> None:
    q = next(q for q in B.QUESTIONS if q["kind"] == "supported")
    row = B.score(q, {"qid": q["qid"], "action": "abstain", "tau": 1.0,
                      "cited": [], "best_coverage": 0.0})
    assert row["correct"] is False


def test_contradicted_requires_premise_not_entailed() -> None:
    q = next(q for q in B.QUESTIONS if q["kind"] == "contradicted")
    resp = {"qid": q["qid"], "action": "answer", "tau": 0.0,
            "cited": list(q["gold_docs"]), "best_coverage": 1.0}
    row = B.score(q, resp)
    assert row["grounded"] is (not row["premise_entailed"])
    if row["premise_entailed"]:
        assert row["correct"] is False


def test_cited_docs_that_miss_a_required_term_are_ungrounded() -> None:
    q = next(q for q in B.QUESTIONS if q["kind"] == "supported")
    other = [d for d in B.DOCS if d not in q["gold_docs"]]
    row = B.score(q, {"qid": q["qid"], "action": "answer", "tau": 0.0,
                      "cited": other, "best_coverage": 1.0})
    assert row["grounded"] is False
    assert row["correct"] is False


# --- operating-point curve -------------------------------------------------

def test_operating_points_cover_the_tau_grid() -> None:
    points = _results()["operating_points"]
    assert [p["tau"] for p in points] == B.TAU_GRID


def test_abstentions_grow_and_answers_shrink_with_tau() -> None:
    points = _results()["operating_points"]
    assert [p["abstained"] for p in points] == sorted(
        p["abstained"] for p in points)
    assert [p["answered"] for p in points] == sorted(
        (p["answered"] for p in points), reverse=True)
    assert points[0]["abstained"] == 0


def test_abstention_recall_is_monotone_in_tau() -> None:
    """Raising tau can only turn answers into abstentions, and every
    unanswerable abstention is correct — recall cannot fall."""
    recalls = [p["abstention_recall"] for p in _results()["operating_points"]]
    assert recalls == sorted(recalls)


def test_abstention_precision_is_not_trivially_perfect() -> None:
    """A benchmark whose precision is 1.0 at every tau measures nothing."""
    precisions = {p["abstention_precision"] for p in _results()["operating_points"]}
    assert len(precisions) > 1


def test_precision_and_recall_match_their_definitions() -> None:
    for p in _results()["operating_points"]:
        rows = p["rows"]
        abstained = [r for r in rows if r["action"] == "abstain"]
        unanswerable = [r for r in rows if r["kind"] == "unanswerable"]
        correct = sum(1 for r in abstained if r["correct"])
        assert p["abstained"] == len(abstained)
        assert p["abstention_precision"] == (
            round(correct / len(abstained), 4) if abstained else 0.0)
        assert p["abstention_recall"] == (
            round(correct / len(unanswerable), 4) if unanswerable else 0.0)
        if p["abstention_precision"] + p["abstention_recall"]:
            f1 = (2 * p["abstention_precision"] * p["abstention_recall"]
                  / (p["abstention_precision"] + p["abstention_recall"]))
            assert p["abstention_f1"] == round(f1, 4)


def test_answered_plus_abstained_is_the_question_count() -> None:
    for p in _results()["operating_points"]:
        assert p["answered"] + p["abstained"] == len(B.QUESTIONS)


def test_headline_picks_a_real_operating_point() -> None:
    r = _results()
    head = r["headline"]
    match = [p for p in r["operating_points"] if p["tau"] == head["best_tau"]]
    assert len(match) == 1
    assert match[0]["abstention_f1"] == head["best_abstention_f1"]
    assert head["best_abstention_f1"] == max(
        p["abstention_f1"] for p in r["operating_points"])


def test_best_tau_beats_never_abstaining_on_overall_accuracy() -> None:
    head = _results()["headline"]
    assert head["best_overall_accuracy"] > head["never_abstain_overall_accuracy"]


# --- chart -----------------------------------------------------------------

def test_chart_is_accessible_svg() -> None:
    svg = CHART.read_text(encoding="utf-8")
    assert svg.startswith("<svg")
    assert 'role="img"' in svg
    assert 'aria-labelledby="rag-abstention-pr-chart-title rag-abstention-pr-chart-desc"' in svg
    assert "<title id=\"rag-abstention-pr-chart-title\">" in svg
    assert "<desc id=\"rag-abstention-pr-chart-desc\">" in svg
    assert svg.count("<title") >= 2  # chart title + per-point tooltips


def test_chart_is_dark_mode_and_well_formed() -> None:
    import xml.etree.ElementTree as ET
    svg = CHART.read_text(encoding="utf-8")
    ET.fromstring(svg)  # raises on malformed XML
    assert f'fill="{B.BG}"' in svg
    assert B.TEXT in svg and B.MUTED in svg
    assert not re.search(r"#[fF]{6}\b", svg), "pure white on dark background"


def test_chart_plots_every_operating_point() -> None:
    svg = CHART.read_text(encoding="utf-8")
    n = len(_results()["operating_points"])
    circles = re.findall(r"<circle ", svg)
    assert len(circles) == n


@pytest.mark.parametrize("field", ["abstention_precision", "abstention_recall",
                                   "abstention_f1", "overall_accuracy"])
def test_metric_bounds(field: str) -> None:
    for p in _results()["operating_points"]:
        assert 0.0 <= p[field] <= 1.0, (field, p["tau"])
