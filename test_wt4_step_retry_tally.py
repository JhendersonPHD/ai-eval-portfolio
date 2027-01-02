import pytest

from wt4_step_retry_tally import tally_episodes, tally_retries


def test_consecutive_and_total_retries():
    steps = [("click", "submit"), ("click", "submit"), ("type", "search"),
             ("click", "submit"), ("scroll", "page")]
    r = tally_retries(steps)
    assert r["steps"] == 5 and r["unique_steps"] == 3
    assert r["retries"] == 2 and r["consecutive_retries"] == 1
    assert r["retry_rate"] == 0.4
    assert r["by_action"] == {"click": 2}
    assert r["repeated"] == {"click@submit": 3}


def test_step_input_forms_and_empty():
    assert tally_retries(["click@submit", {"action": "click", "target": "submit"}])["retries"] == 1
    empty = tally_retries([])
    assert empty["steps"] == 0 and empty["retry_rate"] == 0.0
    with pytest.raises(ValueError):
        tally_retries([42])


def test_tally_episodes_aggregate():
    entries, report = tally_episodes([
        {"id": "ep1", "steps": [("click", "a"), ("click", "a")]},
        [("type", "x")]])
    assert report["episodes"] == 2 and report["total_steps"] == 3
    assert report["total_retries"] == 1
    assert report["overall_retry_rate"] == pytest.approx(1 / 3, abs=1e-4)
    assert report["mean_retry_rate"] == 0.25
    assert entries[0]["id"] == "ep1" and entries[1]["id"] is None
