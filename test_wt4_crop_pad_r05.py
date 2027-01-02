import pytest

from wt4_crop_pad_r05 import pad_box, pad_boxes, pad_relative


def test_normalized_pad_and_clamp():
    assert pad_box((0.2, 0.2, 0.4, 0.4), 0.1) == (0.1, 0.1, 0.5, 0.5)
    # clamped at edges, never negative or > 1
    assert pad_box((0.0, 0.0, 0.1, 0.1), 0.5) == (0.0, 0.0, 0.6, 0.6)
    assert pad_box((0.9, 0.9, 1.0, 1.0), 0.5) == (0.4, 0.4, 1.0, 1.0)
    assert pad_box((0.2, 0.2, 0.4, 0.4), 0.0) == (0.2, 0.2, 0.4, 0.4)
    with pytest.raises(ValueError):
        pad_box((0.2, 0.2, 0.4, 0.4), -0.1)
    with pytest.raises(ValueError):
        pad_box((0.2, 0.2, 1.5, 0.4), 0.1)


def test_pixel_pad_and_relative():
    assert pad_box((100, 100, 200, 200), 10, viewport=(1000, 800)) == \
        (90.0, 90.0, 210.0, 210.0)
    assert pad_box((0, 0, 50, 50), 10, viewport=(1000, 800)) == (0.0, 0.0, 60.0, 60.0)
    with pytest.raises(ValueError):
        pad_box((100, 100, 200, 200), 10, viewport=(150, 800))  # outside viewport
    # relative: 50% of 100x100 box -> 50px per side
    assert pad_relative((100, 100, 200, 200), 0.5, viewport=(1000, 800)) == \
        (50.0, 50.0, 250.0, 250.0)
    assert pad_relative((0.0, 0.0, 0.2, 0.2), 1.0) == (0.0, 0.0, 0.4, 0.4)


def test_dict_input_and_batch():
    assert pad_box({"x": 0.2, "y": 0.2, "width": 0.2, "height": 0.2}, 0.1) == \
        (0.1, 0.1, 0.5, 0.5)
    out = pad_boxes([(0.2, 0.2, 0.4, 0.4), (0.0, 0.0, 0.1, 0.1)], 0.1)
    assert out == [(0.1, 0.1, 0.5, 0.5), (0.0, 0.0, 0.2, 0.2)]
    assert pad_boxes([], 0.1) == []
