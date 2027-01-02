import math

import pytest


from wt4_click_edge_margin import (check_click_margin, check_click_margins,
                                   classify_margin, click_edge_margin,
                                   edge_margins, is_safe_click)

BOX = (10, 10, 20, 20)  # 10x10, centre (15, 15)


def test_inside_margin_is_min_edge_distance():
    assert click_edge_margin((15, 15), BOX) == 5.0  # centre
    assert click_edge_margin((11, 15), BOX) == 1.0  # 1px from left edge
    assert click_edge_margin((19, 12), BOX) == 1.0  # 1px from right and top
    assert click_edge_margin((12, 19), BOX) == 1.0  # 1px from bottom


def test_edge_is_zero_and_outside_is_negative_distance():
    assert click_edge_margin((10, 15), BOX) == 0.0
    assert click_edge_margin((20, 20), BOX) == 0.0
    assert click_edge_margin((25, 15), BOX) == -5.0
    assert click_edge_margin((23, 24), BOX) == pytest.approx(-5.0)  # 3-4-5
    assert click_edge_margin((9, 9), BOX) == pytest.approx(-math.sqrt(2))


def test_edge_margins_per_side_and_classify():
    assert edge_margins((12, 13), BOX) == {"left": 2.0, "right": 8.0,
                                           "top": 3.0, "bottom": 7.0}
    assert edge_margins((25, 15), BOX)["right"] == -5.0
    assert classify_margin(0.1) == "inside"
    assert classify_margin(0.0) == "on_edge"
    assert classify_margin(-0.1) == "outside"
    with pytest.raises(ValueError):
        classify_margin(float("inf"))


def test_is_safe_click_threshold():
    assert is_safe_click((15, 15), BOX, min_margin=2) is True
    assert is_safe_click((11, 15), BOX, min_margin=2) is False
    assert is_safe_click((10, 15), BOX) is True  # default min_margin=0, inclusive
    assert is_safe_click((9, 15), BOX) is False


def test_inverted_dict_and_degenerate_box_and_bad_inputs():
    assert click_edge_margin((15, 15), (20, 20, 10, 10)) == 5.0
    assert click_edge_margin((15, 15), {"x1": 10, "y1": 10, "x2": 20, "y2": 20}) == 5.0
    assert click_edge_margin((5, 5), (5, 5, 5, 5)) == 0.0  # zero-area, exact
    assert click_edge_margin((8, 5), (5, 5, 5, 5)) == -3.0
    with pytest.raises(ValueError):
        click_edge_margin((True, 15), BOX)
    with pytest.raises(ValueError):
        click_edge_margin((15,), BOX)
    with pytest.raises(ValueError):
        click_edge_margin((15, 15), (10, 10, 20))


def test_check_click_margins_report():
    entries, report = check_click_margins(
        [((15, 15), BOX), ((11, 15), BOX), ((25, 15), BOX)], min_margin=2)
    assert report["checked"] == 3 and report["safe"] == 1
    assert report["safe_rate"] == pytest.approx(0.3333, abs=1e-4)
    assert (report["inside"], report["on_edge"], report["outside"]) == (2, 0, 1)
    assert report["min_observed_margin"] == -5.0
    assert report["mean_margin"] == pytest.approx(1 / 3, abs=1e-4)
    assert entries[1]["safe"] is False and entries[1]["margin"] == 1.0
    assert check_click_margin((15, 15), BOX)["classification"] == "inside"
    assert check_click_margins([])[1]["safe_rate"] == 0.0
