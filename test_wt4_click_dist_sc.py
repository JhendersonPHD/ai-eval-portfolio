import math

import pytest

from wt4_click_dist_sc import (box_center, center_distance,
                               check_click_distance, check_click_distances,
                               distance_score, normalized_center_distance)

BOX = (10, 10, 20, 20)  # center (15, 15), diagonal sqrt(200)


def test_center_and_raw_distance():
    assert box_center(BOX) == (15.0, 15.0)
    assert box_center((20, 20, 10, 10)) == (15.0, 15.0)  # inverted normalised
    assert center_distance((15, 15), BOX) == 0.0
    assert center_distance((18, 19), BOX) == 5.0  # 3-4-5


def test_normalized_by_box_diagonal():
    assert normalized_center_distance((15, 15), BOX) == 0.0
    assert normalized_center_distance((18, 19), BOX) == pytest.approx(5 / math.sqrt(200))
    # One full box diagonal away -> 1.0; beyond -> > 1 (score clamps to 0).
    assert normalized_center_distance((15 + math.sqrt(200), 15), BOX) == pytest.approx(1.0)
    assert distance_score((15, 15), BOX) == 1.0
    assert distance_score((100, 100), BOX) == 0.0


def test_normalized_by_image_diagonal():
    # 3-4-5 image: diagonal 5; 3px from center -> 0.6.
    assert normalized_center_distance((18, 15), BOX, width=3, height=4) == pytest.approx(0.6)
    assert distance_score((18, 15), BOX, width=3, height=4) == pytest.approx(0.4)
    with pytest.raises(ValueError):
        normalized_center_distance((15, 15), BOX, width=100)  # height missing
    with pytest.raises(ValueError):
        normalized_center_distance((15, 15), BOX, width=0, height=100)


def test_degenerate_target_and_bad_inputs():
    assert normalized_center_distance((5, 5), (5, 5, 5, 5)) == 0.0
    assert normalized_center_distance((6, 5), (5, 5, 5, 5)) == 1.0
    assert box_center({"x1": 10, "y1": 10, "x2": 20, "y2": 20}) == (15.0, 15.0)
    with pytest.raises(ValueError):
        center_distance((float("nan"), 15), BOX)
    with pytest.raises(ValueError):
        center_distance((15, 15), (10, 10, 20))


def test_check_click_distances_report():
    entries, report = check_click_distances(
        [((15, 15), BOX), ((18, 19), BOX)], max_normalized=0.5)
    assert report["checked"] == 2 and report["passed"] == 2
    assert report["mean_distance_px"] == 2.5
    assert report["normalizer"] == "box_diagonal"
    assert entries[1]["distance_px"] == 5.0
    assert check_click_distance((15, 15), BOX, width=100, height=100)["normalizer"] == "image_diagonal"
    assert check_click_distances([])[1]["mean_score"] == 0.0
