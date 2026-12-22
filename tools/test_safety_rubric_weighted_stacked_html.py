#!/usr/bin/env python3
"""Targeted pins for safety_rubric_weighted_stacked_html.py (wave 114).

Every test asserts a CONSUMER-VISIBLE law: the score arithmetic, the rank law
that reorders bars against raw counts, the strict threshold, the conservation
totals, the sparse/duplicate/weight input laws, the three-way rc law, the
contrast palette, and determinism. No test pins source text, wiring, or
incidental defaults.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent / "safety_rubric_weighted_stacked_html.py"
_spec = importlib.util.spec_from_file_location("srw_tool", TOOL)
srw = importlib.util.module_from_spec(_spec)
sys.modules["srw_tool"] = srw
_spec.loader.exec_module(srw)

TIERS = [{"name": "critical", "weight": 9.5}, {"name": "high", "weight": 8.0},
         {"name": "medium", "weight": 5.0}, {"name": "low", "weight": 2.0}]


def doc(findings, **kw):
    d = {"findings": findings}
    d.update(kw)
    return d


def f(cat, sev, count):
    return {"category": cat, "severity": sev, "count": count}


def model_of(payload):
    model, viol = srw.parse_input(payload)
    return model, viol, srw.build_rows(model)


def svg_of(payload, width=900):
    model, viol = srw.parse_input(payload)
    rows = srw.build_rows(model)
    return srw.render(model, rows, width, bool(viol))


# ------------------------------------------------------------- score law
def test_score_is_sum_of_count_times_weight():
    _, _, rows = model_of(doc([f("a", "critical", 3), f("a", "low", 5)],
                              severities=TIERS))
    assert rows[0]["score"] == pytest.approx(3 * 9.5 + 5 * 2.0)


def test_score_of_a_zero_finding_category_is_zero():
    _, _, rows = model_of(doc([f("a", "low", 0)], severities=TIERS))
    assert rows[0]["score"] == 0.0
    assert rows[0]["total_count"] == 0


def test_weight_changes_reorder_against_raw_counts():
    """The whole point: the raw-count leader need not be the score leader.
    9 low findings (9 x 2.0 = 18) outrank 1 critical (1 x 9.5 = 9.5) on score
    while being outranked on raw count -- the unweighted heatmap sibling would
    put the single critical in a cell and the 9 lows in another, with no way
    to say which category is worse."""
    _, _, rows = model_of(doc(
        [f("many-low", "low", 9), f("few-crit", "critical", 1)],
        severities=TIERS))
    assert rows[0]["category"] == "many-low"
    assert rows[0]["score"] == pytest.approx(18.0)
    assert rows[1]["score"] == pytest.approx(9.5)


def test_a_single_critical_can_outrank_many_lows():
    """The mirror case, so the ranking is genuinely weight-driven and not
    just count-driven with a constant multiplier."""
    _, _, rows = model_of(doc(
        [f("many-low", "low", 4), f("few-crit", "critical", 1)],
        severities=TIERS))
    assert rows[0]["category"] == "few-crit"      # 9.5 > 4 x 2.0 = 8.0
    assert rows[0]["total_count"] < rows[1]["total_count"]


def test_equal_weights_degrade_to_a_raw_count_ranking():
    flat = [{"name": t, "weight": 1.0}
            for t in ("critical", "high", "medium", "low")]
    _, _, rows = model_of(doc(
        [f("many-low", "low", 40), f("few-crit", "critical", 5)],
        severities=flat))
    assert rows[0]["category"] == "many-low"


def test_zero_weight_erases_a_tier_from_the_score_but_not_the_count():
    w = [{"name": "critical", "weight": 0.0}, {"name": "low", "weight": 2.0}]
    _, _, rows = model_of(doc([f("a", "critical", 10), f("a", "low", 1)],
                              severities=w))
    assert rows[0]["score"] == pytest.approx(2.0)
    assert rows[0]["total_count"] == 11


# -------------------------------------------------------------- rank law
def test_rank_ties_break_on_total_count_then_name():
    _, _, rows = model_of(doc(
        [f("b", "low", 5), f("a", "low", 5), f("c", "low", 3)],
        severities=TIERS))
    assert [r["category"] for r in rows] == ["a", "b", "c"]
    assert [r["rank"] for r in rows] == [1, 2, 3]


def test_rank_ignores_the_declared_category_order():
    """A safety chart that reshuffles under the reader is not a ranking."""
    _, _, rows = model_of(doc(
        [f("z", "critical", 1), f("a", "low", 1)],
        severities=TIERS, categories=["z", "a"]))
    assert [r["category"] for r in rows] == ["z", "a"]


def test_ranks_are_dense_and_start_at_one():
    _, _, rows = model_of(doc([f(f"c{i}", "low", i) for i in range(5)],
                              severities=TIERS))
    assert [r["rank"] for r in rows] == [1, 2, 3, 4, 5]


# --------------------------------------------------------- threshold law
def test_threshold_is_strict_so_exactly_at_budget_is_within_budget():
    _, _, rows = model_of(doc([f("a", "low", 10)], severities=TIERS,
                              threshold=20.0))
    assert rows[0]["score"] == pytest.approx(20.0)
    assert rows[0]["breach"] is False


def test_threshold_breaches_one_weighted_point_over():
    _, _, rows = model_of(doc([f("a", "low", 11)], severities=TIERS,
                              threshold=20.0))
    assert rows[0]["breach"] is True


def test_no_threshold_means_nothing_ever_breaches():
    _, _, rows = model_of(doc([f("a", "critical", 999)], severities=TIERS))
    assert rows[0]["breach"] is False


def test_budget_line_is_on_chart_even_when_every_bar_is_inside_budget():
    model, _, rows = model_of(doc([f("a", "low", 1)], severities=TIERS,
                                  threshold=500.0))
    g = srw.geometry(model, rows, 900)
    assert g["xmin"] <= 500.0 <= g["xmax"]


def test_breach_word_is_rendered_only_when_threshold_present():
    with_thr = svg_of(doc([f("a", "critical", 5)], severities=TIERS,
                          threshold=1.0))
    assert ">OVER<" in with_thr
    without = svg_of(doc([f("a", "critical", 5)], severities=TIERS))
    assert ">OVER<" not in without and ">ok<" not in without


# ------------------------------------------------------ conservation law
def test_conservation_of_counts_and_scores():
    model, _, rows = model_of(doc(
        [f("a", "critical", 3), f("a", "low", 2),
         f("b", "high", 4), f("b", "medium", 1)], severities=TIERS))
    tot = srw.totals(model, rows)
    assert tot["grand_count"] == sum(r["total_count"] for r in rows)
    assert tot["grand_count"] == sum(tot["tier_totals"].values())
    assert tot["grand_score"] == pytest.approx(sum(r["score"] for r in rows))
    for r in rows:
        assert r["total_count"] == sum(r["counts"].values())


def test_tier_totals_cover_every_declared_tier_including_unused():
    model, _, rows = model_of(doc([f("a", "critical", 3)], severities=TIERS))
    tot = srw.totals(model, rows)
    assert set(tot["tier_totals"]) == {t["name"] for t in TIERS}
    assert tot["tier_totals"]["low"] == 0


# ------------------------------------------------------------ input laws
def test_sparse_pair_is_a_zero_segment_not_a_violation():
    """SPARSE means the pair is ABSENT from the bucket, not stored as 0; the
    renderer treats absent and 0 identically, and no violation is raised."""
    _, viol, rows = model_of(doc([f("a", "critical", 1)], severities=TIERS))
    assert viol == []
    assert "low" not in rows[0]["counts"]
    assert rows[0]["counts"].get("low", 0) == 0


def test_duplicate_pair_keeps_the_first_count():
    _, viol, rows = model_of(doc([f("a", "low", 5), f("a", "low", 9)],
                                 severities=TIERS))
    assert rows[0]["counts"]["low"] == 5
    assert [v["kind"] for v in viol] == ["duplicate_finding"]


def test_unweighted_severity_is_a_violation_not_a_silent_zero():
    _, viol, rows = model_of(doc([f("a", "weird-tier", 5)]))
    assert any(v["kind"] == "unweighted_severity" for v in viol)
    assert "a" not in {r["category"] for r in rows}


def test_default_weights_resolve_the_named_cvss_bands():
    _, viol, rows = model_of(doc([f("a", "critical", 2), f("a", "low", 1)]))
    assert viol == []
    assert rows[0]["score"] == pytest.approx(2 * 9.5 + 1 * 2.0)


def test_explicit_weight_overrides_the_default_for_the_same_name():
    _, _, rows = model_of(doc([f("a", "critical", 2)],
                              severities=[{"name": "critical",
                                           "weight": 1.0}]))
    assert rows[0]["score"] == pytest.approx(2.0)


@pytest.mark.parametrize("count", [True, False, 1.5, 2.0, -1, "3", None])
def test_non_int_counts_are_rejected(count):
    _, viol, _ = model_of(doc([{"category": "a", "severity": "low",
                                "count": count}]))
    assert any(v["kind"] == "bad_count" for v in viol)


def test_zero_and_large_counts_are_accepted():
    _, viol, rows = model_of(doc([f("a", "low", 0), f("b", "low", 10 ** 6)]))
    assert viol == []
    assert rows[0]["total_count"] == 10 ** 6


@pytest.mark.parametrize("weight", [-1.0, True, "9", None, float("nan"),
                                    float("inf")])
def test_bad_weights_are_rejected(weight):
    _, viol, _ = model_of(doc(
        [f("a", "critical", 1)],
        severities=[{"name": "critical", "weight": weight}]))
    assert any(v["kind"] == "bad_weight" for v in viol)


def test_bad_threshold_is_rejected_and_the_model_has_none():
    model, viol, rows = model_of(doc([f("a", "low", 1)], severities=TIERS,
                                     threshold=-5))
    assert any(v["kind"] == "bad_threshold" for v in viol)
    assert model["threshold"] is None
    assert rows[0]["breach"] is False


def test_bool_threshold_is_rejected():
    _, viol, _ = model_of(doc([f("a", "low", 1)], severities=TIERS,
                              threshold=True))
    assert any(v["kind"] == "bad_threshold" for v in viol)


def test_non_object_root_is_a_violation_not_a_crash():
    _, viol, rows = model_of([1, 2, 3])
    assert any(v["kind"] == "bad_root" for v in viol)
    assert rows == []


def test_findings_must_be_a_list():
    _, viol, _ = model_of({"findings": {"a": 1}})
    assert any(v["kind"] == "bad_findings" for v in viol)


def test_non_object_finding_is_reported_and_the_rest_survive():
    _, viol, rows = model_of(doc(["junk", f("a", "low", 2)],
                                 severities=TIERS))
    assert any(v["kind"] == "bad_record" for v in viol)
    assert [r["category"] for r in rows] == ["a"]


def test_all_violations_are_collected_not_just_the_first():
    _, viol, _ = model_of(doc(
        [f("a", "low", -1), f("b", "low", 1.5), "junk"], severities=TIERS))
    assert len(viol) >= 3


def test_violations_are_sorted_deterministically():
    _, viol, _ = model_of(doc(
        [f("z", "low", -1), f("a", "low", -1), f("m", "low", -1)],
        severities=TIERS))
    cats = [v["category"] for v in viol]
    assert cats == sorted(cats)


def test_declared_category_with_no_findings_is_flagged():
    _, viol, _ = model_of(doc([f("a", "low", 1)], severities=TIERS,
                              categories=["a", "ghost"]))
    assert any(v["kind"] == "missing_category" and v["category"] == "ghost"
               for v in viol)


def test_empty_findings_is_a_valid_empty_census():
    _, viol, rows = model_of(doc([], severities=TIERS))
    assert viol == [] and rows == []


def test_tier_order_is_first_appearance_when_severities_absent():
    model, viol, _ = model_of(doc([f("a", "low", 1), f("a", "critical", 1),
                                   f("a", "medium", 1)]))
    assert viol == []
    assert model["tiers"] == ["low", "critical", "medium"]


def test_declared_severity_order_is_honoured():
    model, _, _ = model_of(doc([f("a", "low", 1), f("a", "critical", 1)],
                               severities=TIERS))
    assert model["tiers"] == [t["name"] for t in TIERS]


def test_duplicate_severity_declaration_keeps_the_first_weight():
    model, viol, _ = model_of(doc(
        [f("a", "low", 1)],
        severities=[{"name": "low", "weight": 2.0},
                    {"name": "low", "weight": 99.0}]))
    assert model["weights"]["low"] == 2.0
    assert any(v["kind"] == "duplicate_severity" for v in viol)


# ------------------------------------------------------------- render law
def test_every_category_gets_a_row_even_at_zero_score():
    svg = svg_of(doc([f("clean", "low", 0), f("bad", "critical", 3)],
                     severities=TIERS))
    assert svg.count('class="srw-cat"') == 2
    assert "clean" in svg


def test_bar_order_in_the_svg_follows_the_rank_not_the_input():
    """1 critical (9.5) outranks 4 lows (8.0), so the input order [many-low,
    few-crit] must be reversed in the rendered bars."""
    svg = svg_of(doc([f("many-low", "low", 4), f("few-crit", "critical", 1)],
                     severities=TIERS))
    cats = re.findall(r'class="srw-cat"[^>]*>([^<]*)</text>', svg)
    assert cats == ["few-crit", "many-low"]


def test_segment_order_is_identical_in_every_bar():
    svg = svg_of(doc([f("a", "low", 1), f("a", "critical", 1),
                      f("b", "high", 1), f("b", "low", 1)],
                     severities=TIERS))
    for row in re.findall(r'<text class="srw-cat".*?(?=<text class="srw-cat"|</svg>)',
                          svg, re.S):
        classes = re.findall(r'srw-seg srw-t(\d+)', row)
        assert classes == sorted(classes, key=int)


def test_zero_segments_are_not_drawn():
    svg = svg_of(doc([f("a", "critical", 1)], severities=TIERS))
    assert svg.count("srw-seg srw-t") == 1


def test_every_segment_carries_a_tooltip_with_its_arithmetic():
    svg = svg_of(doc([f("a", "critical", 3)], severities=TIERS))
    tips = re.findall(r"<title>([^<]*)</title>", svg)
    # The SVG has its own <title>; segment tooltips are the ones carrying the
    # "N findings × weight W = S" arithmetic.
    seg_tips = [t for t in tips if "findings × weight" in t]
    assert len(seg_tips) == 1
    assert "3 findings" in seg_tips[0] and "weight 9.5" in seg_tips[0]
    assert "28.5" in seg_tips[0]                      # 3 x 9.5


def test_narrow_segment_carries_no_visible_label():
    """A label inside a sub-18px segment would overflow its own rect. The wide
    critical segment still labels, so the assertion is on the COUNT, not on
    the absence of the class."""
    svg = svg_of(doc([f("a", "low", 1), f("a", "critical", 5000)],
                     severities=TIERS))
    assert svg.count('class="srw-segtext"') == 1
    assert ">1<" not in svg            # the sub-18px low segment is unlabelled


def test_wide_segment_carries_a_visible_count_label():
    svg = svg_of(doc([f("a", "critical", 50)], severities=TIERS))
    assert ">50<" in svg


def test_opaque_background_rect_present():
    assert '<rect class="srw-bg"' in svg_of(doc([f("a", "low", 1)],
                                                severities=TIERS))


def test_snippet_has_zero_external_references():
    svg = svg_of(doc([f("a", "low", 1)], severities=TIERS, threshold=5))
    for bad in ("<link", "src=", "@import", "<script", "http://", "https://",
                "xmlns"):
        assert bad not in svg, f"external reference {bad!r} leaked"


def test_class_prefix_is_srw_everywhere():
    svg = svg_of(doc([f("a", "low", 1)], severities=TIERS, threshold=5))
    for cls in re.findall(r'class="([^"]+)"', svg):
        for token in cls.split():
            assert token.startswith("srw-"), token


def test_legend_names_every_tier_with_its_weight():
    svg = svg_of(doc([f("a", "low", 1)], severities=TIERS))
    for t in TIERS:
        assert f"{t['name']} ×{t['weight']:g}" in svg


def test_caption_states_the_census_and_the_top_category():
    svg = svg_of(doc([f("a", "critical", 2), f("b", "low", 1)],
                     severities=TIERS))
    cap = re.search(r'<figcaption class="srw-cap">(.*?)</figcaption>',
                    svg, re.S).group(1)
    assert "2 categories" in cap and "3 findings" in cap
    assert "top: a" in cap


def test_caption_discloses_violations_when_present():
    model, viol = srw.parse_input(doc([f("a", "low", -1)], severities=TIERS))
    svg = srw.render(model, srw.build_rows(model), 900, bool(viol))
    assert "violations disclosed" in svg


def test_aria_summary_never_calls_the_score_a_risk_measure():
    svg = svg_of(doc([f("a", "critical", 2)], severities=TIERS))
    aria = re.search(r'aria-label="([^"]*)"', svg).group(1)
    assert "not a risk measure" in aria
    assert "severity-weighted" in aria


def test_svg_declares_role_img_and_a_non_empty_aria_label():
    svg = svg_of(doc([f("a", "low", 1)], severities=TIERS))
    assert 'role="img"' in svg
    assert len(re.search(r'aria-label="([^"]*)"', svg).group(1)) > 40


def test_caption_is_styled_inside_the_figure_not_left_to_the_host_page():
    """The <figcaption> sits OUTSIDE the <svg>, so the svg's own <style> never
    reached it and it rendered black-on-dark (the wave-113 defect)."""
    svg = svg_of(doc([f("a", "low", 1)], severities=TIERS))
    assert '<figcaption class="srw-cap">' in svg
    assert "color:" in re.search(r"\.srw-cap\{([^}]*)\}", svg).group(1)


def test_category_and_tier_names_are_escaped():
    svg = svg_of(doc([f('<img src=x>', "low", 1)],
                     severities=[{"name": "<b>low</b>", "weight": 2.0}]))
    assert "<img" not in svg and "&lt;img" in svg
    assert "<b>" not in svg and "&lt;b&gt;" in svg


def test_render_is_deterministic():
    d = doc([f("a", "critical", 3), f("b", "low", 2)], severities=TIERS,
            threshold=10)
    assert svg_of(d) == svg_of(d)


def test_empty_census_renders_a_figure_not_an_error():
    svg = svg_of(doc([], severities=TIERS))
    assert svg.startswith("<figure") and svg.rstrip().endswith("</figure>")
    assert "0 categories" in svg


def test_render_honours_custom_width():
    svg = svg_of(doc([f("a", "low", 1)], severities=TIERS), width=1200)
    assert 'viewBox="0 0 1200 ' in svg


def test_row_height_grows_with_the_category_count():
    one = svg_of(doc([f("a", "low", 1)], severities=TIERS))
    three = svg_of(doc([f(f"c{i}", "low", 1) for i in range(3)],
                       severities=TIERS))
    h1 = int(re.search(r'height="(\d+)"', one).group(1))
    h3 = int(re.search(r'height="(\d+)"', three).group(1))
    assert h3 == h1 + 2 * (srw.BAR_H + srw.ROW_GAP)


def test_x_lower_bound_is_never_negative():
    model, _, rows = model_of(doc([f("a", "low", 5)], severities=TIERS))
    g = srw.geometry(model, rows, 900)
    assert g["xmin"] >= 0.0


def test_bars_start_at_the_plot_origin_not_at_the_smallest_score():
    """A stacked bar encodes value as LENGTH from a common origin. Cropping the
    axis to min(score) would make the shorter bar look LONGER than the taller
    one, so xmin is pinned at 0.0 and every segment starts at the origin."""
    model, _, rows = model_of(doc(
        [f("small", "low", 10), f("big", "critical", 10)], severities=TIERS))
    g = srw.geometry(model, rows, 900)
    assert g["xmin"] == 0.0
    assert g["xmax"] == pytest.approx(95.0)     # 10 x 9.5


def test_every_segment_stays_inside_the_plot_area():
    """A degenerate span (all scores equal and non-zero) once set xmax=1.0 and
    emitted a 32,965,000px-wide rect. Every segment must fit the canvas."""
    svg = svg_of(doc([f("a", "low", 1), f("a", "critical", 5000)],
                     severities=TIERS))
    for x, w in re.findall(r'<rect class="srw-seg[^"]*" x="([\d.]+)" '
                           r'y="\d+" width="([\d.]+)"', svg):
        assert float(x) >= 178.0
        assert float(x) + float(w) <= 900.0 - 28.0 + 0.01


def test_equal_scores_still_scale_the_axis_to_the_score():
    """Two categories at the same non-zero score must not collapse the span to
    1.0: the bar would then be the full plot width regardless of magnitude."""
    model, _, rows = model_of(doc(
        [f("a", "critical", 5), f("b", "critical", 5)], severities=TIERS))
    assert srw.geometry(model, rows, 900)["xmax"] == pytest.approx(47.5)


# ---------------------------------------------------------- palette law
def test_every_tier_fill_clears_wcag_aa_against_the_segment_ink():
    def lum(hexv):
        c = [int(hexv[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
             for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

    def ratio(a, b):
        la, lb = sorted((lum(a), lum(b)), reverse=True)
        return (la + 0.05) / (lb + 0.05)

    for ink, surface in srw.TEXT_PAIRS:
        assert ratio(ink, surface) >= 4.5, (ink, surface,
                                            ratio(ink, surface))


def test_the_palette_has_enough_distinct_fills_for_the_declared_tiers():
    assert len(set(srw.TIER_FILLS)) == len(srw.TIER_FILLS)
    assert len(srw.TIER_FILLS) >= 5


def test_palette_pin_covers_the_caption_ink():
    assert (srw.C_LABEL, srw.C_BG) in srw.TEXT_PAIRS


# --------------------------------------------------------------- CLI law
def write_json(tmp_path, payload, name="d.json"):
    p = tmp_path / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def test_cli_rc_zero_on_a_clean_render(tmp_path, capsys):
    p = write_json(tmp_path, doc([f("a", "low", 1)], severities=TIERS))
    assert srw.main([str(p)]) == 0
    assert capsys.readouterr().out.startswith("<figure")


def test_cli_rc_two_when_violations_were_disclosed(tmp_path, capsys):
    p = write_json(tmp_path, doc([f("a", "low", -1)], severities=TIERS))
    assert srw.main([str(p)]) == 2
    assert "violations disclosed" in capsys.readouterr().out


def test_cli_rc_one_on_a_missing_file(tmp_path, capsys):
    assert srw.main([str(tmp_path / "nope.json")]) == 1
    assert "not a file" in capsys.readouterr().err


def test_cli_rc_one_on_invalid_json(tmp_path, capsys):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    assert srw.main([str(p)]) == 1
    assert "invalid JSON" in capsys.readouterr().err


def test_cli_rc_one_on_non_utf8(tmp_path, capsys):
    p = tmp_path / "bin.json"
    p.write_bytes(b'{"findings": [}\xff')
    assert srw.main([str(p)]) == 1
    assert "non-UTF-8" in capsys.readouterr().err


def test_cli_rc_one_on_a_too_narrow_width(tmp_path, capsys):
    p = write_json(tmp_path, doc([f("a", "low", 1)], severities=TIERS))
    assert srw.main([str(p), "--width", "100"]) == 1
    assert "too narrow" in capsys.readouterr().err


def test_cli_rc_two_on_argparse_error():
    with pytest.raises(SystemExit) as ei:
        srw.main(["--nope"])
    assert ei.value.code == 2


def test_cli_json_payload_is_complete_and_parses(tmp_path, capsys):
    p = write_json(tmp_path, doc([f("a", "critical", 2), f("b", "low", 1)],
                                 severities=TIERS, threshold=5))
    assert srw.main([str(p), "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["schema"] == srw.SCHEMA
    assert d["n_categories"] == 2
    assert d["grand_count"] == 3
    assert d["n_breach"] == 1
    assert d["rows"][0]["category"] == "a"
    assert d["rows"][0]["breach"] is True
    assert [t["name"] for t in d["tiers"]] == [t["name"] for t in TIERS]
    assert d["violations"] == []


def test_cli_json_payload_carries_the_violations(tmp_path, capsys):
    p = write_json(tmp_path, doc([f("a", "low", -1)], severities=TIERS))
    assert srw.main([str(p), "--json"]) == 2
    d = json.loads(capsys.readouterr().out)
    assert [v["kind"] for v in d["violations"]] == ["bad_count"]


def test_cli_out_writes_the_snippet_and_leaves_stdout_empty(tmp_path, capsys):
    p = write_json(tmp_path, doc([f("a", "low", 1)], severities=TIERS))
    out = tmp_path / "nested" / "s.html"
    assert srw.main([str(p), "--out", str(out)]) == 0
    assert capsys.readouterr().out == ""
    assert out.read_text(encoding="utf-8").startswith("<figure")


def test_cli_out_file_is_byte_identical_to_stdout(tmp_path, capsys):
    p = write_json(tmp_path, doc([f("a", "critical", 2), f("b", "low", 1)],
                                 severities=TIERS, threshold=5))
    srw.main([str(p)])
    a = capsys.readouterr().out
    out = tmp_path / "s.html"
    srw.main([str(p), "--out", str(out)])
    assert out.read_text(encoding="utf-8") == a


def test_cli_title_override_reaches_the_caption(tmp_path, capsys):
    p = write_json(tmp_path, doc([f("a", "low", 1)], severities=TIERS))
    srw.main([str(p), "--title", "Custom Title"])
    assert "Custom Title" in capsys.readouterr().out


def test_bom_is_tolerated(tmp_path, capsys):
    p = tmp_path / "bom.json"
    p.write_text("\ufeff" + json.dumps(doc([f("a", "low", 1)],
                                           severities=TIERS)),
                 encoding="utf-8")
    assert srw.main([str(p)]) == 0
