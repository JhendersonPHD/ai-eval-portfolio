import pytest

from wt4_box_iou_q48 import best_match, iou, score_pair, score_pairs


def test_iou_known_values():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    assert iou((0, 0, 10, 10), (5, 0, 15, 10)) == pytest.approx(1 / 3)
    assert iou((0, 0, 10, 10), (5, 5, 15, 15)) == pytest.approx(25 / 175)
    assert iou({"x": 0, "y": 0, "width": 10, "height": 10},
               (0, 0, 10, 10)) == 1.0


def test_score_pair_hit_boundary():
    result = score_pair((0, 0, 10, 10), (0, 0, 10, 10))
    assert result["iou"] == 1.0 and result["hit"]
    # IoU exactly 0.5: pred (0,0,10,10) vs target (0,0,10,20) -> 100/200
    assert score_pair((0, 0, 10, 10), (0, 0, 10, 20))["hit"]
    assert not score_pair((0, 0, 10, 10), (0, 0, 10, 21))["hit"]
    with pytest.raises(ValueError):
        score_pair((0, 0, 10, 10), (0, 0, 10, 10), threshold=1.5)


def test_batch_report_and_best_match():
    pairs = [((0, 0, 10, 10), (0, 0, 10, 10)),
             ((0, 0, 10, 10), (20, 20, 30, 30))]
    results, report = score_pairs(pairs)
    assert report["checked"] == 2 and report["mean_iou"] == 0.5
    assert report["hit@0.5"] == 1 and len(results) == 2
    _, multi = score_pairs(pairs, thresholds=(0.5, 0.75))
    assert multi["hit@0.5"] == 1 and multi["hit@0.75"] == 1
    best = best_match((0, 0, 10, 10), [(20, 20, 30, 30), (0, 0, 10, 10)])
    assert best["index"] == 1 and best["iou"] == 1.0 and best["hit"]
    assert best_match((0, 0, 10, 10), []) is None
    assert score_pairs([])[1]["mean_iou"] == 0.0
