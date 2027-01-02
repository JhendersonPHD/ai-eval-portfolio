import math

import pytest

from wt4_box_ar_drift import (aspect_ratio, check_ar_drift, check_ar_drifts,
                              drift_class, signed_drift)

TARGET = (0, 0, 100, 50)  # aspect 2.0


def test_signed_drift_direction_and_scale_invariance():
    assert signed_drift((0, 0, 200, 50), TARGET) == pytest.approx(math.log(2))
    assert signed_drift((0, 0, 100, 100), TARGET) == pytest.approx(-math.log(2))
    assert signed_drift((0, 0, 200, 100), TARGET) == pytest.approx(0.0)
    assert signed_drift(TARGET, (0, 0, 200, 50)) == pytest.approx(-math.log(2))


def test_drift_class_boundaries():
    assert drift_class(0.2) == "stretched_wide"
    assert drift_class(-0.2) == "stretched_tall"
    assert drift_class(0.1) == "ok"  # boundary inclusive
    assert drift_class(-0.1) == "ok"
    assert drift_class(0.0) == "ok"
    assert drift_class(0.05, tolerance=0.01) == "stretched_wide"


def test_check_ar_drift_and_batch_report():
    entry = check_ar_drift((0, 0, 200, 50), TARGET)
    assert entry["classification"] == "stretched_wide" and entry["passes"] is False
    entries, report = check_ar_drifts([((0, 0, 200, 100), TARGET),
                                       ((0, 0, 200, 50), TARGET),
                                       ((0, 0, 100, 100), TARGET)])
    assert report["checked"] == 3 and report["passed"] == 1
    assert report["pass_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert report["stretched_wide"] == 1 and report["stretched_tall"] == 1
    assert report["ok"] == 1 and report["mean_abs_drift"] > 0
    assert report["mean_drift"] == pytest.approx(0.0, abs=1e-4)  # +log2 and -log2 cancel


def test_degenerate_inverted_dict_and_empty():
    assert aspect_ratio((10, 10, 30, 20)) == 2.0
    assert aspect_ratio((30, 20, 10, 10)) == 2.0
    assert aspect_ratio({"x1": 0, "y1": 0, "x2": 4, "y2": 2}) == 2.0
    for bad in ((0, 0, 0, 10), (0, 0, 10, 0)):
        with pytest.raises(ValueError):
            aspect_ratio(bad)
    entries, report = check_ar_drifts([])
    assert entries == [] and report["checked"] == 0 and report["pass_rate"] == 0.0
