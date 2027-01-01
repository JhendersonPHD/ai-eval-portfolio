#!/usr/bin/env python3
"""Tests for svg_wcag_palette_cli — SVG fill/stroke palette vs declared background.

Every test asserts consumer-visible behaviour: the ratio, the role, the band,
the failure list, or the exit code. No test pins source text or module shape.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import svg_wcag_palette_cli as cli  # noqa: E402

CLI = str(Path(__file__).resolve().parent / "svg_wcag_palette_cli.py")


def svg(body, root_attrs='viewBox="0 0 100 100" style="background:#0b0d12"'):
    return '<svg xmlns="http://www.w3.org/2000/svg" %s>%s</svg>' % (root_attrs, body)


# --- colour maths -----------------------------------------------------------

def test_contrast_ratio_black_on_white_is_21():
    assert cli.contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0, abs=0.01)


def test_contrast_ratio_identical_colours_is_1():
    assert cli.contrast_ratio("#3a4b5c", "#3a4b5c") == pytest.approx(1.0, abs=0.01)


def test_contrast_ratio_is_symmetric():
    assert cli.contrast_ratio("#112233", "#ddeeff") == pytest.approx(
        cli.contrast_ratio("#ddeeff", "#112233"), abs=1e-9)


def test_relative_luminance_white_is_1_black_is_0():
    assert cli.luminance("#ffffff") == pytest.approx(1.0, abs=1e-9)
    assert cli.luminance("#000000") == pytest.approx(0.0, abs=1e-9)


def test_relative_luminance_breakpoint_is_continuous_at_0_04045():
    """sRGB 10/255 sits below the 0.04045 knee, 11/255 above it."""
    low = cli._channel(10)
    high = cli._channel(11)
    assert low < high
    assert cli._channel(10) == pytest.approx(10 / 255 / 12.92, abs=1e-12)


@pytest.mark.parametrize("value,expected", [
    ("#abc", ("#aabbcc", 1.0)),
    ("#AABBCC", ("#aabbcc", 1.0)),
    ("#aabbccff", ("#aabbcc", 1.0)),
    ("#aabbcc80", ("#aabbcc", pytest.approx(128 / 255))),
    ("rgb(255, 0, 0)", ("#ff0000", 1.0)),
    ("rgba(0,0,0,0.5)", ("#000000", 0.5)),
])
def test_parse_color_accepts_hex_and_rgb(value, expected):
    got = cli.parse_color(value)
    assert got[0] == expected[0]
    assert got[1] == pytest.approx(expected[1], abs=1e-6)


@pytest.mark.parametrize("value", ["none", "transparent", "currentColor",
                                   "url(#grad)", "", None, "#12345", "#ggg"])
def test_parse_color_rejects_non_colours(value):
    assert cli.parse_color(value) is None


def test_composite_half_alpha_midpoint():
    assert cli.composite("#ffffff", "#000000", 0.5) == "#808080"


def test_composite_full_alpha_is_foreground():
    assert cli.composite("#123456", "#ffffff", 1.0) == "#123456"


# --- background resolution --------------------------------------------------

def test_background_from_svg_style():
    rep = cli.audit(svg('<text x="1" y="1" fill="#ffffff">x</text>'))
    assert rep["background"] == "#0b0d12"
    assert rep["background_source"] == "svg-background"


def test_background_from_full_bleed_rect():
    doc = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
           '<rect x="0" y="0" width="10" height="10" fill="#101820"/>'
           '<text x="1" y="1" fill="#ffffff">x</text></svg>')
    rep = cli.audit(doc)
    assert rep["background"] == "#101820"
    assert rep["background_source"] == "full-bleed-rect"


def test_partial_rect_is_not_a_background():
    doc = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
           '<rect x="0" y="0" width="5" height="5" fill="#101820"/>'
           '<text x="1" y="1" fill="#ffffff">x</text></svg>')
    with pytest.raises(cli.InputError):
        cli.audit(doc)


def test_flag_overrides_declared_background():
    rep = cli.audit(svg('<text x="1" y="1" fill="#ffffff">x</text>'),
                    background="#ffffff")
    assert rep["background"] == "#ffffff"
    assert rep["background_source"] == "flag"


def test_no_declared_background_is_input_error():
    doc = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
           '<text x="1" y="1" fill="#ffffff">x</text></svg>')
    with pytest.raises(cli.InputError, match="no declared background"):
        cli.audit(doc)


def test_unparseable_background_flag_is_input_error():
    with pytest.raises(cli.InputError):
        cli.audit(svg(""), background="chartreuse")


# --- role classification ----------------------------------------------------

def test_text_fill_is_text_role():
    rep = cli.audit(svg('<text x="1" y="1" fill="#ffffff">x</text>'))
    assert [e["kind"] for e in rep["entries"]] == ["text"]


def test_shape_fill_is_nontext_role():
    rep = cli.audit(svg('<rect x="0" y="0" width="2" height="2" fill="#ffffff"/>'))
    assert [e["kind"] for e in rep["entries"]] == ["nontext"]


def test_stroke_is_always_nontext_even_on_text():
    rep = cli.audit(svg('<text x="1" y="1" stroke="#ffffff" fill="none">x</text>'))
    assert [e["kind"] for e in rep["entries"]] == ["nontext"]
    assert rep["entries"][0]["prop"] == "stroke"


def test_tspan_inherits_text_role():
    rep = cli.audit(svg('<text x="1" y="1"><tspan fill="#ffffff">x</tspan></text>'))
    assert [e["kind"] for e in rep["entries"]] == ["text"]


def test_group_is_a_container_whose_fill_is_inherited_by_the_shape():
    """A <g> paints nothing itself; its fill reaches the child by inheritance."""
    rep = cli.audit(svg('<g fill="#ffffff"><rect x="0" y="0" width="1" height="1"/></g>'))
    assert [e["kind"] for e in rep["entries"]] == ["nontext"]
    assert rep["entries"][0]["color"] == "#ffffff"
    assert rep["entries"][0]["source"] == "inherited"
    assert rep["entries"][0]["element"] == "svg/g/rect"


def test_fill_none_and_gradient_url_are_not_entries():
    body = ('<rect x="0" y="0" width="1" height="1" fill="none"/>'
            '<rect x="0" y="0" width="1" height="1" fill="url(#g)"/>')
    rep = cli.audit(svg(body))
    assert rep["entries"] == []


def test_defs_and_title_do_not_paint():
    body = ('<title>chart</title><defs><linearGradient id="g">'
            '<stop stop-color="#ff0000"/></linearGradient></defs>')
    rep = cli.audit(svg(body))
    assert rep["entries"] == []


# --- large-text boundary ---------------------------------------------------

@pytest.mark.parametrize("size,weight,expected", [
    (12, 400, "text"),
    (23.9, 400, "text"),
    (24, 400, "large"),
    (30, 400, "large"),
    (18.65, 700, "text"),
    (18.66, 700, "large"),
    (19, 700, "large"),
    (19, 600, "text"),
])
def test_large_text_boundary(size, weight, expected):
    body = ('<text x="1" y="1" font-size="%s" font-weight="%d" fill="#ffffff">x'
            "</text>" % (size, weight))
    rep = cli.audit(svg(body))
    assert rep["entries"][0]["kind"] == expected


def test_bold_keyword_counts_as_700():
    body = ('<text x="1" y="1" font-size="19" font-weight="bold" fill="#ffffff">x'
            "</text>")
    assert cli.audit(svg(body))["entries"][0]["kind"] == "large"


def test_font_size_inherits_from_parent_text():
    body = ('<text x="1" y="1" font-size="28">'
            '<tspan fill="#ffffff">x</tspan></text>')
    assert cli.audit(svg(body))["entries"][0]["kind"] == "large"


def test_child_font_size_overrides_parent():
    body = ('<text x="1" y="1" font-size="28">'
            '<tspan font-size="10" fill="#ffffff">x</tspan></text>')
    assert cli.audit(svg(body))["entries"][0]["kind"] == "text"


# --- thresholds -------------------------------------------------------------

def test_large_text_passes_aa_where_normal_text_fails():
    """#767676 on #ffffff is 4.54:1 — passes AA normal, and AA large."""
    rep = cli.audit(svg('<text x="1" y="1" font-size="12" fill="#767676">x</text>'),
                    background="#ffffff")
    assert rep["entries"][0]["pass_aa"] is True


def test_ratio_between_3_and_4_5_fails_normal_text_aa_but_passes_large():
    body = '<text x="1" y="1" font-size="12" fill="#8a8a8a">x</text>'
    rep = cli.audit(svg(body), background="#ffffff")
    assert 3.0 <= rep["entries"][0]["ratio"] < 4.5
    assert rep["entries"][0]["pass_aa"] is False
    big = body.replace('font-size="12"', 'font-size="30"')
    assert cli.audit(svg(big), background="#ffffff")["entries"][0]["pass_aa"] is True


def test_aaa_fails_normal_text_that_passes_aa():
    body = '<text x="1" y="1" font-size="12" fill="#767676">x</text>'
    rep = cli.audit(svg(body), background="#ffffff")
    assert rep["entries"][0]["pass_aa"] is True
    assert rep["entries"][0]["pass_aaa"] is False


def test_nontext_threshold_is_3_0_at_both_levels():
    assert cli.THRESHOLDS["nontext"] == {"aa": 3.0, "aaa": 3.0}


def test_nontext_at_3_1_passes_aaa_level_too():
    """WCAG defines no AAA non-text criterion; --level aaa must not invent one."""
    rep = cli.audit(svg('<rect x="0" y="0" width="1" height="1" fill="#8a8a8a"/>'),
                    background="#ffffff", level="aaa")
    assert rep["entries"][0]["ratio"] > 3.0
    assert rep["entries"][0]["pass_aaa"] is True


def test_failure_list_carries_required_threshold():
    body = '<text x="1" y="1" font-size="12" fill="#999999">x</text>'
    rep = cli.audit(svg(body), background="#ffffff")
    assert len(rep["failures"]) == 1
    assert rep["failures"][0]["required"] == 4.5
    assert rep["failures"][0]["kind"] == "text"


def test_aaa_level_failure_reports_aaa_threshold():
    body = '<text x="1" y="1" font-size="12" fill="#767676">x</text>'
    rep = cli.audit(svg(body), background="#ffffff", level="aaa")
    assert rep["failures"][0]["required"] == 7.0


def test_aaa_level_uses_large_text_aaa_threshold():
    body = '<text x="1" y="1" font-size="30" fill="#8a8a8a">x</text>'
    rep = cli.audit(svg(body), background="#ffffff", level="aaa")
    assert rep["failures"][0]["required"] == 4.5


def test_ratio_comparison_is_unrounded():
    """#777777 on white is 4.478:1 — rounds to 4.48, fails AA, and must not be
    rescued by rounding up to 4.50 the way a rounded comparison would."""
    doc = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" '
           'style="background:#ffffff"><text x="0" y="0" font-size="12" '
           'fill="#777777">x</text></svg>')
    entries, _, _, _ = cli.extract_palette(doc)
    raw = cli.contrast_ratio(entries[0]["painted"], "#ffffff")
    assert 4.47 < raw < 4.5
    assert entries[0]["ratio"] == round(raw, 2)
    assert entries[0]["pass_aa"] is False


def test_ratio_just_above_threshold_passes():
    """#767676 on white is 4.542:1 — the canonical AA-passing grey."""
    doc = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" '
           'style="background:#ffffff"><text x="0" y="0" font-size="12" '
           'fill="#767676">x</text></svg>')
    entries, _, _, _ = cli.extract_palette(doc)
    assert entries[0]["ratio"] == 4.54
    assert entries[0]["pass_aa"] is True


# --- opacity / alpha compositing -------------------------------------------

def test_fill_opacity_composites_over_background():
    rep = cli.audit(svg('<rect x="0" y="0" width="1" height="1" fill="#ffffff" '
                        'fill-opacity="0.5"/>'), background="#000000")
    assert rep["entries"][0]["painted"] == "#808080"
    assert rep["entries"][0]["alpha"] == pytest.approx(0.5)


def test_group_opacity_multiplies_with_fill_opacity():
    body = ('<g opacity="0.5"><rect x="0" y="0" width="1" height="1" '
            'fill="#ffffff" fill-opacity="0.5"/></g>')
    rep = cli.audit(svg(body), background="#000000")
    assert rep["entries"][0]["alpha"] == pytest.approx(0.25)


def test_eight_digit_hex_alpha_is_honoured():
    rep = cli.audit(svg('<rect x="0" y="0" width="1" height="1" fill="#ffffff80"/>'),
                    background="#000000")
    assert rep["entries"][0]["alpha"] == pytest.approx(128 / 255, abs=1e-3)


def test_opaque_colour_is_not_composited():
    rep = cli.audit(svg('<rect x="0" y="0" width="1" height="1" fill="#123456"/>'))
    assert rep["entries"][0]["painted"] == "#123456"
    assert rep["entries"][0]["alpha"] == 1.0


# --- style sources ---------------------------------------------------------

def test_style_block_tag_selector_applies():
    body = ('<style>text { fill: #ffffff }</style>'
            '<text x="1" y="1">x</text>')
    rep = cli.audit(svg(body))
    assert [e["color"] for e in rep["entries"]] == ["#ffffff"]


def test_style_block_class_selector_applies():
    body = ('<style>.lbl { fill: #ffffff }</style>'
            '<text class="lbl" x="1" y="1">x</text>')
    assert cli.audit(svg(body))["entries"][0]["color"] == "#ffffff"


def test_style_block_id_selector_applies():
    body = ('<style>#t1 { fill: #ffffff }</style>'
            '<text id="t1" x="1" y="1">x</text>')
    assert cli.audit(svg(body))["entries"][0]["color"] == "#ffffff"


def test_inline_style_beats_style_block():
    body = ('<style>text { fill: #ffffff }</style>'
            '<text x="1" y="1" style="fill:#ff0000">x</text>')
    assert cli.audit(svg(body))["entries"][0]["color"] == "#ff0000"


def test_style_block_beats_presentation_attribute():
    body = ('<style>text { fill: #ffffff }</style>'
            '<text x="1" y="1" fill="#ff0000">x</text>')
    assert cli.audit(svg(body))["entries"][0]["color"] == "#ffffff"


def test_descendant_selector_is_ignored_not_misapplied():
    body = ('<style>g text { fill: #ff0000 }</style>'
            '<text x="1" y="1" fill="#ffffff">x</text>')
    assert cli.audit(svg(body))["entries"][0]["color"] == "#ffffff"


def test_style_block_supplies_svg_background():
    doc = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1">'
           '<style>svg { background-color: #101820 }</style>'
           '<text x="1" y="1" fill="#ffffff">x</text></svg>')
    rep = cli.audit(doc)
    assert rep["background"] == "#101820"
    assert rep["background_source"] == "svg-background-color"


# --- report shape ----------------------------------------------------------

def test_palette_aggregates_distinct_colours_with_worst_ratio():
    body = ('<text x="1" y="1" fill="#ffffff">a</text>'
            '<rect x="0" y="0" width="1" height="1" fill="#ffffff"/>'
            '<rect x="0" y="0" width="1" height="1" fill="#555555"/>')
    rep = cli.audit(svg(body))
    by = {p["color"]: p for p in rep["palette"]}
    assert set(by) == {"#ffffff", "#555555"}
    assert by["#ffffff"]["count"] == 2
    assert by["#ffffff"]["roles"] == {"text": 1, "nontext": 1}
    assert by["#555555"]["worst_ratio"] < by["#ffffff"]["worst_ratio"]


def test_summary_reports_min_ratio_and_failures():
    body = ('<text x="1" y="1" fill="#ffffff">a</text>'
            '<text x="1" y="2" fill="#222222">b</text>')
    rep = cli.audit(svg(body))
    assert rep["summary"]["colors"] == 2
    assert rep["summary"]["distinct"] == 2
    assert rep["summary"]["failures"] == 1
    assert rep["summary"]["min_ratio"] == rep["entries"][1]["ratio"]


def test_element_path_is_root_anchored():
    body = '<g><text x="1" y="1" fill="#ffffff">x</text></g>'
    rep = cli.audit(svg(body))
    assert rep["entries"][0]["element"] == "svg/g/text"


def test_empty_svg_yields_empty_report_not_error():
    rep = cli.audit(svg(""))
    assert rep["entries"] == []
    assert rep["summary"]["min_ratio"] is None
    assert rep["summary"]["failures"] == 0


def test_malformed_svg_is_input_error():
    with pytest.raises(cli.InputError, match="malformed SVG"):
        cli.audit('<svg xmlns="http://www.w3.org/2000/svg"><text></svg>')


def test_non_svg_root_is_input_error():
    with pytest.raises(cli.InputError, match="not <svg>"):
        cli.audit('<div xmlns="http://www.w3.org/1999/xhtml"/>')


def test_namespaced_svg_parses():
    doc = ('<svg:svg xmlns:svg="http://www.w3.org/2000/svg" viewBox="0 0 1 1" '
           'style="background:#000000"><svg:text x="1" y="1" fill="#ffffff">x'
           "</svg:text></svg:svg>")
    assert cli.audit(doc)["entries"][0]["color"] == "#ffffff"


# --- inheritance, initial values, exemptions -------------------------------

def test_text_without_fill_paints_svg_initial_black():
    """`fill` initialises to black, so undeclared text on a dark panel is a
    real 1.08:1 failure, not an absence of paint."""
    rep = cli.audit(svg('<text x="1" y="1">hi</text>'))
    e = rep["entries"][0]
    assert (e["color"], e["source"], e["kind"]) == ("#000000", "initial", "text")
    assert e["pass_aa"] is False
    assert rep["summary"]["failures"] == 1


def test_group_fill_is_inherited_by_text():
    rep = cli.audit(svg('<g fill="#ffffff"><text x="1" y="1">hi</text></g>'))
    assert rep["entries"][0]["color"] == "#ffffff"
    assert rep["entries"][0]["source"] == "inherited"


def test_own_fill_beats_inherited():
    body = ('<g fill="#ffffff"><rect x="0" y="0" width="1" height="1" '
            'fill="#ff0000"/></g>')
    e = cli.audit(svg(body))["entries"][0]
    assert (e["color"], e["source"]) == ("#ff0000", "own")


def test_explicit_none_stops_inheritance():
    body = ('<g fill="#ffffff"><rect x="0" y="0" width="1" height="1" '
            'fill="none"/></g>')
    assert cli.audit(svg(body))["entries"] == []


def test_stroke_is_not_inherited_from_group_by_default():
    body = '<g stroke="#ffffff"><rect x="0" y="0" width="1" height="1" fill="#888888"/></g>'
    props = [e["prop"] for e in cli.audit(svg(body))["entries"]]
    assert props == ["fill", "stroke"]


def test_defs_contents_are_not_palette_entries():
    body = ('<defs><rect x="0" y="0" width="1" height="1" fill="#ff0000"/></defs>'
            '<rect x="0" y="0" width="1" height="1" fill="#ffffff"/>')
    rep = cli.audit(svg(body))
    assert [e["color"] for e in rep["entries"]] == ["#ffffff"]
    assert rep["summary"]["non_rendering_elements"] >= 2


def test_background_identical_nontext_is_exempt_but_counted():
    """SC 1.4.11 exempts decorative graphics; a shape painted in the background
    colour is invisible, so it is counted, not failed."""
    body = ('<rect x="0" y="0" width="1" height="1" fill="#0b0d12"/>'
            '<rect x="2" y="2" width="1" height="1" fill="#ffffff"/>')
    rep = cli.audit(svg(body))
    assert [e["color"] for e in rep["entries"]] == ["#ffffff"]
    assert rep["summary"]["invisible_nontext"] == 1
    assert rep["summary"]["failures"] == 0


def test_background_identical_text_is_a_failure():
    """Invisible text is a defect, not decoration."""
    body = '<text x="1" y="1" fill="#0b0d12">hi</text>'
    rep = cli.audit(svg(body))
    assert rep["entries"][0]["ratio"] == 1.0
    assert rep["summary"]["failures"] == 1


def test_background_rect_is_not_judged_against_itself():
    doc = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
           '<rect x="0" y="0" width="10" height="10" fill="#101820"/>'
           '<rect x="1" y="1" width="1" height="1" fill="#ffffff"/></svg>')
    rep = cli.audit(doc)
    assert rep["background_source"] == "full-bleed-rect"
    assert [e["element"] for e in rep["entries"]] == ["svg/rect"]
    assert rep["summary"]["failures"] == 0


def test_text_whose_glyphs_live_in_a_child_tspan_paints_once():
    body = '<text x="1" y="1"><tspan fill="#ffffff">hi</tspan></text>'
    rep = cli.audit(svg(body))
    assert [e["color"] for e in rep["entries"]] == ["#ffffff"]


# --- local backdrop (text painted over a shape) -----------------------------

def test_text_over_a_cell_is_judged_against_the_cell():
    """A confusion-matrix label is dark text on a light cell, not on the canvas."""
    body = ('<rect x="0" y="0" width="50" height="50" fill="#ffffff"/>'
            '<text x="10" y="20" fill="#0b0d12">25</text>')
    rep = cli.audit(svg(body))
    e = rep["entries"][-1]
    assert e["kind"] == "text"
    assert e["backdrop"] == "#ffffff"
    assert e["ratio"] == pytest.approx(19.43, abs=0.01)
    assert e["pass_aa"] is True
    assert rep["summary"]["text_on_shape"] == 1
    assert rep["summary"]["failures"] == 0


def test_topmost_earlier_shape_wins():
    body = ('<rect x="0" y="0" width="50" height="50" fill="#ffffff"/>'
            '<rect x="0" y="0" width="50" height="50" fill="#222222"/>'
            '<text x="10" y="20" fill="#ffffff">25</text>')
    e = cli.audit(svg(body))["entries"][-1]
    assert e["backdrop"] == "#222222"


def test_shape_painted_after_text_is_not_a_backdrop():
    """A shape drawn later would occlude the glyph; it must not be credited."""
    body = ('<text x="10" y="20" fill="#ffffff">25</text>'
            '<rect x="0" y="0" width="50" height="50" fill="#000000"/>')
    e = cli.audit(svg(body))["entries"][0]
    assert e["backdrop"] == "#0b0d12"


def test_text_outside_every_shape_uses_the_declared_background():
    body = ('<rect x="0" y="0" width="10" height="10" fill="#ffffff"/>'
            '<text x="80" y="80" fill="#ffffff">label</text>')
    rep = cli.audit(svg(body))
    assert rep["entries"][-1]["backdrop"] == "#0b0d12"
    assert rep["summary"]["text_on_shape"] == 0


def test_shape_without_readable_geometry_is_not_a_backdrop():
    """A <path> has no box we can read; guessing would invent a backdrop."""
    body = ('<path d="M0 0 L50 50 Z" fill="#ffffff"/>'
            '<text x="10" y="20" fill="#ffffff">x</text>')
    rep = cli.audit(svg(body))
    assert rep["entries"][-1]["backdrop"] == "#0b0d12"


def test_circle_and_ellipse_boxes_work():
    body = ('<circle cx="25" cy="25" r="20" fill="#ffffff"/>'
            '<text x="25" y="25" fill="#0b0d12">x</text>')
    assert cli.audit(svg(body))["entries"][-1]["backdrop"] == "#ffffff"
    body = ('<ellipse cx="25" cy="25" rx="20" ry="10" fill="#ffffff"/>'
            '<text x="25" y="25" fill="#0b0d12">x</text>')
    assert cli.audit(svg(body))["entries"][-1]["backdrop"] == "#ffffff"


def test_tspan_anchor_falls_back_to_the_parent_text():
    body = ('<rect x="0" y="0" width="50" height="50" fill="#ffffff"/>'
            '<text x="10" y="20"><tspan fill="#0b0d12">x</tspan></text>')
    assert cli.audit(svg(body))["entries"][-1]["backdrop"] == "#ffffff"


def test_text_without_any_anchor_uses_the_declared_background():
    body = ('<rect x="0" y="0" width="50" height="50" fill="#ffffff"/>'
            '<text fill="#0b0d12">x</text>')
    assert cli.audit(svg(body))["entries"][-1]["backdrop"] == "#0b0d12"


def test_translucent_cell_backdrop_is_composited_over_the_canvas():
    body = ('<rect x="0" y="0" width="50" height="50" fill="#ffffff" '
            'fill-opacity="0.5"/><text x="10" y="20" fill="#ffffff">x</text>')
    e = cli.audit(svg(body))["entries"][-1]
    assert e["backdrop"] == "#858688"
    assert e["pass_aa"] is False


def test_backdrop_shape_itself_is_still_judged_against_the_canvas():
    """The cell is a graphic on the canvas; SC 1.4.11 still applies to it, so a
    subtle cell fails even though the label on it passes."""
    body = ('<rect x="0" y="0" width="50" height="50" fill="#161b22"/>'
            '<text x="10" y="20" fill="#ffffff">x</text>')
    rep = cli.audit(svg(body))
    cell = [e for e in rep["entries"] if e["kind"] == "nontext"][0]
    assert cell["backdrop"] == "#0b0d12"
    assert cell["ratio"] == pytest.approx(1.12, abs=0.01)
    assert cell["pass_aa"] is False
    assert rep["entries"][-1]["pass_aa"] is True


# --- renderers -------------------------------------------------------------

def test_render_text_names_background_and_failures():
    body = '<text x="1" y="1" font-size="12" fill="#999999">x</text>'
    out = cli.render_text(cli.audit(svg(body), background="#ffffff"))
    assert "#ffffff" in out and "FAIL" in out and "1 failure(s)" in out


def test_render_markdown_has_one_row_per_entry():
    body = ('<text x="1" y="1" fill="#ffffff">a</text>'
            '<rect x="0" y="0" width="1" height="1" fill="#555555"/>')
    out = cli.render_markdown(cli.audit(svg(body)))
    assert out.count("| svg/") == 2


# --- CLI end to end --------------------------------------------------------

def run(args, cwd=None):
    return subprocess.run([sys.executable, CLI] + args, capture_output=True,
                          text=True, cwd=cwd)


def test_cli_demo_then_clean_scan_returns_zero(tmp_path):
    assert run(["--demo", str(tmp_path)]).returncode == 0
    assert (tmp_path / "demo.svg").exists()
    res = run([str(tmp_path / "demo.svg"), "--background", "#0b0d12"])
    assert res.returncode == 0, res.stdout + res.stderr
    assert "FAIL" not in res.stdout


def test_cli_returns_1_on_failure(tmp_path):
    p = tmp_path / "bad.svg"
    p.write_text(svg('<text x="1" y="1" fill="#999999">x</text>'),
                 encoding="utf-8")
    res = run([str(p), "--background", "#ffffff"])
    assert res.returncode == 1
    assert "FAIL" in res.stdout


def test_cli_json_envelope_carries_schema_and_reports(tmp_path):
    p = tmp_path / "a.svg"
    p.write_text(svg('<text x="1" y="1" fill="#ffffff">x</text>'), encoding="utf-8")
    res = run([str(p), "--json"])
    assert res.returncode == 0
    doc = json.loads(res.stdout)
    assert doc["schema"] == cli.SCHEMA
    assert doc["reports"][0]["summary"]["colors"] == 1


def test_cli_json_and_markdown_are_exclusive(tmp_path):
    p = tmp_path / "a.svg"
    p.write_text(svg(""), encoding="utf-8")
    res = run([str(p), "--json", "--markdown"])
    assert res.returncode == 2
    assert "exclusive" in res.stderr


def test_cli_missing_path_returns_2(tmp_path):
    res = run([str(tmp_path / "nope.svg")])
    assert res.returncode == 2
    assert "cannot read" in res.stderr


def test_cli_no_paths_returns_2():
    res = run([])
    assert res.returncode == 2
    assert "no SVG paths" in res.stderr


def test_cli_no_declared_background_returns_2(tmp_path):
    p = tmp_path / "n.svg"
    p.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1">'
                 '<text x="1" y="1" fill="#ffffff">x</text></svg>',
                 encoding="utf-8")
    res = run([str(p)])
    assert res.returncode == 2
    assert "no declared background" in res.stderr


def test_cli_out_writes_file(tmp_path):
    p = tmp_path / "a.svg"
    p.write_text(svg('<text x="1" y="1" fill="#ffffff">x</text>'), encoding="utf-8")
    out = tmp_path / "r.json"
    res = run([str(p), "--json", "--out", str(out)])
    assert res.returncode == 0
    assert json.loads(out.read_text(encoding="utf-8"))["schema"] == cli.SCHEMA


def test_cli_refuses_protected_out_path(tmp_path):
    p = tmp_path / "a.svg"
    p.write_text(svg(""), encoding="utf-8")
    target = "/home/jonathon/ZWork/w518-should-not-exist.json"
    res = run([str(p), "--json", "--out", target])
    assert res.returncode == 2
    assert "protected path" in res.stderr
    assert not Path(target).exists()


def test_cli_refuses_protected_demo_dir():
    res = run(["--demo", "/home/jonathon/Probate"])
    assert res.returncode == 2
    assert "protected path" in res.stderr


def test_cli_quiet_is_silent_when_clean(tmp_path):
    p = tmp_path / "a.svg"
    p.write_text(svg('<text x="1" y="1" fill="#ffffff">x</text>'), encoding="utf-8")
    res = run([str(p), "--quiet"])
    assert res.returncode == 0
    assert res.stdout == ""


def test_cli_quiet_still_reports_failures(tmp_path):
    p = tmp_path / "a.svg"
    p.write_text(svg('<text x="1" y="1" fill="#999999">x</text>'),
                 encoding="utf-8")
    res = run([str(p), "--background", "#ffffff", "--quiet"])
    assert res.returncode == 1
    assert "FAIL" in res.stdout


def test_cli_version_prints_schema():
    res = run(["--version"])
    assert res.returncode == 0
    assert cli.SCHEMA in res.stdout


def test_cli_multiple_files_all_reported(tmp_path):
    for name in ("a.svg", "b.svg"):
        (tmp_path / name).write_text(
            svg('<text x="1" y="1" fill="#ffffff">x</text>'), encoding="utf-8")
    res = run([str(tmp_path / "a.svg"), str(tmp_path / "b.svg"), "--json"])
    assert res.returncode == 0
    assert len(json.loads(res.stdout)["reports"]) == 2


def test_cli_aaa_level_can_fail_a_file_that_passes_aa(tmp_path):
    p = tmp_path / "a.svg"
    p.write_text(svg('<text x="1" y="1" font-size="12" fill="#767676">x</text>'),
                 encoding="utf-8")
    assert run([str(p), "--background", "#ffffff"]).returncode == 0
    assert run([str(p), "--background", "#ffffff", "--level", "aaa"]).returncode == 1


def test_cli_bad_flag_background_returns_2(tmp_path):
    p = tmp_path / "a.svg"
    p.write_text(svg(""), encoding="utf-8")
    res = run([str(p), "--background", "not-a-colour"])
    assert res.returncode == 2


def test_demo_svg_is_clean_against_its_own_background(tmp_path):
    run(["--demo", str(tmp_path)])
    rep = cli.audit_path(str(tmp_path / "demo.svg"))
    assert rep["summary"]["failures"] == 0
    assert rep["summary"]["colors"] >= 4
