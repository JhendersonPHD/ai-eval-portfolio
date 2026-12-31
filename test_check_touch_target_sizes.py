#!/usr/bin/env python3
"""test_check_touch_target_sizes.py — W314 pins for the touch-target audit.

5 stdlib pytest pins, tmp_path fixtures only, no network, no clock. Cover
T1/T2 laws, exemptions, flat-rect form, CLI exit contract, and the example.
"""
from __future__ import annotations

import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "tools", "check_touch_target_sizes.py")


def _load():
    spec = importlib.util.spec_from_file_location("ctts", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ctts = _load()


def _el(sel, x, y, w, h, styles=None, **kw):
    d = {"selector": sel, "rect": {"x": x, "y": y, "width": w, "height": h}}
    if styles:
        d["styles"] = styles
    d.update(kw)
    return d


def test_t1_undersize_boundary_and_t2_gap(tmp_path):
    env = ctts.audit({"elements": [
        _el("button#ok", 0, 0, 44, 44),          # == min passes
        _el("button#small", 200, 0, 43.9, 44),   # < 44 fails
        _el("a#near", 256, 0, 44, 44),         # gap 12.1 < 24 from #small
        _el("a#far", 600, 0, 44, 44),            # gap 256 passes
    ]})
    t1 = [f for f in env["findings"] if f["law"] == "T1_undersized_target"]
    t2 = [f for f in env["findings"] if f["law"] == "T2_tight_neighbor_gap"]
    assert [f["selector"] for f in t1] == ["button#small"]
    assert len(t2) == 1 and "a#near" in t2[0]["selector"]


def test_gap_overlap_and_diagonal(tmp_path):
    env = ctts.audit([_el("button#a", 0, 0, 44, 44),
                      _el("button#b", 20, 20, 44, 44),   # overlap -> -1
                      _el("button#c", 200, 200, 44, 44),
                      _el("button#d", 280, 280, 44, 44)])  # diag gap 50.9 ok
    t2 = [f for f in env["findings"] if f["law"] == "T2_tight_neighbor_gap"]
    assert len(t2) == 1 and "overlap" in t2[0]["detail"]
    # diagonal 16px/16px -> hypot 22.6 < 24 fires
    env2 = ctts.audit([_el("button#a", 0, 0, 44, 44),
                       _el("button#b", 60, 60, 44, 44)])
    assert len([f for f in env2["findings"]
                if f["law"] == "T2_tight_neighbor_gap"]) == 1


def test_exemptions_interactive_detection_and_flat_rect(tmp_path):
    env = ctts.audit({"elements": [
        {"selector": "div.card", "x": 0, "y": 0, "width": 10, "height": 10},
        _el("button#hidden", 0, 0, 10, 10, {"display": "none"}),
        _el("a#ghost", 0, 0, 10, 10, {"pointer-events": "none"}),
        _el("span#custom", 0, 0, 10, 10, interactive=True),
        _el("div[tabindex=0]", 0, 0, 10, 10),
    ]})
    assert env["counts"]["targets"] == 2  # custom + tabindex only
    assert len(env["advisories"]) == 2
    assert all(a["law"] == "A1_exempt_non_hit" for a in env["advisories"])


def test_cli_exit_contract_and_thresholds(tmp_path):
    p = tmp_path / "snap.json"
    p.write_text(json.dumps({"elements": [_el("button#x", 0, 0, 30, 30)]}),
                 encoding="utf-8")
    assert ctts.main([str(p), "--quiet"]) == 2
    assert ctts.main([str(p), "--quiet", "--min-size", "24"]) == 0
    out = tmp_path / "r.md"
    assert ctts.main([str(p), "--json", "--out", str(out)]) == 2
    env = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert env["schema"] == ctts.SCHEMA and env["counts"]["findings"] == 1
    assert ctts.main([str(tmp_path / "nope.json")]) == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    assert ctts.main([str(bad)]) == 1


def test_example_fixture_ships_both_laws():
    ex = os.path.join(HERE, "tools", "touch_target_sizes_example.json")
    env = ctts.audit(json.load(open(ex, encoding="utf-8")))
    laws = sorted(f["law"] for f in env["findings"])
    assert laws == ["T1_undersized_target", "T1_undersized_target",
                    "T2_tight_neighbor_gap"]
    assert "T2_tight_neighbor_gap" in ctts.render_md(env, "example")
