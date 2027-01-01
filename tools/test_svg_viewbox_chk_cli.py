"""Behaviour tests for svg_viewbox_chk_cli.

Every case builds SVG fixtures in ``tmp_path``; no network, no clock, no
repo files. The assertions are on the CLI's own contract — the S/A law ids
it emits, the scale it computes, the exit code, and the published report —
never on internal call wiring.

Why these particular cases exist: ``tools/svg_a11y_check.py`` falsely
rejects the spec-legal comma form of viewBox, every incumbent ratio
auditor accepts ``viewBox="0 0 1e400 1e400"`` (or merely censuses it), and
none of them computes the transform MAGNITUDE — the case where
``viewBox="0 0 1000 200"`` against ``width="240" height="48"`` has a clean
5.0 ratio on both axes yet paints 10-unit text at 2.4 px. Those are the
bugs these tests pin shut.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import svg_viewbox_chk_cli as T  # noqa: E402


NS = 'xmlns="http://www.w3.org/2000/svg"'


def svg(root_attrs: str, body: str = "") -> str:
    return f'<svg {NS} {root_attrs}>{body}</svg>\n'


def write(tmp_path: Path, name: str, content: str) -> Path:
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return p


def run_cli(tmp_path: Path, *args, capsys=None):
    """Run the CLI over tmp_path with --json; return (rc, envelope)."""
    rc = T.run([str(tmp_path), "--json", *args])
    out = capsys.readouterr().out if capsys else ""
    return rc, (json.loads(out) if out else None)


def one(tmp_path: Path, name: str, content: str, *args, capsys=None):
    """Write a single fixture, run over it, return its per-file entry."""
    target = tmp_path / name
    target.write_text(content, encoding="utf-8")
    rc = T.run([str(target), "--json", *args])
    doc = json.loads(capsys.readouterr().out)
    assert len(doc["files"]) == 1
    return rc, doc, doc["files"][0]


def elaws(entry) -> list:
    return [f["law"] for f in entry["findings"]]


def aalaws(entry) -> list:
    return [a["law"] for a in entry["advisories"]]


GOOD = svg('viewBox="0 0 600 400" width="600" height="400"',
           "<title>name</title><desc>detail</desc>"
           '<text font-size="12">hi</text>')


# --------------------------------------------------------------------------
# viewBox grammar — the incumbents' false-positive zone
# --------------------------------------------------------------------------


def test_space_viewbox_is_legal(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "sp.svg",
                     svg('viewBox="0 0 600 400" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert rc == 0
    assert elaws(e) == [] and aalaws(e) == []


def test_comma_viewbox_is_legal(tmp_path, capsys):
    """MDN: 'a list of four numbers separated by whitespace and/or a comma'.

    tools/svg_a11y_check.py flags exactly this form as invalid; that is a
    false positive this tool must not reproduce.
    """
    for raw in ("0,0,600,400", "  0,0,600,400  ", "0 0, 600 ,400",
                "0,0 600 400"):
        rc, doc, e = one(tmp_path, "c.svg",
                         svg(f'viewBox="{raw}" width="600" height="400"',
                             "<title>t</title><desc>d</desc>"),
                         capsys=capsys)
        assert rc == 0, raw
        assert elaws(e) == [], raw


def test_negative_min_x_is_legal(tmp_path, capsys):
    """min-x/min-y may be negative; only extents are constrained."""
    rc, doc, e = one(tmp_path, "m.svg",
                     svg('viewBox="-50 -25 600 400" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert rc == 0
    assert elaws(e) == []


def test_scientific_notation_numbers_are_legal(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "sci.svg",
                     svg('viewBox="0 0 6e2 4E2" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert rc == 0
    assert e["census"]["viewbox"] == [600.0, 400.0]


# --------------------------------------------------------------------------
# S1..S5 bounds laws — the gap the incumbents left open
# --------------------------------------------------------------------------


def test_s1_missing_viewbox(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "n.svg",
                     svg('width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert rc == 1
    assert elaws(e) == ["S1"]


def test_s2_infinite_viewbox_is_error_not_unparsable(tmp_path, capsys):
    """1e400 matches the number grammar but floats to inf.

    scripts/check_svg_viewbox_budget.py accepts this file as valid; the
    aspect-ratio census tool exits 0 on it. Here it is an error.
    """
    rc, doc, e = one(tmp_path, "inf.svg",
                     svg('viewBox="0 0 1e400 1e400" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert rc == 1
    assert elaws(e) == ["S2"], "must be S2 (nonfinite), never S5"
    assert "non-finite" in e["findings"][0]["detail"]


def test_s2_negative_infinity(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "ninf.svg",
                     svg('viewBox="0 0 -1e400 400" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert elaws(e) == ["S2"]


def test_s3_zero_extent(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "z.svg",
                     svg('viewBox="0 0 600 0" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert elaws(e) == ["S3"]
    assert "height is 0;" in e["findings"][0]["detail"]
    assert "underflow" not in e["findings"][0]["detail"]


def test_s3_underflow_detected(tmp_path, capsys):
    """1e-400 is spec-legal grammar that collapses to 0.0."""
    rc, doc, e = one(tmp_path, "u.svg",
                     svg('viewBox="0 0 1e-400 400" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert elaws(e) == ["S3"]
    assert "width is 0 (underflow)" in e["findings"][0]["detail"]


def test_s4_negative_extent(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "neg.svg",
                     svg('viewBox="0 0 -100 400" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert elaws(e) == ["S4"]


def test_s5_three_tokens(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "t3.svg",
                     svg('viewBox="0 0 600" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert elaws(e) == ["S5"]
    assert "3 token" in e["findings"][0]["detail"]


def test_s5_non_numeric_token(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "bad.svg",
                     svg('viewBox="0 0 600 abc" width="600" height="400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert elaws(e) == ["S5"]


def test_s5_inf_word_not_svg_number(tmp_path, capsys):
    """"inf" / "nan" / hex are excluded from the number grammar deliberately."""
    for raw in ("0 0 inf inf", "0 0 nan 400", "0 0 0x258 400"):
        rc, doc, e = one(tmp_path, "w.svg",
                         svg(f'viewBox="{raw}" width="600" height="400"',
                             "<title>t</title><desc>d</desc>"),
                         capsys=capsys)
        assert elaws(e) == ["S5"], raw


def test_bounds_error_suppresses_scale_analysis(tmp_path, capsys):
    """No usable viewBox -> no scale -> no S7, even with tiny text."""
    rc, doc, e = one(tmp_path, "both.svg",
                     svg('width="10" height="10"',
                         '<title>t</title><desc>d</desc>'
                         '<text font-size="1">x</text>'), capsys=capsys)
    assert rc == 1
    assert elaws(e) == ["S1"]
    assert e["scale"] is None


# --------------------------------------------------------------------------
# S6 — not SVG at all
# --------------------------------------------------------------------------


def test_s6_root_not_svg(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "html.svg",
                     "<!DOCTYPE html><html><body>x</body></html>",
                     capsys=capsys)
    assert elaws(e) == ["S6"]


def test_s6_malformed_xml(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "broken.svg",
                     '<svg viewBox="0 0 10 10"><title>oops</svg>',
                     capsys=capsys)
    assert elaws(e) == ["S6"]


def test_s6_unreadable_file(tmp_path, capsys):
    """A directory named *.svg cannot be read as a file."""
    d = tmp_path / "fake.svg"
    d.mkdir()
    rc = T.run([str(d), "--json"])
    assert rc == 2  # nothing collected -> usage error, not a silent 0


# --------------------------------------------------------------------------
# THE headline law: scale magnitude, not ratio
# --------------------------------------------------------------------------


def test_clean_ratio_but_crushed_scale_fires_s7(tmp_path, capsys):
    """viewBox 1000x200 into 240x48: ratio 5.0 on BOTH axes, nothing a
    ratio auditor can flag. Scale 0.24 paints font-size 10 at 2.4 px."""
    rc, doc, e = one(tmp_path, "crush.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         "<title>t</title><desc>d</desc>"
                         '<text font-size="10">tiny</text>'), capsys=capsys)
    assert rc == 1
    assert "S7" in elaws(e)
    assert e["scale"] == pytest.approx(0.24)
    assert e["census"]["min_font_px"] == pytest.approx(2.4)
    assert "2.40px" in next(f["detail"] for f in e["findings"]
                            if f["law"] == "S7")


def test_scale_is_min_of_axes_under_meet(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "min.svg",
                     svg('viewBox="0 0 100 200" width="300" height="300"',
                         "<title>t</title><desc>d</desc>"
                         '<text font-size="40">hi</text>'), capsys=capsys)
    assert e["scale"] == pytest.approx(1.5)  # min(3.0, 1.5)
    assert e["census"]["scale_mode"] == "intrinsic"


def test_slice_takes_max_scale(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "slice.svg",
                     svg('viewBox="0 0 100 200" width="300" height="300" '
                         'preserveAspectRatio="xMidYMid slice"',
                         "<title>t</title><desc>d</desc>"
                         '<text font-size="40">hi</text>'), capsys=capsys)
    assert e["scale"] == pytest.approx(3.0)  # max(3.0, 1.5)
    assert e["census"]["preserve_aspect_ratio"] == "slice"


def test_align_none_follows_y_axis_for_text(tmp_path, capsys):
    """preserveAspectRatio="none" scales axes independently; text height
    is governed by sy, so the legibility floor must be judged on sy."""
    rc, doc, e = one(tmp_path, "none.svg",
                     svg('viewBox="0 0 100 200" width="1000" height="300" '
                         'preserveAspectRatio="none"',
                         "<title>t</title><desc>d</desc>"
                         '<text font-size="4">hi</text>'), capsys=capsys)
    assert e["scale"] == pytest.approx(1.5)  # sy = 300/200, not sx = 10
    assert e["census"]["min_font_px"] == pytest.approx(6.0)
    assert "S7" in elaws(e)  # 6.0 < 9.0


def test_underflow_literal_zero_forms_not_flagged():
    for tok in ("0", "0.0", "-0", "+0.0", "0e5", "0.000e-400", "1e-320"):
        # 1e-320 is a representable subnormal, not a collapse to zero.
        assert not T._is_underflow(tok), tok
    for tok in ("1e-400", "-1e-400", ".5e-400", "1e-324"):
        assert T._is_underflow(tok), tok


@pytest.mark.parametrize("raw,mode", [
    (None, "meet"), ("", "meet"), ("none", "none"),
    ("xMaxYMax slice", "slice"), ("xMidYMid", "meet"),
    ("nonsense", "meet"),
])
def test_par_mode_reduction(raw, mode):
    assert T.par_mode(raw) == mode


def test_pt_unit_trap_scale_and_a1(tmp_path, capsys):
    """width in pt whose NUMBER matches the viewBox renders 4/3x, not 1x."""
    rc, doc, e = one(tmp_path, "pt.svg",
                     svg('viewBox="0 0 600 400" width="600pt" height="400pt"',
                         "<title>t</title><desc>d</desc>"
                         '<text font-size="8">hi</text>'), capsys=capsys)
    assert e["scale"] == pytest.approx(4.0 / 3.0, abs=1e-6)
    assert "A1" in aalaws(e)
    # 8 * 4/3 = 10.67px >= 9.0 -> no S7 despite the sub-9 authored size
    assert "S7" not in elaws(e)


def test_a1_suppressed_within_tol(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "t.svg",
                     svg('viewBox="0 0 600 400" width="603" height="402"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert abs(e["scale"] - 1.0) > 1e-9
    assert "A1" not in aalaws(e)  # within default tol 0.005


def test_a1_fires_with_tight_tol(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "t.svg",
                     svg('viewBox="0 0 600 400" width="603" height="402"',
                         "<title>t</title><desc>d</desc>"),
                     "--tol", "0.0001", capsys=capsys)
    assert "A1" in aalaws(e)


def test_display_width_overrides_intrinsic_box(tmp_path, capsys):
    body = ("<title>t</title><desc>d</desc>"
            '<text font-size="10">hi</text>')
    src = svg('viewBox="0 0 1000 200" width="1000" height="200"', body)
    rc, doc, e = one(tmp_path, "d.svg", src, "--display-width", "240",
                     capsys=capsys)
    assert e["scale"] == pytest.approx(0.24)
    assert e["census"]["scale_mode"] == "display"
    assert "S7" in elaws(e)
    assert "A1" in aalaws(e)  # judged at the display size, not the file box


def test_display_width_uses_x_axis_only(tmp_path, capsys):
    """With no display height, sx is the only honest axis; meet/slice/none
    collapse onto it."""
    rc, doc, e = one(tmp_path, "dx.svg",
                     svg('viewBox="0 0 100 200" width="999" height="999" '
                         'preserveAspectRatio="xMidYMid slice"',
                         "<title>t</title><desc>d</desc>"),
                     "--display-width", "300", capsys=capsys)
    assert e["scale"] == pytest.approx(3.0)


def test_bare_user_unit_numbers_are_px(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "bu.svg",
                     svg('viewBox="0 0 600 600" width="600.5" height="600.5"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert e["scale"] == pytest.approx(600.5 / 600)


def test_inch_box_converts(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "in.svg",
                     svg('viewBox="0 0 96 96" width="1in" height="1in"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert e["scale"] == pytest.approx(1.0)
    assert "A1" not in aalaws(e)


# --------------------------------------------------------------------------
# S8 hairline strokes
# --------------------------------------------------------------------------


def test_s8_hairline_stroke(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "st.svg",
                     svg('viewBox="0 0 1000 1000" width="100" height="100"',
                         '<title>t</title><desc>d</desc>'
                         '<line x1="0" y1="0" x2="9" y2="9" stroke="#000" '
                         'stroke-width="0.04"/>'), capsys=capsys)
    assert "S8" in elaws(e)
    assert e["census"]["min_stroke_px"] == pytest.approx(0.004)


def test_stroke_none_excluded(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "sn.svg",
                     svg('viewBox="0 0 1000 1000" width="100" height="100"',
                         '<title>t</title><desc>d</desc>'
                         '<rect stroke="none" stroke-width="0.01"/>'
                         '<line stroke="#000" stroke-width="20"/>'),
                         capsys=capsys)
    assert "S8" not in elaws(e)


def test_stroke_inherits_through_group(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "sg.svg",
                     svg('viewBox="0 0 1000 1000" width="100" height="100"',
                         '<title>t</title><desc>d</desc>'
                         '<g stroke-width="0.01"><line stroke="#000" '
                         'x1="0" y1="0" x2="1" y2="1"/></g>'), capsys=capsys)
    assert "S8" in elaws(e)


def test_min_stroke_floor_configurable(tmp_path, capsys):
    src = svg('viewBox="0 0 1000 1000" width="100" height="100"',
              '<title>t</title><desc>d</desc>'
              '<line stroke="#000" stroke-width="0.04" x1="0" y1="0" '
              'x2="9" y2="9"/>')
    rc, doc, e = one(tmp_path, "s.svg", src, "--min-stroke-px", "0.001",
                     capsys=capsys)
    assert "S8" not in elaws(e)


# --------------------------------------------------------------------------
# S7 details: inheritance, CSS, unresolved
# --------------------------------------------------------------------------


def test_font_inherits_through_nested_groups(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "f.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         '<title>t</title><desc>d</desc>'
                         '<g font-size="10"><g><text>hi</text></g></g>'),
                     capsys=capsys)
    assert "S7" in elaws(e)  # inherited 10 * 0.24 = 2.4 px


def test_inline_style_font_size_resolves(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "is.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         '<title>t</title><desc>d</desc>'
                         '<text style="font-size:10">hi</text>'),
                     capsys=capsys)
    assert "S7" in elaws(e)


def test_css_class_rule_resolves(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "css.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         '<style>.lbl { font-size: 10; }</style>'
                         '<title>t</title><desc>d</desc>'
                         '<text class="lbl">hi</text>'), capsys=capsys)
    assert "S7" in elaws(e)
    assert "A9" not in aalaws(e)


def test_css_tag_rule_and_universal_resolutions(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "ct.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         "<style>text { font-size: 10; }</style>"
                         "<title>t</title><desc>d</desc>"
                         "<text>hi</text>"), capsys=capsys)
    assert "S7" in elaws(e)
    rc, doc, e = one(tmp_path, "cu.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         "<style>* { font-size: 10; }</style>"
                         "<title>t</title><desc>d</desc>"
                         "<text>hi</text>"), capsys=capsys)
    assert "S7" in elaws(e)


def test_attribute_beats_css_rule(tmp_path, capsys):
    """Declaration order inside the file is unknown; the element attribute
    is the deterministic source."""
    rc, doc, e = one(tmp_path, "ab.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         "<style>text { font-size: 40; }</style>"
                         '<title>t</title><desc>d</desc>'
                         '<text font-size="10">hi</text>'), capsys=capsys)
    assert "S7" in elaws(e)  # attribute 10 wins over tag rule 40


def test_combinator_pseudo_selectors_ignored_not_guessed(tmp_path, capsys):
    """A cascade guess is worse than no judgment: g>x and :hover rules are
    skipped, and A9 says so instead of a fake S7 or fake clean."""
    rc, doc, e = one(tmp_path, "cm.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         "<title>t</title><desc>d</desc>"
                         "<style>g > text { font-size: 10; }"
                         "text:hover { font-size: 4; }</style>"
                         '<g><text font-size="40">hi</text></g>'
                         '<text>no size anywhere</text>'), capsys=capsys)
    assert "S7" not in elaws(e)  # 40 * 0.24 = 9.6 >= 9
    assert "A9" in aalaws(e)     # the unresolvable one is admitted
    a9 = next(a for a in e["advisories"] if a["law"] == "A9")
    assert "1 <text>" in a9["detail"]


def test_css_comment_stripped(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "cc.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         "<style>.a { /* font-size: 99; */ "
                         "font-size: 10; }</style>"
                         '<title>t</title><desc>d</desc>'
                         '<text class="a">hi</text>'), capsys=capsys)
    assert "S7" in elaws(e)


def test_whitespace_only_text_never_counted(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "ws.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         "<title>t</title><desc>d</desc>"
                         '<text font-size="1">   \n  </text>'), capsys=capsys)
    assert "S7" not in elaws(e)
    assert "A9" not in aalaws(e)
    assert e["census"]["font_sizes"] == 0


def test_nested_text_content_counts(tmp_path, capsys):
    """A <text> with only a <tspan> child still paints at the parent's
    font-size."""
    rc, doc, e = one(tmp_path, "ts.svg",
                     svg('viewBox="0 0 1000 200" width="240" height="48"',
                         '<text font-size="10"><tspan>hi</tspan></text>'),
                     capsys=capsys)
    assert "S7" in elaws(e)
    assert "A4" in aalaws(e)  # title lives nowhere; also proves no bleed


def test_min_font_floor_configurable(tmp_path, capsys):
    src = svg('viewBox="0 0 1000 200" width="240" height="48"',
              '<title>t</title><desc>d</desc>'
              '<text font-size="10">hi</text>')
    rc, doc, e = one(tmp_path, "f.svg", src, "--min-font-px", "2",
                     capsys=capsys)
    assert "S7" not in elaws(e)


def test_em_relative_font_declared_unmeasurable(tmp_path, capsys):
    """em/rem/vw/% are relative to a context this tool cannot see; they
    count as unresolved (A9), not as a violation."""
    rc, doc, e = one(tmp_path, "em.svg",
                     svg('viewBox="0 0 600 400" width="600" height="400"',
                         '<title>t</title><desc>d</desc>'
                         '<text font-size="0.5em">hi</text>'), capsys=capsys)
    assert "S7" not in elaws(e)
    assert "A9" in aalaws(e)


# --------------------------------------------------------------------------
# A2 — unjudgeable boxes
# --------------------------------------------------------------------------


def test_percentage_box_advises_a2_and_skips_s7(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "pct.svg",
                     svg('viewBox="0 0 1000 200" width="100%" height="40%"',
                         '<title>t</title><desc>d</desc>'
                         '<text font-size="10">tiny</text>'), capsys=capsys)
    assert rc == 0
    assert "A2" in aalaws(e)
    assert "S7" not in elaws(e)
    assert e["scale"] is None


def test_absent_width_advises_a2(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "nw.svg",
                     svg('viewBox="0 0 600 400"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert "A2" in aalaws(e)
    assert e["scale"] is None


def test_display_width_rescues_pct_box(tmp_path, capsys):
    """At a stated display width the file IS judgeable; A2 must not appear."""
    rc, doc, e = one(tmp_path, "pd.svg",
                     svg('viewBox="0 0 1000 200" width="100%" height="auto"',
                         '<title>t</title><desc>d</desc>'
                         '<text font-size="10">hi</text>'),
                     "--display-width", "240", capsys=capsys)
    assert "A2" not in aalaws(e)
    assert "S7" in elaws(e)


# --------------------------------------------------------------------------
# A3 aspect
# --------------------------------------------------------------------------


def test_a3_extreme_aspect_despite_valid_numbers(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "sl.svg",
                     svg('viewBox="0 0 10000 1" width="10000" height="1"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert rc == 0
    assert "A3" in aalaws(e)


def test_a3_ceiling_configurable(tmp_path, capsys):
    src = svg('viewBox="0 0 600 12" width="600" height="12"',
              "<title>t</title><desc>d</desc>")
    rc, doc, e = one(tmp_path, "a.svg", src, capsys=capsys)
    assert "A3" not in aalaws(e)  # 50:1 under default 100
    rc, doc, e = one(tmp_path, "a.svg", src, "--max-aspect", "40",
                     capsys=capsys)
    assert "A3" in aalaws(e)


# --------------------------------------------------------------------------
# title / desc advisories (deliberately NOT errors — overlap stated)
# --------------------------------------------------------------------------


def test_a4_missing_title(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "nt.svg",
                     svg('viewBox="0 0 600 400" width="600" height="400"',
                         "<desc>d</desc>"), capsys=capsys)
    assert rc == 0
    assert "A4" in aalaws(e)


def test_a4_whitespace_title_is_empty_title(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "et.svg",
                     svg('viewBox="0 0 600 400" width="600" height="400"',
                         "<title>  </title><desc>d</desc>"), capsys=capsys)
    assert "A4" in aalaws(e)
    assert "A7" not in aalaws(e)  # empty title is not 'not-first'


def test_nested_title_does_not_count(tmp_path, capsys):
    """A <title> under <g> is an element tooltip, not the graphic name."""
    rc, doc, e = one(tmp_path, "gt.svg",
                     svg('viewBox="0 0 600 400" width="600" height="400"',
                         "<g><title>deep</title></g><desc>d</desc>"),
                     capsys=capsys)
    assert "A4" in aalaws(e)
    assert e["census"]["root_titles"] == 0


def test_a5_missing_desc(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "nd.svg",
                     svg('viewBox="0 0 600 400" width="600" height="400"',
                         "<title>t</title>"), capsys=capsys)
    assert "A5" in aalaws(e)


def test_a7_title_not_first_child(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "order.svg",
                     svg('viewBox="0 0 600 400" width="600" height="400"',
                         '<rect/><title>t</title><desc>d</desc>'),
                     capsys=capsys)
    assert "A7" in aalaws(e)
    assert "A4" not in aalaws(e)


def test_a8_aria_hidden_with_title(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "ah.svg",
                     svg('viewBox="0 0 600 400" width="600" height="400" '
                         'aria-hidden="true"',
                         "<title>t</title><desc>d</desc>"), capsys=capsys)
    assert "A8" in aalaws(e)


def test_a6_missing_namespace(tmp_path, capsys):
    rc, doc, e = one(tmp_path, "x.svg",
                     svg('viewBox="0 0 600 400" width="600" height="400"',
                         "<title>t</title><desc>d</desc>").replace(
                             NS + " ", ""),
                     capsys=capsys)
    assert "A6" in aalaws(e)


def test_xlink_namespaced_svg_has_no_a6(tmp_path, capsys):
    src = ('<svg xmlns="http://www.w3.org/2000/svg" '
           'xmlns:xlink="http://www.w3.org/1999/xlink" '
           'viewBox="0 0 600 400" width="600" height="400">'
           "<title>t</title><desc>d</desc></svg>\n")
    rc, doc, e = one(tmp_path, "x.svg", src, capsys=capsys)
    assert "A6" not in aalaws(e)


def test_entity_declaration_not_parsed(tmp_path, capsys):
    bomb = ('<?xml version="1.0"?>\n'
            '<!DOCTYPE svg [ <!ENTITY x SYSTEM "file:///etc/passwd"> ]>\n'
            + svg('viewBox="0 0 600 400" width="600" height="400"',
                  "<title>&x;</title><desc>d</desc>"))
    rc, doc, e = one(tmp_path, "ent.svg", bomb, capsys=capsys)
    assert rc == 0  # skipped with an advisory, never expanded
    assert "A2" in aalaws(e)
    assert "entity" in e["advisories"][0]["detail"].lower()
    assert e["census"]["parsed"] == 0


def test_max_bytes_skips_big_file(tmp_path, capsys):
    write(tmp_path, "big.svg", svg('viewBox="0 0 1 1"',
                                   "<!--" + "x" * 5000 + "-->"))
    rc = T.run([str(tmp_path), "--json", "--max-bytes", "100"])
    doc = json.loads(capsys.readouterr().out)
    assert rc == 0
    e = doc["files"][0]
    assert aalaws(e) == ["A2"]
    assert "max-bytes" in e["advisories"][0]["detail"]


# --------------------------------------------------------------------------
# banned trees
# --------------------------------------------------------------------------


def test_banned_single_segment_tree(tmp_path, capsys):
    tree = tmp_path / "ZWork"
    tree.mkdir()
    write(tree, "a.svg", GOOD)
    rc = T.run([str(tree)])
    assert rc == 2
    assert "banned tree" in capsys.readouterr().err


def test_banned_multi_segment_tree(tmp_path, capsys):
    """'mnt/backup' never matches a single path part; the window match does."""
    tree = tmp_path / "mnt" / "backup"
    tree.mkdir(parents=True)
    write(tree, "a.svg", GOOD)
    rc = T.run([str(tree)])
    assert rc == 2


def test_banned_check_unit():
    assert T.banned(Path("/x/ZWork/y.svg")) == "ZWork"
    assert T.banned(Path("/mnt/backup/y.svg")) == "mnt/backup"
    assert T.banned(Path("/host/mnt/backups/y.svg")) is None  # not a match
    assert T.banned(Path("/home/me/y.svg")) is None


# --------------------------------------------------------------------------
# collection behaviour
# --------------------------------------------------------------------------


def test_directory_scans_recursively_sorted(tmp_path, capsys):
    sub = tmp_path / "sub"
    sub.mkdir()
    write(sub, "b.svg", GOOD)
    write(sub, "a.svg", GOOD)
    git = tmp_path / ".git"
    git.mkdir()
    write(git, "hooked.svg", svg('width="1" height="1"'))  # must be skipped
    rc = T.run([str(tmp_path), "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert rc == 0
    names = [Path(f["file"]).name for f in doc["files"]]
    assert names == ["a.svg", "b.svg"]


def test_explicit_file_argument(tmp_path, capsys):
    p = write(tmp_path, "x.svg", svg('width="5" height="5"',
                                     "<title>t</title><desc>d</desc>"))
    rc = T.run([str(p), "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert rc == 1 and doc["totals"]["by_law"]["S1"] == 1


def test_root_flag_repeatable(tmp_path, capsys):
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir(); b.mkdir()
    write(a, "one.svg", GOOD)
    write(b, "two.svg", GOOD)
    rc = T.run(["--root", str(a), "--root", str(b), "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert rc == 0 and doc["totals"]["files"] == 2


def test_non_svg_files_ignored(tmp_path, capsys):
    write(tmp_path, "note.txt", svg('width="1" height="1"'))
    write(tmp_path, "real.SVG", svg('width="2" height="2"'))  # suffix is CI
    rc = T.run([str(tmp_path), "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert rc == 1  # real.SVG has no viewBox -> S1; note.txt never scanned


def test_empty_dir_is_usage_error(tmp_path, capsys):
    rc = T.run([str(tmp_path)])
    assert rc == 2
    assert "no .svg" in capsys.readouterr().err


# --------------------------------------------------------------------------
# rc matrix and output channels
# --------------------------------------------------------------------------


def test_rc_zero_on_clean(tmp_path, capsys):
    write(tmp_path, "g.svg", GOOD)
    rc = T.run([str(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "svg-viewbox-scale/v1" in out
    assert "Clean" in out


def test_rc_one_on_error(tmp_path, capsys):
    write(tmp_path, "g.svg", svg('width="600" height="400"',
                                 "<title>t</title><desc>d</desc>"))
    assert T.run([str(tmp_path)]) == 1


def test_advisory_alone_is_rc_zero_but_flagged(tmp_path, capsys):
    write(tmp_path, "g.svg", svg('viewBox="0 0 600 400" width="600" '
                                 'height="400"'))
    rc = T.run([str(tmp_path)])
    assert rc == 0
    assert "A4" in capsys.readouterr().out


def test_strict_advisories_promotes_rc(tmp_path, capsys):
    write(tmp_path, "g.svg", svg('viewBox="0 0 600 400" width="600" '
                                 'height="400"'))
    assert T.run([str(tmp_path), "--strict-advisories", "--quiet"]) == 1
    assert T.run([str(tmp_path), "--quiet"]) == 0


def test_quiet_suppresses_stdout(tmp_path, capsys):
    write(tmp_path, "g.svg", GOOD)
    assert T.run([str(tmp_path), "--quiet"]) == 0
    assert capsys.readouterr().out == ""


def test_json_out_and_md_out_files(tmp_path, capsys):
    write(tmp_path, "g.svg", GOOD)
    jo = tmp_path / "r.json"
    mo = tmp_path / "r.md"
    T.run([str(tmp_path), "--quiet", "--json-out", str(jo),
           "--md-out", str(mo)])
    doc = json.loads(jo.read_text(encoding="utf-8"))
    assert doc["schema"] == "l3-portfolio/svg-viewbox-scale/v1"
    md = mo.read_text(encoding="utf-8")
    assert md.startswith("# SVG viewBox scale")
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("flag,val", [
    ("--min-font-px", "0"), ("--min-font-px", "-3"),
    ("--min-stroke-px", "0"), ("--max-aspect", "1"),
    ("--max-aspect", "0.5"), ("--display-width", "0"),
    ("--display-width", "-10"),
])
def test_bad_flags_are_rc2(tmp_path, capsys, flag, val):
    write(tmp_path, "g.svg", GOOD)
    assert T.run([str(tmp_path), flag, val, "--quiet"]) == 2


# --------------------------------------------------------------------------
# envelope contract
# --------------------------------------------------------------------------


def test_envelope_shape(tmp_path, capsys):
    write(tmp_path, "g.svg", GOOD)
    write(tmp_path, "e.svg", svg('viewBox="0 0 1e400 1"'))
    rc = T.run([str(tmp_path), "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert doc["schema"] == T.SCHEMA and doc["version"] == T.VERSION
    assert set(doc["config"]) == {"min_font_px", "min_stroke_px",
                                  "max_aspect", "tol", "display_width",
                                  "max_bytes", "strict_advisories"}
    assert set(doc["totals"]["by_law"]) == set(T.E_KINDS + T.A_KINDS)
    assert doc["totals"]["files"] == 2
    assert doc["totals"]["errors"] == 1
    # by_law counts every law key even at zero
    assert doc["totals"]["by_law"]["S2"] == 1
    assert doc["totals"]["by_law"]["S4"] == 0
    assert doc["totals"]["min_scale"] == 1.0  # only the clean file scales
    assert doc["totals"]["max_scale"] == 1.0


def test_finding_rows_carry_law_file_detail(tmp_path, capsys):
    write(tmp_path, "g.svg", svg('viewBox="0 0 600 0"'))
    T.run([str(tmp_path), "--json"])
    doc = json.loads(capsys.readouterr().out)
    f = doc["files"][0]["findings"][0]
    assert set(f) == {"law", "file", "detail"}
    assert f["law"] == "S3" and f["file"].endswith("g.svg")


def test_determinism_two_runs_identical(tmp_path, capsys):
    write(tmp_path, "a.svg", GOOD)
    write(tmp_path, "b.svg",
          svg('viewBox="0 0 1000 200" width="240" height="48"',
              '<text font-size="10">x</text>'))
    write(tmp_path, "c.svg", svg('viewBox="0 0 4 4" width="4" height="4"'))
    T.run([str(tmp_path), "--json"])
    first = capsys.readouterr().out
    T.run([str(tmp_path), "--json"])
    assert capsys.readouterr().out == first


def test_max_examples_truncates_md_lists(tmp_path, capsys):
    for i in range(5):
        write(tmp_path, f"e{i}.svg", svg(f'viewBox="0 0 1e400 {i}"'))
    T.run([str(tmp_path), "--max-examples", "2"])
    out = capsys.readouterr().out
    assert "… 3 more" in out


def test_totals_scale_range_rounded(tmp_path, capsys):
    write(tmp_path, "p.svg",
          svg('viewBox="0 0 600 400" width="450pt" height="300pt"',
              "<title>t</title><desc>d</desc>"))
    T.run([str(tmp_path), "--json"])
    doc = json.loads(capsys.readouterr().out)
    # 450pt == 600px against a 600-unit viewBox -> true 1.0, and the
    # reported range is rounded to 6 dp, never a long float tail.
    assert doc["totals"]["max_scale"] == 1.0
    write(tmp_path, "q.svg",
          svg('viewBox="0 0 878.4 540" width="878.4pt" height="540pt"',
              "<title>t</title><desc>d</desc>"))
    T.run([str(tmp_path), "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert doc["totals"]["max_scale"] == 1.333333


# --------------------------------------------------------------------------
# the known-hard shapes this tool was built for
# --------------------------------------------------------------------------


def test_real_repo_shape_chart_style(tmp_path, capsys):
    """The repo's chart pattern: viewBox matches width/height numerically,
    all text >= 9 user units -> fully clean, no false positives."""
    body = "".join(f'<text font-size="{s}">v</text>' for s in (9, 10, 12, 18))
    write(tmp_path, "chart.svg",
          svg('viewBox="0 0 878.4 540" width="878.4" height="540"',
              "<title>chart</title><desc>a chart</desc>" + body))
    rc = T.run([str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "errors=0" in out and "advisories=0" in out
    for law in ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "A1", "A4", "A7"):
        assert law not in out


def test_pt_chart_clean_after_unit_conversion(tmp_path, capsys):
    """width='878.4pt' vs viewBox 878.4: scale is 4/3, so a 7-unit label
    paints at 9.33px and passes the 9px floor. Treating pt as px would
    judge 7px and fail this file wrongly; taking the numbers-matching
    shortcut would miss A1. Regression for both."""
    write(tmp_path, "c.svg",
          svg('viewBox="0 0 878.4 540" width="878.4pt" height="540pt"',
              '<title>t</title><desc>d</desc><text font-size="7">x</text>'))
    rc = T.run([str(tmp_path), "--json"])
    doc = json.loads(capsys.readouterr().out)
    e = doc["files"][0]
    assert rc == 0
    assert e["scale"] == pytest.approx(4 / 3, abs=1e-6)
    assert e["census"]["min_font_px"] == pytest.approx(7 * 4 / 3, abs=1e-3)
    assert "S7" not in elaws(e)
    assert "A1" in aalaws(e)
