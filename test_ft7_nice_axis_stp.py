import pytest

from ft7_nice_axis_stp import (
    NiceAxisError,
    format_tick,
    is_nice_interval,
    nice_interval,
    plan_axis,
    render_markdown,
    ticks_for_interval,
)


def test_nice_interval_picks_2_5_rung_when_2_too_dense_and_5_too_sparse():
    # span 9, max 5 ticks: 1->10, 2->6, 2.5->5 (fits), 5->3.
    assert nice_interval(9.0, max_ticks=5) == 2.5
    # Without the 2.5 rung the same span falls through to 5.
    assert nice_interval(9.0, max_ticks=5, allow_2_5=False) == 5.0


def test_nice_interval_scales_with_magnitude_and_rejects_bad_input():
    assert nice_interval(0.09, max_ticks=5) == 0.025
    assert nice_interval(900.0, max_ticks=5) == 250.0
    assert nice_interval(3.0, max_ticks=5) == 1.0
    with pytest.raises(NiceAxisError):
        nice_interval(0.0)
    with pytest.raises(NiceAxisError):
        nice_interval(-4.0)
    with pytest.raises(NiceAxisError):
        nice_interval(10.0, max_ticks=1)
    with pytest.raises(NiceAxisError):
        nice_interval(float("inf"))


def test_is_nice_interval():
    assert is_nice_interval(2.5) and is_nice_interval(0.25) and is_nice_interval(25)
    assert not is_nice_interval(2.5, allow_2_5=False)
    assert not is_nice_interval(3.0) and not is_nice_interval(0.3)
    assert not is_nice_interval(0) and not is_nice_interval(-2) and not is_nice_interval("2")


def test_ticks_for_interval_snaps_outward_and_formats():
    assert ticks_for_interval(0.3, 8.7, 2.5) == [0.0, 2.5, 5.0, 7.5, 10.0]
    assert ticks_for_interval(-1.2, 1.2, 1.0) == [-2.0, -1.0, 0.0, 1.0, 2.0]
    assert format_tick(2.5, 2.5) == "2.5"
    assert format_tick(0.25, 0.25) == "0.25"
    assert format_tick(-0.0, 1.0) == "0"
    with pytest.raises(NiceAxisError):
        ticks_for_interval(0, 1, 3.0)
    with pytest.raises(NiceAxisError):
        ticks_for_interval(2, 1, 1.0)


def test_plan_axis_respects_budget_and_labels_match_ticks():
    plan = plan_axis(0.3, 8.7, max_ticks=5)
    assert plan["interval"] == 2.5
    assert plan["lo"] == 0.0 and plan["hi"] == 10.0
    assert len(plan["ticks"]) <= plan["max_ticks"]
    assert plan["labels"] == ["0", "2.5", "5", "7.5", "10"]
    assert "interval: `2.5`" in render_markdown(plan)
    # Zero-length domain: single tick, no crash.
    point = plan_axis(4.0, 4.0)
    assert point["ticks"] == [4.0] and point["labels"] == ["4"]
