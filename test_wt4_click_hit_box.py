import pytest

from wt4_click_hit_box import (check_click, check_clicks, distance_to_box,
                               point_in_box)

BOX = (10, 10, 20, 20)


def test_inside_and_inclusive_edges():
    assert point_in_box((15, 15), BOX) is True
    assert point_in_box((10, 10), BOX) is True
    assert point_in_box((20, 20), BOX) is True
    assert point_in_box((9, 15), BOX) is False
    assert point_in_box((21, 15), BOX) is False


def test_margin_insets_and_expands():
    assert point_in_box((11, 15), BOX, margin=2) is False
    assert point_in_box((13, 15), BOX, margin=2) is True
    assert point_in_box((9, 15), BOX, margin=-2) is True
    assert point_in_box((15, 15), BOX, margin=6) is False  # margin > half-size


def test_distance_to_box():
    assert distance_to_box((15, 15), BOX) == 0.0
    assert distance_to_box((25, 15), BOX) == 5.0
    assert distance_to_box((23, 24), BOX) == pytest.approx(5.0)  # 3-4-5


def test_inverted_and_dict_box_and_bad_inputs():
    assert point_in_box((15, 15), (20, 20, 10, 10)) is True
    assert point_in_box((15, 15), {"x1": 10, "y1": 10, "x2": 20, "y2": 20})
    with pytest.raises(ValueError):
        point_in_box((float("nan"), 15), BOX)
    with pytest.raises(ValueError):
        point_in_box((15,), BOX)


def test_check_clicks_report():
    entries, report = check_clicks([((15, 15), BOX), ((25, 15), BOX)])
    assert report == {"schema": "l3-portfolio/wt4-click-hit-box/v1",
                      "checked": 2, "hits": 1, "accuracy": 0.5,
                      "mean_distance": 2.5, "entries": report["entries"]}
    assert entries[0]["hit"] is True and entries[1]["distance"] == 5.0
    assert check_click((15, 15), BOX)["hit"] is True
