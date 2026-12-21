#!/usr/bin/env python3
"""Wave 180 pins — tools/latency_boxplot_svg.py (queue head w2540-2).

15 pins over the latency-percentiles box-plot SVG CLI: linear-interpolation
percentile golden values, precomputed-percentile acceptance + monotonicity
law, the full violation taxonomy (bad_series / non_numeric_sample /
empty_samples / unsorted_percentiles / empty_input) with deterministic
sort, nice-tick law, SVG well-formedness + aria-labelledby resolution,
box/median/whisker geometry monotonicity, zero-external-asset law, dark
theme, median accent + outlier circle laws, escape law, byte
determinism, rc law + JSON reporter schema, --out write + bare-list input,
and axis/title a11y content.
"""
from __future__ import annotations

import importlib.util
import json
import xml.etree.ElementTree as ET
import pytest
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "latency_boxplot_svg.py"

_spec = importlib.util.spec_from_file_location("latency_boxplot_svg", TOOL)
lbs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lbs)

EXAMPLE = REPO / "tools" / "latency_boxplot_example.json"


def _svg(payload):
    svg, violations, valid, rc = lbs.build_svg(payload, "T")
    return svg, violations, valid, rc


def _root(svg):
    return ET.fromstring(svg)


def _local(el):
    return el.tag.split("}")[-1]


# ---------------------------------------------------------------- percentile laws


def test_pin01_linear_interpolation_golden_values():
    vals = [10.0, 20.0, 30.0, 40.0]
    assert lbs.percentile_linear(vals, 10) == pytest.approx(13.0)
    assert lbs.percentile_linear(vals, 25) == pytest.approx(17.5)
    assert lbs.percentile_linear(vals, 50) == pytest.approx(25.0)
    assert lbs.percentile_linear(vals, 75) == pytest.approx(32.5)
    assert lbs.percentile_linear(vals, 90) == pytest.approx(37.0)
    assert lbs.percentile_linear([], 50) is None
    assert lbs.percentile_linear([7.0], 90) == 7.0  # n=1 law


def test_pin02_precomputed_percentiles_and_monotonicity_law():
    good = {"name": "a", "p10": 10, "p25": 20, "p50": 30, "p75": 40, "p90": 50}
    svg, violations, valid, rc = _svg([good])
    assert rc == 0 and violations == [] and len(valid) == 1
    assert valid[0]["percentiles"][50] == 30.0
    bad = {"name": "b", "p10": 30, "p25": 20, "p50": 25, "p75": 40, "p90": 50}
    _, v2, valid2, rc2 = _svg([bad])
    assert rc2 == 2 and not valid2
    assert any(v["kind"] == "unsorted_percentiles" for v in v2)
    neg = {"name": "c", "p10": -1, "p25": 2, "p50": 3, "p75": 4, "p90": 5}
    _, v3, _, rc3 = _svg([neg])
    assert rc3 == 2 and any(v["kind"] == "unsorted_percentiles" for v in v3)


# ---------------------------------------------------------------- violations


def test_pin03_violation_taxonomy_and_deterministic_sort():
    payload = {"series": [
        "not-a-dict",                                        # bad_series
        {"samples": [1, 2]},                                 # bad_series (no name)
        {"name": "ok", "samples": [1, 2, 3]},                # valid
        {"name": "s2", "samples": ["x", True, 5]},           # non_numeric x2
        {"name": "s3", "samples": []},                       # empty_samples
    ]}
    svg, violations, valid, rc = _svg(payload)
    assert rc == 2 and len(valid) == 2  # "ok" and "s2" (n=1) stay valid
    kinds = [v["kind"] for v in violations]
    assert kinds == sorted(kinds)  # deterministic sort
    assert kinds.count("bad_series") == 2
    assert kinds.count("non_numeric_sample") == 2  # str + bool rejected
    assert "empty_samples" in kinds
    assert "<svg" in svg  # violations do not suppress rendering


def test_pin04_empty_input():
    _, violations, valid, rc = _svg([])
    assert rc == 2 and valid == [] and violations[0]["kind"] == "empty_input"
    _, v2, _, rc2 = _svg({"series": "nope"})
    assert rc2 == 2 and v2[0]["kind"] == "bad_series"


# ---------------------------------------------------------------- ticks


def test_pin05_nice_tick_law():
    assert lbs.nice_step(16.67) == 20.0
    assert lbs.nice_step(0.7) == 1.0
    assert lbs.nice_step(0.0) == 1.0
    step, ticks = lbs.make_ticks(100.0)
    assert step in (10.0, 20.0, 25.0, 50.0)
    assert ticks[0] == 0.0 and ticks[-1] >= 100.0
    assert 4 <= len(ticks) <= 10
    assert ticks == sorted(ticks)
    assert (step, ticks) == lbs.make_ticks(100.0)  # deterministic
    assert step == lbs.nice_step(100.0 / 6.0)  # step law


# ---------------------------------------------------------------- SVG structure + a11y


def test_pin06_wellformed_and_aria_labelledby_resolves():
    svg, violations, valid, rc = _svg(json.loads(EXAMPLE.read_text()))
    assert rc == 0
    root = _root(svg)
    assert _local(root) == "svg"
    assert root.get("role") == "img"
    ids = root.get("aria-labelledby").split()
    found = {el.get("id"): _local(el) for el in root.iter() if el.get("id")}
    assert ids and all(i in found for i in ids)
    assert set(found[i] for i in ids) == {"title", "desc"}


def test_pin07_geometry_monotonicity_box_median_whisker():
    svg, _, _, rc = _svg(json.loads(EXAMPLE.read_text()))
    root = _root(svg)
    groups = [g for g in root.iter()
              if _local(g) == "g" and g.get("class") == "series"]
    assert len(groups) == 3
    for g in groups:
        box = next(el for el in g if _local(el) == "rect"
                   and el.get("class") == "box")
        med = next(el for el in g if _local(el) == "line"
                   and el.get("class") == "median")
        horiz = [el for el in g if _local(el) == "line"
                 and el.get("x1") != el.get("x2")]
        bx, bw = float(box.get("x")), float(box.get("width"))
        mx = float(med.get("x1"))
        assert bx <= mx <= bx + bw + 0.01          # median inside box
        assert len(horiz) == 1                      # the p10..p90 whisker
        wx1, wx2 = float(horiz[0].get("x1")), float(horiz[0].get("x2"))
        assert wx1 <= bx + 0.01 and wx2 >= bx + bw - 0.01  # whisker spans box


def test_pin08_zero_external_and_dark_theme():
    svg, _, _, _ = _svg(json.loads(EXAMPLE.read_text()))
    for banned in ("<script", "<image", "<link", "xlink:href", "url("):
        assert banned not in svg
    assert 'fill="#0b0e14"' in svg  # dark background rect
    assert 'stroke="#ffd166"' in svg  # median accent present


def test_pin09_outlier_circle_law():
    payload = {"series": [
        {"name": "clean", "samples": [5] * 10},
        {"name": "spiky", "samples": [1] * 10 + [100]},
    ]}
    svg, _, valid, rc = _svg(payload)
    assert rc == 0
    assert valid[0]["outliers"] == []
    assert valid[1]["outliers"] == [100.0]
    assert svg.count('class="outlier"') == 1
    assert svg.count('fill="#ff6b6b"') == 1


# ---------------------------------------------------------------- escaping + determinism


def test_pin10_escape_law():
    svg, _, _, rc = _svg([{"name": "<b>&x</b>", "samples": [1, 2, 3]}])
    assert rc == 0
    assert "<b>" not in svg
    assert "&lt;b&gt;&amp;x&lt;/b&gt;" in svg


def test_pin11_byte_determinism():
    payload = json.loads(EXAMPLE.read_text())
    assert _svg(payload)[0] == _svg(json.loads(EXAMPLE.read_text()))[0]


# ---------------------------------------------------------------- CLI + schema + output


def test_pin12_rc_law_and_json_reporter(tmp_path):
    assert lbs.main([str(EXAMPLE)]) == 0
    assert lbs.main([str(REPO / "tools" / "no_such.json")]) == 1
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"series": [{"name": "a", "samples": []}]}),
                   encoding="utf-8")
    assert lbs.main([str(bad)]) == 2
    _, violations, valid, _ = _svg(json.loads(EXAMPLE.read_text()))
    doc = json.loads(lbs.series_json(valid, violations, "T"))
    assert doc["schema"] == lbs.SCHEMA_ID == "l3-portfolio/latency-boxplot/v1"
    assert len(doc["series"]) == 3
    assert doc["series"][0]["percentiles"]["p50"] > 0
    assert doc["series"][0]["outliers"] == [121.0, 123.0, 125.0, 147.0, 148.0, 420.0]


def test_pin13_out_file_and_bare_list_input(tmp_path):
    out = tmp_path / "box.svg"
    assert lbs.main([str(EXAMPLE), "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith("<svg") and text.rstrip().endswith("</svg>")
    bare = json.loads(EXAMPLE.read_text())["series"]  # top-level list
    svg, violations, valid, rc = _svg(bare)
    assert rc == 0 and len(valid) == 3 and "<svg" in svg


def test_pin14_axis_and_per_series_titles():
    svg, _, _, rc = _svg(json.loads(EXAMPLE.read_text()))
    assert rc == 0
    assert "latency (ms)" in svg
    root = _root(svg)
    titles = [el for el in root.iter() if _local(el) == "title"]
    # root <title> + one per series <g>
    assert len(titles) == 4
    body = [t for t in titles if t.get("id") != "lb-title"]
    assert all("p50=" in (t.text or "") for t in body)
    # tick labels ascending along x
    ticks = [float(el.text) for el in root.iter()
             if _local(el) == "text" and el.get("font-size") == "12"]
    xs = [float(el.get("x")) for el in root.iter()
          if _local(el) == "text" and el.get("font-size") == "12"]
    assert ticks == sorted(ticks) and xs == sorted(xs)


def test_pin15_title_laws_and_precomputed_no_outliers():
    payload = {"title": "Payload Title", "series": [
        {"name": "a", "p10": 1, "p25": 2, "p50": 3, "p75": 4, "p90": 5}]}
    svg, violations, valid, rc = lbs.build_svg(payload, None)
    assert rc == 0 and violations == []
    assert "Payload Title" in svg          # payload title wins when no override
    assert valid[0]["outliers"] == []      # precomputed mode carries no raw samples
    svg2, _, _, rc2 = lbs.build_svg(payload, "Override")
    assert rc2 == 0
    assert "Override" in svg2 and "Payload Title" not in svg2