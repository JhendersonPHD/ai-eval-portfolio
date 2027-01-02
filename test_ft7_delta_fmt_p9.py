import pytest

from ft7_delta_fmt_p9 import (
    DeltaFmtError,
    format_pp_delta,
    format_pp_deltas,
    pp_delta_from_pair,
    render_markdown,
    trend_for,
)


def test_signed_text_direction_trend_tone():
    up = format_pp_delta(2.34)
    assert up["text"] == "+2.3 pp" and up["direction"] == "up"
    assert up["trend"] == "improving" and up["tone"] == "good"
    assert up["arrow"] == "\u25b2"
    down = format_pp_delta(-1.0, higher_is_better=False)
    assert down["text"] == "-1.0 pp" and down["direction"] == "down"
    assert down["trend"] == "improving" and down["tone"] == "good"
    assert trend_for(3.0, higher_is_better=False) == "worsening"


def test_flat_on_rounded_zero_and_epsilon():
    assert format_pp_delta(0.04)["direction"] == "flat"
    assert format_pp_delta(0.04)["text"] == "0.0 pp"
    assert format_pp_delta(0.4, epsilon=0.5)["direction"] == "flat"
    assert format_pp_delta(0.6, epsilon=0.5)["direction"] == "up"
    assert format_pp_delta(0)["tone"] == "neutral"


def test_pair_batch_and_markdown():
    record = pp_delta_from_pair(82.0, 84.5)
    assert record["text"] == "+2.5 pp" and record["delta"] == pytest.approx(2.5)
    records = format_pp_deltas([1.0, -2.0, 0.0])
    assert [r["text"] for r in records] == ["+1.0 pp", "-2.0 pp", "0.0 pp"]
    assert "| `+1.0 pp` | up | improving | good |" in render_markdown(records)


def test_decimals_and_validation():
    assert format_pp_delta(1.005, decimals=2)["text"] == "+1.01 pp"  # half-up
    assert format_pp_delta(2.5, decimals=0)["text"] == "+3 pp"  # half-up
    with pytest.raises(DeltaFmtError):
        format_pp_delta(float("nan"))
    with pytest.raises(DeltaFmtError):
        format_pp_delta(1.0, decimals=5)
    with pytest.raises(DeltaFmtError):
        format_pp_delta(1.0, epsilon=-0.1)
    with pytest.raises(DeltaFmtError):
        format_pp_deltas("1.0")
