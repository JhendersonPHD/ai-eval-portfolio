import pytest

from wt4_vp_clip_v2 import (box_area, clip_box, clip_boxes,
                            clip_boxes_report, clip_report)


VP = (100, 200)


def test_inside_box_unchanged():
    assert clip_box((10, 10, 20, 20), VP) == (10.0, 10.0, 20.0, 20.0)
    report = clip_report((10, 10, 20, 20), VP)
    assert report["clipped_area"] == 0.0 and report["clipped_fraction"] == 0.0
    assert not report["fully_outside"] and report["visible_area"] == 100.0


def test_partial_and_negative_clips():
    report = clip_report((90, 190, 110, 210), VP)
    assert report["clipped"] == (90.0, 190.0, 100.0, 200.0)
    assert report["original_area"] == 400.0 and report["visible_area"] == 100.0
    assert report["clipped_area"] == 300.0 and report["clipped_fraction"] == 0.75
    assert clip_box((-10, -5, 10, 10), VP) == (0.0, 0.0, 10.0, 10.0)
    assert box_area({"x": 0, "y": 0, "width": 4, "height": 5}) == 20.0


def test_fully_outside_and_dict_viewport():
    assert clip_box((150, 0, 160, 10), VP) is None
    assert clip_box((0, 250, 10, 260), {"width": 100, "height": 200}) is None
    report = clip_report((150, 0, 160, 10), VP)
    assert report["fully_outside"] and report["clipped_fraction"] == 1.0
    assert report["visible_area"] == 0.0


def test_batch_report_and_validation():
    report = clip_boxes_report([(10, 10, 20, 20), (90, 0, 110, 10),
                                (150, 0, 160, 10)], VP)
    assert report["checked"] == 3 and report["unchanged"] == 1
    assert report["fully_outside"] == 1 and report["total_clipped_area"] == 200.0
    assert clip_boxes([(10, 10, 20, 20), (150, 0, 160, 10)], VP) == [
        (10.0, 10.0, 20.0, 20.0), None]
    with pytest.raises(ValueError):
        clip_box((0, 0, 10, 10), (0, 100))
    with pytest.raises(ValueError):
        clip_box((10, 0, 0, 10), VP)
