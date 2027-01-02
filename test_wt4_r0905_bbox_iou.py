import pytest

from wt4_r0905_bbox_iou import (center_hit, evaluate_pairwise, iou,
                                pairwise_iou_matrix)


def test_iou_and_zero_area():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (5, 0, 15, 10)) == pytest.approx(1 / 3)
    # Zero-area safety: identical points -> 1.0, distinct -> 0.0, no crash.
    assert iou((5, 5, 5, 5), (5, 5, 5, 5)) == 1.0
    assert iou((5, 5, 5, 5), (6, 6, 6, 6)) == 0.0
    assert iou((5, 5, 5, 5), (0, 0, 10, 10)) == 0.0
    # Zero-area pred whose point lies in gold: IoU 0 but center hits.
    assert center_hit((5, 5, 5, 5), (0, 0, 10, 10))
    assert not center_hit((50, 50, 50, 50), (0, 0, 10, 10))


def test_pairwise_matrix():
    matrix = pairwise_iou_matrix([(0, 0, 10, 10)], [(0, 0, 10, 10), (20, 20, 30, 30)])
    assert matrix == [[1.0, 0.0]]


def test_evaluate_pairwise_best_match():
    entries, report = evaluate_pairwise(
        [(0, 0, 10, 10), (100, 100, 110, 110)],  # second matches nothing
        [(20, 20, 30, 30), (0, 0, 10, 10)],
    )
    assert entries[0]["best_iou"] == 1.0 and entries[0]["best_gold_index"] == 1
    assert entries[0]["center_hit_any"] and entries[0]["passes"]["0.75"]
    assert entries[1]["best_iou"] == 0.0 and not entries[1]["center_hit_any"]
    assert report["schema"] == "l3-portfolio/wt4-r0905-bbox-iou/v1"
    assert report["mean_best_iou"] == 0.5 and report["center_hit_rate"] == 0.5
    assert report["accuracy@0.5"] == 0.5 and report["gold_boxes"] == 2


def test_empty_golds():
    entries, report = evaluate_pairwise([(0, 0, 10, 10)], [])
    assert entries[0] == {"best_iou": 0.0, "best_gold_index": None,
                          "center_hit_any": False,
                          "passes": {"0.5": False, "0.75": False}}
    assert report["mean_best_iou"] == 0.0
    assert evaluate_pairwise([], [])[1]["predictions"] == 0
