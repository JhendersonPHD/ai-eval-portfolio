import pytest

from wt4_box_contain_rec import (box_area, check_containment,
                                 check_containments, containment_recall,
                                 intersection_area, is_full_containment)

TARGET = (10, 10, 20, 20)  # 10x10, area 100


def test_full_partial_and_no_overlap():
    assert containment_recall(TARGET, TARGET) == 1.0
    assert containment_recall((0, 0, 100, 100), TARGET) == 1.0  # oversized
    assert containment_recall((15, 15, 25, 25), TARGET) == 0.25  # 5x5 overlap
    assert containment_recall((30, 30, 40, 40), TARGET) == 0.0
    assert containment_recall((20, 10, 30, 20), TARGET) == 0.0  # edge touch only


def test_half_overlap_and_precision_distinction():
    # Pred covers left half of target: recall 0.5, though pred itself is 100% inside.
    assert containment_recall((10, 10, 15, 20), TARGET) == 0.5
    # Pred covers whole target plus extra: recall still 1.0 (IoU would be < 1).
    assert containment_recall((5, 5, 25, 25), TARGET) == 1.0
    assert is_full_containment((5, 5, 25, 25), TARGET) is True
    assert is_full_containment((15, 15, 25, 25), TARGET) is False


def test_areas_and_intersection():
    assert box_area(TARGET) == 100.0
    assert box_area((5, 5, 5, 5)) == 0.0
    assert intersection_area((15, 15, 25, 25), TARGET) == 25.0
    assert intersection_area((30, 30, 40, 40), TARGET) == 0.0


def test_degenerate_target_and_box_normalisation():
    assert containment_recall((0, 0, 10, 10), (5, 5, 5, 5)) == 1.0  # point inside
    assert containment_recall((0, 0, 10, 10), (15, 5, 15, 5)) == 0.0  # point outside
    assert containment_recall((0, 0, 10, 10), (0, 5, 0, 5)) == 1.0  # point on edge
    assert containment_recall((20, 20, 10, 10), TARGET) == 1.0  # inverted pred
    assert containment_recall(TARGET, {"x1": 10, "y1": 10, "x2": 20, "y2": 20}) == 1.0
    with pytest.raises(ValueError):
        containment_recall((10, 10, 20), TARGET)
    with pytest.raises(ValueError):
        containment_recall((float("nan"), 10, 20, 20), TARGET)


def test_check_containments_report():
    entries, report = check_containments(
        [(TARGET, TARGET), ((15, 15, 25, 25), TARGET), ((30, 30, 40, 40), TARGET)],
        threshold=0.5)
    assert report["checked"] == 3 and report["full"] == 1 and report["passed"] == 1
    assert report["pass_rate"] == pytest.approx(1 / 3, abs=1e-4)
    assert report["mean_recall"] == pytest.approx(0.4167, abs=1e-4)
    assert report["min_recall"] == 0.0
    assert entries[1]["recall"] == 0.25 and entries[1]["passes"] is False
    assert check_containment(TARGET, TARGET)["full"] is True
    assert check_containments([])[1]["pass_rate"] == 0.0
