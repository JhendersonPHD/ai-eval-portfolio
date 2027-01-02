import pytest

from wt4_vp_box_scale import (convert_box, logical_to_physical,
                              physical_to_logical, roundtrip_error,
                              scale_point)

BOX = (10, 20, 30, 40)


def test_integer_dpr_exact():
    assert logical_to_physical(BOX, 2) == (20, 40, 60, 80)
    assert logical_to_physical(BOX, 1) == BOX
    assert physical_to_logical((20, 40, 60, 80), 2) == (10.0, 20.0, 30.0, 40.0)


def test_fractional_dpr_floor_ceil():
    # 10.5*1.5=15.75 -> floor 15; 30.5*1.5=45.75 -> ceil 46.
    assert logical_to_physical((10.5, 20.5, 30.5, 40.5), 1.5) == (15, 30, 46, 61)
    assert physical_to_logical((15, 30, 46, 61), 1.5) == (10.0, 20.0, 46 / 1.5, 61 / 1.5)


def test_convert_between_dprs_and_point():
    assert convert_box(BOX, 1, 2) == (20.0, 40.0, 60.0, 80.0)
    assert convert_box((20, 40, 60, 80), 2, 1) == (10.0, 20.0, 30.0, 40.0)
    assert convert_box(BOX, 2, 2) == (10.0, 20.0, 30.0, 40.0)
    assert scale_point((10, 20), 2) == (20.0, 40.0)


def test_roundtrip_error_bounded_by_one_physical_pixel():
    assert roundtrip_error(BOX, 2) == 0.0
    assert roundtrip_error((10.5, 20.5, 30.5, 40.5), 1.5) <= 1 / 1.5
    assert roundtrip_error((0.1, 0.1, 0.9, 0.9), 3) <= 1 / 3


def test_inverted_dict_and_bad_dpr():
    assert logical_to_physical((30, 40, 10, 20), 2) == (20, 40, 60, 80)
    assert logical_to_physical({"x1": 10, "y1": 20, "x2": 30, "y2": 40}, 2) == (20, 40, 60, 80)
    for bad in (0, -1, True, float("nan"), "2"):
        with pytest.raises(ValueError):
            logical_to_physical(BOX, bad)
    with pytest.raises(ValueError):
        logical_to_physical((10, 20, 30), 2)
