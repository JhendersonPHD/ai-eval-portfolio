import pytest

from wt4_r0905_traj_diff import compare_trajectories, diff_trajectories


def test_identical_and_empty():
    r = diff_trajectories(["click", "scroll"], ["click", "scroll"])
    assert r["lcs_length"] == 2 and r["score"] == 1.0
    assert r["first_divergence"] is None
    assert all(op["op"] == "match" for op in r["ops"])
    r = diff_trajectories([], [])
    assert r["score"] == 1.0 and r["recall"] == 1.0 and r["ops"] == []


def test_insertion_and_deletion():
    r = diff_trajectories(["click", "type", "submit"],
                          ["click", "scroll", "type", "submit"])
    assert r["lcs_length"] == 3 and r["recall"] == 1.0
    assert r["precision"] == pytest.approx(3 / 4)
    assert r["first_divergence"] == 1 and r["ops"][1]["op"] == "insert"
    r = diff_trajectories(["click", "type", "submit"], ["click", "submit"])
    assert r["ops"][1]["op"] == "delete" and r["precision"] == 1.0
    assert r["recall"] == pytest.approx(2 / 3)


def test_reorder_keeps_lcs():
    r = diff_trajectories(["a", "b", "c"], ["c", "b", "a"])
    assert r["lcs_length"] == 1 and r["score"] == pytest.approx(1 / 3)


def test_dict_actions_normalized():
    r = diff_trajectories(
        [{"action": "click", "x": 1, "y": 2}, {"type": "scroll", "amount": 100}],
        [{"action": "click", "x": 1, "y": 2}, {"type": "scroll", "amount": 100}],
    )
    assert r["score"] == 1.0
    r = diff_trajectories([{"action": "click", "x": 1, "y": 2}],
                          [{"action": "click", "x": 9, "y": 2}])
    assert r["lcs_length"] == 0


def test_batch_report():
    entries, report = compare_trajectories([
        (["click"], ["click"]), (["click"], ["scroll"]),
    ])
    assert report["checked"] == 2 and report["exact_rate"] == 0.5
    assert report["mean_score"] == pytest.approx(0.5)
    assert entries[1]["first_divergence"] == 0
