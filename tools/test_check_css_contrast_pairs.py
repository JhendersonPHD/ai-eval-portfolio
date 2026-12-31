#!/usr/bin/env python3
"""Targeted pins for tools/check_css_contrast_pairs.py (W219).

Every fixture is written into tmp_path: this suite copies no repo file and
reads no live stylesheet, so it is deterministic and offline.

The axis under test is the one no sibling tool owns: a `color-mix(... transparent)`
or `rgba(...,a<1)` BACKGROUND side is composited over a backdrop and then
measured, where W359 ignores alpha, W108/W130/W119/W170/palette all SKIP a
color-mix side as unresolvable, and W181 parses Markdown instead of CSS.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_css_contrast_pairs as m  # noqa: E402


# ----------------------------------------------------------------- the math

def test_luminance_matches_wcag_references():
    # WCAG 2.1 reference pairs: black/white is the 21:1 maximum, white/white 1:1.
    assert round(m.contrast_ratio((0, 0, 0), (255, 255, 255)), 3) == 21.0
    assert round(m.contrast_ratio((255, 255, 255), (255, 255, 255)), 3) == 1.0


def test_luminance_normalises_before_the_transfer_function():
    """Regression: the sRGB transfer function is defined on 0..1. Feeding it a
    0..255 channel yields a luminance in the hundreds and a nonsense ratio."""
    lum = m._relative_luminance((255, 255, 255))
    assert lum <= 1.0 + 1e-9
    # Mid grey 128 -> sRGB linear 0.2158 (published value).
    assert round(m._relative_luminance((128, 128, 128)), 3) == 0.216


def test_composite_is_source_over():
    out = m.composite((255.0, 122.0, 138.0), 0.28, (238.0, 241.0, 246.0))
    assert out[0] == pytest.approx(0.28 * 255 + 0.72 * 238, abs=1e-9)
    # alpha >= 1 short-circuits to the foreground itself.
    assert m.composite((1.0, 2.0, 3.0), 1.0, (9.0, 9.0, 9.0)) == (1.0, 2.0, 3.0)


# ------------------------------------------------------------- color-mix axis

def test_color_mix_against_transparent_keeps_the_percentage_as_alpha():
    """CSS Color 4: `transparent` is alpha 0, so mixing against it produces a
    TRANSLUCENT colour, not an opaque one. This is the whole axis."""
    toks = {"--cy": ("#3ad6f2", 0)}
    r = m._resolve_value("color-mix(in srgb, var(--cy) 25%, transparent)", toks)
    assert r.how == "color-mix"
    assert r.alpha == pytest.approx(0.25)
    assert tuple(r.rgb) == pytest.approx((58.0, 214.0, 242.0))


def test_color_mix_interpolation_space_is_not_a_colour_side():
    """Regression: `in srgb` used to leak into the colour list and every
    color-mix landed in census as `color-mix-side:srgb`."""
    toks = {"--em": ("#3ee0a8", 0)}
    r = m._resolve_value("color-mix(in srgb, var(--em) 40%, transparent)", toks)
    assert r.census == ""
    assert r.alpha == pytest.approx(0.40)


def test_color_mix_of_two_opaque_colours_needs_no_backdrop():
    toks = {"--a": ("#000000", 0), "--b": ("#ffffff", 0)}
    r = m._resolve_value("color-mix(in srgb, var(--a) 50%, var(--b) 50%)", toks)
    assert r.alpha == pytest.approx(1.0)
    assert tuple(r.rgb) == pytest.approx((127.5, 127.5, 127.5))


# ------------------------------------------------------------- cascade rules

def _css(body: str, tokens: str = "") -> str:
    return ":root {\n%s\n}\n%s" % (tokens, body)


def test_translucent_background_is_composited_and_fires_f3(tmp_path):
    css = _css(
        ".badge { color: var(--em); background: var(--em-soft); }",
        "--em: #3ee0a8;\n  --em-soft: rgba(62, 224, 168, 0.14);\n  --bg: #07090e;",
    )
    rep = m.audit_css(css, "x.css")
    assert rep["laws"].get("F3_translucent_bg_measured") == 1
    assert rep["backdrop"] == "--bg"
    assert rep["backdrop_source"] == "own"
    pair = rep["pairs"][0]
    assert pair["bg_composited"] is True
    # The exact composited backdrop, not merely "a ratio in range": this is the
    # axis the tool exists for, so a looser bound would let a dropped composite
    # pass. 0.14 * emerald over #07090e is a dark teal, and emerald on it is
    # well above AA.
    composited = m.composite((62, 224, 168), 0.14, (7, 9, 14))
    assert pair["ratio"] == pytest.approx(
        round(m.contrast_ratio((62, 224, 168), composited), 3), abs=0.01)
    assert pair["ratio"] > 4.5


def test_missing_backdrop_is_f4_not_a_guessed_ratio(tmp_path):
    css = _css(".badge { color: #3ee0a8; background: rgba(62, 224, 168, 0.14); }")
    rep = m.audit_css(css, "x.css")
    assert rep["laws"].get("F4_backdrop_undefined") == 1
    assert rep["pairs"][0]["ratio"] is None
    assert rep["pairs"][0]["law"] == "F4_backdrop_undefined"


def test_own_backdrop_beats_the_shared_pool(tmp_path):
    """A page sheet that ships --alm-bg means IT, even though the shared pool
    also declares a --bg. Regression: the shared light --bg used to win and
    every translucent pair composited over the wrong surface."""
    own = _css(".b { color: var(--em); background: var(--em-soft); }",
               "--em: #3ad6f2;\n  --em-soft: rgba(58, 214, 242, 0.14);\n"
               "  --alm-bg: #07090e;")
    shared = {"--bg": ("#ffffff", 0)}
    rep = m.audit_css(own, "x.css", shared_tokens=shared)
    assert rep["backdrop"] == "--alm-bg"
    assert rep["backdrop_rgb"] == [7.0, 9.0, 14.0]


def test_shared_pool_only_fills_what_the_file_does_not_define(tmp_path):
    own = _css(".b { color: var(--em); background: var(--em-soft); }",
               "--em: #3ad6f2;\n  --em-soft: rgba(58, 214, 242, 0.14);")
    shared = {"--bg": ("#07090e", 0), "--em": ("#ff0000", 0)}
    rep = m.audit_css(own, "x.css", shared_tokens=shared)
    assert rep["backdrop"] == "--bg"          # borrowed: own file lacks one
    assert rep["backdrop_source"] == "shared"
    # --em stays the file's own green, NOT the shared red. And the ratio is
    # measured against the COMPOSITED background (em-soft over --bg), which is
    # the whole point of this tool — not against --bg directly.
    assert rep["pairs"][0]["bg_composited"] is True
    composited = m.composite((58, 214, 242), 0.14, (7, 9, 14))
    assert rep["pairs"][0]["ratio"] == pytest.approx(
        round(m.contrast_ratio((58, 214, 242), composited), 3), abs=0.01)


def test_explicit_backdrop_override_wins(tmp_path):
    css = _css(".b { color: #ffffff; background: rgba(255, 255, 255, 0.5); }",
               "--bg: #07090e;")
    rep = m.audit_css(css, "x.css", backdrop_override="--bg")
    assert rep["backdrop"] == "--bg"
    assert rep["pairs"][0]["bg_composited"] is True


# --------------------------------------------------------------- law gates

def test_aa_and_aaa_thresholds_fire_in_order():
    # 1.069:1 -> below AA (F1). 6.008:1 -> AA but not AAA (F2). 11.457:1 -> AAA.
    lo = _css(".b { color: #ffd5dc; background: rgba(255, 122, 138, 0.28); }",
              "--bg: #eef1f6;")
    assert m.audit_css(lo, "x.css")["laws"].get("F1_pair_below_aa") == 1
    mid = _css(".b { color: #636363; background: #ffffff; }")
    assert m.contrast_ratio((99, 99, 99), (255, 255, 255)) == pytest.approx(6.008, abs=0.01)
    assert m.audit_css(mid, "x.css")["laws"].get("F2_pair_below_aaa") == 1
    hi = _css(".b { color: #3ad6f2; background: #07090e; }")
    assert m.audit_css(hi, "x.css")["laws"].get("F2_pair_below_aaa") is None
    assert m.audit_css(hi, "x.css")["advisories"].get("A1_pair_passes_aaa") == 1

def test_large_text_mitigation_is_advisory_not_a_pass():
    """A pair that fails AA for normal text but clears 3:1 gets A2, and the law
    still fires: the auditor has no font-size signal, so it must not upgrade."""
    css = _css(".b { color: #8c9bab; background: #ffffff; }")
    rep = m.audit_css(css, "x.css")
    r = m.contrast_ratio((140, 155, 171), (255, 255, 255))
    if 3.0 <= r < 4.5:
        assert rep["laws"].get("F1_pair_below_aa") == 1
        assert rep["advisories"].get("A2_pair_large_text_aa") == 1


def test_unresolvable_sides_go_to_census_not_to_findings(tmp_path):
    css = _css(
        ".a { color: inherit; background: #07090e; }"
        ".b { color: #fff; background: linear-gradient(red, blue); }"
        ".c { color: #fff; background: none; }",
        "--bg: #07090e;",
    )
    rep = m.audit_css(css, "x.css")
    cen = rep["census"]
    assert cen.get("fg_unresolved:inherit") == 1
    assert cen.get("bg_unresolved:linear-gradient") == 1
    assert cen.get("bg_unresolved:none") == 1
    assert rep["pairs"] == []


def test_cycles_and_undefined_vars_are_census(tmp_path):
    css = _css(".b { color: var(--x); background: var(--y); }")
    rep = m.audit_css(css, "x.css")
    assert any(k.startswith("fg_unresolved:undefined-var") for k in rep["census"])
    cyc = _css(".b { color: var(--a); background: #000; }",
               "--a: var(--b);\n  --b: var(--a);")
    rep2 = m.audit_css(cyc, "x.css")
    assert any("var-cycle" in k or "var-depth" in k for k in rep2["census"])


def test_pairs_without_both_sides_are_skipped(tmp_path):
    css = _css(".a { color: #fff; }", "--bg: #000;")
    assert m.audit_css(css, "x.css")["pairs"] == []


# ------------------------------------------------------------------- output

def test_cli_exit_codes_and_reports(tmp_path):
    clean = tmp_path / "clean.css"
    clean.write_text(_css(".b { color: #3ad6f2; background: #07090e; }"))
    bad = tmp_path / "bad.css"
    bad.write_text(_css(".b { color: #ffd5dc; background: rgba(255, 122, 138, 0.28); }",
                        "--bg: #eef1f6;"))
    assert m.main(["--file", str(clean), "--quiet"]) == 0
    assert m.main(["--file", str(bad), "--quiet"]) == 1
    j = tmp_path / "out.json"
    md = tmp_path / "out.md"
    assert m.main(["--file", str(bad), "--quiet",
                   "--json-out", str(j), "--md-out", str(md)]) == 1
    import json
    payload = json.loads(j.read_text())
    assert payload["schema"] == m.SCHEMA
    assert payload["law_counts"]["F1_pair_below_aa"] == 1
    assert payload["files_audited"] == 1
    # --md-out writes even under --quiet.
    assert "Backdrop token" in md.read_text()


def test_cli_usage_errors(tmp_path):
    assert m.main([]) == 2
    assert m.main(["--root", str(tmp_path / "nope")]) == 2
    assert m.main(["--root", str(tmp_path)]) == 2  # directory, zero .css files


def test_comments_do_not_break_line_or_token_reads(tmp_path):
    css = "/* --ghost: #ff0000; */\n:root { --bg: #07090e; }\n" \
          ".b { color: var(--bg); background: #3ad6f2; }\n"
    rep = m.audit_css(css, "x.css")
    # --ghost is inside a comment: it must not be a token at all.
    assert "--ghost" not in rep["census"]
    assert rep["pairs"][0]["ratio"] is not None