"""W359 mm2 — offline tests for palette_mix_contrast_cli.py.

Synthetic tmp_path fixtures only; no network, no subprocess, no repo writes.
This CLI owns the axis no incumbent grades: a STATIC color-mix() palette
ladder and its transparency washes, measured against their own progenitor
token and their own canvas, instead of Style Dictionary's generated ladders
or Playwright's post-paint pixels. Pins cover the WCAG 2.1 errata luminance
breakpoint, every CSS Color 5 color-mix() weight/alpha corner (both zero ->
transparent, >100% -> renormalise, <100% -> premultiplied alpha), each law's
fire AND non-fire branch, the per-theme token tables + var()-fallback law
that make the engine non-vacuous on the real corpus, the four-way exit
contract including vacuity, and byte determinism.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import palette_mix_contrast_cli as pmc  # noqa: E402

SCHEMA = "l3-portfolio/palette-mix-contrast/v1"


def _write(tmp_path: Path, name: str, text: str) -> str:
    f = tmp_path / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    return str(f)


def _run(tmp_path: Path, *argv: str) -> tuple[int, dict]:
    """Run main() against explicit file paths; return (rc, json doc)."""
    out = tmp_path / "report.json"
    rc = pmc.main(list(argv) + ["--json-out", str(out)])
    doc = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    return rc, doc


def _laws(doc: dict) -> list[str]:
    return [f["law"] for f in doc["findings"]]


# ------------------------------------------------------------------ math

def test_relative_luminance_endpoints_and_errata_breakpoint():
    assert pmc.rel_lum((1.0, 1.0, 1.0)) == 1.0
    assert pmc.rel_lum((0.0, 0.0, 0.0)) == 0.0
    # May-2021 errata moved the linearisation breakpoint to 0.04045; below it
    # the channel is the plain c/12.92 ramp, NOT the power curve.
    assert pmc.linear(0.03928) == 0.03928 / 12.92
    assert pmc.linear(0.0) == 0.0
    assert pmc.linear(0.04045) == 0.04045 / 12.92
    assert pmc.linear(0.5) == ((0.5 + 0.055) / 1.055) ** 2.4
    # the 0.04045/0.03928 pair differs only in which side of the breakpoint
    # they land, so a pre-errata 0.03928 threshold would mislabel these.
    assert pmc.linear(0.040449) < pmc.linear(0.04045)


def test_contrast_symmetry_and_extremes():
    black, white = (0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0, 1.0)
    assert pmc.contrast(black, white) == 21.0
    assert pmc.contrast(white, black) == 21.0
    assert pmc.contrast(white, white) == 1.0


def test_alpha_compositing_over_is_premultiplied():
    fg, bg = (0.7, 0.0, 0.0, 0.25), (0.0, 1.0, 0.0, 1.0)
    assert pmc.over(fg, bg) == (0.175, 0.75, 0.0, 1.0)
    # a fully transparent wash paints the canvas, not the accent
    assert pmc.over((0.5, 0.5, 0.5, 0.0), (0.0, 0.0, 1.0, 1.0)) == (
        0.0, 0.0, 1.0, 1.0)


def test_plain_colour_parse_forms():
    assert pmc.parse_plain("#fff") == (1.0, 1.0, 1.0, 1.0)
    assert pmc.parse_plain("#f008") == (1.0, 0.0, 0.0, 0.5333333333333333)
    assert pmc.parse_plain("#ff000080") == (1.0, 0.0, 0.0, 0.5019607843137255)
    assert pmc.parse_plain("rgb(0, 128, 255)") == (0.0, 0.5019607843137255,
                                                   1.0, 1.0)
    assert pmc.parse_plain("rgba(0 128 255 / 0.5)")[3] == 0.5
    assert pmc.parse_plain("rebeccapurple") == (0.4, 0.2, 0.6, 1.0)
    assert pmc.parse_plain("transparent") == (0.0, 0.0, 0.0, 0.0)
    assert pmc.parse_plain("hsl(120 50% 50%)") is None
    assert pmc.parse_plain("not a colour") is None


# ------------------------------------------------- color-mix() semantics

def test_mix_weight_normalisation_matches_color5():
    empty: dict[str, str | None] = {}
    # both omitted -> 50/50
    assert pmc.evaluate_mix(
        "color-mix(in srgb, #ff0000, #00ff00)", empty, 0) == (
        0.5, 0.5, 0.0, 1.0)
    # one omitted -> complement
    assert pmc.evaluate_mix(
        "color-mix(in srgb, #ff0000 25%, #00ff00)", empty, 0) == (
        0.25, 0.75, 0.0, 1.0)
    # both zero -> transparent black
    assert pmc.evaluate_mix(
        "color-mix(in srgb, #ff0000 0%, #00ff00 0%)", empty, 0) == (
        0.0, 0.0, 0.0, 0.0)
    # p1+p2>100 -> renormalise (no clamping to the first operand)
    assert pmc.evaluate_mix(
        "color-mix(in srgb, #ff0000 80%, #0000ff 80%)", empty, 0) == (
        0.5, 0.0, 0.5, 1.0)


def test_mix_below_total_is_transparent_not_diluted():
    # 40%+20% = 60% coverage: the missing 40% is transparency, so alpha is
    # the weighted alpha sum (0.6), NOT a renormalisation to opaque.
    got = pmc.evaluate_mix(
        "color-mix(in srgb, #ff0000 40%, #00ff00 20%)", {}, 0)
    assert got == pytest.approx([2 / 3, 1 / 3, 0.0, 0.6], abs=1e-12)


def test_wash_against_transparent_keeps_accent_channels():
    got = pmc.evaluate_mix(
        "color-mix(in srgb, #3ee0a8 55%, transparent)", {}, 0)
    assert [round(c, 6) for c in got] == [0.243137, 0.878431, 0.658824, 0.55]


def test_nested_mix_inside_a_mix():
    toks = {"--tint": "color-mix(in srgb, #ff0000 50%, #ffffff)"}
    got = pmc.evaluate_mix(
        "color-mix(in srgb, var(--tint) 50%, #000000)", toks, 0)
    assert [round(c, 4) for c in got] == [0.5, 0.25, 0.25, 1.0]


def test_unsupported_mix_forms_raise_unmeasurable():
    empty: dict[str, str | None] = {}
    for spec, frag in [
        ("color-mix(oklab, #f00, #00f)", "defaults to oklab"),
        ("color-mix(in oklab, #f00, #00f)", "mix space 'oklab'"),
        ("color-mix(in srgb, #f00, #00f, #0f0)", "exactly 2"),
        ("color-mix(in srgb hsl, #f00, #00f)", "unexpected clause"),
        ("color-mix(in srgb, #f00 120%, #00f)", "outside 0..100%"),
        ("color-mix(in srgb, #f00", "unbalanced"),
    ]:
        try:
            pmc.evaluate_mix(spec, empty, 0)
        except pmc.Unmeasurable as exc:
            assert frag in str(exc), spec
        else:  # pragma: no cover - a silent value would be the bug
            raise AssertionError(f"{spec} measured when it must not")


def test_var_depth_guard_and_unknown_token():
    toks = {"--x": "var(--x)"}
    try:
        pmc.resolve_color("var(--x)", toks, 0)
    except pmc.Unmeasurable as exc:
        assert "depth guard" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("cycle measured")
    try:
        pmc.resolve_color("var(--nope)", {}, 0)
    except pmc.Unmeasurable as exc:
        assert "not declared" in str(exc)
    # an undeclared token WITH a fallback is real paint, not a no-claim
    assert pmc.resolve_color("var(--nope, #ff0000)", {}, 0) == (
        1.0, 0.0, 0.0, 1.0)


def test_anchor_of_is_stable_for_families():
    toks = {"--l-accent": "#123456"}
    assert pmc.anchor_of("var(--l-accent, var(--l-em))", toks) == "--l-accent"
    assert pmc.anchor_of("#ff0000", {}) == "#ff0000ff"
    assert pmc.anchor_of("currentColor", {}) == "currentColor"
    assert pmc.anchor_of("color-mix(in srgb,#f00,#00f)", {}) == "nested-mix"


# ------------------------------------------------------- token tables

def test_theme_tables_keep_light_and_dark_separate():
    text = (":root{--a:#ffffff;--b:#000000}\n"
            "[data-theme=light]{--a:#eeeeee}\n"
            "[data-theme='dark'] { --a: #111111 }\n")
    tables = pmc.token_tables(text)
    assert sorted(tables) == ["", "dark", "light"]
    assert tables[""]["--a"] == "#ffffff"
    assert tables["light"]["--a"] == "#eeeeee"
    assert tables["dark"]["--a"] == "#111111"
    # an unthemed token is inherited by every theme table
    assert tables["light"]["--b"] == "#000000"


def test_redefined_token_in_one_layer_becomes_ambiguous():
    text = ":root{--a:#fff;--a:#000}\n"
    assert pmc.token_tables(text)[""]["--a"] is None


def test_file_canvas_is_conservative():
    assert pmc.file_canvas({"--page-bg": "#0a0a0a"}) == (
        0.0392156862745098, 0.0392156862745098, 0.0392156862745098, 1.0)
    # non-surface-ish name -> no claim
    assert pmc.file_canvas({"--ac": "#0a0a0a"}) is None
    # disagreeing surfaces -> no claim rather than a coin flip
    assert pmc.file_canvas({"--bg": "#ffffff", "--panel-bg": "#000000"}) is None
    # translucent surfaces are not a canvas
    assert pmc.file_canvas({"--bg": "#ffffff80"}) is None


# ------------------------------------------------------------- laws

def test_k1_adjacent_rungs_below_bar(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{background:color-mix(in srgb, var(--ac) 50%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 52%, var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 1
    k1 = [f for f in doc["findings"] if f["law"] == "K1"][0]
    assert k1["detail"]["ratio"] == 1.073
    assert k1["detail"]["w_a"] == 0.5 and k1["detail"]["w_b"] == 0.52
    assert "under --min-distinguish 1.2" in k1["detail"]["reason"]
    # a 2-rung family is flagged as not-yet-a-palette, and the ladder was
    # graded against the file's own canvas, not the flag default
    assert _laws(doc) == ["K1", "A4"]
    assert doc["census"]["canvas_from_file"] == 1
    assert doc["census"]["rung_min_gap"] == 1.073
    assert doc["census"]["rung_min_gap_where"] == "--ac ladder (base)"


def test_k1_silent_when_rungs_far_apart(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{background:color-mix(in srgb, var(--ac) 40%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 70%, var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 0
    assert _laws(doc) == ["A4"]
    assert doc["census"]["family_pairs_checked"] == 1
    assert doc["totals"] == {"errors": 0, "advisories": 1}


def test_k1_threshold_moves_with_knob(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{background:color-mix(in srgb, var(--ac) 50%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 52%, var(--bg))}\n")
    f = _write(tmp_path, "a.css", css)
    rc, doc = _run(tmp_path, f, "--min-distinguish", "1.05")
    assert rc == 0 and _laws(doc) == ["A4"]


def test_k2_derivative_collapses_on_its_own_base(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".h:hover{background:color-mix(in srgb, var(--ac) 98%, var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 1
    k2 = [f for f in doc["findings"] if f["law"] == "K2"][0]
    assert k2["detail"]["base"] == "--ac"
    assert k2["detail"]["weight"] == 0.98
    assert k2["detail"]["ratio"] == 1.031
    assert k2["detail"]["selector"] == ".h:hover"
    assert "repainting that state shows nothing" in k2["detail"]["reason"]


def test_k2_silent_for_a_real_derivation(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".h:hover{background:color-mix(in srgb, var(--ac) 20%, var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 0
    assert _laws(doc) == []
    assert doc["census"]["progenitor_pairs_checked"] == 1


def test_k2_family_pair_is_ladder_not_collapse(tmp_path):
    # 10% and 40% of an undeclared-but-fallback'd token: the pair is
    # 1.719:1 apart (no K1) and each end stays far from full strength
    # (no K2) — a real ladder rung pair, not a repaint.
    css = (":root{--bg:#ffffff}\n"
           ".a{background:color-mix(in srgb, var(--noprope,#ff0000) 10%,"
           " var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--noprope,#ff0000) 40%,"
           " var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 0
    assert _laws(doc) == ["A4"]
    assert doc["census"]["mixes_evaluated"] == 2
    assert doc["census"]["rung_min_gap"] == 1.719


def test_k3_wash_invisible_over_canvas(tmp_path):
    css = (":root{--cy:#3ee0a8}\n"
           ".i{background:color-mix(in srgb, var(--cy) 4%, transparent)}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 1
    k3 = [f for f in doc["findings"] if f["law"] == "K3"][0]
    assert k3["detail"]["ratio"] == 1.02
    assert k3["detail"]["alpha"] == 0.04
    assert k3["detail"]["accent"] == "--cy"
    assert ("wash over #ffffff" in k3["detail"]["reason"]
            and "--min-wash 1.1" in k3["detail"]["reason"])
    assert _laws(doc) == ["K3", "A3"]
    assert doc["census"]["canvas_from_flag"] == 1
    assert doc["census"]["washes"] == 1


def test_k3_silent_for_a_visible_wash(tmp_path):
    css = (":root{--cy:#0000cc}\n"
           ".i{background:color-mix(in srgb, var(--cy) 60%, transparent)}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 0
    assert _laws(doc) == ["A3"]
    assert doc["census"]["contrasts_measured"] == 1


def test_k3_uses_file_canvas_when_declared(tmp_path):
    css = (":root{--page-bg:#0a0a0a;--cy:#3ee0a8}\n"
           ".i{background:color-mix(in srgb, var(--cy) 4%, transparent)}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 1
    k3 = [f for f in doc["findings"] if f["law"] == "K3"][0]
    assert "file canvas" in k3["detail"]["reason"]
    assert _laws(doc) == ["K3"] and doc["census"]["canvas_from_flag"] == 0


def test_a2_thin_wash_advisory_below_k3(tmp_path):
    css = (":root{--cy:#3ee0a8}\n"
           ".i{background:color-mix(in srgb, var(--cy) 25%, transparent)}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 0
    a2 = [f for f in doc["findings"] if f["law"] == "A2"][0]
    assert a2["detail"]["alpha"] == 0.25
    assert _laws(doc) == ["A2", "A3"]
    # the wash was still measured, it simply cleared --min-wash
    assert doc["census"]["contrasts_measured"] == 1


def test_a3_only_when_washes_are_graded(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{border-color:color-mix(in srgb, var(--ac) 30%, var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 0
    assert _laws(doc) == []
    assert doc["census"]["canvas_from_flag"] == 0


def test_a4_two_rung_family_flag(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{background:color-mix(in srgb, var(--ac) 30%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 80%, var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    a4 = [f for f in doc["findings"] if f["law"] == "A4"][0]
    assert a4["detail"]["rungs"] == 2
    assert a4["detail"]["family"] == "--ac + --bg"
    css3 = css + ".c{background:color-mix(in srgb, var(--ac) 55%, var(--bg))}\n"
    rc3, doc3 = _run(tmp_path, _write(tmp_path, "b.css", css3))
    assert rc3 == 0
    assert _laws(doc3) == []          # 3 rungs -> no A4, and gaps clear K1
    assert doc3["census"]["families"] == 1


def test_a1_no_claim_when_no_theme_can_measure(tmp_path):
    css = "a{background:color-mix(in srgb, #ff0000, #00ff00, #0000ff)}\n"
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 0
    a1 = [f for f in doc["findings"] if f["law"] == "A1"][0]
    assert "exactly 2" in a1["detail"]["reason"]
    assert a1["detail"]["selector"] == "a"
    assert a1["detail"]["prop"] == "background"
    assert doc["totals"] == {"errors": 0, "advisories": 1}
    rc, _ = _run(tmp_path, _write(tmp_path, "b.css", css), "--strict")
    assert rc == 1                     # --strict promotes advisories


def test_a1_reasons_are_specific_per_failure(tmp_path):
    css = ("a{background:color-mix(in oklab, #f00, #00f)}\n"
           "b{background:color-mix(#f00, #00f)}\n"
           "c{background:color-mix(in srgb, currentColor, #00f)}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    reasons = {f["detail"]["reason"] for f in doc["findings"]
               if f["law"] == "A1"}
    assert len(reasons) == 3
    assert any("mix space 'oklab'" in r for r in reasons)
    assert any("defaults to oklab" in r for r in reasons)
    assert any("not a resolvable colour" in r for r in reasons)
    assert doc["totals"]["errors"] == 0


def test_theme_override_reclassifies_a_ladder(tmp_path):
    # Same two rungs: 1.138:1 in base (K1) and 1.059:1 in light (K1). A flat
    # token walker would call both ambiguous and report 0 errors, which is
    # how the engine stays honest about the light theme being worse.
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           "[data-theme=light]{--ac:#e04c4c}\n"
           ".a{background:color-mix(in srgb, var(--ac) 40%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 44%, var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 1
    k1 = [(f["detail"]["theme"], f["detail"]["ratio"])
          for f in doc["findings"] if f["law"] == "K1"]
    assert k1 == [("base", 1.138), ("light", 1.059)]
    assert doc["census"]["by_law"]["A4"] == 2


def test_var_fallback_law_prevents_vacuous_no_claim(tmp_path):
    # --amb is theme-ambiguous, so var(--amb) alone is a no-claim; but the
    # mix below uses a literal fallback, which IS paintable -> measured.
    css = ("a{color:color-mix(in srgb, var(--noprope, #ff0000) 50%,"
           " #0000ff)}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 0
    assert doc["census"]["mixes_evaluated"] == 1
    assert doc["census"]["mixes_unmeasurable"] == 0


def test_wash_rungs_are_composited_before_family_comparison(tmp_path):
    # 100% vs 96% of an accent where both ends are washes: comparing raw
    # premultiplied channels instead of composited paint would hide this.
    css = (":root{--cy:#0000cc}\n"
           ".a{background:color-mix(in srgb, var(--cy) 100%, transparent)}\n"
           ".b{background:color-mix(in srgb, var(--cy) 96%, transparent)}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert rc == 1
    k1 = [f for f in doc["findings"] if f["law"] == "K1"][0]
    # composited over the canvas the pair is 1.041:1 apart; raw
    # premultiplied channels would report a much larger, fictional gap.
    assert k1["detail"]["ratio"] == 1.041
    assert doc["census"]["washes"] == 2


# ------------------------------------------------------- input handling

def test_paths_and_html_style_blocks(tmp_path):
    html = ("<html>\n<body>\n<style>\n"
            ".x{color:color-mix(in oklab,#f00,#00f)}\n</style>\n<style>\n"
            ".y{background:color-mix(in srgb,#ff0000,#ffffff)}\n"
            ".z{background:color-mix(in srgb,#ff0000 2%,#ffffff)}\n"
            "</style>\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "p.html", html))
    assert rc == 0
    # offsets are file-absolute: the first <style> body starts on line 4
    assert doc["findings"][0]["where"].endswith("p.html:4")
    c = doc["census"]
    assert (c["mix_sites"], c["mixes_evaluated"], c["mixes_unmeasurable"]) \
        == (3, 2, 1)
    assert doc["inputs"] == [str(tmp_path / "p.html")]


def test_comments_are_scrubbed_but_lines_survive(tmp_path):
    css = ("/* color-mix(in srgb, #f00, #00f) is not a real site */\n"
           ".a{color:color-mix(in oklab, #f00, #00f)}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert doc["census"]["mix_sites"] == 1       # the comment is not a site
    assert doc["findings"][0]["where"].endswith("a.css:2")


def test_multiple_files_aggregate_and_sort(tmp_path):
    a = _write(tmp_path, "a.css",
               ".x{color:color-mix(in oklab,#f00,#00f)}\n")
    b = _write(tmp_path, "b.css",
               ":root{--bg:#ffffff;--ac:#000000}\n"
               ".y{background:color-mix(in srgb, var(--ac) 98%, var(--bg))}\n")
    rc, doc = _run(tmp_path, b, a)
    assert rc == 1
    assert doc["census"]["files"] == 2
    assert _laws(doc) == ["K2", "A1"]      # errors before advisories
    assert [f["law"] for f in doc["findings"] if f["law"] == "K2"] == ["K2"]


def test_decl_context_reports_selector_and_property(tmp_path):
    css = ("@media (min-width: 40rem) {\n"
           "  .card > .chip:hover {\n    border-color: color-mix(in oklab,"
           " #f00, #00f);\n  }\n}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    sel = doc["findings"][0]["detail"]["selector"]
    assert ".card" in sel and ".chip:hover" in sel
    assert doc["findings"][0]["detail"]["prop"] == "border-color"


# --------------------------------------------------------- exit contract

def test_rc2_input_laws(tmp_path):
    good = _write(tmp_path, "a.css",
                  ".a{color:color-mix(in srgb,#f00,#00f)}\n")
    assert pmc.main([]) == 2                                  # no paths
    assert pmc.main(["--file", str(tmp_path / "a.txt")]) == 2  # bad ext
    assert pmc.main(["--file", str(tmp_path / "missing.css")]) == 2
    for flag, val in [("--min-distinguish", "1.0"), ("--min-alpha", "1.5"),
                      ("--min-wash", "1.0"), ("--max-findings", "-1"),
                      ("--top", "-1"), ("--canvas", "notacolor"),
                      ("--canvas", "#ffffff80")]:
        assert pmc.main(["--file", good, flag, str(val)]) == 2, flag


def test_rc2_vacuous_run_is_not_green(tmp_path):
    css = ":root{--a:#fff}\n.b{color:var(--a)}\n"
    assert pmc.main(["--file", _write(tmp_path, "plain.css", css)]) == 2


def test_rc3_boundary_laws(tmp_path):
    assert pmc.main(["--file", "/home/jonathon/ZWork/x.css"]) == 3
    assert pmc.main(["--file", "/mnt/backup/y.css"]) == 3
    assert pmc.main(["--file", "http://192.168.1.20/a.css"]) == 3
    assert pmc.main(["--file", "10.1.2.3.css"]) == 3
    assert pmc.main(["--file", "/tmp/nude.css"]) == 3
    bad = _write(tmp_path, "vulgar.css",
                 ".a{--nude:1;color:color-mix(in srgb,#f00,#00f)}\n")
    assert pmc.main(["--file", bad]) == 3          # banned word in content


def test_boundary_guard_never_echoes_the_path(tmp_path, capsys):
    pmc.main(["--file", "/home/jonathon/ZWork/private-name.css"])
    err = capsys.readouterr().err
    assert "ZWork" not in err and "private-name" not in err
    assert "protected path" in err


# ------------------------------------------------------------ reporting

def test_json_document_shape_is_stable(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{background:color-mix(in srgb, var(--ac) 50%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 52%, var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css))
    assert sorted(doc) == ["census", "findings", "inputs", "knobs", "schema",
                           "sources", "tool", "totals", "version"]
    assert doc["schema"] == SCHEMA
    assert doc["tool"] == "palette_mix_contrast_cli"
    assert doc["knobs"] == {"canvas_label": "#ffffff", "min_alpha": 0.3,
                            "min_distinguish": 1.2, "min_wash": 1.1}
    assert doc["sources"] == list(pmc.SOURCES)
    assert all(("law" in f and "where" in f and "detail" in f)
               for f in doc["findings"])


def test_byte_deterministic_across_runs(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           "[data-theme=light]{--ac:#e04c4c}\n"
           ".a{background:color-mix(in srgb, var(--ac) 40%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 44%, var(--bg))}\n")
    f = _write(tmp_path, "a.css", css)
    one = tmp_path / "one.json"
    two = tmp_path / "two.json"
    assert pmc.main(["--file", f, "--json-out", str(one)]) == 1
    assert pmc.main(["--file", f, "--json-out", str(two)]) == 1
    assert one.read_bytes() == two.read_bytes()


def test_json_stdout_and_markdown_outputs(tmp_path, capsys):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{background:color-mix(in srgb, var(--ac) 50%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 52%, var(--bg))}\n")
    f = _write(tmp_path, "a.css", css)
    md = tmp_path / "report.md"
    rc = pmc.main(["--file", f, "--json", "--md-out", str(md)])
    assert rc == 1
    printed = json.loads(capsys.readouterr().out)
    assert printed["census"]["by_law"]["K1"] == 1
    text = md.read_text(encoding="utf-8")
    assert text.startswith("# palette_mix_contrast_cli ")
    assert "| K1 |" in text and "Sources:" in text


def test_max_findings_limits_rows_but_keeps_true_totals(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{background:color-mix(in srgb, var(--ac) 40%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 44%, var(--bg))}\n")
    rc, doc = _run(tmp_path, _write(tmp_path, "a.css", css),
                   "--max-findings", "1")
    assert rc == 1
    assert len(doc["findings"]) == 1
    assert doc["totals"]["errors"] == 1
    assert doc["totals"]["errors_all"] == 1
    assert doc["totals"]["advisories_all"] == 1


def test_top_zero_suppresses_the_table(tmp_path):
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{background:color-mix(in srgb, var(--ac) 50%, var(--bg))}\n"
           ".b{background:color-mix(in srgb, var(--ac) 52%, var(--bg))}\n")
    f = _write(tmp_path, "a.css", css)
    md = tmp_path / "r.md"
    assert pmc.main(["--file", f, "--md-out", str(md), "--top", "0"]) == 1
    text = md.read_text(encoding="utf-8")
    assert "| law |" not in text
    assert "census lines intact" not in text      # header bullets only
    assert "- files 1 |" in text


def test_reader(tmp_path):
    """Regression guard: the CLI never writes outside --json-out/--md-out."""
    css = (":root{--bg:#ffffff;--ac:#000000}\n"
           ".a{color:color-mix(in srgb, var(--ac) 50%, var(--bg))}\n")
    f = _write(tmp_path, "a.css", css)
    before = sorted(p.name for p in tmp_path.iterdir())
    _run(tmp_path, f)
    after = [p.name for p in tmp_path.iterdir() if p.name in before]
    assert sorted(after) == before
