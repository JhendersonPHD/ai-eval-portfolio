import math

import pytest

from wt4_bbox_aspect_err import (aspect_error, aspect_ratio,
                                 evaluate_aspect_errors)

TARGET = (0, 0, 100, 50)  # aspect 2.0


def test_aspect_ratio_and_perfect_match():
    assert aspect_ratio(TARGET) == 2.0
    assert aspect_ratio((50, 50, 0, 0)) == 1.0  # inverted normalized
    r = aspect_error((10, 10, 110, 60), TARGET)
    assert r["log_error"] == 0.0 and r["relative_error"] == 0.0
    assert r["ratio"] == 1.0


def test_log_error_symmetric_and_scale_invariant():
    wide = aspect_error((0, 0, 200, 50), TARGET)   # ar 4.0, ratio 2
    tall = aspect_error((0, 0, 50, 50), TARGET)     # ar 1.0, ratio 0.5
    assert wide["log_error"] == pytest.approx(math.log(2), abs=1e-4)
    assert tall["log_error"] == pytest.approx(math.log(2), abs=1e-4)
    assert wide["log_error"] == tall["log_error"]
    # Same aspect, different size -> no error.
    assert aspect_error((0, 0, 200, 100), TARGET)["log_error"] == 0.0


def test_degenerate_boxes_raise():
    with pytest.raises(ValueError):
        aspect_ratio((0, 0, 0, 50))
    with pytest.raises(ValueError):
        aspect_ratio((0, 0, 100, 0))
    with pytest.raises(ValueError):
        aspect_error((0, 0, 100, float("nan")), TARGET)


def test_evaluate_aggregate_stats():
    entries, report = evaluate_aspect_errors(
        [((10, 10, 110, 60), TARGET), ((0, 0, 200, 50), TARGET)])
    assert report["checked"] == 2
    assert report["mean_log_error"] == pytest.approx(math.log(2) / 2, abs=1e-4)
    assert report["median_log_error"] == pytest.approx(math.log(2) / 2, abs=1e-4)
    assert report["max_log_error"] == pytest.approx(math.log(2), abs=1e-4)
    assert len(entries) == 2
    assert evaluate_aspect_errors([])[1]["mean_log_error"] == 0.0
