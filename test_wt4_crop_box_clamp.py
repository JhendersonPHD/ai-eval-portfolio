import pytest

from wt4_crop_box_clamp import clamp_normalized_box, clamp_roi_pixels

W, H = 1000, 500


def test_inside_box_converts_floor_ceil():
    # 0.1*1000=100, 0.2*500=100, 0.5*1000=500, 0.6*500=300: exact.
    assert clamp_roi_pixels((0.1, 0.2, 0.5, 0.6), W, H) == (100, 100, 500, 300)
    # Fractional pixels: near floor, far ceil (covers the region).
    assert clamp_roi_pixels((0.001, 0.001, 0.002, 0.002), W, H) == (1, 0, 2, 1)


def test_out_of_range_and_inverted_clamped():
    assert clamp_roi_pixels((-0.5, -1.0, 1.5, 2.0), W, H) == (0, 0, 1000, 500)
    assert clamp_roi_pixels((0.8, 0.8, 0.2, 0.2), W, H) == (200, 100, 800, 400)
    assert clamp_normalized_box((0.9, 0.9, -0.1, -0.1)) == (0.0, 0.0, 0.9, 0.9)
    assert clamp_normalized_box((0.2, 0.3, 0.4, 0.5)) == (0.2, 0.3, 0.4, 0.5)


def test_degenerate_and_fully_outside_get_min_extent():
    assert clamp_roi_pixels((0.5, 0.5, 0.5, 0.5), W, H) == (500, 250, 501, 251)
    # Entirely beyond right edge: pinned to last column, still 1px wide.
    assert clamp_roi_pixels((1.2, 0.1, 1.5, 0.2), W, H) == (999, 50, 1000, 100)
    assert clamp_roi_pixels((0.5, 0.5, 0.5, 0.5), W, H, min_px=10) == (500, 250, 510, 260)
    # min_px larger than image is capped by image size.
    assert clamp_roi_pixels((0.0, 0.0, 0.0, 0.0), 4, 3, min_px=10) == (0, 0, 4, 3)


def test_dict_box_and_bad_inputs():
    assert clamp_roi_pixels({"x1": 0.0, "y1": 0.0, "x2": 1.0, "y2": 1.0}, W, H) == (0, 0, 1000, 500)
    with pytest.raises(ValueError):
        clamp_roi_pixels((0.1, 0.1, 0.2, 0.2), 0, H)
    with pytest.raises(ValueError):
        clamp_roi_pixels((0.1, 0.1, 0.2, 0.2), W, -5)
    with pytest.raises(ValueError):
        clamp_roi_pixels((0.1, 0.1, 0.2, 0.2), 100.5, H)  # dims must be ints
    with pytest.raises(ValueError):
        clamp_roi_pixels((float("nan"), 0.1, 0.2, 0.2), W, H)
    with pytest.raises(ValueError):
        clamp_roi_pixels((0.1, 0.1, 0.2, 0.2), W, H, min_px=0)
