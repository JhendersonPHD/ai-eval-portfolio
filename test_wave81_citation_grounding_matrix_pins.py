"""Wave 81 pins — tools/citation_grounding_matrix.py.

Targeted coverage for the RAG citation-grounding matrix widget: the cell
taxonomy (supported / unsupported / missing), citation de-duplication, the
precision and recall denominators, the undefined-precision and zero-recall
edge laws, the F1 guard, claim-status precedence, pooled-vs-macro separation,
corpus validation defects, the SVG accessibility and shape/pattern encoding
laws, the HTML offline self-containment law (zero external resources, zero
script), deterministic bytes, tmp_path roundtrip and the CLI contract.
"""
import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "citation_grounding_matrix.py"


def _load():
    spec = importlib.util.spec_from_file_location("citation_grounding_matrix",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CGM = _load()
SUMMARY = CGM.build_summary()
SVG = CGM.render_svg(SUMMARY)
PAGE = CGM.render_html(SUMMARY, SVG)
CLAIM = {r["id"]: r for r in SUMMARY["claims"]}
ANSWER = {a["id"]: a for a in SUMMARY["answers"]}


# ------------------------------------------------------------------ corpus


def test_corpus_validates_and_is_deterministic():
    assert CGM.validate_corpus(CGM.SYNTHETIC_ANSWERS) is CGM.SYNTHETIC_ANSWERS
    assert CGM.build_summary() == SUMMARY
    assert SUMMARY["census"]["answers"] == 4
    assert SUMMARY["census"]["claims"] == 16
    assert SUMMARY["census"]["passages"] == 6
    assert SUMMARY["passages"] == ["P1", "P2", "P3", "P4", "P5", "P6"]


def test_validate_corpus_rejects_every_defect():
    good = [{"id": "A", "title": "t",
             "claims": [{"id": "c", "text": "x", "gold": ["P1"],
                         "cited": ["P1"]}]}]
    assert CGM.validate_corpus(good) == good
    with pytest.raises(ValueError, match="non-empty list of answers"):
        CGM.validate_corpus([])
    with pytest.raises(ValueError, match=r"answers\[0\] must be an object"):
        CGM.validate_corpus(["nope"])
    with pytest.raises(ValueError, match="missing required key 'claims'"):
        CGM.validate_corpus([{"id": "A", "title": "t"}])
    with pytest.raises(ValueError, match="must be a non-empty string"):
        CGM.validate_corpus([{"id": "", "title": "t", "claims": []}])
    with pytest.raises(ValueError, match="duplicate answer id"):
        CGM.validate_corpus([good[0], dict(good[0])])
    with pytest.raises(ValueError, match="claims must be a non-empty list"):
        CGM.validate_corpus([{"id": "A", "title": "t", "claims": []}])
    with pytest.raises(ValueError, match=r"claims\[0\] must be an object"):
        CGM.validate_corpus([{"id": "A", "title": "t", "claims": [1]}])
    with pytest.raises(ValueError, match="missing required key 'cited'"):
        CGM.validate_corpus([{"id": "A", "title": "t", "claims": [
            {"id": "c", "text": "x", "gold": ["P1"]}]}])
    with pytest.raises(ValueError, match="duplicate claim id"):
        CGM.validate_corpus([{"id": "A", "title": "t", "claims": [
            {"id": "c", "text": "x", "gold": [], "cited": []},
            {"id": "c", "text": "y", "gold": [], "cited": []}]}])
    with pytest.raises(ValueError, match="text must be a non-empty string"):
        CGM.validate_corpus([{"id": "A", "title": "t", "claims": [
            {"id": "c", "text": "", "gold": [], "cited": []}]}])
    with pytest.raises(ValueError, match="'gold' must be a list"):
        CGM.validate_corpus([{"id": "A", "title": "t", "claims": [
            {"id": "c", "text": "x", "gold": "P1", "cited": []}]}])
    with pytest.raises(ValueError, match="entries must be strings"):
        CGM.validate_corpus([{"id": "A", "title": "t", "claims": [
            {"id": "c", "text": "x", "gold": [1], "cited": []}]}])
    with pytest.raises(ValueError, match="unknown passage 'P9'"):
        CGM.validate_corpus([{"id": "A", "title": "t", "claims": [
            {"id": "c", "text": "x", "gold": ["P9"], "cited": []}]}])


def test_dedupe_is_order_preserving():
    assert CGM.dedupe(["P2", "P2"]) == ["P2"]
    assert CGM.dedupe(["P3", "P1", "P3"]) == ["P3", "P1"]
    assert CGM.dedupe([]) == []


# ------------------------------------------------------------------- maths


def test_cell_taxonomy_and_global_passage_order():
    cells = CGM.claim_cells(["P3", "P1"], ["P1", "P4"])
    assert cells == [
        {"passage": "P1", "kind": "supported"},
        {"passage": "P3", "kind": "missing"},
        {"passage": "P4", "kind": "unsupported"},
    ]
    assert CGM.claim_cells([], []) == []


def test_claim_status_precedence():
    assert CGM.claim_status(CGM.claim_cells(["P1"], ["P1"])) == "supported"
    assert CGM.claim_status(CGM.claim_cells(["P1"], [])) == "missing"
    assert CGM.claim_status(CGM.claim_cells([], ["P1"])) == "unsupported"
    assert CGM.claim_status(CGM.claim_cells(["P1"], ["P2"])) == "mixed"
    assert CGM.claim_status(CGM.claim_cells(["P1", "P2"], ["P1", "P3"])) \
        == "mixed"
    # no gold AND no citation -> zero cells -> ungrounded, NEVER supported
    assert CGM.claim_cells([], []) == []
    assert CGM.claim_status([]) == "ungrounded"


def test_ungrounded_claim_does_not_inflate_supported_rate():
    corpus = [{"id": "A", "title": "t", "claims": [
        {"id": "c1", "text": "x", "gold": ["P1"], "cited": ["P1"]},
        {"id": "c2", "text": "y", "gold": [], "cited": []}]}]
    s = CGM.build_summary(corpus)
    by_id = {r["id"]: r for r in s["claims"]}
    assert by_id["c2"]["status"] == "ungrounded"
    assert by_id["c2"]["cells"] == []
    assert by_id["c2"]["precision"] is None and by_id["c2"]["recall"] is None
    assert by_id["c2"]["f1"] is None
    assert by_id["c2"]["fabricated"] is True and by_id["c2"]["uncited"] is True
    assert s["status_counts"]["ungrounded"] == 1
    assert s["status_counts"]["supported"] == 1
    assert s["fully_supported_rate"] == pytest.approx(0.5)


def test_hand_checkable_claims():
    c1 = CLAIM["c1"]
    assert c1["status"] == "supported"
    assert c1["precision"] == 1.0 and c1["recall"] == 1.0 and c1["f1"] == 1.0

    c2 = CLAIM["c2"]                       # gold P1,P2; cited P1
    assert c2["status"] == "missing"
    assert c2["counts"] == {"supported": 1, "unsupported": 0, "missing": 1}
    assert c2["precision"] == 1.0
    assert c2["recall"] == pytest.approx(0.5)
    assert c2["f1"] == pytest.approx(2 / 3)

    c3 = CLAIM["c3"]                       # gold P2; cited P2,P3
    assert c3["status"] == "unsupported"
    assert c3["precision"] == pytest.approx(0.5)
    assert c3["recall"] == 1.0

    c16 = CLAIM["c16"]                     # gold and cited P1,P2,P3
    assert c16["counts"]["supported"] == 3
    assert c16["emitted_citations"] == 3 and c16["gold_passages"] == 3
    assert c16["f1"] == 1.0


def test_repeated_citation_counts_once():
    c11 = CLAIM["c11"]                     # cited ["P2", "P2"]
    assert c11["cited"] == ["P2"]
    assert c11["emitted_citations"] == 1
    assert c11["counts"] == {"supported": 1, "unsupported": 0, "missing": 0}
    assert c11["precision"] == 1.0 and c11["recall"] == 1.0


def test_fabricated_claim_law():
    c8 = CLAIM["c8"]                       # gold [] ; cited ["P6"]
    assert c8["fabricated"] is True
    assert c8["gold_passages"] == 0
    assert c8["counts"] == {"supported": 0, "unsupported": 1, "missing": 0}
    assert c8["precision"] == 0.0          # defined: every citation is spurious
    assert c8["recall"] is None            # undefined: no gold denominator
    assert c8["f1"] is None
    assert SUMMARY["fabricated_claims"] == 1


def test_uncited_claim_law():
    for cid in ("c9", "c15"):
        rec = CLAIM[cid]
        assert rec["uncited"] is True
        assert rec["emitted_citations"] == 0
        assert rec["precision"] is None    # undefined, NOT 0.0
        assert rec["recall"] == 0.0        # gold exists and was missed
        assert rec["f1"] is None
    assert SUMMARY["uncited_claim_rate"] == pytest.approx(2 / 16)


def test_mixed_claim_zero_f1_is_none():
    c7 = CLAIM["c7"]                       # gold P5; cited P6
    assert c7["status"] == "mixed"
    assert c7["precision"] == 0.0 and c7["recall"] == 0.0
    assert c7["f1"] is None                # P + R == 0 guard


def test_f1_guard():
    assert CGM.f1(1.0, 1.0) == 1.0
    assert CGM.f1(0.5, 1.0) == pytest.approx(2 / 3)
    assert CGM.f1(0.0, 0.0) is None
    assert CGM.f1(None, 0.5) is None
    assert CGM.f1(0.5, None) is None


def test_pooled_rates_and_census_conservation():
    p = SUMMARY["pooled"]
    assert (p["supported"], p["unsupported"], p["missing"]) == (16, 4, 4)
    assert p["emitted"] == 20 and p["gold"] == 20
    assert p["precision"] == pytest.approx(16 / 20)
    assert p["recall"] == pytest.approx(16 / 20)
    assert p["f1"] == pytest.approx(0.8)
    c = SUMMARY["census"]
    assert c["cells"] == 24 == 16 + 4 + 4
    assert c["supported"] + c["unsupported"] == p["emitted"]
    assert c["supported"] + c["missing"] == p["gold"]
    # conservation: per-claim cells sum to the corpus totals
    for kind in CGM.CELL_KINDS:
        assert sum(r["counts"][kind] for r in SUMMARY["claims"]) == c[kind]
    # and per-answer rows sum to the same totals
    for kind in CGM.CELL_KINDS:
        assert sum(a[kind] for a in SUMMARY["answers"]) == c[kind]


def test_pooled_and_macro_are_separate_laws():
    m = SUMMARY["macro"]
    assert m["precision"] == pytest.approx((0.8 + 0.6 + 1.0 + 5 / 6) / 4)
    assert m["recall"] == pytest.approx((0.8 + 0.75 + 0.8 + 5 / 6) / 4)
    assert abs(m["precision"] - SUMMARY["pooled"]["precision"]) > 0.005
    assert abs(m["recall"] - SUMMARY["pooled"]["recall"]) > 0.001


def test_per_answer_rows_hand_checkable():
    a1, a2, a3, a4 = (ANSWER[k] for k in ("A1", "A2", "A3", "A4"))
    assert (a1["supported"], a1["unsupported"], a1["missing"]) == (4, 1, 1)
    assert a1["precision"] == pytest.approx(0.8)
    assert a1["recall"] == pytest.approx(0.8)
    assert (a2["supported"], a2["unsupported"], a2["missing"]) == (3, 2, 1)
    assert a2["precision"] == pytest.approx(0.6)
    assert a2["recall"] == pytest.approx(0.75)
    assert a2["f1"] == pytest.approx(2 * 0.6 * 0.75 / 1.35)
    assert (a3["supported"], a3["unsupported"], a3["missing"]) == (4, 0, 1)
    assert a3["precision"] == 1.0 and a3["recall"] == pytest.approx(0.8)
    assert (a4["supported"], a4["unsupported"], a4["missing"]) == (5, 1, 1)
    assert a4["precision"] == pytest.approx(5 / 6)
    assert all(a["claims"] == 4 for a in SUMMARY["answers"])


def test_status_and_rate_summary_laws():
    assert SUMMARY["status_counts"] == {"supported": 9, "mixed": 1,
                                        "unsupported": 3, "missing": 3,
                                        "ungrounded": 0}
    assert sum(SUMMARY["status_counts"].values()) == SUMMARY["census"]["claims"]
    assert SUMMARY["fully_supported_rate"] == pytest.approx(9 / 16)
    assert SUMMARY["unsupported_claim_rate"] == pytest.approx(4 / 16)
    # unsupported_claim_rate counts CLAIMS carrying >= 1 spurious citation
    assert sum(1 for r in SUMMARY["claims"]
               if r["counts"]["unsupported"]) == 4


def test_envelope_schema_and_determinism():
    assert SUMMARY["schema"] == CGM.SCHEMA
    assert set(SUMMARY) >= {
        "schema", "source", "passages", "census", "pooled", "macro",
        "status_counts", "unsupported_claim_rate", "uncited_claim_rate",
        "fully_supported_rate", "fabricated_claims", "answers", "claims",
        "laws"}
    assert SUMMARY["source"] == "synthetic"
    assert len(SUMMARY["laws"]) == 8
    a = json.dumps(CGM.build_summary(), indent=2, sort_keys=True,
                   ensure_ascii=False)
    b = json.dumps(CGM.build_summary(), indent=2, sort_keys=True,
                   ensure_ascii=False)
    assert a == b                          # no clock, no RNG


# --------------------------------------------------------------------- SVG


def test_svg_accessibility_laws():
    assert 'role="img"' in SVG
    assert 'aria-labelledby="cgm-title cgm-desc"' in SVG
    assert '<title id="cgm-title">' in SVG
    assert '<desc id="cgm-desc">' in SVG
    desc = SVG.split('<desc id="cgm-desc">')[1].split("</desc>")[0]
    assert "16 claims" in desc and "4 answers" in desc
    assert "6 passages" in desc
    assert "16 supported cells, 4 unsupported cells, 4 missing cells" in desc
    assert "precision 80.0%" in desc and "recall 80.0%" in desc
    assert "mixed 1" in desc and "supported 9" in desc


def test_svg_shape_and_pattern_encoding_not_colour_alone():
    # 16 supported (filled circle) + 4 missing (hollow dashed circle)
    assert SVG.count("<circle ") == 16 + 4 + 2          # + 2 legend samples
    assert SVG.count('r="8" fill="none"') == 4 + 1      # missing + legend
    assert SVG.count('stroke-dasharray="3 2"') == 4 + 1
    # 4 unsupported (filled square) + 1 legend swatch
    assert SVG.count('width="16" height="16"') == 4 + 1
    assert SVG.count("<title>") == 24                   # one per cell
    for word in ("supported", "unsupported", "missing"):
        assert f">{word}</text>" in SVG
    for p in CGM.PASSAGES:
        assert f">{p}</text>" in SVG
    for rec in SUMMARY["claims"]:
        assert f">{rec['answer']}·{rec['id']}</text>" in SVG
        assert f">{rec['status']}</text>" in SVG
    assert CGM.render_svg(CGM.build_summary()) == SVG   # deterministic


def test_svg_metrics_block_is_text():
    assert "claims = 16" in SVG
    assert "answers = 4" in SVG
    assert "supported = 16" in SVG
    assert "unsupported = 4" in SVG
    assert "missing = 4" in SVG
    assert "precision = 80.0%" in SVG
    assert "recall = 80.0%" in SVG
    assert "macro P = 80.8%" in SVG
    assert "macro R = 79.6%" in SVG
    assert "source: synthetic" in SVG
    assert CGM.SCHEMA in SVG


def test_svg_tooltips_name_claim_passage_and_kind():
    assert "A1·c1 x P1: supported" in SVG
    assert "A2·c7 x P5: missing" in SVG
    assert "A2·c7 x P6: unsupported" in SVG
    assert "A2·c8 x P6: unsupported" in SVG


# -------------------------------------------------------------------- HTML


def test_html_is_offline_self_contained():
    assert PAGE.startswith("<!doctype html>")
    assert '<html lang="en">' in PAGE
    assert '<meta charset="utf-8">' in PAGE
    assert 'name="viewport"' in PAGE
    assert 'name="description"' in PAGE
    # the ONLY absolute URL is the SVG namespace declaration
    urls = {u for u in PAGE.split('"') if u.startswith(("http://", "https://"))}
    assert urls == {"http://www.w3.org/2000/svg"}
    assert "<script" not in PAGE
    assert "src=" not in PAGE
    assert "<link" not in PAGE
    assert "@import" not in PAGE
    assert "url(" not in PAGE
    assert SVG.strip() in PAGE                 # the chart is inlined verbatim


def test_html_tables_are_the_text_alternative():
    blocks = re.findall(r"<tbody>(.*?)</tbody>", PAGE, re.S)
    assert len(blocks) == 2
    assert blocks[0].count("<tr>") == 16
    assert blocks[1].count("<tr>") == 4
    assert "A1" in blocks[1] and "A4" in blocks[1]
    assert "Retrieval depth" in blocks[1]
    for header in ("Gold", "Cited", "Cells", "Status"):
        assert f"<th>{header}</th>" in PAGE
    for rec in SUMMARY["claims"]:
        assert rec["text"] in PAGE
    assert "n/a" in PAGE                       # the undefined-rate cells
    assert CGM.render_html(SUMMARY, SVG) == PAGE   # deterministic


def test_html_readouts_and_disclosures():
    assert "Pooled precision" in PAGE and "80.0%" in PAGE
    assert "Macro precision" in PAGE and "80.8%" in PAGE
    assert "Unsupported-claim rate" in PAGE and "25.0%" in PAGE
    assert "Uncited-claim rate" in PAGE and "12.5%" in PAGE
    assert "Fully supported" in PAGE and "56.2%" in PAGE
    assert PAGE.count("<li>") == 8 + 4         # 8 laws + 4 non-claims
    assert "What this does NOT claim" in PAGE
    assert "arithmetic-supported-over-emitted" in PAGE
    assert "necessity-leave-one-citation-out" in PAGE
    assert "2305.14627" in PAGE and "kappa 0.698" in PAGE
    assert "citation_grounding_matrix.py" in PAGE


# -------------------------------------------------------------- artifacts


def test_write_artifacts_roundtrip(tmp_path):
    paths = CGM.write_artifacts(tmp_path / "run", SUMMARY, SVG, PAGE)
    assert paths["json"].exists() and paths["svg"].exists()
    assert paths["html"].exists()
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert payload["schema"] == CGM.SCHEMA
    assert paths["svg"].read_text(encoding="utf-8") == SVG
    assert paths["html"].read_text(encoding="utf-8") == PAGE
    again = CGM.write_artifacts(tmp_path / "run", SUMMARY, SVG, PAGE)
    for key in ("json", "svg", "html"):
        assert again[key].read_bytes() == paths[key].read_bytes()


def test_main_cli_contract(tmp_path, capsys):
    out = tmp_path / "cli"
    rc = CGM.main(["--out-dir", str(out)])
    assert rc == 2                                   # pooled F1 0.8 < 0.85
    assert (out / "citation_grounding_matrix.svg").exists()
    assert (out / "citation_grounding_summary.json").exists()
    assert (out / "index.html").exists()
    line = capsys.readouterr().out
    assert "CITATION-GROUNDING: claims=16 answers=4 passages=6" in line
    assert "supported=16 unsupported=4 missing=4" in line
    assert "pooled P 80.0% R 80.0% F1 80.0%" in line

    rc = CGM.main(["--out-dir", str(out), "--min-f1", "0.5"])
    assert rc == 0
    capsys.readouterr()

    rc = CGM.main(["--out-dir", str(out), "--json", "--min-f1", "0.5"])
    assert rc == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["schema"] == CGM.SCHEMA
    assert printed["pooled"]["precision"] == pytest.approx(0.8)

    # rc 1 with the defect named on stderr when the corpus is unusable
    monkey = [{"id": "A", "title": "t",
               "claims": [{"id": "c", "text": "x", "gold": ["P9"],
                           "cited": []}]}]
    original = CGM.SYNTHETIC_ANSWERS
    CGM.SYNTHETIC_ANSWERS = monkey
    try:
        rc = CGM.main(["--out-dir", str(out)])
    finally:
        CGM.SYNTHETIC_ANSWERS = original
    assert rc == 1
    assert "unknown passage 'P9'" in capsys.readouterr().err
    assert CGM.RUN_DIR == REPO / "runs" / "citation-grounding-matrix"
