#!/usr/bin/env python3
"""W355 pins for tools/check_srcset.py (HTML->MD responsive srcset audit).

16 pins (P1-P16): S1 non-ascending srcset widths, S2 invalid sizes,
S3 srcset without sizes, A1 dead-sizes advisory (rc-neutral), census,
rc laws, --md/--json artifacts, and the shipped example census.
tmp_path fixtures only; NO dogfood paths.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "check_srcset.py"
EXAMPLE = REPO / "tools" / "check_srcset_example.html"


def _load():
    spec = importlib.util.spec_from_file_location("check_srcset_w355", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()

_CLEAN_IMG = ('<img src="hero.jpg" srcset="hero-640.jpg 640w, '
              'hero-1280.jpg 1280w" '
              'sizes="(min-width: 60em) 100vw, 50vw" alt="hero">')


def _doc(*extra):
    """Page WITH one clean hero image (S1-S3 + A1 quiet by default)."""
    return ('<!doctype html>\n<html><body>\n' + _CLEAN_IMG + '\n'
            + "\n".join(extra) + '\n</body></html>\n')


def _kinds(report):
    return sorted(f["kind"] for f in report["findings"])


# P1 clean -> zero findings/advisories -------------------------------------------
def test_p1_clean():
    r = M.audit_text("clean.html", _doc())
    assert r["findings"] == [] and r["advisories"] == []
    assert r["error"] is None
    assert r["images_seen"] == 1 and r["srcset_images"] == 1


# P2 S1 descending/duplicate widths fire; ascending silent ------------------------
def test_p2_widths_ascending():
    r = M.audit_text("s1.html", _doc(
        '<img src="d.jpg" srcset="d1280.jpg 1280w, d640.jpg 640w" '
        'sizes="100vw" alt="d">'))
    assert _kinds(r) == ["srcset_widths_not_ascending"]
    dup = M.audit_text("s1dup.html", _doc(
        '<img src="u.jpg" srcset="u640.jpg 640w, u640b.jpg 640w" '
        'sizes="100vw" alt="u">'))
    assert "srcset_widths_not_ascending" in _kinds(dup)
    asc = M.audit_text("s1ok.html", _doc(
        '<img src="a.jpg" srcset="a640.jpg 640w, a2560.jpg 2560w" '
        'sizes="100vw" alt="a">'))
    assert asc["findings"] == []


# P3 S2 invalid sizes fire; valid silent ------------------------------------------
def test_p3_sizes_valid():
    bad = M.audit_text("s2.html", _doc(
        '<img src="b.jpg" srcset="b640.jpg 640w" '
        'sizes="(min-width 60em) 100vw" alt="b">'))
    assert _kinds(bad) == ["sizes_invalid"]
    badunit = M.audit_text("s2u.html", _doc(
        '<img src="c.jpg" srcset="c640.jpg 640w" sizes="100vwx" alt="c">'))
    assert _kinds(badunit) == ["sizes_invalid"]
    ok = M.audit_text("s2ok.html", _doc(
        '<img src="o.jpg" srcset="o640.jpg 640w" '
        'sizes="(min-width: 60em) 100vw, 50vw" alt="o">'))
    assert ok["findings"] == []


# P4 S3 srcset without sizes fires; with sizes silent -----------------------------
def test_p4_srcset_without_sizes():
    r = M.audit_text("s3.html", _doc(
        '<img src="n.jpg" srcset="n640.jpg 640w, n1280.jpg 1280w" alt="n">'))
    assert _kinds(r) == ["srcset_without_sizes"]


# P5 A1 sizes without srcset fires; rc-neutral ------------------------------------
def test_p5_sizes_without_srcset(tmp_path):
    r = M.audit_text("a1.html", _doc('<img src="x.jpg" sizes="100vw" alt="x">'))
    assert r["findings"] == []
    assert len(r["advisories"]) == 1
    assert r["advisories"][0]["kind"] == "sizes_without_srcset"
    assert r["advisory_by_law"]["A1"] == 1
    hf = tmp_path / "a1.html"
    hf.write_text(_doc('<img src="x.jpg" sizes="100vw" alt="x">'))
    assert M.main([str(hf), "--quiet"]) == 0


# P6 density-only srcset is S1-silent ---------------------------------------------
def test_p6_density_only():
    doc = _doc('<img src="dd.jpg" srcset="dd1x.jpg 1x, dd2x.jpg 2x" '
               'sizes="(min-width: 60em) 100vw, 50vw" alt="d">')
    r = M.audit_text("d.html", doc)
    assert r["findings"] == [] and r["advisories"] == []
    assert r["srcset_images"] == 2


# P7 determinism + sorted findings ------------------------------------------------
def test_p7_determinism():
    doc = _doc('<img src="z.jpg" srcset="z1280.jpg 1280w, z640.jpg 640w" '
               'sizes="100vw" alt="z">',
               '<img src="y.jpg" srcset="y640.jpg 640w" '
               'sizes="(min-width 1px) 50vw" alt="y">')
    r1 = M.audit_text("det.html", doc)
    r2 = M.audit_text("det.html", doc)
    assert r1["findings"] == r2["findings"]
    keys = [(f["line"], f["law"]) for f in r1["findings"]]
    assert keys == sorted(keys)
    assert _kinds(r1) == sorted(["srcset_widths_not_ascending",
                                 "sizes_invalid"])


# P8 read-error rc 2 + clean tiny doc rc 0 ----------------------------------------
def test_p8_read_rc(tmp_path, capsys):
    assert M.main([str(tmp_path / "nope.html"), "--quiet"]) == 2
    assert "not found" in capsys.readouterr().err
    tiny = tmp_path / "tiny.html"
    tiny.write_text('<img src="t.jpg" srcset="t640.jpg 640w" '
                    'sizes="100vw" alt="t">')
    assert M.main([str(tiny), "--quiet"]) == 0


# P9 --md artifacts -----------------------------------------------------------------
def test_p9_md(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "REPO", tmp_path)
    hf = tmp_path / "c.html"
    hf.write_text(_doc())
    assert M.main([str(hf), "--md", "--quiet"]) == 0
    md = tmp_path / "reports" / "srcset-audit.md"
    js = tmp_path / "reports" / "srcset-audit.json"
    assert md.is_file() and js.is_file()
    text = md.read_text(encoding="utf-8")
    assert "# Responsive srcset breakpoint audit" in text
    assert "_No findings._" in text
    rep = json.loads(js.read_text(encoding="utf-8"))
    assert rep["schema"] == M.SCHEMA


# P10 --json / --quiet ----------------------------------------------------------------
def test_p10_json_quiet(tmp_path, capsys):
    hf = tmp_path / "c.html"
    hf.write_text(_doc())
    assert M.main([str(hf), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["images_seen"] == 1 and rep["srcset_images"] == 1
    M.main([str(hf), "--quiet"])
    assert capsys.readouterr().out == ""


# P11 image/srcset census -------------------------------------------------------------
def test_p11_census():
    doc = _doc('<img src="a.jpg" srcset="a640.jpg 640w" alt="a">',
               '<img src="b.jpg" alt="b">')
    r = M.audit_text("census.html", doc)
    assert r["images_seen"] == 3
    assert r["srcset_images"] == 2
    assert _kinds(r) == ["srcset_without_sizes"]


# P12 law independence: S1+S2+S3 together, by_law matches ----------------------------
def test_p12_independence():
    doc = _doc('<img src="d.jpg" srcset="d1280.jpg 1280w, d640.jpg 640w" '
               'sizes="100vw" alt="d">',
               '<img src="e.jpg" srcset="e640.jpg 640w" '
               'sizes="(min-width 60em) 100vw" alt="e">',
               '<img src="f.jpg" srcset="f640.jpg 640w" alt="f">')
    r = M.audit_text("ind.html", doc)
    assert r["by_law"] == {"S1": 1, "S2": 1, "S3": 1}
    assert len(r["findings"]) == sum(r["by_law"].values())


# P13 example fixture census (planted S1x1 S2x1 S3x1 + A1x1, rc 1) --------------------
def test_p13_example_cli():
    proc = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE),
                           "--json"], capture_output=True, text=True,
                          timeout=60)
    assert proc.returncode == 1
    rep = json.loads(proc.stdout)
    assert rep["by_law"] == {"S1": 1, "S2": 1, "S3": 1}
    assert rep["images_seen"] == 6 and rep["srcset_images"] == 5
    assert len(rep["findings"]) == 3
    assert len(rep["advisories"]) == 1
    assert rep["advisory_by_law"] == {"A1": 1}


# P14 condition-without-length item fires S2 ------------------------------------------
def test_p14_condition_without_length():
    doc = _doc('<img src="g.jpg" srcset="g640.jpg 640w" '
               'sizes="100vw, (min-width: 60em)" alt="g">')
    r = M.audit_text("g.html", doc)
    assert _kinds(r) == ["sizes_invalid"]


# P15 trailing non-descriptor token is not a width descriptor -------------------------
def test_p15_non_descriptor_token():
    doc = _doc('<img src="h.jpg" srcset="h.jpg 640px" sizes="100vw" alt="h">')
    r = M.audit_text("h.html", doc)
    assert r["findings"] == []
    assert r["srcset_images"] == 2


# P16 no-imgs document is clean ------------------------------------------------------------
def test_p16_no_imgs(tmp_path):
    doc = "<!doctype html>\n<html><body><p>no images</p></body></html>\n"
    r = M.audit_text("empty.html", doc)
    assert r["images_seen"] == 0 and r["findings"] == []
    assert r["advisories"] == []
    hf = tmp_path / "e.html"
    hf.write_text(doc)
    assert M.main([str(hf), "--quiet"]) == 0
