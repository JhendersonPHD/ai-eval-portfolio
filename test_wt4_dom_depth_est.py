import pytest

from wt4_dom_depth_est import (compute_depths, depth_error_correlation,
                               profile_depth, subtree_sizes)

TREE = {"id": "root", "children": [
    {"id": "a", "children": [{"id": "a1"}, {"id": "a2", "children": [{"id": "a2x"}]}]},
    {"id": "b"}]}


def test_compute_depths_and_subtree_sizes():
    assert compute_depths(TREE) == {"root": 0, "a": 1, "a1": 2, "a2": 2,
                                    "a2x": 3, "b": 1}
    sizes = subtree_sizes(TREE)
    assert sizes == {"root": 6, "a": 4, "a1": 1, "a2": 2, "a2x": 1, "b": 1}


def test_profile_buckets_and_correlation():
    records = [("root", False), ("a", False), ("a1", True), ("a2x", True)]
    report = profile_depth(TREE, records)
    assert report["nodes"] == 6 and report["max_depth"] == 3
    by_depth = {b["depth"]: b for b in report["depth_buckets"]}
    assert by_depth[0]["error_rate"] == 0.0
    assert by_depth[2]["error_rate"] == 1.0
    assert by_depth[3]["error_rate"] == 1.0
    assert report["correlation"] == pytest.approx(0.8944, abs=1e-3)
    assert report["largest_subtree"] == "root"


def test_correlation_numeric_and_constant():
    depths = compute_depths(TREE)
    assert depth_error_correlation([("a1", 0.5), ("b", 0.5)], depths) == 0.0
    assert depth_error_correlation([("a1", 1.0)], depths) == 0.0
    with pytest.raises(ValueError):
        depth_error_correlation([("nope", True)], depths)


def test_validation_and_no_records():
    with pytest.raises(ValueError):
        compute_depths({"id": "x", "children": [{"id": "x"}]})
    with pytest.raises(ValueError):
        compute_depths({"children": []})
    report = profile_depth(TREE)
    assert report["correlation"] is None
    assert all(b["error_rate"] is None for b in report["depth_buckets"])
