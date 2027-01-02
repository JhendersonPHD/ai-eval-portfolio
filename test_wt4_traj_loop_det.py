import pytest

from wt4_traj_loop_det import (check_trajectories, check_trajectory,
                               find_loops, has_loop, max_consecutive_identical)


def test_period_one_and_multi_action_loops():
    assert find_loops(["click", "click", "click"]) == [
        {"period": 1, "pattern": ["click"], "start": 0, "repeats": 3, "end": 3}]
    loops = find_loops(["a", "b", "a", "b", "a", "b", "c"])
    assert loops == [{"period": 2, "pattern": ["a", "b"], "start": 0,
                      "repeats": 3, "end": 6}]
    assert has_loop(["a", "b", "a", "b"]) is True
    assert has_loop(["a", "b", "c", "a"]) is False  # repeat but not back-to-back
    assert find_loops(["a", "b", "a", "b"], min_repeats=3) == []


def test_non_overlapping_and_max_period():
    loops = find_loops(["x", "x", "y", "y", "y"])
    assert [(l["pattern"], l["start"], l["repeats"]) for l in loops] == [
        (["x"], 0, 2), (["y"], 2, 3)]
    assert find_loops(["a", "b", "c", "a", "b", "c"], max_period=2) == []
    assert find_loops(["a", "b", "c", "a", "b", "c"], max_period=3)[0]["period"] == 3


def test_dict_actions_and_consecutive_run():
    assert has_loop([{"type": "click", "x": 1}, {"x": 1, "type": "click"}]) is True
    assert max_consecutive_identical(["a", "a", "b", "b", "b", "a"]) == 3
    assert max_consecutive_identical([]) == 0
    with pytest.raises(ValueError):
        find_loops("clickclick")
    with pytest.raises(ValueError):
        find_loops(["a", "a"], min_repeats=0)


def test_check_trajectory_report():
    entry = check_trajectory(["click", "click", "type"])
    assert entry["has_loop"] is True and entry["loop_fraction"] == pytest.approx(2 / 3, abs=1e-4)
    assert entry["distinct_actions"] == 2
    entries, report = check_trajectories([["a", "b"], ["a", "a"]])
    assert report["checked"] == 2 and report["looping"] == 1
    assert report["loop_rate"] == 0.5
    assert check_trajectories([])[1]["loop_rate"] == 0.0
