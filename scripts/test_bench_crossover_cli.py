import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import bench_crossover_cli as cli  # noqa: E402

CLI = Path(__file__).parent / "bench_crossover_cli.py"
SPEC = {"models": [
    {"name": "a", "input_usd_per_1m": 0.5, "output_usd_per_1m": 2.0},
    {"name": "b", "input_usd_per_1m": 2.0, "output_usd_per_1m": 1.0},
]}  # blended a = 2-1.5f, b = 1+f -> crossover 0.4


def run_cli(tmp_path, spec, *extra):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path),
                           "--json", *extra], capture_output=True, text=True)


def test_bisection_finds_analytic_crossover():
    result = cli.analyze(SPEC)
    assert result["crossover"] == pytest.approx(0.4, abs=1e-8)
    assert result["residual"] < 1e-8
    assert result["cheaper_below"] == "b"  # diff(0)=1 > 0
    assert result["cheaper_above"] == "a"  # diff(1)=-1.5 < 0
    assert result["cheaper_always"] is None
    assert 0 < result["iterations"] <= 60


def test_no_crossover_one_always_cheaper():
    spec = {"models": [
        {"name": "cheap", "input_usd_per_1m": 0.1, "output_usd_per_1m": 0.2},
        {"name": "pricey", "input_usd_per_1m": 1.0, "output_usd_per_1m": 2.0},
    ]}
    result = cli.analyze(spec)
    assert result["crossover"] is None
    assert result["cheaper_always"] == "cheap"
    assert result["iterations"] == 0


def test_endpoint_crossovers():
    spec = {"models": [
        {"name": "a", "input_usd_per_1m": 1.0, "output_usd_per_1m": 1.0},
        {"name": "b", "input_usd_per_1m": 2.0, "output_usd_per_1m": 1.0},
    ]}  # diff(0)=0
    assert cli.analyze(spec)["crossover"] == 0.0
    spec["models"][0]["input_usd_per_1m"] = 1.0
    spec["models"][0]["output_usd_per_1m"] = 3.0
    spec["models"][1]["input_usd_per_1m"] = 1.0
    spec["models"][1]["output_usd_per_1m"] = 2.0
    assert cli.analyze(spec)["crossover"] == 1.0  # diff(0)=1, diff(1)=0


def test_validation_and_tolerance():
    with pytest.raises(ValueError, match="exactly 2"):
        cli.analyze({"models": SPEC["models"][:1]})
    with pytest.raises(ValueError, match="tolerance"):
        cli.analyze(SPEC, tolerance=0.0)
    coarse = cli.analyze(SPEC, tolerance=0.01, iterations=60)
    assert coarse["crossover"] == pytest.approx(0.4, abs=0.01)
    assert coarse["iterations"] < 10


def test_cli_json_and_demo(tmp_path):
    proc = run_cli(tmp_path, SPEC)
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["crossover"] == pytest.approx(0.4, abs=1e-8)
    demo = subprocess.run([sys.executable, str(CLI), "--demo", "--json"],
                          capture_output=True, text=True)
    assert demo.returncode == 0
    assert json.loads(demo.stdout)["crossover"] == pytest.approx(0.4, abs=1e-8)
