"""W221 — check_reduced_motion_rules.py pins (schema
l3-portfolio/reduced-motion-rules/v1).

Laws verified against live docs 2026-12-26 (search_hub + web_search):
developer.mozilla.org/en-US/docs/Web/CSS/Guides/Media_queries/
Using_for_accessibility (two values no-preference/reduce; MDN's safe
reset snippet is duration-based 0.01ms) and WAI WCAG22 technique C39
(www.w3.org/WAI/WCAG22/Techniques/css/C39 — the query prevents motion
animations via the user's OS setting).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import check_reduced_motion_rules as cmr  # noqa: E402

TOOL = REPO / "tools" / "check_reduced_motion_rules.py"


def _laws(report: dict) -> dict:
    return report["by_law"]


def test_universal_mdn_duration_reset_covers_all_families(tmp_path):
    """The exact live a11y-landmark-motion-lab.css shape W356 misflags:
    a reduce block whose universal compound `*, *::before, *::after`
    resets animation/transition via MDN's 0.01ms duration threshold —
    every outside motion rule is covered; scroll-behavior smooth is
    NOT (different family)."""
    css = """
.btn{animation:pulse 2s infinite;transition:transform .3s ease}
html{scroll-behavior:smooth}
@media (prefers-reduced-motion: reduce){
  html{scroll-behavior:auto}
  *,*::before,*::after{
    animation-duration:.01ms !important;
    animation-iteration-count:1 !important;
    transition-duration:.01ms !important;
  }
}
"""
    r = cmr.audit_text("x.css", css)
    assert _laws(r) == {"M1": 0, "M2": 0, "M3": 0}
    assert r["motion_rules"] == 2
    assert r["covered"] == 3  # .btn animation + .btn transition + html scroll
    assert r["guarding_blocks"] == 0

    # strict mode: 0.01ms > 0, so the duration no longer counts; the
    # scroll auto-reset still does -> the motion rule goes uncovered
    rs = cmr.audit_text("x.css", css, strict=True)
    assert rs["by_law"]["M1"] == 2  # .btn animation + transition uncovered


def test_no_preference_block_self_guards_motion(tmp_path):
    """landing.css:1676 shape: motion declared INSIDE a
    (prefers-reduced-motion: no-preference) block is exempt by
    construction — W356 fires R3 there; this tool must not, and must
    not demand coverage for it."""
    css = """
.flow{stroke-dasharray:8 6}
@media (prefers-reduced-motion: no-preference){
  .flow{animation:dash 2.2s linear infinite}
}
.outside{transition:opacity 400ms}
@media (prefers-reduced-motion: reduce){ .outside{transition:none} }
"""
    r = cmr.audit_text("y.css", css)
    assert _laws(r) == {"M1": 0, "M2": 0, "M3": 0}
    assert r["self_guarded_rules"] == 1
    assert r["guarding_blocks"] == 1
    assert r["reduce_blocks"] == 1
    assert r["covered"] == 1


def test_invalid_value_m2_and_screen_and_comma_reduce_recognized():
    """`(prefers-reduced-motion: reduced)` is an invalid mention (M2)
    whose inner resets cover nothing; the comma list
    `screen and (…: reduce), (…) ` registers coverage that W356's exact
    string match silently drops."""
    css = """
.a{animation:spin 1s linear}
.b{animation:spin 1s linear}
@media (prefers-reduced-motion: reduced){ .a{animation:none} }
@media screen and (prefers-reduced-motion: reduce), (min-width: 1px){
  .b{animation:none}
}
"""
    r = cmr.audit_text("z.css", css)
    assert r["by_law"]["M2"] == 1
    assert r["by_law"]["M1"] == 1  # only .a uncovered (block covers n/a)
    f = r["findings"][0]
    assert f["law"] == "M1"
    assert ".a" in f["detail"]
    assert r["reduce_blocks"] == 1


def test_selector_member_match_m3_empty_reduce_block():
    """Comma reset list covers a member selector; a reduce block that
    resets nothing needed fires M3 exactly once."""
    css = """
.x{transition:transform 1s}
@media (prefers-reduced-motion: reduce){
  .a,.x,.b{transition:none}
}
"""
    r = cmr.audit_text("m.css", css)
    assert _laws(r) == {"M1": 0, "M2": 0, "M3": 0}
    assert r["covered"] == 1

    css2 = """
.x{transition:transform 1s}
@media (prefers-reduced-motion: reduce){
  .other:hover{color:red}
}
"""
    r2 = cmr.audit_text("m2.css", css2)
    assert r2["by_law"]["M3"] == 1
    assert r2["by_law"]["M1"] == 1  # M1 and M3 both tell the story
    assert r2["reduce_blocks"] == 1

    css3 = """
.p,.q{animation:jig 1s}
@media (prefers-reduced-motion: reduce){
  .q{animation:none}
}
"""
    r3 = cmr.audit_text("m3.css", css3)
    # motion selector is itself a comma list ".p,.q"; the reset member
    # ".q" satisfies coverage via the per-member clause (mutant: drop
    # `any(m in sels for m in members)` and this goes uncovered)
    assert r3["by_law"]["M1"] == 0
    assert r3["covered"] == 1
    assert r3["findings"] == []


def test_legacy_webkit_only_coverage_is_advisory():
    """Coverage registered ONLY via (-webkit-prefers-reduced-motion:
    reduce) keeps the rule covered (rc-neutral) but fires A1."""
    css = """
.w{animation:fade 2s}
@media (-webkit-prefers-reduced-motion: reduce){ .w{animation:none} }
"""
    r = cmr.audit_text("w.css", css)
    assert r["by_law"]["M1"] == 0
    assert r["advisory_by_law"]["A1"] == 1
    assert r["advisories"][0]["kind"] == "legacy_prefixed_coverage"
    assert r["reduce_blocks"] == 1


def test_cli_dir_scan_determinism_and_exit(tmp_path):
    """CLI: directory scan of *.css sorted, --json schema, exit 1 on
    findings, byte-identical reruns."""
    (tmp_path / "ok.css").write_text(".a{transition:color .2s}\n"
                                     "@media (prefers-reduced-motion: reduce)"
                                     "{.a{transition:none}}\n", encoding="utf-8")
    (tmp_path / "bad.css").write_text(".b{animation:jig 1s}\n",
                                      encoding="utf-8")
    out = subprocess.run([sys.executable, str(TOOL), str(tmp_path),
                          "--json"], capture_output=True, text=True)
    assert out.returncode == 1
    d = json.loads(out.stdout)
    assert d["schema"] == "l3-portfolio/reduced-motion-rules/v1"
    assert d["files"] == 2
    assert d["findings"] == 1
    assert [r["file"] for r in d["reports"]] == [str(tmp_path / "bad.css"),
                                                 str(tmp_path / "ok.css")]
    out2 = subprocess.run([sys.executable, str(TOOL), str(tmp_path),
                           "--json"], capture_output=True, text=True)
    assert out2.stdout == out.stdout
    clean = subprocess.run([sys.executable, str(TOOL),
                            str(tmp_path / "ok.css"), "--quiet"],
                           capture_output=True, text=True)
    assert clean.returncode == 0
    missing = subprocess.run([sys.executable, str(TOOL),
                              str(tmp_path / "nope.css"), "--quiet"],
                             capture_output=True, text=True)
    assert missing.returncode == 2
