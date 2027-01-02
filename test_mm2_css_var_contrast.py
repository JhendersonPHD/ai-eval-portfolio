#!/usr/bin/env python3
"""Behaviour tests for mm2_css_var_contrast (Wave 564).

Scope: consumer-visible behaviour — the ratio maths, the cascade model, the
pairing rules, and every law code. No wiring, no source-text assertions.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mm2_css_var_contrast import (  # noqa: E402
    AA_LARGE,
    AA_NORMAL,
    AA_UI,
    RGBA,
    _split_background,
    audit,
    audit_documents,
    classify_token_roles,
    composite_over,
    contrast_ratio,
    effective_backdrop,
    extract_style_blocks,
    load_rules,
    main,
    parse_color,
    parse_css,
    painted_foregrounds,
    relative_luminance,
    resolve_token,
    scope_layers,
    specificity,
    strip_comments,
)


# --------------------------------------------------------------------------
# WCAG maths
# --------------------------------------------------------------------------
def test_white_on_black_is_exactly_21():
    assert contrast_ratio(RGBA(255, 255, 255), RGBA(0, 0, 0)) == pytest.approx(21.0)


def test_identical_colours_ratio_is_one():
    c = RGBA(18, 52, 86)
    assert contrast_ratio(c, c) == pytest.approx(1.0)


def test_ratio_is_symmetric():
    a, b = RGBA(230, 237, 247), RGBA(13, 20, 34)
    assert contrast_ratio(a, b) == pytest.approx(contrast_ratio(b, a))


def test_relative_luminance_endpoints():
    assert relative_luminance(RGBA(0, 0, 0)) == pytest.approx(0.0)
    assert relative_luminance(RGBA(255, 255, 255)) == pytest.approx(1.0)


def test_luminance_uses_the_normative_04045_breakpoint():
    """Channel 10/255 = 0.0392 is BELOW 0.04045, so it takes the linear branch.

    The legacy 0.03928 boundary would route it identically for every 8-bit
    value; this pins the normative constant so a future edit to 0.03928 is a
    visible change, not a silent one.
    """
    c = 10 / 255.0
    assert c <= 0.04045
    assert relative_luminance(RGBA(10, 10, 10)) == pytest.approx(c / 12.92)


def test_luminance_coefficients_weight_green_most():
    """A pure green channel dominates a pure red one, which dominates blue."""
    g = relative_luminance(RGBA(0, 255, 0))
    r = relative_luminance(RGBA(255, 0, 0))
    b = relative_luminance(RGBA(0, 0, 255))
    assert g > r > b


def test_threshold_compares_unrounded_ratio():
    """A pair at 4.4994 must fail 4.5 even though it displays as 4.50."""
    css = """
    :root { --bg: #000000; --fg: #607b60; }
    body { background: var(--bg); color: var(--fg); }
    """
    rep = audit(parse_css(css, "t.css"), emit_advisories=False)
    assert len(rep.pairs) == 1
    pair = rep.pairs[0]
    assert pair.ratio < AA_NORMAL
    assert round(pair.ratio, 2) == 4.50
    assert pair.passed is False
    assert {f.code for f in rep.errors} == {"C1"}


# --------------------------------------------------------------------------
# colour parsing
# --------------------------------------------------------------------------
@pytest.mark.parametrize("text,expected", [
    ("#fff", (255, 255, 255, 1.0)),
    ("#000000", (0, 0, 0, 1.0)),
    ("#0d1422", (13, 20, 34, 1.0)),
    ("rgb(13, 20, 34)", (13, 20, 34, 1.0)),
    ("rgb(13 20 34)", (13, 20, 34, 1.0)),
    ("rgba(230, 237, 247, 0.10)", (230, 237, 247, 0.10)),
    ("rgb(230 237 247 / 10%)", (230, 237, 247, 0.10)),
    ("hsl(0, 100%, 50%)", (255, 0, 0, 1.0)),
    ("hsl(120 100% 50%)", (0, 255, 0, 1.0)),
    ("white", (255, 255, 255, 1.0)),
    ("transparent", (0, 0, 0, 0.0)),
])
def test_parse_color_accepts(text, expected):
    got = parse_color(text)
    assert got is not None
    assert (got.r, got.g, got.b) == expected[:3]
    assert got.a == pytest.approx(expected[3])


def test_eight_digit_hex_carries_alpha():
    got = parse_color("#0d1422ff")
    assert got is not None
    assert (got.r, got.g, got.b, got.a) == (13, 20, 34, 1.0)


@pytest.mark.parametrize("text", [
    "color-mix(in srgb, #fff 50%, #000)",
    "light-dark(#111, #eee)",
    "currentColor",
    "inherit",
    "oklch(0.7 0.1 200)",
    "linear-gradient(#fff, #000)",
    "var(--x)",
    "",
    "#12345",
])
def test_parse_color_refuses_unresolvable(text):
    assert parse_color(text) is None


def test_alpha_composite_over_backdrop():
    """A 10%-alpha white over a dark backdrop stays dark, not white."""
    out = composite_over(RGBA(230, 237, 247, 0.10), RGBA(13, 20, 34, 1.0))
    assert out.opaque
    assert out.r < 60 and out.g < 60 and out.b < 60


def test_fully_transparent_top_yields_backdrop():
    bottom = RGBA(13, 20, 34, 1.0)
    assert composite_over(RGBA(255, 255, 255, 0.0), bottom) == bottom


def test_opaque_top_ignores_backdrop():
    out = composite_over(RGBA(255, 255, 255, 1.0), RGBA(13, 20, 34, 1.0))
    assert (out.r, out.g, out.b, out.a) == (255, 255, 255, 1.0)


# --------------------------------------------------------------------------
# CSS parsing
# --------------------------------------------------------------------------
def test_style_blocks_report_html_relative_lines():
    """The offset is the line the ``<style>`` tag sits on (1-based)."""
    html = "<html>\n<head>\n<style>\n.a { color: red; }\n</style>\n</head></html>"
    blocks = extract_style_blocks(html)
    assert len(blocks) == 1
    assert blocks[0][1] == 3


def test_style_block_without_text_css_type_is_still_read():
    html = "<style>.a{color:red}</style>"
    assert len(extract_style_blocks(html)) == 1


def test_comments_are_not_declarations():
    rules = parse_css("/* --dead: #fff; */ :root { --live: #000; }", "t.css")
    decls = {k for r in rules for k in r.decls}
    assert "--live" in decls
    assert "--dead" not in decls


def test_nested_media_block_keeps_its_prelude():
    rules = parse_css("@media (prefers-color-scheme: dark) { :root { --bg: #000; } }",
                      "t.css")
    assert len(rules) == 1
    assert rules[0].theme == "dark"
    assert "prefers-color-scheme" in rules[0].media


def test_keyframes_do_not_contribute_tokens():
    rules = parse_css("@keyframes spin { from { --x: #fff; } } :root { --y: #000; }",
                      "t.css")
    assert {k for r in rules for k in r.decls} == {"--y"}


def test_data_theme_attribute_becomes_the_rule_theme():
    rules = parse_css('[data-theme="light"] { --bg: #fff; }', "t.css")
    assert rules[0].theme == "light"


def test_specificity_orders_id_above_class_above_element():
    assert specificity("#a") > specificity(".b")
    assert specificity(".b") > specificity("div")
    assert specificity("div.b") > specificity(".b")


def test_declaration_value_keeps_inner_commas():
    rules = parse_css(":root { --c: rgba(1, 2, 3, 0.5); }", "t.css")
    assert rules[0].decls["--c"] == "rgba(1, 2, 3, 0.5)"


# --------------------------------------------------------------------------
# cascade model
# --------------------------------------------------------------------------
def test_later_declaration_of_equal_specificity_wins():
    rules = parse_css(":root { --c: #000; } :root { --c: #fff; }", "t.css")
    chain = scope_layers(rules[1], rules)
    assert resolve_token("--c", chain)[0] == "#fff"


def test_higher_specificity_beats_later_source_order():
    rules = parse_css("#a { --c: #000; } .b { --c: #fff; }", "t.css")
    chain = scope_layers(rules[0], rules)
    assert resolve_token("--c", chain)[0] == "#000"


def test_other_theme_never_leaks_into_a_scope():
    rules = parse_css(
        ':root { --c: #000; } [data-theme="light"] { --c: #fff; }', "t.css")
    dark_chain = scope_layers(rules[0], rules)
    assert resolve_token("--c", dark_chain)[0] == "#000"


def test_theme_scope_inherits_base_tokens_it_does_not_redefine():
    rules = parse_css(
        ':root { --bg: #000; --fg: #fff; } [data-theme="light"] { --bg: #fff; }',
        "t.css")
    light = [r for r in rules if r.theme == "light"][0]
    chain = scope_layers(light, rules)
    assert resolve_token("--bg", chain)[0] == "#fff"
    assert resolve_token("--fg", chain)[0] == "#fff"


def test_whole_value_var_alias_resolves():
    rules = parse_css(":root { --fg: #abc; --alias: var(--fg); }", "t.css")
    chain = scope_layers(rules[0], rules)
    assert resolve_token("--alias", chain)[0] == "#abc"


def test_embedded_var_is_not_substituted():
    """Substituting the inner token would report a ratio nobody painted."""
    rules = parse_css(
        ":root { --fg: #abc; --mixed: color-mix(in srgb, var(--fg) 50%, #000); }",
        "t.css")
    chain = scope_layers(rules[0], rules)
    val, reason = resolve_token("--mixed", chain)
    assert val is None
    assert reason == "embedded-var"


def test_var_fallback_is_used_when_the_token_is_undeclared():
    rules = parse_css(":root { --c: var(--missing, #123456); }", "t.css")
    chain = scope_layers(rules[0], rules)
    assert resolve_token("--c", chain)[0] == "#123456"


def test_var_cycle_is_reported_not_looped():
    rules = parse_css(":root { --a: var(--b); --b: var(--a); }", "t.css")
    chain = scope_layers(rules[0], rules)
    val, reason = resolve_token("--a", chain)
    assert val is None
    assert "cycle" in reason or "undeclared" in reason


def test_unrelated_sibling_layer_does_not_feed_a_scope():
    """Specificity is not ancestry: .filter must not lend .header its backdrop."""
    rules = parse_css(
        "body { background: #000; } .filter { background: #fff; } .header { color: #fff; }",
        "t.css")
    header = [r for r in rules if r.selectors == (".header",)][0]
    chain = scope_layers(header, rules)
    backdrop, _ = effective_backdrop(chain)
    assert backdrop == "#000"


def test_descendant_scope_inherits_its_ancestor_backdrop():
    rules = parse_css(
        ".card { background: #142033; } .card h3 { color: #fff; }", "t.css")
    h3 = [r for r in rules if r.selectors == (".card h3",)][0]
    chain = scope_layers(h3, rules)
    assert effective_backdrop(chain)[0] == "#142033"


def test_print_media_never_pairs_with_a_screen_scope():
    rules = parse_css(
        "body { background: #000; } @media print { body { background: #fff; } }",
        "t.css")
    screen = [r for r in rules if not r.media][0]
    chain = scope_layers(screen, rules)
    assert effective_backdrop(chain)[0] == "#000"


def test_backdrop_prefers_background_color_over_the_shorthand():
    rules = parse_css(".a { background: url(x.png); background-color: #123; }",
                      "t.css")
    chain = scope_layers(rules[0], rules)
    assert effective_backdrop(chain)[0] == "#123"


def test_last_backdrop_in_cascade_order_wins():
    rules = parse_css("body { background: #000; } .card { background: #fff; }",
                      "t.css")
    card = [r for r in rules if r.selectors == (".card",)][0]
    chain = scope_layers(card, rules)
    assert effective_backdrop(chain)[0] == "#fff"


# --------------------------------------------------------------------------
# roles and pairing
# --------------------------------------------------------------------------
def test_role_comes_from_usage_not_from_the_token_name():
    """--obsidian reads like a background but is painted as a foreground."""
    rules = parse_css(":root { --obsidian: #a882ff; } a { color: var(--obsidian); }",
                      "t.css")
    assert classify_token_roles(rules)["--obsidian"] == {"fg"}


def test_unpainted_token_is_never_measured():
    """A token that merely exists in the scope must not become a pair."""
    rules = parse_css(
        ":root { --bg: #000; --used: #fff; --unused: #111; }"
        "body { background: var(--bg); color: var(--used); }", "t.css")
    rep = audit(rules, emit_advisories=False)
    assert [p.fg_token for p in rep.pairs] == ["--used"]


def test_inherited_color_is_overridden_by_a_nearer_declaration():
    rules = parse_css(
        ":root { --bg: #000; --a: #fff; --b: #eee; }"
        "body { background: var(--bg); color: var(--a); }"
        ".x { color: var(--b); }", "t.css")
    rep = audit(rules, emit_advisories=False)
    x_pairs = [p for p in rep.pairs if p.scope == ".x"]
    assert [p.fg_token for p in x_pairs] == ["--b"]


def test_hardcoded_literal_foreground_is_measured():
    rules = parse_css(
        ":root { --bg: #0d1422; }"
        ".soft { background: var(--bg); color: rgba(230,237,247,0.10); }",
        "t.css")
    rep = audit(rules, emit_advisories=False)
    soft = [p for p in rep.pairs if p.scope == ".soft"]
    assert len(soft) == 1
    assert soft[0].fg_token is None
    assert soft[0].passed is False


def test_border_longhand_paints_a_ui_pair_but_the_shorthand_does_not():
    rules = parse_css(
        ":root { --bg: #000; --line: #333; }"
        ".a { background: var(--bg); border-color: var(--line); }"
        ".b { background: var(--bg); border: 1px solid var(--line); }", "t.css")
    rep = audit(rules, emit_advisories=False)
    roles = {(p.scope, p.role) for p in rep.pairs}
    assert (".a", "ui") in roles
    assert (".b", "ui") not in roles


def test_ui_pair_uses_the_3_to_1_threshold():
    rules = parse_css(
        ":root { --bg: #000; --line: #767676; }"
        ".a { background: var(--bg); border-color: var(--line); }", "t.css")
    rep = audit(rules, emit_advisories=False)
    ui = [p for p in rep.pairs if p.role == "ui"]
    assert len(ui) == 1
    assert ui[0].threshold == AA_UI
    assert ui[0].passed is True  # 4.54:1 clears 3:1


def test_large_text_uses_the_3_to_1_threshold():
    rules = parse_css(
        ":root { --bg: #000; --dim: #767676; }"
        ".big { background: var(--bg); color: var(--dim); font-size: 30px; }",
        "t.css")
    rep = audit(rules, emit_advisories=False)
    pair = rep.pairs[0]
    assert pair.large_text is True
    assert pair.threshold == AA_LARGE
    assert pair.passed is True


def test_bold_1866px_counts_as_large_text():
    rules = parse_css(
        ":root { --bg: #000; --dim: #767676; }"
        ".b { background: var(--bg); color: var(--dim); font-size: 19px;"
        " font-weight: 700; }", "t.css")
    rep = audit(rules, emit_advisories=False)
    assert rep.pairs[0].large_text is True


def test_same_colour_at_normal_size_fails_the_4_5_threshold():
    """#747474 on black is 4.4929:1 — passes 3:1, fails 4.5:1."""
    rules = parse_css(
        ":root { --bg: #000; --dim: #747474; }"
        ".n { background: var(--bg); color: var(--dim); font-size: 12px; }",
        "t.css")
    rep = audit(rules, emit_advisories=False)
    pair = rep.pairs[0]
    assert pair.large_text is False
    assert pair.threshold == AA_NORMAL
    assert pair.ratio > AA_LARGE
    assert pair.passed is False
    assert {f.code for f in rep.errors} == {"C1"}


def test_the_same_token_passes_at_large_size():
    rules = parse_css(
        ":root { --bg: #000; --dim: #747474; }"
        ".n { background: var(--bg); color: var(--dim); font-size: 24px; }",
        "t.css")
    rep = audit(rules, emit_advisories=False)
    assert rep.pairs[0].passed is True
    assert rep.errors == []


def test_point_sizes_convert_to_px():
    rules = parse_css(
        ":root { --bg: #000; --dim: #767676; }"
        ".p { background: var(--bg); color: var(--dim); font-size: 19pt; }",
        "t.css")
    rep = audit(rules, emit_advisories=False)
    assert rep.pairs[0].large_text is True


def test_identical_selector_in_two_rules_is_audited_once():
    rules = parse_css(
        ":root { --bg: #000; --fg: #fff; }"
        "body { background: var(--bg); color: var(--fg); }"
        "body { margin: 0; }", "t.css")
    rep = audit(rules, emit_advisories=False)
    assert len([p for p in rep.pairs if p.scope == "body"]) == 1


# --------------------------------------------------------------------------
# laws
# --------------------------------------------------------------------------
def test_c1_fires_for_a_failing_normal_text_pair():
    rules = parse_css(
        ":root { --bg: #142033; --dim: #74849c; }"
        ".card { background: var(--bg); color: var(--dim); }", "t.css")
    rep = audit(rules)
    codes = {f.code for f in rep.errors}
    assert codes == {"C1"}
    assert rep.errors[0].detail["law"].startswith("SC 1.4.3")


def test_c2_fires_when_large_text_still_fails_3_to_1():
    rules = parse_css(
        ":root { --bg: #142033; --dim: #4a5568; }"
        ".big { background: var(--bg); color: var(--dim); font-size: 30px; }",
        "t.css")
    rep = audit(rules)
    assert {f.code for f in rep.errors} == {"C2"}


def test_c3_fires_for_a_failing_ui_pair():
    rules = parse_css(
        ":root { --bg: #142033; --line: #2a3445; }"
        ".a { background: var(--bg); border-color: var(--line); }", "t.css")
    rep = audit(rules)
    assert {f.code for f in rep.errors} == {"C3"}


def test_c4_fires_for_a_partial_scope_override():
    """A theme scope that overrides --fg but inherits the painted --dim."""
    rules = parse_css(
        ':root { --bg: #000; --fg: #fff; --dim: #ccc; }'
        'body { background: var(--bg); color: var(--fg); }'
        '.muted { color: var(--dim); }'
        '[data-theme="light"] { --fg: #000; }', "t.css")
    rep = audit(rules)
    c4 = [f for f in rep.advisories if f.code == "C4"]
    assert c4
    assert "--dim" in c4[0].detail["inherited"]


def test_c4_stays_silent_when_the_override_is_complete():
    rules = parse_css(
        ':root { --bg: #000; --fg: #fff; --dim: #ccc; }'
        'body { background: var(--bg); color: var(--fg); }'
        '.muted { color: var(--dim); }'
        '[data-theme="light"] { --fg: #000; --dim: #222; }', "t.css")
    rep = audit(rules)
    assert not [f for f in rep.advisories if f.code == "C4"]


def test_c5_fires_for_an_undeclared_painted_token():
    rules = parse_css(
        ":root { --bg: #000; } .x { background: var(--bg); color: var(--nope); }",
        "t.css")
    rep = audit(rules)
    c5 = [f for f in rep.advisories if f.code == "C5"]
    assert c5 and c5[0].detail["token"] == "--nope"


def test_c6_fires_for_an_unresolvable_painted_colour():
    rules = parse_css(
        ":root { --bg: #000; }"
        ".x { background: var(--bg); color: color-mix(in srgb, #fff 50%, #000); }",
        "t.css")
    rep = audit(rules)
    c6 = [f for f in rep.advisories if f.code == "C6"]
    assert c6
    assert not [p for p in rep.pairs if p.scope == ".x"]


def test_c7_fires_when_a_translucent_backdrop_has_no_opaque_base():
    rules = parse_css(
        ".x { background: rgba(255,255,255,0.5); color: #000; }", "t.css")
    rep = audit(rules)
    assert any(f.code == "C7" for f in rep.advisories)


def test_translucent_backdrop_composites_over_its_own_under_layer():
    rules = parse_css(
        "body { background: #000; }"
        ".x { background: rgba(255,255,255,0.5); color: #000; }", "t.css")
    rep = audit(rules)
    assert not any(f.code == "C7" for f in rep.advisories)
    assert len(rep.pairs) == 1


def test_advisories_can_be_suppressed_without_changing_the_errors():
    rules = parse_css(
        ":root { --bg: #142033; --dim: #74849c; }"
        ".card { background: var(--bg); color: var(--dim); }"
        ".u { background: var(--bg); color: var(--nope); }", "t.css")
    with_adv = audit(rules)
    without = audit(rules, emit_advisories=False)
    assert len(with_adv.errors) == len(without.errors) == 1
    assert without.advisories == []


def test_passing_pairs_produce_no_errors():
    rules = parse_css(
        ":root { --bg: #0d1422; --fg: #e6edf7; }"
        "body { background: var(--bg); color: var(--fg); }", "t.css")
    rep = audit(rules)
    assert rep.errors == []
    assert len(rep.pairs) == 1


def test_findings_are_deduped_per_scope_and_code():
    rules = parse_css(
        ":root { --bg: #142033; --a: #74849c; --b: #74849c; }"
        ".card { background: var(--bg); color: var(--a); }", "t.css")
    rep = audit(rules)
    keys = [(f.code, f.origin, f.line, f.scope) for f in rep.findings]
    assert len(keys) == len(set(keys))


# --------------------------------------------------------------------------
# input handling and CLI contract
# --------------------------------------------------------------------------
def test_load_rules_reads_inline_style_from_html(tmp_path):
    page = tmp_path / "p.html"
    page.write_text("<style>:root{--bg:#000}</style>", encoding="utf-8")
    rules, problems = load_rules([page])
    assert problems == []
    assert rules and "--bg" in rules[0].decls


def test_load_rules_reports_a_missing_path_without_raising(tmp_path):
    rules, problems = load_rules([tmp_path / "absent.html"])
    assert rules == []
    assert len(problems) == 1


def test_max_pairs_per_scope_truncates_and_records_the_scope():
    css = (
        ":root { --bg: #000; }"
        ".s { background: var(--bg); border-color: #fff; outline-color: #eee;"
        " accent-color: #ddd; caret-color: #ccc; }")
    full = audit(parse_css(css, "t.css"), emit_advisories=False)
    assert len(full.pairs) == 4
    assert full.truncated_scopes == []
    rep = audit(parse_css(css, "t.css"), max_pairs_per_scope=1,
                emit_advisories=False)
    assert len(rep.pairs) == 1
    assert rep.truncated_scopes


def test_cli_exit_code_is_2_on_errors(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text(
        "<style>:root{--bg:#142033;--dim:#74849c}"
        ".c{background:var(--bg);color:var(--dim)}</style>", encoding="utf-8")
    rc = main([str(page), "--no-advisories", "--quiet"])
    assert rc == 2


def test_cli_exit_code_is_0_when_clean(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(
        "<style>:root{--bg:#0d1422;--fg:#e6edf7}"
        "body{background:var(--bg);color:var(--fg)}</style>", encoding="utf-8")
    assert main([str(page), "--quiet"]) == 0


def test_cli_exit_code_is_1_when_no_input_resolves(tmp_path, capsys):
    assert main([str(tmp_path / "absent.html"), "--quiet"]) == 1


def test_json_output_is_parseable_and_carries_the_schema(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text(
        "<style>:root{--bg:#0d1422;--fg:#e6edf7}"
        "body{background:var(--bg);color:var(--fg)}</style>", encoding="utf-8")
    main([str(page), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/mm2-css-var-contrast/v1"
    assert payload["pairs_evaluated"] == 1


def test_markdown_output_lists_errors(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(
        "<style>:root{--bg:#142033;--dim:#74849c}"
        ".c{background:var(--bg);color:var(--dim)}</style>", encoding="utf-8")
    out = tmp_path / "r.md"
    main([str(page), "--md-out", str(out), "--quiet"])
    text = out.read_text(encoding="utf-8")
    assert "## Errors" in text and "C1" in text


def test_painted_foregrounds_ignores_tokens_never_painted():
    rules = parse_css(
        ":root { --bg: #000; --used: #fff; --idle: #111; }"
        "body { background: var(--bg); color: var(--used); }", "t.css")
    body = [r for r in rules if r.selectors == ("body",)][0]
    names = {n for n, _v, _r in painted_foregrounds(scope_layers(body, rules), body)}
    assert names == {"--used"}


def test_html_line_numbers_survive_the_style_block_offset(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(
        "<html>\n<head>\n<title>x</title>\n<style>\n:root{--bg:#000}\n</style>\n",
        encoding="utf-8")
    rules, _ = load_rules([page])
    assert rules[0].line >= 5


# --------------------------------------------------------------------------
# wave-564 fix batch: live-sweep defects (audit sweep of site/ + tools/)
# --------------------------------------------------------------------------
def test_audit_documents_keeps_each_origin_cascade_isolated():
    # A <style> in one document can never feed another document's cascade:
    # --shared declared only in a.css must not resolve b.css's reference.
    rules = (parse_css(":root{--shared:#000} .a{background:var(--shared);"
                       "color:#fff}", "a.css")
             + parse_css(".b{background:var(--shared);color:#fff}", "b.css"))
    rep = audit_documents(rules)
    b_pairs = [p for p in rep.pairs if p.origin == "b.css"]
    assert b_pairs == []
    a_pairs = [p for p in rep.pairs if p.origin == "a.css"]
    assert len(a_pairs) == 1
    c5 = [f for f in rep.advisories
          if f.code == "C5" and f.origin == "b.css"]
    assert c5 and c5[0].detail["token"] == "--shared"


def test_translucent_backdrop_flattens_over_an_under_layer_var():
    # body paints var(--page); .panel's 50% scrim must composite over THAT,
    # not over an assumed white — resolving under-layer var() through the
    # chain was silently dropped before the fix.
    rules = parse_css(
        ":root{--page:#ffffff}"
        "body{background:var(--page)}"
        ".panel{background:rgba(16,24,32,0.5);color:#0f172a}", "t.css")
    rep = audit(rules)
    assert [f for f in rep.advisories if f.code == "C7"] == []
    assert len(rep.pairs) == 1


def test_theme_qualified_scope_inherits_its_own_class_backdrop():
    # `[data-theme=light] .fo-dot` IS `.fo-dot` plus a qualifier: it must
    # inherit .fo-dot's own background instead of being measured against an
    # invented white (the white-on-white 1.00 bug).
    rules = parse_css(
        ":root{--fg:#0a0a0a}"
        ".fo-dot{background:#ffffff}"
        "[data-theme=light] .fo-dot{color:var(--fg)}", "t.css")
    rep = audit(rules)
    assert len(rep.pairs) == 1
    assert rep.pairs[0].bg_value == "#ffffff"
    assert rep.errors == []


def test_theme_qualified_sibling_does_not_inherit_a_different_class():
    rules = parse_css(
        ":root{--fg:#0a0a0a}"
        ".fo-dot{background:#ffffff}"
        "[data-theme=light] .other{color:var(--fg)}", "t.css")
    rep = audit(rules)
    assert rep.pairs == []


def test_same_token_fg_and_bg_yields_c8_not_a_fabricated_error():
    # A fill painted from the very token the scope's background paints is
    # decorative; asserting 1.00:1 text contrast invents a WCAG failure.
    rules = parse_css(
        ":root{--s-ok:#3be095}"
        ".stat{background:var(--s-ok);color:var(--s-ok)}", "t.css")
    rep = audit(rules)
    assert rep.errors == []
    c8 = [f for f in rep.advisories if f.code == "C8"]
    assert len(c8) == 1 and c8[0].detail["token"] == "--s-ok"


def test_c8_is_not_emitted_when_the_fg_token_differs():
    rules = parse_css(
        ":root{--s-ok:#3be095;--deep:#052014}"
        ".stat{background:var(--s-ok);color:var(--deep)}", "t.css")
    rep = audit(rules)
    assert [f for f in rep.advisories if f.code == "C8"] == []
    assert len(rep.pairs) == 1


def test_multi_line_comments_do_not_shift_later_rule_lines():
    css = (":root {\n  /*\n   * banner\n   */\n  --bg: #fff;\n}\n"
           ".x { background: var(--bg); color: #000; }\n")
    rules = parse_css(css, "t.css")
    assert [r.line for r in rules] == [1, 7]
    kept = strip_comments("a /* x */ b")
    assert "a" in kept and "b" in kept and kept.count("\n") == 0


def test_embedded_var_in_backdrop_function_is_c6_not_a_substituted_pair():
    # color-mix(in srgb, var(--s-ok) 12%, transparent): the inner token is
    # NOT the painted colour; substituting it fabricated a 1.00:1 C1.
    rules = parse_css(
        ":root{--s-ok:#3be095}"
        ".badge{background:color-mix(in srgb, var(--s-ok) 12%, transparent);"
        "color:#052014}", "t.css")
    rep = audit(rules)
    assert rep.pairs == []
    c6 = [f for f in rep.advisories if f.code == "C6"]
    assert len(c6) == 1
    assert [f for f in rep.advisories
            if f.code == "C5" and f.detail.get("token") == "--s-ok"] == []


def test_image_only_backdrop_is_c6_not_c5_with_a_null_token():
    rules = parse_css(
        ":root{--ink:#111111}.x{background:url(a.png);color:var(--ink)}",
        "t.css")
    rep = audit(rules)
    assert rep.pairs == []
    assert [f for f in rep.advisories if f.code == "C5"] == []
    assert len([f for f in rep.advisories if f.code == "C6"]) == 1


def test_background_layer_stack_rests_on_its_flat_final_layer():
    # CSS Backgrounds: the colour lives in the LAST layer; a gradient above
    # it does not remove the backdrop.
    base, layers = _split_background(
        "radial-gradient(circle, red, blue), var(--panel)")
    assert base == "var(--panel)"
    assert layers == ["radial-gradient(circle, red, blue)"]
    base, layers = _split_background(
        "color-mix(in srgb, var(--x) 12%, transparent)")
    assert base is None and len(layers) == 1
    rules = parse_css(
        ":root{--panel:#101820}"
        ".hero{background:radial-gradient(circle, rgba(0,0,0,.2), transparent),"
        " var(--panel); color:#e6edf3}", "t.css")
    rep = audit(rules)
    assert len(rep.pairs) == 1
    assert rep.pairs[0].bg_token == "--panel"
