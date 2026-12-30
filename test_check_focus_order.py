#!/usr/bin/env python3
"""W354 pins for tools/check_focus_order.py (HTML->MD focus-order CLI).

16 pins (P1-P16): K1 positive tabindex, K2 card click without button
semantics, K3 href-less anchor, K4 skip-nav missing, A1 redundant
tabindex advisory (rc-neutral), rc laws, --md/--json artifacts, and the
shipped example census. tmp_path fixtures only; NO dogfood paths.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "check_focus_order.py"
EXAMPLE = REPO / "tools" / "check_focus_order_example.html"


def _load():
    spec = importlib.util.spec_from_file_location("check_focus_order_w354",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()

CLEAN = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>t</title></head>
<body>
<a href="#main">Skip to content</a>
<main id="main"><article class="card"><a href="/p/one">One</a></article></main>
</body></html>
"""


def _doc(*body):
    """Card page WITH a satisfied skip-nav anchor (K4 quiet by default)."""
    return ('<!doctype html>\n<html><body>\n<a href="#main">Skip</a>'
            '<main id="main">\n' + "\n".join(body) + '\n</main>\n</body></html>\n')


def _kinds(report):
    return sorted(f["kind"] for f in report["findings"])


# P1 clean -> zero findings/advisories -------------------------------------------
def test_p1_clean():
    r = M.audit_text("clean.html", CLEAN)
    assert r["findings"] == [] and r["advisories"] == []
    assert r["error"] is None and r["anchors_seen"] == 2


# P2 K1 positive tabindex fires; 0/-1 do not --------------------------------------
def test_p2_positive_tabindex():
    r = M.audit_text("k1.html", _doc('<button tabindex="3">x</button>'))
    assert _kinds(r) == ["positive_tabindex"]
    assert r["findings"][0]["line"] >= 1
    for ti in ("0", "-1"):
        r2 = M.audit_text("k1ok.html",
                          _doc('<button tabindex="%s">x</button>' % ti))
        assert "positive_tabindex" not in _kinds(r2)


# P3 K2 onclick card without button semantics fires -------------------------------
def test_p3_card_click_no_semantics():
    r = M.audit_text("k2.html", _doc('<div class="card" onclick="go()">c</div>'))
    assert _kinds(r) == ["card_click_no_button_semantics"]


# P4 K2 silent on natives and on the div-button pair ------------------------------
def test_p4_card_click_ok():
    for frag in ('<button onclick="go()">x</button>',
                 '<a href="/p" onclick="go()">x</a>',
                 '<input onclick="go()">',
                 '<div role="button" tabindex="0" onclick="go()">x</div>'):
        r = M.audit_text("k2ok.html", _doc(frag))
        assert "card_click_no_button_semantics" not in _kinds(r), frag


# P5 K3 href-less anchor fires; href anchor silent --------------------------------
def test_p5_anchor_href():
    r = M.audit_text("k3.html", _doc('<a class="card-link">x</a>'))
    assert _kinds(r) == ["anchor_missing_href"]
    r2 = M.audit_text("k3ok.html", _doc('<a href="/p">x</a>'))
    assert "anchor_missing_href" not in _kinds(r2)


# P6 K4 fires without a skip anchor; CLEAN is silent ------------------------------
def test_p6_skip_nav():
    bare = ('<!doctype html>\n<html><body><main id="main">x</main>'
            '</body></html>\n')
    r = M.audit_text("k4.html", bare)
    assert _kinds(r) == ["skip_nav_missing"]
    r2 = M.audit_text("k4ok.html", CLEAN)
    assert "skip_nav_missing" not in _kinds(r2)


# P7 K4 fires when the href target id is missing even with "skip" text -----------
def test_p7_skip_target_missing():
    doc = ('<!doctype html>\n<html><body><a href="#ghost">Skip to x</a>'
           '<main>no id</main></body></html>\n')
    r = M.audit_text("k4ghost.html", doc)
    assert _kinds(r) == ["skip_nav_missing"]


# P8 A1 redundant tabindex=0 advisory is rc-neutral -------------------------------
def test_p8_advisory_rc_neutral():
    r = M.audit_text("a1.html", _doc('<button tabindex="0">x</button>'))
    assert r["findings"] == []
    assert len(r["advisories"]) == 1
    assert r["advisories"][0]["kind"] == "redundant_tabindex_zero"
    assert r["advisory_by_law"]["A1"] == 1


# P9 determinism + sorted findings ------------------------------------------------
def test_p9_determinism():
    doc = _doc('<a>x</a>', '<div onclick="g()">y</div>',
               '<button tabindex="2">z</button>')
    r1 = M.audit_text("d.html", doc)
    r2 = M.audit_text("d.html", doc)
    assert r1["findings"] == r2["findings"]
    keys = [(f["line"], f["law"]) for f in r1["findings"]]
    assert keys == sorted(keys)
    assert _kinds(r1) == sorted(["anchor_missing_href",
                                 "card_click_no_button_semantics",
                                 "positive_tabindex"])


# P10 read-error rc 2 + clean tiny doc rc 0 ---------------------------------------
def test_p10_read_rc(tmp_path, capsys):
    assert M.main([str(tmp_path / "nope.html"), "--quiet"]) == 2
    assert "not found" in capsys.readouterr().err
    tiny = tmp_path / "tiny.html"
    tiny.write_text('<a href="#m">Skip</a><main id="m"></main>')
    assert M.main([str(tiny), "--quiet"]) == 0


# P11 --md artifacts ---------------------------------------------------------------
def test_p11_md(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "REPO", tmp_path)
    hf = tmp_path / "c.html"
    hf.write_text(CLEAN)
    rc = M.main([str(hf), "--md", "--quiet"])
    assert rc == 0
    md = tmp_path / "reports" / "focus-order-audit.md"
    js = tmp_path / "reports" / "focus-order-audit.json"
    assert md.is_file() and js.is_file()
    text = md.read_text(encoding="utf-8")
    assert "# Interactive-card keyboard focus-order audit" in text
    assert "_No findings._" in text
    rep = json.loads(js.read_text(encoding="utf-8"))
    assert rep["schema"] == M.SCHEMA


# P12 --json / --quiet -------------------------------------------------------------
def test_p12_json_quiet(tmp_path, capsys):
    hf = tmp_path / "c.html"
    hf.write_text(CLEAN)
    assert M.main([str(hf), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["anchors_seen"] == 2
    M.main([str(hf), "--quiet"])
    assert capsys.readouterr().out == ""


# P13 element/anchor census ---------------------------------------------------------
def test_p13_census():
    doc = _doc('<article class="card"><a href="/p">One</a></article>',
               '<div><p>x</p></div>')
    r = M.audit_text("census.html", doc)
    # start tags: html, body, skip-a, main, article, card-a, div, p = 8
    # anchors: skip-a + card-a = 2
    assert r["elements_seen"] == 8
    assert r["anchors_seen"] == 2
    assert r["findings"] == []


# P14 law independence: K1+K2+K3 together, by_law matches ---------------------------
def test_p14_independence():
    doc = _doc('<button tabindex="5">b</button>',
               '<div onclick="g()">d</div>', '<a>x</a>')
    r = M.audit_text("ind.html", doc)
    assert r["by_law"] == {"K1": 1, "K2": 1, "K3": 1, "K4": 0}
    assert len(r["findings"]) == sum(r["by_law"].values())


# P15 example fixture census (planted K1x1 K2x1 K3x1 K4x1 + A1x1, rc 1) --------------
def test_p15_example_cli():
    proc = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE),
                           "--json"], capture_output=True, text=True,
                          timeout=60)
    assert proc.returncode == 1
    rep = json.loads(proc.stdout)
    assert rep["by_law"] == {"K1": 1, "K2": 1, "K3": 1, "K4": 1}
    assert len(rep["findings"]) == 4
    assert len(rep["advisories"]) == 1
    assert rep["advisory_by_law"] == {"A1": 1}


# P16 K4 fires at most once per document --------------------------------------------
def test_p16_k4_once():
    doc = ('<!doctype html>\n<html><body><a>x</a><a>y</a><a>z</a>'
           '</body></html>\n')
    r = M.audit_text("once.html", doc)
    assert r["by_law"]["K4"] == 1
    assert r["by_law"]["K3"] == 3
    assert sum(1 for f in r["findings"] if f["law"] == "K4") == 1
