"""Tests for the Benchmark Delta Lab: Python parity module, JS mirror, HTML."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MOD_PATH = REPO / "benchmark_delta_lab.py"
HTML = REPO / "site" / "benchmark-delta-lab.html"
JS = REPO / "site" / "benchmark-delta-lab.js"
CSS = REPO / "site" / "benchmark-delta-lab.css"


def _load():
    spec = importlib.util.spec_from_file_location("benchmark_delta_lab_mod", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()

BASELINE = {"run_id": "v1", "scores": {"accuracy": 0.80, "latency_ms": 200.0,
                                        "recall": 0.60, "legacy": 0.50}}
CURRENT = {"run_id": "v2", "scores": {"accuracy": 0.84, "latency_ms": 180.0,
                                       "recall": 0.60, "newbench": 0.90}}


def test_relative_improvement_direction_aware():
    assert MOD.relative_improvement(0.80, 0.84) == pytest.approx(0.05)
    assert MOD.relative_improvement(200.0, 180.0, higher_is_better=False) == pytest.approx(0.10)
    assert MOD.relative_improvement(0.0, 5.0) is None
    with pytest.raises(MOD.DeltaLabError):
        MOD.relative_improvement(True, 1.0)


def test_rank_of_competition():
    scores = {"a": 0.9, "b": 0.8, "c": 0.8, "d": 0.7}
    assert MOD.rank_of(scores, "a") == 1
    assert MOD.rank_of(scores, "b") == 2
    assert MOD.rank_of(scores, "d") == 4
    assert MOD.rank_of({"a": 100.0, "b": 50.0}, "b", higher_is_better=False) == 1


def test_build_delta_table():
    report = MOD.build_delta_table(BASELINE, CURRENT, lower_is_better=["latency_ms"])
    by_name = {r["benchmark"]: r for r in report["rows"]}
    assert by_name["accuracy"]["status"] == "improved"
    assert by_name["accuracy"]["relative_pct"] == pytest.approx(5.0)
    assert by_name["latency_ms"]["status"] == "improved"
    assert by_name["latency_ms"]["relative_pct"] == pytest.approx(10.0)
    assert by_name["recall"]["status"] == "unchanged"
    assert by_name["newbench"]["status"] == "new"
    assert by_name["newbench"]["rank_delta"] is None
    assert by_name["legacy"]["status"] == "dropped"
    assert report["rows"][0]["benchmark"] in ("accuracy", "latency_ms")
    with pytest.raises(MOD.DeltaLabError):
        MOD.build_delta_table(BASELINE, BASELINE)


def test_command_snippet_and_cli(tmp_path):
    assert MOD.command_snippet() == (
        "python3 benchmark_delta_lab.py --baseline baseline.json --current current.json")
    base, curr = tmp_path / "baseline.json", tmp_path / "current.json"
    base.write_text(json.dumps(BASELINE), encoding="utf-8")
    curr.write_text(json.dumps(CURRENT), encoding="utf-8")
    out = subprocess.run([sys.executable, str(MOD_PATH), "--baseline", str(base),
                          "--current", str(curr), "--lower-is-better", "latency_ms"],
                         capture_output=True, text=True, check=True)
    assert "## Benchmark delta: v1 -> v2" in out.stdout
    assert "| accuracy | improved |" in out.stdout


def test_html_structure_and_air_gap():
    html = HTML.read_text(encoding="utf-8")
    for needle in ('id="bdl-baseline"', 'id="bdl-current"', 'id="bdl-lower"',
                   'id="bdl-run"', 'id="bdl-table"', 'id="bdl-chart"',
                   'id="bdl-snippet"', 'id="bdl-copy"', 'benchmark-delta-lab.js',
                   'benchmark-delta-lab.css', 'aria-live="polite"'):
        assert needle in html, needle
    assert "GlassThorn" not in html and "Probate" not in html
    assert "consulting" not in html.lower() and " SOW" not in html
    body = html.split("<body>", 1)[1]
    assert 'src="http' not in body and 'href="http' not in body


def test_js_mirror_and_css():
    js = JS.read_text(encoding="utf-8")
    for needle in ("relativeImprovement", "rankOf", "buildDeltaTable",
                   "commandSnippet", "renderTable", "renderChart",
                   "benchmark_delta_lab.py", "module.exports"):
        assert needle in js, needle
    assert "fetch(" not in js and "http" not in js.split("2000/svg")[0].replace("http://www.w3.org", "")
    assert CSS.exists() and "bdl-" in CSS.read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_js_parity_with_python(tmp_path):
    script = tmp_path / "parity.js"
    script.write_text(
        "const m = require(%r);\n"
        "const r = m.buildDeltaTable(%s, %s, ['latency_ms']);\n"
        "console.log(JSON.stringify({rows: r.rows, snippet: m.commandSnippet(['latency_ms'])}));\n"
        % (str(JS), json.dumps(BASELINE), json.dumps(CURRENT)), encoding="utf-8")
    out = subprocess.run(["node", str(script)], capture_output=True, text=True, check=True)
    js_report = json.loads(out.stdout)
    py_report = MOD.build_delta_table(BASELINE, CURRENT, lower_is_better=["latency_ms"])
    assert [r["benchmark"] for r in js_report["rows"]] == [r["benchmark"] for r in py_report["rows"]]
    for js_row, py_row in zip(js_report["rows"], py_report["rows"]):
        assert js_row["status"] == py_row["status"]
        assert js_row["relative_pct"] == pytest.approx(py_row["relative_pct"] or 0.0) \
            if js_row["relative_pct"] is not None else js_row["relative_pct"] is None
        assert js_row["rank_delta"] == py_row["rank_delta"]
    assert js_report["snippet"] == MOD.command_snippet() + " --lower-is-better latency_ms"
