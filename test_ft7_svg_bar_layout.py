import pytest

from ft7_svg_bar_layout import (
    BarLayoutError,
    compute_viewbox_height,
    layout_horizontal_bars,
    render_markdown,
)

ROWS = [{"label": "accuracy", "value": 80}, {"label": "recall", "value": 40}]


def test_positive_bars_geometry_and_viewbox():
    layout = layout_horizontal_bars(ROWS, width=800, label_width=180,
                                    value_label_reserve=64)
    # plot = [180, 736]; domain [0, 80]; scale = 556/80 = 6.95
    assert layout["domain"] == [0.0, 80.0]
    assert layout["zero_x"] == 180.0
    assert layout["viewBox"]["height"] == 16 + 2 * 28 + 16
    assert layout["viewBox"]["width"] == 800.0
    bar = layout["bars"][0]
    assert bar["x"] == 180.0 and bar["width"] == pytest.approx(556.0)
    assert bar["y"] == 16 + (28 - 16) / 2 and bar["height"] == 16.0
    assert bar["label_x"] == 172.0 and bar["label_anchor"] == "end"
    assert layout["bars"][1]["width"] == pytest.approx(278.0)


def test_value_label_outside_vs_inside():
    layout = layout_horizontal_bars(ROWS, width=800, label_width=180,
                                    value_label_reserve=64)
    # accuracy bar fills plot to 736; no room outside -> inside, end-anchored
    assert layout["bars"][0]["value_label_anchor"] == "end"
    assert layout["bars"][0]["value_label_x"] == pytest.approx(736.0 - 8)
    # recall ends at 458; outside fits -> start-anchored just past bar end
    assert layout["bars"][1]["value_label_anchor"] == "start"
    assert layout["bars"][1]["value_label_x"] == pytest.approx(458.0 + 8)


def test_negative_and_zero_bars():
    layout = layout_horizontal_bars(
        [{"label": "gain", "value": 50}, {"label": "loss", "value": -50},
         {"label": "flat", "value": 0}], width=800, label_width=180,
        value_label_reserve=64)
    assert layout["domain"] == [-50.0, 50.0]
    assert layout["zero_x"] == pytest.approx(180 + 278.0)
    loss = layout["bars"][1]
    assert loss["direction"] == "negative"
    assert loss["x"] == pytest.approx(180.0) and loss["width"] == pytest.approx(278.0)
    assert loss["value_label_anchor"] == "start"  # inside: no room left of 180
    flat = layout["bars"][2]
    assert flat["width"] == 0.0 and flat["x"] == layout["zero_x"]
    assert flat["value_label_anchor"] == "start"
    assert layout["viewBox"]["height"] == 16 + 3 * 28 + 16


def test_all_zero_and_validation():
    layout = layout_horizontal_bars([{"label": "none", "value": 0}])
    assert layout["domain"] == [0.0, 1.0]
    assert compute_viewbox_height(1) == 16 + 28 + 16
    with pytest.raises(BarLayoutError):
        compute_viewbox_height(0)
    with pytest.raises(BarLayoutError):
        layout_horizontal_bars([])
    with pytest.raises(BarLayoutError):
        layout_horizontal_bars([{"label": "x", "value": True}])
    with pytest.raises(BarLayoutError):
        layout_horizontal_bars([{"label": "  ", "value": 1}])
    with pytest.raises(BarLayoutError):
        layout_horizontal_bars(ROWS, bar_height=30)  # > row_height
    with pytest.raises(BarLayoutError):
        layout_horizontal_bars(ROWS, width=200)  # plot too narrow


def test_render_markdown():
    md = render_markdown(layout_horizontal_bars(ROWS))
    assert "viewBox: 800 x 88" in md
    assert "- accuracy: value 80, x=180, width=556" in md
