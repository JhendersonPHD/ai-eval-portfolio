"""Tests for mm2_svg_viewbox_chk - viewBox grammar, PAR grammar, ratio laws."""
import json

import pytest

import mm2_svg_viewbox_chk as m


# --------------------------------------------------------------- viewBox grammar
class TestParseViewbox:
    @pytest.mark.parametrize("raw", [
        "0 0 100 100", "0,0,100,100", " 0 0 100 100 ", "0 0 100,100",
        "0 , 0 , 100 , 100", "1e2 1e2 1e2 1e2", ".5 .5 .5 .5",
        "-5 -5 10 10", "0 0 100.25 100.75",
    ])
    def test_spec_legal_forms_are_ok(self, raw):
        assert m.parse_viewbox(raw)["state"] == "ok"

    def test_missing(self):
        out = m.parse_viewbox(None)
        assert out["state"] == "missing"
        assert out["width"] is None

    @pytest.mark.parametrize("raw", [
        "0 0 100", "0 0 100 100 100", "", "   ",
        "0 0 100px 100", "0 0 100 100%", "0 0 1e400 100", "0 0 nan 100",
        "0,,0,100,100", "0 0 100 100,", "0 0 100,100,",
    ])
    def test_malformed_forms(self, raw):
        out = m.parse_viewbox(raw)
        assert out["state"] == "malformed", raw
        assert out["reason"]

    def test_zero_extent_is_its_own_state(self):
        out = m.parse_viewbox("0 0 0 100")
        assert out["state"] == "zero"
        assert "rendering disabled" in out["reason"]

    def test_negative_zero_counts_as_zero(self):
        # -0.0 == 0, so the spec's "zero disables rendering" arm applies.
        assert m.parse_viewbox("0 0 -0 100")["state"] == "zero"

    def test_negative_extent_is_invalid_not_zero(self):
        out = m.parse_viewbox("0 0 100 -50")
        assert out["state"] == "negative"
        assert "treated as absent" in out["reason"]

    def test_numbers_are_reported_rounded(self):
        out = m.parse_viewbox("-5 -5 10.123456789 10")
        assert out["min_x"] == -5.0
        assert out["width"] == 10.123457
        assert out["height"] == 10.0

    def test_non_finite_reason_names_the_token(self):
        assert "1e400" in m.parse_viewbox("0 0 1e400 100")["reason"]


# ------------------------------------------------------------------- PAR grammar
class TestParsePar:
    def test_absent_resolves_to_initial_value(self):
        out = m.parse_par(None)
        assert out["present"] is False and out["valid"] is True
        assert out["effective_align"] == "xMidYMid"
        assert out["effective_meet_or_slice"] == "meet"

    @pytest.mark.parametrize("align", m.ALIGN_KEYWORDS)
    def test_every_spec_align_keyword_is_accepted(self, align):
        out = m.parse_par(align)
        assert out["valid"] is True
        assert out["effective_align"] == align

    def test_meet_or_slice_optional_defaults_meet(self):
        assert m.parse_par("xMinYMax")["effective_meet_or_slice"] == "meet"

    @pytest.mark.parametrize("value", [
        "xMidYmid meet",      # case-sensitive keyword
        "XMidYMid",
        "xmidymid",
        "",                   # empty -> initial value
        "xMidYMid foo",       # meetOrSlice must be meet|slice
        "xMidYMid meet slice",
        "none meet slice",
        "center",
    ])
    def test_invalid_values_fall_back_to_initial(self, value):
        out = m.parse_par(value)
        assert out["valid"] is False, value
        assert out["effective_align"] == "xMidYMid"
        assert out["effective_meet_or_slice"] == "meet"
        assert out["reason"]

    def test_none_ignores_meet_or_slice(self):
        out = m.parse_par("none slice")
        assert out["valid"] is True
        assert out["ignored_meet_or_slice"] is True
        assert out["effective_meet_or_slice"] is None

    def test_align_none_alone_keeps_no_meet_or_slice(self):
        out = m.parse_par("none")
        assert out["ignored_meet_or_slice"] is False
        assert out["effective_meet_or_slice"] == "meet"


# ------------------------------------------------------------------ length grammar
class TestParseLength:
    def test_missing(self):
        assert m.parse_length(None)["kind"] == "missing"

    @pytest.mark.parametrize("raw,px", [
        ("100", 100.0), ("100px", 100.0), ("1in", 96.0), ("72pt", 96.0),
        ("6pc", 96.0), ("2.54cm", 96.0), ("25.4mm", 96.0),
    ])
    def test_absolute_units_convert_to_px(self, raw, px):
        out = m.parse_length(raw)
        assert out["kind"] == "absolute"
        assert out["px"] == pytest.approx(px)

    def test_percentage_carries_a_fraction(self):
        out = m.parse_length("50%")
        assert out["kind"] == "relative"
        assert out["fraction"] == 0.5

    @pytest.mark.parametrize("raw", ["10em", "2rem", "50vw", "auto", "AUTO"])
    def test_container_relative_units(self, raw):
        out = m.parse_length(raw)
        assert out["kind"] == "relative"
        assert out["px"] is None

    @pytest.mark.parametrize("raw", ["", "  ", "10foo", "1e400", "wide"])
    def test_invalid_lengths(self, raw):
        assert m.parse_length(raw)["kind"] == "invalid", raw


# ------------------------------------------------- equivalent-transform viewport
class TestUserSpaceViewport:
    def _vb(self, w, h):
        return m.parse_viewbox("0 0 %s %s" % (w, h))

    def test_meet_pads_the_viewport(self):
        # box 200x100, viewBox 100x100 -> scale min(2,1)=1 -> viewport 200x100
        out = m.user_space_viewport(self._vb(100, 100), m.parse_par(None),
                                    (200.0, 100.0))
        assert out == (200.0, 100.0)

    def test_slice_shrinks_the_viewport(self):
        out = m.user_space_viewport(self._vb(100, 100),
                                    m.parse_par("xMidYMid slice"),
                                    (200.0, 100.0))
        assert out == (100.0, 50.0)

    def test_none_keeps_the_viewbox_size(self):
        out = m.user_space_viewport(self._vb(100, 100), m.parse_par("none"),
                                    (200.0, 100.0))
        assert out == (100.0, 100.0)

    def test_invalid_par_resolves_to_meet(self):
        out = m.user_space_viewport(self._vb(100, 100),
                                    m.parse_par("xMidYmid"), (200.0, 100.0))
        assert out == (200.0, 100.0)

    @pytest.mark.parametrize("vb,box", [
        (m.parse_viewbox("0 0 0 100"), (100.0, 100.0)),
        (m.parse_viewbox("0 0 100 -1"), (100.0, 100.0)),
        (m.parse_viewbox("0 0 100 100"), None),
        (m.parse_viewbox("0 0 100 100"), (0.0, 100.0)),
        (m.parse_viewbox("0 0 100 100"), (100.0, -5.0)),
    ])
    def test_unusable_inputs_return_none(self, vb, box):
        assert m.user_space_viewport(vb, m.parse_par(None), box) is None


# --------------------------------------------------------------------- scanning
class TestScanSvgs:
    def test_document_order_and_line_numbers(self):
        markup = '<svg viewBox="0 0 1 1"></svg>\n\n<svg viewBox="0 0 2 2"></svg>'
        records = m.scan_svgs(markup)
        assert [r["index"] for r in records] == [0, 1]
        assert [r["line"] for r in records] == [1, 3]

    def test_nested_svg_records_its_parent(self):
        records = m.scan_svgs(
            '<svg viewBox="0 0 4 1"><svg viewBox="0 0 1 1"></svg></svg>')
        assert records[1]["parent"] == 0
        assert records[0]["parent"] is None

    def test_parent_chain_skips_non_svg_elements(self):
        records = m.scan_svgs(
            '<svg viewBox="0 0 4 1"><g><svg viewBox="0 0 1 1"></svg></g></svg>')
        assert records[1]["parent"] == 0

    def test_self_closing_svg_is_recorded(self):
        records = m.scan_svgs('<svg viewBox="0 0 1 1"/>')
        assert len(records) == 1
        assert records[0]["self_closing"] is True

    def test_attribute_names_are_lowercased(self):
        records = m.scan_svgs('<SVG VIEWBOX="0 0 1 1" Width="10"></SVG>')
        assert records[0]["tag"] == "svg"
        assert "viewbox" in records[0]["attrs"]
        assert "width" in records[0]["attrs"]

    def test_first_declaration_wins_and_rest_are_kept(self):
        records = m.scan_svgs(
            '<svg viewBox="0 0 1 1" viewBox="0 0 9 9"></svg>')
        assert records[0]["attrs"]["viewbox"] == "0 0 1 1"
        assert records[0]["duplicate_attrs"]["viewbox"] == ["0 0 1 1",
                                                           "0 0 9 9"]

    def test_script_bodies_are_not_scanned(self):
        markup = ('<script>var s = \'<svg viewBox="0 0 1 1"></svg>\';'
                  '</script><svg viewBox="0 0 2 2"></svg>')
        records = m.scan_svgs(markup)
        assert len(records) == 1
        assert records[0]["attrs"]["viewbox"] == "0 0 2 2"

    def test_style_bodies_are_not_scanned(self):
        markup = '<style>/* <svg viewBox="0 0 1 1"></svg> */</style>'
        assert m.scan_svgs(markup) == []

    def test_all_viewbox_bearing_tags_are_recorded(self):
        markup = ('<svg viewBox="0 0 1 1"><symbol viewBox="0 0 2 2"></symbol>'
                  '<marker viewBox="0 0 3 3"></marker>'
                  '<pattern viewBox="0 0 4 4"></pattern></svg>')
        assert [r["tag"] for r in m.scan_svgs(markup)] == [
            "svg", "symbol", "marker", "pattern"]

    def test_empty_markup(self):
        assert m.scan_svgs("") == []


# ---------------------------------------------------------------------- findings
CLEAN = '<svg viewBox="0 0 400 100" width="400" height="100"></svg>'


def codes(report):
    return [f["code"] for f in report["findings"]]


class TestDimensionLaws:
    def test_clean_svg_has_no_findings(self):
        report = m.check_svgs(CLEAN)
        assert report["findings"] == []
        assert report["ok"] is True

    def test_missing_viewbox_is_an_error(self):
        report = m.check_svgs('<svg width="10" height="10"></svg>')
        assert codes(report) == [m.VB_MISSING]

    def test_require_viewbox_false_downgrades_to_census(self):
        report = m.check_svgs('<svg width="10" height="10"></svg>',
                              require_viewbox=False)
        assert report["findings"] == []
        assert report["census"]["viewbox_missing"] == 1

    def test_non_svg_tags_never_get_the_missing_viewbox_error(self):
        report = m.check_svgs('<svg viewBox="0 0 4 1" width="4" height="1">'
                              '<symbol width="2" height="1"></symbol></svg>')
        assert codes(report) == []

    def test_malformed_viewbox(self):
        report = m.check_svgs('<svg viewBox="0 0 100" width="1" height="1">'
                              '</svg>')
        assert codes(report) == [m.VB_MALFORMED]
        assert report["census"]["viewbox_malformed"] == 1

    def test_zero_extent_reports_render_disabled(self):
        report = m.check_svgs('<svg viewBox="0 0 0 100" width="1" height="1">'
                              '</svg>')
        assert codes(report) == [m.VB_ZERO]
        assert "rendering disabled" in report["findings"][0]["message"]

    def test_negative_extent_reports_treated_as_absent(self):
        report = m.check_svgs('<svg viewBox="0 0 100 -5" width="1" height="1">'
                              '</svg>')
        assert codes(report) == [m.VB_NEGATIVE]
        assert "treated as absent" in report["findings"][0]["message"]

    def test_zero_and_negative_never_get_a_ratio_finding(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 0 100" width="400" height="100"></svg>'
            '<svg viewBox="0 0 100 -1" width="400" height="100"></svg>')
        assert set(codes(report)) == {m.VB_ZERO, m.VB_NEGATIVE}
        assert report["census"]["boxes_compared"] == 0

    def test_duplicate_attribute_names_the_dropped_values(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 400 100" viewBox="0 0 9 9" width="400" '
            'height="100"></svg>')
        finding = next(f for f in report["findings"]
                       if f["code"] == m.VB_DUPLICATE)
        assert finding["kept"] == "0 0 400 100"
        assert finding["dropped"] == ["0 0 9 9"]
        # the FIRST declaration is the one graded, so no ratio finding fires
        assert m.VB_LETTERBOX not in codes(report)

    def test_duplicate_of_a_non_viewbox_attribute_is_caught(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 4 1" width="4" width="9" height="1"></svg>')
        assert codes(report) == [m.VB_DUPLICATE]
        assert report["findings"][0]["attribute"] == "width"


class TestParLaws:
    def test_invalid_par_is_an_error_naming_the_fallback(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 400 100" width="400" height="100" '
            'preserveAspectRatio="xMidYmid meet"></svg>')
        assert codes(report) == [m.VB_BAD_PAR]
        assert "xMidYMid meet" in report["findings"][0]["message"]
        assert report["census"]["par_invalid"] == 1

    def test_invalid_par_falls_back_to_meet_not_distortion(self):
        # viewBox 1:1 in a 2:1 box under an INVALID par must letterbox, because
        # the invalid value resolves to xMidYMid meet - never to none.
        report = m.check_svgs(
            '<svg viewBox="0 0 100 100" width="200" height="100" '
            'preserveAspectRatio="none slice extra"></svg>')
        assert set(codes(report)) == {m.VB_BAD_PAR, m.VB_LETTERBOX}

    def test_none_plus_meet_or_slice_is_a_warning_not_an_error(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 400 100" width="400" height="100" '
            'preserveAspectRatio="none slice"></svg>')
        assert codes(report) == [m.VB_MOS_IGNORED]
        assert report["findings"][0]["severity"] == "warning"
        assert report["ok"] is True

    def test_par_without_viewbox_is_a_warning(self):
        report = m.check_svgs(
            '<svg width="10" height="10" preserveAspectRatio="none"></svg>')
        assert set(codes(report)) == {m.VB_MISSING, m.VB_PAR_NO_VIEWBOX}
        assert report["counts"]["errors"] == 1
        assert report["counts"]["warnings"] == 1


class TestRatioLaws:
    def test_matching_ratios_are_silent(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 1000 200" width="240" height="48"></svg>')
        assert report["findings"] == []

    def test_meet_letterbox_reports_dead_fraction(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 100 100" width="200" height="100"></svg>')
        finding = report["findings"][0]
        assert finding["code"] == m.VB_LETTERBOX
        assert finding["dead_fraction"] == pytest.approx(0.5)
        assert finding["cropped_fraction"] == 0.0
        assert finding["ratio_viewbox"] == 1.0
        assert finding["ratio_box"] == 2.0

    def test_none_distortion_reports_both_scales(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 100 100" width="200" height="100" '
            'preserveAspectRatio="none"></svg>')
        finding = report["findings"][0]
        assert finding["code"] == m.VB_DISTORTION
        assert finding["scale_x"] == 2.0
        assert finding["scale_y"] == 1.0
        assert finding["dead_fraction"] == 0.0

    def test_slice_crop_is_a_warning_with_cropped_fraction(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 100 100" width="200" height="100" '
            'preserveAspectRatio="xMidYMid slice"></svg>')
        finding = report["findings"][0]
        assert finding["code"] == m.VB_CROP
        assert finding["severity"] == "warning"
        assert finding["cropped_fraction"] == pytest.approx(0.5)
        assert report["ok"] is True

    def test_default_tolerance_tolerates_two_percent(self):
        # drift 0.02 at the default tol=0.02 is inside the allowance
        report = m.check_svgs(
            '<svg viewBox="0 0 100 100" width="100" height="102"></svg>')
        assert report["findings"] == []

    def test_tolerance_is_configurable(self):
        markup = '<svg viewBox="0 0 100 100" width="100" height="102"></svg>'
        assert m.check_svgs(markup, tol=0.01)["findings"]
        assert m.check_svgs(markup, tol=0.5)["findings"] == []

    def test_ratio_drift_is_recorded_even_when_silent(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 100 100" width="100" height="102"></svg>')
        assert report["records"][0]["ratio_drift"] == pytest.approx(
            0.02, abs=1e-6)


class TestBoxResolution:
    def test_relative_root_box_is_census_only(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 100 100" width="100%" height="100%"></svg>')
        assert report["findings"] == []
        assert report["census"]["boxes_relative"] == 1
        assert report["census"]["boxes_compared"] == 0

    def test_absent_root_box_is_census_only(self):
        report = m.check_svgs('<svg viewBox="0 0 100 100"></svg>')
        assert report["findings"] == []
        assert report["census"]["boxes_unknown"] == 1

    def test_nonpositive_box_is_left_to_the_sibling_law(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 100 100" width="0" height="100"></svg>')
        assert report["findings"] == []
        assert report["census"]["boxes_nonpositive"] == 1

    def test_nested_box_resolves_in_parent_user_units(self):
        # parent viewBox 100x100 in a 400x200 box -> meet scale 2 -> parent
        # user-space viewport 200x100; the child's 50%/100% box is therefore
        # 100x100 user units, NOT 200x200 CSS px. The parent itself letterboxes
        # (its own 1:1 drawing in a 2:1 box) and is graded separately.
        report = m.check_svgs(
            '<svg viewBox="0 0 100 100" width="400" height="200">'
            '<svg viewBox="0 0 100 100" width="50%" height="100%"></svg>'
            '</svg>')
        child = report["records"][1]
        assert child["box"] == (100.0, 100.0)
        assert child["box_kind"] == "inherited"
        assert codes(report) == [m.VB_LETTERBOX]
        assert report["findings"][0]["element_index"] == 0

    def test_nested_ratio_mismatch_is_graded(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 400 100" width="400" height="100">'
            '<svg viewBox="0 0 100 100" width="200" height="100"></svg>'
            '</svg>')
        assert codes(report) == [m.VB_LETTERBOX]
        assert report["findings"][0]["element_index"] == 1
        assert report["census"]["boxes_inherited"] == 1

    def test_nested_default_box_is_the_parent_viewport(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 400 100" width="400" height="100">'
            '<svg viewBox="0 0 400 100"></svg></svg>')
        assert report["records"][1]["box"] == (400.0, 100.0)
        assert report["findings"] == []

    def test_unknown_ancestor_viewport_blocks_the_nested_comparison(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 400 100">'
            '<svg viewBox="0 0 100 100" width="200" height="100"></svg>'
            '</svg>')
        assert report["findings"] == []
        # the parent has no box (census 1) and the child's ancestor viewport is
        # therefore unknown (census 2): neither box can be graded.
        assert report["census"]["boxes_unknown"] == 2

    def test_nested_relative_unit_box_is_census_only(self):
        report = m.check_svgs(
            '<svg viewBox="0 0 400 100" width="400" height="100">'
            '<svg viewBox="0 0 100 100" width="10em" height="100"></svg>'
            '</svg>')
        assert report["findings"] == []
        assert report["census"]["boxes_relative"] == 1


class TestReportShape:
    def test_code_sets_are_disjoint_and_complete(self):
        assert m.ERROR_CODES & m.WARNING_CODES == frozenset()
        assert m.ERROR_CODES | m.WARNING_CODES == m.ALL_CODES

    def test_severity_matches_the_code_sets(self):
        markup = ('<svg viewBox="0 0 100 100" width="200" height="100" '
                  'preserveAspectRatio="none slice"></svg>'
                  '<svg viewBox="0 0 0 1" width="1" height="1"></svg>')
        report = m.check_svgs(markup)
        for finding in report["findings"]:
            expected = ("error" if finding["code"] in m.ERROR_CODES
                        else "warning")
            assert finding["severity"] == expected

    def test_counts_agree_with_findings(self):
        markup = ('<svg width="10" height="10" preserveAspectRatio="none">'
                  '</svg>'
                  '<svg viewBox="0 0 100 100" width="200" height="100" '
                  'preserveAspectRatio="xMidYMid slice"></svg>')
        report = m.check_svgs(markup)
        errors = sum(1 for f in report["findings"]
                     if f["severity"] == "error")
        assert report["counts"]["errors"] == errors
        assert report["counts"]["warnings"] == len(report["findings"]) - errors
        assert report["ok"] == (errors == 0)

    def test_findings_sorted_by_element_then_code(self):
        markup = ('<svg viewBox="0 0 0 1" width="1" height="1" '
                  'viewBox="0 0 1 1"></svg>'
                  '<svg viewBox="0 0 100 100" width="200" height="100" '
                  'preserveAspectRatio="bogus"></svg>')
        keys = [(f["element_index"], f["code"]) for f in
                m.check_svgs(markup)["findings"]]
        assert keys == sorted(keys)

    def test_report_is_json_serializable_and_deterministic(self):
        markup = CLEAN + '<svg viewBox="0 0 0 1" width="1" height="1"></svg>'
        first = json.dumps(m.check_svgs(markup), sort_keys=True)
        second = json.dumps(m.check_svgs(markup), sort_keys=True)
        assert first == second

    def test_source_and_tol_are_echoed(self):
        report = m.check_svgs(CLEAN, source="page.html", tol=0.05)
        assert report["source"] == "page.html"
        assert report["tol"] == 0.05
        assert report["schema"] == m.SCHEMA

    def test_non_str_markup_raises(self):
        with pytest.raises(TypeError):
            m.check_svgs(b"<svg></svg>")

    @pytest.mark.parametrize("tol", [-0.1, True, "0.1"])
    def test_bad_tolerance_raises(self, tol):
        with pytest.raises(ValueError):
            m.check_svgs(CLEAN, tol=tol)

    def test_format_findings_lines(self):
        report = m.check_svgs('<svg viewBox="0 0 0 1" width="1" height="1">'
                              '</svg>')
        lines = m.format_findings(report)
        assert len(lines) == 1
        assert lines[0].startswith(m.VB_ZERO + " error line 1 <svg> ")


class TestEndToEnd:
    def test_check_path_reads_a_real_file(self, tmp_path):
        page = tmp_path / "page.html"
        page.write_text(
            "<!doctype html><html><body>\n"
            '<svg viewBox="0 0 400 100" width="400" height="100"></svg>\n'
            '<svg viewBox="0 0 100 100" width="400" height="100"></svg>\n'
            "</body></html>\n", encoding="utf-8")
        report = m.check_path(str(page))
        assert report["source"] == str(page)
        assert codes(report) == [m.VB_LETTERBOX]
        assert report["findings"][0]["line"] == 3

    def test_mixed_page_reports_every_law_once(self):
        markup = (
            '<svg viewBox="0 0 400 100" width="400" height="100">'
            '<svg viewBox="0 0 100 100" width="200" height="100" '
            'preserveAspectRatio="xMidYMid slice"></svg></svg>'
            '<svg viewBox="0 0 100 100" width="200" height="100" '
            'preserveAspectRatio="none meet"></svg>'
            '<svg viewBox="0 0 100 100" width="200" height="100" '
            'preserveAspectRatio="xmidymid"></svg>'
            '<svg width="10" height="10" preserveAspectRatio="none"></svg>'
            '<svg viewBox="0 0 100 0" width="10" height="10"></svg>'
            '<svg viewBox="0 0 100 -1" width="10" height="10"></svg>'
            '<svg viewBox="0 0 100" width="10" height="10"></svg>'
            '<svg viewBox="0 0 1 1" viewBox="0 0 2 2" width="1" height="1">'
            '</svg>')
        report = m.check_svgs(markup)
        assert set(codes(report)) == {
            m.VB_CROP, m.VB_DISTORTION, m.VB_MOS_IGNORED, m.VB_BAD_PAR,
            m.VB_LETTERBOX, m.VB_MISSING, m.VB_PAR_NO_VIEWBOX, m.VB_ZERO,
            m.VB_NEGATIVE, m.VB_MALFORMED, m.VB_DUPLICATE}
        assert report["counts"]["elements"] == 9
        assert report["ok"] is False
