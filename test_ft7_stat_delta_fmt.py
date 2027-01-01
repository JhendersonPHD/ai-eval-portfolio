import pytest

from ft7_stat_delta_fmt import (
    DeltaLabelError,
    build_delta_labels,
    format_delta_label,
    render_delta_html,
    render_markdown,
)


def test_relative_direction_words_and_half_up():
    up = format_delta_label(100, 103.25)
    assert up["text"] == "up 3.3% from baseline"  # half-up
    assert up["short"] == "+3.3%" and up["direction"] == "up" and up["improved"] is True
    down = format_delta_label(100, 96.75)
    assert down["text"] == "down 3.3% from baseline" and down["improved"] is False
    flat = format_delta_label(100, 100)
    assert flat["text"] == "unchanged from baseline"
    assert flat["direction"] == "flat" and flat["improved"] is None and flat["short"] == "0.0%"
    assert format_delta_label(100, 90, higher_is_better=False)["improved"] is True
    with pytest.raises(DeltaLabelError):
        format_delta_label(0, 5)


def test_pp_absolute_latency_score_kinds():
    assert format_delta_label(80, 83.2, kind="pp")["text"] == "up 3.2 pp from baseline"
    assert format_delta_label(10, 22, kind="absolute", unit="runs")["text"] == "up 12.0 runs from baseline"
    assert format_delta_label(10, 22, kind="absolute")["short"] == "+12.0"
    lat = format_delta_label(400, 300, kind="latency")
    assert lat["text"] == "down 100.0 ms from baseline" and lat["improved"] is True
    assert format_delta_label(500, 1500, kind="latency")["text"] == "up 1.00 s from baseline"
    score = format_delta_label(0.80, 0.833, kind="score")
    assert score["text"] == "up 3.3 pp from baseline" and score["delta"] == pytest.approx(3.3)
    with pytest.raises(DeltaLabelError):
        format_delta_label(1.2, 0.9, kind="score")
    with pytest.raises(DeltaLabelError):
        format_delta_label(1, 2, kind="ratio")
    assert format_delta_label(100, 110, baseline_label="v1")["text"] == "up 10.0% from v1"


def test_build_render_html_and_markdown():
    records = build_delta_labels([
        {"baseline": 100, "current": 110},
        {"baseline": 400, "current": 300, "kind": "latency"},
    ])
    assert [r["text"] for r in records] == [
        "up 10.0% from baseline", "down 100.0 ms from baseline"]
    html = render_delta_html(records[0])
    assert 'class="stat-delta stat-delta--good"' in html and 'data-direction="up"' in html
    assert 'class="stat-delta stat-delta--flat"' in render_delta_html(
        format_delta_label(5, 5))
    md = render_markdown(records)
    assert "- relative (up): `up 10.0% from baseline`" in md
    assert "_No delta labels._" in render_markdown([])
    with pytest.raises(DeltaLabelError):
        build_delta_labels([{"baseline": 1}])
