#!/usr/bin/env python3
"""Targeted pins for tools/chart_contrast_audit.py.

Every fixture is written into tmp_path: this suite copies no repo file and
reads no live palette, so it is deterministic and offline.

The axis under test is the one the sibling contrast tools leave open: every
UNORDERED series pair is judged (not just series-vs-background), an alpha
foreground is composited before measuring, and a failing pair carries a
concrete nearest-passing suggestion whose own ratio is re-verified here.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import chart_contrast_audit as m  # noqa: E402


# ----------------------------------------------------------------- the math

def test_luminance_matches_wcag_references():
    # WCAG 2.1 reference pairs: black/white is the 21:1 maximum, white/white 1:1.
    assert m.contrast_ratio((0, 0, 0), (255, 255, 255)) == 21.0
    assert m.contrast_ratio((255, 255, 255), (255, 255, 255)) == 1.0
    # #767676 is the canonical "smallest grey that passes 4.5:1 on white".
    assert round(m.contrast_ratio((0x76, 0x76, 0x76), (255, 255, 255)), 2) == 4.54
    # One step lighter drops below AA text.
    assert round(m.contrast_ratio((0x77, 0x77, 0x77), (255, 255, 255)), 2) == 4.48
    assert round(m.contrast_ratio((0xFF, 0x00, 0x00), (255, 255, 255)), 2) == 4.00
    assert round(m.contrast_ratio((0x00, 0x00, 0xFF), (255, 255, 255)), 2) == 8.59
    assert round(m.contrast_ratio((0xFF, 0xFF, 0x00), (255, 255, 255)), 2) == 1.07


def test_ratio_is_order_invariant():
    a, b = (0x1F, 0x77, 0xB4), (0xFF, 0xFF, 0xFF)
    assert m.contrast_ratio(a, b) == m.contrast_ratio(b, a)


def test_threshold_is_compared_unrounded():
    # #777777 on white renders as "4.48:1" but is 4.478:1 — the rounded
    # display value would still read as a fail for 4.5 either way, so pin the
    # boundary case that matters: a pair whose ratio rounds UP to the
    # threshold must still fail.
    fg, bg = (0x77, 0x77, 0x77), (255, 255, 255)
    report = m.audit_pairs([{"fg": "#777777", "bg": "#ffffff", "role": "text"}])
    assert report["pairs"][0]["passes"] is False
    assert report["pairs"][0]["ratio"] < 4.5
    assert any(f["code"] == "C1" for f in report["findings"])
    # The same pair passes the 3:1 non-text threshold.
    assert m.audit_pairs([{"fg": "#777777", "bg": "#ffffff", "role": "mark"}])[
        "pairs"][0]["passes"] is True
    assert m.contrast_ratio(fg, bg) == m.contrast_ratio(bg, fg)


# ------------------------------------------------------------------- parsing

def test_parse_hex_forms_and_rejects():
    assert m.parse_hex("#fff") == (255, 255, 255, 1.0)
    assert m.parse_hex("#1F77B4") == (0x1F, 0x77, 0xB4, 1.0)
    assert m.parse_hex("#00000080")[3] == pytest.approx(128 / 255.0)
    for bad in ("fff", "#ff", "#gggggg", "#12345", 42, None, "#1234567"):
        with pytest.raises(m.InputError):
            m.parse_hex(bad)


def test_unknown_role_is_rejected():
    with pytest.raises(m.InputError):
        m.threshold_for("banner")


# ------------------------------------------------------------------- alpha

def test_alpha_foreground_is_composited_before_measuring():
    # #1f77b4 at 50% over white lands on #8fbbd9, which fails 3:1 even though
    # the opaque #1f77b4 passes 4.82:1.
    report = m.audit_pairs([{"fg": "#1f77b480", "bg": "#ffffff", "role": "mark"}])
    entry = report["pairs"][0]
    assert entry["fg_effective"] == "#8fbbd9"
    assert entry["fg"] == "#1f77b4"
    assert entry["passes"] is False
    assert any(a["code"] == "A4" for a in report["advisories"])


def test_translucent_background_is_refused_not_measured():
    # A background with alpha has no defined effective colour without a canvas
    # beneath it; measuring it as opaque would report ratios for a colour that
    # is never drawn.
    with pytest.raises(m.InputError):
        m.audit_pairs([{"fg": "#000000", "bg": "#ffffff80"}])
    with pytest.raises(m.InputError):
        m.audit_palette({"background": "#ffffff80", "series": []})


# --------------------------------------------------------------- suggestions

def test_suggestion_is_the_smallest_step_that_actually_passes():
    fg, bg = m.parse_hex("#ffff00")[:3], (255, 255, 255)
    report = m.audit_pairs([{"fg": "#ffff00", "bg": "#ffffff", "role": "text"}])
    fix = report["findings"][0]["suggestion"]
    suggested = m.parse_hex(fix["hex"])[:3]
    assert m.contrast_ratio(suggested, bg) >= 4.5
    assert fix["ratio"] == m.contrast_ratio(suggested, bg)
    # One grid step back toward the original colour must still fail, i.e. the
    # suggestion is the nearest passing step on the grid, not merely a passing
    # colour.
    target = 0 if fix["direction"] == "black" else 255
    t = fix["t"] - 1.0 / m.SUGGEST_STEPS
    assert t > 0
    previous = tuple(int(math.floor(fg[i] + t * (target - fg[i]) + 0.5))
                     for i in range(3))
    assert m.contrast_ratio(previous, bg) < 4.5


def test_suggestion_absent_when_already_passing_or_disabled():
    ok = m.audit_pairs([{"fg": "#000000", "bg": "#ffffff", "role": "text"}])
    assert ok["findings"] == []
    off = m.audit_pairs([{"fg": "#ffff00", "bg": "#ffffff", "role": "text"}],
                        suggest=False)
    assert "suggestion" not in off["findings"][0]


def test_unreachable_threshold_reports_no_suggestion():
    # #767676 reaches at most 4.54:1 against either black or white, so 7:1 is
    # unreachable by moving the foreground alone — the tool must say so
    # instead of emitting a suggestion that does not pass.
    report = m.audit_pairs([{"fg": "#767676", "bg": "#767676",
                             "role": "text_aaa"}])
    assert report["findings"][0]["code"] == "C1"
    assert "suggestion" not in report["findings"][0]
    assert any(a["code"] == "A6" for a in report["advisories"])
    assert m.nearest_passing((0x76, 0x76, 0x76), (0x76, 0x76, 0x76), 7.0) is None


def test_near_threshold_pass_is_advisory_not_finding():
    # #949494 on white is 3.0335:1 — passes 3:1 but sits inside the 0.25 near
    # band, so a rounding change or a small palette tweak would break it.
    report = m.audit_pairs([{"fg": "#949494", "bg": "#ffffff", "role": "mark"}])
    assert report["pairs"][0]["passes"] is True
    assert report["findings"] == []
    assert any(a["code"] == "A1" for a in report["advisories"])
    # #959595 is 2.9953:1 — it rounds to "3.00:1" but must fail, because the
    # comparison is unrounded.
    assert m.audit_pairs([{"fg": "#959595", "bg": "#ffffff", "role": "mark"}])[
        "pairs"][0]["passes"] is False
    # #808080 on white at 3.9494:1 is clear of the band for a 3:1 mark.
    assert not any(a["code"] == "A1" for a in m.audit_pairs(
        [{"fg": "#808080", "bg": "#ffffff", "role": "mark"}])["advisories"])


def test_aaa_advisory_fires_only_for_text_roles():
    text = m.audit_pairs([{"fg": "#767676", "bg": "#ffffff", "role": "text"}])
    assert any(a["code"] == "A2" for a in text["advisories"])
    mark = m.audit_pairs([{"fg": "#767676", "bg": "#ffffff", "role": "mark"}])
    assert not any(a["code"] == "A2" for a in mark["advisories"])


# --------------------------------------------------------------------- CVD

def test_neutral_colours_survive_cvd_simulation():
    # Every CVD matrix row sums to 1, so a grey must map to itself; otherwise
    # the advisory would fire on pairs that are unaffected by dichromacy.
    for kind in ("protan", "deutan"):
        for value in (0, 0x76, 255):
            assert m.simulate_cvd((value, value, value), kind) == (
                value, value, value)


def test_cvd_advisory_only_fires_when_the_sighted_pair_passes():
    # #ff0000 on #f0e442 clears 3:1 for normal vision (3.02:1) but collapses
    # to 2.50:1 under deuteranopia — the case a luminance-only audit misses.
    passing = m.audit_pairs([{"fg": "#ff0000", "bg": "#f0e442", "role": "mark"}])
    entry = passing["pairs"][0]
    assert entry["passes"] is True
    assert entry["cvd"]["deutan"]["ratio"] < entry["threshold"]
    assert entry["cvd"]["protan"]["ratio"] > entry["threshold"]
    assert any(a["code"] == "A3" for a in passing["advisories"])
    # A pair that already fails needs no CVD advisory; it is already a finding.
    failing = m.audit_pairs([{"fg": "#ffff00", "bg": "#ffffff", "role": "text"}])
    assert not any(a["code"] == "A3" for a in failing["advisories"])


# ------------------------------------------------------------------ palette

def test_palette_judges_series_against_each_other_not_the_background():
    palette = {"background": "#ffffff",
               "series": [{"name": "a", "color": "#767676"},
                          {"name": "b", "color": "#1f77b4"}]}
    report = m.audit_palette(palette, "p")
    by_name = {e["name"]: e for e in report["pairs"]}
    # The a-vs-b entry must be measured a-against-b (1.06:1), never
    # a-against-background (4.54:1) — the bug that hides indistinguishable
    # adjacent series.
    pair = by_name["p/a vs b"]
    assert pair["bg"] == "#1f77b4"
    assert pair["fg_effective"] == "#767676"
    assert pair["ratio"] == pytest.approx(
        m.contrast_ratio((0x76, 0x76, 0x76), (0x1F, 0x77, 0xB4)))
    assert pair["passes"] is False
    assert by_name["p/a vs background"]["passes"] is True


def test_palette_alpha_is_composited_once_for_series_pairs():
    palette = {"background": "#ffffff",
               "series": [{"name": "solid", "color": "#1f77b4"},
                          {"name": "faint", "color": "#1f77b480"}]}
    pair = [e for e in m.audit_palette(palette, "p")["pairs"]
            if e["name"] == "p/solid vs faint"][0]
    # faint must be composited exactly once: #8fbbd9, not #c7ddec.
    assert pair["bg"] == "#8fbbd9"
    assert pair["ratio"] == pytest.approx(
        m.contrast_ratio((0x1F, 0x77, 0xB4), (0x8F, 0xBB, 0xD9)))


def test_duplicate_series_colour_is_a_finding():
    palette = {"background": "#ffffff",
               "series": [{"name": "a", "color": "#1f77b4"},
                          {"name": "b", "color": "#1f77b4"}]}
    codes = [f["code"] for f in m.audit_palette(palette, "p")["findings"]]
    assert "C2" in codes


def test_missing_background_is_a_finding_and_pairs_still_run():
    palette = {"series": [{"name": "a", "color": "#1f77b4"},
                          {"name": "b", "color": "#767676"}]}
    report = m.audit_palette(palette, "p")
    assert any(f["code"] == "X3" for f in report["findings"])
    assert report["pairs"], "series pairs must still be judged"


def test_malformed_palettes_raise():
    for bad in ([], {"series": {}}, {"series": [{"name": "a"}]},
                {"background": "#fff", "series": [{"color": "blue"}]},
                {"background": "#fff", "pairs": {}}):
        with pytest.raises(m.InputError):
            m.audit_palette(bad, "p")


# --------------------------------------------------------------- self check

def test_self_check_passes_on_its_own_output():
    palette = {"background": "#ffffff",
               "series": [{"name": "a", "color": "#1f77b4"},
                          {"name": "b", "color": "#1f77b480"},
                          {"name": "c", "color": "#ffff00"}],
               "pairs": [{"name": "label", "fg": "#595959", "bg": "#ffffff",
                          "role": "text"}]}
    assert m.self_check(m.audit_palette(palette, "p")) == []


def test_self_check_catches_a_tampered_ratio():
    report = m.audit_pairs([{"fg": "#767676", "bg": "#ffffff", "role": "text"}])
    report["pairs"][0]["ratio"] = 9.0
    problems = m.self_check(report)
    assert problems and "recomputed" in problems[0]
    report["pairs"][0]["ratio"] = 4.54
    report["pairs"][0]["passes"] = False
    assert any("passes flag" in p for p in m.self_check(report))


# --------------------------------------------------------------------- CLI

def _run(argv, capsys):
    rc = m.main(argv)
    return rc, capsys.readouterr()


def test_cli_exit_codes_and_pair_role(tmp_path, capsys):
    rc, out = _run(["--pair", "#000000,#ffffff", "--pair-role", "text",
                    "--check", "--quiet"], capsys)
    assert rc == m.EXIT_OK and out.out == ""
    rc, out = _run(["--pair", "#777777,#ffffff", "--pair-role", "text",
                    "--check", "--quiet"], capsys)
    assert rc == m.EXIT_FINDINGS
    # The same pair is clean as a non-text mark: --pair-role must reach the
    # judge, not be fixed at parse time.
    rc, _ = _run(["--pair", "#777777,#ffffff", "--pair-role", "mark",
                  "--check", "--quiet"], capsys)
    assert rc == m.EXIT_OK
    rc, _ = _run(["--pair", "#000000", "--check"], capsys)
    assert rc == m.EXIT_USAGE
    rc, _ = _run(["--pair", "#000000,#ffffff", "--pair-role", "banner"], capsys)
    assert rc == m.EXIT_USAGE


def test_cli_render_modes_are_distinct(tmp_path, capsys):
    fixture = tmp_path / "p.json"
    fixture.write_text(json.dumps({"background": "#ffffff",
                                   "series": [{"name": "a", "color": "#1f77b4"}]}))
    rc, out = _run(["--file", str(fixture), "--check"], capsys)
    assert rc == m.EXIT_OK and out.out.startswith("palette:")
    rc, out = _run(["--file", str(fixture), "--check", "--json"], capsys)
    assert json.loads(out.out)["pairs"][0]["fg"] == "#1f77b4"
    rc, out = _run(["--file", str(fixture), "--check", "--md"], capsys)
    assert out.out.startswith("## Chart palette contrast")


def test_cli_fail_on_cvd_promotes_advisory_to_finding(capsys):
    argv = ["--pair", "#ff0000,#f0e442", "--pair-role", "mark", "--check",
            "--quiet"]
    assert _run(argv, capsys)[0] == m.EXIT_OK
    rc, _ = _run(argv + ["--fail-on-cvd"], capsys)
    assert rc == m.EXIT_FINDINGS


def test_cli_out_writes_report(tmp_path, capsys):
    target = tmp_path / "report.md"
    rc, _ = _run(["--pair", "#767676,#ffffff", "--pair-role", "text", "--check",
                  "--quiet", "--out", str(target)], capsys)
    assert rc == m.EXIT_OK
    assert "Chart palette contrast" in target.read_text()


def test_cli_rejects_bad_input(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert _run(["--file", str(bad)], capsys)[0] == m.EXIT_USAGE
    assert _run(["--file", str(tmp_path / "missing.json")], capsys)[0] == m.EXIT_USAGE
    assert _run([], capsys)[0] == m.EXIT_USAGE
    assert _run(["--nope"], capsys)[0] == m.EXIT_USAGE
