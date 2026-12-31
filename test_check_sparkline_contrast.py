#!/usr/bin/env python3
"""test_check_sparkline_contrast.py — W316 pins for the sparkline audit.

5 stdlib pytest pins, tmp_path fixtures only, no network, no clock. Cover
the WCAG ratio math, S1/S2/S3 laws, background resolution, A1/A2
advisories, CLI exit contract, and the example fixture census.
"""
from __future__ import annotations

import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "tools", "check_sparkline_contrast.py")


def _load():
    spec = importlib.util.spec_from_file_location("csc", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


csc = _load()


def _audit(tmp_path, html, name="s.html", **kw):
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return csc.audit([str(p)], **kw)


def _laws(env):
    return sorted(x["law"] for x in env["findings"] + env["advisories"])


def test_ratio_math_and_color_parsing(tmp_path):
    assert abs(csc.contrast_ratio((0, 0, 0), (255, 255, 255)) - 21.0) < 0.01
    assert abs(csc.contrast_ratio((255, 255, 255), (255, 255, 255)) - 1.0) < 1e-9
    assert csc.parse_color("#f00") == (255, 0, 0)
    assert csc.parse_color("#3366cc") == (0x33, 0x66, 0xcc)
    assert csc.parse_color("rgb(51, 102, 204)") == (51, 102, 204)
    assert csc.parse_color("red") == (255, 0, 0)
    assert csc.parse_color("url(#g)") is None
    assert csc.parse_color("currentColor") is None
    assert csc.parse_color("rgb(999, 0, 0)") is None


def test_s1_stroke_vs_background_and_a2(tmp_path):
    env = _audit(tmp_path, "\n".join([
        '<svg viewBox="0 0 200 60">',
        '<polyline id="pale" points="0,50 100,30" fill="none" stroke="#cccccc"/>',
        '<polyline id="good" points="0,50 100,30" fill="none" stroke="#111111"/>',
        '</svg>',
    ]))
    assert _laws(env) == ["A2_assumed_background", "S1_stroke_below_3"]
    s1 = [f for f in env["findings"] if f["law"] == "S1_stroke_below_3"][0]
    assert s1["line"] == 2  # only the pale stroke; #111111 passes on white


def test_s2_series_pair_and_s3_fill(tmp_path):
    env = _audit(tmp_path, "\n".join([
        '<svg viewBox="0 0 200 60">',
        '<rect x="0" y="0" width="200" height="60" fill="#ffffff"/>',
        '<polyline id="a" points="0,50 100,30" fill="none" stroke="#3366cc"/>',
        '<polyline id="b" points="0,50 100,30" fill="none" stroke="#3366dd"/>',
        '<path id="wash" d="M0,50 L100,20 L200,60 Z" fill="#eeeeee" stroke="none"/>',
        '</svg>',
    ]))
    assert _laws(env) == ["S2_series_pair_below_3", "S3_fill_below_3"]
    assert env["counts"]["advisories"] == 0  # backdrop rect found, no A2


def test_background_resolution_and_min_ratio(tmp_path):
    html = "\n".join([
        '<svg viewBox="0 0 200 60" style="background-color: #000000">',
        '<polyline id="dim" points="0,50 100,30" fill="none" stroke="#333333"/>',
        '</svg>',
    ])
    env = _audit(tmp_path, html)
    assert _laws(env) == ["S1_stroke_below_3"]  # #333 on black is ~1.66:1
    env2 = _audit(tmp_path, html, min_ratio=1.5)
    assert env2["findings"] == []  # same pair passes at a looser threshold


def test_cli_exit_contract_and_example_census(tmp_path):
    p = tmp_path / "bad.html"
    p.write_text('<svg viewBox="0 0 200 60"><polyline points="0,50 100,30" '
                 'fill="none" stroke="#dddddd"/></svg>\n', encoding="utf-8")
    clean = tmp_path / "ok.html"
    clean.write_text('<svg viewBox="0 0 200 60"><rect x="0" y="0" '
                     'width="200" height="60" fill="#ffffff"/><polyline '
                     'points="0,50 100,30" fill="none" stroke="#111111"/>'
                     '</svg>\n', encoding="utf-8")
    assert csc.main([str(clean), "--quiet"]) == 0
    assert csc.main([str(p), "--quiet"]) == 2
    out = tmp_path / "r.md"
    assert csc.main([str(p), "--json", "--out", str(out)]) == 2
    env = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert env["schema"] == csc.SCHEMA and env["counts"]["svgs"] == 1
    assert csc.main([str(tmp_path / "nope.html")]) == 1
    ex = os.path.join(HERE, "tools", "check_sparkline_contrast_example.html")
    env = csc.audit([ex])
    assert _laws(env) == ["A1_unresolvable_paint", "A2_assumed_background",
                          "S1_stroke_below_3", "S2_series_pair_below_3",
                          "S3_fill_below_3"]
    assert env["counts"]["svgs"] == 2
