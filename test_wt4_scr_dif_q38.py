from wt4_scr_dif_q38 import evaluate_traces, step_hashes, unchanged_ratio


def _step(action, before, after):
    return {"action": action, "hash_before": before, "hash_after": after}


def test_known_ratio_and_runs():
    result = unchanged_ratio([
        _step("click", "a", "a"), _step("click", "a", "b"),
        _step("wait", "b", "b"), _step("wait", "b", "b"),
        _step("type", "b", "c"),
    ])
    assert result["steps"] == 5 and result["unchanged"] == 3
    assert result["unchanged_ratio"] == 0.6 and result["changed_ratio"] == 0.4
    assert result["longest_unchanged_run"] == 2
    assert result["by_action"]["wait"]["unchanged_ratio"] == 1.0
    assert result["by_action"]["click"]["unchanged"] == 1


def test_hash_list_and_aliases():
    result = unchanged_ratio(["a", "a", "b", "b", "c"])
    assert result["steps"] == 4 and result["unchanged"] == 2
    assert step_hashes({"before_hash": "x", "after_hash": "y"}) == ("x", "y")
    assert step_hashes({"action": "click"}) is None
    # steps missing one hash are skipped, not counted
    result = unchanged_ratio([{"action": "click", "hash_before": "a"},
                              _step("click", "a", "a")])
    assert result["steps"] == 1 and result["unchanged"] == 1


def test_batch_and_empty():
    entries, report = evaluate_traces([
        {"id": "t1", "steps": [_step("click", "a", "a")]},
        [_step("click", "a", "b")],
    ])
    assert report["total_steps"] == 2 and report["overall_unchanged_ratio"] == 0.5
    assert entries[0]["id"] == "t1" and entries[1]["id"] is None
    assert unchanged_ratio([])["unchanged_ratio"] == 0.0
