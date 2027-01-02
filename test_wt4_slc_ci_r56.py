import pytest

from wt4_slc_ci_r56 import (evaluate_slices, intervals_overlap,
                            slice_interval, wilson_interval)


def test_wilson_known_values():
    # 50/100 at 95%: Wilson ~ (0.404, 0.596).
    low, high = wilson_interval(50, 100)
    assert low == pytest.approx(0.4038, abs=1e-3)
    assert high == pytest.approx(0.5962, abs=1e-3)
    # All correct: low < 1, high pinned at 1.0.
    low, high = wilson_interval(10, 10)
    assert high == 1.0 and low == pytest.approx(0.7224, abs=1e-3)
    # None correct: low pinned at 0.0.
    low, high = wilson_interval(0, 10)
    assert low == 0.0 and high == pytest.approx(0.2776, abs=1e-3)
    # Empty slice: full uncertainty.
    assert wilson_interval(0, 0) == (0.0, 1.0)


def test_wilson_validation_and_monotonicity():
    with pytest.raises(ValueError):
        wilson_interval(11, 10)
    with pytest.raises(ValueError):
        wilson_interval(1, 10, z=0)
    # More data at same rate narrows the interval.
    assert wilson_interval(50, 100)[1] - wilson_interval(50, 100)[0] > \
        wilson_interval(500, 1000)[1] - wilson_interval(500, 1000)[0]


def test_slice_and_batch():
    entry = slice_interval("click", 3, 4)
    assert entry["accuracy"] == 0.75 and entry["width"] == pytest.approx(
        entry["high"] - entry["low"])
    entries, report = evaluate_slices([
        ("scroll", True), ("click", True), ("click", False),
        ("scroll", True), ("scroll", True),
    ])
    assert [e["category"] for e in entries] == ["click", "scroll"]
    assert report["schema"] == "l3-portfolio/wt4-slc-ci-r56/v1"
    assert report["checked"] == 5 and report["overall"]["successes"] == 4
    assert report["overall"]["accuracy"] == 0.8
    assert evaluate_slices([])[1]["overall"]["accuracy"] is None


def test_overlap():
    assert intervals_overlap((0.4, 0.6), (0.6, 0.8))  # touching edges
    assert not intervals_overlap((0.1, 0.2), (0.3, 0.4))
