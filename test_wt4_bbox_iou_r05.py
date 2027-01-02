import pytest

from wt4_bbox_iou_r05 import center_hit, evaluate_pairs, iou, normalize_box, score_pair


def test_iou_and_normalize():
    assert iou((0, 0, 0.5, 0.5), (0, 0, 0.5, 0.5)) == 1.0
    assert iou((0, 0, 0.5, 0.5), (0.5, 0.5, 1, 1)) == 0.0
    # half-overlap: inter 0.25*0.5=0.125, union 0.25+0.25-0.125=0.375 -> 1/3
    assert iou((0, 0, 0.5, 0.5), (0.25, 0, 0.75, 0.5)) == pytest.approx(1 / 3)
    assert normalize_box((100, 100, 200, 200), width=1000, height=1000) == \
        (0.1, 0.1, 0.2, 0.2)
    with pytest.raises(ValueError):
        normalize_box((0, 0, 1.5, 0.5))  # outside [0, 1]
    with pytest.raises(ValueError):
        normalize_box((0.5, 0, 0.5, 0.5))  # zero width


def test_center_hit_and_passes():
    assert center_hit((0.4, 0.4, 0.6, 0.6), (0, 0, 0.5, 0.5))  # center (0.5, 0.5) on edge
    assert not center_hit((0.6, 0.6, 0.8, 0.8), (0, 0, 0.5, 0.5))
    result = score_pair((0, 0, 0.5, 0.5), (0, 0, 0.5, 0.5), thresholds=(0.5, 0.9))
    assert result["iou"] == 1.0 and result["passes"] == {"0.5": True, "0.9": True}


def test_batch_report():
    entries, report = evaluate_pairs([
        ((0, 0, 0.5, 0.5), (0, 0, 0.5, 0.5)),
        ((0.6, 0.6, 0.8, 0.8), (0, 0, 0.5, 0.5)),
    ], thresholds=(0.5,))
    assert report["checked"] == 2 and report["mean_iou"] == 0.5
    assert report["center_hit_accuracy"] == 0.5 and report["pass@0.5"] == 1
    assert evaluate_pairs([])[1]["mean_iou"] == 0.0
