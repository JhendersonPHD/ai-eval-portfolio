import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import paired_bootstrap_ci as m

def run(*args, inp=None):
    return subprocess.run([sys.executable, str(Path(__file__).parent / "paired_bootstrap_ci.py"), *args],
                          input=inp, capture_output=True, text=True)

def test_hand_computed_delta_and_dz():
    rows = [(0.0, 1.0), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0)]  # diffs all 1.0
    r = m.analyze(rows, resamples=100, seed=1)
    assert r["delta"] == 1.0 and r["mean_a"] == 0.0 and r["mean_b"] == 1.0
    assert r["cohen_dz"] == 0.0 and r["bootstrap_se"] == 0.0
    assert r["percentile_ci"] == [1.0, 1.0] and r["frac_positive"] == 1.0
    assert r["significant"] is True

def test_constant_zero_delta_not_significant():
    r = m.analyze([(0.5, 0.5)] * 10, resamples=100, seed=1)
    assert r["delta"] == 0.0 and r["significant"] is False
    assert r["percentile_ci"] == [0.0, 0.0]

def test_generate_ordering_and_determinism():
    b = m.generate(200, 42, "b_better"); a = m.generate(200, 42, "a_better")
    e = m.generate(200, 42, "equal")
    assert m.analyze(b, resamples=100, seed=1)["delta"] > 0.05
    assert m.analyze(a, resamples=100, seed=1)["delta"] < -0.05
    assert abs(m.analyze(e, resamples=100, seed=1)["delta"]) < 0.05
    assert m.generate(10, 7, "equal") == m.generate(10, 7, "equal")

def test_aliases_and_validation(tmp_path):
    p = tmp_path / "in.jsonl"
    p.write_text('{"a": 0.1, "b": 0.9}\n{"score_a": 0.2, "score_b": 0.8}\n')
    rows = m.load_jsonl(str(p))
    assert rows == [(0.1, 0.9), (0.2, 0.8)]
    with pytest.raises(ValueError):
        m.load_jsonl(str(p)) and m.analyze([(1.0, 2.0)], resamples=100)
    with pytest.raises(ValueError):
        m.analyze([(0.1, 0.2)], resamples=100)

def test_cli_json_plain_interval_stdin_emit():
    r = run("--generate", "200", "--seed", "42", "--mode", "b_better",
            "--resamples", "200", "--json")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["delta"] > 0 and d["percentile_ci"][0] > 0 and d["bca_ci"][0] > 0
    r = run("--generate", "200", "--seed", "42", "--mode", "equal",
            "--resamples", "200", "--interval", "bca")
    assert r.returncode == 2 and "delta=" in r.stdout
    r = run("--input", "-", "--resamples", "100",
            inp='{"a_score": 0.0, "b_score": 1.0}\n' * 5)
    assert r.returncode == 0
    r = run("--generate", "3", "--emit-jsonl")
    assert len(r.stdout.strip().splitlines()) == 3
