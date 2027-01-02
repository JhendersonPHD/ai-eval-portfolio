import pytest

from ft7_metric_dlt_lbl import (
    MetricDltError,
    build_badge,
    format_delta_label,
    format_metric_delta,
    format_metric_deltas,
    render_markdown,
)


def test_improvement_framing_direction_aware():
    # Higher-is-better: raw change == improvement.
    record = format_metric_delta(80, 100)
    assert record["pct_change"] == 25.0 and record["improvement_pct"] == 25.0
    assert record["label"] == "+25.0%" and record["tone"] == "good"
    # Lower-is-better: latency drop is an improvement.
    record = format_metric_delta(100, 80, higher_is_better=False)
    assert record["pct_change"] == -20.0 and record["improvement_pct"] == 20.0
    assert record["label"] == "+20.0%" and record["tone"] == "good"
    assert record["direction"] == "down"
    # Flat renders unsigned and normalizes -0.0.
    record = format_metric_delta(-0.0, 0.0)
    assert record["label"] == "0.0%" and record["tone"] == "flat"
    assert format_delta_label(100, 90, higher_is_better=False) == "+10.0%"
    assert format_delta_label(100, 110, higher_is_better=False) == "-10.0%"


def test_zero_baseline_safety():
    record = format_metric_delta(0, 42)
    assert record["pct_change"] is None and record["improvement_pct"] is None
    assert record["label"] == "new" and record["tone"] == "good"
    assert format_metric_delta(0, 42, higher_is_better=False)["tone"] == "bad"
    assert format_metric_delta(0, -5)["tone"] == "bad"
    record = format_metric_delta(0, 0)
    assert record["label"] == "0.0%" and record["tone"] == "flat"
    assert record["pct_change"] == 0.0


def test_validation_batch_badge_render():
    with pytest.raises(MetricDltError):
        format_metric_delta(float("inf"), 1)
    with pytest.raises(MetricDltError):
        format_metric_delta(1, True)
    with pytest.raises(MetricDltError):
        format_metric_delta(1, 2, decimals=7)
    with pytest.raises(MetricDltError):
        format_metric_delta(1, 2, higher_is_better="yes")
    records = format_metric_deltas([
        {"metric": "accuracy", "baseline": 80, "candidate": 100},
        {"metric": "latency_ms", "before": 100, "after": 80,
         "higher_is_better": False},
    ])
    assert [r["label"] for r in records] == ["+25.0%", "+20.0%"]
    assert "metric-dlt-good" in build_badge(records[0])
    table = render_markdown(records)
    assert "| accuracy | 80.0 | 100.0 | 25.0% | 25.0% | `+25.0%` | good |" in table
    assert format_metric_delta(1, 2, decimals=2)["label"] == "+100.00%"
