import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import ks_drift as ks  # noqa: E402

CLI = Path(__file__).parent / "ks_drift.py"


def run_cli(tmp_path, records, *extra, stdin=False):
    if stdin:
        data = "".join(json.dumps(r) + "\n" for r in records)
        return subprocess.run([sys.executable, str(CLI), "--input", "-", "--json", *extra],
                              input=data, capture_output=True, text=True)
    path = tmp_path / "scores.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def recs(a, b):
    return [{"group": "baseline", "score": v} for v in a] + [{"group": "current", "score": v} for v in b]


def test_identical_samples_zero_d():
    r = ks.analyze({"baseline": [1.0, 2.0, 3.0], "current": [1.0, 2.0, 3.0]})
    assert r["d"] == pytest.approx(0.0) and r["p_value"] == pytest.approx(1.0)


def test_disjoint_samples_d_one():
    r = ks.analyze({"baseline": [1.0, 2.0], "current": [3.0, 4.0]})
    assert r["d"] == pytest.approx(1.0) and r["d_at"] == pytest.approx(2.0)


def test_known_shifted_d_one_third():
    r = ks.analyze({"baseline": [1.0, 2.0, 3.0], "current": [2.0, 3.0, 4.0]})
    assert r["d"] == pytest.approx(1 / 3) and 0.0 < r["p_value"] < 1.0


def test_ties_handled():
    r = ks.analyze({"baseline": [1.0, 1.0, 2.0], "current": [1.0, 2.0, 2.0]})
    assert r["d"] == pytest.approx(1 / 3)


def test_cli_custom_fields_and_group_names(tmp_path):
    data = [{"sample": "before", "value": 1}, {"sample": "after", "value": 5}]
    proc = run_cli(tmp_path, data, "--baseline", "before", "--current", "after",
                   "--group-field", "sample", "--score-field", "value", stdin=True)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["d"] == pytest.approx(1.0)


def test_cli_exit_codes(tmp_path):
    assert run_cli(tmp_path, recs([1, 2], [3, 4]), "--max-d", "0.5").returncode == 2
    assert run_cli(tmp_path, recs([1, 2], [1, 2]), "--max-d", "0.5").returncode == 0
    assert run_cli(tmp_path, recs([1, 2], [3, 4]), "--alpha", "0.1").returncode == 2  # p=0.097


def test_validation_errors(tmp_path):
    assert run_cli(tmp_path, [{"group": "baseline", "score": 1}]).returncode == 1
    assert run_cli(tmp_path, recs([1], [2]) + [{"group": "other", "score": 3}]).returncode == 1
    assert run_cli(tmp_path, [{"group": "baseline", "score": "high"}]).returncode == 1
    assert run_cli(tmp_path, []).returncode == 1


def test_text_smoke_and_group_stats(tmp_path):
    path = tmp_path / "s.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in recs([1, 2], [3, 4])), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0 and "D=1.0000" in proc.stdout
    r = ks.analyze({"baseline": [1.0, 2.0], "current": [3.0, 4.0]})
    assert r["groups"]["baseline"]["mean"] == pytest.approx(1.5)
    assert r["schema"] == "continuous/ks-drift/v1"
