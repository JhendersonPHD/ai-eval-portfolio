import pytest

from ft7_chart_tick_nice import (
    TickError,
    format_tick,
    nice_step,
    nice_ticks,
    render_markdown,
    ticks_for_values,
)


def test_nice_step_ladder():
    assert nice_step(0.3) == 0.5 and nice_step(0.5) == 0.5
    assert nice_step(0.51) == 1.0 and nice_step(3) == 5.0
    assert nice_step(7) == 10.0 and nice_step(100) == 100.0
    with pytest.raises(TickError):
        nice_step(0)
    with pytest.raises(TickError):
        nice_step(float("nan"))


def test_nice_ticks_domain_expansion_and_labels():
    axis = nice_ticks(3, 97, max_ticks=5)
    assert axis["step"] == 20.0 and axis["lo"] == 0.0 and axis["hi"] == 100.0
    assert axis["ticks"] == [0.0, 20.0, 40.0, 60.0, 80.0, 100.0]
    assert nice_ticks(0, 1, max_ticks=5)["ticks"] == [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    assert nice_ticks(0, 1, max_ticks=5)["step"] == 0.2
    assert nice_ticks(5, 5)["hi"] > nice_ticks(5, 5)["lo"]
    with pytest.raises(TickError):
        nice_ticks(10, 1)
    with pytest.raises(TickError):
        nice_ticks(0, 1, max_ticks=1)


def test_include_zero_and_values():
    axis = nice_ticks(10, 50, include_zero=True)
    assert axis["lo"] <= 0.0 and axis["hi"] >= 50.0
    assert 0.0 in axis["ticks"]
    axis = ticks_for_values([12, 34, 97])
    assert axis["lo"] <= 12 and axis["hi"] >= 97
    assert axis["ticks"] == sorted(axis["ticks"])
    with pytest.raises(TickError):
        ticks_for_values([])
    with pytest.raises(TickError):
        ticks_for_values([1, "x"])


def test_format_tick_and_render():
    assert format_tick(0.5, 0.5) == "0.5"
    assert format_tick(20.0, 20.0) == "20"
    assert format_tick(0.25, 0.25) == "0.25"
    assert format_tick(-0.0, 1.0) == "0"
    assert "step: 20.0" in render_markdown(nice_ticks(3, 97, max_ticks=5))
