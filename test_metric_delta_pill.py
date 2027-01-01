import pytest

from metric_delta_pill import (
    DeltaError,
    build_pill,
    format_delta,
    format_delta_text,
    render_delta_list,
    summarize_deltas,
)


def test_percent_up_is_good_and_signed():
    record = format_delta(80.0, 90.0)
    assert record["label"] == "+12.5%"
    assert record["direction"] == "up" and record["tone"] == "good"
    assert record["pct"] == pytest.approx(12.5)
    assert record["sr_text"] == "Improved by 12.5% (from 80 to 90)."
    assert build_pill(record) == (
        '<span class="metric-delta metric-delta--good" role="img" '
        'aria-label="Improved by 12.5% (from 80 to 90).">▲ +12.5%</span>'
    )


def test_percent_down_and_flat():
    record = format_delta(90.0, 80.0)
    assert record["label"] == "-11.1%" and record["tone"] == "bad"
    flat = format_delta(50.0, 50.0)
    assert flat["label"] == "0.0%" and flat["direction"] == "flat"
    assert flat["tone"] == "flat" and flat["sr_text"] == "No change: 50 to 50."


def test_latency_lower_is_better():
    record = format_delta(660, 540, kind="latency")
    assert record["label"] == "-120 ms (-18.2%)"
    assert record["direction"] == "down" and record["tone"] == "good"
    assert record["sr_text"] == "Latency improved by 18.2% (from 660 ms to 540 ms)."
    slower = format_delta(540, 660, kind="latency")
    assert slower["tone"] == "bad"
    assert slower["sr_text"] == "Latency worsened by 22.2% (from 540 ms to 660 ms)."


def test_points_and_validation():
    record = format_delta(80.0, 85.0, kind="points")
    assert record["label"] == "+5.0 pts" and record["pct"] is None
    assert record["sr_text"] == "Improved by 5.0 percentage points (from 80 to 85)."
    with pytest.raises(DeltaError):
        format_delta(0, 5)
    with pytest.raises(DeltaError):
        format_delta(100, 90, kind="latency", higher_is_better="yes")
    with pytest.raises(DeltaError):
        format_delta(float("nan"), 1)
    assert format_delta_text("80", "90") == "+12.5%"


def test_summarize_and_render_list():
    records = summarize_deltas([
        {"metric": "Accuracy", "before": 80, "after": 90},
        {"metric": "p95 latency", "before": 660, "after": 540, "kind": "latency"},
    ])
    assert [r["metric"] for r in records] == ["Accuracy", "p95 latency"]
    rendered = render_delta_list(records)
    assert '<ul class="metric-deltas">' in rendered
    assert "Accuracy" in rendered and "p95 latency" in rendered
    assert "metric-delta--good" in rendered
    with pytest.raises(DeltaError):
        summarize_deltas([{"metric": "GlassThorn SOW score", "before": 1, "after": 2}])
