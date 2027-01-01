from decimal import Decimal

import pytest

from ft7_stat_round_rule import (
    StatRoundError,
    format_stat,
    format_stats,
    render_markdown_table,
    round_stat,
)


def test_fixed_decimals_per_kind():
    assert format_stat(83.26, "percent") == "83.3%"
    assert format_stat(83.24, "percent") == "83.2%"
    assert format_stat(0.9524, "score") == "0.952"
    assert format_stat(347.26, "timing_ms") == "347.3 ms"
    assert format_stat(1.2345, "timing_s") == "1.23 s"
    assert format_stat(1.235, "timing_s") == "1.24 s"


def test_half_up_not_bankers():
    assert round_stat(0.125, "score") == Decimal("0.125")
    assert round_stat(0.1245, "score") == Decimal("0.125")  # half-up, not 0.124
    assert format_stat(83.25, "percent") == "83.3%"  # half-up, not 83.2%
    assert format_stat(2.5, "timing_ms") == "2.5 ms"


def test_validation():
    with pytest.raises(StatRoundError):
        format_stat(1.2, "score")
    with pytest.raises(StatRoundError):
        format_stat(-1, "timing_ms")
    with pytest.raises(StatRoundError):
        format_stat(True, "percent")
    with pytest.raises(StatRoundError):
        format_stat(float("inf"), "percent")
    with pytest.raises(StatRoundError):
        format_stat(1, "ratio")
    assert format_stat(0, "score") == "0.000"
    assert format_stat(100, "percent") == "100.0%"


def test_batch_and_markdown_table():
    results = format_stats([
        {"label": "Accuracy", "value": 83.26, "kind": "percent"},
        {"label": "Score", "value": 0.9524, "kind": "score"},
        {"label": "Latency", "value": 347.26, "kind": "timing_ms"},
        {"label": "Bad", "value": 2, "kind": "score"},
        {"label": "NoKind", "value": 1},
    ])
    assert [r["ok"] for r in results] == [True, True, True, False, False]
    assert results[0]["formatted"] == "83.3%"
    table = render_markdown_table(results)
    assert "| Accuracy | 83.3% |" in table and "| Bad | ERROR:" in table
    with pytest.raises(StatRoundError):
        format_stats("not-a-list")
