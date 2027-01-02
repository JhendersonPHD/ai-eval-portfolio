import pytest

from ft7_grid_col_plan import (
    GridColPlanError,
    columns_for_viewport,
    plan_grid,
    render_css,
    render_markdown,
)


def test_balanced_choice_per_breakpoint():
    plan = plan_grid(6)
    assert plan["plans"]["mobile"]["columns"] == 1
    assert plan["plans"]["tablet"]["columns"] == 2
    assert plan["plans"]["desktop"]["columns"] == 3  # divides evenly, not 4
    assert plan["plans"]["desktop"]["rows"] == 2
    assert plan["plans"]["desktop"]["last_row"] == 0
    plan7 = plan_grid(7)
    assert plan7["plans"]["desktop"]["columns"] == 4  # no divisor; largest
    assert plan7["plans"]["desktop"]["last_row"] == 3
    assert plan_grid(0)["plans"]["desktop"]["rows"] == 0
    assert columns_for_viewport(375, 6) == 1
    assert columns_for_viewport(900, 6) == 2
    assert columns_for_viewport(1440, 6) == 3


def test_width_cap_and_validation():
    # 320px viewport cannot afford 280px cards in 2 columns.
    plan = plan_grid(4, breakpoints={"narrow": {"viewport": 320, "max_cols": 4}})
    assert plan["plans"]["narrow"]["affordable_max"] == 1
    assert plan["plans"]["narrow"]["columns"] == 1
    with pytest.raises(GridColPlanError):
        plan_grid(-1)
    with pytest.raises(GridColPlanError):
        plan_grid(3, min_card_width=0)
    css = render_css(plan_grid(6))
    assert "repeat(1, 1fr)" in css and "repeat(3, 1fr)" in css
    assert "| desktop | 1440 | 3 | 2 | 0 |" in render_markdown(plan_grid(6))
