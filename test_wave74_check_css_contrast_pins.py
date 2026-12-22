"""Wave 74 (2026-12-21): `scripts/check_css_contrast.py` law + mutant pins.

The CLI reads the two theme blocks of `site/landing.css` (`:root` = dark,
`[data-theme=light]` = light) and checks every *token pair* the stylesheet can
actually paint against WCAG 2.2 AA:

  * SC 1.4.3 Contrast (Minimum) — text tokens on surface tokens need 4.5:1
    <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>
  * SC 1.4.11 Non-text Contrast — tokens that identify a control boundary or a
    state need 3:1 <https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html>

Translucent tokens (`rgba(...)`, used for every `--l-line*` and `--l-*-soft`
value) are composited source-over onto the opaque backdrop the way the browser
paints them, so a hairline is judged on what is on screen, not on its alpha.

These pins fence the maths with published reference ratios, the pair-set law,
the criterion/threshold precedence, the advisory-vs-violation split, the CLI
exit-code law (0 clean / 2 violations / 1 usage or IO error), output
determinism, the read-only law, and the live-corpus invariants (body text must
never regress in either theme).

Offline and deterministic: stdlib only, no network, no browser, tiny fixtures.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
LIVE_CSS = SITE / "landing.css"
sys.path.insert(0, str(ROOT / "scripts"))

import check_css_contrast as ccc  # noqa: E402


# --------------------------------------------------------------------------
# Fixture builders — tiny targeted tmp_path stylesheets, never repo copies.
# --------------------------------------------------------------------------

def css(dark: dict[str, str], light: dict[str, str] | None = None) -> str:
    """A minimal two-theme stylesheet carrying only the role tokens."""
    def block(sel: str, toks: dict[str, str]) -> str:
        body = "".join(f"  {k}:{v};\n" for k, v in toks.items())
        return f"{sel}{{\n{body}}}\n"
    out = block(":root", dark)
    if light is not None:
        out += block("[data-theme=light]", light)
    return out


def full_theme(**overrides: str) -> dict[str, str]:
    """Every role token, all passing, so a mutant changes exactly one thing."""
    toks = {
        "--l-bg": "#ffffff",
        "--l-bg-2": "#ffffff",
        "--l-panel": "#ffffff",
        "--l-panel-2": "#ffffff",
        "--l-panel-3": "#ffffff",
        "--l-fg": "#000000",
        "--l-fg-2": "#000000",
        "--l-muted": "#000000",
        "--l-dim": "#000000",
        "--l-em": "#000000",
        "--l-cy": "#000000",
        "--l-am": "#000000",
        "--l-ro": "#000000",
        "--l-line": "#000000",
        "--l-line-2": "#000000",
        "--l-line-3": "#000000",
        "--l-em-soft": "rgba(0,0,0,.10)",
        "--l-cy-soft": "rgba(0,0,0,.10)",
        "--l-am-soft": "rgba(0,0,0,.10)",
    }
    toks.update(overrides)
    return toks


def both(**overrides: str) -> str:
    """The same mutant in BOTH themes — a one-theme mutant would leave the
    other theme passing and hide whether the law is theme-symmetric."""
    return css(full_theme(**overrides), full_theme(**overrides))


CLEAN = css(full_theme(), full_theme())


def write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "landing.css"
    p.write_text(text, encoding="utf-8")
    return p


# --------------------------------------------------------------------------
# 1. The maths, against published / hand-worked values (independent truth).
# --------------------------------------------------------------------------

def test_reference_ratios_match_published_wcag_values():
    # The two canonical WCAG boundary greys on white, plus the 21:1 ceiling.
    assert ccc.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0, abs=1e-9)
    assert ccc.contrast_ratio((255, 255, 255), (0, 0, 0)) == pytest.approx(21.0, abs=1e-9)
    # #767676 is the lightest grey that clears 4.5:1 on white; #949494 is the
    # lightest that clears 3:1. Both ratios hand-worked from the luminance note.
    assert ccc.contrast_ratio((0x76, 0x76, 0x76), (255, 255, 255)) == pytest.approx(4.542, abs=5e-3)
    assert ccc.contrast_ratio((0x94, 0x94, 0x94), (255, 255, 255)) == pytest.approx(3.033, abs=5e-3)
    # Identical colours have no contrast at all (ratio 1, never 0 or a div-by-zero).
    assert ccc.contrast_ratio((12, 200, 99), (12, 200, 99)) == pytest.approx(1.0, abs=1e-12)


def test_live_light_em_on_panel_matches_hand_worked_luminance():
    """#0b8f66 on #ffffff, worked by hand from the SC 1.4.3 luminance note.

    R 11/255 -> 0.003345, G 143/255 -> 0.27464, B 102/255 -> 0.13287
    L = 0.2126*R + 0.7152*G + 0.0722*B = 0.206728
    ratio = (1.0 + 0.05) / (0.206728 + 0.05) = 4.0899
    """
    report = ccc.check_css(LIVE_CSS.read_text(encoding="utf-8"))
    pair = next(p for p in report.pairs
                if (p.theme, p.fg, p.bg) == ("light", "--l-em", "--l-panel"))
    assert pair.criterion == "text"
    assert pair.threshold == 4.5
    assert pair.ratio == pytest.approx(4.0899, abs=1e-3)


def test_translucent_token_is_composited_source_over_not_treated_as_opaque():
    # rgba(0,0,0,.5) painted over white is 50% grey, not black.
    fg = ccc.parse_color("rgba(0,0,0,.5)")
    bg = ccc.parse_color("#ffffff")
    assert fg[3] == pytest.approx(0.5)
    painted = ccc.composite(fg, bg)
    assert painted == pytest.approx((127.5, 127.5, 127.5))
    # 50% grey on white is ~3.98:1 (8-bit rounding of the painted 127.5 gives
    # 3.95:1 — inside the tolerance, and never the 21:1 an opaque read would).
    assert ccc.contrast_ratio(painted, bg[:3]) == pytest.approx(3.98, abs=5e-2)
    # ...and emphatically not the 21:1 an opaque-black reading would give.
    assert ccc.contrast_ratio(painted, bg[:3]) < 6.0
    # An opaque token composites to itself.
    assert ccc.composite(ccc.parse_color("#123456"), bg[:3]) == pytest.approx((18, 52, 86))


def test_colour_parsing_covers_the_forms_landing_css_actually_uses():
    assert ccc.parse_color("#fff")[:3] == (255.0, 255.0, 255.0)
    assert ccc.parse_color("#0a1018")[:3] == (10.0, 16.0, 24.0)
    assert ccc.parse_color("rgb(16, 28, 48)")[:3] == (16.0, 28.0, 48.0)
    assert ccc.parse_color("rgba(16,28,48,.12)")[3] == pytest.approx(0.12)
    assert ccc.parse_color("  #EEF1F6  ")[:3] == (238.0, 241.0, 246.0)
    for junk in ("var(--l-fg)", "0 22px 52px -30px rgba(15,28,50,.42)", "1.62", ""):
        assert ccc.parse_color(junk) is None, junk


# --------------------------------------------------------------------------
# 2. The pair-set law — an independent literal, not a recomputation.
# --------------------------------------------------------------------------

EXPECTED_TEXT_FG = ("--l-fg", "--l-fg-2", "--l-muted", "--l-dim", "--l-em", "--l-cy", "--l-am")
EXPECTED_SURFACES = ("--l-bg", "--l-bg-2", "--l-panel", "--l-panel-2", "--l-panel-3")
EXPECTED_UI = ("--l-line-2", "--l-line-3", "--l-ro")
EXPECTED_DECORATIVE = ("--l-line",)
EXPECTED_UI_SURFACES = ("--l-bg", "--l-panel", "--l-panel-2")
EXPECTED_TINTS = (("--l-em", "--l-em-soft"), ("--l-cy", "--l-cy-soft"), ("--l-am", "--l-am-soft"))


def test_pair_set_is_exactly_the_documented_token_cross_product():
    report = ccc.check_css(CLEAN)
    got = {(p.theme, p.fg, p.bg, p.criterion) for p in report.pairs}
    want = set()
    for theme in ("dark", "light"):
        for fg in EXPECTED_TEXT_FG:
            for bg in EXPECTED_SURFACES:
                want.add((theme, fg, bg, "text"))
        for fg, tint in EXPECTED_TINTS:
            want.add((theme, fg, f"{tint}@--l-panel", "text"))
        for fg in EXPECTED_UI + EXPECTED_DECORATIVE:
            for bg in EXPECTED_UI_SURFACES:
                want.add((theme, fg, bg, "ui"))
    assert got == want
    assert len(report.pairs) == len(want) == 100
    # A dropped pair is a silent hole in the audit: the count must not shrink.
    assert len(report.pairs) == 2 * (len(EXPECTED_TEXT_FG) * len(EXPECTED_SURFACES)
                                     + len(EXPECTED_TINTS)
                                     + (len(EXPECTED_UI) + len(EXPECTED_DECORATIVE))
                                     * len(EXPECTED_UI_SURFACES))


def test_text_pairs_use_4_5_and_ui_pairs_use_3_0():
    report = ccc.check_css(CLEAN)
    for p in report.pairs:
        assert p.threshold == (4.5 if p.criterion == "text" else 3.0), p
    assert ccc.AA_TEXT == 4.5 and ccc.AA_UI == 3.0


def test_criterion_decides_the_threshold_not_the_ratio():
    """A 3.45:1 pair passes as non-text and fails as text — precedence law."""
    grey = "#8a8a8a"  # ~3.4:1 on white
    text_report = ccc.check_css(css(full_theme(**{"--l-muted": grey}), full_theme()))
    failing = [p for p in text_report.pairs if p.fg == "--l-muted" and not p.passes]
    assert failing and all(p.criterion == "text" and p.threshold == 4.5 for p in failing)

    ui_report = ccc.check_css(css(full_theme(**{"--l-line-2": grey}), full_theme()))
    ui_pairs = [p for p in ui_report.pairs if p.fg == "--l-line-2"]
    assert ui_pairs and all(p.passes for p in ui_pairs)


# --------------------------------------------------------------------------
# 3. Violation vs advisory — the SC 1.4.11 decorative exemption.
# --------------------------------------------------------------------------

def test_decorative_hairline_failure_is_advisory_and_does_not_fail_the_run(tmp_path):
    text = both(**{"--l-line": "#f0f0f0"})
    report = ccc.check_css(text)
    hair = [p for p in report.pairs if p.fg == "--l-line"]
    assert len(hair) == 2 * len(EXPECTED_UI_SURFACES)
    assert not any(p.passes for p in hair)
    assert all(p.severity == "advisory" for p in hair)
    assert [p for p in report.violations if p.fg == "--l-line"] == []
    assert len(report.advisories) == len(hair)
    assert ccc.main(["--css", str(write(tmp_path, text))]) == 0


def test_strict_ui_promotes_advisory_hairlines_to_violations(tmp_path):
    path = write(tmp_path, both(**{"--l-line": "#f0f0f0"}))
    assert ccc.main(["--css", str(path)]) == 0
    assert ccc.main(["--css", str(path), "--strict-ui"]) == 2


def test_control_boundary_failure_is_a_violation():
    report = ccc.check_css(both(**{"--l-line-2": "#f0f0f0"}))
    bad = [p for p in report.violations if p.fg == "--l-line-2"]
    assert len(bad) == 2 * len(EXPECTED_UI_SURFACES)
    assert all(p.severity == "violation" and p.criterion == "ui" for p in bad)
    assert [p for p in report.advisories if p.fg == "--l-line-2"] == []


# --------------------------------------------------------------------------
# 4. Mutants: malformed input must be an error, never a silent pass.
# --------------------------------------------------------------------------

def test_missing_light_theme_block_is_an_error():
    # The diagnostic must name the missing SELECTOR. A bare ContrastError is
    # not enough: if _theme_block silently returned {}, the later
    # "missing role token --l-fg" error would still raise and this pin would
    # pass while the operator was pointed at the wrong defect.
    with pytest.raises(ccc.ContrastError, match=r"missing theme block: \[data-theme=light\]"):
        ccc.check_css(css(full_theme()))  # no [data-theme=light]


def test_missing_or_unparsable_role_token_is_an_error():
    dark = full_theme()
    del dark["--l-muted"]
    with pytest.raises(ccc.ContrastError, match=r"dark: missing role token --l-muted"):
        ccc.check_css(css(dark, full_theme()))
    with pytest.raises(ccc.ContrastError, match=r"--l-fg is not a colour: 'var\(--nope\)'"):
        ccc.check_css(css(full_theme(**{"--l-fg": "var(--nope)"}), full_theme()))
    with pytest.raises(ccc.ContrastError, match=r"--l-fg is not a colour: 'not-a-colour'"):
        ccc.check_css(css(full_theme(**{"--l-fg": "not-a-colour"}), full_theme()))


def test_theme_that_omits_a_token_present_in_the_other_is_an_error():
    light = full_theme()
    del light["--l-am-soft"]
    with pytest.raises(ccc.ContrastError):
        ccc.check_css(css(full_theme(), light))


# --------------------------------------------------------------------------
# 5. CLI law: exit codes, determinism, output, read-only.
# --------------------------------------------------------------------------

def test_exit_codes_0_clean_2_violations_1_bad_path(tmp_path, capsys):
    clean = write(tmp_path, CLEAN)
    assert ccc.main(["--css", str(clean)]) == 0
    (tmp_path / "dirty").mkdir()
    dirty = write(tmp_path / "dirty", css(full_theme(**{"--l-fg": "#eeeeee"}), full_theme()))
    assert ccc.main(["--css", str(dirty)]) == 2
    assert ccc.main(["--css", str(tmp_path / "absent.css")]) == 1
    err = capsys.readouterr().err
    assert "absent.css" in err


def test_json_output_is_deterministic_and_sorted(tmp_path, capsys):
    path = write(tmp_path, LIVE_CSS.read_text(encoding="utf-8"))
    assert ccc.main(["--css", str(path), "--json"]) == 2
    first = capsys.readouterr().out
    assert ccc.main(["--css", str(path), "--json"]) == 2
    second = capsys.readouterr().out
    assert first == second
    doc = json.loads(first)
    assert doc["counts"]["pairs"] == 100
    assert doc["counts"]["violations"] == len(doc["violations"])
    keys = [(v["theme"], v["fg"], v["bg"]) for v in doc["violations"]]
    assert keys == sorted(keys)
    for v in doc["violations"]:
        assert v["ratio"] < v["threshold"]
        assert v["criterion"] in ("text", "ui")
        assert v["severity"] == "violation"


def test_text_output_names_the_criterion_threshold_and_ratio(tmp_path, capsys):
    path = write(tmp_path, LIVE_CSS.read_text(encoding="utf-8"))
    assert ccc.main(["--css", str(path)]) == 2
    out = capsys.readouterr().out
    assert "--l-em" in out and "4.5" in out and "light" in out
    assert "VIOLATIONS" in out


def test_run_writes_nothing_to_disk(tmp_path, capsys):
    path = write(tmp_path, LIVE_CSS.read_text(encoding="utf-8"))
    before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in sorted(tmp_path.iterdir())}
    ccc.main(["--css", str(path)])
    ccc.main(["--css", str(path), "--json"])
    capsys.readouterr()
    after = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in sorted(tmp_path.iterdir())}
    assert before == after


# --------------------------------------------------------------------------
# 6. Live-corpus invariants (the shipped stylesheet must not regress).
# --------------------------------------------------------------------------

def test_live_body_text_passes_in_both_themes():
    report = ccc.check_css(LIVE_CSS.read_text(encoding="utf-8"))
    body = ("--l-fg", "--l-fg-2", "--l-muted", "--l-dim")
    bad = [p for p in report.violations if p.fg in body]
    assert bad == [], [f"{p.theme} {p.fg} on {p.bg} = {p.ratio:.3f}" for p in bad]


def test_live_dark_theme_has_zero_text_violations():
    report = ccc.check_css(LIVE_CSS.read_text(encoding="utf-8"))
    assert [p for p in report.violations if p.theme == "dark" and p.criterion == "text"] == []


def test_live_light_accent_text_failures_are_reported_with_their_measured_ratios():
    report = ccc.check_css(LIVE_CSS.read_text(encoding="utf-8"))
    light_text = [p for p in report.violations if p.theme == "light" and p.criterion == "text"]
    assert light_text, "the light-theme accent tokens are below 4.5:1 on the shipped surfaces"
    assert {p.fg for p in light_text} <= {"--l-em", "--l-cy", "--l-am"}
    worst = min(light_text, key=lambda p: p.ratio)
    assert worst.fg == "--l-em" and worst.ratio == pytest.approx(3.51, abs=5e-3)
    assert all(p.ratio < 4.5 for p in light_text)


def test_live_line_tokens_are_judged_composited_not_as_raw_alpha():
    report = ccc.check_css(LIVE_CSS.read_text(encoding="utf-8"))
    dark_line = next(p for p in report.pairs
                     if (p.theme, p.fg, p.bg) == ("dark", "--l-line", "--l-panel"))
    # A raw-alpha reading of rgba(255,255,255,.06) would be nonsense; the painted
    # hairline on the dark panel is a faint light line, far below 3:1.
    assert dark_line.ratio == pytest.approx(1.17, abs=5e-2)
    assert dark_line.severity == "advisory"


def test_legacy_0_03928_breakpoint_selects_the_same_branch_for_every_8bit_channel():
    """The wave-51 harness uses 0.03928; this CLI uses 0.04045 (WCAG 2.2 / CSS).

    On any colour a stylesheet can declare in 8-bit sRGB the two breakpoints
    agree, so the two harnesses can never disagree about a token pair.
    """
    for channel in range(256):
        v = channel / 255.0
        assert (v <= 0.03928) == (v <= 0.04045), channel
        legacy = v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        modern = v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        assert legacy == pytest.approx(modern, abs=1e-12)
