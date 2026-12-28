#!/usr/bin/env python3
"""test_check_chart_axis_labels.py — W318 pins for the axis-label audit.

5 stdlib pytest pins, tmp_path fixtures only, no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "tools", "check_chart_axis_labels.py")


def _load():
    spec = importlib.util.spec_from_file_location("ccal", TOOL)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ccal = _load()


def _svg(*texts):
    return "<svg>" + "".join(texts) + "</svg>"


def _t(x, y, label, fs=10, anchor="start", angle=None):
    tr = f' transform="rotate({angle} {x} {y})"' if angle is not None else ""
    return (f'<text style="font-size: {fs}px; text-anchor: {anchor}" '
            f'x="{x}" y="{y}"{tr}>{label}</text>')


def _audit(tmp_path, body, name="c.svg", **kw):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return ccal.audit([str(p)], **kw)


def _laws(env):
    return sorted(x["law"] for x in env["findings"])


def test_tick_parsing_and_box_extent():
    assert ccal.parse_tick("12.5ms") == (12.5, "ms")
    assert ccal.parse_tick("1,024") == (1024.0, "")
    assert ccal.parse_tick("Node-A") == (None, "")
    assert ccal.parse_tick("-3 %") == (-3.0, "%")
    t = {"x": 100.0, "y": 50.0, "fs": 10.0, "anchor": "start",
         "angle": 0.0, "text": "abcde"}
    assert ccal._extent(t, True) == (100.0, 130.0)          # 0.6*10*5
    t["anchor"] = "middle"
    assert ccal._extent(t, True) == (85.0, 115.0)
    t["anchor"] = "end"
    assert ccal._extent(t, True) == (70.0, 100.0)
    t["angle"] = -45.0
    lo, hi = ccal._extent(t, True)                    # 30*cos45+10*sin45
    assert abs((hi - lo) - 28.28) < 0.01 and abs(hi - 100.0) < 1e-9


def test_t1_overlap_and_tolerance(tmp_path):
    body = _svg(_t(100, 340, "Node-Alpha"), _t(120, 340, "Node-Beta"))
    env = _audit(tmp_path, body)
    assert _laws(env) == ["T1_tick_overlap"]
    env2 = _audit(tmp_path, body, tol=100.0)
    assert _laws(env2) == []
    far = _audit(tmp_path, _svg(_t(100, 340, "Node-Alpha"),
                                _t(400, 340, "Node-Beta")))
    assert _laws(far) == []


def test_m1_monotonic_both_directions(tmp_path):
    up = _audit(tmp_path, _svg(_t(38, 300, "0", anchor="end"),
                               _t(38, 260, "20", anchor="end"),
                               _t(38, 220, "40", anchor="end")))
    assert _laws(up) == []          # ascending in positional (y) order
    dup = _audit(tmp_path, _svg(_t(38, 300, "0", anchor="end"),
                                _t(38, 260, "0", anchor="end")))
    assert _laws(dup) == ["M1_non_monotonic_scale"]
    cats = _audit(tmp_path, _svg(_t(38, 300, "A", anchor="end"),
                                 _t(38, 260, "B", anchor="end")))
    assert _laws(cats) == []        # category axis: M1 exempt


def test_u1_units_and_json_spec(tmp_path):
    mixed = _audit(tmp_path, _svg(_t(38, 300, "10ms", anchor="end"),
                                  _t(38, 260, "2 s", anchor="end")))
    assert _laws(mixed) == ["U1_mixed_unit_suffix"]
    single = _audit(tmp_path, _svg(_t(38, 300, "10ms", anchor="end"),
                                   _t(38, 260, "20ms", anchor="end")))
    assert _laws(single) == []
    spec = {"axes": [{"name": "x", "ticks": [
        {"pos": 0, "label": "0"}, {"pos": 40, "label": "40"},
        {"pos": 4, "label": "9"}]}]}
    p = tmp_path / "spec.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    env = ccal.audit([str(p)])
    # sorted by pos -> 0,4,40: boxes (0,6) and (4,10) overlap by 2px
    assert _laws(env) == ["T1_tick_overlap"]


def test_cli_exit_contract_and_example_census(tmp_path):
    bad = tmp_path / "bad.svg"
    bad.write_text(_svg(_t(100, 340, "Node-Alpha"),
                        _t(120, 340, "Node-Beta")), encoding="utf-8")
    clean = tmp_path / "ok.svg"
    clean.write_text(_svg(_t(100, 340, "A"), _t(400, 340, "B")),
                     encoding="utf-8")
    assert ccal.main([str(clean), "--quiet"]) == 0
    assert ccal.main([str(bad), "--quiet"]) == 2
    out = tmp_path / "r.md"
    assert ccal.main([str(bad), "--json", "--out", str(out)]) == 2
    env = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert env["schema"] == ccal.SCHEMA and env["counts"]["findings"] == 1
    assert ccal.main([str(tmp_path / "nope.svg")]) == 1
    assert ccal.main(["--root", str(tmp_path), "--quiet"]) == 2
    ex = os.path.join(HERE, "tools", "check_chart_axis_labels_example.svg")
    env = ccal.audit([ex])
    assert _laws(env) == ["M1_non_monotonic_scale", "T1_tick_overlap",
                          "U1_mixed_unit_suffix"]
