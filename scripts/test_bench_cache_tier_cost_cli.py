import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import bench_cache_tier_cost_cli as cli  # noqa: E402

CLI = Path(__file__).parent / "bench_cache_tier_cost_cli.py"
SPEC = {
    "models": [
        {"name": "cheap", "input_usd_per_1m": 1.0,
         "cached_input_usd_per_1m": 0.1, "output_usd_per_1m": 2.0},
        {"name": "pricey", "input_usd_per_1m": 10.0,
         "cached_input_usd_per_1m": 1.0, "output_usd_per_1m": 20.0},
    ],
    "workload": {"input_tokens": 1_000_000, "output_tokens": 100_000,
                 "cached_fraction": 0.5},
}


def run_cli(tmp_path, spec, *extra):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path),
                           "--json", *extra], capture_output=True, text=True)


def test_blended_cost_and_savings():
    result = cli.analyze(SPEC)
    cheap = next(r for r in result["models"] if r["name"] == "cheap")
    # blended input 0.55/1M -> $0.55 + output $0.20 = $0.75
    assert cheap["blended_input_usd_per_1m"] == pytest.approx(0.55)
    assert cheap["cost_usd"] == pytest.approx(0.75)
    # no-cache cost $1.20 -> savings 37.5%
    assert cheap["savings_pct"] == pytest.approx(37.5)
    assert result["cheapest"] == "cheap"


def test_sweep_cheapest_and_monotonic():
    result = cli.analyze(SPEC)
    assert [s["cached_fraction"] for s in result["sweep"]] == [0.0, 0.25, 0.5, 0.75, 1.0]
    assert all(s["cheapest"] == "cheap" for s in result["sweep"])
    costs = [next(m for m in s["models"] if m["name"] == "cheap")["cost_usd"]
             for s in result["sweep"]]
    assert costs == sorted(costs, reverse=True)


def test_fraction_override_and_alias():
    spec = json.loads(json.dumps(SPEC))
    spec["models"][0]["cached_usd_per_1m"] = spec["models"][0].pop("cached_input_usd_per_1m")
    result = cli.analyze(spec, fraction_override=1.0)
    cheap = next(r for r in result["models"] if r["name"] == "cheap")
    assert cheap["cost_usd"] == pytest.approx(0.30)  # $0.10 input + $0.20 output


def test_validation_laws():
    bad = json.loads(json.dumps(SPEC))
    bad["models"][0]["cached_input_usd_per_1m"] = 2.0
    with pytest.raises(ValueError, match="cached rate"):
        cli.analyze(bad)
    bad = json.loads(json.dumps(SPEC))
    bad["workload"]["cached_fraction"] = 1.5
    with pytest.raises(ValueError, match="cached_fraction"):
        cli.analyze(bad)
    bad = json.loads(json.dumps(SPEC))
    bad["workload"] = {"input_tokens": 0, "output_tokens": 0}
    with pytest.raises(ValueError, match="at least one"):
        cli.analyze(bad)


def test_cli_json_and_demo(tmp_path):
    proc = run_cli(tmp_path, SPEC)
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["cheapest"] == "cheap"
    demo = subprocess.run([sys.executable, str(CLI), "--demo", "--json"],
                          capture_output=True, text=True)
    assert demo.returncode == 0
    payload = json.loads(demo.stdout)
    assert payload["cheapest"] == "glimmer-1.5"
    glimmer = next(r for r in payload["models"] if r["name"] == "glimmer-1.5")
    # $0.275 blended input (1M) + $0.30 output (200k @ $1.50) = $0.575
    assert glimmer["cost_usd"] == pytest.approx(0.575)
