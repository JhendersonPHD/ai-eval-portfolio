import math

import pytest

from wt4_click_err_r54 import (evaluate_pairs, hit_at, hit_curve, l2_error,
                               normalize_point)


def test_l2_and_normalize():
    assert l2_error((0.5, 0.5), (0.5, 0.5)) == 0.0
    assert l2_error((0.0, 0.0), (1.0, 1.0)) == pytest.approx(math.sqrt(2))
    assert l2_error((0.0, 0.0), (0.3, 0.4)) == pytest.approx(0.5)
    assert normalize_point((500, 400), viewport=(1000, 800)) == (0.5, 0.5)
    assert l2_error((500, 400), (0, 0), viewport=(1000, 800)) == pytest.approx(math.hypot(0.5, 0.5))
    assert normalize_point({"x": 0.25, "y": 0.5}) == (0.25, 0.5)
    with pytest.raises(ValueError):
        normalize_point((1.2, 0.5))
    with pytest.raises(ValueError):
        normalize_point((10, 10), viewport=(5, 5))  # x > width


def test_hit_curve():
    assert hit_at([], 0.1) == 0.0
    assert hit_at([0.01, 0.1, 0.2], 0.1) == pytest.approx(2 / 3)  # <= inclusive
    assert hit_curve([0.01, 0.2], thresholds=(0.05, 0.1)) == {"0.05": 0.5, "0.1": 0.5}
    with pytest.raises(ValueError):
        hit_at([0.1], -0.1)


def test_batch_report():
    entries, report = evaluate_pairs([
        ((0.5, 0.5), (0.5, 0.5)),      # 0.0
        ((0.0, 0.0), (0.3, 0.4)),      # 0.5
    ], thresholds=(0.1,))
    assert report["checked"] == 2
    assert report["mean_error"] == pytest.approx(0.25)
    assert report["median_error"] == pytest.approx(0.25)
    assert report["max_error"] == pytest.approx(0.5)
    assert report["hit_curve"] == {"0.1": 0.5}
    assert entries[1]["error"] == pytest.approx(0.5)
    assert evaluate_pairs([])[1]["mean_error"] == 0.0
