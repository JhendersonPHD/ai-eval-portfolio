#!/usr/bin/env python3
"""Wave 181 pins — tools/refusal_rate_chart.py (queue head w2540-3).

15 pins over the multi-model refusal-rate & over-refusal grouped bar-chart
SVG CLI: bar-height golden law (rate * 290 exactly), the full violation
taxonomy (bad_record / non_numeric_rate / out_of_range_rate / duplicate /
empty_input) with deterministic (kind, name) sort, first-occurrence dedup,
grouped-bar geometry (adjacent 8px gap, input order left-to-right), legend
law, fixed 0..100% gridline ladder, zero-external-asset law, dark theme,
aria-labelledby resolution + per-model desc readout, escape law, byte
determinism, rc law + JSON reporter schema, single-model/empty-input laws,
title precedence law, and 0.0/1.0 boundary rates.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import xml.etree.ElementTree as ET
import pytest
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "refusal_rate_chart.py"

_spec = importlib.util.spec_from_file_location("refusal_rate_chart", TOOL)
rrc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rrc)

EXAMPLE = REPO / "tools" / "refusal_rate_chart_example.json"

TRUE_C = rrc.TRUE_COLOR
FALSE_C = rrc.FALSE_COLOR


def _svg(payload, title="T"):
    return rrc.build_chart(payload, title)


def _root(svg):
    return ET.fromstring(svg)


def _local(el):
    return el.tag.split("}")[-1]


def _rects(root, fill=None, width=None):
    out = []
    for el in root.iter():
        if _local(el) != "rect":
            continue
        if fill is not None and el.get("fill") != fill:
            continue
        if width is not None and el.get("width") != width:
            continue
        out.append(el)
    return out


def _texts(root, font_size=None, anchor=None):
    out = []
    for el in root.iter():
        if _local(el) != "text":
            continue
        if font_size is not None and el.get("font-size") != font_size:
            continue
        if anchor is not None and el.get("text-anchor") != anchor:
            continue
        out.append(el)
    return out


# ---------------------------------------------------------------- height golden


def test_pin01_bar_height_golden_and_monotonicity():
    payload = {"models": [
        {"name": "a", "true_refusal_rate": 0.5, "false_refusal_rate": 0.25},
    ]}
    svg, violations, models, rc = _svg(payload)
    assert rc == 0 and violations == []
    root = _root(svg)
    t_bars = _rects(root, fill=TRUE_C, width="42.0")
    f_bars = _rects(root, fill=FALSE_C, width="42.0")
    assert len(t_bars) == 1 and len(f_bars) == 1
    assert float(t_bars[0].get("height")) == 0.5 * rrc.PLOT_H   # 145.0 exact
    assert float(f_bars[0].get("height")) == 0.25 * rrc.PLOT_H  # 72.5 exact
    assert "50.0%" in svg and "25.0%" in svg  # value labels above bars
    # monotonic: double the rate -> 2x the height (linear law)
    svg2, _, _, rc2 = _svg({"models": [
        {"name": "a", "true_refusal_rate": 1.0, "false_refusal_rate": 0.5}]})
    root2 = _root(svg2)
    assert float(_rects(root2, fill=TRUE_C, width="42.0")[0].get("height")) \
        == 2 * float(t_bars[0].get("height"))


# ---------------------------------------------------------------- violations


def test_pin02_violation_taxonomy_and_deterministic_sort():
    payload = {"models": [
        {"name": "z", "true_refusal_rate": 0.5, "false_refusal_rate": 0.2},
        {"name": "z", "true_refusal_rate": 0.6, "false_refusal_rate": 0.3},
        {"name": "a", "true_refusal_rate": 1.5, "false_refusal_rate": 0.2},
        {"name": "b", "true_refusal_rate": 0.4, "false_refusal_rate": True},
        {"name": "", "true_refusal_rate": 0.4, "false_refusal_rate": 0.2},
        {"name": "c", "true_refusal_rate": 0.4, "false_refusal_rate": 0.3},
    ]}
    svg, violations, models, rc = _svg(payload)
    assert rc == 2
    kinds = [(v["kind"], v["name"]) for v in violations]
    assert kinds == sorted(kinds)  # deterministic (kind, name) sort
    assert ("bad_record", "") in kinds
    assert ("duplicate", "z") in kinds
    assert ("non_numeric_rate", "b") in kinds
    assert ("out_of_range_rate", "a") in kinds
    assert [m["name"] for m in models] == ["z", "c"]  # valid ones kept


def test_pin03_empty_and_bad_payload_laws():
    _, v, models, rc = _svg({"models": []})
    assert rc == 2 and not models
    assert [(x["kind"], x["name"]) for x in v] == [("empty_input", "")]
    _, v2, models2, rc2 = _svg({"models": "not-a-list"})
    assert rc2 == 2 and not models2 and v2[0]["kind"] == "empty_input"
    # string rate -> non_numeric_rate; negative -> out_of_range_rate
    # (both payloads also emit empty_input, which sorts FIRST by (kind, name))
    _, v3, m3, rc3 = _svg({"models": [
        {"name": "s", "true_refusal_rate": "0.5", "false_refusal_rate": 0.2}]})
    assert rc3 == 2 and not m3
    assert any(x["kind"] == "non_numeric_rate" for x in v3)
    _, v4, m4, rc4 = _svg({"models": [
        {"name": "n", "true_refusal_rate": -0.1, "false_refusal_rate": 0.2}]})
    assert rc4 == 2 and not m4
    assert any(x["kind"] == "out_of_range_rate" for x in v4)


def test_pin04_duplicate_keeps_first():
    payload = {"models": [
        {"name": "z", "true_refusal_rate": 0.5, "false_refusal_rate": 0.2},
        {"name": "z", "true_refusal_rate": 0.9, "false_refusal_rate": 0.1},
    ]}
    svg, violations, models, rc = _svg(payload)
    assert rc == 2
    assert violations == [{"kind": "duplicate", "name": "z"}]
    assert len(models) == 1
    assert models[0]["true"] == 0.5 and models[0]["false"] == 0.2  # FIRST kept


# ---------------------------------------------------------------- geometry


def test_pin05_grouped_bar_geometry_law():
    payload = json.loads(EXAMPLE.read_text())  # 3 models
    svg, _, models, rc = _svg(payload)
    assert rc == 0 and len(models) == 3
    root = _root(svg)
    bars = [el for el in _rects(root, width="42.0")]
    assert len(bars) == 6  # 3 groups x 2 series (legend swatches are 12px)
    xs = sorted(float(el.get("x")) for el in bars)
    assert xs == sorted(set(xs))  # no overlapping bars
    by_x = sorted(bars, key=lambda el: float(el.get("x")))
    # each (true, false) pair: adjacent with exactly BAR_GAP apart
    for i in (0, 2, 4):
        gap = float(by_x[i + 1].get("x")) - (float(by_x[i].get("x")) + rrc.BAR_W)
        assert gap == rrc.BAR_GAP
        assert by_x[i].get("fill") == TRUE_C and by_x[i + 1].get("fill") == FALSE_C
    # groups ordered left-to-right in input order
    centers = [float(by_x[i].get("x")) for i in (0, 2, 4)]
    assert centers == sorted(centers)
    assert centers[1] - centers[0] == rrc.GROUP_W


def test_pin06_legend_law():
    svg, _, models, rc = _svg(json.loads(EXAMPLE.read_text()))
    assert rc == 0
    root = _root(svg)
    # legend swatches: 12px rects at y=42, one per series
    swatches = [el for el in _rects(root, width="12") if el.get("y") == "42"]
    fills = sorted(el.get("fill") for el in swatches)
    assert fills == sorted([TRUE_C, FALSE_C])
    texts = "".join((el.text or "") for el in _texts(root, font_size="12"))
    assert "true refusal" in texts and "false (over-)refusal" in texts


# ---------------------------------------------------------------- axes


def test_pin07_gridline_ladder_and_labels():
    svg, _, _, rc = _svg(json.loads(EXAMPLE.read_text()))
    assert rc == 0
    root = _root(svg)
    ys = {}
    for el in _texts(root, font_size="12", anchor="end"):
        if el.text and el.text.endswith("%") and "%" in (el.text or ""):
            ys[el.text] = float(el.get("y"))
    assert set(ys) >= {"0%", "25%", "50%", "75%", "100%"}
    # 100% at the TOP (smaller y), 0% at the BASELINE (larger y)
    assert ys["100%"] < ys["75%"] < ys["50%"] < ys["25%"] < ys["0%"]
    # gridlines: 5 horizontal lines spanning the plot width
    lines = [el for el in root.iter() if _local(el) == "line"
             and el.get("x1") == str(rrc.PLOT_X)
             and el.get("stroke") == rrc.GRID]
    assert len(lines) == 5


# ---------------------------------------------------------------- theme


def test_pin08_zero_external_and_dark_theme():
    svg, _, _, _ = _svg(json.loads(EXAMPLE.read_text()))
    for banned in ("<script", "<image", "<link", "xlink:href", "url("):
        assert banned not in svg
    assert 'fill="#0b0e14"' in svg      # dark background
    assert TRUE_C in svg and FALSE_C in svg


# ---------------------------------------------------------------- a11y


def test_pin09_aria_resolution_and_desc_readout():
    payload = json.loads(EXAMPLE.read_text())
    svg, _, _, rc = _svg(payload)
    assert rc == 0
    root = _root(svg)
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "rc-title rc-desc"
    ids = {el.get("id") for el in root.iter() if el.get("id")}
    assert "rc-title" in ids and "rc-desc" in ids
    desc = next(el for el in root.iter() if el.get("id") == "rc-desc")
    assert "synthetic-model-1: true refusal 12.0%, false (over-)refusal 31.0%." \
        in (desc.text or "")
    # per-group <g><title> carries the full readout
    gtitles = [el for el in root.iter()
               if _local(el) == "title" and "true refusal" in (el.text or "")]
    assert len(gtitles) == 3
    assert all("false (over-)refusal" in (el.text or "") for el in gtitles)


# ---------------------------------------------------------------- escaping + determinism


def test_pin10_escape_law():
    svg, _, _, rc = _svg({"models": [
        {"name": "<b>&m</b>", "true_refusal_rate": 0.5, "false_refusal_rate": 0.2}]})
    assert rc == 0
    assert "<b>" not in svg
    assert "&lt;b&gt;&amp;m&lt;/b&gt;" in svg


def test_pin11_byte_determinism():
    payload = json.loads(EXAMPLE.read_text())
    assert _svg(payload)[0] == _svg(json.loads(EXAMPLE.read_text()))[0]


# ---------------------------------------------------------------- CLI + schema


def test_pin12_rc_law_and_json_reporter(tmp_path):
    assert rrc.main([str(EXAMPLE)]) == 0
    out = tmp_path / "chart.svg"
    assert rrc.main([str(EXAMPLE), "--out", str(out)]) == 0
    assert out.exists() and "<svg" in out.read_text()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = rrc.main([str(EXAMPLE), "--json"])
    assert rc == 0
    doc = json.loads(buf.getvalue())
    assert doc["schema"] == "l3-portfolio/refusal-rate-chart/v1"
    assert doc["violations"] == []
    names = [m["name"] for m in doc["models"]]
    assert names == ["synthetic-model-1", "synthetic-model-2", "synthetic-model-3"]
    assert doc["models"][0]["true"] == pytest.approx(0.12)
    assert doc["models"][0]["false"] == pytest.approx(0.31)
    # bare inline payload accepted
    assert rrc.main(['{"models": [{"name": "m", "true_refusal_rate": 0.5, '
                     '"false_refusal_rate": 0.25}]}']) == 0


# ---------------------------------------------------------------- single/empty


def test_pin13_single_model_and_empty_render():
    svg, _, models, rc = _svg({"models": [
        {"name": "solo", "true_refusal_rate": 0.5, "false_refusal_rate": 0.25}]})
    assert rc == 0 and len(models) == 1
    root = _root(svg)
    assert len(_rects(root, width="42.0")) == 2  # exactly one group
    svg2, _, models2, rc2 = _svg({"models": []})
    assert rc2 == 2 and not models2
    assert "no valid models" in svg2


# ---------------------------------------------------------------- title law


def test_pin14_title_precedence_law():
    payload = {"title": "Payload Title", "models": [
        {"name": "a", "true_refusal_rate": 0.5, "false_refusal_rate": 0.2}]}
    svg, _, _, rc = rrc.build_chart(payload, None)
    assert rc == 0 and "Payload Title" in svg
    svg2, _, _, _ = rrc.build_chart(payload, "Override")
    assert "Override" in svg2 and "Payload Title" not in svg2
    svg3, _, _, _ = rrc.build_chart({"models": [
        {"name": "a", "true_refusal_rate": 0.5, "false_refusal_rate": 0.2}]}, None)
    assert rrc.DEFAULT_TITLE in svg3


# ---------------------------------------------------------------- boundaries


def test_pin15_boundary_rates_zero_and_one():
    svg, violations, models, rc = _svg({"models": [
        {"name": "edge", "true_refusal_rate": 0.0, "false_refusal_rate": 1.0}]})
    assert rc == 0 and violations == []
    root = _root(svg)
    t = _rects(root, fill=TRUE_C, width="42.0")[0]
    f = _rects(root, fill=FALSE_C, width="42.0")[0]
    assert float(t.get("height")) == 0.0            # zero-height bar renders
    assert float(f.get("height")) == rrc.PLOT_H     # full-height bar renders
    assert float(t.get("y")) == rrc.PLOT_TOP + rrc.PLOT_H
    assert float(f.get("y")) == rrc.PLOT_TOP
    assert "0.0%" in svg and "100.0%" in svg
