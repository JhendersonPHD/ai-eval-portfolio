import pytest

from svg_bar_scale_calc import bar_geometry, compute_scale


def test_zero_baseline_all_positive():
    scale = compute_scale([10, 20], plot_height=100, headroom=0.0)
    assert scale["domain"] == [0.0, 20.0]
    assert scale["scale"] == pytest.approx(5.0)
    assert scale["zero_y"] == pytest.approx(100.0)


def test_mixed_signs_domain_includes_both_extremes():
    scale = compute_scale([-5, 10], plot_height=150, headroom=0.0)
    assert scale["domain"] == [-5.0, 10.0]
    assert scale["zero_y"] == pytest.approx(100.0)  # 10/15 of the plot


def test_all_negative_domain_capped_at_zero():
    scale = compute_scale([-3, -1], plot_height=100, headroom=0.0)
    assert scale["domain"] == [-3.0, 0.0]
    assert scale["zero_y"] == pytest.approx(0.0)


def test_all_zero_gets_unit_domain():
    scale = compute_scale([0, 0], plot_height=100, headroom=0.0)
    assert scale["domain"] == [0.0, 1.0]
    assert scale["scale"] == pytest.approx(100.0)


def test_headroom_expands_top_only():
    scale = compute_scale([10], plot_height=100, headroom=0.1)
    assert scale["domain"][0] == 0.0
    assert scale["domain"][1] == pytest.approx(11.0)


def test_auto_baseline_uses_data_extremes():
    scale = compute_scale([10, 20], plot_height=100, baseline="auto",
                          headroom=0.0)
    assert scale["domain"] == [10.0, 20.0]
    assert scale["zero_y"] == pytest.approx(200.0)  # outside the plot


def test_bar_geometry_proportional_heights():
    geometry = bar_geometry([10, 20], plot_height=100, headroom=0.0)
    assert geometry[0]["height"] == pytest.approx(50.0)
    assert geometry[1]["height"] == pytest.approx(100.0)
    assert geometry[1]["y"] == pytest.approx(0.0)
    assert geometry[0]["baseline_y"] == pytest.approx(100.0)


def test_bar_geometry_negative_bars_extend_below_zero():
    geometry = bar_geometry([-5, 10], plot_height=150, headroom=0.0,
                            plot_top=10)
    assert geometry[0]["direction"] == "negative"
    assert geometry[0]["y"] == pytest.approx(geometry[0]["baseline_y"])
    assert geometry[0]["height"] == pytest.approx(50.0)
    assert geometry[1]["y"] == pytest.approx(10.0)
    assert geometry[1]["baseline_y"] == pytest.approx(110.0)


def test_invalid_inputs():
    for bad in ([], [float("nan")], [1, "2"], [True], "nope"):
        with pytest.raises(ValueError):
            compute_scale(bad, plot_height=100)
    with pytest.raises(ValueError):
        compute_scale([1], plot_height=0)
    with pytest.raises(ValueError):
        compute_scale([1], plot_height=100, baseline="middle")
    with pytest.raises(ValueError):
        compute_scale([1], plot_height=100, headroom=-0.1)
