import pytest

from wt4_traj_loop_v2 import (action_triple, check_trajectories,
                              find_triple_loops, triple_loop_report)

CLICK = ("click", 10.0, 20.0)
SCROLL = ("scroll", 0.0, 100.0)


def test_period_one_stuck_and_period_two_ping_pong():
    loops = find_triple_loops([CLICK] * 4)
    assert loops == [{"period": 1, "repeats": 4, "start": 0, "end": 4,
                      "triples": [["click", 10.0, 20.0]]}]
    loops = find_triple_loops([CLICK, SCROLL] * 3)
    assert loops[0]["period"] == 2 and loops[0]["repeats"] == 3
    assert loops[0]["start"] == 0 and loops[0]["end"] == 6
    assert find_triple_loops([CLICK, SCROLL, ("type", 1, 2)]) == []


def test_dict_extraction_and_report():
    trace = [{"action": "click", "x": 10, "y": 20},
             {"type": "click", "point": {"x": 10, "y": 20}},
             {"name": "click", "coords": (10, 20)}]
    assert action_triple(trace[1]) == CLICK
    report = triple_loop_report(trace)
    assert report["has_loop"] and report["max_consecutive"] == 3
    assert report["unique_triples"] == 1 and report["repeat_fraction"] == 0.6667
    assert report["loop_steps"] == 3
    assert triple_loop_report([])["repeat_fraction"] == 0.0


def test_batch_and_validation():
    entries, report = check_trajectories([[CLICK, CLICK], [SCROLL]])
    assert report["checked"] == 2 and report["looped"] == 1
    assert report["mean_repeat_fraction"] == 0.25
    assert len(entries) == 2
    with pytest.raises(ValueError):
        action_triple({"action": "click"})
    with pytest.raises(ValueError):
        action_triple(("click", "x", 20))
    with pytest.raises(ValueError):
        find_triple_loops([CLICK], min_repeats=0)
