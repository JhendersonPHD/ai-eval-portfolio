"""test_mm2_svg_tok_q38.py — Wave 573 (mm2) unit tests.

Targeted run only:
    pytest --noconftest -q test_mm2_svg_tok_q38.py

Behaviour pinned per law: hex parsing matrix (SC01 input space), WCAG
luminance/contrast pins, per-text surface resolution (a text on a patch is
graded against the PATCH, not the backdrop), transform/clip geometry moving
text off a surface, exact cubic-extrema bboxes vs unmodelled relative/arc
paths, SC07 host grading only with no backdrop, SC05 same-surface overlap
only, SC04 notation duplicates, and the CLI rc / JSON / air-gap table.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

from fractions import Fraction

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mm2_svg_tok_q38 as M

REPO = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.join(REPO, "mm2_svg_tok_q38.py")


def svg(body: str, attrs: str = 'width="400" height="300"') -> str:
    return (
        '<?xml version="1.0"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" %s>\n%s\n</svg>\n' % (attrs, body)
    )


def codes(report) -> list:
    return [f.code for f in report.findings]


def by_code(report, code: str) -> list:
    return [f for f in report.findings if f.code == code]


# --------------------------------------------------------------------------
# colour primitives
# --------------------------------------------------------------------------


class TestParseHex:
    @pytest.mark.parametrize(
        "raw,canonical,alpha",
        [
            ("#fff", "#ffffff", None),
            ("#FFF", "#ffffff", None),
            (" #0F8 ", "#00ff88", None),
            ("#123456", "#123456", None),
            ("#12345600", "#123456", 0),
            ("#123456ff", "#123456", 255),
            ("#12345680", "#123456", 128),
            ("#f8f8", "#ff88ff", 136),  # RGBA: digits f,8,f,8
        ],
    )
    def test_accepts(self, raw, canonical, alpha):
        got, got_alpha = M.parse_hex(raw)
        assert got == canonical
        if alpha is None:
            assert got_alpha is None
        else:
            # alpha is a reduced Fraction: #rgba scales each nibble by 1/15
            assert got_alpha == Fraction(alpha, 255)

    @pytest.mark.parametrize(
        "bad",
        ["#12", "#12345", "#gggggg", "#1234567", "white", "red", "", "#", "# ",
         "#123456g", "0xff0000", "#-12345"],
    )
    def test_rejects(self, bad):
        with pytest.raises(M.SvgTokError):
            M.parse_hex(bad)

    def test_rejects_non_string(self):
        with pytest.raises(M.SvgTokError):
            M.parse_hex(None)

    def test_is_hexish(self):
        assert M.is_hexish("#123456")
        assert M.is_hexish("#abc")
        assert M.is_hexish("#ab7")          # wrong length, but hexish
        assert M.is_hexish("#ab")           # hexish; parse_hex rejects it
        assert M.is_hexish("#123456789")  # hexish, but parse_hex rejects it


class TestContrastMath:
    def test_extremes(self):
        assert M.relative_luminance("#000000") == pytest.approx(0.0, abs=1e-9)
        assert M.relative_luminance("#ffffff") == pytest.approx(1.0, abs=1e-9)
        assert M.contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
        assert M.contrast_ratio("#ffffff", "#000000") == pytest.approx(21.0)

    def test_wcag_reference_pair(self):
        # #767676 on white is the canonical 4.5 floor boundary.
        assert M.contrast_ratio("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)
        assert M.contrast_ratio("#777777", "#ffffff") < 4.5

    def test_same_colour(self):
        assert M.contrast_ratio("#0f1319", "#0f1319") == pytest.approx(1.0)

    def test_channel_delta(self):
        assert M.channel_delta("#000000", "#ffffff") == 255
        assert M.channel_delta("#000000", "#000200") == 2
        assert M.channel_delta("#000000", "#010101") == 1
        assert M.channel_delta("#ffffff", "#ffffff") == 0


# --------------------------------------------------------------------------
# palette pass: SC01 / SC02 / SC03 / SC04
# --------------------------------------------------------------------------


class TestPalettePass:
    def test_sc01_malformed_hex(self):
        r = M.audit_markup(svg('<rect fill="#12" width="10" height="10"/>'))
        hits = by_code(r, "SC01_malformed_hex")
        assert len(hits) == 1
        assert hits[0].severity == "error"
        assert r.census["non_hex_paint_values"] >= 1

    def test_sc01_css_and_style_origins(self):
        r = M.audit_markup(svg(
            '<style>.a{fill:#gg}</style><rect class="a" width="9" height="9"/>'
            '<g style="stroke:#12345"><path d="M0 0L9 9"/></g>'))
        assert len(by_code(r, "SC01_malformed_hex")) == 2
        origins = {f.detail["origin"] for f in by_code(r, "SC01_malformed_hex")}
        assert origins == {"css", "style"}

    def test_clean_file_no_palette_findings(self):
        r = M.audit_markup(svg(
            '<rect width="400" height="300" fill="#0f1319"/>'
            '<text x="10" y="20" fill="#e8edf5">hi</text>'))
        assert not [c for c in codes(r) if c.startswith(("SC01", "SC02", "SC03", "SC04"))]

    def test_sc02_currentcolor_and_var(self):
        r = M.audit_markup(svg(
            '<rect fill="currentColor" width="9" height="9"/>'
            '<text x="5" y="5" fill="var(--brand)">a</text>'))
        hits = by_code(r, "SC02_theme_inherit_token")
        assert len(hits) == 2
        assert all(h.severity == "error" for h in hits)

    def test_sc03_alpha_hex(self):
        r = M.audit_markup(svg('<rect fill="#ff000080" width="9" height="9"/>'))
        hits = by_code(r, "SC03_alpha_hex")
        assert len(hits) == 1 and hits[0].severity == "warning"
        assert hits[0].detail["alpha"] == "128/255"

    def test_sc03_fully_opaque_alpha_flagged_too(self):
        r = M.audit_markup(svg('<rect fill="#ff0000ff" width="9" height="9"/>'))
        assert len(by_code(r, "SC03_alpha_hex")) == 1

    def test_sc04_notation_duplicate(self):
        r = M.audit_markup(svg(
            '<rect fill="#FFFFFF" width="9" height="9"/>'
            '<rect fill="#ffffff" width="9" height="9"/>'
            '<rect fill="#fff" width="9" height="9"/>'))
        hits = by_code(r, "SC04_notation_duplicate")
        assert len(hits) == 1
        assert hits[0].detail["canonical"] == "#ffffff"
        assert hits[0].detail["forms"] == ["#FFFFFF", "#fff", "#ffffff"]

    def test_sc04_no_hit_when_single_form(self):
        r = M.audit_markup(svg(
            '<rect fill="#fff" width="9" height="9"/>'
            '<rect fill="#fff" width="9" height="9"/>'))
        assert not by_code(r, "SC04_notation_duplicate")

    def test_named_colours_are_not_hex_findings(self):
        r = M.audit_markup(svg('<rect fill="hotpink" width="9" height="9"/>'))
        assert not by_code(r, "SC01_malformed_hex")
        assert r.census["non_hex_paint_values"] == 1
        assert not by_code(r, "SC02_theme_inherit_token")


# --------------------------------------------------------------------------
# geometry helpers
# --------------------------------------------------------------------------


class TestPathBbox:
    def test_lines(self):
        assert M._path_bbox("M10 20 L30 40") == (10, 20, 30, 40)
        assert M._path_bbox("M0 0H10V5Z") == (0, 0, 10, 5)

    def test_cubic_extrema_beyond_control_points(self):
        # Bulges past the chord; the exact extrema must be inside the hull.
        box = M._path_bbox("M0 0 C 0 100, 100 100, 100 0")
        assert box is not None
        x0, y0, x1, y1 = box
        assert x0 == pytest.approx(0.0) and x1 == pytest.approx(100.0)
        assert y0 == pytest.approx(0.0) and y1 == pytest.approx(75.0)

    def test_quadratic_extrema(self):
        box = M._path_bbox("M0 0 Q 50 100 100 0")
        assert box[1] == pytest.approx(0.0)
        assert box[3] == pytest.approx(50.0)  # quadratic peaks at half the control height

    def test_smooth_and_shorthand(self):
        assert M._path_bbox("M0 0 C 0 10 10 10 10 0 S 20 -10 20 0") is not None
        assert M._path_bbox("M0 0 Q 5 10 10 0 T 20 0") is not None

    def test_unmodelled_forms(self):
        assert M._path_bbox("M10 10 l5 5") is None          # relative
        assert M._path_bbox("M10 10 A 5 5 0 0 1 20 20") is None  # arc
        assert M._path_bbox("M10") is None                  # bad arg count
        assert M._path_bbox("10 10 M20 20") is None         # numbers before command
        assert M._path_bbox("") is None
        assert M._path_bbox("M0 0 L1 1 q 1 1 2 2") is None

    def test_multiple_subpaths(self):
        assert M._path_bbox("M0 0L1 1 M10 10L11 11") == (0, 0, 11, 11)


class TestTransforms:
    def test_parse_transform_forms(self):
        assert M._parse_transform("translate(10,20)") is not None
        assert M._parse_transform("rotate(90)") is not None
        assert M._parse_transform("scale(2)") == M._parse_transform("scale(2,2)")
        assert M._parse_transform("skewX(10)") is not None
        assert M._parse_transform("matrix(1 0 0 1 5 5)") is not None
        assert M._parse_transform("translate(10 20) scale(2)") == M._parse_transform(
            "matrix(2,0,0,2,10,20)")  # SVG 1.1: B applied before A
        assert M._parse_transform("bogus(1)") is None
        assert M._parse_transform("scale(0)") is None       # singular
        assert M._parse_transform("translate(nan,0)") is None

    def test_scaled_backdrop_moves_text_off_it(self):
        # Backdrop covers 0..400 after scale(4) on a 100-unit rect; the text
        # at 350 is ON it. Without the transform it would be off.
        doc = svg(
            '<rect width="100" height="100" fill="#0f1319" transform="scale(4)"/>'
            '<text x="350" y="50" fill="#0f1319">invisible</text>',
            attrs='width="400" height="300"',
        )
        r = M.audit_markup(doc)
        assert r.backdrop == "#0f1319"
        assert r.census["texts_graded"] == 1
        hits = by_code(r, "SC06_ink_below_aa")
        assert len(hits) == 1 and hits[0].detail["ratio"] == pytest.approx(1.0)

    def test_shrunk_backdrop_does_not_cover_viewport(self):
        # scale(0.5) leaves paint over 0..200,0..150 only: no backdrop, and
        # the corner text lands on nothing -> graded against hosts, SC09.
        doc = svg(
            '<rect width="400" height="300" fill="#0f1319" '
            'transform="scale(0.5)"/>'
            '<text x="390" y="10" fill="#ff0000">corner</text>')
        r = M.audit_markup(doc, host_surfaces=("#ffffff",))
        assert r.backdrop is None
        assert by_code(r, "SC09_transparent_backdrop")
        hits = by_code(r, "SC07_ink_below_aa_on_host")
        assert len(hits) == 1 and hits[0].detail["host"] == "#ffffff"


class TestClips:
    def test_clip_shrinks_surface(self):
        doc = svg(
            '<clipPath id="c" clipPathUnits="userSpaceOnUse">'
            '<rect x="0" y="0" width="50" height="50"/></clipPath>'
            '<rect width="400" height="300" fill="#0f1319" clip-path="url(#c)"/>'
            '<text x="200" y="150" fill="#e8edf5">outside the clip</text>')
        r = M.audit_markup(doc)
        assert r.backdrop is None  # clipped away: no full-bleed paint
        # outside the clip paints nothing; with no host surfaces there is
        # nothing to grade against, so the text is graded vacuously
        assert r.census["texts_graded"] == 1
        assert not by_code(r, "SC08_surface_ungradeable")

    def test_clip_removes_shape_entirely(self):
        doc = svg(
            '<clipPath id="c" clipPathUnits="userSpaceOnUse">'
            '<rect x="0" y="0" width="10" height="10"/></clipPath>'
            '<rect x="200" y="200" width="50" height="50" fill="#ff0000" '
            'clip-path="url(#c)"/>'
            '<text x="220" y="230" fill="#ffffff">clean</text>')
        r = M.audit_markup(doc)
        # clipped-away rect paints nothing; text lands on nothing (no host)
        assert r.census["surfaces_resolved"] == 0

    def test_object_bbox_clip_unmodelled(self):
        doc = svg(
            '<clipPath id="c" clipPathUnits="objectBoundingBox"><rect width="10" height="10"/></clipPath>'
            '<rect width="400" height="300" fill="#0f1319" clip-path="url(#c)"/>'
            '<text x="100" y="100" fill="#ffffff">?</text>')
        r = M.audit_markup(doc)
        assert r.census["surfaces_unmodelled"] >= 1
        assert by_code(r, "SC08_surface_ungradeable")

    def test_unknown_clip_ref_unmodelled(self):
        doc = svg('<rect width="9" height="9" clip-path="url(#nope)" fill="#fff"/>')
        r = M.audit_markup(doc)
        assert r.census["surfaces_unmodelled"] == 1


# --------------------------------------------------------------------------
# surface resolution + text pass: SC06 / SC07 / SC08 / SC09
# --------------------------------------------------------------------------


class TestSurfaceResolution:
    def test_text_on_patch_graded_against_patch(self):
        # The headline regression: 270 heatmap labels were convicted against
        # the dark backdrop while sitting on a light axes patch.
        doc = svg(
            '<rect width="400" height="300" fill="#0f1319"/>'
            '<rect x="100" y="50" width="200" height="200" fill="#ffffff"/>'
            '<text x="200" y="150" fill="#000000">on white</text>'
            '<text x="20" y="20" fill="#ffffff">on dark</text>')
        r = M.audit_markup(doc)
        assert r.backdrop == "#0f1319"
        assert r.census["texts_graded"] == 2
        assert r.census["surfaces_resolved"] == 2
        assert not by_code(r, "SC06_ink_below_aa")  # both pass ON THEIR SURFACE

    def test_text_on_patch_convicted_when_contrast_fails_there(self):
        doc = svg(
            '<rect width="400" height="300" fill="#0f1319"/>'
            '<rect x="100" y="50" width="200" height="200" fill="#ffffff"/>'
            '<text x="200" y="150" fill="#ffffff">white on white</text>')
        r = M.audit_markup(doc)
        hits = by_code(r, "SC06_ink_below_aa")
        assert len(hits) == 1
        assert hits[0].detail["surface"] == "#ffffff"
        assert hits[0].detail["ratio"] == pytest.approx(1.0)

    def test_topmost_wins(self):
        doc = svg(
            '<rect width="400" height="300" fill="#ffffff"/>'
            '<rect x="0" y="0" width="400" height="300" fill="#0f1319"/>'
            '<text x="10" y="10" fill="#0f1319">dark on dark top layer</text>')
        r = M.audit_markup(doc)
        hits = by_code(r, "SC06_ink_below_aa")
        assert len(hits) == 1 and hits[0].detail["surface"] == "#0f1319"

    def test_image_poisons_later_text_not_earlier(self):
        # <image> is a raster surface: text AFTER it is ungradeable, text
        # BEFORE it is unaffected; but an <image> is NOT a fill surface so
        # the backdrop search skips it.
        doc = svg(
            '<rect width="400" height="300" fill="#0f1319"/>'
            '<image x="50" y="50" width="100" height="40" '
            'href="data:image/png;base64,abc"/>'
            '<text x="70" y="70" fill="#ffffff">raster label</text>'
            '<text x="300" y="250" fill="#ffffff">clear label</text>')
        r = M.audit_markup(doc)
        assert r.census["texts_graded"] == 1
        assert r.census["texts_ungradeable"] == 1
        hits = by_code(r, "SC08_surface_ungradeable")
        assert len(hits) == 1 and "raster" in hits[0].message

    def test_unmodelled_shape_poisons_later_text(self):
        doc = svg(
            '<rect width="400" height="300" fill="#0f1319"/>'
            '<path d="M10 10 a5 5 0 0 1 10 10" fill="#ff0000"/>'
            '<text x="20" y="20" fill="#ffffff">maybe under the arc</text>')
        r = M.audit_markup(doc)
        hits = by_code(r, "SC08_surface_ungradeable")
        assert len(hits) == 1
        assert "cannot model" in hits[0].message
        assert r.census["surface_order_unknown"] == 1

    def test_translucent_surface_ungradeable(self):
        doc = svg(
            '<rect width="400" height="300" fill="#0f1319"/>'
            '<rect x="0" y="0" width="400" height="300" fill="#ffffff" '
            'fill-opacity="0.5"/>'
            '<text x="10" y="10" fill="#ffffff">on glass</text>')
        r = M.audit_markup(doc)
        hits = by_code(r, "SC08_surface_ungradeable")
        assert len(hits) == 1
        assert hits[0].detail["surface"] == "unpaintable"
        assert hits[0].detail["reason"] == "translucent"

    def test_gradient_surface_ungradeable(self):
        doc = svg(
            '<linearGradient id="g"><stop offset="0" stop-color="#fff"/>'
            '<stop offset="1" stop-color="#000"/></linearGradient>'
            '<rect width="400" height="300" fill="#0f1319"/>'
            '<rect x="10" y="10" width="100" height="50" fill="url(#g)"/>'
            '<text x="50" y="30" fill="#ffffff">on gradient</text>')
        r = M.audit_markup(doc)
        hits = by_code(r, "SC08_surface_ungradeable")
        assert len(hits) == 1 and hits[0].detail["reason"] == "url(#g)"

    def test_fill_none_painted_text_ungradeable(self):
        doc = svg('<text x="5" y="5" fill="none">invisible</text>')
        r = M.audit_markup(doc)
        assert r.census["texts_ungradeable"] == 1

    def test_inherited_ink_used(self):
        doc = svg(
            '<rect width="400" height="300" fill="#ffffff"/>'
            '<g fill="#000000"><text x="10" y="10">dark inherited</text></g>')
        r = M.audit_markup(doc)
        assert r.census["texts_graded"] == 1
        assert not by_code(r, "SC06_ink_below_aa")

    def test_tspans_not_double_counted(self):
        doc = svg(
            '<rect width="400" height="300" fill="#ffffff"/>'
            '<text x="10" y="10">a<tspan fill="#ff0000">b</tspan></text>')
        r = M.audit_markup(doc)
        assert r.census["text_elements"] == 1
        assert r.census["tspan_elements"] == 1
        assert r.census["texts_graded"] == 1

    def test_zero_size_rect_is_no_surface(self):
        doc = svg(
            '<rect width="0" height="0" fill="#ffffff"/>'
            '<text x="0" y="0" fill="#000000">edge</text>')
        r = M.audit_markup(doc)
        assert r.backdrop is None
        # text at 0,0 with tol 0.5 lands on nothing -> no host -> ungradeable?
        # no surface painted: surface is None; ink is fine, hosts empty -> graded 1
        assert r.census["texts_graded"] == 1


class TestHostGrading:
    def test_sc07_only_without_backdrop(self):
        doc = svg('<text x="10" y="10" fill="#7a8598">muted</text>')
        r = M.audit_markup(doc, host_surfaces=("#ffffff", "#0b0d12"))
        assert r.backdrop is None
        hits = by_code(r, "SC07_ink_below_aa_on_host")
        assert len(hits) == 1
        assert hits[0].detail["host"] == "#ffffff"  # 3.73:1 on white; 5.21 on the dark host
        assert by_code(r, "SC09_transparent_backdrop")

    def test_no_host_sc07_when_backdrop_present(self):
        doc = svg(
            '<rect width="400" height="300" fill="#0f1319"/>'
            '<text x="10" y="10" fill="#7a8598">ok</text>')
        r = M.audit_markup(doc, host_surfaces=("#ffffff",))
        assert not by_code(r, "SC07_ink_below_aa_on_host")

    def test_host_surfaces_canonicalised(self):
        doc = svg('<text x="10" y="10" fill="#ffffff">x</text>')
        r = M.audit_markup(doc, host_surfaces=("#FFF", "#ffffff"))
        assert r.host_surfaces == ["#ffffff"]  # dedup after canonicalising

    def test_translucent_host_rejected(self):
        with pytest.raises(M.SvgTokError):
            M.audit_markup(svg("<text>x</text>"), host_surfaces=("#ffffff80"))

    def test_bounds_validated(self):
        with pytest.raises(M.SvgTokError):
            M.audit_markup(svg("<text>x</text>"), aa=0)
        with pytest.raises(M.SvgTokError):
            M.audit_markup(svg("<text>x</text>"), near_delta=-1)
        with pytest.raises(M.SvgTokError):
            M.audit_markup(svg("<text>x</text>"), near_delta=256)
        with pytest.raises(M.SvgTokError):
            M.audit_markup(svg("<text>x</text>"), aa=True)


# --------------------------------------------------------------------------
# SC05 near-duplicate pass
# --------------------------------------------------------------------------


class TestNearDuplicate:
    def test_overlapping_near_fills(self):
        doc = svg(
            '<rect width="400" height="300" fill="#101010"/>'
            '<rect x="10" y="10" width="100" height="20" fill="#101011"/>')
        r = M.audit_markup(doc)
        hits = by_code(r, "SC05_near_duplicate")
        assert len(hits) == 1
        assert hits[0].detail == {"first": "#101010", "second": "#101011"}

    def test_disjoint_near_fills_pass(self):
        doc = svg(
            '<rect x="0" y="0" width="10" height="10" fill="#101010"/>'
            '<rect x="100" y="100" width="10" height="10" fill="#101011"/>')
        r = M.audit_markup(doc, near_delta=2)
        assert not by_code(r, "SC05_near_duplicate")

    def test_identical_colours_not_near_dups(self):
        doc = svg(
            '<rect width="400" height="300" fill="#101010"/>'
            '<rect x="10" y="10" width="100" height="20" fill="#101010"/>')
        r = M.audit_markup(doc)
        assert not by_code(r, "SC05_near_duplicate")

    def test_near_inks_on_same_surface(self):
        doc = svg(
            '<rect width="400" height="300" fill="#ffffff"/>'
            '<text x="10" y="10" fill="#000000">a</text>'
            '<text x="10" y="30" fill="#000002">b</text>')
        r = M.audit_markup(doc)
        hits = by_code(r, "SC05_near_duplicate")
        assert len(hits) == 1
        assert hits[0].detail["surface"] == "#ffffff"

    def test_near_inks_on_different_surfaces(self):
        doc = svg(
            '<rect width="400" height="300" fill="#ffffff"/>'
            '<rect x="100" y="0" width="100" height="100" fill="#eeeeee"/>'
            '<text x="10" y="10" fill="#000000">a</text>'
            '<text x="110" y="10" fill="#000002">b</text>')
        r = M.audit_markup(doc)
        # white vs #eeeeee fills themselves differ by 17: not near.
        # The two inks sit on DIFFERENT surfaces -> no ink pair finding.
        assert not by_code(r, "SC05_near_duplicate")

    def test_near_delta_zero_disables(self):
        doc = svg(
            '<rect width="400" height="300" fill="#101010"/>'
            '<rect x="10" y="10" width="100" height="20" fill="#101011"/>')
        r = M.audit_markup(doc, near_delta=0)
        assert not by_code(r, "SC05_near_duplicate")
        assert r.near_delta == 0


# --------------------------------------------------------------------------
# census / determinism / structure
# --------------------------------------------------------------------------


class TestReport:
    def clean_doc(self):
        return svg(
            '<rect width="400" height="300" fill="#0f1319"/>'
            '<text x="10" y="10" fill="#e8edf5">a</text>')

    def test_determinism(self):
        a = M.audit_markup(self.clean_doc())
        b = M.audit_markup(self.clean_doc())
        assert a.to_json() == b.to_json()

    def test_sorted_findings(self):
        doc = svg(
            '<rect fill="#12" width="9" height="9"/>'
            '<text x="100" y="100" fill="#fff"><tspan fill="#zz">x</tspan></text>')
        r = M.audit_markup(doc)
        keys = [f.sort_key() for f in r.findings]
        assert keys == sorted(keys)

    def test_json_shape_sorted(self):
        r = M.audit_markup(self.clean_doc())
        payload = json.loads(r.to_json())
        assert payload["schema"] == M.SCHEMA
        assert list(payload["census"].keys()) == sorted(payload["census"].keys())
        assert payload["backdrop"] == "#0f1319"
        assert payload["errors"] == 0 and payload["ok"] is True
        assert payload["counts"] == {}
        assert "text_elements" in payload["census"]

    def test_counts_and_flags(self):
        doc = svg(
            '<rect fill="#12" width="9" height="9"/>'
            '<rect fill="#ffffff" width="9" height="9"/>'
            '<rect fill="#FFFFFF" width="9" height="9"/>')
        r = M.audit_markup(doc)
        assert r.errors >= 1 and r.warnings >= 1
        assert not r.ok
        assert r.counts()["SC01_malformed_hex"] == 1

    def test_format_report_quiet(self):
        r = M.audit_markup(self.clean_doc())
        loud = M.format_report(r)
        quiet = M.format_report(r, quiet=True)
        assert "census" in loud and "census" not in quiet
        assert loud.endswith(quiet.splitlines()[-1])

    def test_viewport_from_width_height_only(self):
        # matplotlib-style: no viewBox; width/height define the viewport.
        doc = svg('<rect width="640" height="480" fill="#0d1117"/>',
                  attrs='width="640" height="480"')
        r = M.audit_markup(doc)
        assert r.backdrop == "#0d1117"

    def test_css_selector_forms(self):
        doc = svg(
            '<style>#btn { fill: #12 }</style>'
            '<rect class="x" width="9" height="9"/>')
        r = M.audit_markup(doc)
        assert r.census["css_selectors_unsupported"] >= 1

    def test_duplicate_attributes_counted(self):
        # html.parser silently keeps the last of duplicate attrs; the scanner
        # counts them.
        doc = svg('<rect width="9" height="9" fill="#00ff00" fill="#ff0000"/>')
        r = M.audit_markup(doc)
        assert r.census["duplicate_attributes"] >= 1


# --------------------------------------------------------------------------
# air-gap + file entry + CLI
# --------------------------------------------------------------------------


class TestFileEntry:
    def test_audit_path(self, tmp_path):
        p = tmp_path / "clean.svg"
        p.write_text(svg('<rect width="400" height="300" fill="#0f1319"/>'
                         '<text x="5" y="5" fill="#e8edf5">a</text>'))
        r = M.audit_path(str(p))
        assert r.source == str(p)
        assert r.backdrop == "#0f1319"

    def test_audit_paths_sorted(self, tmp_path):
        paths = []
        for name in ("b.svg", "a.svg"):
            p = tmp_path / name
            p.write_text(svg('<rect width="9" height="9" fill="#12"/>'))
            paths.append(str(p))
        reports = M.audit_paths(reversed(paths))
        assert [r.source for r in reports] == sorted(paths)

    @pytest.mark.parametrize("root", M.BANNED_ROOTS)
    def test_banned_roots_refused(self, root):
        with pytest.raises(M.SvgTokError):
            M.audit_path(os.path.join(root, "whatever.svg"))

    def test_unreadable_raises(self, tmp_path):
        with pytest.raises(M.SvgTokError):
            M.audit_path(str(tmp_path / "missing.svg"))


def run_cli(*args, cwd=None):
    return subprocess.run(
        [sys.executable, MODULE, *args],
        capture_output=True, text=True, timeout=60, cwd=cwd or REPO,
    )


class TestCli:
    def write(self, tmp_path, name, body):
        p = tmp_path / name
        p.write_text(svg(body))
        return str(p)

    def test_rc0_clean(self, tmp_path):
        p = self.write(tmp_path, "clean.svg",
                       '<rect width="400" height="300" fill="#0f1319"/>'
                       '<text x="5" y="5" fill="#e8edf5">a</text>')
        r = run_cli(p, "--surface", "#0b0d12")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "backdrop=#0f1319" in r.stdout

    def test_rc1_error(self, tmp_path):
        p = self.write(tmp_path, "bad.svg", '<rect fill="#12" width="9" height="9"/>')
        assert run_cli(p).returncode == 1

    def test_rc1_strict_warning(self, tmp_path):
        p = self.write(tmp_path, "dup.svg",
                       '<rect fill="#ffffff" width="9" height="9"/>'
                       '<rect fill="#fff" width="9" height="9"/>')
        assert run_cli(p).returncode == 0
        assert run_cli(p, "--strict").returncode == 1

    def test_rc2_bad_path(self, tmp_path):
        assert run_cli(str(tmp_path / "nope.svg")).returncode == 2
        assert "cannot read" in run_cli(str(tmp_path / "nope.svg")).stderr

    def test_rc2_banned_root(self):
        r = run_cli(os.path.join(M.BANNED_ROOTS[0], "x.svg"))
        assert r.returncode == 2
        assert "protected root" in r.stderr

    def test_rc2_no_paths(self):
        assert run_cli().returncode == 2

    def test_rc2_bad_aa(self, tmp_path):
        p = self.write(tmp_path, "clean.svg", "<text>a</text>")
        assert run_cli(p, "--aa", "0").returncode == 2

    def test_json_output_parses(self, tmp_path):
        p = self.write(tmp_path, "clean.svg",
                       '<rect width="400" height="300" fill="#0f1319"/>')
        r = run_cli(p, "--json")
        payload = json.loads(r.stdout)
        assert isinstance(payload, list) and payload[0]["schema"] == M.SCHEMA

    def test_json_out_file(self, tmp_path):
        p = self.write(tmp_path, "clean.svg",
                       '<rect width="400" height="300" fill="#0f1319"/>')
        out = str(tmp_path / "report.json")
        r = run_cli(p, "--json-out", out, "--quiet")
        assert r.returncode == 0
        assert json.loads(open(out).read())[0]["backdrop"] == "#0f1319"

    def test_quiet(self, tmp_path):
        p = self.write(tmp_path, "clean.svg",
                       '<rect width="400" height="300" fill="#0f1319"/>')
        r = run_cli(p, "--quiet")
        assert "census" not in r.stdout


# --------------------------------------------------------------------------
# regression against the live repo (cheap, two known files)
# --------------------------------------------------------------------------


class TestLiveRepo:
    HEADLINE = os.path.join(REPO, "runs/coding-rl-eval/charts/mutation_kill_map_heatmap.svg")
    HOSTS = ["#0b0d12", "#141922", "#ffffff", "#f2f5fa"]

    def test_heatmap_no_false_convictions(self):
        if not os.path.isfile(self.HEADLINE):
            pytest.skip("chart not present in checkout")
        r = M.audit_path(self.HEADLINE, host_surfaces=self.HOSTS)
        assert r.backdrop == "#0f1319"
        # 270 axis labels sit on the light axes patch: they must NOT be
        # convicted against the dark backdrop (the Wave-572 false positive).
        assert not by_code(r, "SC06_ink_below_aa")
        assert r.census["texts_graded"] == 54
        # Every other text lands on the embedded raster -> flagged, never
        # silently dropped.
        assert len(by_code(r, "SC08_surface_ungradeable")) == 330

    def test_every_repo_svg_parses(self):
        files = [
            os.path.join(dirpath, name)
            for dirpath, _, names in os.walk(REPO)
            for name in names
            if name.endswith(".svg")
        ]
        assert len(files) >= 50
        for f in sorted(files):
            r = M.audit_path(f, host_surfaces=self.HOSTS)
            assert r.census["elements"] > 0, f
