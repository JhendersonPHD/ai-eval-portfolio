import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mrr_ndcg as mn  # noqa: E402

CLI = Path(__file__).parent / "mrr_ndcg.py"


def run_cli(tmp_path, records, *extra):
    path = tmp_path / "queries.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_perfect_ranking_scores_one():
    r = mn.analyze([("q1", ["d1", "d2"], {"d1": 3.0, "d2": 1.0})], k=10)
    assert r["mean_mrr"] == pytest.approx(1.0)
    assert r["mean_ndcg"] == pytest.approx(1.0)


def test_known_ndcg_and_mrr():
    # ranked [bad, good(grade 2)]: MRR=1/2; DCG=(2^2-1)/log2(3); IDCG=(2^2-1)/log2(2)
    r = mn.analyze([("q1", ["bad", "good"], {"good": 2.0})], k=10)
    assert r["per_query"][0]["mrr"] == pytest.approx(0.5)
    assert r["per_query"][0]["ndcg"] == pytest.approx(1.0 / math.log2(3))


def test_k_truncation_excludes_beyond_k():
    r = mn.analyze([("q1", ["bad", "good"], {"good": 1.0})], k=1)
    assert r["mean_mrr"] == pytest.approx(0.0)
    assert r["mean_ndcg"] == pytest.approx(0.0)


def test_no_positive_grades_ndcg_zero():
    r = mn.analyze([("q1", ["d1"], {})], k=10)
    assert r["per_query"][0]["ndcg"] == pytest.approx(0.0)
    assert r["per_query"][0]["mrr"] == pytest.approx(0.0)


def test_cli_binary_gold_list_and_min_ndcg(tmp_path):
    good = [{"query_id": "q1", "ranked": ["d1"], "gold": ["d1"]}]
    assert run_cli(tmp_path, good, "--min-ndcg", "0.9").returncode == 0
    assert run_cli(tmp_path, [{"query_id": "q1", "ranked": ["d2"], "gold": ["d1"]}],
                   "--min-ndcg", "0.9").returncode == 2


def test_cli_rejects_duplicate_ranked(tmp_path):
    proc = run_cli(tmp_path, [{"query_id": "q1", "ranked": ["d1", "d1"], "relevance": {"d1": 1}}])
    assert proc.returncode == 1 and "duplicate" in proc.stderr
