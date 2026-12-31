#!/usr/bin/env python3
"""Wave 443 (mm2) pins for tools/mobile_viewport_overflow_audit.py.

The law: zero horizontal overflow at 375px and 768px across the BUILT site
pages. Incumbents only cover 390 (mobile_390_playwright) and 1440+390
(visual_qa_playwright); 768 is where desktop media queries switch ON. These
pins run real headless Chromium over tiny tmp fixtures (fast, isolated):
offender attribution (uncontained vs scrollable vs fixed vs svg), the
viewport-meta mismatch law, census completeness, CLI exit codes, and
byte-deterministic results.json.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "mobile_viewport_overflow_audit.py"
FIX = ROOT / "tests" / "fixtures" / "mobile_overflow"

sys.path.insert(0, str(ROOT / "tools"))
import mobile_viewport_overflow_audit as mvoa  # noqa: E402


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True, timeout=240)


def audit_fixtures(tmp: Path, viewports: str = "375,768") -> dict:
    r = run("--site", str(FIX), "--out", str(tmp), "--viewports", viewports)
    assert r.returncode in (0, 1), r.stdout + r.stderr
    return json.loads((tmp / "results.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------ classify unit


def test_classify_buckets():
    raw = {"vw": 375, "docW": 900, "docH": 500, "elements": [
        {"desc": "div.wide", "left": 0, "right": 900, "width": 900,
         "pos": "static", "ctx": None, "in_svg": False},
        {"desc": "div.scrolled", "left": 0, "right": 800, "width": 800,
         "pos": "static", "ctx": {"tag": "section", "cls": "tablewrap", "ox": "auto"},
         "in_svg": False},
        {"desc": "div.floater", "left": 0, "right": 700, "width": 700,
         "pos": "fixed", "ctx": None, "in_svg": False},
        {"desc": "rect.bar", "left": 0, "right": 600, "width": 600,
         "pos": "static", "ctx": None, "in_svg": True},
        {"desc": "div.wide", "left": 0, "right": 900, "width": 900,
         "pos": "static", "ctx": None, "in_svg": False},  # dup -> deduped
        {"desc": "a.skip", "left": -9999, "right": -9888, "width": 111,
         "pos": "absolute", "ctx": None, "in_svg": False},
    ]}
    rec = mvoa.classify(raw, 375)
    assert rec["page_overflow"] is True
    assert [u["desc"] for u in rec["uncontained"]] == ["div.wide"]  # dup dropped
    assert [s["desc"] for s in rec["scrollable"]] == ["div.scrolled"]
    assert [h["desc"] for h in rec["hidden_offscreen"]] == ["a.skip"]
    assert rec["viewport_meta_mismatch"] is False
    assert rec["clean"] is False


def test_classify_meta_mismatch():
    rec = mvoa.classify({"vw": 980, "docW": 980, "docH": 400, "elements": []}, 375)
    assert rec["viewport_meta_mismatch"] is True and rec["clean"] is False
    ok = mvoa.classify({"vw": 375, "docW": 375, "docH": 400, "elements": []}, 375)
    assert ok["clean"] is True


# ------------------------------------------------------------ live browser


def test_wide_div_flagged_at_both_viewports(tmp_path):
    rep = audit_fixtures(tmp_path)
    for v in ("w375", "w768"):
        rec = rep["results"][v]["wide.html"]
        assert rec["page_overflow"] is True, (v, rec)
        assert any("wide" in u["desc"] for u in rec["uncontained"])
        assert "wide.html" in rep["per_viewport"][v]["dirty_pages"]
    assert rep["summary"]["clean"] is False
    assert rep["summary"]["overflow_pages"] == 2  # 1 page x 2 viewports


def test_offscreen_skip_link_is_information(tmp_path):
    # left:-9999px skip pattern (webaim.org/techniques/css/invisiblecontent):
    # fully off-screen left never extends scrollWidth -> informational, clean.
    rep = audit_fixtures(tmp_path)
    for v in ("w375", "w768"):
        rec = rep["results"][v]["offscreen.html"]
        assert rec["page_overflow"] is False
        assert not rec["uncontained"]
        assert any("skip" in h["desc"] for h in rec["hidden_offscreen"])
        assert rec["clean"] is True
        assert "offscreen.html" not in rep["per_viewport"][v]["dirty_pages"]


def test_clean_page_stays_clean(tmp_path):
    rep = audit_fixtures(tmp_path)
    for v in ("w375", "w768"):
        rec = rep["results"][v]["clean.html"]
        assert rec["clean"] is True and rec["page_overflow"] is False
        assert rec["viewport_meta_mismatch"] is False


def test_scroll_container_is_information_only(tmp_path):
    rep = audit_fixtures(tmp_path)
    for v in ("w375", "w768"):
        rec = rep["results"][v]["scrollable.html"]
        assert rec["scrollable"], "inner wide div should be recorded"
        assert not rec["uncontained"]
        assert rec["page_overflow"] is False  # contained -> doc doesn't scroll
        assert rec["clean"] is True


def test_missing_viewport_meta_caught(tmp_path):
    rep = audit_fixtures(tmp_path)
    for v in ("w375", "w768"):
        rec = rep["results"][v]["nometa.html"]
        assert rec["viewport_meta_mismatch"] is True, (v, rec["viewport_width"])
    assert rep["summary"]["meta_mismatch_pages"] == 2


def test_results_deterministic(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    audit_fixtures(a)
    audit_fixtures(b)
    assert (a / "results.json").read_bytes() == (b / "results.json").read_bytes()


# ------------------------------------------------------------ CLI laws


def test_rc0_when_told_only_clean_page(tmp_path):
    r = run("--site", str(FIX), "--files", "clean.html",
            "--out", str(tmp_path), "--viewports", "375,768")
    assert r.returncode == 0, r.stdout
    assert "OVERFLOW CLEAN" in r.stdout


def test_bad_viewports_usage(tmp_path):
    r = run("--site", str(FIX), "--out", str(tmp_path), "--viewports", "375,abc")
    assert r.returncode == 2 and "USAGE" in r.stdout
    r = run("--site", str(FIX), "--out", str(tmp_path), "--viewports", "100")
    assert r.returncode == 2  # below 240 floor


def test_missing_page_usage(tmp_path):
    r = run("--site", str(FIX), "--files", "nope.html", "--out", str(tmp_path))
    assert r.returncode == 2 and "page not found" in r.stdout


# ------------------------------------------------------------ census


def test_census_is_full_sorted_site():
    pages = mvoa.page_census(ROOT / "site")
    assert pages == sorted(pages)
    assert "index.html" in pages
    assert any(p.startswith("case-studies/") for p in pages)
    assert len(pages) >= 100  # the built portfolio is 140+ pages; roster never pinned


def test_single_viewport_override(tmp_path):
    rep = audit_fixtures(tmp_path, viewports="768")
    assert list(rep["viewports"]) == ["w768"]
    assert rep["summary"]["page_checks"] == 5
