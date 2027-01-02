import pytest

from wt4_bbox_pad_clamp import clamp_bbox, clamp_rects, is_inside

VP = (100, 100)


def test_inside_rect_unchanged():
    r = clamp_bbox((10, 10, 20, 20), VP)
    assert (r["x1"], r["y1"], r["x2"], r["y2"]) == (10.0, 10.0, 20.0, 20.0)
    assert r["clamped"] is False and r["width"] == 10.0


def test_shift_preserves_size_when_overflow():
    r = clamp_bbox((-5, 95, 15, 115), VP)
    assert (r["x1"], r["y1"], r["x2"], r["y2"]) == (0.0, 80.0, 20.0, 100.0)
    assert r["clamped"] is True


def test_oversized_shrinks_to_viewport():
    r = clamp_bbox((-10, -10, 200, 200), VP)
    assert (r["x1"], r["y1"], r["x2"], r["y2"]) == (0.0, 0.0, 100.0, 100.0)


def test_pad_expands_then_clamps():
    r = clamp_bbox((5, 5, 15, 15), VP, pad=10)
    assert (r["x1"], r["y1"], r["x2"], r["y2"]) == (0.0, 0.0, 30.0, 30.0)
    assert r["padded"] is True


def test_negative_pad_shrinks():
    r = clamp_bbox((10, 10, 30, 30), VP, pad=-5)
    assert (r["x1"], r["y1"], r["x2"], r["y2"]) == (15.0, 15.0, 25.0, 25.0)


def test_inverted_and_dict_input_normalized():
    r = clamp_bbox({"x1": 20, "y1": 20, "x2": 10, "y2": 10}, VP)
    assert (r["x1"], r["y1"], r["x2"], r["y2"]) == (10.0, 10.0, 20.0, 20.0)


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        clamp_bbox((0, 0, 1, 1), (0, 100))
    with pytest.raises(ValueError):
        clamp_bbox((0, 0, float("nan"), 1), VP)
    with pytest.raises(ValueError):
        clamp_bbox((0, 0, 1), VP)
    with pytest.raises(ValueError):
        clamp_bbox((True, 0, 1, 1), VP)


def test_is_inside_and_batch():
    assert is_inside((0, 0, 100, 100), VP) is True
    assert is_inside((0, 0, 101, 100), VP) is False
    out, report = clamp_rects([(10, 10, 20, 20), (-1, 0, 5, 5)], VP)
    assert report["checked"] == 2 and report["clamped"] == 1
    assert out[1]["x1"] == 0.0
