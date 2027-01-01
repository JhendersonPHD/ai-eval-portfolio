import pytest

from ft7_card_grid_even import (
    DEFAULT_BREAKPOINTS,
    GridError,
    check_grid,
    check_grids,
    is_orphan,
    last_row_size,
    render_markdown,
    suggest_fix,
    validate_grid_counts,
)


def test_orphan_detection_across_breakpoints():
    assert is_orphan(7, 3) and is_orphan(7, 2) and not is_orphan(7, 4)
    assert is_orphan(5, 4) and is_orphan(5, 2) and not is_orphan(5, 3)
    assert not is_orphan(1, 3)  # single card is not an orphan
    assert not is_orphan(0, 3) and not is_orphan(6, 3) and not is_orphan(8, 4)
    assert last_row_size(7, 3) == 1 and last_row_size(6, 3) == 0
    assert last_row_size(0, 4) == 0


def test_check_grid_and_fixes():
    result = check_grid(7, 3)
    assert result["orphan"] and not result["ok"] and result["rows"] == 3
    assert result["last_row"] == 1
    assert [f["action"] for f in result["fixes"]] == ["add", "remove", "span"]
    assert result["fixes"][0]["count"] == 2
    assert check_grid(6, 3)["fixes"] == [] and check_grid(6, 3)["ok"]
    assert suggest_fix(5, 4)[0] == {
        "action": "add", "count": 3,
        "detail": "add 3 placeholder card(s) to fill the row"}
    with pytest.raises(GridError):
        check_grid(-1, 3)
    with pytest.raises(GridError):
        check_grid(3, 0)
    with pytest.raises(GridError):
        check_grid(True, 3)


def test_breakpoint_batch_and_markdown():
    assert DEFAULT_BREAKPOINTS == (2, 3, 4)
    results = check_grids(7)
    assert [(r["columns"], r["orphan"]) for r in results] == [
        (2, True), (3, True), (4, False)]
    md = render_markdown(results)
    assert "[ORPHAN] count=7 columns=3" in md and "[OK] count=7 columns=4" in md
    with pytest.raises(GridError):
        check_grids(7, ())


def test_validate_multiple_counts():
    out = validate_grid_counts([6, 7, -1])
    assert [r["ok"] for r in out] == [True, False, False]
    assert out[2]["errors"] and out[1]["results"][0]["columns"] == 2
    with pytest.raises(GridError):
        validate_grid_counts(6)
