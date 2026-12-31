"""Wave 1087: latency-vs-quality Pareto frontier export."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import latency_quality_frontier_export as fq

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "latency_quality_frontier_export.py"


def _run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_demo_frontier_and_dominators():
    f = fq.frontier(fq.normalize(fq.DEMO))
    assert [r["model"] for r in f["frontier"]] == ["fast-weak", "mid", "strong"]
    assert {r["model"]: r["dominated_by"] for r in f["dominated"]} == {
        "mid-slow": ["mid"], "strong-slower": ["strong"]}
    assert fq.render_md(f).count("| frontier |") == 3


def test_quality_0_100_normalized_and_ties_not_dominated():
    f = fq.frontier(fq.normalize([
        {"model": "a", "latency_ms": 100, "quality": 80},
        {"model": "b", "latency_ms": 100, "quality": 0.8},
        {"model": "c", "latency_ms": 100, "quality": 0.9}]))
    assert {r["model"] for r in f["frontier"]} == {"c"}
    assert f["frontier"][0]["quality"] == 0.9


def test_json_input_and_csv_format(tmp_path):
    p = tmp_path / "cfgs.json"
    p.write_text(json.dumps([{"model": "x", "latency_ms": 10, "quality": 0.5},
                             {"model": "y", "latency_ms": 20, "quality": 0.4}]), encoding="utf-8")
    assert _run(str(p)).returncode == 0
    lines = _run(str(p), "--format", "csv").stdout.splitlines()
    assert lines[1] == "x,10,0.5000,frontier,"
    assert lines[2] == "y,20,0.4000,dominated,x"
    assert _run(str(p), "--format", "json").returncode == 0
    bad = tmp_path / "bad.json"
    bad.write_text('{"model": "x"}', encoding="utf-8")
    assert _run(str(bad)).returncode == 2
    assert _run("--demo").returncode == 0
