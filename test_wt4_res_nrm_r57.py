import pytest

from wt4_res_nrm_r57 import (denormalize_box, denormalize_point,
                             normalize_box, normalize_point,
                             normalize_records)


def test_point_round_trip():
    assert normalize_point((500, 250), 1000, 1000) == (0.5, 0.25)
    assert denormalize_point((0.5, 0.25), 1000, 1000) == (500.0, 250.0)
    assert denormalize_point(normalize_point((123, 456), 1920, 1080),
                             1920, 1080) == pytest.approx((123.0, 456.0))
    assert normalize_point((0, 0), 1920, 1080) == (0.0, 0.0)
    assert normalize_point((1920, 1080), 1920, 1080) == (1.0, 1.0)


def test_clamp_and_validation():
    with pytest.raises(ValueError):
        normalize_point((-1, 0), 100, 100)
    with pytest.raises(ValueError):
        normalize_point((101, 0), 100, 100)
    assert normalize_point((-5, 150), 100, 100, clamp=True) == (0.0, 1.0)
    assert denormalize_point((1.5, -0.5), 100, 100, clamp=True) == (100.0, 0.0)
    with pytest.raises(ValueError):
        normalize_point((0, 0), 0, 100)


def test_box_round_trip():
    norm = normalize_box((100, 100, 200, 200), 1000, 1000)
    assert norm == (0.1, 0.1, 0.2, 0.2)
    assert denormalize_box(norm, 1000, 1000) == pytest.approx((100.0, 100.0, 200.0, 200.0))
    with pytest.raises(ValueError):
        normalize_box((200, 0, 100, 10), 1000, 1000)  # x2 < x1


def test_normalize_records():
    records = [{"id": "a", "point": (50, 50), "box": (0, 0, 100, 100),
                "label": "hit"}]
    out = normalize_records(records, 100, 100)
    assert out[0]["point"] == (0.5, 0.5) and out[0]["box"] == (0.0, 0.0, 1.0, 1.0)
    assert out[0]["label"] == "hit" and records[0]["point"] == (50, 50)
