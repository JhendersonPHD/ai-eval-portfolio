import pytest

from ft7_tie_rank_sort import (
    TieRankError,
    rank_of,
    rank_rows,
    render_markdown,
    summarize_ranks,
)


def test_competition_ties_skip_next_rank():
    rows = [
        {"id": "d", "score": 70},
        {"id": "b", "score": 80},
        {"id": "a", "score": 90},
        {"id": "c", "score": 80},
    ]
    ranked = rank_rows(rows)
    assert [(r["id"], r["rank"]) for r in ranked] == [
        ("a", 1), ("b", 2), ("c", 2), ("d", 4)]
    assert [r["tie_group_size"] for r in ranked] == [1, 2, 2, 1]
    assert [r["is_tied"] for r in ranked] == [False, True, True, False]
    # Inputs not mutated.
    assert all("rank" not in r for r in rows)


def test_lower_is_better_and_tie_eps_anchor():
    rows = [
        {"id": "slow", "latency_ms": 120},
        {"id": "fast-b", "latency_ms": 99.6},
        {"id": "fast-a", "latency_ms": 100.0},
        {"id": "mid", "latency_ms": 101.5},
    ]
    ranked = rank_rows(rows, metric="latency_ms", higher_is_better=False,
                       tie_eps=0.5)
    # 99.6 and 100.0 tie (within 0.5 of anchor 99.6); 101.5 is next group.
    assert [(r["id"], r["rank"]) for r in ranked] == [
        ("fast-b", 1), ("fast-a", 1), ("mid", 3), ("slow", 4)]
    assert rank_of(rows, "mid", metric="latency_ms",
                   higher_is_better=False, tie_eps=0.5) == 3
    with pytest.raises(TieRankError):
        rank_of(rows, "absent", metric="latency_ms", higher_is_better=False)


def test_validation_and_summary_render():
    with pytest.raises(TieRankError):
        rank_rows([])
    with pytest.raises(TieRankError):
        rank_rows([{"id": "a", "score": 1}, {"id": "a", "score": 2}])
    with pytest.raises(TieRankError):
        rank_rows([{"id": "a", "score": float("nan")}])
    with pytest.raises(TieRankError):
        rank_rows([{"id": "a", "score": True}])
    with pytest.raises(TieRankError):
        rank_rows([{"id": "a", "score": 1}], tie_eps=-1)
    ranked = rank_rows([{"id": "x", "score": 5}, {"id": "y", "score": 5},
                        {"id": "z", "score": 1}])
    assert summarize_ranks(ranked) == {
        "schema": "l3-portfolio/ft7-tie-rank-sort/v1", "total": 3,
        "tied_rows": 2, "tied_groups": [1], "max_rank": 3, "best_rank": 1}
    table = render_markdown(ranked)
    assert "| 1 | `x` | 5 | 2 | True |" in table
    assert "| 3 | `z` | 1 | 1 | False |" in table
