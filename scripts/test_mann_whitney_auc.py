import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import mann_whitney_auc as m

def run(*args, inp=None):
    return subprocess.run([sys.executable, str(Path(__file__).parent / "mann_whitney_auc.py"), *args],
                          input=inp, capture_output=True, text=True)

def test_hand_computed_pairwise_and_rank_agree():
    rows = [(0.9, 1), (0.4, 1), (0.8, 0), (0.1, 0)]
    r = m.analyze(rows)
    assert r["roc_auc"] == 0.75 and r["rank_auc"] == pytest.approx(0.75)
    assert (r["concordant"], r["discordant"], r["tied"]) == (3, 1, 0)
    assert r["mann_whitney_u"] == 3.0

def test_ties_count_half():
    rows = [(0.5, 1), (0.9, 1), (0.5, 0), (0.1, 0)]
    r = m.analyze(rows)
    assert r["roc_auc"] == pytest.approx(0.875)  # (3 + 0.5)/4
    assert r["rank_auc"] == pytest.approx(0.875)
    assert r["tied"] == 1

def test_average_precision_hand_computed():
    # Descending-score labels: 1,0,1,0 -> AP = 0.5*(1 + 2/3) = 5/6
    rows = [(0.9, 1), (0.8, 0), (0.7, 1), (0.6, 0)]
    r = m.analyze(rows)
    assert r["average_precision"] == pytest.approx(5 / 6)
    assert r["prevalence"] == 0.5

def test_perfect_reversed_single_class():
    assert m.analyze([(0.9, 1), (0.1, 0)])["roc_auc"] == 1.0
    assert m.analyze([(0.1, 1), (0.9, 0)])["roc_auc"] == 0.0
    with pytest.raises(ValueError):
        m.analyze([(0.5, 1), (0.6, 1)])

def test_generate_ordering_and_cli():
    assert m.analyze(m.generate(500, 42, "good"))["roc_auc"] > 0.9
    assert m.analyze(m.generate(500, 42, "bad"))["roc_auc"] < 0.1
    r = run("--generate", "200", "--seed", "42", "--mode", "good",
            "--min-roc-auc", "0.8", "--json")
    assert r.returncode == 0 and json.loads(r.stdout)["roc_auc"] > 0.8
    r = run("--generate", "200", "--seed", "42", "--mode", "bad", "--min-roc-auc", "0.8")
    assert r.returncode == 2
    r = run("--input", "-", "--bootstrap", "100", "--json",
            inp='{"score": 0.9, "label": 1}\n{"score": 0.1, "label": 0}\n'
                '{"score": 0.8, "label": 1}\n{"score": 0.2, "label": 0}\n')
    assert r.returncode == 0 and json.loads(r.stdout)["bootstrap_ci"] == [1.0, 1.0]
