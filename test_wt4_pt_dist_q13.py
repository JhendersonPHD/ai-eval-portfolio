import math

import pytest

from wt4_pt_dist_q13 import (normalized_distance, pixel_distance, score_point,
                             score_points)


def test_known_distances():
    assert pixel_distance((0, 0), (3, 4)) == 5.0
    # 100px on a 1920-wide screen, 0 on height -> 100/1920
    assert normalized_distance((100, 0), (0, 0), 1920, 1080) == pytest.approx(100 / 1920)
    # same pixel offset on a 1000-wide screen is larger normalized error
    assert normalized_distance((100, 0), (0, 0), 1000, 1000) > \
        normalized_distance((100, 0), (0, 0), 1920, 1080)
    assert normalized_distance({"x": 10, "y": 10}, (10, 10), 1920, 1080) == 0.0


def test_tolerance_boundary():
    # exactly at tolerance passes: dx = 0.05 * 1000 = 50px
    assert score_point((50, 0), (0, 0), 1000, 1000)["pass"]
    assert not score_point((51, 0), (0, 0), 1000, 1000)["pass"]
    # radial: dx=dy=35px -> hypot(0.035, 0.035) ~= 0.0495 passes; 36 -> 0.0509 fails
    assert score_point((35, 35), (0, 0), 1000, 1000)["pass"]
    assert not score_point((36, 36), (0, 0), 1000, 1000)["pass"]


def test_validation():
    with pytest.raises(ValueError):
        normalized_distance((0, 0), (1, 1), 0, 1080)
    with pytest.raises(ValueError):
        normalized_distance((0, 0), (1, 1), 1920.5, 1080)
    with pytest.raises(ValueError):
        score_point((0, 0), (1, 1), 1920, 1080, tolerance=-0.1)
    with pytest.raises(ValueError):
        score_point((0,), (1, 1), 1920, 1080)


def test_batch_report():
    entries, report = score_points([((0, 0), (0, 0)), ((100, 0), (0, 0))],
                                   1000, 1000, tolerances=(0.05, 0.15))
    assert report["checked"] == 2
    assert report["pass@0.05"] == 1 and report["pass@0.15"] == 2
    assert report["mean_normalized_distance"] == pytest.approx(0.05)
    assert entries[1]["passes"] == {"0.05": False, "0.15": True}
    assert score_points([], 1000, 1000)[1]["mean_normalized_distance"] == 0.0
    assert math.isfinite(report["mean_pixel_distance"])
