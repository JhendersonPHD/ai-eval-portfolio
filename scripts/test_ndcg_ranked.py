import json, math, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import ndcg_ranked as m

def run(*args, inp=None):
    return subprocess.run([sys.executable, str(Path(__file__).parent / "ndcg_ranked.py"), *args],
                          input=inp, capture_output=True, text=True)

GROUPS = {"q1": [(1, "d1", 1.0), (2, "d2", 2.0), (3, "d3", 0.0)],
          "q2": [(1, "d4", 0.0), (2, "d5", 0.0)]}

def test_hand_computed_exp_and_linear():
    r = m.analyze(GROUPS, k=10, gain="exp")
    q1 = next(q for q in r["queries"] if q["query_id"] == "q1")
    assert q1["mrr"] == 1.0
    assert q1["dcg"] == pytest.approx(1 + 3 / math.log2(3))
    assert q1["idcg"] == pytest.approx(3 + 1 / math.log2(3))
    assert q1["ndcg"] == pytest.approx((1 + 3 / math.log2(3)) / (3 + 1 / math.log2(3)))
    lin = m.analyze(GROUPS, k=10, gain="linear")
    q1l = next(q for q in lin["queries"] if q["query_id"] == "q1")
    assert q1l["ndcg"] == pytest.approx((1 + 2 / math.log2(3)) / (2 + 1 / math.log2(3)))
    assert r["mean_mrr"] == pytest.approx(0.5) and r["mean_ndcg"] == pytest.approx(q1["ndcg"] / 2)

def test_k_truncation_and_validation():
    assert m.analyze(GROUPS, k=1, gain="exp")["queries"][0]["ndcg"] == pytest.approx(1 / 3)
    with pytest.raises(ValueError):
        m.analyze(GROUPS, k=0)
    with pytest.raises(ValueError):
        m.analyze({})

def test_generate_ordering():
    assert m.analyze(m._group(m.generate(20, 42, "perfect", k=10)), k=10)["mean_ndcg"] == 1.0
    assert m.analyze(m._group(m.generate(20, 42, "inverted", k=10)), k=10)["mean_ndcg"] == 0.0
    assert m.analyze(m._group(m.generate(20, 42, "noisy", k=10)), k=10)["mean_ndcg"] > \
           m.analyze(m._group(m.generate(20, 42, "random", k=10)), k=10)["mean_ndcg"]

def test_cli_json_plain_threshold_stdin():
    r = run("--generate", "20", "--seed", "42", "--mode", "perfect", "--min-ndcg", "0.9", "--json")
    assert r.returncode == 0 and json.loads(r.stdout)["mean_ndcg"] == 1.0
    r = run("--generate", "20", "--seed", "42", "--mode", "inverted", "--min-ndcg", "0.9")
    assert r.returncode == 2
    r = run("--input", "-", "--gain", "linear", "--json",
            inp='{"query_id": "q", "rank": 1, "doc_id": "d1", "relevance": 2}\n'
                '{"query_id": "q", "rank": 2, "doc_id": "d2", "relevance": 0}\n')
    assert r.returncode == 0 and json.loads(r.stdout)["mean_ndcg"] == 1.0
    r = run("--generate", "2", "--emit-jsonl")
    assert len(r.stdout.strip().splitlines()) == 20  # 2 queries x k=10
