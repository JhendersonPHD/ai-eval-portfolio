import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import fbeta_sweep as m

ROWS = [(0.9, 1), (0.4, 1), (0.8, 0), (0.1, 0)]

def run(*args, inp=None):
    return subprocess.run([sys.executable, str(Path(__file__).parent / "fbeta_sweep.py"), *args],
                          input=inp, capture_output=True, text=True)

def test_hand_computed_best_f1_and_cost():
    r = m.analyze(ROWS)
    assert r["best_fbeta"]["threshold"] == 0.4 and r["best_fbeta"]["f1"] == pytest.approx(0.8)
    assert r["best_fbeta"]["tp"] == 2 and r["best_fbeta"]["fp"] == 1
    assert r["best_cost"]["threshold"] == 0.4  # cost 1, ties with 0.9 broken by higher fbeta
    assert r["at_0_5"]["threshold"] == 0.4 and r["regret_vs_0_5"] == pytest.approx(0.0)
    assert r["curve"][0]["threshold"] == float("inf")

def test_fbeta_beta2_and_weighted_cost():
    r = m.analyze(ROWS, beta=2.0, fp_cost=1.0, fn_cost=3.0)
    assert r["best_fbeta"]["fbeta"] == pytest.approx(10 / 11)  # P=2/3, R=1
    assert r["best_cost"]["threshold"] == 0.4 and r["best_cost"]["cost"] == 1.0
    assert r["best_fbeta"]["f1"] == pytest.approx(0.8)

def test_constrained_and_validation():
    r = m.analyze(ROWS, min_precision=1.0)
    assert r["best_constrained"]["threshold"] == 0.9
    assert m.analyze(ROWS, min_precision=1.0, min_recall=1.0)["best_constrained"] is None
    with pytest.raises(ValueError):
        m.analyze(ROWS, beta=0)
    with pytest.raises(ValueError):
        m.analyze([(0.5, 1), (0.6, 1)])

def test_generate_ordering_and_cli():
    assert m.analyze(m.generate(500, 42, "good"))["best_fbeta"]["f1"] > 0.9
    assert m.analyze(m.generate(500, 42, "bad"))["best_fbeta"]["f1"] < 0.7
    r = run("--generate", "200", "--seed", "42", "--mode", "good", "--min-fbeta", "0.8", "--json")
    assert r.returncode == 0 and json.loads(r.stdout)["best_fbeta"]["fbeta"] > 0.8
    r = run("--generate", "200", "--seed", "42", "--mode", "bad", "--min-fbeta", "0.8")
    assert r.returncode == 2
    r = run("--input", "-", "--beta", "0.5", "--json",
            inp='{"score": 0.9, "label": 1}\n{"score": 0.1, "label": 0}\n')
    assert r.returncode == 0 and json.loads(r.stdout)["beta"] == 0.5
    r = run("--generate", "3", "--emit-jsonl")
    assert len(r.stdout.strip().splitlines()) == 3
