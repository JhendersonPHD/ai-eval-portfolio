#!/usr/bin/env python3
"""test_check_srcset_parity.py — W315 pins for the srcset parity audit.

5 stdlib pytest pins, tmp_path fixtures only, no network, no clock. Cover
P1-P4 laws, A1 advisory, descriptor grammar edges, CLI exit contract, and
the example fixture census.
"""
from __future__ import annotations

import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "tools", "check_srcset_parity.py")


def _load():
    spec = importlib.util.spec_from_file_location("csp", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


csp = _load()


def _audit(tmp_path, html, name="s.html"):
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return csp.audit([str(p)])


def _laws(env):
    return sorted(x["law"] for x in env["findings"] + env["advisories"])


def test_p1_parity_and_p2_dimensions(tmp_path):
    env = _audit(tmp_path, "\n".join([
        '<img src="hero-1200.jpg" srcset="hero-400.jpg 400w, hero-800.jpg 800w" width="1200" height="630">',
        '<img src="ok-400.jpg" srcset="ok-400.jpg 400w, ok-800.jpg 800w" width="400" height="300">',
        '<img src="photo.jpg" alt="no dims">',
        '<img src="pct.jpg" width="100%" height="300">',
    ]))
    assert _laws(env) == ["A1_no_srcset", "A1_no_srcset",
                          "P1_src_not_in_srcset", "P2_missing_dimensions",
                          "P2_missing_dimensions"]
    p1 = [f for f in env["findings"] if f["law"] == "P1_src_not_in_srcset"][0]
    assert p1["line"] == 1  # only the parity break; ok-400 matches literally


def test_p3_descriptor_grammar_and_mixing(tmp_path):
    env = _audit(tmp_path, "\n".join([
        '<img src="a.jpg" srcset="a-400.jpg 400w, a-800.jpg 0w, a-1600.jpg 1.5w, a-2000.jpg -3w" width="400" height="300">',
        '<img src="b.jpg" srcset="b-400.jpg 400w, b-800.jpg 2x" width="400" height="300">',
        '<img src="c.jpg" srcset="c.jpg, c-2x.jpg 2x, c-3x.jpg 3.5x" width="400" height="300">',
    ]))
    p3 = [f for f in env["findings"] if f["law"] == "P3_invalid_descriptor"]
    assert len(p3) == 4  # 0w, 1.5w, -3w, and the w/x mix on line 2
    assert all(f["line"] in (1, 2) for f in p3)
    # line 3: bare URL (1x) + valid densities is clean
    assert not [f for f in env["findings"] if f["line"] == 3]


def test_p4_duplicate_width_and_density(tmp_path):
    env = _audit(tmp_path, "\n".join([
        '<img src="d-400.jpg" srcset="d-400.jpg 400w, d-800.jpg 400w" width="400" height="300">',
        '<img src="e.jpg" srcset="e.jpg 1x, e-2x.jpg 2x, e-2b.jpg 2x" width="400" height="300">',
        '<img src="f-400.jpg" srcset="f-400.jpg 400w, f-800.jpg 800w" width="400" height="300">',
    ]))
    p4 = [f for f in env["findings"] if f["law"] == "P4_duplicate_width"]
    assert [f["line"] for f in p4] == [1, 2]


def test_cli_exit_contract_and_root_scan(tmp_path):
    p = tmp_path / "bad.html"
    p.write_text('<img src="x.jpg" alt="no dims">\n', encoding="utf-8")
    clean = tmp_path / "ok.html"
    clean.write_text('<img src="ok.jpg" srcset="ok.jpg 400w" width="400" height="300">\n',
                     encoding="utf-8")
    assert csp.main([str(clean), "--quiet"]) == 0
    assert csp.main([str(p), "--quiet"]) == 2
    out = tmp_path / "r.md"
    assert csp.main([str(p), "--json", "--out", str(out)]) == 2
    env = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert env["schema"] == csp.SCHEMA and env["counts"]["images"] == 1
    assert csp.main([str(tmp_path / "nope.html")]) == 1
    assert csp.main([]) == 1
    assert csp.main(["--root", str(tmp_path), "--quiet"]) == 2  # bad.html wins


def test_example_fixture_census():
    ex = os.path.join(HERE, "tools", "check_srcset_parity_example.html")
    env = csp.audit([ex])
    assert _laws(env) == ["A1_no_srcset", "P1_src_not_in_srcset",
                          "P1_src_not_in_srcset", "P1_src_not_in_srcset",
                          "P1_src_not_in_srcset", "P2_missing_dimensions",
                          "P3_invalid_descriptor", "P3_invalid_descriptor",
                          "P3_invalid_descriptor", "P4_duplicate_width"]
    assert env["counts"]["images"] == 6
    assert "P1_src_not_in_srcset" in csp.render_md(env, "example")
