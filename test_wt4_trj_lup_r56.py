import pytest

from wt4_trj_lup_r56 import (actions_match, find_loops, has_loop,
                             normalize_action, summarize)

CLICK = ("click", 100, 100)
SCROLL = ("scroll", 200)


def test_normalize_forms():
    assert normalize_action({"action": "click", "x": 1, "y": 2}) == ("click", 1.0, 2.0)
    assert normalize_action({"type": "scroll", "amount": -50}) == ("scroll", "up", -50.0)
    assert normalize_action({"action": "scroll", "amount": 50, "direction": "down"}) == ("scroll", "down", 50.0)
    assert normalize_action(("scroll", "up", -10)) == ("scroll", "up", -10.0)
    assert normalize_action({"action": "type", "text": "x"}) is None
    assert normalize_action(("wait", 1)) is None
    with pytest.raises(ValueError):
        normalize_action({"action": "click", "x": 1})  # missing y


def test_tolerant_click_matching():
    assert actions_match(("click", 100.0, 100.0), ("click", 105.0, 100.0))
    assert not actions_match(("click", 100.0, 100.0), ("click", 109.0, 100.0))
    assert actions_match(("scroll", "down", 200.0), ("scroll", "down", 200.0))
    assert not actions_match(("scroll", "down", 200.0), ("scroll", "up", 200.0))


def test_period1_and_period2_loops():
    spans = find_loops([CLICK] * 4)
    assert spans == [{"start": 0, "end": 4, "period": 1, "repeats": 4,
                      "pattern": [("click", 100.0, 100.0)]}]
    spans = find_loops([CLICK, SCROLL, CLICK, SCROLL, CLICK, SCROLL])
    assert len(spans) == 1 and spans[0]["period"] == 2 and spans[0]["repeats"] == 3
    assert spans[0]["start"] == 0 and spans[0]["end"] == 6
    # Near-duplicate clicks within tolerance still form a loop.
    assert has_loop([("click", 100, 100), ("click", 103, 102), ("click", 100, 100)])


def test_breaks_and_min_repeats():
    assert find_loops([CLICK, ("type", "x"), CLICK]) == []  # breaker splits run
    assert find_loops([CLICK, CLICK], min_repeats=3) == []
    assert find_loops([CLICK, SCROLL], min_repeats=2) == []  # one cycle only
    assert find_loops([]) == [] and not has_loop([])


def test_summarize():
    report = summarize([[CLICK, CLICK], [("type", "x")]])
    assert report["schema"] == "l3-portfolio/wt4-trj-lup-r56/v1"
    assert report["traces_checked"] == 2 and report["traces_with_loop"] == 1
    assert report["loop_rate"] == 0.5 and report["total_spans"] == 1
    assert summarize([])["loop_rate"] == 0.0
