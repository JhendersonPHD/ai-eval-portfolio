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
                                         "resamples", "seed", "passes"}


def test_demo_cli_and_wilson_comparison():
    r = subprocess.run([sys.executable, "site/oss-tools/bootstrap_ci_gate.py",
                        "--demo"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and "Bootstrap CI [0.7400, 0.9400]" in r.stdout
    # Same 42/50 fixture: bootstrap lower sits above Wilson's 0.7149.
    assert b.bootstrap_interval(42, 50)[0] > w.wilson_interval(42, 50)[0]
