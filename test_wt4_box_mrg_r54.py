import pytest

from wt4_box_mrg_r54 import iou, merge_boxes, non_maximum_suppression, parse_detection


def test_iou_and_parse():
    assert iou((0, 0, 1, 1), (0, 0, 1, 1)) == 1.0
    assert iou((0, 0, 1, 1), (1, 1, 2, 2)) == 0.0
    assert parse_detection(((0, 0, 2, 2), 0.9)) == \
        {"box": (0.0, 0.0, 2.0, 2.0), "score": 0.9, "class": None}
    with pytest.raises(ValueError):
        parse_detection({"box": (0, 0, 1, 1), "score": 1.5})
    with pytest.raises(ValueError):
        parse_detection({"box": (1, 0, 1, 1), "score": 0.5})  # zero width


def test_nms_suppresses_duplicates():
    dets = [
        {"box": (0, 0, 1, 1), "score": 0.9},
        {"box": (0.1, 0.1, 1.1, 1.1), "score": 0.8},  # IoU ~0.68 -> suppressed
        {"box": (2, 2, 3, 3), "score": 0.7},          # disjoint -> kept
    ]
    kept = non_maximum_suppression(dets, iou_threshold=0.5)
    assert [k["score"] for k in kept] == [0.9, 0.7]
    assert merge_boxes(dets, iou_threshold=0.9) == non_maximum_suppression(dets, 0.9)
    assert non_maximum_suppression([]) == []


def test_class_aware():
    dets = [
        {"box": (0, 0, 1, 1), "score": 0.9, "class": "button"},
        {"box": (0.1, 0.1, 1.1, 1.1), "score": 0.8, "class": "link"},
    ]
    assert len(non_maximum_suppression(dets, 0.5, class_aware=True)) == 2
    assert len(non_maximum_suppression(dets, 0.5, class_aware=False)) == 1
