#!/usr/bin/env python3
"""Targeted pins for latency_accuracy_ci_frontier_html.py (wave 113).

Every test asserts a CONSUMER-VISIBLE law: the interval arithmetic, the
significant-vs-nominal dominance distinction, the three-class partition, the
se=0 equivalence with the wave-94 point-estimate frontier, the no-clipping
geometry, the render order / polyline conditions, the input CSV law, the
determinism guarantee, and the CLI exit codes. No test pins source text,
wiring, or incidental defaults.
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent / "latency_accuracy_ci_frontier_html.py"
_spec = importlib.util.spec_from_file_location("lcf_tool", TOOL)
lcf = importlib.util.module_from_spec(_spec)
sys.modules["lcf_tool"] = lcf
_spec.loader.exec_module(lcf)


def write_csv(tmp_path: Path, rows, header=None, name="d.csv") -> Path:
    header = header or ["model", "latency_ms", "accuracy_pct", "accuracy_se"]
    body = [",".join(str(h) for h in header)]
    for r in rows:
        body.append(",".join(str(c) for c in r))
    p = tmp_path / name
    p.write_text("\n".join(body) + "\n", encoding="utf-8")
    return p


def rows_of(*triples):
    """[(model, latency, acc, se)] -> row dicts."""
    return [{"model": m, "latency_ms": float(la),
             "accuracy_pct": float(a), "accuracy_se": float(s)}
            for m, la, a, s in triples]


# ------------------------------------------------------------- interval law
def test_interval_is_pm_1_96_se_unclamped():
    lo, hi = lcf.interval({"accuracy_pct": 50.0, "accuracy_se": 2.0})
    assert lo == pytest.approx(50.0 - 3.92)
    assert hi == pytest.approx(50.0 + 3.92)


def test_interval_is_not_clamped_at_the_bounds():
    """Clamping would make the dominance test asymmetric and order-dependent,
    so a wide interval past 100 % is kept as arithmetic."""
    lo, hi = lcf.interval({"accuracy_pct": 99.0, "accuracy_se": 2.0})
    assert hi == pytest.approx(102.92)
    lo2, hi2 = lcf.interval({"accuracy_pct": 0.5, "accuracy_se": 1.0})
    assert lo2 == pytest.approx(0.5 - 1.96)


def test_zero_se_gives_a_degenerate_interval():
    lo, hi = lcf.interval({"accuracy_pct": 77.0, "accuracy_se": 0.0})
    assert lo == hi == 77.0


# ------------------------------------------------- significant dominance law
def test_significant_dominance_needs_non_overlapping_intervals():
    a = {"model": "a", "latency_ms": 100.0, "accuracy_pct": 80.0,
         "accuracy_se": 1.0}
    a["ci_low"], a["ci_high"] = lcf.interval(a)
    b = {"model": "b", "latency_ms": 100.0, "accuracy_pct": 86.0,
         "accuracy_se": 1.0}
    b["ci_low"], b["ci_high"] = lcf.interval(b)
    # b.ci_low 84.04 < a.ci_high 81.96? No: 84.04 >= 81.96 -> significant.
    assert lcf.significantly_dominates(b, a) is True
    # Overlapping intervals: NOT significant even though the point gap is 6.
    a2 = dict(a, accuracy_pct=80.0, accuracy_se=4.0)
    a2["ci_low"], a2["ci_high"] = lcf.interval(a2)
    b2 = dict(b, accuracy_pct=84.0, accuracy_se=4.0)
    b2["ci_low"], b2["ci_high"] = lcf.interval(b2)
    assert lcf.nominally_dominates(b2, a2) is True
    assert lcf.significantly_dominates(b2, a2) is False


def test_slower_model_never_dominates_faster_one():
    b = {"model": "b", "latency_ms": 900.0, "accuracy_pct": 99.0,
         "accuracy_se": 0.0}
    a = {"model": "a", "latency_ms": 100.0, "accuracy_pct": 1.0,
         "accuracy_se": 0.0}
    for r in (a, b):
        r["ci_low"], r["ci_high"] = lcf.interval(r)
    assert lcf.significantly_dominates(b, a) is False
    assert lcf.nominally_dominates(b, a) is False


def test_identical_points_do_not_dominate_each_other():
    """Both must survive on the frontier (no strict clause satisfied)."""
    pts = lcf.classify(rows_of(("x", 100, 80.0, 0.0), ("y", 100, 80.0, 0.0)))
    assert {p["model"] for p in pts if p["class"] == "frontier"} == {"x", "y"}


def test_a_point_never_dominates_itself():
    p = {"model": "p", "latency_ms": 10.0, "accuracy_pct": 50.0,
         "accuracy_se": 0.0}
    p["ci_low"], p["ci_high"] = lcf.interval(p)
    assert lcf.significantly_dominates(p, p) is False
    assert lcf.nominally_dominates(p, p) is False


# ----------------------------------------------------- classification law
def test_classes_partition_the_census_and_exclude_frontier_from_dominated():
    pts = lcf.classify(rows_of(
        ("fast", 100, 60.0, 0.5), ("mid", 400, 85.0, 0.4),
        ("slow", 900, 84.0, 0.4), ("junk", 3000, 20.0, 0.5)))
    assert {p["model"] for p in pts} == {"fast", "mid", "slow", "junk"}
    for p in pts:
        assert p["class"] in lcf.CLASSES
    by = {p["model"]: p for p in pts}
    assert by["junk"]["class"] == "dominated"
    assert by["junk"]["significant_dominators"]


def test_significant_dominance_implies_nominal_dominance():
    """The invariant that makes the three classes a partition."""
    pts = lcf.classify(rows_of(
        ("a", 100, 70.0, 1.0), ("b", 200, 90.0, 1.0),
        ("c", 300, 80.0, 0.2), ("d", 50, 40.0, 3.0),
        ("e", 800, 85.0, 0.0)))
    for p in pts:
        assert set(p["significant_dominators"]) <= set(p["nominal_dominators"])


def test_undecided_class_is_reachable_only_through_interval_overlap():
    pts = lcf.classify(rows_of(
        ("a", 500, 80.0, 2.0), ("b", 100, 82.0, 2.0)))
    by = {p["model"]: p for p in pts}
    # b is faster AND more accurate -> nominally dominates a; but CIs overlap.
    assert by["a"]["nominal_dominators"] == ["b"]
    assert by["a"]["significant_dominators"] == []
    assert by["a"]["class"] == "undecided"


def test_zero_se_reduces_exactly_to_the_point_estimate_frontier():
    """The generalisation proof: with every se = 0 this tool IS wave 94's law."""
    rows = rows_of(
        ("p", 100, 70.0, 0.0), ("q", 200, 75.0, 0.0), ("r", 300, 72.0, 0.0),
        ("s", 400, 90.0, 0.0), ("t", 50, 60.0, 0.0), ("u", 100, 70.0, 0.0))
    pts = lcf.classify(rows)
    assert {p["model"] for p in pts if p["class"] == "frontier"} == \
        lcf.classic_frontier(rows)
    assert not [p for p in pts if p["class"] == "undecided"]


def test_dominated_dominators_lists_are_sorted_model_names():
    pts = lcf.classify(rows_of(
        ("z", 10, 95.0, 0.0), ("a", 20, 95.0, 0.0), ("m", 30, 10.0, 0.0)))
    m = next(p for p in pts if p["model"] == "m")
    assert m["significant_dominators"] == ["a", "z"]


# ------------------------------------------------------------ geometry law
def test_y_span_covers_interval_extremes_not_just_point_estimates():
    pts = lcf.classify(rows_of(("a", 100, 50.0, 4.0)))
    g = lcf.geometry(pts, 800, 500)
    assert g["ymin"] <= pts[0]["ci_low"]
    assert g["ymax"] >= pts[0]["ci_high"]


def test_no_whisker_is_clipped_by_the_plot_box():
    pts = lcf.classify(rows_of(
        ("a", 100, 20.0, 3.0), ("b", 300, 90.0, 2.5), ("c", 200, 55.0, 1.0)))
    g = lcf.geometry(pts, 800, 500)
    for p in pts:
        for v in (p["ci_low"], p["ci_high"]):
            y = g["cy"](v)
            assert lcf.MT <= y <= lcf.MT + g["plot_h"]


def test_x_span_covers_the_point_estimates():
    pts = lcf.classify(rows_of(("a", 10.0, 50.0, 0.0), ("b", 90.0, 60.0, 0.0)))
    g = lcf.geometry(pts, 800, 500)
    assert g["xmin"] <= 10.0 and g["xmax"] >= 90.0


def test_x_axis_never_ticks_below_zero():
    """latency_ms >= 0 is an input law, so a negative x tick would assert a
    value the CSV cannot contain. 5 % of a small span would otherwise go
    negative (found live in Chromium: the first tick read -4)."""
    for tri in ((("a", 120, 80.0, 0.0), ("b", 2600, 90.0, 0.0)),
                (("a", 1, 50.0, 0.0), ("b", 3, 60.0, 0.0)),
                (("a", 0, 50.0, 0.0), ("b", 0, 60.0, 0.0))):
        pts = lcf.classify(rows_of(*tri))
        g = lcf.geometry(pts, 800, 500)
        assert g["xmin"] >= 0.0, tri
        svg = lcf.render(pts, "T", 800, 500)
        for v in re.findall(r'<text class="lcf-tick"[^>]*>([^<]*)</text>',
                            svg)[:5]:          # the 5 x ticks come first
            assert not v.startswith("-"), (v, tri)


def test_caption_is_styled_inside_the_figure_not_left_to_the_host_page():
    """The <figcaption> sits OUTSIDE the <svg>, so the svg's own <style> never
    reached it and it rendered black-on-dark (found live in Chromium)."""
    svg = _render(("a", 100, 50.0, 1.0))
    assert '<figcaption class="lcf-cap">' in svg
    assert ".lcf-cap{" in svg and ".lcf-wrap{" in svg
    cap_style = re.search(r"\.lcf-cap\{([^}]*)\}", svg).group(1)
    assert "color:" in cap_style


def test_wrapper_paints_its_own_background():
    svg = _render(("a", 100, 50.0, 1.0))
    wrap = re.search(r"\.lcf-wrap\{([^}]*)\}", svg).group(1)
    assert f"background:{lcf.C_BG}" in wrap


def test_palette_pin_covers_the_caption_ink():
    """The contrast pin must include the caption pair, or the defect above
    passes the suite while being unreadable."""
    assert (lcf.C_LABEL, lcf.C_BG) in lcf.TEXT_PAIRS


def test_degenerate_span_pads_to_plus_minus_0_55():
    lo, hi = lcf._padded(5.0, 5.0)
    assert lo == pytest.approx(5.0 - 0.55)
    assert hi == pytest.approx(5.0 + 0.55)


def test_five_percent_padding_on_a_real_span():
    lo, hi = lcf._padded(0.0, 100.0)
    assert lo == pytest.approx(-5.0)
    assert hi == pytest.approx(105.0)


def test_geometry_of_an_empty_census_is_finite():
    g = lcf.geometry([], 800, 500)
    assert math.isfinite(g["xmin"]) and g["xmax"] > g["xmin"]
    assert math.isfinite(g["ymin"]) and g["ymax"] > g["ymin"]


# -------------------------------------------------------------- render law
def _render(*triples, title="T", width=800, height=500):
    return lcf.render(lcf.classify(rows_of(*triples)), title, width, height)


def test_error_bar_present_exactly_when_se_positive():
    svg = _render(("a", 100, 50.0, 0.0), ("b", 200, 60.0, 1.0))
    els = re.findall(r'class="lcf-eb-[a-z]+"', svg)
    assert len(els) == 3            # stem + 2 caps for b; none for a
    assert all("frontier" in e for e in els)


def test_dominated_renders_before_undecided_before_frontier():
    svg = _render(("dom", 3000, 10.0, 0.0), ("und", 500, 58.0, 3.0),
                  ("fr", 100, 60.0, 0.0))
    order = [m for m in re.findall(r'class="lcf-pt-(frontier|undecided|dominated)"', svg)]
    assert order == ["dominated", "undecided", "frontier"]


def test_polyline_absent_with_a_single_frontier_point():
    svg = _render(("a", 100, 50.0, 0.0), ("b", 900, 40.0, 0.0))
    assert "lcf-line" in svg            # the STYLE rule always exists
    assert "<polyline" not in svg       # but no polyline element


def test_polyline_present_and_x_ascending_with_two_frontier_points():
    svg = _render(("b", 300, 80.0, 0.0), ("a", 100, 60.0, 0.0),
                  ("c", 5000, 10.0, 0.0))
    pts = re.search(r'<polyline class="lcf-line" points="([^"]+)"', svg).group(1)
    xs = [float(pair.split(",")[0]) for pair in pts.split()]
    assert xs == sorted(xs)
    assert len(xs) == 2


def test_every_point_carries_a_title_with_its_class():
    svg = _render(("m1", 100, 50.0, 1.0), ("m2", 200, 60.0, 0.0))
    titles = re.findall(r"<title>([^<]*)</title>", svg)
    assert any("m1" in t and "frontier" in t for t in titles)
    assert any("m2" in t and "frontier" in t for t in titles)


def test_every_point_title_states_the_confidence_interval():
    svg = _render(("m1", 100, 50.0, 1.0))
    assert "95% CI" in svg


def test_opaque_background_rect_present():
    svg = _render(("a", 100, 50.0, 0.0))
    assert '<rect class="lcf-bg"' in svg


def test_snippet_has_zero_external_references():
    svg = _render(("a", 100, 50.0, 1.0))
    for bad in ("<link", "src=", "@import", "<script", "http://", "https://",
                "xmlns"):
        assert bad not in svg, f"external reference {bad!r} leaked"


def test_class_prefix_is_lcf_everywhere():
    svg = _render(("a", 100, 50.0, 1.0))
    for cls in re.findall(r'class="([^"]+)"', svg):
        assert cls.startswith("lcf-") or cls == "", cls


def test_figure_caption_counts_the_three_classes():
    svg = _render(("a", 100, 60.0, 0.0), ("b", 200, 61.0, 3.0),
                  ("c", 900, 10.0, 0.0))
    cap = re.search(r'<figcaption class="lcf-cap">(.*?)</figcaption>',
                    svg, re.S).group(1)
    assert "3 models" in cap
    assert "frontier:" in cap and "undecided:" in cap and "dominated:" in cap


def test_title_is_escaped_into_the_markup():
    svg = _render(("a", 100, 50.0, 0.0), title='<script>&"x"')
    assert "<script>" not in svg
    assert "&lt;script&gt;" in svg


def test_model_name_is_escaped_into_the_tooltip():
    svg = _render(("<img src=x>", 100, 50.0, 0.0))
    assert "<img" not in svg
    assert "&lt;img" in svg


def test_svg_declares_role_img_and_a_non_empty_aria_label():
    svg = _render(("a", 100, 50.0, 0.0))
    assert 'role="img"' in svg
    m = re.search(r'aria-label="([^"]*)"', svg)
    assert m and len(m.group(1)) > 40


def test_render_is_deterministic():
    tri = (("a", 100, 60.0, 1.0), ("b", 200, 61.0, 2.0), ("c", 900, 10.0, 0.5))
    assert _render(*tri) == _render(*tri)


def test_empty_census_renders_a_figure_not_an_error():
    svg = lcf.render([], "T", 800, 500)
    assert svg.startswith("<figure") and svg.rstrip().endswith("</figure>")
    assert "0 models" in svg


def test_render_honours_custom_dimensions():
    svg = _render(("a", 100, 50.0, 0.0), width=640, height=420)
    assert 'viewBox="0 0 640 420"' in svg


# --------------------------------------------------------------- CSV law
def test_header_order_and_case_and_whitespace_are_tolerated(tmp_path):
    # Data columns follow the HEADER order, not the canonical order.
    p = write_csv(tmp_path, [(1.0, "a", 100, 50.0)],
                  header=["ACCURACY_SE", " Model ", "Latency_MS",
                          "accuracy_pct"])
    rows, errs = lcf.read_csv(p)
    assert errs == []
    assert rows[0]["model"] == "a"


def test_header_only_csv_is_valid_and_empty(tmp_path):
    p = write_csv(tmp_path, [])
    rows, errs = lcf.read_csv(p)
    assert errs == [] and rows == []


def test_bom_is_tolerated(tmp_path):
    p = tmp_path / "bom.csv"
    p.write_text("\ufeffmodel,latency_ms,accuracy_pct,accuracy_se\n"
                 "a,100,50,1\n", encoding="utf-8")
    rows, errs = lcf.read_csv(p)
    assert errs == [] and rows[0]["model"] == "a"


@pytest.mark.parametrize("header", [
    ["model", "latency_ms", "accuracy_pct"],                     # missing
    ["model", "latency_ms", "accuracy_pct", "accuracy_se", "x"],  # extra
    ["model", "latency_ms", "accuracy_pct", "accuracy_pct"],      # dup
])
def test_bad_headers_are_rejected(tmp_path, header):
    p = write_csv(tmp_path, [("a", 100, 50.0, 1.0)], header=header)
    _, errs = lcf.read_csv(p)
    assert errs and "header" in errs[0]


def test_duplicate_model_names_are_rejected(tmp_path):
    p = write_csv(tmp_path, [("a", 1, 50.0, 0.0), ("a", 2, 60.0, 0.0)])
    _, errs = lcf.read_csv(p)
    assert errs and "duplicate" in errs[0]


def test_empty_model_name_is_rejected(tmp_path):
    p = write_csv(tmp_path, [("", 1, 50.0, 0.0)])
    _, errs = lcf.read_csv(p)
    assert errs and "empty model" in errs[0]


@pytest.mark.parametrize("row,frag", [
    (("a", -1, 50.0, 0.0), "latency_ms"),
    (("a", 1, 101.0, 0.0), "accuracy_pct"),
    (("a", 1, -0.1, 0.0), "accuracy_pct"),
    (("a", 1, 50.0, -1.0), "accuracy_se"),
    (("a", "inf", 50.0, 0.0), "latency_ms"),
    (("a", 1, "nan", 0.0), "accuracy_pct"),
    (("a", 1, 50.0, "nan"), "accuracy_se"),
    (("a", "x", 50.0, 0.0), "latency_ms"),
])
def test_value_law_violations_are_rejected(tmp_path, row, frag):
    p = write_csv(tmp_path, [row])
    _, errs = lcf.read_csv(p)
    assert errs and frag in errs[0], errs


def test_row_number_in_an_error_is_the_data_row_not_the_file_line(tmp_path):
    p = write_csv(tmp_path, [("a", 1, 50.0, 0.0), ("b", 2, 60.0, 0.0),
                             ("c", -3, 70.0, 0.0)])
    _, errs = lcf.read_csv(p)
    assert errs and errs[0].startswith("row 3:")


def test_short_data_row_is_a_violation_not_a_crash(tmp_path):
    p = tmp_path / "short.csv"
    p.write_text("model,latency_ms,accuracy_pct,accuracy_se\na,1,50\n",
                 encoding="utf-8")
    _, errs = lcf.read_csv(p)
    assert errs


def test_missing_file_is_reported_not_raised(tmp_path):
    rows, errs = lcf.read_csv(tmp_path / "nope.csv")
    assert rows == [] and errs and "not a file" in errs[0]


def test_non_utf8_input_is_reported_not_raised(tmp_path):
    p = tmp_path / "bin.csv"
    p.write_bytes(b"model,latency_ms,accuracy_pct,accuracy_se\n\xff\xfe\n")
    _, errs = lcf.read_csv(p)
    assert errs and "non-UTF-8" in errs[0]


def test_zero_latency_free_tier_is_legal(tmp_path):
    p = write_csv(tmp_path, [("free", 0, 50.0, 0.0)])
    rows, errs = lcf.read_csv(p)
    assert errs == [] and rows[0]["latency_ms"] == 0.0


# --------------------------------------------------------------- CLI law
def test_cli_rc_zero_and_writes_snippet(tmp_path, capsys):
    p = write_csv(tmp_path, [("a", 100, 50.0, 1.0)])
    assert lcf.main([str(p)]) == 0
    assert capsys.readouterr().out.startswith("<figure")


def test_cli_rc_one_on_a_law_violation(tmp_path, capsys):
    p = write_csv(tmp_path, [("a", -5, 50.0, 0.0)])
    assert lcf.main([str(p)]) == 1
    assert "latency_ms" in capsys.readouterr().err


def test_cli_rc_two_on_argparse_error(tmp_path):
    with pytest.raises(SystemExit) as ei:
        lcf.main(["--nope"])
    assert ei.value.code == 2


def test_cli_json_payload_is_complete_and_parses(tmp_path, capsys):
    p = write_csv(tmp_path, [("a", 100, 60.0, 0.0), ("b", 900, 10.0, 0.0)])
    assert lcf.main([str(p), "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["schema"] == lcf.SCHEMA
    assert d["z"] == 1.96
    assert d["n_models"] == 2 == d["n_frontier"] + d["n_undecided"] + d["n_dominated"]
    assert d["frontier"] == ["a"] and d["dominated"] == ["b"]
    assert set(d["models"][0]) == {
        "model", "latency_ms", "accuracy_pct", "accuracy_se", "ci_low",
        "ci_high", "class", "significant_dominators", "nominal_dominators"}


def test_cli_out_writes_the_snippet_and_leaves_stdout_empty(tmp_path, capsys):
    p = write_csv(tmp_path, [("a", 100, 50.0, 1.0)])
    out = tmp_path / "nested" / "s.html"
    assert lcf.main([str(p), "--out", str(out)]) == 0
    assert capsys.readouterr().out == ""
    assert out.read_text(encoding="utf-8").startswith("<figure")


def test_cli_out_file_is_byte_identical_to_stdout(tmp_path, capsys):
    p = write_csv(tmp_path, [("a", 100, 50.0, 1.0), ("b", 900, 10.0, 0.0)])
    lcf.main([str(p)])
    a = capsys.readouterr().out
    out = tmp_path / "s.html"
    lcf.main([str(p), "--out", str(out)])
    assert out.read_text(encoding="utf-8") == a


def test_cli_title_override_reaches_the_caption(tmp_path, capsys):
    p = write_csv(tmp_path, [("a", 100, 50.0, 1.0)])
    lcf.main([str(p), "--title", "Custom Title"])
    assert "Custom Title" in capsys.readouterr().out


def test_cli_rejects_header_only_csv_without_error(tmp_path, capsys):
    p = write_csv(tmp_path, [])
    assert lcf.main([str(p)]) == 0
    assert "0 models" in capsys.readouterr().out


# --------------------------------------------------------- palette law
def test_all_text_ink_clears_wcag_aa_on_the_painted_background():
    def lum(hexv):
        c = [int(hexv[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
             for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

    def ratio(a, b):
        la, lb = sorted((lum(a), lum(b)), reverse=True)
        return (la + 0.05) / (lb + 0.05)

    for ink, surface in lcf.TEXT_PAIRS:
        assert ratio(ink, surface) >= 4.5, (ink, surface, ratio(ink, surface))


def test_the_three_classes_use_three_distinct_inks():
    inks = {lcf.CLASS_INK[c] for c in lcf.CLASSES}
    assert len(inks) == 3
