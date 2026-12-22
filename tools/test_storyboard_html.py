#!/usr/bin/env python3
"""test_storyboard_html.py — pin suite for tools/storyboard_html.py.

Wave 279 (ft5_l3_jobhunt_outreach_packs): 30s demo-reel shot-timing
storyboard exporter — synthetic video scene-beats + narration-caption
JSON -> printable dark-theme storyboard HTML sheet, zero external CDN.
Pure stdlib; pins mirror the rubric_diff_html / exec_abstract_md family
laws: INPUT-ORDER, ESCAPE, ZERO-CDN, TIMECODE, TIMING badge, DETERMINISM,
rc 0/1/2, --out atomic, --json payload-only, committed-dogfood drift.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "storyboard_html.py"
EXAMPLE = HERE / "storyboard_example.json"
REPO = HERE.parent
DOGFOOD = REPO / "runs" / "storyboard-html" / "storyboard.html"

SPEC = importlib.util.spec_from_file_location("storyboard_html", TOOL)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def _scene(sid, t0, t1, shot="Shot.", caption="Caption words.", **extra):
    d = {"id": sid, "t_start": t0, "t_end": t1,
         "shot": shot, "caption": caption}
    d.update(extra)
    return d


def _doc(scenes, **extra):
    d = {"title": "30s Demo Reel", "scenes": scenes}
    d.update(extra)
    return d


def _run(args, cwd=HERE):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def _render(doc):
    return MOD.render_html(doc)


# ---------------------------------------------------------------- L1 schema
def test_pin_l1_happy_render_and_schema_key():
    doc = _doc([_scene("s1", 0.0, 7.5), _scene("s2", 7.5, 15.0)])
    out = _render(doc)
    assert "30s Demo Reel" in out
    assert "s1" in out and "s2" in out
    assert "Caption words." in out
    assert MOD.SCHEMA == "l3-portfolio/storyboard-html/v1"
    assert '<!DOCTYPE html>' in out
    assert 'lang="en"' in out


# ------------------------------------------------------------- L2 input-order
def test_pin_l2_input_order_no_resort():
    scenes = [_scene("s3", 0.0, 5.0), _scene("s1", 5.0, 10.0),
              _scene("s2", 10.0, 15.0)]
    out = _render(_doc(scenes))
    assert out.index(">s3<") < out.index(">s1<") < out.index(">s2<")


# ------------------------------------------------------------- L3 timecode
def test_pin_l3_timecode_law():
    assert MOD.timecode(7.5) == "0:07.5"
    assert MOD.timecode(65.0) == "1:05.0"
    assert MOD.timecode(0.0) == "0:00.0"


# -------------------------------------------------------------- L4 escape law
def test_pin_l4_escape_law():
    doc = _doc([_scene("s1", 0.0, 5.0,
                       shot='<b>bold</b> & "quotes"',
                       caption="a < c & d > e")])
    out = _render(doc)
    assert "<b>bold</b>" not in out
    assert "&lt;b&gt;bold&lt;/b&gt;" in out
    assert "&amp;" in out
    assert "a &lt; c &amp; d &gt; e" in out


# ------------------------------------------------------------ L5 zero-CDN law
def test_pin_l5_zero_cdn_law():
    out = _render(_doc([_scene("s1", 0.0, 5.0,
                               shot='https://x.test/a.png',
                               caption="See http://y.test/z")]))
    assert "<script" not in out
    assert "<link" not in out
    assert "src=" not in out
    # URLs only inside escaped text, never as resource refs
    assert 'href="http' not in out


# ------------------------------------------------------------ L6 determinism
def test_pin_l6_determinism():
    doc = _doc([_scene("s1", 0.0, 7.5), _scene("s2", 7.5, 30.0,
                                               duration_s=30.0)])
    assert _render(doc) == _render(doc)
    assert "generated" not in _render(doc).lower().split("<footer")[0]


# ------------------------------------------------------ L7 progress width law
def test_pin_l7_progress_width_law():
    doc = _doc([_scene("s1", 0.0, 7.5), _scene("s2", 7.5, 30.0)])
    out = _render(doc)
    # total = last t_end = 30.0; s1 width = 7.5/30*100 = 25.0%
    assert 'width:25.0%' in out
    assert "width:100.0%" in out


# ---------------------------------------------------------- L8 timing badges
def test_pin_l8_timing_badge_ok_and_warn():
    ok = _render(_doc([_scene("s1", 0.0, 4.0,
                              caption=" ".join(["w"] * 10))]))
    assert "TIMING OK" in ok
    warn_doc = _doc([_scene("s1", 0.0, 4.0,
                            caption=" ".join(["w"] * 20))])
    warn = _render(warn_doc)
    # 20 words / 2.5 wps = 8.0s est vs 4.0s dur -> +4.0s over
    assert "TIMING WARN" in warn
    assert "+4.0s" in warn


# ------------------------------------------------------------- L9 totals line
def test_pin_l9_total_and_meta_line():
    doc = _doc([_scene("s1", 0.0, 7.5), _scene("s2", 7.5, 30.0)])
    out = _render(doc)
    assert "0:30.0" in out
    assert "2 scenes" in out


# ------------------------------------------------- L10 fail-closed (parametrized)
@pytest.mark.parametrize("mutate", [
    pytest.param(lambda d: d.pop("scenes"), id="missing-scenes"),
    pytest.param(lambda d: d.update(scenes=[]), id="empty-scenes"),
    pytest.param(lambda d: d.update(scenes="nope"), id="scenes-not-list"),
    pytest.param(lambda d: d["scenes"].__setitem__(0, "s"), id="scene-not-dict"),
    pytest.param(lambda d: d["scenes"][0].pop("id"), id="missing-id"),
    pytest.param(lambda d: d["scenes"][1].__setitem__("id", "s1"),
                 id="duplicate-id"),
    pytest.param(lambda d: d["scenes"][0].__setitem__("t_start", True),
                 id="bool-time"),
    pytest.param(lambda d: d["scenes"][0].__setitem__("t_end", 0.0),
                 id="t-end-le-t-start"),
    pytest.param(lambda d: d["scenes"][1].__setitem__("t_start", 5.0),
                 id="overlap"),
    pytest.param(lambda d: d["scenes"][0].pop("caption"), id="missing-caption"),
    pytest.param(lambda d: d["scenes"][0].pop("shot"), id="missing-shot"),
    pytest.param(lambda d: d.update(duration_s=12.0), id="duration-mismatch"),
    pytest.param(lambda d: d.update(title=None), id="missing-title"),
], ids=None)
def test_pin_l10_fail_closed(mutate, tmp_path):
    doc = _doc([_scene("s1", 0.0, 7.5), _scene("s2", 7.5, 30.0)])
    mutate(doc)
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    r = _run([str(p)])
    assert r.returncode == 1
    assert r.stderr.strip()


# --------------------------------------------------------------- L11 rc law
def test_pin_l11_rc_laws(tmp_path):
    p = tmp_path / "good.json"
    p.write_text(json.dumps(_doc([_scene("s1", 0.0, 5.0)])),
                 encoding="utf-8")
    assert _run([str(p)]).returncode == 0
    assert _run([str(tmp_path / "nope.json")]).returncode == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert _run([str(bad)]).returncode == 1
    assert _run([]).returncode == 2


# ----------------------------------------------------------- L12 --out file law
def test_pin_l12_out_file_and_receipt(tmp_path):
    p = tmp_path / "good.json"
    doc = _doc([_scene("s1", 0.0, 7.5), _scene("s2", 7.5, 30.0)])
    p.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / "sheet.html"
    r = _run([str(p), "--out", str(out)])
    assert r.returncode == 0
    assert "wrote" in r.stdout
    disk = out.read_text(encoding="utf-8")
    assert disk == _run([str(p)]).stdout  # identical to stdout render
    assert "s1" in disk


# -------------------------------------------------------- L13 --json payload law
def test_pin_l13_json_payload_only(tmp_path):
    p = tmp_path / "good.json"
    doc = _doc([_scene("s1", 0.0, 7.5), _scene("s2", 7.5, 30.0)])
    p.write_text(json.dumps(doc), encoding="utf-8")
    r = _run([str(p), "--json"])
    assert r.returncode == 0
    assert "<!DOCTYPE" not in r.stdout
    payload = json.loads(r.stdout)
    assert payload["schema"] == MOD.SCHEMA
    assert payload["scenes"] == 2
    assert payload["total_s"] == 30.0
    assert payload["bytes"] > 0
    # --json + --out: payload on stdout, receipt suppressed
    out = tmp_path / "sheet.html"
    r2 = _run([str(p), "--json", "--out", str(out)])
    assert r2.returncode == 0
    assert json.loads(r2.stdout)["scenes"] == 2
    assert out.exists()


# ------------------------------------------------------ L14 --title override
def test_pin_l14_title_override():
    doc = _doc([_scene("s1", 0.0, 5.0)])
    out = MOD.render_html(doc, title_override="Reel v2")
    assert "<h1>Reel v2</h1>" in out
    assert "30s Demo Reel" not in out


# ----------------------------------------------------------- L15 print CSS law
def test_pin_l15_print_and_dark_palette():
    out = _render(_doc([_scene("s1", 0.0, 5.0)]))
    assert "@media print" in out
    assert "print-color-adjust: exact" in out
    assert "#0d1117" in out
    assert "#e6edf3" in out
    assert "no external CDN" in out


# ------------------------------------------------- L16 example + dogfood drift
def test_pin_l16_example_schema_and_dogfood_drift():
    doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert doc["scenes"]
    rendered = _render(doc)
    assert DOGFOOD.exists(), "dogfood runs/storyboard-html/storyboard.html"
    assert DOGFOOD.read_text(encoding="utf-8") == rendered
    # committed example re-renders byte-identically via the CLI too
    r = _run([str(EXAMPLE)])
    assert r.returncode == 0
    assert r.stdout == rendered


# ------------------------------------------------- L17 optional on_screen/note
def test_pin_l17_optional_fields_render_and_validate():
    doc = _doc([_scene("s1", 0.0, 5.0, on_screen="ON-SCREEN TEXT",
                       note="camera note")])
    out = _render(doc)
    assert "ON-SCREEN TEXT" in out
    assert "camera note" in out
    bad = _doc([_scene("s1", 0.0, 5.0, on_screen=5)])
    with pytest.raises(MOD.ShapeError):
        MOD.validate(bad)
