#!/usr/bin/env python3
"""W350 (ft5, 2026-12-23) — pins for tools/cls_dimension_lint.py.

CLS layout-shift dimension checker: every ``<img>``/``<video>``/
``<iframe>`` MUST declare explicit width+height so the browser reserves
layout space before the resource loads (developer.mozilla.org/en-US/
docs/Glossary/CLS; sizzy.co/blog/fix-cumulative-layout-shift;
builderlexicon.com/terms/layout-shift-aspect-ratio-reservation).
Synthetic fixtures only — tmp_path, NO dogfood paths.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "cls_dimension_lint_w350", ROOT / "tools" / "cls_dimension_lint.py")
MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["cls_dimension_lint_w350"] = MOD
_SPEC.loader.exec_module(MOD)

SCHEMA = MOD.SCHEMA
FIXTURE = ROOT / "tools" / "cls_dimension_lint_example.html"


def _audit(html: str):
    return MOD.audit_text("t.html", html)


def _laws(html: str):
    return [f["law"] for f in _audit(html)["findings"]]


def _write(tmp_path, html, name):
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return str(p)


# P1 — fixture census: 10 elements (6 img, 2 video, 2 iframe); L1x2 L2x1
# L3x1 L4x4; A1x1 advisory.
def test_p1_fixture_census():
    res = MOD.audit_paths([str(FIXTURE)])
    f = res["files"][0]
    assert res["elements_total"] == 10
    assert res["by_law"] == {"L1": 2, "L2": 1, "L3": 1, "L4": 4}
    assert res["advisories"] == {"A1": 1}
    assert f["counts"]["elements_total"] == 10
    assert len(res["findings"]) == 8


# P2 — the fixture exercises every finding kind.
def test_p2_finding_kinds():
    res = MOD.audit_paths([str(FIXTURE)])
    kinds = {x["kind"] for x in res["files"][0]["findings"]}
    assert kinds == {"img_missing_dimensions", "video_missing_dimensions",
                     "iframe_missing_dimensions", "nonpositive_dimension"}


# P3 — img with width+height is clean.
def test_p3_img_clean():
    assert _laws('<img src="a.webp" width="1280" height="720" '
                 'alt="A">') == []


# P4 — img missing height fires L1 (missing half still shifts).
def test_p4_img_missing_height():
    assert _laws('<img src="a.webp" width="640" alt="A">') == ["L1"]


# P5 — video without dimensions fires L2.
def test_p5_video_missing():
    assert _laws('<video src="c.mp4"></video>') == ["L2"]


# P6 — iframe with width+height is clean.
def test_p6_iframe_clean():
    assert _laws('<iframe src="e.html" width="560" height="315">'
                 '</iframe>') == []


# P7 — iframe missing width fires L3.
def test_p7_iframe_missing_width():
    assert _laws('<iframe src="e.html" height="315"></iframe>') == ["L3"]


# P8 — width="0" is not a reservation: L4 (height still valid).
def test_p8_zero_dimension():
    assert _laws('<img src="a.webp" width="0" height="720" '
                 'alt="A">') == ["L4"]


# P9 — width="100%" height="auto": L4 twice (neither is a positive int).
def test_p9_pct_and_auto():
    assert _laws('<img src="a.webp" width="100%" height="auto" '
                 'alt="A">') == ["L4", "L4"]


# P10 — negative dimension fires L4.
def test_p10_negative_dimension():
    assert _laws('<img src="a.webp" width="-5" height="720" '
                 'alt="A">') == ["L4"]


# P11 — dims + inline style width/height: A1 advisory, findings stay empty.
def test_p11_style_override_advisory():
    res = _audit('<img src="a.webp" width="1280" height="720" '
                 'style="width:100%;height:auto" alt="A">')
    assert res["findings"] == []
    assert [a["law"] for a in res["advisories"]] == ["A1"]
    assert res["counts"]["A1"] == 1


# P12 — no inline style dims: no A1.
def test_p12_no_style_no_advisory():
    res = _audit('<img src="a.webp" width="1280" height="720" alt="A">')
    assert res["advisories"] == []


# P13 — commented-out elements are not markup.
def test_p13_comment_ghost():
    res = _audit('<!-- <img src="g.webp"> -->')
    assert res["counts"]["elements_total"] == 0


# P14 — tag/attr case-insensitivity: uppercase <IMG WIDTH= HEIGHT=> clean.
def test_p14_uppercase_clean():
    assert _laws('<IMG SRC="A.WEBP" WIDTH="1280" HEIGHT="720" '
                 'ALT="A">') == []


# P15 — cross-file findings sort (file, line, law, kind); JSON round-trips.
def test_p15_cross_file_sort_and_json(tmp_path):
    a = _write(tmp_path, '<img src="x.webp">', name="a.html")
    b = _write(tmp_path, '<video src="y.mp4"></video>', name="b.html")
    res = MOD.audit_paths([b, a])
    keys = [(f["file"], f["line"], f["law"], f["kind"])
            for f in res["findings"]]
    assert keys == sorted(keys)
    assert keys[0][0].endswith("a.html")
    assert keys[-1][0].endswith("b.html")
    blob = json.dumps(res, indent=2, sort_keys=True)
    assert json.loads(blob)["schema"] == SCHEMA


# P16 — render_md is byte-deterministic and carries the header census.
def test_p16_render_md_deterministic():
    res = MOD.audit_paths([str(FIXTURE)])
    md1 = MOD.render_md(res)
    md2 = MOD.render_md(MOD.audit_paths([str(FIXTURE)]))
    assert md1 == md2
    assert "# cls-dimension-lint audit" in md1
    assert "elements_total: 10" in md1
    assert "L1 img_missing_dimensions: 2" in md1
    assert "L2 video_missing_dimensions: 1" in md1
    assert "L3 iframe_missing_dimensions: 1" in md1
    assert "L4 nonpositive_dimension: 4" in md1


# P17 — element record shape is exact.
def test_p17_element_record_shape():
    res = _audit('<img src="a.webp" width="640" height="360" '
                 'style="width:100%" alt="A">\n'
                 '<video src="c.mp4"></video>')
    els = res["elements"]
    assert els[0] == {"line": 1, "tag": "img", "width": "640",
                      "height": "360", "style_dims": True}
    assert els[1] == {"line": 2, "tag": "video", "width": None,
                      "height": None, "style_dims": False}


# P18 — exit-code law: findings -> 1, clean -> 0, unreadable -> 2
# (read errors win over findings).
def test_p18_exit_codes(tmp_path):
    bad = _write(tmp_path, '<img src="x.webp">', name="bad.html")
    good = _write(tmp_path, '<img src="y.webp" width="1" height="1">',
                  name="good.html")
    miss = str(tmp_path / "missing.html")
    assert MOD.main([bad, "--json", "--quiet"]) == 1
    assert MOD.main([good, "--json", "--quiet"]) == 0
    assert MOD.main([miss, "--json", "--quiet"]) == 2
    assert MOD.main([bad, miss, "--json", "--quiet"]) == 2
