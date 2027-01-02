import pytest

from wt4_scroll_cov_ratio import coverage_ratio, scroll_coverage

VH, PH = 100, 1000


def test_single_viewport_and_empty():
    assert coverage_ratio([0], VH, PH) == 0.1
    assert coverage_ratio([], VH, PH) == 0.0
    assert scroll_coverage([], VH, PH)["visited_px"] == 0.0


def test_overlapping_intervals_union_not_sum():
    r = scroll_coverage([0, 50, 100], VH, PH)
    assert r["visited_px"] == 200.0 and r["coverage_ratio"] == 0.2


def test_full_coverage_and_offset_clamping():
    assert coverage_ratio([0, 100, 200, 300, 400, 500, 600, 700, 800, 900], VH, PH) == 1.0
    assert coverage_ratio([99999], VH, PH) == 0.1  # clamped to 900
    assert coverage_ratio([-50], VH, PH) == 0.1    # clamped to 0


def test_page_smaller_than_viewport():
    assert coverage_ratio([0], 1000, 500) == 1.0
    assert scroll_coverage([0], 1000, 500)["max_offset"] == 0.0


def test_validation():
    with pytest.raises(ValueError):
        scroll_coverage([0], 0, PH)
    with pytest.raises(ValueError):
        scroll_coverage([0], VH, -1)
    with pytest.raises(ValueError):
        scroll_coverage(["top"], VH, PH)
