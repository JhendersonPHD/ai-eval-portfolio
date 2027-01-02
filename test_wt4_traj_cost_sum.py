import pytest

from wt4_traj_cost_sum import evaluate_trajectories, score_trajectory


def test_step_count_efficiency():
    assert score_trajectory(10, 5)["efficiency"] == 0.5
    assert score_trajectory(5, 5)["efficiency"] == 1.0
    assert score_trajectory(3, 5)["efficiency"] == 1.0  # capped, cannot beat ref
    assert score_trajectory(0, 0)["efficiency"] == 1.0
    assert score_trajectory(0, 3)["efficiency"] == 0.0
    assert score_trajectory(10, 5)["excess_steps"] == 5


def test_success_gates_effective_efficiency():
    r = score_trajectory(5, 5, success=False)
    assert r["efficiency"] == 1.0 and r["effective_efficiency"] == 0.0


def test_weighted_action_sequences():
    r = score_trajectory(["click", "type", "click"], ["click"],
                         weights={"click": 1.0, "type": 3.0})
    assert r["actual_steps"] == 3 and r["optimal_steps"] == 1
    assert r["actual_cost"] == 5.0 and r["optimal_cost"] == 1.0
    assert r["cost_efficiency"] == 0.2
    assert "actual_cost" not in score_trajectory(3, 1, weights={"click": 1.0})


def test_evaluate_trajectories_aggregate():
    entries, report = evaluate_trajectories(
        [(10, 5), {"actual": 4, "optimal": 4, "success": False}, (0, 0)])
    assert report["checked"] == 3
    assert report["mean_efficiency"] == pytest.approx(2.5 / 3, abs=1e-3)
    assert report["mean_effective_efficiency"] == pytest.approx(1.5 / 3, abs=1e-3)
    assert report["total_actual_steps"] == 14
    assert report["total_excess_steps"] == 5


def test_validation():
    with pytest.raises(ValueError):
        score_trajectory(-1, 3)
    with pytest.raises(ValueError):
        score_trajectory(2.5, 1)
