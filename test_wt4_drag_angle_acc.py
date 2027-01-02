import pytest

from wt4_drag_angle_acc import (angular_error, check_drag, check_drags,
                                signed_angle_error, vector_from_drag,
                                vector_magnitude)


def test_cardinal_angles_and_magnitude_invariance():
    assert angular_error((1, 0), (1, 0)) == 0.0
    assert angular_error((10, 0), (1, 0)) == 0.0  # length irrelevant
    assert angular_error((-1, 0), (1, 0)) == pytest.approx(180.0)
    assert angular_error((0, 1), (1, 0)) == pytest.approx(90.0)
    assert angular_error((1, 1), (1, 0)) == pytest.approx(45.0)
    assert angular_error((1, 0), (0, 1)) == pytest.approx(90.0)  # symmetric


def test_signed_angle_direction():
    assert signed_angle_error((0, 1), (1, 0)) == pytest.approx(90.0)  # CCW
    assert signed_angle_error((0, -1), (1, 0)) == pytest.approx(-90.0)
    assert signed_angle_error((-1, 0), (1, 0)) in (180.0, -180.0)
    assert signed_angle_error((1, 0), (1, 0)) == 0.0


def test_zero_vectors_and_drag_derivation():
    assert angular_error((0, 0), (1, 0)) is None
    assert signed_angle_error((1, 0), (0, 0)) is None
    assert vector_from_drag((10, 10), (30, 40)) == (20.0, 30.0)
    assert vector_magnitude((3, 4)) == 5.0
    assert check_drag((0, 0), (0, 0))["error_deg"] == 0.0
    one_zero = check_drag((0, 0), (5, 0))
    assert one_zero["error_deg"] == 90.0 and one_zero["zero_vector"] is True
    with pytest.raises(ValueError):
        angular_error((1,), (1, 0))
    with pytest.raises(ValueError):
        angular_error((float("inf"), 0), (1, 0))


def test_check_drags_report():
    entries, report = check_drags(
        [((1, 0), (1, 0)), ((1, 1), (1, 0)), ((-1, 0), (1, 0))],
        max_error_deg=50.0)
    assert report["checked"] == 3 and report["passed"] == 2
    assert report["pass_rate"] == pytest.approx(0.6667, abs=1e-4)
    assert report["mean_error_deg"] == pytest.approx(75.0)
    assert report["max_error_deg_observed"] == pytest.approx(180.0)
    assert entries[1]["passes"] is True and entries[2]["passes"] is False
    assert check_drags([])[1]["pass_rate"] == 0.0
