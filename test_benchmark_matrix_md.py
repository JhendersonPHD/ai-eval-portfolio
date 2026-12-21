"""Wave 272 pins — benchmark_matrix_md.py (JSON -> Markdown benchmark summary table).

Schema l3-portfolio/benchmark-matrix/v1. Pure-stdlib CLI; pins drive the shipped
tool via importlib unique-spec (pure functions) + subprocess (rc/--json/--out law).
Run: python3 -m pytest test_benchmark_matrix_md.py -q   (from portfolio root)
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
TOOL = ROOT / "tools" / "benchmark_matrix_md.py"
EXAMPLE = ROOT / "tools" / "benchmark-matrix-example.json"


def _load():
    spec = importlib.util.spec_from_file_location("benchmark_matrix_md_w272", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _cli(path: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), str(path), *extra],
                          capture_output=True, text=True)


def _payload(runs: list, schema: str = "l3-portfolio/benchmark-matrix/v1") -> dict:
    return {"schema": schema, "runs": runs}


def test_p1_escape_law_backslash_first():
    """L1: pipe and backslash in text cells escape backslash-first (W236 law)."""
    m = _load()
    assert m.escape_cell("a|b\\c") == "a\\|b\\\\c"
    md, findings, n = m.render(_payload([
        {"name": "judge|agreement", "metric": "agr", "value": 1, "notes": "x\\y|z"}]))
    assert findings == [] and n == 1
    assert "judge\\|agreement" in md and "x\\\\y\\|z" in md


def test_p2_sort_law_shuffled_input_identical_bytes():
    """L2: rows sorted by (metric, name); any input order -> identical bytes."""
    m = _load()
    runs = [
        {"name": "b-run", "metric": "latency", "value": 2},
        {"name": "a-run", "metric": "cost", "value": 1},
        {"name": "c-run", "metric": "latency", "value": 3},
    ]
    md1, f1, _ = m.render(_payload(runs))
    md2, f2, _ = m.render(_payload(list(reversed(runs))))
    md3, f3, _ = m.render(_payload([runs[2], runs[0], runs[1]]))
    assert f1 == f2 == f3 == []
    assert md1 == md2 == md3
    order = [re.split(r"(?<!\\)\|", ln)[2].strip() for ln in md1.splitlines()[2:]]
    assert order == ["cost", "latency", "latency"]


def test_p3_validation_law_reason_codes():
    """L3: missing_name / missing_metric / nonnumeric_value / bad_status codes; bad rows dropped."""
    m = _load()
    md, findings, n = m.render(_payload([
        {"metric": "x", "value": 1},                                   # missing_name
        {"name": "ok-metric", "value": 1},                              # missing_metric
        {"name": "nv", "metric": "m", "value": "fast"},                 # nonnumeric_value
        {"name": "bs", "metric": "m", "value": 1, "status": "great"},   # bad_status
        {"name": "good", "metric": "m", "value": 5},                    # valid
    ]))
    codes = sorted(f["code"] for f in findings)
    assert codes == ["bad_status", "missing_metric", "missing_name", "nonnumeric_value"]
    assert n == 1 and "good" in md


def test_p4_delta_law():
    """L4: signed %g delta iff value AND baseline numeric; zero delta renders '0'; else em-dash."""
    m = _load()
    row = {"name": "n", "metric": "m", "value": 92.0, "unit": "", "baseline": 84.0,
           "status": "pass", "notes": ""}
    assert m.delta_cell(row) == "+8"
    row2 = dict(row, value=84.0)
    assert m.delta_cell(row2) == "0"
    row3 = dict(row, baseline=None)
    assert m.delta_cell(row3) == "\u2014"
    row4 = dict(row, value=-18.5, baseline=0)
    assert m.delta_cell(row4) == "-18.5"


def test_p5_header_law():
    """L5: frozen header + alignment row, value/baseline/delta right-aligned."""
    m = _load()
    assert m.HEADER == "| Benchmark | Metric | Value | Unit | Baseline | Delta | Status | Notes |"
    assert m.ALIGN == "|---|---|---:|---:|---:|---:|---|---|"
    md, _, _ = m.render(_payload([{"name": "n", "metric": "m", "value": 1}]))
    first, second = md.splitlines()[:2]
    assert first == m.HEADER and second == m.ALIGN


def test_p6_empty_runs_law():
    """L6: zero valid runs -> header + '(no runs)' note, rc 0, no findings crash."""
    m = _load()
    md, findings, n = m.render(_payload([]))
    assert n == 0 and findings == []
    assert md.startswith(m.HEADER) and "*(no runs)*" in md
    runs_missing = m.render({"schema": "l3-portfolio/benchmark-matrix/v1"})[0]
    assert "*(no runs)*" in runs_missing


def test_p7_rc_law():
    """L7: rc 0 clean, 1 findings, 2 read/parse error."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        good = Path(td) / "good.json"
        good.write_text(json.dumps(_payload([{"name": "n", "metric": "m", "value": 1}])))
        dirty = Path(td) / "dirty.json"
        dirty.write_text(json.dumps(_payload([{"metric": "m", "value": 1}])))
        broken = Path(td) / "broken.json"
        broken.write_text("{not json")
        assert _cli(good).returncode == 0
        assert _cli(dirty).returncode == 1
        assert _cli(broken).returncode == 2
        assert _cli(Path(td) / "absent.json").returncode == 2


def test_p8_json_payload_law():
    """--json payload: schema/ok/rows/findings/markdown_sha256; sha stable across runs."""
    good = EXAMPLE
    r1 = _cli(good, "--json")
    r2 = _cli(good, "--json")
    p1, p2 = json.loads(r1.stdout), json.loads(r2.stdout)
    assert p1["schema"] == "l3-portfolio/benchmark-matrix/v1"
    assert p1["ok"] is True and p1["rows"] == 5 and p1["findings"] == []
    assert p1 == p2 and len(p1["markdown_sha256"]) == 64


def test_p9_example_renders_clean():
    """Shipped example JSON: 5 runs, 0 findings, sorted by (metric, name)."""
    m = _load()
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    md, findings, n = m.render(payload)
    assert findings == [] and n == 5
    metrics = [re.split(r"(?<!\\)\|", ln)[2].strip() for ln in md.splitlines()[2:]]
    assert metrics == sorted(metrics)


def test_p10_out_atomic_and_stdout_identical():
    """--out writes atomically; file bytes == stdout bytes (determinism law)."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "matrix.md"
        r = _cli(EXAMPLE, "--out", str(out))
        assert r.returncode == 0
        assert out.read_text(encoding="utf-8") == r.stdout
        assert not (Path(td) / "matrix.md.tmp").exists()