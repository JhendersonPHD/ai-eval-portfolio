import json, subprocess, sys
from pathlib import Path
import pytest
from tools.brier_skill_cli import compute, ingest, skill

CLI = Path(__file__).with_name("brier_skill_cli.py")

def run(text, *extra):
    return subprocess.run([sys.executable, str(CLI), "-", *extra],
                          input=text, capture_output=True, text=True)

def test_perfect_forecast_skill_1():
    pairs = [(1.0, 1.0), (0.0, 0.0), (1.0, 1.0), (0.0, 0.0)]
    assert skill(pairs)[2] == pytest.approx(1.0)

def test_constant_base_rate_skill_0_and_climatology_value():
    pairs = [(0.5, 1.0), (0.5, 0.0), (0.5, 1.0), (0.5, 0.0)]
    bs, clim, bss = skill(pairs)
    assert bss == pytest.approx(0.0) and clim == pytest.approx(0.25)

def test_bootstrap_ci_contains_point_and_is_deterministic():
    rows = [{"p": p, "outcome": y} for p, y in
            [(0.9, 1), (0.8, 1), (0.2, 0), (0.1, 0), (0.6, 1), (0.4, 0)] * 10]
    a = compute(ingest(json.dumps(rows)), bootstrap=200, seed=42)
    b = compute(ingest(json.dumps(rows)), bootstrap=200, seed=42)
    assert a == b and a["ci_low"] <= a["brier_skill_score"] <= a["ci_high"]
    assert a["brier_skill_score"] > 0

def test_cli_json_and_bad_input_exit_codes(tmp_path):
    good = json.dumps([{"prob": 0.9, "label": 1}, {"prob": 0.1, "label": 0}])
    r = run(good, "--json", "--bootstrap", "50")
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/brier-skill/v1"
    assert run('[{"p": 1.5, "y": 1}]').returncode == 2
    assert run('[{"p": 0.5, "y": 1}, {"p": 0.5, "y": 1}]').returncode == 2  # undefined
