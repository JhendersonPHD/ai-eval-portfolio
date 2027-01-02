import pytest

from wt4_act_edit_dist import (check_trace, check_traces, edit_alignment,
                               edit_distance, normalized_edit_distance,
                               trace_similarity)

REF = ["click", "type", "submit"]


def test_identical_empty_and_disjoint():
    assert edit_distance(REF, REF) == 0
    assert edit_distance([], []) == 0
    assert edit_distance([], REF) == 3
    assert edit_distance(REF, []) == 3
    assert edit_distance(["a", "b"], ["c", "d"]) == 2
    assert normalized_edit_distance([], []) == 0.0
    assert normalized_edit_distance([], REF) == 1.0
    assert trace_similarity(REF, REF) == 1.0


def test_insert_delete_substitute_costs():
    assert edit_distance(["click", "submit"], REF) == 1  # insert type
    assert edit_distance(["click", "type", "submit", "logout"], REF) == 1  # delete
    assert edit_distance(["click", "type", "send"], REF) == 1  # substitute
    assert edit_distance(["type", "click", "submit"], REF) == 2  # swap = 2 subs
    assert normalized_edit_distance(["click", "submit"], REF) == pytest.approx(1 / 3)
    assert trace_similarity(["click", "submit"], REF) == pytest.approx(2 / 3)


def test_dict_actions_canonical_equality():
    a = [{"type": "click", "target": "ok", "x": 1}]
    b = [{"x": 1, "target": "ok", "type": "click"}]  # key order irrelevant
    assert edit_distance(a, b) == 0
    assert edit_distance([{"type": "click", "x": 1}], [{"type": "click", "x": 2}]) == 1
    assert edit_distance([{"type": "click", "x": 1}], [{"type": "click", "x": "1"}]) == 1


def test_alignment_reconstructs_both_traces():
    ops = edit_alignment(["click", "send"], REF)
    assert [o["agent"] for o in ops if o["agent"] is not None] == ["click", "send"]
    assert [o["reference"] for o in ops if o["reference"] is not None] == REF
    assert sum(1 for o in ops if o["op"] != "match") == edit_distance(["click", "send"], REF)
    assert edit_alignment(REF, REF) == [
        {"op": "match", "agent": a, "reference": a} for a in REF]


def test_bad_inputs_and_report():
    with pytest.raises(ValueError):
        edit_distance("click", REF)  # bare string rejected
    with pytest.raises(ValueError):
        edit_distance(REF, None)
    entries, report = check_traces([(REF, REF), (["click", "submit"], REF)],
                                   max_normalized=0.5)
    assert report["checked"] == 2 and report["exact"] == 1
    assert report["pass_rate"] == 1.0 and report["mean_distance"] == 0.5
    assert entries[1]["normalized"] == pytest.approx(0.3333, abs=1e-4)
    assert check_trace(REF, REF)["exact"] is True
    assert check_traces([])[1]["mean_similarity"] == 0.0
