import pytest

from wt4_iou_hist_r19 import (DEFAULT_THRESHOLDS, accuracy_at, evaluate_pairs,
                              iou, threshold_curve)


def test_iou_and_accuracy():
    assert iou((0, 0, 1, 1), (0, 0, 1, 1)) == 1.0
    assert iou((0, 0, 1, 1), (1, 1, 2, 2)) == 0.0
    assert accuracy_at([1.0, 0.5, 0.2], 0.5) == pytest.approx(2 / 3)  # >= inclusive
    assert accuracy_at([], 0.5) == 0.0
    assert DEFAULT_THRESHOLDS == (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)


def test_curve():
    curve = threshold_curve([1.0, 0.5, 0.2])
    assert curve["0.3"] == pytest.approx(2 / 3)
    assert curve["0.5"] == pytest.approx(2 / 3)
    assert curve["0.6"] == pytest.approx(1 / 3)
    assert curve["0.9"] == pytest.approx(1 / 3)
    with pytest.raises(ValueError):
        threshold_curve([0.5], thresholds=(1.5,))


def test_batch_report():
    entries, report = evaluate_pairs([
        ((0, 0, 1, 1), (0, 0, 1, 1)),        # IoU 1.0
        ((0, 0, 1, 1), (0.5, 0, 1.5, 1)),    # IoU 1/3
    ])
    assert report["checked"] == 2
    assert report["mean_iou"] == pytest.approx(2 / 3)
    assert report["curve"]["0.3"] == 1.0
    assert report["curve"]["0.4"] == 0.5
    assert report["auc"] == pytest.approx(sum(report["curve"].values()) / 7)
    assert entries[1]["iou"] == pytest.approx(1 / 3)
    assert evaluate_pairs([])[1]["mean_iou"] == 0.0
