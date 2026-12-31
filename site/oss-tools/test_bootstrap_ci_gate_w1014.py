import json, subprocess, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bootstrap_ci_gate as b
import wilson_ci_gate as w

ROOT = Path(__file__).resolve().parents[2]


def test_deterministic_same_seed():
    assert b.bootstrap_interval(42, 50) == b.bootstrap_interval(42, 50)


def test_interval_brackets_proportion_and_bounds():
    lo, hi = b.bootstrap_interval(42, 50)
    assert 0.0 <= lo <= 0.84 <= hi <= 1.0


def test_extreme_proportions():
    assert b.bootstrap_interval(0, 20) == (0.0, 0.0)
    assert b.bootstrap_interval(20, 20) == (1.0, 1.0)


def test_validation():
    for bad in [(51, 50), (-1, 50), (1, 0), (True, 50)]:
        with pytest.raises(ValueError):
            b.bootstrap_interval(*bad)
    with pytest.raises(ValueError):
        b.bootstrap_interval(1, 10, resamples=99)
    with pytest.raises(ValueError):
        b.score_bootstrap({"correct": 1, "total": 10}, min_lower=1.5)


def test_zero_leak_id_not_in_output(tmp_path):
    p = tmp_path / "in.json"
    p.write_text(json.dumps({"id": "SECRET-TASK-42", "correct": 42, "total": 50}))
    r = subprocess.run([sys.executable, "site/oss-tools/bootstrap_ci_gate.py",
                        "--input", str(p), "--json"], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.returncode == 0 and "SECRET-TASK-42" not in r.stdout
    assert set(json.loads(r.stdout)) == {"correct", "total", "proportion",
                                         "lower", "upper", "min_lower",
                                         "resamples", "seed", "level", "passes"}


def test_demo_cli_and_wilson_comparison():
    r = subprocess.run([sys.executable, "site/oss-tools/bootstrap_ci_gate.py",
                        "--demo"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and "Bootstrap CI [0.7400, 0.9400]" in r.stdout
    # Same 42/50 fixture: bootstrap lower sits above Wilson's 0.7149.
    assert b.bootstrap_interval(42, 50)[0] > w.wilson_interval(42, 50)[0]


def test_level_width_ordering():
    lo90, hi90 = b.bootstrap_interval(42, 50, level=90)
    lo95, hi95 = b.bootstrap_interval(42, 50, level=95)
    lo99, hi99 = b.bootstrap_interval(42, 50, level=99)
    assert (hi90 - lo90) < (hi95 - lo95) < (hi99 - lo99)
    assert lo95 <= lo90 and hi95 >= hi90
    assert lo99 <= lo95 and hi99 >= hi95


def test_level_95_default_unchanged():
    assert b.bootstrap_interval(42, 50) == b.bootstrap_interval(42, 50, level=95) == (0.74, 0.94)


def test_level_validation_and_cli():
    with pytest.raises(ValueError):
        b.bootstrap_interval(42, 50, level=80)
    r = subprocess.run([sys.executable, "site/oss-tools/bootstrap_ci_gate.py",
                        "--demo", "--level", "90", "--json"], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["level"] == 90
    r = subprocess.run([sys.executable, "site/oss-tools/bootstrap_ci_gate.py",
                        "--demo", "--level", "80"], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.returncode == 2
