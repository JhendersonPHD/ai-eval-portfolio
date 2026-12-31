import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import paired_bootstrap as pb  # noqa: E402

CLI = Path(__file__).parent / "paired_bootstrap.py"


def run_cli(tmp_path, a, b, *extra):
    pa, pbb = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    pa.write_text("".join(json.dumps(r) + "\n" for r in a), encoding="utf-8")
    pbb.write_text("".join(json.dumps(r) + "\n" for r in b), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input-a", str(pa), "--input-b", str(pbb),
                           "--json", "--resamples", "200", *extra], capture_output=True, text=True)


def test_constant_delta_ci_is_exact():
    a = {f"i{i}": 0.0 for i in range(10)}
    b = {f"i{i}": 1.0 for i in range(10)}
    r = pb.analyze(a, b, resamples=200, seed=7)
    assert r["delta"] == pytest.approx(1.0)
    assert r["ci_low"] == pytest.approx(1.0) and r["ci_high"] == pytest.approx(1.0)
    assert r["significant"] is True


def test_identical_runs_delta_zero_not_significant():
    scores = {f"i{i}": float(i % 3) for i in range(20)}
    r = pb.analyze(scores, dict(scores), resamples=200, seed=1)
    assert r["delta"] == pytest.approx(0.0)
    assert r["significant"] is False


def test_unpaired_ids_dropped_and_reported():
    r = pb.analyze({"x": 0.0, "only_a": 9.0}, {"x": 2.0, "only_b": 9.0}, resamples=100)
    assert r["n_paired"] == 1 and r["unpaired_a"] == ["only_a"] and r["unpaired_b"] == ["only_b"]
    assert r["delta"] == pytest.approx(2.0)


def test_seed_reproducible_and_ci_brackets_delta():
    a = {f"i{i}": float(i % 5) for i in range(50)}
    b = {k: v + 0.3 for k, v in a.items()}
    r1 = pb.analyze(a, b, resamples=500, seed=42)
    r2 = pb.analyze(a, b, resamples=500, seed=42)
    assert r1 == r2
    assert r1["ci_low"] == pytest.approx(r1["delta"], abs=1e-9) and r1["ci_high"] == pytest.approx(r1["delta"], abs=1e-9)


def test_cli_require_significant_exit_codes(tmp_path):
    a = [{"id": f"i{i}", "score": 0.0} for i in range(10)]
    b = [{"id": f"i{i}", "score": 1.0} for i in range(10)]
    assert run_cli(tmp_path, a, b, "--require-significant").returncode == 0
    assert run_cli(tmp_path, a, a, "--require-significant").returncode == 2


def test_cli_rejects_duplicate_and_empty(tmp_path):
    dup = run_cli(tmp_path, [{"id": "x", "score": 1}, {"id": "x", "score": 2}], [{"id": "x", "score": 1}])
    assert dup.returncode == 1 and "duplicate" in dup.stderr
    with pytest.raises(ValueError):
        pb.analyze({}, {"x": 1.0})
