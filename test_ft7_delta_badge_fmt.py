import pytest

from ft7_delta_badge_fmt import (
    DeltaBadgeError,
    build_badge,
    format_badge_text,
    format_delta_badges,
    format_delta_badge,
    render_badges_html,
    render_markdown,
)


def test_relative_and_tone_direction():
    assert format_badge_text(80, 90) == "+12.5%"
    assert format_delta_badge(80, 90)["tone"] == "good"
    assert format_delta_badge(80, 70)["tone"] == "bad"
    # Lower is better (latency): down is good.
    assert format_delta_badge(100, 80, higher_is_better=False)["tone"] == "good"
    assert format_delta_badge(100, 100)["label"] == "0.0%"
    assert format_delta_badge(100, 100)["tone"] == "flat"


def test_points_absolute_ratio_and_zero_baseline():
    assert format_badge_text(80, 83.2, kind="points") == "+3.2 pts"
    assert format_badge_text(100, 220, kind="absolute", unit="ms") == "+120.0 ms"
    assert format_badge_text(80, 100, kind="ratio") == "1.25x"
    assert format_badge_text(0, 5) == "new"
    assert format_badge_text(0, 0) == "0.0%"
    assert format_delta_badge(0, 5)["pct"] is None


def test_validation():
    with pytest.raises(DeltaBadgeError):
        format_delta_badge(True, 2)
    with pytest.raises(DeltaBadgeError):
        format_delta_badge(1, float("inf"))
    with pytest.raises(DeltaBadgeError):
        format_delta_badge(1, 2, kind="bogus")
    with pytest.raises(DeltaBadgeError):
        format_delta_badge(1, 2, decimals=5)


def test_batch_html_and_markdown():
    records = format_delta_badges([
        {"metric": "accuracy", "baseline": 80, "candidate": 90},
        {"metric": "latency", "before": 100, "after": 80, "kind": "absolute",
         "unit": "ms", "higher_is_better": False},
    ])
    assert [r["label"] for r in records] == ["+12.5%", "-20.0 ms"]
    assert 'delta-badge--good' in build_badge(records[0], metric="accuracy")
    assert "accuracy" in render_badges_html(records)
    assert "| accuracy | 80.0 | 90.0 | +12.5% | good |" in render_markdown(records)
    with pytest.raises(DeltaBadgeError):
        format_delta_badges([{"metric": "GlassThorn score", "before": 1, "after": 2}])
