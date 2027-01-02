import math

import pytest

from wt4_clk_pct_r57 import click_error, evaluate_runs, percentile


def test_percentile_linear_interpolation():
    assert percentile([1, 2, 3, 4], 50) == 2.5
    assert percentile([1, 2, 3, 4], 0) == 1.0
    assert percentile([1, 2, 3, 4], 100) == 4.0
    assert percentile([7], 90) == 7.0
    # p90 of 1..10: rank 0.9*9=8.1 -> 9 + 0.1*(10-9) = 9.1.
    assert percentile(list(range(1, 11)), 90) == pytest.approx(9.1)
    with pytest.raises(ValueError):
        percentile([], 50)
    with pytest.raises(ValueError):
        percentile([1], 101)


def test_click_error_point_and_box():
    assert click_error((3, 4), (0, 0)) == (5.0, None)
    # Gold box center is (5, 5); pred (5, 5) -> 0.
    assert click_error((5, 5), (0, 0, 10, 10))[0] == 0.0
    px, norm = click_error((3, 4), (0, 0), viewport=(3, 4))  # diagonal 5
    assert px == 5.0 and norm == pytest.approx(1.0)
    with pytest.raises(ValueError):
        click_error((0, 0), (0, 0, 10, 10), viewport=(0, 10))


def test_evaluate_runs():
    entries, report = evaluate_runs([
        {"id": "a", "pred": (0, 0), "gold": (0, 0), "viewport": (100, 100)},
        {"id": "b", "pred": (10, 0), "gold": (0, 0), "viewport": (100, 100)},
        {"id": "c", "pred": (30, 40), "gold": (0, 0)},  # no viewport
    ])
    assert [e["id"] for e in entries] == ["a", "b", "c"]
    assert entries[2]["error_px"] == 50.0 and entries[2]["error_norm"] is None
    assert report["checked"] == 3 and report["with_viewport"] == 2
    # Raw errors [0, 10, 50]: p50 = 10, p90 = 10 + 0.8*40 = 42, p99 = 49.2.
    assert report["error_px"]["p50"] == 10.0
    assert report["error_px"]["p90"] == pytest.approx(42.0)
    assert report["error_px"]["p99"] == pytest.approx(49.2)
    # Normalized errors [0, 10/sqrt(20000)] -> p50 is the midpoint.
    assert report["error_norm"]["p50"] == pytest.approx(
        (10 / math.hypot(100, 100)) / 2)
    assert evaluate_runs([])[1]["error_px"]["p50"] is None
