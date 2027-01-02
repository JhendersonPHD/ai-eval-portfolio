import pytest

from wt4_iou_evl_r56 import (center, center_hit, evaluate_pairs, iou,
                             normalize_box, score_pair)


def test_normalize_box_forms():
    assert normalize_box({"x": 1, "y": 2, "width": 3, "height": 4}) == (1.0, 2.0, 4.0, 6.0)
    assert normalize_box({"x1": 1, "y1": 2, "x2": 4, "y2": 6}) == (1.0, 2.0, 4.0, 6.0)
    assert normalize_box([0, 0, 10, 10]) == (0.0, 0.0, 10.0, 10.0)
    with pytest.raises(ValueError):
        normalize_box((10, 0, 5, 10))  # x2 < x1
    with pytest.raises(ValueError):
        normalize_box((0, 0, float("nan"), 10))


def test_iou():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    # Overlap 5x10=50, union 100+100-50=150.
    assert iou((0, 0, 10, 10), (5, 0, 15, 10)) == pytest.approx(1 / 3)
    # Touching edges only: no area overlap.
    assert iou((0, 0, 10, 10), (10, 0, 20, 10)) == 0.0
    # Identical zero-area points.
    assert iou((5, 5, 5, 5), (5, 5, 5, 5)) == 1.0
    assert iou((5, 5, 5, 5), (6, 6, 6, 6)) == 0.0


def test_center_hit():
    assert center((0, 0, 10, 10)) == (5.0, 5.0)
    assert center_hit((8, 8, 12, 12), (0, 0, 10, 10))  # center (10,10) on edge
    assert not center_hit((11, 0, 21, 10), (0, 0, 10, 10))  # center (16,5) outside
    # High IoU but center outside gold is possible with a wide pred box.
    assert not center_hit((0, 0, 100, 10), (0, 0, 10, 10))


def test_score_and_batch():
    r = score_pair((0, 0, 10, 10), (0, 0, 10, 10))
    assert r["iou"] == 1.0 and r["center_hit"] and r["passes"] == {"0.5": True, "0.75": True}
    entries, report = evaluate_pairs([
        ((0, 0, 10, 10), (0, 0, 10, 10)),
        ((0, 0, 10, 10), (20, 20, 30, 30)),
    ])
    assert report["schema"] == "l3-portfolio/wt4-iou-evl-r56/v1"
    assert report["checked"] == 2 and report["mean_iou"] == pytest.approx(0.5)
    assert report["center_hit_rate"] == 0.5 and report["accuracy@0.5"] == 0.5
    assert entries[1]["iou"] == 0.0
    assert evaluate_pairs([])[1]["mean_iou"] == 0.0
