import pytest

from wt4_multi_hit_rank import (evaluate_rankings, first_hit_rank, mrr,
                                recall_at_k)

CASES = [
    {"id": "a", "gold": "submit", "ranked": ["submit", "cancel"]},
    {"id": "b", "gold": ["cancel", "abort"], "ranked": ["x", "abort"]},
    {"id": "c", "gold": "delete", "ranked": ["x", "y", "z"]},
    ("help", ["x", "y", "help"]),
]


def test_first_hit_rank_and_dedupe():
    assert first_hit_rank(CASES[0]) == 1
    assert first_hit_rank(CASES[1]) == 2  # any gold counts
    assert first_hit_rank(CASES[2]) is None
    assert first_hit_rank(("g", ["g", "g"])) == 1  # duplicate keeps first


def test_recall_at_k_and_mrr():
    assert recall_at_k(CASES, 1) == 0.25
    assert recall_at_k(CASES, 2) == 0.5
    assert recall_at_k(CASES, 3) == 0.75
    assert mrr(CASES) == pytest.approx((1 + 0.5 + 0 + 1 / 3) / 4)
    assert recall_at_k([], 1) == 0.0 and mrr([]) == 0.0
    with pytest.raises(ValueError):
        recall_at_k(CASES, 0)


def test_evaluate_rankings_report():
    entries, report = evaluate_rankings(CASES, ks=(1, 3))
    assert report["checked"] == 4
    assert report["recall_at_k"] == {"recall@1": 0.25, "recall@3": 0.75}
    assert report["mrr"] == pytest.approx(0.4583, abs=1e-4)
    assert entries[1]["first_hit_rank"] == 2
    assert entries[2]["hits"] == {"recall@1": False, "recall@3": False}
    with pytest.raises(ValueError):
        evaluate_rankings(CASES, ks=(0,))
