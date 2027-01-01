import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from svg_heatmap_grid import ChartError, contrast_ratio, interpolate_color, render_heatmap, text_color_for  # noqa: E402

DATA = {"row_labels": ["model-a", "model-b"],
        "col_labels": ["accuracy", "latency"],
        "values": [[0.95, 0.10], [0.60, 0.80]]}


def test_render_accessible_heatmap():
    svg = render_heatmap(DATA, title="Model metrics heatmap")
    assert svg.startswith("<svg ") and svg.rstrip().endswith("</svg>")
    assert 'role="img"' in svg and 'aria-labelledby=' in svg
    assert svg.count('class="cell"') == 4  # 2x2 matrix
    assert svg.count('<rect x=') == 5  # 4 cells + background rect
    assert "model-a / accuracy: 0.95" in svg
    assert 'data-schema="l3-portfolio/svg-heatmap-grid/v1"' in svg


def test_color_scale_and_text_contrast():
    assert interpolate_color("#000000", "#ffffff", 0.0) == "#000000"
    assert interpolate_color("#000000", "#ffffff", 1.0) == "#ffffff"
    assert interpolate_color("#000000", "#ffffff", 0.5) == "#808080"
    assert contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert text_color_for("#f1f5f9") == "#111111"   # light fill -> dark text
    assert text_color_for("#1d4ed8") == "#ffffff"   # dark fill -> light text
    with pytest.raises(ChartError):
        interpolate_color("#000000", "#ffffff", 1.5)


def test_validation_errors():
    for bad in ({"row_labels": [], "col_labels": ["x"], "values": []},
                {"row_labels": ["a"], "col_labels": ["x"], "values": [[1, 2]]},
                {"row_labels": ["a"], "col_labels": ["x"], "values": []},
                {"row_labels": ["a", "a"], "col_labels": ["x"], "values": [[1], [2]]},
                {"row_labels": ["a"], "col_labels": ["x"], "values": [["hi"]]},
                {"row_labels": ["a"], "col_labels": ["x"], "values": [[float("inf")]]},
                {"row_labels": ["L2 leak"], "col_labels": ["x"], "values": [[1]]},
                "nope"):
        with pytest.raises(ChartError):
            render_heatmap(bad, title="T")
    with pytest.raises(ChartError):
        render_heatmap(DATA, title="GlassThorn heatmap")
    with pytest.raises(ChartError):
        render_heatmap(DATA, title="T", width=200)


def test_constant_matrix_and_escaping():
    svg = render_heatmap(
        {"row_labels": ["a<b>"], "col_labels": ["x&y"], "values": [[0.5]]},
        title="T <x>")
    assert "a&lt;b&gt;" in svg and "x&amp;y" in svg
    assert "T &lt;x&gt;" in svg  # constant matrix: no division by zero
