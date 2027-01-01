import pytest

from ft7_metric_pill_fmt import (
    PillError,
    build_pills,
    format_delta_pill,
    format_latency_pill,
    format_pill,
    format_score_pill,
    render_markdown,
    render_pill_html,
    render_pill_text,
)


def test_latency_pill_thresholds_and_half_up():
    assert format_latency_pill(347.25)["text"] == "347.3 ms"  # half-up, not banker's
    assert format_latency_pill(999.9)["text"] == "999.9 ms"
    assert format_latency_pill(1000)["text"] == "1.00 s"
    assert format_latency_pill(1234.5)["text"] == "1.23 s"
    assert format_latency_pill(0)["text"] == "0.0 ms"
    assert format_latency_pill(347.3, label="p95")["text"] == "p95: 347.3 ms"
    assert format_latency_pill(347.3)["tone"] == "neutral"
    with pytest.raises(PillError):
        format_latency_pill(-1)
    with pytest.raises(PillError):
        format_latency_pill(True)
    with pytest.raises(PillError):
        format_latency_pill(float("nan"))


def test_score_pill_scales_and_tones():
    assert format_score_pill(0.833)["text"] == "83.3%"
    assert format_score_pill(0.825)["text"] == "82.5%"  # half-up at .25 boundary
    assert format_score_pill(0.9)["tone"] == "good"
    assert format_score_pill(0.6)["tone"] == "warn"
    assert format_score_pill(0.4)["tone"] == "bad"
    assert format_score_pill(83.25, scale="percent")["text"] == "83.3%"
    assert format_score_pill(1.0)["text"] == "100.0%"
    with pytest.raises(PillError):
        format_score_pill(1.01)
    with pytest.raises(PillError):
        format_score_pill(101, scale="percent")
    with pytest.raises(PillError):
        format_score_pill(0.5, scale="ratio")


def test_delta_pill_kinds_and_tones():
    assert format_delta_pill(100, 103.25)["text"] == "+3.3%"  # half-up
    assert format_delta_pill(100, 96.75)["text"] == "-3.3%"
    assert format_delta_pill(100, 100)["text"] == "0.0%"
    assert format_delta_pill(100, 100)["tone"] == "flat"
    assert format_delta_pill(80, 83.2, kind="pp")["text"] == "+3.2 pp"
    assert format_delta_pill(400, 300, kind="latency")["text"] == "-100.0 ms"
    assert format_delta_pill(400, 300, kind="latency")["tone"] == "good"  # lower better
    assert format_delta_pill(300, 400, kind="latency")["text"] == "+100.0 ms"
    assert format_delta_pill(300, 400, kind="latency")["tone"] == "bad"
    assert format_delta_pill(500, 1500, kind="latency")["text"] == "+1.00 s"
    assert format_delta_pill(100, 90, higher_is_better=False)["tone"] == "good"
    with pytest.raises(PillError):
        format_delta_pill(0, 5)
    with pytest.raises(PillError):
        format_delta_pill(1, 2, kind="absolute")


def test_dispatch_build_and_render():
    assert format_pill("latency", 250)["text"] == "250.0 ms"
    assert format_pill("score", 0.5)["text"] == "50.0%"
    assert format_pill("delta", (100, 110))["text"] == "+10.0%"
    with pytest.raises(PillError):
        format_pill("count", 3)
    with pytest.raises(PillError):
        format_pill("delta", 5)
    pills = build_pills([
        {"kind": "latency", "value": 250, "label": "p95"},
        {"kind": "score", "value": 0.9},
    ])
    assert [p["text"] for p in pills] == ["p95: 250.0 ms", "90.0%"]
    html = render_pill_html(pills[0])
    assert 'class="metric-pill metric-pill--neutral"' in html
    assert 'data-kind="latency"' in html and "p95: 250.0 ms" in html
    assert render_pill_text(pills[1]) == "90.0%"
    assert "- score (good): `90.0%`" in render_markdown(pills)
    assert "_No metric pills._" in render_markdown([])
