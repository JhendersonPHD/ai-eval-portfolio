"""Offline tests for dark_contrast_remediation_cli.py (W501).

Fixtures are tiny synthetic CSS/JSON written under tmp_path. The behaviours
under test are the WCAG ratio, the reachability bound, the remediation search,
and pair-for-pair parity with the W74 incumbent — not attribute presence.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import dark_contrast_remediation_cli as cli  # noqa: E402


# --- WCAG reference values ---------------------------------------------------


def test_black_on_white_is_21():
    assert cli.contrast_ratio((0, 0, 0), (1, 1, 1)) == pytest.approx(21.0)


def test_identical_colours_are_1():
    assert cli.contrast_ratio((1, 1, 1), (1, 1, 1)) == pytest.approx(1.0)


def test_767676_on_white_is_the_aa_boundary():
    """#767676 is the canonical darkest grey that clears 4.5:1 on white."""
    fg = cli.parse_color("#767676")[:3]
    r = cli.contrast_ratio(fg, (1, 1, 1))
    assert r == pytest.approx(4.542, abs=1e-3)
    assert r >= 4.5


def test_777777_on_white_fails_aa():
    fg = cli.parse_color("#777777")[:3]
    assert cli.contrast_ratio(fg, (1, 1, 1)) < 4.5


def test_ratio_is_symmetric():
    a, b = cli.parse_color("#0b0d12")[:3], cli.parse_color("#e9edf4")[:3]
    assert cli.contrast_ratio(a, b) == pytest.approx(cli.contrast_ratio(b, a))


def test_rel_luminance_anchors():
    assert cli.rel_luminance((0, 0, 0)) == pytest.approx(0.0)
    assert cli.rel_luminance((1, 1, 1)) == pytest.approx(1.0)


def test_aa_is_always_reachable_by_foreground_alone():
    """max(ratio(white,bg), ratio(black,bg)) >= 4.58 for every backdrop L."""
    worst = min(cli.max_achievable_ratio((v, v, v))
                for v in (i / 500.0 for i in range(501)))
    assert worst >= 4.5
    assert worst == pytest.approx(4.588, abs=5e-3)


def test_aaa_is_not_always_reachable():
    """A mid-luminance backdrop caps below 7:1 for every possible foreground.

    The cap sits where white-on-bg equals black-on-bg: relative luminance
    (L+0.05)^2 = 0.0525 -> L = 0.179, the 4.588 figure the test above measures.
    sRGB 0.46 is that grey.
    """
    mid = (0.46, 0.46, 0.46)
    assert cli.rel_luminance(mid) == pytest.approx(0.179, abs=2e-3)
    assert cli.max_achievable_ratio(mid) < 7.0
    assert cli.max_achievable_ratio((0.0, 0.0, 0.0)) >= 7.0
    assert cli.max_achievable_ratio((1.0, 1.0, 1.0)) >= 7.0


# --- colour parsing ----------------------------------------------------------


@pytest.mark.parametrize("raw,expected", [
    ("#fff", (1.0, 1.0, 1.0, 1.0)),
    ("#ffffff", (1.0, 1.0, 1.0, 1.0)),
    ("#00000080", (0.0, 0.0, 0.0, 128 / 255.0)),
    ("rgb(255,0,0)", (1.0, 0.0, 0.0, 1.0)),
    ("rgb(255 0 0)", (1.0, 0.0, 0.0, 1.0)),
    ("rgba(0,0,0,.5)", (0.0, 0.0, 0.0, 0.5)),
    ("rgba(0,0,0,50%)", (0.0, 0.0, 0.0, 0.5)),
    ("#eef1f6;", (0xee / 255.0, 0xf1 / 255.0, 0xf6 / 255.0, 1.0)),
])
def test_parse_color_accepts(raw, expected):
    got = cli.parse_color(raw)
    assert got is not None
    assert got == pytest.approx(expected, abs=1e-6)


@pytest.mark.parametrize("raw", [
    "var(--x)", "color-mix(in oklch, red, blue)", "red", "#ff", "#12345",
    "oklch(0.5 0.1 200)", "rgb(300,0,0)", "rgba(0,0,0,2)", "", None, 6.0,
    "linear-gradient(#fff,#000)",
])
def test_parse_color_rejects(raw):
    assert cli.parse_color(raw) is None


def test_to_hex_roundtrip():
    assert cli.to_hex(cli.parse_color("#0b0d12")) == "#0b0d12"


def test_composite_is_source_over():
    out = cli.composite((1.0, 0.0, 0.0, 0.5), (0.0, 0.0, 0.0))
    assert out == pytest.approx((0.5, 0.0, 0.0))


# --- OKLab -------------------------------------------------------------------


@pytest.mark.parametrize("hexv", ["#eef2f8", "#0b0d12", "#ff0000", "#00ff00",
                                 "#0000ff", "#7c5dff"])
def test_oklab_roundtrip(hexv):
    rgb = cli.parse_color(hexv)[:3]
    back = cli.oklab_to_srgb(cli.srgb_to_oklab(rgb))
    assert max(abs(a - b) for a, b in zip(rgb, back)) < 1e-5


def test_gamut_clip_preserves_lightness():
    lab = cli.srgb_to_oklab(cli.parse_color("#00ff00")[:3])
    clipped = cli.gamut_clip(lab[0], lab[1] * 4.0, lab[2] * 4.0)
    assert clipped[0] == pytest.approx(lab[0])
    assert cli._in_gamut(clipped)


def test_gamut_clip_is_identity_inside_gamut():
    lab = cli.srgb_to_oklab(cli.parse_color("#7c5dff")[:3])
    assert cli.gamut_clip(*lab) == pytest.approx(lab)


# --- remediation search ------------------------------------------------------


def test_remediation_reaches_the_target():
    fg = cli.parse_color("#9a6408")
    bg = cli.parse_color("#eef1f6")
    rem = cli.find_remediation(fg, bg, 4.5)
    assert rem is not None
    new = cli.parse_color(rem["new_fg_hex"])
    assert cli.ratio_span(new, bg)[0] >= 4.5


def test_remediation_holds_hue_and_chroma_direction():
    """The fix moves OKLab L, not a and b — it is the same colour, lighter."""
    fg = cli.parse_color("#0a7f9c")
    bg = cli.parse_color("#eef1f6")
    rem = cli.find_remediation(fg, bg, 4.5)
    lab0 = cli.srgb_to_oklab(fg[:3])
    lab1 = cli.srgb_to_oklab(cli.parse_color(rem["new_fg_hex"])[:3])
    assert abs(lab1[1] - lab0[1]) < 0.01
    assert abs(lab1[2] - lab0[2]) < 0.01
    assert abs(lab1[0] - lab0[0]) > 1e-3


def test_remediation_picks_the_nearer_direction():
    """A dark fg on a dark bg must move lighter, not darker."""
    fg = cli.parse_color("#3a4252")
    bg = cli.parse_color("#0b0d12")
    rem = cli.find_remediation(fg, bg, 4.5)
    assert rem["direction"] == "lighter"


def test_remediation_is_minimal_not_a_jump_to_extreme():
    fg = cli.parse_color("#9a6408")
    bg = cli.parse_color("#eef1f6")
    rem = cli.find_remediation(fg, bg, 4.5)
    assert rem["new_ratio_min"] < 4.5 + 0.05


def test_remediation_none_when_target_unreachable():
    fg = cli.parse_color("#888888")
    bg = cli.parse_color("#808080")
    assert cli.find_remediation(fg, bg, 21.0) is None


def test_alpha_remediation_raises_alpha_not_colour():
    fg = cli.parse_color("rgba(16,28,48,.12)")
    bg = cli.parse_color("#ffffff")
    rem = cli.find_remediation(fg, bg, 3.0)
    assert rem is not None
    assert rem["direction"] == "alpha"
    assert rem["new_fg_alpha"] > 0.12
    assert rem["delta_e"] == 0.0
    new = cli.parse_color(rem["new_fg_rgba"])
    assert cli.ratio_span(new, bg)[0] >= 3.0


def test_alpha_remediation_keeps_the_hue_identical():
    fg = cli.parse_color("rgba(150,176,215,.10)")
    bg = cli.parse_color("#0e131c")
    rem = cli.find_remediation(fg, bg, 3.0)
    new = cli.parse_color(rem["new_fg_rgba"])
    assert new[:3] == pytest.approx(fg[:3], abs=1.5 / 255.0)


def test_alpha_remediation_none_when_colour_itself_cannot_reach():
    fg = cli.parse_color("rgba(128,128,128,.10)")
    bg = cli.parse_color("#808080")
    assert cli.find_alpha_remediation(fg, bg, 3.0) is None


def test_opaque_fg_skips_the_alpha_path():
    fg = cli.parse_color("#9a6408")
    bg = cli.parse_color("#eef1f6")
    assert cli.find_alpha_remediation(fg, bg, 4.5) is None


# --- fixtures ----------------------------------------------------------------


def css(root, light=None):
    out = [":root{"]
    out += ["  %s:%s;" % kv for kv in root.items()]
    out.append("}")
    if light:
        out.append("[data-theme=light]{")
        out += ["  %s:%s;" % kv for kv in light.items()]
        out.append("}")
    return "\n".join(out) + "\n"


def write_css(tmp_path, root, light=None, name="t.css"):
    p = tmp_path / name
    p.write_text(css(root, light), encoding="utf-8")
    return p


def write_pairs(tmp_path, pairs, name="pairs.json"):
    p = tmp_path / name
    p.write_text(json.dumps({"pairs": pairs}), encoding="utf-8")
    return p


def write_json(tmp_path, tokens, name="tokens.json"):
    p = tmp_path / name
    p.write_text(json.dumps({"tokens": tokens}), encoding="utf-8")
    return p


def laws(d):
    return sorted(f["law"] for f in d["findings"])


def errors(d):
    return sorted(f["law"] for f in d["findings"] if f["grade"] == "ERROR")


def row(d, pid, theme=None):
    for r in d["rows"]:
        if r["id"] == pid and (theme is None or r["theme"] == theme):
            return r
    raise AssertionError("no row %r/%r" % (pid, theme))


# --- input law ---------------------------------------------------------------


def test_missing_file_is_input_law(tmp_path):
    with pytest.raises(cli.InputLaw):
        cli.analyse(str(tmp_path / "nope.json"))


def test_bad_json_is_input_law(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(cli.InputLaw):
        cli.analyse(str(p))


def test_css_without_pairs_is_input_law(tmp_path):
    p = write_css(tmp_path, {"--fg": "#ffffff", "--bg": "#000000"})
    with pytest.raises(cli.InputLaw) as e:
        cli.analyse(str(p))
    assert "W226" in str(e.value)


def test_css_with_no_token_block_is_input_law(tmp_path):
    p = tmp_path / "empty.css"
    p.write_text("body{color:red}", encoding="utf-8")
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--x", "bg": "--y"}])
    with pytest.raises(cli.InputLaw):
        cli.analyse(str(p), str(pairs))


def test_zero_pairs_is_input_law(tmp_path):
    p = write_json(tmp_path, [])
    with pytest.raises(cli.InputLaw):
        cli.analyse(str(p))


def test_non_object_pair_is_input_law(tmp_path):
    p = tmp_path / "p.json"
    p.write_text(json.dumps({"tokens": ["nope"]}), encoding="utf-8")
    with pytest.raises(cli.InputLaw):
        cli.analyse(str(p))


def test_input_law_rc_is_2(tmp_path, capsys):
    assert cli.main([str(tmp_path / "nope.json")]) == 2


# --- clean / graded ----------------------------------------------------------


def test_clean_pair_has_no_findings(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#ffffff", "bg": "#000000",
                               "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert d["findings"] == []
    assert d["rc"] == 0
    assert d["census"]["pairs_judged"] == 1


def test_below_aa_is_error_with_a_fix(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#9a6408", "bg": "#eef1f6",
                               "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert errors(d) == ["C1"]
    assert d["rc"] == 1
    r = row(d, "a")
    assert r["aa_pass"] is False
    assert r["remediation"]["target_level"] == "AA"
    assert r["remediation"]["new_ratio_min"] >= 4.5


def test_below_aaa_only_is_advisory_and_aaa_targeted(tmp_path):
    # #767676 on white is 4.54: AA pass, AAA fail
    p = write_json(tmp_path, [{"id": "a", "fg": "#767676", "bg": "#ffffff",
                               "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert errors(d) == []
    assert laws(d) == ["C2"]
    assert d["rc"] == 0
    assert row(d, "a")["remediation"]["target_level"] == "AAA"


def test_require_aaa_promotes_c2_to_error(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#767676", "bg": "#ffffff",
                               "role": "text"}])
    doc = cli.analyse(str(p))
    assert cli.merge([doc], require_aaa=False)["rc"] == 0
    assert cli.merge([cli.analyse(str(p))], require_aaa=True)["rc"] == 1


def test_backdrop_blocked_aaa_is_reported(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#ffffff", "bg": "#5a5a5a",
                               "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert "C3" in laws(d)
    assert row(d, "a")["max_achievable_ratio"] < 7.0


def test_non_text_role_has_no_aaa(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#767676", "bg": "#ffffff",
                               "role": "non-text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert row(d, "a")["aaa_target"] is None
    assert row(d, "a")["aaa_pass"] is None
    assert "C2" not in laws(d)


def test_large_text_uses_the_3_to_1_threshold(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#8a8a8a", "bg": "#ffffff",
                               "role": "large-text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert row(d, "a")["aa_target"] == 3.0
    assert row(d, "a")["aa_pass"] is True


def test_unknown_role_falls_back_to_text_with_a1(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#8a8a8a", "bg": "#ffffff",
                               "role": "eyebrow"}])
    d = cli.merge([cli.analyse(str(p))])
    assert row(d, "a")["role"] == "text"
    assert "A1" in laws(d)
    assert row(d, "a")["aa_pass"] is False


@pytest.mark.parametrize("raw,role", [
    ("text", "text"), ("body", "text"), ("LARGE", "large-text"),
    ("large_text", "large-text"), ("ui", "non-text"), ("boundary", "non-text"),
    ("NON-TEXT", "non-text"),
])
def test_role_aliases(raw, role):
    assert cli.normalise_role(raw) == (role, True)


def test_unparseable_colour_is_c4_and_ungraded(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "var(--x)", "bg": "#ffffff",
                               "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert errors(d) == ["C4"]
    assert row(d, "a")["judged"] is False
    assert row(d, "a")["remediation"] is None


def test_unresolved_token_is_c5_not_c4(tmp_path):
    """A missing token must not be reported as a malformed colour.

    C4 sends the owner to the declaration; C5 sends them to the manifest. Pinning
    the precedence is the point — the old code emitted both for one defect.
    """
    p = write_css(tmp_path, {"--fg": "#ffffff", "--bg": "#000000"})
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--nope"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert laws(d) == ["C5"]
    assert "--nope" in [f["detail"] for f in d["findings"] if f["law"] == "C5"][0]
    assert row(d, "a")["judged"] is False
    assert d["rc"] == 1


def test_malformed_colour_is_c4_not_c5(tmp_path):
    p = write_css(tmp_path, {"--fg": "var(--x)", "--bg": "#000000"})
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert laws(d) == ["C4"]


# --- themes ------------------------------------------------------------------


def test_theme_block_overrides_root(tmp_path):
    p = write_css(tmp_path, {"--fg": "#eef2f8", "--bg": "#07090e"},
                  light={"--fg": "#0a1018", "--bg": "#eef1f6"})
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert sorted({r["theme"] for r in d["rows"]}) == ["dark", "light"]
    assert row(d, "a", "dark")["fg_hex"] == "#eef2f8"
    assert row(d, "a", "light")["fg_hex"] == "#0a1018"


def test_root_is_labelled_dark(tmp_path):
    p = write_css(tmp_path, {"--fg": "#ffffff", "--bg": "#000000"})
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert d["rows"][0]["theme"] == "dark"


def test_token_only_in_root_resolves_into_theme(tmp_path):
    p = write_css(tmp_path, {"--fg": "#ffffff", "--bg": "#000000",
                             "--accent": "#ff0000"},
                  light={"--bg": "#ffffff"})
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--accent", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert row(d, "a", "light")["fg_source"] == "dark"
    assert row(d, "a", "light")["bg_source"] == "light"


def test_non_theme_blocks_are_ignored(tmp_path):
    p = tmp_path / "t.css"
    p.write_text(":root{--fg:#ffffff;--bg:#000000}\n"
                 ".btn{--fg:#123456}\n"
                 "@media (max-width:600px){:root{--bg:#111111}}\n",
                 encoding="utf-8")
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert row(d, "a")["fg_hex"] == "#ffffff"
    assert row(d, "a")["bg_hex"] == "#000000"


def test_media_scoped_root_does_not_overwrite_the_theme(tmp_path):
    """A conditional :root override must not become the graded colour.

    The flat regex parser used to lift --bg out of the @media block and merge it
    into the unconditional theme, so the audit reported a value that only paints
    under 600px. It is now graded as the unconditional value and surfaced as A5.
    """
    p = tmp_path / "t.css"
    p.write_text(":root{--fg:#ffffff;--bg:#000000}\n"
                 "@media (max-width:600px){:root{--bg:#111111}}\n",
                 encoding="utf-8")
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    doc = cli.analyse(str(p), str(pairs))
    d = cli.merge([doc])
    assert row(d, "a")["bg_hex"] == "#000000"
    assert doc["conditional_themes"] == ["dark"]
    a5 = [f for f in d["findings"] if f["law"] == "A5"]
    assert len(a5) == 1
    assert a5[0]["id"] == "--bg"
    assert "#111111" in a5[0]["detail"]


def test_identical_conditional_declaration_is_not_reported(tmp_path):
    p = tmp_path / "t.css"
    p.write_text(":root{--fg:#ffffff;--bg:#000000}\n"
                 "@media print{:root{--bg:#000000}}\n",
                 encoding="utf-8")
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert "A5" not in laws(d)


def test_conditional_only_sheet_is_input_law(tmp_path):
    p = tmp_path / "t.css"
    p.write_text("@media (max-width:600px){:root{--bg:#111111}}\n",
                 encoding="utf-8")
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    with pytest.raises(cli.InputLaw):
        cli.analyse(str(p), str(pairs))


def test_comments_are_stripped(tmp_path):
    p = tmp_path / "t.css"
    p.write_text("/* --fg:#ff0000 */\n:root{--fg:#ffffff;--bg:#000000}\n",
                 encoding="utf-8")
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert row(d, "a")["fg_hex"] == "#ffffff"


# --- translucent backdrops ---------------------------------------------------


def test_unpinned_translucent_bg_is_a_range(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#000000",
                               "bg": "rgba(0,0,0,.5)", "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    r = row(d, "a")
    assert r["ratio_min"] < r["ratio_max"]
    assert "A3" in laws(d)


def test_pinned_under_collapses_the_range(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#9a6408",
                               "bg": "rgba(154,100,8,.10)",
                               "under": "#ffffff", "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    r = row(d, "a")
    assert r["ratio_min"] == pytest.approx(r["ratio_max"])
    assert "A3" not in laws(d)
    assert r["under_hex"] == "#ffffff"


def test_pinned_under_matches_manual_composite(tmp_path):
    fg = cli.parse_color("#9a6408")
    tint = cli.parse_color("rgba(154,100,8,.10)")
    panel = cli.parse_color("#ffffff")
    expect = cli.contrast_ratio(fg[:3], cli.composite(tint, panel[:3]))
    p = write_json(tmp_path, [{"id": "a", "fg": "#9a6408",
                               "bg": "rgba(154,100,8,.10)",
                               "under": "#ffffff", "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert row(d, "a")["ratio_min"] == pytest.approx(expect)


def test_translucent_under_is_c4(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#000000", "bg": "rgba(0,0,0,.5)",
                               "under": "rgba(255,255,255,.5)", "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert "C4" in laws(d)
    assert row(d, "a")["under_hex"] is None


def test_under_token_resolves_from_css(tmp_path):
    p = write_css(tmp_path, {"--fg": "#9a6408", "--soft": "rgba(154,100,8,.10)",
                             "--panel": "#ffffff"})
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--soft",
                                    "under": "--panel"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert row(d, "a")["under_hex"] == "#ffffff"
    assert row(d, "a")["ratio_min"] == pytest.approx(row(d, "a")["ratio_max"])


def test_alpha_capped_pair_reports_the_alpha_fix(tmp_path):
    p = write_json(tmp_path, [{"id": "h", "fg": "rgba(16,28,48,.12)",
                               "bg": "#ffffff", "role": "non-text"}])
    d = cli.merge([cli.analyse(str(p))])
    r = row(d, "h")
    assert r["aa_pass"] is False
    assert r["remediation"]["direction"] == "alpha"
    assert "A4" not in laws(d)


def test_a4_fires_when_the_sweep_blocks_a_fix(tmp_path):
    """A translucent backdrop over both black and white admits no single fix."""
    p = write_json(tmp_path, [{"id": "a", "fg": "rgba(128,128,128,.10)",
                               "bg": "rgba(128,128,128,.10)", "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert "A4" in laws(d)
    assert row(d, "a")["remediation"] is None


# --- duplicate ids -----------------------------------------------------------


def test_identical_duplicate_row_is_audited_once(tmp_path):
    row_ = {"id": "a", "fg": "#ffffff", "bg": "#000000", "role": "text"}
    p = write_json(tmp_path, [row_, dict(row_)])
    d = cli.merge([cli.analyse(str(p))])
    assert d["census"]["pairs_audited"] == 1
    assert "A2" in laws(d)


def test_same_id_different_colours_are_both_audited(tmp_path):
    p = write_json(tmp_path, [
        {"id": "a", "fg": "#ffffff", "bg": "#000000", "role": "text"},
        {"id": "a", "fg": "#000000", "bg": "#ffffff", "role": "text"}])
    d = cli.merge([cli.analyse(str(p))])
    assert d["census"]["pairs_audited"] == 2
    assert {r["id"] for r in d["rows"]} == {"a", "a#2"}
    assert "A2" in laws(d)


def test_duplicate_ids_do_not_collide_across_themes(tmp_path):
    p = write_css(tmp_path, {"--fg": "#eef2f8", "--bg": "#07090e"},
                  light={"--fg": "#0a1018", "--bg": "#eef1f6"})
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"},
                                   {"id": "a", "fg": "--fg", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    assert d["census"]["pairs_audited"] == 2


# --- merge / rc --------------------------------------------------------------


def test_merge_aggregates_two_files(tmp_path):
    a = write_json(tmp_path, [{"id": "a", "fg": "#ffffff", "bg": "#000000"}],
                   name="a.json")
    b = write_json(tmp_path, [{"id": "b", "fg": "#000000", "bg": "#ffffff"}],
                   name="b.json")
    d = cli.merge([cli.analyse(str(a)), cli.analyse(str(b))])
    assert d["census"]["pairs_judged"] == 2
    assert d["rc"] == 0


def test_merge_of_one_is_identity(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#ffffff", "bg": "#000000"}])
    assert cli.merge([cli.analyse(str(p))]) == cli.merge([cli.analyse(str(p))])


def test_strict_advisories_turns_advisory_into_rc_1(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#767676", "bg": "#ffffff"}])
    assert cli.main([str(p), "--quiet"]) == 0
    assert cli.main([str(p), "--quiet", "--strict-advisories"]) == 1


def test_outputs_written_with_schema_and_quiet(tmp_path, capsys):
    p = write_json(tmp_path, [{"id": "a", "fg": "#ffffff", "bg": "#000000"}])
    j, m = tmp_path / "o.json", tmp_path / "o.md"
    rc = cli.main([str(p), "--json-out", str(j), "--md-out", str(m), "--quiet"])
    assert rc == 0
    assert json.loads(j.read_text(encoding="utf-8"))["schema"] == cli.SCHEMA
    assert "Errors (0)" in m.read_text(encoding="utf-8")
    assert capsys.readouterr().out == ""


def test_two_runs_are_byte_identical(tmp_path):
    p = write_json(tmp_path, [{"id": "a", "fg": "#9a6408", "bg": "#eef1f6"},
                              {"id": "b", "fg": "#767676", "bg": "#ffffff"}])
    a = json.dumps(cli.merge([cli.analyse(str(p))]), sort_keys=True)
    b = json.dumps(cli.merge([cli.analyse(str(p))]), sort_keys=True)
    assert a == b


def test_findings_are_sorted(tmp_path):
    p = write_json(tmp_path, [{"id": "z", "fg": "#9a6408", "bg": "#eef1f6"},
                              {"id": "a", "fg": "var(--x)", "bg": "#ffffff"}])
    fs = cli.merge([cli.analyse(str(p))])["findings"]
    keys = [(f["file"], f["theme"], f["id"], f["law"], f["detail"]) for f in fs]
    assert keys == sorted(keys)


def test_every_emitted_law_is_documented(tmp_path):
    p = write_json(tmp_path, [
        {"id": "a", "fg": "#9a6408", "bg": "#eef1f6", "role": "eyebrow"},
        {"id": "b", "fg": "var(--x)", "bg": "#ffffff"},
        {"id": "c", "fg": "#000000", "bg": "rgba(0,0,0,.5)"},
        {"id": "d", "fg": "#ffffff", "bg": "#5a5a5a"},
        {"id": "d", "fg": "#000000", "bg": "#5a5a5a"}])
    d = cli.merge([cli.analyse(str(p))])
    for f in d["findings"]:
        assert f["law"] in cli.LAWS
        assert f["law"] in d["laws"]


# --- live corpus + W74 parity ------------------------------------------------


def _load_w74():
    spec = importlib.util.spec_from_file_location(
        "w74_parity", ROOT / "scripts" / "check_css_contrast.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["w74_parity"] = mod          # dataclasses needs it registered
    spec.loader.exec_module(mod)
    return mod


def test_live_landing_css_audits(tmp_path):
    manifest = ROOT / "fixtures" / "dark-contrast-remediation" / \
        "landing-w74-parity-pairs.json"
    d = cli.merge([cli.analyse(str(ROOT / "site" / "landing.css"), str(manifest))])
    assert d["census"]["pairs_judged"] == 100
    assert d["census"]["pairs_audited"] == 100
    assert d["census"]["themes"] == 2
    assert d["census"]["below_aa"] == 32
    assert d["rc"] == 1
    for r in d["rows"]:
        assert r["judged"] is True


def test_live_report_reproduces_itself():
    """The shipped numbers survive an independent recompute.

    ``verify`` re-parses the raw CSS colour strings, re-runs every ratio, and
    re-parses every printed fix out of its own CSS text. If the CLI ever emits a
    hex that does not clear the threshold it claims, this fails instead of the
    owner finding out on a phone.
    """
    manifest = ROOT / "fixtures" / "dark-contrast-remediation" / \
        "landing-w74-parity-pairs.json"
    d = cli.merge([cli.analyse(str(ROOT / "site" / "landing.css"), str(manifest))])
    assert cli.verify(d) == []
    assert d["census"]["remediated"] >= 40


def test_verify_catches_a_fabricated_fix(tmp_path):
    """A printed hex that misses its target must not survive the self-check."""
    p = write_css(tmp_path, {"--fg": "#777777", "--bg": "#ffffff"})
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    r = row(d, "a")
    assert r["remediation"] is not None
    r["remediation"]["new_fg_hex"] = "#777777"        # the original failure
    r["remediation"]["new_ratio_min"] = 4.54          # the original ratio
    bad = cli.verify_row(r)
    assert any("reaches only" in b for b in bad), bad


def test_verify_catches_a_doctored_ratio(tmp_path):
    p = write_css(tmp_path, {"--fg": "#111111", "--bg": "#ffffff"})
    pairs = write_pairs(tmp_path, [{"id": "a", "fg": "--fg", "bg": "--bg"}])
    d = cli.merge([cli.analyse(str(p), str(pairs))])
    d["rows"][0]["ratio_min"] = 20.0
    assert any("does not reproduce" in b for b in cli.verify_row(d["rows"][0]))


def test_translucent_colours_print_their_alpha():
    """A 6-digit hex for a 10%-alpha stroke is a false statement about the page."""
    assert cli.to_hex((0x96 / 255, 0xb0 / 255, 0xd7 / 255, 0.1)) == "#96b0d71a"
    assert cli.to_hex((0x96 / 255, 0xb0 / 255, 0xd7 / 255, 1.0)) == "#96b0d7"
    d = cli.merge([cli.analyse(str(ROOT / "site" / "landing.css"),
                               str(ROOT / "fixtures" / "dark-contrast-remediation" /
                                   "landing-w74-parity-pairs.json"))])
    translucent = [r for r in d["rows"]
                   if r["bg_alpha"] < 1.0 or r["fg_alpha"] < 1.0]
    assert translucent
    for r in translucent:
        if r["bg_alpha"] < 1.0:
            assert len(r["bg_hex"]) == 9, r
        if r["fg_alpha"] < 1.0:
            assert len(r["fg_hex"]) == 9, r


def test_parity_with_the_w74_incumbent():
    """Same pair universe, same ratios, same AA verdicts — one convention.

    The only deliberate differences are the decorative --l-line severity (W74
    downgrades it to advisory, this CLI grades it non-text and emits the alpha
    fix) and the AAA level W74 does not have.
    """
    w74 = _load_w74()
    rep = w74.check_css((ROOT / "site" / "landing.css").read_text(encoding="utf-8"))
    manifest = ROOT / "fixtures" / "dark-contrast-remediation" / \
        "landing-w74-parity-pairs.json"
    d = cli.merge([cli.analyse(str(ROOT / "site" / "landing.css"), str(manifest))])

    inc = {(p.theme, p.fg, p.bg.split("@")[0]): p for p in rep.pairs}
    mine = {(r["theme"], r["fg_token"], r["bg_token"]): r
            for r in d["rows"] if r["judged"]}
    assert set(inc) == set(mine)
    for key in sorted(inc):
        p, r = inc[key], mine[key]
        assert r["ratio_min"] == pytest.approx(p.ratio, abs=1e-9), key
        assert r["aa_target"] == pytest.approx(p.threshold), key
        assert r["aa_pass"] is p.passes, key


def test_w74_severity_difference_is_only_the_decorative_token():
    """Every pair W74 calls advisory is a --l-line row this CLI grades non-text."""
    w74 = _load_w74()
    rep = w74.check_css((ROOT / "site" / "landing.css").read_text(encoding="utf-8"))
    advisory = {(p.theme, p.fg, p.bg.split("@")[0]) for p in rep.pairs
                if p.severity == "advisory"}
    assert advisory, "W74 changed shape; re-read its Pair.severity rule"
    assert {k[1] for k in advisory} == {"--l-line"}
