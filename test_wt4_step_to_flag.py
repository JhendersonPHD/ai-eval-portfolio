import pytest

from wt4_step_to_flag import (classify_step, is_wrong_click, step_latency_ms,
                              tag_episode, tag_episodes)


def test_timeout_boundary_and_seconds():
    assert classify_step({"latency_ms": 1000}, timeout_ms=1000)["tag"] == "ok"
    assert classify_step({"latency_ms": 1001}, timeout_ms=1000)["tag"] == "timeout"
    assert classify_step({"duration_s": 1.5}, timeout_ms=1000)["tag"] == "timeout"
    assert classify_step({"status": "timed_out"})["tag"] == "timeout"
    assert step_latency_ms({"latency_ms": 5}) == 5.0
    assert step_latency_ms({"action": "click"}) is None


def test_wrong_click_signals_and_combined():
    assert classify_step({"hit": False})["tag"] == "wrong_click"
    assert classify_step({"outcome": "miss"})["tag"] == "wrong_click"
    assert classify_step({"latency_ms": 2000, "hit": False},
                         timeout_ms=1000)["tag"] == "timeout_wrong_click"
    assert classify_step({"aborted": True})["tag"] == "aborted"
    assert classify_step({"hit": True, "latency_ms": 10})["tag"] == "ok"
    assert is_wrong_click({"clicked_target": False})
    assert not is_wrong_click({"hit": True})


def test_episode_first_non_ok_wins():
    episode = [{"latency_ms": 10, "hit": True},
               {"latency_ms": 2000}, {"hit": False}]
    tagged = tag_episode(episode, timeout_ms=1000)
    assert tagged["tag"] == "timeout" and tagged["aborted"]
    assert tagged["counts"] == {"ok": 1, "timeout": 1, "wrong_click": 1,
                                "timeout_wrong_click": 0, "aborted": 0}
    assert tag_episode({"steps": [{"hit": True}]})["tag"] == "ok"


def test_batch_report_and_validation():
    results, report = tag_episodes([[{"hit": True}], [{"hit": False}]], timeout_ms=1000)
    assert report["checked"] == 2 and report["aborted"] == 1
    assert report["counts"]["ok"] == 1 and report["counts"]["wrong_click"] == 1
    assert len(results) == 2
    with pytest.raises(ValueError):
        classify_step({"latency_ms": 1}, timeout_ms=0)
    with pytest.raises(ValueError):
        classify_step({"latency_ms": -1})
    with pytest.raises(ValueError):
        tag_episode({"no_steps": []})
