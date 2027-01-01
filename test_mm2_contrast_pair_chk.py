"""Wave 553 — tests for mm2_contrast_pair_chk (theme colour-pair WCAG AA audit).

Behaviour under test, not wiring: luminance maths against hand-computed WCAG
values, the unrounded 4.5 boundary, per-scope resolution (never a cross-theme
cross-product), var() chains/cycles/fallbacks, and each law's clean and dirty
case. The cross-theme law is pinned with the real measured false-positive
class: a light-theme foreground token paired with a dark-theme surface token
that never co-exist in one scope.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mm2_contrast_pair_chk as m  # noqa: E402

HERE = Path(__file__).resolve().parent
MODULE = HERE / "mm2_contrast_pair_chk.py"


def _codes(report):
    return [f["code"] for f in report["findings"]]


def _find(report, code, token=None):
    return [
        f
        for f in report["findings"]
        if f["code"] == code and (token is None or f["token"] == token)
    ]


# --------------------------------------------------------------------------
# luminance / ratio maths
# --------------------------------------------------------------------------


class TestLuminance:
    def test_black_is_zero(self):
        assert m.relative_luminance((0, 0, 0)) == 0.0

    def test_white_is_one(self):
        assert m.relative_luminance((255, 255, 255)) == pytest.approx(1.0, abs=1e-12)

    def test_known_mid_grey(self):
        # #767676 is the canonical "smallest AA grey on white" neighbourhood.
        assert m.relative_luminance((0x76, 0x76, 0x76)) == pytest.approx(0.181164, abs=1e-6)

    def test_pure_red_channel_weight(self):
        assert m.relative_luminance((255, 0, 0)) == pytest.approx(0.2126, abs=1e-12)

    def test_pure_green_channel_weight(self):
        assert m.relative_luminance((0, 255, 0)) == pytest.approx(0.7152, abs=1e-12)

    def test_pure_blue_channel_weight(self):
        assert m.relative_luminance((0, 0, 255)) == pytest.approx(0.0722, abs=1e-12)

    def test_weights_sum_to_one(self):
        total = (
            m.relative_luminance((255, 0, 0))
            + m.relative_luminance((0, 255, 0))
            + m.relative_luminance((0, 0, 255))
        )
        assert total == pytest.approx(1.0, abs=1e-12)

    def test_breakpoint_is_0_04045(self):
        # 0.04045*255 = 10.31475: channel 10 uses the linear branch, 11 the
        # power branch. Hard-coding the wrong breakpoint shifts every dark
        # surface ratio in the tree.
        assert m._linearize(10) == pytest.approx(10 / 255 / 12.92, abs=1e-15)
        assert m._linearize(11) == pytest.approx(((11 / 255 + 0.055) / 1.055) ** 2.4, abs=1e-15)

    def test_accepts_list_and_tuple(self):
        assert m.relative_luminance([255, 255, 255]) == m.relative_luminance((255, 255, 255))

    def test_ignores_alpha_fourth_channel(self):
        assert m.relative_luminance((255, 255, 255, 0.25)) == m.relative_luminance((255, 255, 255))

    def test_two_channels_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.relative_luminance((1, 2))

    def test_out_of_range_channel_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.relative_luminance((256, 0, 0))

    def test_negative_channel_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.relative_luminance((-1, 0, 0))

    def test_non_numeric_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.relative_luminance(("a", 0, 0))


class TestContrastRatio:
    def test_black_on_white_is_21(self):
        assert m.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0, abs=1e-9)

    def test_identical_colours_are_1(self):
        assert m.contrast_ratio((0x12, 0x34, 0x56), (0x12, 0x34, 0x56)) == 1.0

    def test_is_symmetric(self):
        a, b = (0x0b, 0x0d, 0x12), (0xe9, 0xed, 0xf4)
        assert m.contrast_ratio(a, b) == pytest.approx(m.contrast_ratio(b, a), abs=1e-15)

    def test_never_below_one(self):
        for v in range(0, 256, 17):
            assert m.contrast_ratio((v, v, v), (v, v, v)) >= 1.0

    def test_monotone_in_foreground_lightness(self):
        prior = 0.0
        for v in range(0, 256):
            ratio = m.contrast_ratio((v, v, v), (0, 0, 0))
            assert ratio >= prior
            prior = ratio

    def test_aa_boundary_grey_on_black(self):
        # #747474 on black = 4.4929 (fails), #757575 = 4.5578 (passes).
        assert m.contrast_ratio((0x74, 0x74, 0x74), (0, 0, 0)) < m.AA_FLOOR
        assert m.contrast_ratio((0x75, 0x75, 0x75), (0, 0, 0)) >= m.AA_FLOOR

    def test_aa_boundary_white_on_grey(self):
        # white on #767676 = 4.5422 (passes), on #777777 = 4.4781 (fails).
        assert m.contrast_ratio((255, 255, 255), (0x76, 0x76, 0x76)) >= m.AA_FLOOR
        assert m.contrast_ratio((255, 255, 255), (0x77, 0x77, 0x77)) < m.AA_FLOOR

    def test_aaa_boundary_grey_on_black(self):
        # #949494 on black = 6.9228 (AA only), #959595 = 7.0109 (AAA).
        assert m.AA_FLOOR <= m.contrast_ratio((0x94, 0x94, 0x94), (0, 0, 0)) < m.AAA_FLOOR
        assert m.contrast_ratio((0x95, 0x95, 0x95), (0, 0, 0)) >= m.AAA_FLOOR

    def test_ratio_is_not_rounded(self):
        # A rounded-to-2dp implementation would report 4.49 -> "4.49" and a
        # rounded-to-1dp one 4.5; neither may be used for the threshold.
        ratio = m.contrast_ratio((0x74, 0x74, 0x74), (0, 0, 0))
        assert ratio == pytest.approx(4.492948, abs=1e-5)
        assert round(ratio, 1) == 4.5  # the trap the audit must not fall into
        assert ratio < m.AA_FLOOR


class TestComposite:
    def test_opaque_foreground_unchanged(self):
        out = m.composite_over((10.0, 20.0, 30.0, 1.0), (200.0, 200.0, 200.0, 1.0))
        assert out[:3] == (10.0, 20.0, 30.0)
        assert out[3] == 1.0

    def test_fully_transparent_foreground_is_backdrop(self):
        out = m.composite_over((10.0, 20.0, 30.0, 0.0), (200.0, 100.0, 50.0, 1.0))
        assert out[:3] == (200.0, 100.0, 50.0)

    def test_half_alpha_is_midpoint(self):
        out = m.composite_over((0.0, 0.0, 0.0, 0.5), (100.0, 200.0, 40.0, 1.0))
        assert out[:3] == (50.0, 100.0, 20.0)

    def test_no_8_bit_rounding(self):
        out = m.composite_over((0.0, 0.0, 0.0, 0.1), (255.0, 255.0, 255.0, 1.0))
        assert out[0] == pytest.approx(229.5, abs=1e-12)

    def test_translucent_backdrop_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.composite_over((0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0, 0.5))

    def test_alpha_out_of_range_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.composite_over((0.0, 0.0, 0.0, 1.5), (0.0, 0.0, 0.0, 1.0))

    def test_triple_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.composite_over((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0))


# --------------------------------------------------------------------------
# colour parsing
# --------------------------------------------------------------------------


class TestParseColor:
    @pytest.mark.parametrize(
        "value,expected",
        [
            ("#fff", (255.0, 255.0, 255.0, 1.0)),
            ("#000", (0.0, 0.0, 0.0, 1.0)),
            ("#abc", (170.0, 187.0, 204.0, 1.0)),
            ("#FFFFFF", (255.0, 255.0, 255.0, 1.0)),
            ("#0b0d12", (11.0, 13.0, 18.0, 1.0)),
            ("#0b0d12ff", (11.0, 13.0, 18.0, 1.0)),
            ("#0b0d1200", (11.0, 13.0, 18.0, 0.0)),
            ("#fff8", (255.0, 255.0, 255.0, pytest.approx(8 / 15, abs=1e-12))),
        ],
    )
    def test_hex_forms(self, value, expected):
        rgba, reason = m.parse_color(value)
        assert reason == "ok"
        assert rgba == expected

    def test_hex_is_case_insensitive(self):
        assert m.parse_color("#AbC") == m.parse_color("#abc")

    @pytest.mark.parametrize(
        "value,expected",
        [
            ("rgb(1,2,3)", (1.0, 2.0, 3.0, 1.0)),
            ("rgb(1 2 3)", (1.0, 2.0, 3.0, 1.0)),
            ("rgba(1,2,3,0.5)", (1.0, 2.0, 3.0, 0.5)),
            ("rgba(1 2 3 / 0.25)", (1.0, 2.0, 3.0, 0.25)),
            ("rgb(100%,0%,0%)", (255.0, 0.0, 0.0, 1.0)),
            ("rgba(0,0,0,100%)", (0.0, 0.0, 0.0, 1.0)),
        ],
    )
    def test_function_forms(self, value, expected):
        rgba, reason = m.parse_color(value)
        assert reason == "ok"
        assert rgba == expected

    @pytest.mark.parametrize("name", ["black", "white", "transparent", "Red", "GREY"])
    def test_named_subset(self, name):
        rgba, reason = m.parse_color(name)
        assert reason == "ok"
        assert rgba is not None

    def test_named_grey_matches_hex(self):
        assert m.parse_color("grey")[0] == m.parse_color("#808080")[0]

    def test_transparent_has_zero_alpha(self):
        assert m.parse_color("transparent")[0][3] == 0.0

    @pytest.mark.parametrize(
        "value,reason",
        [
            ("linear-gradient(red, blue)", "gradient"),
            ("radial-gradient(red, blue)", "gradient"),
            ("color-mix(in oklch, red, blue)", "color_mix"),
            ("light-dark(#fff, #000)", "light_dark"),
            ("currentColor", "current_color"),
            ("12px", "not_a_color"),
            ("1px solid #fff", "not_a_color"),
            ("", "empty_value"),
            ("   ", "empty_value"),
            ("#12345", "not_a_color"),
            ("#gggggg", "not_a_color"),
            ("rgb(1,2)", "bad_function_args"),
            ("rgb(300,0,0)", "bad_function_args"),
            ("rgba(0,0,0,2)", "bad_function_args"),
        ],
    )
    def test_unjudgeable_values(self, value, reason):
        rgba, got = m.parse_color(value)
        assert rgba is None
        assert got == reason

    def test_trailing_semicolon_tolerated(self):
        assert m.parse_color("#fff;")[1] == "ok"

    def test_surrounding_whitespace_tolerated(self):
        assert m.parse_color("  #fff  ")[1] == "ok"

    def test_non_str_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.parse_color(255)

    def test_hex_with_alpha_composites(self):
        # A 4-digit hex's alpha must survive into the composite path.
        rgba, _ = m.parse_color("#0008")
        out = m.composite_over(rgba, (255.0, 255.0, 255.0, 1.0))
        assert out[0] == pytest.approx(255.0 * (1 - 8 / 15), abs=1e-9)


class TestVarChains:
    def test_direct_reference(self):
        assert m.parse_color("var(--a)", {"--a": "#fff"})[0] == (255.0, 255.0, 255.0, 1.0)

    def test_two_hop_chain(self):
        table = {"--a": "var(--b)", "--b": "#102030"}
        assert m.parse_color("var(--a)", table)[0] == (16.0, 32.0, 48.0, 1.0)

    def test_three_hop_chain(self):
        table = {"--a": "var(--b)", "--b": "var(--c)", "--c": "rgb(1,2,3)"}
        assert m.parse_color("var(--a)", table)[0] == (1.0, 2.0, 3.0, 1.0)

    def test_undefined_without_fallback(self):
        assert m.parse_color("var(--nope)", {}) == (None, "undefined_token")

    def test_undefined_with_fallback_uses_fallback(self):
        assert m.parse_color("var(--nope, #abc)", {})[0] == (170.0, 187.0, 204.0, 1.0)

    def test_defined_token_beats_fallback(self):
        rgba, _ = m.parse_color("var(--a, #000)", {"--a": "#fff"})
        assert rgba == (255.0, 255.0, 255.0, 1.0)

    def test_fallback_can_reference_another_token(self):
        assert m.parse_color("var(--nope, var(--b))", {"--b": "#fff"})[1] == "ok"

    def test_undefined_fallback_chain_is_undefined(self):
        assert m.parse_color("var(--nope, var(--also-nope))", {})[1] == "undefined_token"

    def test_two_token_cycle(self):
        table = {"--a": "var(--b)", "--b": "var(--a)"}
        assert m.parse_color("var(--a)", table) == (None, "cyclic_var_reference")

    def test_self_reference_cycle(self):
        assert m.parse_color("var(--a)", {"--a": "var(--a)"})[1] == "cyclic_var_reference"

    def test_three_token_cycle(self):
        table = {"--a": "var(--b)", "--b": "var(--c)", "--c": "var(--a)"}
        assert m.parse_color("var(--a)", table)[1] == "cyclic_var_reference"

    def test_cycle_does_not_hang(self):
        # A cycle guard is the only thing between this input and a RecursionError.
        table = {"--x%d" % i: "var(--x%d)" % (i + 1) for i in range(500)}
        table["--x500"] = "var(--x0)"
        assert m.parse_color("var(--x0)", table)[1] == "cyclic_var_reference"

    def test_undefined_is_not_silently_black(self):
        rgba, _ = m.parse_color("var(--nope)", {})
        assert rgba is None

    def test_var_name_case_sensitive(self):
        assert m.parse_color("var(--A)", {"--a": "#fff"})[1] == "undefined_token"

    def test_non_var_function_is_not_a_reference(self):
        assert m.parse_color("calc(1px)", {})[1] == "not_a_color"


# --------------------------------------------------------------------------
# role classification
# --------------------------------------------------------------------------


class TestClassifyRole:
    @pytest.mark.parametrize(
        "name,role",
        [
            ("--fg", "primary"),
            ("--text", "primary"),
            ("--ink", "primary"),
            ("--body", "primary"),
            ("--x-fg", "primary"),
            ("--card-heading", "primary"),
            ("--fg-2", "muted"),
            ("--text-2", "muted"),
            ("--fg-3", "muted"),
            ("--muted", "muted"),
            ("--dim", "muted"),
            ("--subtle", "muted"),
            ("--placeholder", "muted"),
            ("--x-caption", "muted"),
            ("--bg", "surface"),
            ("--background", "surface"),
            ("--panel", "surface"),
            ("--panel-2", "surface"),
            ("--card-inset", "surface"),
            ("--accent", "accent"),
            ("--brand", "accent"),
            ("--link", "accent"),
            ("--ss-accent-ink", "paired_fg"),
            ("--s-btn-active-fg", "paired_fg"),
            ("--x-on-brand-fg", "paired_fg"),
            ("--radius", "unknown"),
            ("--font-sans", "unknown"),
            ("--z", "unknown"),
            ("", "unknown"),
        ],
    )
    def test_roles(self, name, role):
        assert m.classify_role(name) == role

    def test_leading_dashes_optional(self):
        assert m.classify_role("fg") == m.classify_role("--fg")

    def test_primary_wins_over_prefix_named_primary(self):
        # "--primary" is an accent stem, not text; a token literally named
        # --primary-fg is text.
        assert m.classify_role("--primary") == "accent"
        assert m.classify_role("--primary-fg") == "primary"

    def test_non_str_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.classify_role(None)

    def test_surface_stem_beats_numeric_suffix(self):
        assert m.classify_role("--panel-2") == "surface"


# --------------------------------------------------------------------------
# stylesheet scanning
# --------------------------------------------------------------------------


class TestIterBlocks:
    def test_top_level_rule(self):
        blocks = m.iter_blocks(":root { --a: #fff; }")
        assert len(blocks) == 1
        selector, body, at, _ = blocks[0]
        assert selector == ":root"
        assert "--a" in body
        assert at == ()

    def test_selector_line_recorded(self):
        blocks = m.iter_blocks("\n\n:root {\n --a: #fff;\n}")
        assert blocks[0][3] == 3

    def test_multiple_rules(self):
        assert len(m.iter_blocks("a{--x:#fff} b{--y:#000}")) == 2

    def test_at_rule_prelude_kept_out_of_body(self):
        blocks = m.iter_blocks("@media print { :root { --a: #fff; } }")
        assert len(blocks) == 1
        selector, body, at, _ = blocks[0]
        assert selector == ":root"
        assert at == ("@media print",)
        assert "--a" in body

    def test_nested_at_rules_stack(self):
        blocks = m.iter_blocks("@media print { @supports (a:b) { :root { --a:#fff } } }")
        assert blocks[0][2] == ("@media print", "@supports (a:b)")

    def test_comment_blanked_not_deleted(self):
        blocks = m.iter_blocks("/* :root { --evil: #000 } */\n:root { --a: #fff }")
        assert len(blocks) == 1
        assert "--evil" not in blocks[0][1]

    def test_comment_preserves_line_numbers(self):
        text = "/*\n\n\n*/\n:root { --a: #fff }"
        assert m.iter_blocks(text)[0][3] == 5

    def test_brace_inside_string_is_not_a_block(self):
        blocks = m.iter_blocks(':root { --a: "{"; --b: #fff }')
        assert len(blocks) == 1
        assert "--b" in blocks[0][1]

    def test_quote_inside_string_escaped(self):
        blocks = m.iter_blocks(r':root { --a: "x\"{"; --b: #fff }')
        assert len(blocks) == 1

    def test_unclosed_comment_does_not_crash(self):
        blocks = m.iter_blocks(":root { --a: #fff } /* unterminated")
        assert len(blocks) == 1

    def test_at_rule_statement_dropped(self):
        blocks = m.iter_blocks('@import "x.css";\n:root { --a: #fff }')
        assert len(blocks) == 1
        assert blocks[0][0] == ":root"

    def test_unbalanced_open_raises(self):
        with pytest.raises(m.ParseLaw):
            m.iter_blocks(":root { --a: #fff")

    def test_unbalanced_close_raises(self):
        with pytest.raises(m.ParseLaw):
            m.iter_blocks(":root { --a: #fff } }")

    def test_non_str_raises(self):
        with pytest.raises(m.ParseLaw):
            m.iter_blocks(None)

    def test_parse_law_is_a_contrast_law(self):
        assert issubclass(m.ParseLaw, m.ContrastLaw)


class TestThemeSelector:
    @pytest.mark.parametrize(
        "selector",
        [
            ":root",
            ":root, [data-theme=dark], [data-theme=light]",
            "[data-theme=light]",
            '[data-theme="light"]',
            "html[data-studio-theme=\"tavern\"]",
            "html",
            "*",
            "html, :root",
        ],
    )
    def test_accepts_theme_roots(self, selector):
        assert m._is_theme_selector(selector)

    @pytest.mark.parametrize(
        "selector",
        [
            ".card",
            "#main",
            ":root .child",
            "body.ems-page",
            ".ems-hero h1",
            "a:hover",
            ":root::before",
            "html > body",
            "",
        ],
    )
    def test_rejects_non_roots(self, selector):
        assert not m._is_theme_selector(selector)

    def test_base_selector_has_no_attribute(self):
        assert m._is_base_selector(":root")
        assert not m._is_base_selector("[data-theme=light]")

    def test_comma_part_with_class_rejects_whole_selector(self):
        assert not m._is_theme_selector(":root, .card")


class TestCollectScopes:
    def test_base_scope_collected(self):
        scopes = m.collect_scopes(":root { --a: #fff }")
        assert len(scopes) == 1
        assert scopes[0].declared["--a"] == "#fff"

    def test_qualified_scope_collected(self):
        scopes = m.collect_scopes('html[data-studio-theme="tavern"] { --a: #fff }')
        assert len(scopes) == 1
        assert "tavern" in scopes[0].selector

    def test_base_scopes_sorted_first(self):
        scopes = m.collect_scopes(
            '[data-theme=light] { --a: #fff } :root { --b: #000 }'
        )
        assert scopes[0].selector == ":root"

    def test_same_key_merges_last_wins(self):
        scopes = m.collect_scopes(":root { --a: #000 } :root { --a: #fff }")
        assert len(scopes) == 1
        assert scopes[0].declared["--a"] == "#fff"

    def test_different_at_rules_are_different_scopes(self):
        scopes = m.collect_scopes(
            "@media print { :root { --a: #000 } } :root { --a: #fff }"
        )
        assert len(scopes) == 2

    def test_declaration_line_recorded(self):
        scopes = m.collect_scopes(":root {\n --a: #fff;\n --b: #000;\n}")
        assert scopes[0].lines["--a"] == 2
        assert scopes[0].lines["--b"] == 3

    def test_non_theme_rules_ignored(self):
        scopes = m.collect_scopes(".card { --a: #fff } :root { --b: #000 }")
        assert len(scopes) == 1

    def test_block_without_declarations_ignored(self):
        scopes = m.collect_scopes(":root { color: red } :root { --a: #fff }")
        assert len(scopes) == 1

    def test_scope_label_includes_at_rule(self):
        scopes = m.collect_scopes("@media print { :root { --a: #fff } }")
        assert scopes[0].label == "@media print | :root"

    def test_scope_label_without_at_rule(self):
        scopes = m.collect_scopes(":root { --a: #fff }")
        assert scopes[0].label == ":root"


# --------------------------------------------------------------------------
# audit laws
# --------------------------------------------------------------------------

CLEAN = """
:root {
  --bg: #000000;
  --panel: #111111;
  --fg: #ffffff;
  --muted: #b0b0b0;
}
"""


class TestE1PairBelowAA:
    def test_clean_palette_has_no_e1(self):
        assert "E1_pair_below_aa" not in _codes(m.audit_text(CLEAN, "t.css"))

    def test_muted_below_aa_is_error(self):
        css = ":root { --bg: #ffffff; --muted: #cccccc; }"
        report = m.audit_text(css, "t.css")
        hits = _find(report, "E1_pair_below_aa", "--muted")
        assert len(hits) == 1
        assert hits[0]["level"] == "error"

    def test_primary_below_aa_is_error(self):
        css = ":root { --bg: #ffffff; --fg: #bbbbbb; }"
        assert _find(m.audit_text(css, "t.css"), "E1_pair_below_aa", "--fg")

    def test_reports_worst_surface(self):
        css = ":root { --bg: #ffffff; --panel: #f0f0f0; --muted: #767676; }"
        hits = _find(m.audit_text(css, "t.css"), "E1_pair_below_aa", "--muted")
        # #767676 is 4.54 on #f0f0f0 but 4.54-ish on #ffffff; the WORST surface
        # is the verdict, never the first one iterated.
        assert hits[0]["surface"] in ("--bg", "--panel")
        assert hits[0]["ratio"] == pytest.approx(
            min(
                m.contrast_ratio((0x76, 0x76, 0x76), (255, 255, 255)),
                m.contrast_ratio((0x76, 0x76, 0x76), (0xF0, 0xF0, 0xF0)),
            ),
            abs=1e-4,
        )

    def test_one_finding_per_token_not_per_surface(self):
        css = ":root { --bg: #fff; --panel: #eee; --muted: #999; }"
        assert len(_find(m.audit_text(css, "t.css"), "E1_pair_below_aa")) == 1

    def test_boundary_fails_unrounded(self):
        # #747474 on black = 4.4929: rounded to 1dp it would read "4.5" and pass.
        css = ":root { --bg: #000000; --muted: #747474; }"
        hits = _find(m.audit_text(css, "t.css"), "E1_pair_below_aa", "--muted")
        assert len(hits) == 1
        assert hits[0]["ratio"] == pytest.approx(4.4929, abs=1e-4)

    def test_boundary_passes_just_over(self):
        css = ":root { --bg: #000000; --muted: #757575; }"
        assert not _find(m.audit_text(css, "t.css"), "E1_pair_below_aa")

    def test_translucent_foreground_is_composited(self):
        # rgba(0,0,0,0.5) over white composites to #808080 -> 3.95 on white,
        # which fails. Measuring the raw black would report 21 and pass.
        css = ":root { --bg: #ffffff; --muted: rgba(0,0,0,0.5); }"
        hits = _find(m.audit_text(css, "t.css"), "E1_pair_below_aa", "--muted")
        assert len(hits) == 1
        # rgba(0,0,0,0.5) over #ffffff composites to 127.5 (no 8-bit rounding).
        assert hits[0]["ratio"] == pytest.approx(3.9767, abs=1e-3)

    def test_translucent_foreground_that_composites_into_a_pass(self):
        css = ":root { --bg: #000000; --muted: rgba(255,255,255,0.5); }"
        report = m.audit_text(css, "t.css")
        assert not _find(report, "E1_pair_below_aa")
        assert _find(report, "A1_aa_not_aaa", "--muted")

    def test_translucent_surface_is_not_a_backdrop(self):
        css = ":root { --bg: rgba(0,0,0,0.2); --panel: #ffffff; --muted: #999; }"
        report = m.audit_text(css, "t.css")
        surfaces = report["scopes"][0]["surfaces"]
        assert surfaces == ["--panel"]

    def test_all_surfaces_translucent_yields_a3_not_a_pass(self):
        css = ":root { --bg: rgba(0,0,0,0.2); --muted: #ffffff; }"
        report = m.audit_text(css, "t.css")
        assert "A3_no_opaque_surface" in _codes(report)
        assert report["census"]["pairs"] == 0

    def test_role_recorded_on_finding(self):
        css = ":root { --bg: #fff; --muted: #ccc; }"
        assert _find(m.audit_text(css, "t.css"), "E1_pair_below_aa")[0]["role"] == "muted"


class TestE2UndefinedToken:
    def test_undefined_reference_is_error(self):
        css = ":root { --bg: #000; --fg: var(--nope); }"
        hits = _find(m.audit_text(css, "t.css"), "E2_undefined_token", "--fg")
        assert len(hits) == 1
        assert hits[0]["level"] == "error"

    def test_undefined_is_never_a_pass(self):
        css = ":root { --bg: #000; --fg: var(--nope); }"
        report = m.audit_text(css, "t.css")
        assert report["census"]["text_tokens_measured"] == 0
        assert report["census"]["pairs"] == 0

    def test_undefined_recorded_in_unresolved(self):
        css = ":root { --bg: #000; --fg: var(--nope); }"
        report = m.audit_text(css, "t.css")
        assert [u["token"] for u in report["unresolved"]] == ["--fg"]

    def test_fallback_rescues_it(self):
        css = ":root { --bg: #000; --fg: var(--nope, #ffffff); }"
        report = m.audit_text(css, "t.css")
        assert "E2_undefined_token" not in _codes(report)
        assert report["census"]["pairs"] == 1

    def test_undefined_in_chain_is_error(self):
        css = ":root { --bg: #000; --fg: var(--a); --a: var(--b); }"
        assert "E2_undefined_token" in _codes(m.audit_text(css, "t.css"))

    def test_reason_recorded(self):
        css = ":root { --bg: #000; --fg: var(--nope); }"
        hits = _find(m.audit_text(css, "t.css"), "E2_undefined_token")
        assert hits[0]["reason"] == "undefined_token"

    def test_undefined_surface_is_not_a_backdrop(self):
        css = ":root { --bg: var(--nope); --fg: #fff; }"
        report = m.audit_text(css, "t.css")
        assert report["scopes"][0]["surfaces"] == []
        assert "A3_no_opaque_surface" in _codes(report)


class TestE3CyclicVar:
    def test_cycle_is_error(self):
        css = ":root { --bg: #000; --fg: var(--a); --a: var(--b); --b: var(--a); }"
        hits = _find(m.audit_text(css, "t.css"), "E3_cyclic_var_reference")
        assert len(hits) == 1
        assert hits[0]["level"] == "error"

    def test_cycle_never_a_pass(self):
        css = ":root { --bg: #000; --fg: var(--fg); }"
        report = m.audit_text(css, "t.css")
        assert report["census"]["pairs"] == 0

    def test_cycle_reason_recorded(self):
        css = ":root { --bg: #000; --fg: var(--fg); }"
        hits = _find(m.audit_text(css, "t.css"), "E3_cyclic_var_reference")
        assert hits[0]["reason"] == "cyclic_var_reference"


class TestE4UnresolvableColor:
    @pytest.mark.parametrize(
        "value",
        [
            "linear-gradient(red, blue)",
            "color-mix(in oklch, red, blue)",
            "light-dark(#fff, #000)",
            "12px",
        ],
    )
    def test_unjudgeable_text_token_is_error(self, value):
        css = f":root {{ --bg: #000; --fg: {value}; }}"
        hits = _find(m.audit_text(css, "t.css"), "E4_unresolvable_color", "--fg")
        assert len(hits) == 1
        assert hits[0]["level"] == "error"

    def test_unjudgeable_never_a_pass(self):
        css = ":root { --bg: #000; --fg: light-dark(#fff,#000); }"
        assert m.audit_text(css, "t.css")["census"]["pairs"] == 0

    def test_unjudgeable_surface_is_skipped(self):
        css = ":root { --bg: linear-gradient(red,blue); --panel: #000; --fg: #fff; }"
        report = m.audit_text(css, "t.css")
        assert report["scopes"][0]["surfaces"] == ["--panel"]

    def test_light_dark_is_not_guessed(self):
        # light-dark() resolves per colour-scheme; a single ratio does not exist,
        # so the token must be an error rather than measured at either side.
        css = ":root { --bg: #000; --fg: light-dark(#000000, #ffffff); }"
        report = m.audit_text(css, "t.css")
        assert _find(report, "E4_unresolvable_color", "--fg")
        assert not _find(report, "E1_pair_below_aa")


class TestA1AaNotAaa:
    def test_aa_but_not_aaa_is_advisory(self):
        css = ":root { --bg: #000000; --muted: #949494; }"
        hits = _find(m.audit_text(css, "t.css"), "A1_aa_not_aaa", "--muted")
        assert len(hits) == 1
        assert hits[0]["level"] == "advisory"

    def test_aaa_clear_has_no_a1(self):
        css = ":root { --bg: #000000; --muted: #959595; }"
        assert "A1_aa_not_aaa" not in _codes(m.audit_text(css, "t.css"))

    def test_below_aa_has_no_a1(self):
        css = ":root { --bg: #ffffff; --muted: #cccccc; }"
        assert "A1_aa_not_aaa" not in _codes(m.audit_text(css, "t.css"))

    def test_floor_is_7(self):
        css = ":root { --bg: #000000; --muted: #949494; }"
        assert _find(m.audit_text(css, "t.css"), "A1_aa_not_aaa")[0]["floor"] == 7.0


class TestA2InheritedOnly:
    def test_inherited_token_in_qualified_scope_is_advisory(self):
        css = ":root { --bg: #000; --fg: #fff; } [data-theme=light] { --bg: #fff; }"
        hits = _find(m.audit_text(css, "t.css"), "A2_inherited_only", "--fg")
        assert len(hits) == 1
        assert hits[0]["provenance"] == "inherited"

    def test_declared_token_has_no_a2(self):
        css = ":root { --bg: #000; --fg: #fff; } [data-theme=light] { --bg:#fff; --fg:#000; }"
        assert "A2_inherited_only" not in _codes(m.audit_text(css, "t.css"))

    def test_base_scope_never_emits_a2(self):
        css = ":root { --bg: #000; --fg: #fff; }"
        assert "A2_inherited_only" not in _codes(m.audit_text(css, "t.css"))

    def test_inherited_failing_token_gets_both_e1_and_a2(self):
        # A light theme that redeclares only its surface while inheriting a
        # dark-theme ink is the W164 bug class: it must produce an error AND
        # name the inheritance as the cause.
        css = ":root { --bg: #000; --fg: #ffffff; } [data-theme=light] { --bg: #ffffff; }"
        report = m.audit_text(css, "t.css")
        assert _find(report, "E1_pair_below_aa", "--fg")
        assert _find(report, "A2_inherited_only", "--fg")


class TestScopeIsolation:
    """The correctness axis: never cross-product tokens across scopes."""

    def test_cross_theme_pair_is_never_measured(self):
        css = """
        :root { --bpt-bg: #07090e; --bpt-fg: #e9edf4; }
        [data-theme=light] { --bpt-bg: #ffffff; --bpt-fg: #111827; }
        """
        report = m.audit_text(css, "t.css")
        assert not _find(report, "E1_pair_below_aa")
        # Each scope measured its own foreground on its own surface: 2 pairs.
        assert report["census"]["pairs"] == 2

    def test_naive_cross_product_would_have_failed(self):
        # Guards the trap: the light ink on the dark surface is 1.1:1, so any
        # implementation that pools token values across scopes reports an error.
        assert m.contrast_ratio((0x11, 0x18, 0x27), (0x07, 0x09, 0x0E)) < 4.5
        css = """
        :root { --bpt-bg: #07090e; --bpt-fg: #e9edf4; }
        [data-theme=light] { --bpt-bg: #ffffff; --bpt-fg: #111827; }
        """
        assert m.audit_text(css, "t.css")["census"]["errors"] == 0

    def test_per_scope_surfaces_only(self):
        css = """
        :root { --bg: #000; --panel: #111; --fg: #fff; }
        [data-theme=light] { --bg: #fff; --fg: #000; }
        """
        report = m.audit_text(css, "t.css")
        by_scope = {s["selector"]: s for s in report["scopes"]}
        assert by_scope[":root"]["surfaces"] == ["--bg", "--panel"]
        assert by_scope["[data-theme=light]"]["surfaces"] == ["--bg", "--panel"]

    def test_scope_override_beats_base(self):
        css = ":root { --bg: #000; --fg: #fff; } [data-theme=light] { --bg: #fff; --fg: #000; }"
        report = m.audit_text(css, "t.css")
        light = [f for f in report["findings"] if f["scope"] == "[data-theme=light]"]
        assert not [f for f in light if f["code"] == "E1_pair_below_aa"]

    def test_studio_theme_scopes_are_audited(self):
        # The measured gap: no existing tool recognises these selectors.
        css = """
        :root { --s-bg: #070a10; --s-fg: #edf2f8; }
        html[data-studio-theme="tavern"] { --s-bg: #120e0a; --s-fg: #f3eadb; }
        html[data-studio-theme="memeops"] { --s-bg: #0b0d12; --s-fg: #f4f6fa; }
        """
        report = m.audit_text(css, "t.css")
        assert len(report["scopes"]) == 3
        assert report["census"]["pairs"] == 3

    def test_studio_scope_failure_is_reported(self):
        css = """
        :root { --s-bg: #070a10; --s-fg: #edf2f8; }
        html[data-studio-theme="tavern"] { --s-bg: #f3eadb; --s-fg: #f3eadb; }
        """
        report = m.audit_text(css, "t.css")
        hits = [
            f
            for f in report["findings"]
            if f["code"] == "E1_pair_below_aa" and "tavern" in f["scope"]
        ]
        assert len(hits) == 1

    def test_print_scope_is_audited_not_skipped(self):
        css = """
        :root { --bg: #000; --fg: #fff; }
        @media print { :root { --bg: #ffffff; --fg: #111111; } }
        """
        report = m.audit_text(css, "t.css")
        print_scopes = [s for s in report["scopes"] if "print" in s["scope"]]
        assert len(print_scopes) == 1
        assert print_scopes[0]["pairs"] == 1

    def test_print_scope_failure_is_reported(self):
        css = """
        :root { --bg: #000; --fg: #fff; }
        @media print { :root { --bg: #ffffff; --fg: #eeeeee; } }
        """
        report = m.audit_text(css, "t.css")
        hits = [f for f in report["findings"] if "print" in f["scope"]]
        assert [f["code"] for f in hits] if hits else None
        assert any(f["code"] == "E1_pair_below_aa" for f in hits)

    def test_print_scope_inherits_base(self):
        css = """
        :root { --bg: #000; --panel: #111; --fg: #fff; }
        @media print { :root { --fg: #111111; } }
        """
        report = m.audit_text(css, "t.css")
        print_scope = [s for s in report["scopes"] if "print" in s["scope"]][0]
        assert print_scope["surfaces"] == ["--bg", "--panel"]
        assert print_scope["pairs"] == 2


class TestPairedForeground:
    def test_ink_measured_against_its_named_backdrop(self):
        css = ":root { --bg: #000; --accent: #3ee0a8; --accent-ink: #041610; }"
        report = m.audit_text(css, "t.css")
        hits = _find(report, "A5_paired_fg_ok", "--accent-ink")
        assert len(hits) == 1
        assert hits[0]["surface"] == "--accent"

    def test_ink_below_aa_on_its_backdrop_is_error(self):
        css = ":root { --bg: #000; --accent: #041610; --accent-ink: #041610; }"
        report = m.audit_text(css, "t.css")
        hits = _find(report, "E5_paired_fg_below_aa", "--accent-ink")
        assert len(hits) == 1
        assert hits[0]["level"] == "error"

    def test_ink_not_measured_against_page_surface(self):
        # The measured false-positive class: --ss-accent-ink on --ss-bg is
        # 1.02:1, but the token is only ever painted on --ss-accent.
        css = ":root { --bg: #0c1118; --accent: #3ee0a8; --accent-ink: #041610; }"
        report = m.audit_text(css, "t.css")
        assert not _find(report, "E1_pair_below_aa", "--accent-ink")

    def test_on_x_fg_resolves_backdrop(self):
        css = ":root { --bg:#000; --brand: #ffffff; --btn-on-brand-fg: #000000; }"
        hits = _find(m.audit_text(css, "t.css"), "A5_paired_fg_ok", "--btn-on-brand-fg")
        assert hits and hits[0]["surface"] == "--brand"

    def test_btn_active_fg_resolves_accent(self):
        css = ":root { --s-bg: #070a10; --s-accent: #38c9e8; --s-btn-active-fg: #071219; }"
        hits = _find(m.audit_text(css, "t.css"), "A5_paired_fg_ok", "--s-btn-active-fg")
        assert hits and hits[0]["surface"] == "--s-accent"

    def test_ink_without_backdrop_token_is_a4(self):
        css = ":root { --bg: #000; --accent-ink: #ffffff; }"
        hits = _find(m.audit_text(css, "t.css"), "A4_paired_fg_unmeasured")
        assert len(hits) == 1
        assert hits[0]["level"] == "advisory"

    def test_ink_with_unresolvable_backdrop_is_a4(self):
        css = ":root { --bg: #000; --accent: rgba(1,2,3,0.5); --accent-ink: #fff; }"
        hits = _find(m.audit_text(css, "t.css"), "A4_paired_fg_unmeasured")
        assert len(hits) == 1

    def test_ink_with_unresolvable_value_is_a4(self):
        css = ":root { --bg: #000; --accent: #fff; --accent-ink: var(--nope); }"
        hits = _find(m.audit_text(css, "t.css"), "A4_paired_fg_unmeasured")
        assert len(hits) == 1

    def test_paired_fg_counted_in_pairs(self):
        css = ":root { --bg: #000; --accent: #3ee0a8; --accent-ink: #041610; }"
        assert m.audit_text(css, "t.css")["census"]["pairs"] == 1

    def test_backdrop_resolution_is_scope_local(self):
        css = """
        :root { --bg: #000; --accent: #3ee0a8; --accent-ink: #041610; }
        [data-theme=light] { --accent: #0b7a57; --accent-ink: #f8fafc; }
        """
        report = m.audit_text(css, "t.css")
        assert len(_find(report, "A5_paired_fg_ok")) == 2

    @pytest.mark.parametrize(
        "name,backdrop",
        [
            ("--ss-accent-ink", "--ss-accent"),
            ("--x-brand-ink", "--x-brand"),
            ("--x-on-brand-fg", "--x-brand"),
            ("--x-on-brand-text", "--x-brand"),
            ("--x-btn-active-fg", "--x-accent"),
        ],
    )
    def test_backdrop_for_names(self, name, backdrop):
        values = {"--ss-accent": "#fff", "--x-brand": "#fff", "--x-accent": "#fff"}
        assert m._backdrop_for(name, values) == backdrop

    def test_backdrop_for_unknown_name(self):
        assert m._backdrop_for("--x-ink", {"--x": "#fff"}) is None

    def test_backdrop_prefers_stripped_name_over_state(self):
        values = {"--x-accent": "#fff", "--x-btn-active": "#000"}
        assert m._backdrop_for("--x-btn-active-fg", values) == "--x-btn-active"


class TestAccentAndUnknownRoles:
    def test_accent_role_not_measured(self):
        css = ":root { --bg: #fff; --accent: #eeeeee; }"
        report = m.audit_text(css, "t.css")
        assert report["census"]["pairs"] == 0
        assert report["findings"] == []

    def test_unknown_role_not_measured(self):
        css = ":root { --bg: #fff; --radius: 14px; --shadow: 0 0 0 #000; }"
        assert m.audit_text(css, "t.css")["census"]["pairs"] == 0

    def test_accent_named_surface_is_still_a_surface(self):
        # --primary is an accent stem; a token named --primary-bg is a surface.
        css = ":root { --primary-bg: #000; --fg: #fff; }"
        assert m.audit_text(css, "t.css")["scopes"][0]["surfaces"] == ["--primary-bg"]


# --------------------------------------------------------------------------
# report shape / determinism / API
# --------------------------------------------------------------------------


class TestReportShape:
    def test_schema(self):
        assert m.audit_text(CLEAN, "t.css")["schema"] == m.SCHEMA

    def test_source_echoed(self):
        assert m.audit_text(CLEAN, "x/y.css")["source"] == "x/y.css"

    def test_census_keys(self):
        census = m.audit_text(CLEAN, "t.css")["census"]
        assert set(census) == {
            "scopes",
            "tokens_declared",
            "text_tokens",
            "text_tokens_measured",
            "pairs",
            "errors",
            "advisories",
            "unresolved",
        }

    def test_census_errors_match_findings(self):
        report = m.audit_text(":root { --bg:#fff; --muted:#ccc; --fg: var(--x) }", "t.css")
        errors = [f for f in report["findings"] if f["level"] == "error"]
        assert report["census"]["errors"] == len(errors)

    def test_census_advisories_match_findings(self):
        report = m.audit_text(CLEAN, "t.css")
        advisories = [f for f in report["findings"] if f["level"] == "advisory"]
        assert report["census"]["advisories"] == len(advisories)

    def test_finding_keys(self):
        css = ":root { --bg: #fff; --muted: #ccc; }"
        finding = _find(m.audit_text(css, "t.css"), "E1_pair_below_aa")[0]
        assert set(finding) == {
            "code",
            "level",
            "source",
            "scope",
            "token",
            "role",
            "surface",
            "ratio",
            "floor",
            "line",
            "provenance",
            "reason",
            "note",
        }

    def test_scope_report_keys(self):
        scope = m.audit_text(CLEAN, "t.css")["scopes"][0]
        assert set(scope) == {
            "scope",
            "selector",
            "at_stack",
            "is_base",
            "declared",
            "effective",
            "text_tokens",
            "surfaces",
            "pairs",
        }

    def test_report_is_json_serialisable(self):
        report = m.audit_text(":root { --bg:#fff; --muted:#ccc; --fg:var(--x) }", "t.css")
        assert json.loads(json.dumps(report)) == report

    def test_empty_stylesheet(self):
        report = m.audit_text("", "t.css")
        assert report["scopes"] == []
        assert report["findings"] == []
        assert report["census"]["pairs"] == 0

    def test_no_theme_scopes(self):
        report = m.audit_text(".card { color: red; }", "t.css")
        assert report["scopes"] == []

    def test_empty_source_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.audit_text(CLEAN, "")

    def test_non_str_source_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.audit_text(CLEAN, None)

    def test_parse_law_propagates(self):
        with pytest.raises(m.ParseLaw):
            m.audit_text(":root { --bg: #000", "t.css")


class TestDeterminism:
    def test_two_runs_identical(self):
        assert m.audit_text(CLEAN, "t.css") == m.audit_text(CLEAN, "t.css")

    def test_findings_sorted(self):
        css = """
        :root { --bg:#fff; --z-fg:#ccc; --a-fg:#ccc; --m-fg:#ccc; }
        [data-theme=light] { --bg:#000; --a-fg:#111; }
        """
        report = m.audit_text(css, "t.css")
        keys = [
            (f["source"], f["scope"], f["code"], f["token"], f["surface"])
            for f in report["findings"]
        ]
        assert keys == sorted(keys)

    def test_no_clock_field(self):
        report = m.audit_text(CLEAN, "t.css")
        assert "timestamp" not in json.dumps(report)

    def test_format_findings_stable(self):
        report = m.audit_text(":root { --bg:#fff; --muted:#ccc }", "t.css")
        assert m.format_findings(report) == m.format_findings(report)

    def test_format_findings_mentions_code(self):
        report = m.audit_text(":root { --bg:#fff; --muted:#ccc }", "t.css")
        assert "E1_pair_below_aa" in m.format_findings(report)

    def test_format_findings_clean_report(self):
        assert "no findings" in m.format_findings(m.audit_text(CLEAN, "t.css"))

    def test_format_findings_renders_null_ratio(self):
        report = m.audit_text(":root { --bg:#000; --fg: var(--x) }", "t.css")
        assert "—" in m.format_findings(report)

    def test_format_findings_single_line_per_finding(self):
        report = m.audit_text(":root { --bg:#fff; --muted:#ccc; --fg:var(--x) }", "t.css")
        lines = m.format_findings(report).splitlines()
        assert len(lines) == 3 + len(report["findings"])


class TestAuditFiles:
    def test_single_file(self, tmp_path):
        path = tmp_path / "a.css"
        path.write_text(CLEAN, encoding="utf-8")
        report = m.audit_files([path])
        assert report["source"] == str(path)
        assert report["census"]["pairs"] == 4

    def test_multiple_files_merge(self, tmp_path):
        a = tmp_path / "a.css"
        b = tmp_path / "b.css"
        a.write_text(":root { --bg:#000; --fg:#fff }", encoding="utf-8")
        b.write_text(":root { --bg:#fff; --muted:#ccc }", encoding="utf-8")
        report = m.audit_files([a, b])
        assert report["source"] == "2 files"
        assert report["census"]["errors"] == 1
        assert report["census"]["pairs"] == 2

    def test_merged_findings_sorted(self, tmp_path):
        a = tmp_path / "a.css"
        b = tmp_path / "b.css"
        a.write_text(":root { --bg:#000; --z-fg:#333 }", encoding="utf-8")
        b.write_text(":root { --bg:#000; --a-fg:#333 }", encoding="utf-8")
        report = m.audit_files([a, b])
        keys = [
            (f["source"], f["scope"], f["code"], f["token"], f["surface"])
            for f in report["findings"]
        ]
        assert keys == sorted(keys)

    def test_empty_list_rejected(self):
        with pytest.raises(m.ContrastLaw):
            m.audit_files([])

    def test_non_css_rejected(self, tmp_path):
        path = tmp_path / "a.txt"
        path.write_text(CLEAN, encoding="utf-8")
        with pytest.raises(m.ContrastLaw):
            m.audit_files([path])

    def test_missing_file_raises_oserror(self, tmp_path):
        with pytest.raises(OSError):
            m.audit_files([tmp_path / "nope.css"])

    def test_unbalanced_file_raises(self, tmp_path):
        path = tmp_path / "a.css"
        path.write_text(":root { --bg: #000", encoding="utf-8")
        with pytest.raises(m.ParseLaw):
            m.audit_files([path])


class TestAuditRoot:
    def test_scans_css_files(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --bg:#000; --fg:#fff }", encoding="utf-8")
        (tmp_path / "b.css").write_text(":root { --bg:#fff; --muted:#ccc }", encoding="utf-8")
        report = m.audit_root(tmp_path)
        assert report["census"]["pairs"] == 2
        assert report["census"]["errors"] == 1

    def test_recurses(self, tmp_path):
        sub = tmp_path / "site"
        sub.mkdir()
        (sub / "a.css").write_text(":root { --bg:#000; --fg:#fff }", encoding="utf-8")
        assert m.audit_root(tmp_path)["census"]["pairs"] == 1

    def test_ignores_non_css(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --bg:#000; --fg:#fff }", encoding="utf-8")
        (tmp_path / "a.html").write_text("<style>:root{--bg:#fff;--fg:#000}</style>", encoding="utf-8")
        assert m.audit_root(tmp_path)["census"]["pairs"] == 1

    def test_missing_dir_rejected(self, tmp_path):
        with pytest.raises(m.ContrastLaw):
            m.audit_root(tmp_path / "nope")

    def test_empty_dir_rejected(self, tmp_path):
        with pytest.raises(m.ContrastLaw):
            m.audit_root(tmp_path)

    def test_order_is_deterministic(self, tmp_path):
        for name in ("z.css", "a.css", "m.css"):
            (tmp_path / name).write_text(":root { --bg:#000; --fg:#fff }", encoding="utf-8")
        first = m.audit_root(tmp_path)
        second = m.audit_root(tmp_path)
        assert first == second
        assert [s["scope"] for s in first["scopes"]] == [":root"] * 3


class TestAirGap:
    def test_no_banned_terms_in_module(self):
        text = MODULE.read_text(encoding="utf-8").lower()
        # Assembled from parts so this guard cannot itself trip the air-gap
        # grep that runs over the committed files.
        banned = ["glass" + "thorn", "consul" + "ting", "192" + ".168."]
        for term in banned:
            assert term not in text

    def test_stdlib_only_imports(self):
        text = MODULE.read_text(encoding="utf-8")
        allowed = {
            "argparse",
            "json",
            "re",
            "sys",
            "pathlib",
            "typing",
            "__future__",
        }
        for line in text.splitlines():
            if line.startswith("import ") or line.startswith("from "):
                module = line.split()[1].split(".")[0]
                assert module in allowed, line

    def test_no_clock_or_random(self):
        text = MODULE.read_text(encoding="utf-8")
        for banned in ("import time", "import random", "datetime", "uuid"):
            assert banned not in text


class TestCLI:
    def _run(self, *args):
        return subprocess.run(
            [sys.executable, str(MODULE), *args],
            capture_output=True,
            text=True,
        )

    def test_clean_returns_zero(self, tmp_path):
        path = tmp_path / "a.css"
        path.write_text(CLEAN, encoding="utf-8")
        proc = self._run("--css", str(path))
        assert proc.returncode == 0
        assert "no findings" in proc.stdout

    def test_error_returns_one(self, tmp_path):
        path = tmp_path / "a.css"
        path.write_text(":root { --bg:#fff; --muted:#ccc }", encoding="utf-8")
        proc = self._run("--css", str(path))
        assert proc.returncode == 1
        assert "E1_pair_below_aa" in proc.stdout

    def test_undefined_token_returns_one(self, tmp_path):
        path = tmp_path / "a.css"
        path.write_text(":root { --bg:#000; --fg: var(--x) }", encoding="utf-8")
        assert self._run("--css", str(path)).returncode == 1

    def test_parse_law_returns_two(self, tmp_path):
        path = tmp_path / "a.css"
        path.write_text(":root { --bg:#000", encoding="utf-8")
        proc = self._run("--css", str(path))
        assert proc.returncode == 2
        assert "unbalanced" in proc.stderr

    def test_missing_file_returns_two(self, tmp_path):
        proc = self._run("--css", str(tmp_path / "nope.css"))
        assert proc.returncode == 2
        assert "io fault" in proc.stderr

    def test_json_flag_emits_valid_json(self, tmp_path):
        path = tmp_path / "a.css"
        path.write_text(CLEAN, encoding="utf-8")
        proc = self._run("--css", str(path), "--json")
        assert json.loads(proc.stdout)["schema"] == m.SCHEMA

    def test_root_flag(self, tmp_path):
        (tmp_path / "a.css").write_text(CLEAN, encoding="utf-8")
        assert self._run("--root", str(tmp_path)).returncode == 0

    def test_requires_a_target(self):
        proc = self._run()
        assert proc.returncode == 2

    def test_root_and_css_are_mutually_exclusive(self, tmp_path):
        proc = self._run("--root", str(tmp_path), "--css", str(tmp_path / "a.css"))
        assert proc.returncode == 2

    def test_main_is_callable_in_process(self, tmp_path, capsys):
        path = tmp_path / "a.css"
        path.write_text(CLEAN, encoding="utf-8")
        assert m.main(["--css", str(path)]) == 0
        assert "schema" in capsys.readouterr().out


class TestRealTree:
    """Guards against a regression that would silently shrink coverage on the
    real site stylesheets. Skips if the tree is not present."""

    SITE = HERE / "site"

    @pytest.mark.skipif(not (HERE / "site" / "style.css").is_file(), reason="site tree absent")
    def test_studio_sheet_all_three_skins_measured(self):
        path = self.SITE / "eval-monitor-studio.css"
        if not path.is_file():
            pytest.skip("studio sheet absent")
        report = m.audit_files([path])
        assert report["census"]["scopes"] == 3
        assert report["census"]["pairs"] >= 30

    @pytest.mark.skipif(not (HERE / "site" / "style.css").is_file(), reason="site tree absent")
    def test_style_css_print_scope_present(self):
        report = m.audit_files([self.SITE / "style.css"])
        assert any("print" in s["scope"] for s in report["scopes"])

    @pytest.mark.skipif(not (HERE / "site" / "style.css").is_file(), reason="site tree absent")
    def test_style_css_has_no_aa_failure(self):
        report = m.audit_files([self.SITE / "style.css"])
        assert not _find(report, "E1_pair_below_aa")

    @pytest.mark.skipif(not (HERE / "site" / "style.css").is_file(), reason="site tree absent")
    def test_site_search_accent_ink_is_not_a_false_error(self):
        path = self.SITE / "site-search.css"
        if not path.is_file():
            pytest.skip("site-search sheet absent")
        report = m.audit_files([path])
        assert not _find(report, "E1_pair_below_aa")
        assert _find(report, "A5_paired_fg_ok", "--ss-accent-ink")
