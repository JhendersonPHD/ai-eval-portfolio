#!/usr/bin/env python3
"""W356 pins for tools/check_reduced_motion.py (CSS->MD reduced-motion audit).

16 pins (P1-P16): R1 animation without reduced-motion fallback, R2
transition without fallback (property-family specificity), R3 malformed
prefers-reduced-motion query, A1 unreferenced-keyframes advisory
(rc-neutral), census, determinism, comment stripping, keyframe steps
never rules, !important handling, and the shipped example census.
tmp_path fixtures only; NO dogfood paths.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "check_reduced_motion.py"
EXAMPLE = REPO / "tools" / "check_reduced_motion_example.css"


def _load():
    spec = importlib.util.spec_from_file_location("check_reduced_motion_w356",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()

_BASE = (
    "/* W356 pin fixture base: one covered transition rule, one covered\n"
    "   animation rule, one referenced @keyframes, one valid reduced-motion\n"
    "   block. Each pin appends its own planted cases. */\n"
    ".widget {\n"
    "  transition: transform 0.2s ease;\n"
    "}\n"
    ".wobbly {\n"
    "  animation: wobble 2s ease infinite;\n"
    "}\n"
    "@keyframes wobble {\n"
    "  from { transform: rotate(0deg); }\n"
    "  to { transform: rotate(4deg); }\n"
    "}\n"
    "@media (prefers-reduced-motion: reduce) {\n"
    "  .widget { transition: none; }\n"
    "  .wobbly { animation: none; }\n"
    "}\n"
)


def _doc(*extra):
    """Base doc (S1-S3 + A1 quiet by default) plus planted extras."""
    return _BASE + ("\n" + "\n".join(extra) if extra else "")


def _kinds(report):
    return sorted(f["kind"] for f in report["findings"])


# P1 clean -> zero findings/advisories; base census -------------------------------
def test_p1_clean():
    r = M.audit_text("clean.css", _doc())
    assert r["findings"] == [] and r["advisories"] == []
    assert r["error"] is None
    assert r["rules_seen"] == 4 and r["motion_rules"] == 2
    assert r["reduced_blocks"] == 1 and r["keyframes_seen"] == 1


# P2 R1 animation without fallback fires; selector + universal silence -------------
def test_p2_animation_law():
    r = M.audit_text("r1.css", _doc(
        ".fly { animation: fly-by 2s linear infinite; }"))
    assert _kinds(r) == ["animation_without_reduced_motion"]
    r2 = M.audit_text("r1b.css", _doc(
        ".fly { animation: fly-by 2s linear infinite; }",
        "@media (prefers-reduced-motion: reduce) { .fly { animation: none; } }"))
    assert r2["findings"] == []
    r3 = M.audit_text("r1c.css", _doc(
        ".fly { animation: fly-by 2s linear infinite; }",
        "@media (prefers-reduced-motion: reduce) { * { animation: none; } }"))
    assert r3["findings"] == []


# P3 R2 transition without fallback fires; family specificity ----------------------
def test_p3_transition_law():
    r = M.audit_text("r2.css", _doc(
        ".slide { transition: opacity 0.3s ease; }"))
    assert _kinds(r) == ["transition_without_reduced_motion"]
    r2 = M.audit_text("r2b.css", _doc(
        ".slide { transition: opacity 0.3s ease; }",
        "@media (prefers-reduced-motion: reduce) { .slide { transition: none; } }"))
    assert r2["findings"] == []
    # universal ANIMATION reset does not cover a transition
    r3 = M.audit_text("r2c.css", _doc(
        ".slide { transition: opacity 0.3s ease; }",
        "@media (prefers-reduced-motion: reduce) { * { animation: none; } }"))
    assert _kinds(r3) == ["transition_without_reduced_motion"]


# P4 R3 malformed query fires and provides no coverage ------------------------------
def test_p4_malformed_query():
    r = M.audit_text("r3.css", _doc(
        ".z { animation: z 1s; }",
        "@media (prefers-reduced-motion) { .z { animation: none; } }"))
    kinds = _kinds(r)
    assert "reduced_motion_query_malformed" in kinds
    assert "animation_without_reduced_motion" in kinds
    r2 = M.audit_text("r3b.css", _doc(
        ".z { animation: z 1s; }",
        "@media (prefers-reduced-motion: no-preference) { .z { animation: none; } }"))
    assert "reduced_motion_query_malformed" in _kinds(r2)
    r3 = M.audit_text("r3c.css", _doc(
        ".z { animation: z 1s; }",
        "@media (prefers-reduced-motion: reduce) { .z { animation: none; } }"))
    assert r3["findings"] == []


# P5 A1 keyframes_unreferenced fires; rc-neutral; longhand reference/reset ----------
def test_p5_keyframes_advisory(tmp_path):
    extra = "@keyframes orphan-kf { from { opacity: 0; } to { opacity: 1; } }"
    r = M.audit_text("a1.css", _doc(extra))
    assert r["findings"] == []
    assert len(r["advisories"]) == 1
    assert r["advisories"][0]["kind"] == "keyframes_unreferenced"
    assert r["advisory_by_law"]["A1"] == 1
    hf = tmp_path / "a1.css"
    hf.write_text(_doc(extra))
    assert M.main([str(hf), "--quiet"]) == 0
    r2 = M.audit_text("a1b.css", _doc(
        ".named { animation-name: orphan-kf; }",
        "@media (prefers-reduced-motion: reduce) { .named { animation-name: none; } }"))
    assert r2["findings"] == [] and r2["advisories"] == []


# P6 base census --------------------------------------------------------------------
def test_p6_census():
    r = M.audit_text("census.css", _doc(
        ".extra-a { animation: a 1s; }",
        ".extra-b { transition: b 1s; }"))
    assert r["rules_seen"] == 6
    assert r["motion_rules"] == 4
    assert r["reduced_blocks"] == 1
    assert r["keyframes_seen"] == 1


# P7 law independence + determinism + sorted findings -------------------------------
def test_p7_independence_determinism():
    doc = _doc(".q1 { animation: q 1s; }",
               ".q2 { transition: w 1s; }",
               ".q3 { transition: x 1s; }",
               "@media (prefers-reduced-motion) { .q2 { transition: none; } }")
    r1 = M.audit_text("ind.css", doc)
    r2 = M.audit_text("ind.css", doc)
    assert r1["findings"] == r2["findings"]
    assert r1["by_law"] == {"R1": 1, "R2": 2, "R3": 1}
    keys = [(f["line"], f["law"]) for f in r1["findings"]]
    assert keys == sorted(keys)


# P8 read-error rc 2 + clean tiny doc rc 0 ------------------------------------------
def test_p8_read_rc(tmp_path, capsys):
    assert M.main([str(tmp_path / "nope.css"), "--quiet"]) == 2
    assert "not found" in capsys.readouterr().err
    tiny = tmp_path / "tiny.css"
    tiny.write_text(".t { transition: opacity 0.2s; }\n"
                    "@media (prefers-reduced-motion: reduce) "
                    "{ .t { transition: none; } }\n")
    assert M.main([str(tiny), "--quiet"]) == 0


# P9 --md artifacts -------------------------------------------------------------------
def test_p9_md(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "REPO", tmp_path)
    hf = tmp_path / "c.css"
    hf.write_text(_doc())
    assert M.main([str(hf), "--md", "--quiet"]) == 0
    md = tmp_path / "reports" / "reduced-motion-audit.md"
    js = tmp_path / "reports" / "reduced-motion-audit.json"
    assert md.is_file() and js.is_file()
    text = md.read_text(encoding="utf-8")
    assert "# Reduced-motion media-query audit" in text
    assert "_No findings._" in text
    rep = json.loads(js.read_text(encoding="utf-8"))
    assert rep["schema"] == M.SCHEMA


# P10 --json / --quiet ------------------------------------------------------------------
def test_p10_json_quiet(tmp_path, capsys):
    hf = tmp_path / "c.css"
    hf.write_text(_doc())
    assert M.main([str(hf), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["rules_seen"] == 4 and rep["motion_rules"] == 2
    M.main([str(hf), "--quiet"])
    assert capsys.readouterr().out == ""


# P11 comment stripping (braces + media inside comments are invisible) -----------------
def test_p11_comments():
    doc = ("/* .ghost { transition: all 1s; }\n"
           "   @media (prefers-reduced-motion: reduce) "
           "{ .ghost { transition: none; } } */\n" + _doc())
    r = M.audit_text("cm.css", doc)
    assert r["rules_seen"] == 4
    assert r["findings"] == [] and r["advisories"] == []


# P12 keyframe steps are never rules or motion ------------------------------------------
def test_p12_keyframe_steps():
    doc = _doc(
        "@keyframes steps-only { from { transform: translateY(0); } "
        "50% { opacity: 0.5; } to { transform: none; } }",
        ".uses-steps { animation: steps-only 1s; }",
        "@media (prefers-reduced-motion: reduce) "
        "{ .uses-steps { animation: none; } }")
    r = M.audit_text("steps.css", doc)
    assert r["rules_seen"] == 6
    assert r["motion_rules"] == 3
    assert r["keyframes_seen"] == 2
    assert r["findings"] == [] and r["advisories"] == []


# P13 !important stripping (motion + reset) ------------------------------------------------
def test_p13_important():
    doc = _doc(".imp { animation: bob2 1s !important; }",
               "@media (prefers-reduced-motion: reduce) "
               "{ .imp { animation: none !important; } }")
    r = M.audit_text("imp.css", doc)
    assert r["findings"] == []
    assert r["reduced_blocks"] == 2
    r2 = M.audit_text("imp2.css", _doc(".quiet { animation: none !important; }"))
    assert r2["motion_rules"] == 2 and r2["rules_seen"] == 5
    assert r2["findings"] == []


# P14 example fixture census (planted R1x1 R2x2 R3x1 + A1x1, rc 1) ------------------------
def test_p14_example_cli():
    proc = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE),
                           "--json"], capture_output=True, text=True,
                          timeout=60)
    assert proc.returncode == 1
    rep = json.loads(proc.stdout)
    assert rep["by_law"] == {"R1": 1, "R2": 2, "R3": 1}
    assert rep["rules_seen"] == 8 and rep["motion_rules"] == 5
    assert rep["reduced_blocks"] == 1 and rep["keyframes_seen"] == 2
    assert len(rep["findings"]) == 4
    assert len(rep["advisories"]) == 1
    assert rep["advisory_by_law"] == {"A1": 1}


# P15 static-only rule + empty doc ------------------------------------------------------------
def test_p15_static_and_empty(tmp_path):
    r = M.audit_text("static.css", _doc(".stat { color: #333; }"))
    assert r["rules_seen"] == 5 and r["motion_rules"] == 2
    assert r["findings"] == [] and r["advisories"] == []
    hf = tmp_path / "e.css"
    hf.write_text("/* nothing */\n")
    assert M.main([str(hf), "--quiet"]) == 0


# P16 non-reduced media blocks provide no coverage ------------------------------------------------
def test_p16_other_media_ignored():
    r = M.audit_text("mq.css", _doc(
        ".mq { transition: opacity 0.3s; }",
        "@media print { .mq { transition: none; } }"))
    assert _kinds(r) == ["transition_without_reduced_motion"]
    r2 = M.audit_text("mq2.css", _doc(
        ".mq { transition: opacity 0.3s; }",
        "@media (min-width: 60em) { .mq { transition: none; } }"))
    assert _kinds(r2) == ["transition_without_reduced_motion"]
