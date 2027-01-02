import pytest

from wt4_box_nms_prune import iou, nms, nms_report, normalize_box


def test_greedy_keeps_highest_score_regardless_of_order():
    low, high, disjoint = (0, 0, 10, 10), (1, 1, 11, 11), (20, 20, 30, 30)
    assert nms([low, high, disjoint], scores=[0.4, 0.9, 0.5]) == [high, disjoint]
    assert nms([high, low, disjoint], scores=[0.9, 0.4, 0.5]) == [high, disjoint]


def test_threshold_boundary_and_iou():
    a, b = (0, 0, 10, 10), (5, 0, 15, 10)  # IoU = 50/150 = 1/3
    assert iou(a, b) == pytest.approx(1 / 3)
    assert nms([a, b], scores=[0.9, 0.8], iou_threshold=1 / 3) == [a, b]
    assert nms([a, b], scores=[0.9, 0.8], iou_threshold=0.3) == [a]
    assert iou(a, (20, 20, 30, 30)) == 0.0
    assert nms([], scores=[]) == []


def test_dict_boxes_and_report():
    boxes = [{"x": 0, "y": 0, "width": 10, "height": 10, "score": 0.9},
             {"x1": 1, "y1": 1, "x2": 11, "y2": 11, "confidence": 0.8},
             {"x1": 50, "y1": 50, "x2": 60, "y2": 60, "score": 0.7}]
    assert normalize_box(boxes[0]) == (0.0, 0.0, 10.0, 10.0)
    report = nms_report(boxes)
    assert report["schema"] == "l3-portfolio/wt4-box-nms-prune/v1"
    assert report["kept"] == [boxes[0], boxes[2]]
    assert report["suppressed"] == [boxes[1]]
    assert report["kept_count"] == 2 and report["suppressed_count"] == 1
    assert report["checked"] == 3


def test_validation():
    with pytest.raises(ValueError):
        nms([(0, 0, 10, 10)], scores=[0.9, 0.8])
    with pytest.raises(ValueError):
        nms([(0, 0, 10, 10)], scores=[0.9], iou_threshold=1.5)
    with pytest.raises(ValueError):
        normalize_box((10, 0, 0, 10))
    with pytest.raises(ValueError):
        normalize_box((0, 0, 10))
