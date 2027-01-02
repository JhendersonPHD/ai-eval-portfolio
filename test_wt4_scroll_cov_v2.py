import pytest

from wt4_scroll_cov_v2 import (depth_fraction, scroll_depth_coverage,
                               scroll_depth_report, scrollable_height)

VH, PH = 500, 2000  # scrollable height 1500


def test_no_scroll_and_full_scroll():
    report = scroll_depth_coverage([0], VH, PH)
    assert report["coverage_ratio"] == 0.0 and report["depth_fraction"] == 0.0
    assert report["gaps"] == [[500.0, 2000.0]]
    full = scroll_depth_coverage([0, 500, 1000, 1500], VH, PH)
    assert full["coverage_ratio"] == 1.0 and full["depth_fraction"] == 1.0
    assert full["gaps"] == []


def test_partial_scroll_measures_only_beyond_first_viewport():
    report = scroll_depth_coverage([100], VH, PH)
    # union [100, 600) intersects scrollable [500, 2000) in 100px
    assert report["coverage_ratio"] == pytest.approx(100 / 1500, abs=1e-3)
    assert report["depth_fraction"] == pytest.approx(100 / 1500, abs=1e-3)
    assert report["visited_px"] == 500.0
    assert scrollable_height(PH, VH) == 1500.0


def test_dict_entries_gaps_and_batch():
    trace = [{"scroll_y": 0}, {"scroll_top": 1000}]
    report = scroll_depth_coverage(trace, VH, PH)
    assert report["coverage_ratio"] == pytest.approx(500 / 1500, abs=1e-3)
    assert report["gaps"] == [[500.0, 1000.0], [1500.0, 2000.0]]
    assert depth_fraction(trace, VH, PH) == pytest.approx(1000 / 1500, abs=1e-3)
    batch = scroll_depth_report([[0], [0, 500, 1000, 1500]], VH, PH)
    assert batch["checked"] == 2 and batch["mean_coverage"] == 0.5
    assert batch["min_coverage"] == 0.0 and batch["max_coverage"] == 1.0


def test_page_fits_viewport_and_validation():
    assert scroll_depth_coverage([0], 2000, 2000)["coverage_ratio"] == 1.0
    assert scrollable_height(400, 500) == 0.0
    with pytest.raises(ValueError):
        scroll_depth_coverage([0], 0, PH)
    with pytest.raises(ValueError):
        scroll_depth_coverage([{"action": "scroll"}], VH, PH)
    assert scroll_depth_coverage([99999], VH, PH)["depth_fraction"] == 1.0
