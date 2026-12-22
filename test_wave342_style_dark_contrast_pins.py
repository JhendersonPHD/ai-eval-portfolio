#!/usr/bin/env python3
"""test_wave342_style_dark_contrast_pins.py — W342 (Wave 162) pins for
scripts/check_style_dark_contrast.py.

Pins the WCAG 2.2 AA pair audit of the shared site/style.css: thresholds,
sRGB linearisation, colour-mix resolution, cascade/theme-scope handling, and
the soundness rule that a pair is only measured when its backdrop is knowable.

L1 exit-code law · L2 one fixture per behaviour · L3 shape, determinism,
live derived invariants (no frozen counts).

Air-gap: every law fixture is a tmp_path stylesheet. The live tie reads
site/style.css read-only and asserts properties that follow from the sheet
itself, never a pinned number.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_style_dark_contrast.py"
SITE_CSS = REPO / "site" / "style.css"


def _load():
    spec = importlib.util.spec_from_file_location("w342_style_contrast", CLI)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


M = _load()

BASE = """:root{--bg:#0b0d12;--panel:#141922;--panel2:#1a2029;--line:#242c38;
--fg:#e9edf4;--accent:#5b9dff}
[data-theme=light]{--bg:#ffffff;--panel:#ffffff;--panel2:#f2f5fa;--line:#e3e8f0;
--fg:#111820;--accent:#1d4ed8}
"""


def _css(rules: str, base: str = BASE) -> str:
    return base + rules


def _write(tmp_path: Path, text: str, name: str = "style.css") -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _run(css: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), "--css", str(css), *extra],
        capture_output=True, text=True, timeout=30,
    )


def _report(css: Path, *extra: str) -> dict:
    r = _run(css, "--json")
    assert r.returncode in (0, 1), r.stderr
    return json.loads(r.stdout)


def _fails(rep: dict, theme: str | None = None,
           criterion: str | None = None) -> list:
    return [f for f in rep["failures"]
            if (theme is None or f["theme"] == theme)
            and (criterion is None or f["criterion"] == criterion)]


# --- L1 exit-code law ---------------------------------------------------------

def test_rc_law(tmp_path):
    good = _write(tmp_path, _css(".ok{background:var(--panel);color:var(--fg)}"))
    assert _run(good, "--json").returncode == 0
    bad = _write(tmp_path / "b", _css(".bad{background:var(--fg);color:var(--fg)}"))
    assert _run(bad, "--json").returncode == 1
    assert _run(tmp_path / "absent.css", "--json").returncode == 2
    no_theme = _write(tmp_path / "c", ".x{background:#000;color:#fff}")
    assert _run(no_theme, "--json").returncode == 2      # never a silent pass


def test_advisory_ui_downgrades_only_ui(tmp_path):
    ui_only = _write(tmp_path, _css(
        ".h{background:var(--panel);border:1px solid var(--line)}"))
    assert _run(ui_only, "--json").returncode == 1
    assert _run(ui_only, "--json", "--advisory-ui").returncode == 0
    text_bad = _write(tmp_path / "t", _css(
        ".h{background:var(--fg);color:var(--fg)}"))
    assert _run(text_bad, "--json", "--advisory-ui").returncode == 1


# --- L2 one fixture per behaviour --------------------------------------------

def test_thresholds_and_criterion_split(tmp_path):
    """4.5:1 for text (SC 1.4.3), 3:1 for UI (SC 1.4.11)."""
    css = _write(tmp_path, _css(
        ".t{background:#ffffff;color:#767676}"      # 4.5422:1 -> passes text
        ".u{background:#ffffff;border:1px solid #949494}"   # 3.0335:1 -> passes UI
        ".bad{background:#ffffff;color:#777777}"))   # 4.4781:1 -> fails text
    rep = _report(css)
    assert M.AA_TEXT == 4.5 and M.AA_UI == 3.0
    sel = {f["selector"]: f for f in rep["failures"]}
    assert ".bad" in sel and sel[".bad"]["criterion"] == "text"
    assert sel[".bad"]["threshold"] == 4.5
    assert ".t" not in sel
    assert sel[".bad"]["fg_value"] == "#777777"      # resolved colour
    passing = [p for p in rep["pairs"] if p["selector"] == ".u"]
    assert passing and passing[0]["threshold"] == 3.0
    assert all(p["passes"] for p in passing)


def test_relative_luminance_reference_values():
    """SC 1.4.3 note: 0.04045 breakpoint, 0.2126/0.7152/0.0722 weights."""
    assert M.relative_luminance((255.0, 255.0, 255.0)) == 1.0
    assert M.relative_luminance((0.0, 0.0, 0.0)) == 0.0
    assert M.contrast_ratio((255.0, 255.0, 255.0), (0.0, 0.0, 0.0)) == 21.0
    # #767676 on white is the canonical 4.54:1 AA boundary colour.
    assert 4.5 <= M.contrast_ratio((0x76, 0x76, 0x76), (255.0, 255.0, 255.0)) < 4.6
    # 0.03928 (legacy) and 0.04045 select the same branch for all 8-bit values.
    for c in range(256):
        v = c / 255.0
        assert (v <= 0.04045) == (v <= 0.03928) or 0.03928 < v <= 0.04045


def test_no_rounding_at_threshold():
    """SC 1.4.11: computed values must not be rounded — 2.995 fails 3:1."""
    assert M.contrast_ratio((0x95, 0x95, 0x95), (255.0, 255.0, 255.0)) < 3.0
    assert M.contrast_ratio((0x94, 0x94, 0x94), (255.0, 255.0, 255.0)) >= 3.0


def test_text_and_ui_are_measured_per_theme(tmp_path):
    css = _write(tmp_path, _css(
        ".a{background:var(--panel);color:var(--fg);border:1px solid var(--line)}"))
    rep = _report(css)
    themes = {p["theme"] for p in rep["pairs"]}
    assert themes == {"dark", "light"}
    assert rep["counts"]["text_pairs"] == 2
    assert rep["counts"]["ui_pairs"] == 2
    dark_text = [p for p in rep["pairs"]
                 if p["theme"] == "dark" and p["criterion"] == "text"][0]
    assert dark_text["fg"] == "var(--fg)" and dark_text["bg"] == "var(--panel)"


def test_translucent_backdrop_is_unresolved_not_a_failure(tmp_path):
    """color-mix(... transparent) cannot be measured; it must not fabricate 1.0."""
    css = _write(tmp_path, _css(
        ".tint{background:color-mix(in srgb,var(--accent) 8%,transparent);"
        "color:var(--accent)}"))
    rep = _report(css)
    assert rep["failures"] == []
    reasons = {u["reason"] for u in rep["unresolved"]}
    assert reasons == {"translucent_backdrop"}
    assert rep["counts"]["pairs"] == 0


def test_color_mix_with_opaque_partner_resolves(tmp_path):
    css = _write(tmp_path, _css(
        ".tag{background:color-mix(in srgb,var(--accent) 10%,var(--panel));"
        "color:var(--fg)}"))
    rep = _report(css)
    assert rep["unresolved"] == []
    assert rep["counts"]["pairs"] == 2
    assert all(p["passes"] for p in rep["pairs"])


def test_color_mix_premultiplied_alpha():
    """CSS Color 5: mixes premultiplied; transparent contributes 0 alpha."""
    declared = {"--a": "#ff0000", "--b": "#ffffff"}
    got = M.parse_value("color-mix(in srgb,var(--a) 50%,transparent)", declared)
    assert got is not None
    assert abs(got[3] - 0.5) < 1e-9
    assert got[0] == 255.0 and got[1] == 0.0 and got[2] == 0.0
    # Percentages normalise when they do not sum to 100: equal weights.
    both = M.parse_value("color-mix(in srgb,#ff0000 25%,#0000ff 25%)", declared)
    assert both is not None
    assert both[0] == 127.5 and both[1] == 0.0 and both[2] == 127.5
    assert abs(both[3] - 1.0) < 1e-9
    assert M.parse_value("color-mix(in srgb,#ff0000)", declared) is None


def test_var_chain_fallback_and_cycle():
    declared = {"--a": "var(--b)", "--b": "var(--a)", "--c": "#123456",
                "--d": "var(--missing, #abcdef)"}
    assert M.parse_value("var(--a)", declared) is None            # cycle
    assert M.parse_value("var(--c)", declared)[:3] == (18.0, 52.0, 86.0)
    assert M.parse_value("var(--d)", declared)[:3] == (171.0, 205.0, 239.0)
    assert M.parse_value("var(--nope)", declared) is None


def test_shorthand_and_important_are_read(tmp_path):
    css = _write(tmp_path, _css(
        ".b{border:1px solid var(--line);background:var(--panel)!important;"
        "color:var(--fg)}"))
    rep = _report(css)
    assert rep["counts"]["text_pairs"] == 2
    assert rep["counts"]["ui_pairs"] == 2
    assert rep["unresolved"] == []
    assert "important" not in rep["pairs"][0]["bg_value"]
    assert rep["pairs"][0]["bg"] == "var(--panel)!important"   # raw value kept
    assert all(not p["fg_value"].endswith("!important")
               for p in rep["pairs"] if p["criterion"] == "text"
               and p["fg"] == "var(--fg)")


def test_final_declaration_without_semicolon_is_read(tmp_path):
    """CSS allows the last declaration to omit ';'; dropping it loses a pair."""
    css = _write(tmp_path, _css(
        ".a{background:var(--panel);color:var(--fg)}"
        ".b{background:var(--panel);color:var(--fg)}"))
    rep = _report(css)
    assert rep["counts"]["text_pairs"] == 4        # 2 rules x 2 themes
    assert not any(u["reason"] == "unresolvable_foreground"
                   for u in rep["unresolved"])
    # A trailing declaration with no ';' AND no '}' must still fail closed.
    truncated = _write(tmp_path / "t", _css(
        ".a{background:var(--panel);color:var(--fg)"))
    assert _run(truncated, "--json").returncode == 2


def test_theme_scoped_override_wins(tmp_path):
    """[data-theme=light] .x{color:#fff} overrides .x's literal under light."""
    css = _write(tmp_path, _css(
        ".skip{background:var(--accent);color:#0b0d12}"
        "[data-theme=light] .skip{color:#fff}"))
    rep = _report(css)
    assert rep["failures"] == []
    light = [p for p in rep["pairs"] if p["theme"] == "light"][0]
    assert light["fg"] == "#fff"


def test_accent_color_is_not_the_color_property(tmp_path):
    css = _write(tmp_path, _css(
        ".x{background:var(--panel);accent-color:var(--accent)}"))
    rep = _report(css)
    assert rep["counts"]["text_pairs"] == 0
    assert rep["counts"]["ui_pairs"] == 0


def test_gradient_backdrop_is_unresolved(tmp_path):
    css = _write(tmp_path, _css(
        ".g{background:linear-gradient(160deg,var(--accent),var(--panel));"
        "color:var(--fg)}"))
    rep = _report(css)
    assert rep["failures"] == []
    assert {u["reason"] for u in rep["unresolved"]} == {"gradient_backdrop"}


def test_non_colour_border_is_unresolved(tmp_path):
    css = _write(tmp_path, _css(
        ".p{background:var(--panel);border-left:0;color:var(--fg)}"))
    rep = _report(css)
    assert rep["counts"]["text_pairs"] == 2
    assert {u["reason"] for u in rep["unresolved"]} == {"unresolvable_foreground"}


def test_currentcolor_is_not_resolved(tmp_path):
    css = _write(tmp_path, _css(
        ".c{background:var(--panel);color:var(--fg);"
        "border:1px solid currentColor}"))
    rep = _report(css)
    assert rep["counts"]["text_pairs"] == 2
    assert rep["counts"]["ui_pairs"] == 0


def test_same_colour_border_is_advisory_not_failure(tmp_path):
    """SC 1.4.11 subsumes a border that does not interfere with the component."""
    css = _write(tmp_path, _css(
        ".p{background:#1d4ed8;border-color:#1d4ed8}"))
    rep = _report(css)
    assert rep["failures"] == []
    assert rep["counts"]["advisories"] == 2
    assert {a["reason"] for a in rep["advisories"]} == {
        "border_subsumed_by_own_background"}


def test_print_media_rules_use_the_print_theme(tmp_path):
    css = _write(tmp_path, _css(
        "@media print{:root,[data-theme=dark],[data-theme=light]{--fg:#111111}"
        ".k{background:#ffffff;color:var(--fg)}}"))
    rep = _report(css)
    assert {p["theme"] for p in rep["pairs"]} == {"print"}
    assert rep["failures"] == []


def test_theme_scoped_rules_audit_only_their_theme(tmp_path):
    css = _write(tmp_path, _css(
        "[data-theme=light] .only{background:var(--panel);color:var(--fg)}"))
    rep = _report(css)
    assert {p["theme"] for p in rep["pairs"]} == {"light"}


def test_unbalanced_braces_fail_closed(tmp_path):
    css = _write(tmp_path, _css(".a{background:var(--panel);color:var(--fg)"))
    assert _run(css, "--json").returncode == 2


# --- L3 shape, determinism, live tie -----------------------------------------

def test_shape_and_determinism(tmp_path):
    css = _write(tmp_path, _css(
        ".a{background:var(--panel);color:var(--fg)}"
        ".b{background:var(--fg);color:var(--fg)}"))
    r1, r2 = _run(css, "--json"), _run(css, "--json")
    assert r1.stdout == r2.stdout
    rep = json.loads(r1.stdout)
    assert rep["schema"] == "l3-portfolio/style-contrast/v2"
    assert set(rep) == {
        "schema", "css", "thresholds", "counts", "themes", "pairs",
        "failures", "advisories", "unresolved", "blocking", "clean"}
    assert rep["thresholds"] == {"text": 4.5, "ui": 3.0}
    assert set(rep["counts"]) == {
        "pairs", "failures", "text_failures", "ui_failures", "text_pairs",
        "ui_pairs", "advisories", "unresolved"}
    assert rep["counts"]["pairs"] == len(rep["pairs"])
    assert rep["counts"]["failures"] == len(rep["failures"])
    assert rep["clean"] is (rep["failures"] == [])
    assert set(rep["pairs"][0]) == {
        "theme", "selector", "fg", "bg", "criterion", "threshold", "ratio",
        "passes", "fg_value", "bg_value"}
    assert {"dark", "light"} <= set(rep["themes"])
    assert set(rep["themes"]) <= {"dark", "light", "print"}
    assert set(rep["themes"]) == {p["theme"] for p in rep["pairs"]}
    assert [p["passes"] for p in rep["pairs"]] == sorted(
        p["passes"] for p in rep["pairs"])          # failures sort first


def test_md_and_json_out_files(tmp_path):
    css = _write(tmp_path, _css(
        ".b{background:var(--fg);color:var(--fg)}"))
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    r = _run(css, "--md-out", str(md), "--json-out", str(js))
    assert r.returncode == 1
    text = md.read_text(encoding="utf-8")
    assert "# style.css contrast audit (WCAG 2.2 AA)" in text
    assert "| theme | criterion | selector | fg | bg | ratio | floor |" in text
    assert json.loads(js.read_text(encoding="utf-8"))["schema"] == \
        "l3-portfolio/style-contrast/v2"


def test_live_style_css_invariants():
    """The real sheet: text pairs pass in the DARK theme, every measured pair
    is self-consistent, and nothing translucent is ever counted as a failure."""
    r = subprocess.run([sys.executable, str(CLI), "--css", str(SITE_CSS),
                        "--json"], capture_output=True, text=True, timeout=60)
    assert r.returncode in (0, 1), r.stderr
    rep = json.loads(r.stdout)
    assert rep["counts"]["pairs"] > 0
    assert rep["counts"]["unresolved"] > 0
    assert rep["counts"]["text_pairs"] > 0
    # Dark theme is the shipped default: no text pair may fail it.
    assert _fails(rep, theme="dark", criterion="text") == []
    # Every failure is below its own floor, measured and not rounded.
    for f in rep["failures"]:
        assert f["ratio"] < f["threshold"]
        assert f["passes"] is False
        assert f["theme"] in {"dark", "light", "print"}
    # Nothing with a translucent/gradient backdrop reaches the failure list.
    translucent = {u["value"] for u in rep["unresolved"]
                   if u["reason"] in ("translucent_backdrop",
                                      "gradient_backdrop")}
    assert not (translucent & {f["bg"] for f in rep["failures"]})
    # Advisory borders are exactly 1.0 and never listed as failures.
    assert all(a["ratio"] == "1.0" for a in rep["advisories"])
    assert rep["counts"]["advisories"] == len(rep["advisories"])


def test_live_text_pairs_are_recomputed_independently():
    """Recompute EVERY live text pair without trusting the CLI's arithmetic.

    Wave 164 drove the sheet's text failures to zero, so pinning "the live
    sheet has text failures" would be frozen state. Recomputing all text pairs
    instead is strictly stronger: it proves the CLI's ratios are right on the
    passing pairs too, so a future regression cannot hide behind a ratio the
    tool computed for itself.
    """
    r = subprocess.run([sys.executable, str(CLI), "--css", str(SITE_CSS),
                        "--json"], capture_output=True, text=True, timeout=60)
    rep = json.loads(r.stdout)
    rules = M.iter_rules(SITE_CSS.read_text(encoding="utf-8"))
    declared = M.theme_tokens(rules)
    text_pairs = [p for p in rep["pairs"] if p["criterion"] == "text"]
    assert text_pairs, "the live sheet must expose measurable text pairs"
    for p in text_pairs:
        bg = M.colour_of(p["bg"], declared[p["theme"]])
        fg = M.colour_of(p["fg"], declared[p["theme"]])
        assert bg is not None and bg[3] == 1.0
        assert fg is not None
        want = M.contrast_ratio(M.composite(fg, bg[:3]), bg[:3])
        assert abs(want - p["ratio"]) < 1e-4, p["selector"]
        # The CLI's own verdict must be the arithmetic's verdict.
        assert p["passes"] is (want >= 4.5), p["selector"]
    # The shipped sheet is SC 1.4.3 clean: no text pair may fail any theme.
    assert _fails(rep, criterion="text") == []
