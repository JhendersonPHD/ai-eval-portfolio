"""Tests for css_font_decl_scan: media parsing, cascade, resolve, site sweep."""
import pytest

from css_font_decl_scan import (
    INF,
    ROLES,
    SCHEMA,
    ScanError,
    build_scales,
    _parse_width_condition,
    extract_style_blocks,
    format_findings,
    grade_scales,
    resolve_scale,
    scan_css,
    scan_site,
)
from font_scale_ratio_chk import FSR_NEG_SLOPE


# ---------------------------------------------------- media width conditions
class TestParseWidth:
    def test_max_width_inclusive_bounds(self):
        assert _parse_width_condition("(max-width: 768px)") == (0.0, 768.0)

    def test_min_width_inclusive_bounds(self):
        assert _parse_width_condition("(min-width: 480px)") == (480.0, INF)

    def test_range_both_bounds(self):
        assert _parse_width_condition(
            "(min-width: 600px) and (max-width: 900px)") == (600.0, 900.0)

    def test_width_colon_exact(self):
        assert _parse_width_condition("(width: 800px)") == (800.0, 800.0)

    def test_range_gte_lte_syntax(self):
        assert _parse_width_condition("(width >= 700px)") == (700.0, INF)
        assert _parse_width_condition("(width <= 700px)") == (0.0, 700.0)

    def test_no_width_feature_full_envelope(self):
        assert _parse_width_condition(
            "(prefers-color-scheme: dark)") == (0.0, INF)

    def test_print_drops_block(self):
        assert _parse_width_condition("print") is None
        assert _parse_width_condition("screen, print") is None

    def test_em_rem_converted_at_16(self):
        assert _parse_width_condition("(max-width: 48em)") == (0.0, 768.0)

    def test_decimal_px(self):
        assert _parse_width_condition("(min-width: 37.5rem)") == (600.0, INF)


# ----------------------------------------------------------- declaration scan
class TestScanCss:
    def test_bare_roles_only(self):
        css = "body { font-size: 16px } .h1 { font-size: 9px } h1 { font-size: 40px }"
        roles = [d["role"] for d in scan_css(css)]
        assert roles == ["body", "h1"]

    def test_comma_list_bare_part_counts(self):
        css = "h2, .card h2 { font-size: 28px }"
        assert [d["role"] for d in scan_css(css)] == ["h2"]

    def test_font_size_colon_spaces(self):
        css = "h3{font-size : 20px}"
        assert scan_css(css)[0]["value"] == "20px"

    def test_important_stripped(self):
        css = "h4 { font-size: 18px !important }"
        assert scan_css(css)[0]["value"] == "18px"

    def test_comment_text_not_a_rule(self):
        css = "/* h1 { font-size: 1px } */ h1 { font-size: 40px }"
        decls = scan_css(css)
        assert len(decls) == 1 and decls[0]["value"] == "40px"

    def test_clamp_value_kept_as_text(self):
        css = "h1 { font-size: clamp(2rem, 1rem + 3vw, 3.5rem) }"
        assert scan_css(css)[0]["value"] == "clamp(2rem, 1rem + 3vw, 3.5rem)"

    def test_rules_after_media_still_base_domain(self):
        css = "@media (max-width:600px){h1{font-size:30px}} h2 { font-size: 24px }"
        decls = scan_css(css)
        h2 = [d for d in decls if d["role"] == "h2"][0]
        assert h2["min_width"] == 0.0 and h2["max_width"] == INF

    def test_non_string_raises(self):
        with pytest.raises(ScanError):
            scan_css(None)
        with pytest.raises(ScanError):
            scan_css(12)

    def test_no_fontsize_rules_yields_nothing(self):
        assert scan_css("h1 { color: red; font-weight: 700 }") == []

    def test_nested_media_skipped(self):
        css = ("@media (max-width:900px){ @media (min-width:600px)"
               "{h1{font-size:1px}} h2{font-size:24px} }")
        roles = [d["role"] for d in scan_css(css)]
        assert roles == ["h2"]


# ------------------------------------------------------------------ cascade
class TestCascade:
    def test_later_wins_same_domain(self):
        css = "h1 { font-size: 40px } h1 { font-size: 36px }"
        scales, _ = resolve_scale(scan_css(css), [1440])
        assert scales[1440]["h1"] == "36px"

    def test_media_override_only_inside_envelope(self):
        css = "h1 { font-size: 40px }\n@media (max-width:768px){h1{font-size:30px}}"
        scales, _ = resolve_scale(scan_css(css), [360, 768, 769, 1440])
        assert scales[360]["h1"] == "30px"
        assert scales[768]["h1"] == "30px"      # inclusive bound
        assert scales[769]["h1"] == "40px"
        assert scales[1440]["h1"] == "40px"

    def test_print_block_never_applies(self):
        css = "body { font-size: 16px }\n@media print { body { font-size: 10px } }"
        scales, _ = resolve_scale(scan_css(css), [360, 1440])
        assert scales[360]["body"] == "16px"

    def test_unresolvable_value_reported_not_raised(self):
        css = "h1 { font-size: var(--big) } body { font-size: 16px }"
        scales, unresolved = resolve_scale(scan_css(css), [1440])
        assert "h1" not in scales[1440]
        assert unresolved[0]["role"] == "h1"
        assert unresolved[0]["value"] == "var(--big)"

    def test_bad_breakpoints_rejected(self):
        with pytest.raises(ScanError):
            resolve_scale([], [1440, 1440])
        with pytest.raises(ScanError):
            resolve_scale([], [0])
        with pytest.raises(ScanError):
            resolve_scale([], "360")

    def test_bad_root_px_rejected(self):
        with pytest.raises(ScanError):
            resolve_scale([], [360], root_px=0)

    def test_bool_breakpoint_rejected(self):
        with pytest.raises(ScanError):
            resolve_scale([], [True, 768])


# --------------------------------------------------------------------- html
class TestHtml:
    def test_extract_two_blocks_in_order(self):
        html = ("<html><head><style>h1{font-size:40px}</style>"
                "<style>body{font-size:16px}</style></head><body>"
                "<p>style is not css</p></body></html>")
        blocks = extract_style_blocks(html)
        assert len(blocks) == 2
        assert "40px" in blocks[0] and "16px" in blocks[1]

    def test_case_insensitive_multiline(self):
        html = "<STYLE>\nh1 {\n font-size: 40px;\n}\n</style>"
        assert "font-size" in extract_style_blocks(html)[0]

    def test_non_string_raises(self):
        with pytest.raises(ScanError):
            extract_style_blocks(b"bytes")

    def test_build_scales_multiple_texts_order_across(self):
        a = "h1 { font-size: 40px } body { font-size: 16px }"
        b = "h1 { font-size: 34px }"
        rep = build_scales([a, b], [1440])
        assert rep["scales"][1440]["h1"] == "34px"
        assert rep["counts"]["declarations"] == 3


# ------------------------------------------------------------------- grading
class TestGrade:
    GOOD = {360: {"h1": "30px", "h2": "24px", "body": "16px"},
            768: {"h1": "36px", "h2": "26px", "body": "16px"},
            1440: {"h1": "44px", "h2": "30px", "body": "16px"}}

    def test_clean_scale_ok(self):
        g = grade_scales(self.GOOD, [360, 768, 1440])
        assert g["ok"] and g["counts"]["errors"] == 0
        assert g["counts"]["graded_breakpoints"] == 3

    def test_shrinking_h1_flagged_negative_slope(self):
        bad = {360: {"h1": "40px", "h2": "24px", "body": "16px"},
               768: {"h1": "36px", "h2": "26px", "body": "16px"},
               1440: {"h1": "44px", "h2": "30px", "body": "16px"}}
        g = grade_scales(bad, [360, 768, 1440])
        assert not g["ok"]
        codes = [f["code"] for f in g["slope_findings"]]
        assert codes == [FSR_NEG_SLOPE]
        assert g["counts"]["errors"] >= 1

    def test_body_floor_warning_passes_through(self):
        small = {1440: {"h1": "36px", "h2": "28px", "body": "14px"}}
        g = grade_scales(small, [1440])
        assert g["counts"]["warnings"] == 1

    def test_missing_body_breakpoint_skipped(self):
        g = grade_scales({360: {"h1": "30px"}}, [360])
        assert g["counts"]["graded_breakpoints"] == 0

    def test_non_dict_scales_raises(self):
        with pytest.raises(ScanError):
            grade_scales([("h1", "40px")], [1440])


# ---------------------------------------------------------------- site sweep
def _page(path, css):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"<!doctype html><html><head><style>{css}"
                    "</style></head><body><h1>T</h1></body></html>",
                    encoding="utf-8")


class TestSiteSweep:
    def test_tmp_site_counts_and_findings(self, tmp_path):
        _page(tmp_path / "good.html",
              "body{font-size:16px}h1{font-size:40px}h2{font-size:28px}"
              "@media(max-width:768px){h1{font-size:32px}}")
        _page(tmp_path / "bad.html",
              "body{font-size:16px}h1{font-size:40px}h2{font-size:28px}"
              "@media(max-width:768px){h1{font-size:18px}}")
        rep = scan_site(tmp_path, [360, 768, 1440])
        assert rep["totals"]["pages"] == 2
        bad = [p for p in rep["pages"] if p["path"] == "bad.html"][0]
        assert not bad["grade"]["ok"]
        lines = format_findings(rep)
        assert any("bad.html" in l for l in lines)
        assert not any("good.html" in l for l in lines)

    def test_pages_without_style_skipped(self, tmp_path):
        (tmp_path / "x.html").write_text("<html><body>hi</body></html>")
        rep = scan_site(tmp_path, [360, 1440])
        assert rep["totals"]["pages"] == 0

    def test_missing_root_raises(self, tmp_path):
        with pytest.raises(ScanError):
            scan_site(tmp_path / "nope", [360])

    def test_bad_breakpoints_raise(self, tmp_path):
        _page(tmp_path / "a.html", "body{font-size:16px}")
        with pytest.raises(ScanError):
            scan_site(tmp_path, [1440, 360])

    def test_deterministic_repeat(self, tmp_path):
        _page(tmp_path / "a.html", "body{font-size:16px}h1{font-size:40px}")
        r1 = scan_site(tmp_path, [360, 1440])
        r2 = scan_site(tmp_path, [360, 1440])
        assert r1["totals"] == r2["totals"]


# -------------------------------------------------------------- air-gap laws
class TestAirGap:
    def test_no_l2_leakage_in_module(self):
        import css_font_decl_scan as mod
        import inspect
        src = inspect.getsource(mod)
        for word in ("glassthorn", "GlassThorn", "SOW", "192.168",
                     "probate", "Probate"):
            assert word not in src, word

    def test_public_names(self):
        assert SCHEMA == "l3-portfolio/css-font-decl-scan/v1"
        assert ROLES[:2] == ("h1", "h2") and "body" in ROLES
        assert INF == float("inf")
