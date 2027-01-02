import pytest

from wt4_coord_scale_ok import (convert_box, convert_box_to_rel,
                                convert_point, pixel_to_rel, rel_to_pixel)

W, H = 1920, 1080


def test_endpoints_and_clamp():
    assert rel_to_pixel(0, W) == 0
    assert rel_to_pixel(1000, W) == W - 1
    assert rel_to_pixel(-50, W) == 0
    assert rel_to_pixel(5000, W) == W - 1
    assert pixel_to_rel(0, W) == 0
    assert pixel_to_rel(W - 1, W) == 1000
    assert pixel_to_rel(W + 99, W) == 1000


def test_known_midpoints():
    assert rel_to_pixel(500, W) == 960  # (500*1919+500)//1000
    assert rel_to_pixel(500, H) == 540  # (500*1079+500)//1000 = 540
    assert convert_point((500, 500), W, H) == (960, 540)


def test_monotonic_and_bounded():
    prev = -1
    for rel in range(0, 1001, 7):
        px = rel_to_pixel(rel, W)
        assert 0 <= px < W and px >= prev
        prev = px


def test_round_trip_stable_for_representable_values():
    for rel in (0, 100, 250, 500, 750, 900, 1000):
        assert pixel_to_rel(rel_to_pixel(rel, W), W) == rel
    for px in (0, 480, 960, W - 1):
        assert rel_to_pixel(pixel_to_rel(px, W), W) == px
    assert abs(rel_to_pixel(pixel_to_rel(1440, W), W) - 1440) <= 1

def test_box_conversion_and_inversion():
    box = convert_box((100, 100, 200, 200), W, H)
    assert box["x1"] == rel_to_pixel(100, W) and box["y2"] == rel_to_pixel(200, H)
    back = convert_box_to_rel((box["x1"], box["y1"], box["x2"], box["y2"]), W, H)
    assert (back["x1"], back["y1"], back["x2"], back["y2"]) == (100, 100, 200, 200)
    inverted = convert_box((200, 200, 100, 100), W, H)
    assert inverted["x1"] < inverted["x2"] and inverted["y1"] < inverted["y2"]


def test_validation():
    with pytest.raises(ValueError):
        rel_to_pixel(500, 1)
    with pytest.raises(ValueError):
        rel_to_pixel(500.5, W)
    with pytest.raises(ValueError):
        rel_to_pixel(True, W)
