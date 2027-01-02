import pytest

from wt4_scroll_dir_ok import (check_scroll, check_scrolls,
                               direction_matches, parse_scroll,
                               scroll_direction, step_in_band, step_ratio)


def test_parse_and_direction():
    assert parse_scroll(120) == ("vertical", 120.0)
    assert parse_scroll({"axis": "horizontal", "delta": -3}) == ("horizontal", -3.0)
    assert parse_scroll((5, -2)) == ("horizontal", 5.0)  # dominant axis
    assert parse_scroll((2, -2)) == ("vertical", -2.0)  # tie -> vertical
    assert scroll_direction(120) == "down"
    assert scroll_direction(-120) == "up"
    assert scroll_direction({"axis": "horizontal", "delta": 1}) == "right"
    assert scroll_direction(0) == "none"
    assert scroll_direction(5, deadzone=10) == "none"
    with pytest.raises(ValueError):
        parse_scroll({"axis": "diagonal", "delta": 1})
    with pytest.raises(ValueError):
        parse_scroll("down")


def test_direction_and_step_band():
    assert direction_matches(100, 120) is True
    assert direction_matches(-100, 120) is False
    assert direction_matches({"axis": "horizontal", "delta": 100}, 120) is False
    assert step_ratio(60, 120) == 0.5
    assert step_ratio(120, 0) is None
    assert step_in_band(60, 120) is True  # lower bound inclusive
    assert step_in_band(240, 120) is True  # upper bound inclusive
    assert step_in_band(59, 120) is False
    assert step_in_band(0, 0) is True
    assert step_in_band(1, 0) is False


def test_check_scroll_and_report():
    assert check_scroll(100, 120)["passes"] is True
    entry = check_scroll(-100, 120)
    assert entry["passes"] is False and entry["direction_ok"] is False
    assert entry["step_ok"] is True and entry["ratio"] == pytest.approx(0.8333, abs=1e-4)
    entries, report = check_scrolls([(100, 120), (-100, 120), (0, 0)])
    assert report["checked"] == 3 and report["passed"] == 2
    assert report["direction_rate"] == pytest.approx(0.6667, abs=1e-4)
    assert report["mean_ratio"] == pytest.approx(0.8333, abs=1e-4)
    assert check_scrolls([])[1]["mean_ratio"] is None
