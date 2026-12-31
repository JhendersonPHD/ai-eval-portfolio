"""Tests for the Benchmark Card Lab: Python parity tool, JS mirror, HTML."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "benchmark_card_lab.py"
HTML = REPO / "site" / "benchmark-card-lab.html"
JS = REPO / "site" / "benchmark-card-lab.js"
CSS = REPO / "site" / "benchmark-card-lab.css"


def _load():
    spec = importlib.util.spec_from_file_location("benchmark_card_lab_mod", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load()

def test_wilson_ci_known_values():
    r = MOD.wilson_ci(42, 50)
    assert r["proportion"] == pytest.approx(0.84)
    assert 0.71 < r["lower"] < 0.72
    assert 0.91 < r["upper"] < 0.92
    assert MOD.wilson_ci(0, 10)["lower"] == 0.0
    assert MOD.wilson_ci(10, 10)["upper"] == 1.0


def test_wilson_ci_validation():
    with pytest.raises(ValueError):
        MOD.wilson_ci(1, 0)
    with pytest.raises(ValueError):
        MOD.wilson_ci(6, 5)
    with pytest.raises(TypeError):
        MOD.wilson_ci(True, 5)
    with pytest.raises(ValueError):
        MOD.wilson_ci(1, 5, z=0)


def test_pass_at_k_known_values():
    assert MOD.pass_at_k(1, 3, 10, 3) == pytest.approx(1 - 35 / 120)  # 0.7083 demo
    assert MOD.pass_at_k(1, 0, 10, 3) == 0.0
    assert MOD.pass_at_k(1, 10, 10, 1) == 1.0
    assert MOD.pass_at_k(1, 8, 10, 3) == 1.0  # k > n - c
    with pytest.raises(ValueError):
        MOD.pass_at_k(1, 3, 10, 11)


def test_command_snippets_match_gate_flags():
    w = MOD.command_snippet("wilson", correct=42, total=50)
    assert "wilson_ci_gate.py --input" in w and '"correct": 42' in w
    p = MOD.command_snippet("pass_at_k", n=10, k=3, successes=3)
    assert "pass_at_k_gate.py --input" in p and "--k 3" in p and "--n " not in p
    with pytest.raises(ValueError):
        MOD.command_snippet("nope")


def test_html_structure_and_air_gap():
    html = HTML.read_text(encoding="utf-8")
    assert html.count("<h1") == 1
    assert 'id="bcl-main"' in html and 'href="#bcl-main"' in html
    for cid in ("bcl-mode", "bcl-correct", "bcl-total", "bcl-successes",
                "bcl-n", "bcl-k", "bcl-result", "bcl-chart", "bcl-snippet", "bcl-copy"):
        assert f'id="{cid}"' in html, cid
    assert "benchmark-card-lab.js" in html and "benchmark-card-lab.css" in html
    assert "https://cdn" not in html and "http://" not in html.replace("https://", "")
    for banned in ("consulting", "retainer", "192.168.", "/home/jonathon", "glassthorn"):
        assert banned not in html.lower(), banned
    assert "498 passed" in html and "14 / 14" in html
    # W459: the hero total is DERIVED from the card JSON footnote, never
    # re-typed — the old verbatim pin of "7,092" is what let the lab go a
    # full two re-stamps (6,901 -> 7,087 -> 7,100) behind the card.
    card = json.loads((REPO / "site" / "recruiter-benchmark-card.json")
                      .read_text(encoding="utf-8"))
    total = f"{card['footnote']['total_collected']:,}"
    assert total in html, total


def test_js_mirror_formulas_and_no_cdn():
    js = JS.read_text(encoding="utf-8")
    assert "z * z / total" in js and "Math.comb" not in js  # comb loop, not Math.comb
    assert "wilson_ci_gate.py" in js and "pass_at_k_gate.py" in js
    assert "http" not in js.replace("http://www.w3.org/2000/svg", "")
    assert CSS.exists() and "bcl-" in CSS.read_text(encoding="utf-8")


GATE = REPO / "scripts" / "check_benchmark_card_lab_stats_w459.py"


def _stamp(total, tests, mb, date):
    return (f'<li><strong>{total}</strong><span>tests collected ({tests} '
            f'+ {mb} matcher-bench, measured {date})</span></li>')


def test_lab_stat_line_matches_card_json_footnote():
    """Real-tree triangle: lab hero == card JSON footnote (W459 law)."""
    spec = importlib.util.spec_from_file_location("w459", GATE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    issues, census = mod.check(REPO)
    assert not issues, issues
    assert census["lab_total"] == census["json_total"]


def test_gate_flags_every_footnote_field(tmp_path):
    spec = importlib.util.spec_from_file_location("w459b", GATE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    site = tmp_path / "site"
    site.mkdir()
    card = {"footnote": {"total_collected": 7105, "tests_collected": 7100,
                         "matcher_bench_collected": 5,
                         "measured_date": "2026-12-31"}}
    (site / "recruiter-benchmark-card.json").write_text(
        json.dumps(card), encoding="utf-8")
    lab = site / "benchmark-card-lab.html"
    lab.write_text("<ul>" + _stamp("7,105", "7,100", "5", "2026-12-31") + "</ul>",
                   encoding="utf-8")
    assert mod.check(tmp_path)[0] == []
    lab.write_text("<ul>" + _stamp("7,092", "7,087", "5", "2026-12-31") + "</ul>",
                   encoding="utf-8")
    issues, _ = mod.check(tmp_path)
    assert len(issues) == 2 and "total" in issues[0] and "tests" in issues[1]
    lab.write_text("<ul>" + _stamp("7,105", "7,100", "5", "2026-11-02") + "</ul>",
                   encoding="utf-8")
    assert "measured" in mod.check(tmp_path)[0][0]
    lab.write_text("<ul></ul>", encoding="utf-8")
    assert "missing" in mod.check(tmp_path)[0][0]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_js_parity_with_python(tmp_path):
    script = tmp_path / "parity.js"
    script.write_text(
        "const m=require(process.argv[2]);"
        "console.log(JSON.stringify({wilson:m.wilsonCi(42,50), passk:m.passAtK(3,10,3)}));",
        encoding="utf-8")
    out = subprocess.run(["node", str(script), str(JS)], capture_output=True, text=True, check=True)
    js_vals = json.loads(out.stdout)
    py = MOD.wilson_ci(42, 50)
    assert js_vals["wilson"]["lower"] == pytest.approx(py["lower"], abs=1e-12)
    assert js_vals["wilson"]["upper"] == pytest.approx(py["upper"], abs=1e-12)
    assert js_vals["passk"] == pytest.approx(MOD.pass_at_k(1, 3, 10, 3), abs=1e-12)


def test_wilson_gate_demo_agrees_with_lab():
    # wilson_ci_gate --demo uses correct=42,total=50 (its demo_data).
    out = subprocess.run([sys.executable, str(REPO / "site/oss-tools/wilson_ci_gate.py"),
                          "--demo", "--json"], capture_output=True, text=True, check=True)
    gate = json.loads(out.stdout)
    lab = MOD.wilson_ci(42, 50)
    assert gate["lower"] == pytest.approx(lab["lower"], abs=1e-4)
    assert gate["upper"] == pytest.approx(lab["upper"], abs=1e-4)
