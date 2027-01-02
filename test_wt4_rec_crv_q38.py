import pytest

from wt4_rec_crv_q38 import recall_at, recall_curve, tolerance_for_recall

# distances: 0, 5, 10, 20, 100 px
PAIRS = [((0, 0), (0, 0)), ((3, 4), (0, 0)), ((6, 8), (0, 0)),
         ((12, 16), (0, 0)), ((60, 80), (0, 0))]


def test_curve_known_hit_rates():
    curve, report = recall_curve(PAIRS)
    by_tol = {p["tolerance_px"]: p["hit_rate"] for p in curve}
    assert by_tol[0] == 0.2 and by_tol[5] == 0.4 and by_tol[10] == 0.6
    assert by_tol[20] == 0.8 and by_tol[50] == 0.8 and by_tol[100] == 1.0
    assert report["checked"] == 5 and report["mean_pixel_distance"] == 27.0
    assert report["max_pixel_distance"] == 100.0
    # curve is monotone non-decreasing
    rates = [p["hit_rate"] for p in curve]
    assert rates == sorted(rates)


def test_recall_at_and_tolerance_for_recall():
    assert recall_at(PAIRS, 10) == 0.6
    assert recall_at(PAIRS, 9) == 0.4  # boundary: 10px distance excluded
    assert tolerance_for_recall(PAIRS, 0.6) == 10.0
    assert tolerance_for_recall(PAIRS, 1.0) == 100.0
    assert tolerance_for_recall(PAIRS, 0.9, tolerances=(0, 5, 10)) is None
    with pytest.raises(ValueError):
        tolerance_for_recall(PAIRS, 1.5)


def test_custom_ladder_sorted_and_empty():
    curve, report = recall_curve(PAIRS, tolerances=(20, 0, 20))
    assert [p["tolerance_px"] for p in curve] == [0.0, 20.0]
    assert report["checked"] == 5
    curve, report = recall_curve([], tolerances=(0, 10))
    assert all(p["hit_rate"] == 0.0 for p in curve)
    assert report["mean_pixel_distance"] == 0.0
    with pytest.raises(ValueError):
        recall_curve(PAIRS, tolerances=())
    with pytest.raises(ValueError):
        recall_curve(PAIRS, tolerances=(-1,))
