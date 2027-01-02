import pytest

from wt4_step_bud_r54 import (efficiency_curve, evaluate_episodes, parse_episode,
                              success_under_k)

EPISODES = [
    {"success": True, "steps": 2},
    {"success": True, "steps": 5},
    {"success": False, "steps": 3},
    (True, 10),
]


def test_parse_and_under_k():
    assert parse_episode({"success": True, "steps": 1}) == (True, 1)
    assert parse_episode((False, 0)) == (False, 0)
    assert success_under_k(EPISODES, 2) == pytest.approx(0.25)
    assert success_under_k(EPISODES, 5) == pytest.approx(0.5)
    assert success_under_k(EPISODES, 10) == pytest.approx(0.75)
    assert success_under_k([], 5) == 0.0
    with pytest.raises(ValueError):
        parse_episode({"success": True, "steps": -1})
    with pytest.raises(ValueError):
        parse_episode({"success": 1, "steps": 1})


def test_curve():
    assert efficiency_curve(EPISODES, budgets=(1, 3, 10)) == \
        {"1": 0.0, "3": 0.25, "10": 0.75}
    with pytest.raises(ValueError):
        efficiency_curve(EPISODES, budgets=())


def test_evaluate():
    report = evaluate_episodes(EPISODES, budgets=(2, 10))
    assert report["checked"] == 4
    assert report["success_rate"] == pytest.approx(0.75)
    assert report["mean_success_steps"] == pytest.approx(17 / 3)
    assert report["curve"] == {"2": 0.25, "10": 0.75}
    assert report["auc"] == pytest.approx(0.5)
    assert evaluate_episodes([])["success_rate"] == 0.0
