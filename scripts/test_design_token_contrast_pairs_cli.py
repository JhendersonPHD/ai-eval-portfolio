#!/usr/bin/env python3
"""Offline tests for design_token_contrast_pairs_cli.py (W471).

tmp_path fixtures only: no site/ writes, no network, no clock. Behaviour under
test is consumer-visible — the ratio a pair reports, the verdict a pair gets,
and the rc a run exits with. Spec-pinned values are cited inline.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

CLI = Path(__file__).with_name("design_token_contrast_pairs_cli.py")
spec = importlib.util.spec_from_file_location("design_token_contrast_pairs_cli", CLI)
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def _css(tmp_path: Path, text: str, name: str = "tokens.css") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _pairs(tmp_path: Path, pairs: list, name: str = "pairs.json") -> Path:
    p = tmp_path / name
    p.write_text(json.dumps({"pairs": pairs}), encoding="utf-8")
    return p


def _run(tmp_path: Path, css: str, pairs: list, *extra: str):
    argv = [str(_css(tmp_path, css)), "--pairs", str(_pairs(tmp_path, pairs)),
            "--quiet", *extra]
    return cli.main(argv)


def _row(report: dict, pair: str, theme: str) -> dict:
    return next(r for r in report["rows"]
                if r["pair"] == pair and r["theme"] == theme)


def _laws(report: dict) -> list:
    return [f["law"] for f in report["findings"]]


BASE = """
:root {
  --fg: #ffffff;
  --bg: #0b0d12;
  --dim: #777777;
  --accent: #6cb6ff;
  --paper: #ffffff;
  --panel: #16283c;
  --tint: color-mix(in srgb, var(--accent) 12%, var(--panel));
  --veil: color-mix(in srgb, var(--accent) 14%, transparent);
  --chain: var(--alias);
  --alias: var(--fg);
}
"""


# --------------------------------------------------------------------------
# Math, pinned to published worked values.
# --------------------------------------------------------------------------
def test_relative_luminance_and_boundary_pairs():
    # WCAG 2.x boundary pair used by WebAIM: #767676 passes 4.5:1 on white,
    # #777777 does not. The unrounded ratio must decide.
    white = cli.parse_color("#ffffff")
    assert cli.contrast_ratio(cli.parse_color("#767676"), white) >= 4.5
    assert cli.contrast_ratio(cli.parse_color("#777777"), white) < 4.5
    # Symmetry and the 21:1 extremes.
    assert cli.contrast_ratio(cli.parse_color("#000000"), white) == 21.0
    assert cli.contrast_ratio(white, cli.parse_color("#000000")) == 21.0
    assert cli.contrast_ratio(white, white) == 1.0


def test_color_mix_matches_css_color_5_worked_example():
    # CSS Color 5 §3.5: 25% of rgb(100% 0% 0% / .7) with 75% of
    # rgb(0% 100% 0% / .2) is color(srgb 0.53846 0.46154 0 / 0.325) — the
    # premultiplied result, NOT the naive channel average.
    got = cli.resolve_value(
        "color-mix(in srgb, rgb(100% 0% 0% / 0.7) 25%, rgb(0% 100% 0% / 0.2))", {})
    assert got[0] == 0.53846 or abs(got[0] - 0.53846) < 1e-4
    assert abs(got[1] - 0.46154) < 1e-4
    assert abs(got[2]) < 1e-9
    assert abs(got[3] - 0.325) < 1e-9


def test_color_mix_percentage_normalization():
    # CSS Color 5 §3.2: "A 50%, B", "A, B 50%", "A, B" and "A 80%, B 80%" are
    # all the same 50/50 mix.
    for expr in ("color-mix(in srgb, #000000 50%, #ffffff)",
                 "color-mix(in srgb, #000000, #ffffff 50%)",
                 "color-mix(in srgb, #000000, #ffffff)",
                 "color-mix(in srgb, #000000 80%, #ffffff 80%)"):
        got = cli.resolve_value(expr, {})
        assert got == (0.5, 0.5, 0.5, 1.0), expr
    # Percentages summing to zero return transparent.
    assert cli.resolve_value("color-mix(in srgb, #000000 0%, #ffffff 0%)",
                             {}) == (0.0, 0.0, 0.0, 0.0)
    # A sum below 100% scales alpha (30% + 30% -> alpha 0.6), it does not
    # renormalize the colours to full opacity.
    got = cli.resolve_value("color-mix(in srgb, #ffffff 30%, #000000 30%)", {})
    assert abs(got[3] - 0.6) < 1e-9
    assert abs(got[0] - 0.5) < 1e-9


def test_unresolved_colour_forms_are_never_guessed():
    for expr in ("light-dark(#ffffff, #000000)",
                 "color-mix(in oklch, #ffffff 50%, #000000)",
                 "currentColor",
                 "var(--never-declared)",
                 "linear-gradient(#fff, #000)"):
        try:
            cli.resolve_value(expr, {})
        except cli.Unresolved:
            continue
        raise AssertionError(f"{expr} should be unresolved, not guessed")


def test_var_chain_and_cycle_guard():
    tokens = {"--a": "var(--b)", "--b": "#102030",
              "--loop": "var(--loop)",
              "--fallback": "var(--missing, #ff0000)"}
    assert cli.resolve_value("var(--a)", tokens) == cli.parse_color("#102030")
    assert cli.resolve_value("var(--fallback)", tokens) == cli.parse_color("#ff0000")
    try:
        cli.resolve_value("var(--loop)", tokens)
    except cli.Unresolved:
        pass
    else:
        raise AssertionError("var() cycle must not resolve")


def test_theme_cascade_from_at_rules_and_data_theme():
    css = """
    :root { --fg: #ffffff; --bg: #0b0d12; }
    @media (prefers-color-scheme: dark) { :root { --bg: #000000; } }
    [data-theme="light"] { --bg: #ffffff; --fg: #111111; }
    """
    themes = cli.build_theme_maps([css])
    assert set(themes) == {"base", "dark", "light"}
    # Inheritance: dark redeclares only --bg.
    assert themes["dark"]["--fg"] == "#ffffff"
    assert themes["dark"]["--bg"] == "#000000"
    assert themes["light"]["--bg"] == "#ffffff"


def test_print_overrides_are_their_own_context():
    # A print palette must not silently rewrite the screen theme it nests in.
    css = """
    :root { --fg: #555555; --bg: #ffffff; }
    @media print { :root { --fg: #000000; } }
    """
    themes = cli.build_theme_maps([css])
    assert set(themes) == {"base", "print"}
    assert themes["print"]["--fg"] == "#000000"
    assert themes["base"]["--fg"] == "#555555"


# --------------------------------------------------------------------------
# Pair reporting.
# --------------------------------------------------------------------------
def test_clean_pairs_are_rc0_and_report_ratio_and_margin(tmp_path):
    pairs = [{"id": "body", "fg": "--fg", "bg": "--bg", "role": "text"}]
    assert _run(tmp_path, BASE, pairs) == 0
    report = cli.analyse(pairs, cli.build_theme_maps([BASE]))
    row = _row(report, "body", "base")
    assert row["law"] is None
    assert abs(row["ratio"] - 19.43) < 0.01       # #fff on #0b0d12
    assert row["margin_aa"] > 0 and row["aaa"] == 7.0
    assert _laws(report) == []


def test_below_aa_is_error_and_below_aaa_is_advisory(tmp_path):
    pairs = [{"id": "dim", "fg": "--dim", "bg": "--paper", "role": "text"}]
    report = cli.analyse(pairs, cli.build_theme_maps([BASE]))
    row = _row(report, "dim", "base")
    # #777777 on white is 4.478:1 — AA fails on the UNROUNDED ratio even
    # though it displays as 4.48, and it is below AAA.
    assert row["law"] == "E3"
    assert row["ratio"] < 4.5
    assert _laws(report) == ["E3"]
    assert _run(tmp_path, BASE, pairs) == 1
    assert _run(tmp_path, BASE, pairs, "--strict") == 1


def test_aaa_only_gap_is_advisory_and_neutral_without_strict(tmp_path):
    # A pair in the AA..AAA band must be an advisory, rc-neutral by default.
    # #767676 on white is 4.54:1 — the published WCAG boundary grey.
    css = ":root { --fg: #767676; --bg: #ffffff; }"
    pairs = [{"id": "muted", "fg": "--fg", "bg": "--bg", "role": "text"}]
    report = cli.analyse(pairs, cli.build_theme_maps([css]))
    assert _laws(report) == ["A1"]
    assert report["totals"]["errors"] == 0
    assert report["totals"]["advisories"] == 1
    assert _run(tmp_path, css, pairs) == 0
    assert _run(tmp_path, css, pairs, "--strict") == 1


def test_ui_role_never_emits_aaa_advisory(tmp_path):
    # SC 1.4.11 defines no AAA tier for non-text contrast: the same colours
    # that advisory-flag as text must be silent as ui.
    css = ":root { --fg: #767676; --bg: #ffffff; }"
    themes = cli.build_theme_maps([css])
    ui = [{"id": "chip", "fg": "--fg", "bg": "--bg", "role": "ui"}]
    text = [{"id": "chip", "fg": "--fg", "bg": "--bg", "role": "text"}]
    row = _row(cli.analyse(ui, themes), "chip", "base")
    assert row["aaa"] is None and row["law"] is None
    assert _laws(cli.analyse(ui, themes)) == []
    assert _laws(cli.analyse(text, themes)) == ["A1"]


def test_worst_theme_drives_the_finding(tmp_path):
    css = """
    :root { --fg: #111111; --bg: #ffffff; }
    @media (prefers-color-scheme: dark) { :root { --bg: #1c1c1c; } }
    """
    pairs = [{"id": "body", "fg": "--fg", "bg": "--bg", "role": "text"}]
    report = cli.analyse(pairs, cli.build_theme_maps([css]))
    base, dark = _row(report, "body", "base"), _row(report, "body", "dark")
    assert base["law"] is None and base["ratio"] > 4.5
    assert dark["law"] == "E3"
    # One finding per pair, attributed to the worst theme — not one per theme.
    assert len(report["findings"]) == 1
    assert report["findings"][0]["theme"] == "dark"


def test_mixed_token_resolves_rather_than_being_refused(tmp_path):
    # The gap this CLI fills: a color-mix token the dark-token and JSON-matrix
    # auditors call unjudgeable.
    pairs = [{"id": "tint", "fg": "--fg", "bg": "--tint", "role": "text"}]
    report = cli.analyse(pairs, cli.build_theme_maps([BASE]))
    row = _row(report, "tint", "base")
    assert row["ratio"] is not None
    assert row["law"] is None


def test_translucent_fg_composites_over_bg(tmp_path):
    pairs = [{"id": "veil", "fg": "--veil", "bg": "--panel", "role": "text"}]
    themes = cli.build_theme_maps([BASE])
    report = cli.analyse(pairs, themes)
    row = _row(report, "veil", "base")
    veil = cli.resolve_value(themes["base"]["--veil"], themes["base"])
    expected = cli.contrast_ratio(cli.composite(veil, cli.parse_color("#16283c")),
                                  cli.parse_color("#16283c"))
    assert abs(row["ratio"] - expected) < 1e-9
    assert row["ratio"] < cli.contrast_ratio(cli.parse_color("#ffffff"),
                                             cli.parse_color("#16283c"))


def test_translucent_bg_needs_under_surface(tmp_path):
    css = ":root { --fg: #ffffff; --veil: rgba(0, 0, 0, 0.5); }"
    no_under = [{"id": "a", "fg": "--fg", "bg": "--veil"}]
    report = cli.analyse(no_under, cli.build_theme_maps([css]))
    assert _laws(report) == ["E1"]
    assert "under" in report["findings"][0]["detail"]
    with_under = [{"id": "a", "fg": "--fg", "bg": "--veil", "under": "--veil"}]
    report = cli.analyse(with_under, cli.build_theme_maps([css]))
    # 50% black over itself is black; white on black is 21:1.
    assert abs(_row(report, "a", "base")["ratio"] - 21.0) < 1e-9


def test_undefined_token_is_e2_not_e1(tmp_path):
    pairs = [{"id": "ghost", "fg": "--fg-ghost", "bg": "--bg"}]
    report = cli.analyse(pairs, cli.build_theme_maps([BASE]))
    assert _laws(report) == ["E2"]
    assert "--fg-ghost" in report["findings"][0]["detail"]


def test_bad_input_is_rc2(tmp_path):
    pairs = [{"id": "body", "fg": "--fg", "bg": "--bg"}]
    css = _css(tmp_path, BASE)
    good = _pairs(tmp_path, pairs)
    assert cli.main([str(css), "--pairs", str(good), "--quiet"]) == 0
    # Non-custom-property side.
    bad = _pairs(tmp_path, [{"id": "x", "fg": "#ffffff", "bg": "--bg"}], "bad.json")
    assert cli.main([str(css), "--pairs", str(bad), "--quiet"]) == 2
    # Unknown role.
    role = _pairs(tmp_path, [{"id": "x", "fg": "--fg", "bg": "--bg",
                              "role": "display"}], "role.json")
    assert cli.main([str(css), "--pairs", str(role), "--quiet"]) == 2
    # Missing manifest / non-css input / no tokens.
    assert cli.main([str(css), "--pairs", str(tmp_path / "nope.json"),
                     "--quiet"]) == 2
    assert cli.main([str(good), "--pairs", str(good), "--quiet"]) == 2
    empty = _css(tmp_path, ".x { color: red; }", "empty.css")
    assert cli.main([str(empty), "--pairs", str(good), "--quiet"]) == 2
    # An --out path that cannot be written is rc 2, never a traceback.
    assert cli.main([str(css), "--pairs", str(good), "--quiet",
                     "--out", str(tmp_path / "nodir" / "r.json")]) == 2


def test_output_forms_and_out_file(tmp_path):
    pairs = [{"id": "body", "fg": "--fg", "bg": "--bg"}]
    css = _css(tmp_path, BASE)
    manifest = _pairs(tmp_path, pairs)
    out = tmp_path / "report.json"
    assert cli.main([str(css), "--pairs", str(manifest), "--json",
                     "--out", str(out), "--quiet"]) == 0
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["schema"] == cli.SCHEMA
    assert doc["totals"]["pairs"] == 1
    md = cli.render_md(doc, "T")
    assert md.startswith("# T\n") and "| pair | theme | role |" in md
    assert "TOTAL: 1 pair(s)" in md
