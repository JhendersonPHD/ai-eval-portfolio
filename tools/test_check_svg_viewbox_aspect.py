"""Targeted tests for tools/check_svg_viewbox_aspect.py (W218).

Every pin asserts a consumer-visible outcome: a law firing, a law staying
silent, an rc, or a census key. The live site is CLEAN on this axis (20
markers, all `0 0 10 10` over a square 6x6 box), so each law is exercised
synthetically rather than relying on the tree to supply a defect.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import check_svg_viewbox_aspect as sva  # noqa: E402


def marker(**kw: str) -> str:
    attrs = " ".join(f'{k}="{v}"' for k, v in kw.items())
    return f'<svg viewBox="0 0 100 100"><defs><marker {attrs}></marker></defs></svg>'


def kinds(recs):
    """judge_marker returns (kind, detail) tuples; scan_text/run return dicts."""
    return [r["kind"] if isinstance(r, dict) else r[0] for r in recs]


def detail(rec):
    return rec["detail"] if isinstance(rec, dict) else rec[1]


# ------------------------------------------------------- par / viewBox ---
def test_par_absent_is_none_meet() -> None:
    assert sva.parse_par(None) == (None, None, "absent")


def test_par_default_meet_when_align_only() -> None:
    assert sva.parse_par("xMidYMid") == ("xmidymid", "meet", "ok")


def test_par_none_drops_meet_or_slice() -> None:
    assert sva.parse_par("none") == ("none", None, "ok")


def test_par_noncanonical_spelling_is_censused_not_trusted() -> None:
    # The keywords parse, so the parsed value stands; the tool records the
    # non-spec spelling without building a finding on an unsettled premise.
    align, mos, status = sva.parse_par("xmidymid SLICE")
    assert (align, mos, status) == ("xmidymid", "slice", "noncanonical")
    assert sva.parse_par("xMidYMid slice")[2] == "ok"


def test_par_outside_grammar_is_unparseable() -> None:
    assert sva.parse_par("xMidYMid meet extra")[2] == "unparseable"


def test_viewbox_requires_exactly_four_numbers() -> None:
    assert sva.parse_viewbox("0 0 10 10") == (0.0, 0.0, 10.0, 10.0)
    assert sva.parse_viewbox("0 0 10") is None
    assert sva.parse_viewbox("0 0 10 10 10") is None


def test_number_rejects_percent_and_calc() -> None:
    assert sva.number_ok("6") and sva.number_ok("6px")
    assert not sva.number_ok("50%") and not sva.number_ok("calc(6*2)")


# ------------------------------------------------------------- the laws ---
def test_matching_square_marker_is_clean() -> None:
    f, a, c = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "6", "markerheight": "6"}, 1.0)
    assert (f, a, c) == ([], [], [])


def test_drift_with_absent_par_fires_e1_with_the_clip_consequence() -> None:
    f, a, _ = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "20", "markerheight": "5"}, 1.0)
    assert kinds(f) == ["E1"] and a == []
    # The clip is the whole reason a marker mismatch is worse than a root one.
    assert "overflow:hidden" in detail(f[0]) and "clips" in detail(f[0])


def test_drift_with_par_none_fires_e2_not_e1() -> None:
    f, _, _ = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "20", "markerheight": "5",
         "preserveaspectratio": "none"}, 1.0)
    assert kinds(f) == ["E2"] and "non-uniformly" in detail(f[0])


def test_drift_with_slice_is_advisory_only() -> None:
    f, a, _ = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "20", "markerheight": "5",
         "preserveaspectratio": "xMidYMid slice"}, 1.0)
    assert f == [] and kinds(a) == ["A1"]


def test_zero_box_fires_e3_and_suppresses_ratio_laws() -> None:
    # A zero viewport renders nothing at all; judging its ratio too would
    # bury the real defect under a division by zero.
    f, _, _ = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "0", "markerheight": "6"}, 1.0)
    assert kinds(f) == ["E3"] and "renders nothing" in detail(f[0])


def test_negative_box_fires_e3() -> None:
    f, _, _ = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "-6", "markerheight": "6"}, 1.0)
    assert kinds(f) == ["E3"] and "spec error" in detail(f[0])


def test_non_positive_viewbox_fires_e4_only() -> None:
    f, _, _ = sva.judge_marker(
        {"viewbox": "0 0 0 10", "markerwidth": "6", "markerheight": "6"}, 1.0)
    assert kinds(f) == ["E4"]


def test_overflow_visible_downgrades_the_clip_claim_and_advises() -> None:
    f, a, _ = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "20", "markerheight": "5",
         "overflow": "visible"}, 1.0)
    assert kinds(f) == ["E1"] and kinds(a) == ["A2"]
    assert "lifts the clip" in detail(f[0]) and "clips" not in detail(f[0])


def test_box_without_viewbox_is_a3_advisory() -> None:
    f, a, c = sva.judge_marker({"markerwidth": "6", "markerheight": "6"}, 1.0)
    assert f == [] and kinds(a) == ["A3"]
    assert "marker_viewbox_missing" in c


def test_drift_within_tolerance_is_silent() -> None:
    f, a, _ = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "6", "markerheight": "6.04"},
        1.0)
    assert (f, a) == ([], [])


def test_missing_box_is_census_only() -> None:
    # Lacuna values 3/3 apply, so there is no declared box to compare.
    f, a, c = sva.judge_marker({"viewbox": "0 0 10 10"}, 1.0)
    assert (f, a) == ([], []) and c == ["marker_box_missing"]


def test_unparsable_box_is_census_only() -> None:
    f, a, c = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "50%", "markerheight": "6"},
        1.0)
    assert (f, a) == ([], []) and c == ["marker_box_unparsable"]


def test_noncanonical_par_still_uses_the_parsed_value() -> None:
    f, a, c = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "20", "markerheight": "5",
         "preserveaspectratio": "xmidymid SLICE"}, 1.0)
    assert f == [] and kinds(a) == ["A1"]
    assert "marker_par_noncanonical" in c


def test_unparseable_par_is_judged_as_absent() -> None:
    # UAs ignore an attribute they cannot parse, so the initial meet applies
    # and the drift is the E1 finding rather than the declared slice advisory.
    f, a, c = sva.judge_marker(
        {"viewbox": "0 0 10 10", "markerwidth": "20", "markerheight": "5",
         "preserveaspectratio": "xMidYMid slice bogus"}, 1.0)
    assert kinds(f) == ["E1"] and a == []
    assert "marker_par_unparseable" in c


def test_only_markers_are_judged() -> None:
    text = ('<svg viewBox="0 0 10 10"><image width="20" height="5"/>'
            '<symbol viewBox="0 0 10 10" width="20" height="5"/></svg>')
    f, a, c = sva.scan_text(text)
    assert (f, a, c["markers"]) == ([], [], 0)


# ------------------------------------------------------------- CLI / rc ---
@pytest.fixture()
def tree(tmp_path: Path) -> Path:
    (tmp_path / "bad.svg").write_text(marker(viewBox="0 0 10 10",
                                             markerWidth="20",
                                             markerHeight="5"), encoding="utf-8")
    (tmp_path / "good.svg").write_text(marker(viewBox="0 0 10 10",
                                              markerWidth="6",
                                              markerHeight="6"), encoding="utf-8")
    return tmp_path


def test_cli_rc1_on_finding_and_counts_files(tree: Path) -> None:
    rc, payload, findings, _ = sva.run(["--root", str(tree), "--quiet"])
    assert rc == 1 and kinds(findings) == ["E1"]
    assert payload["census"]["files_scanned"] == 2
    assert payload["census"]["files_with_markers"] == 2
    assert payload["totals"]["E1"] == 1


def test_cli_clean_tree_rc0(tmp_path: Path) -> None:
    (tmp_path / "ok.svg").write_text(marker(viewBox="0 0 10 10",
                                            markerWidth="6",
                                            markerHeight="6"), encoding="utf-8")
    rc, _, findings, advs = sva.run(["--root", str(tmp_path), "--quiet"])
    assert (rc, findings, advs) == (0, [], [])


def test_strict_promotes_advisories(tmp_path: Path) -> None:
    (tmp_path / "a.svg").write_text(marker(markerWidth="6", markerHeight="6"),
                                    encoding="utf-8")
    assert sva.run(["--root", str(tmp_path), "--quiet"])[0] == 0
    assert sva.run(["--root", str(tmp_path), "--quiet", "--strict"])[0] == 1


def test_html_inline_markers_are_scanned(tmp_path: Path) -> None:
    (tmp_path / "p.html").write_text(
        "<html><body>" + marker(viewBox="0 0 10 10", markerWidth="20",
                                markerHeight="5") + "</body></html>",
        encoding="utf-8")
    _, _, findings, _ = sva.run(["--root", str(tmp_path), "--quiet"])
    assert kinds(findings) == ["E1"] and findings[0]["file"] == "p.html"


def test_line_numbers_are_reported(tmp_path: Path) -> None:
    (tmp_path / "p.svg").write_text(
        "<svg>\n<defs>\n" + marker(viewBox="0 0 10 10", markerWidth="20",
                                   markerHeight="5") + "\n</svg>",
        encoding="utf-8")
    _, _, findings, _ = sva.run(["--root", str(tmp_path), "--quiet"])
    assert findings[0]["line"] == 3


def test_sfw_path_is_refused_not_scanned(tmp_path: Path) -> None:
    (tmp_path / "erotic-chart.svg").write_text(
        marker(viewBox="0 0 10 10", markerWidth="20", markerHeight="5"),
        encoding="utf-8")
    rc, payload, findings, _ = sva.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 0 and findings == []
    assert payload["census"]["sfw_refusals"] == 1


def test_banned_tree_is_refused() -> None:
    rc, payload, _, _ = sva.run(["--root", "/home/jonathon/ZWork", "--quiet"])
    assert rc == 2 and "refused" in payload["error"]


def test_missing_root_is_rc2(tmp_path: Path) -> None:
    assert sva.run(["--root", str(tmp_path / "nope"), "--quiet"])[0] == 2


def test_json_out_deterministic_and_written_under_quiet(tree: Path) -> None:
    out = tree / "r.json"
    sva.run(["--root", str(tree), "--quiet", "--json-out", str(out)])
    first = out.read_bytes()
    sva.run(["--root", str(tree), "--quiet", "--json-out", str(out)])
    assert out.read_bytes() == first
    doc = json.loads(first)
    assert doc["schema"] == "l3-portfolio/svg-marker-aspect/v1"
    assert doc["totals"]["E1"] == 1


def test_md_out_written_under_quiet(tree: Path) -> None:
    md = tree / "r.md"
    sva.run(["--root", str(tree), "--quiet", "--md-out", str(md)])
    assert "markers=2" in md.read_text()


def test_read_only_no_writes_into_the_tree(tree: Path) -> None:
    before = sorted(p.name for p in tree.iterdir())
    sva.run(["--root", str(tree), "--quiet"])
    assert sorted(p.name for p in tree.iterdir()) == before
