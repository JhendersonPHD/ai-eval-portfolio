import pytest

from wt4_bmk_dlt_r57 import compare_metric, compare_snapshots


def test_regression_and_improvement():
    r = compare_metric("hit_rate", (90, 100), (70, 100))
    assert r["flag"] == "regression" and r["delta"] == pytest.approx(-0.2)
    assert r["p"] < 0.05 and r["z"] < 0
    r = compare_metric("hit_rate", (70, 100), (90, 100))
    assert r["flag"] == "improvement" and r["z"] > 0


def test_flat_and_min_delta():
    # Small drop, not significant.
    assert compare_metric("m", (50, 100), (48, 100))["flag"] == "flat"
    # Significant but below min_delta -> flat.
    r = compare_metric("m", (500, 1000), (495, 1000), min_delta=0.01)
    assert r["flag"] == "flat"
    # Identical proportions: z=0, p=1.
    r = compare_metric("m", (50, 100), (50, 100))
    assert r["z"] == 0.0 and r["p"] == 1.0 and r["flag"] == "flat"
    # Degenerate both-perfect: se=0 path.
    assert compare_metric("m", (10, 10), (10, 10))["flag"] == "flat"


def test_insufficient_and_dict_entries():
    r = compare_metric("m", {"successes": 5, "n": 10}, (0, 0))
    assert r["flag"] == "insufficient" and r["delta"] is None
    assert r["base_accuracy"] == 0.5 and r["candidate_accuracy"] is None
    with pytest.raises(ValueError):
        compare_metric("m", (11, 10), (1, 10))


def test_snapshot_report():
    report = compare_snapshots(
        {"hit_rate": (90, 100), "scroll_rate": (50, 100)},
        {"hit_rate": (70, 100), "scroll_rate": (52, 100), "new_metric": (1, 10)},
    )
    assert report["schema"] == "l3-portfolio/wt4-bmk-dlt-r57/v1"
    assert report["metrics"] == 3
    assert report["flags"] == {"regression": 1, "improvement": 0, "flat": 1,
                               "insufficient": 1}
    assert [e["metric"] for e in report["entries"]] == [
        "hit_rate", "new_metric", "scroll_rate"]
