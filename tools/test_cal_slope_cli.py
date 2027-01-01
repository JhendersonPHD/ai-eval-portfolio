import json, subprocess, sys
from pathlib import Path
import pytest
from tools.cal_slope_cli import compute, ingest

CLI = Path(__file__).with_name("cal_slope_cli.py")

def run(text, *extra):
    return subprocess.run([sys.executable, str(CLI), "-", *extra],
                          input=text, capture_output=True, text=True)

def _gen(a, b, n=2000, seed=7):
    import random
    rng = random.Random(seed); rows = []
    for _ in range(n):
        p = rng.random() * 0.98 + 0.01
        eta = a + b * __import__("math").log(p / (1 - p))
        rows.append({"p": p, "outcome": 1 if rng.random() < 1 / (1 + __import__("math").exp(-eta)) else 0})
    return rows

def test_recovers_known_slope_intercept():
    r = compute(ingest(json.dumps(_gen(-0.4, 0.6))))
    assert r["slope"] == pytest.approx(0.6, abs=0.08)
    assert r["intercept"] == pytest.approx(-0.4, abs=0.15)
    assert r["converged"] is True

def test_perfect_calibration_near_1_0():
    r = compute(ingest(json.dumps(_gen(0.0, 1.0))))
    assert r["slope"] == pytest.approx(1.0, abs=0.08)
    assert r["intercept"] == pytest.approx(0.0, abs=0.15)
    assert r["slope_ci"][0] <= 1.0 <= r["slope_ci"][1]

def test_cli_json_and_errors():
    rows = _gen(0.0, 1.0, n=200, seed=3)
    r = run(json.dumps(rows), "--json")
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/cal-slope/v1"
    assert run('[{"p":0.5,"y":1}]').returncode == 2
    assert run('[{"p":0.5,"y":1},{"p":0.6,"y":1},{"p":0.4,"y":1}]').returncode == 2
    assert run('[{"p":0.5,"y":1},{"p":0.5,"y":0},{"p":0.5,"y":1}]').returncode == 2
