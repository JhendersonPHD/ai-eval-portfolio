import math

import pytest

from wt4_ctr_err_ratio import (box_center, box_diagonal,
                               center_offset_ratio, evaluate_click,
                               evaluate_clicks)


BOX = (0, 0, 30, 40)  # diagonal 50, center (15, 20)


def test_center_corner_and_outside_ratios():
    assert center_offset_ratio((15, 20), BOX) == 0.0
    assert center_offset_ratio((0, 0), BOX) == pytest.approx(0.5)
    assert center_offset_ratio((30, 40), BOX) == pytest.approx(0.5)
    assert center_offset_ratio((45, 20), BOX) == pytest.approx(0.6)
    assert box_center(BOX) == (15.0, 20.0)
    assert box_diagonal(BOX) == 50.0


def test_dict_box_and_point():
    box = {"x": 0, "y": 0, "width": 30, "height": 40}
    assert center_offset_ratio({"x": 15, "y": 20}, box) == 0.0
    result = evaluate_click((0, 0), box)
    assert result["ratio"] == 0.5 and result["inside"] and result["pass"]


def test_evaluate_and_batch():
    result = evaluate_click((45, 20), BOX, threshold=0.6)
    assert result["offset_px"] == 30.0 and result["diagonal"] == 50.0
    assert result["ratio"] == 0.6 and result["pass"] and not result["inside"]
    results, report = evaluate_clicks(
        [((15, 20), BOX), ((45, 20), BOX)], threshold=0.5)
    assert report["checked"] == 2 and report["inside"] == 1
    assert report["passed"] == 1 and report["mean_ratio"] == 0.3
    assert len(results) == 2
    assert evaluate_clicks([], threshold=0.5)[1]["mean_ratio"] == 0.0


def test_validation():
    with pytest.raises(ValueError):
        center_offset_ratio((0, 0), (0, 0, 0, 10))  # zero width
    with pytest.raises(ValueError):
        center_offset_ratio((0,), BOX)
    with pytest.raises(ValueError):
        evaluate_click((0, 0), BOX, threshold=1.5)
    with pytest.raises(ValueError):
        center_offset_ratio((float("nan"), 0), BOX)
    assert math.isfinite(center_offset_ratio((15, 20), BOX))
