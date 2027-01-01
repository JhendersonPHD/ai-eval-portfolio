import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from svg_scatter_plot import ChartError, contrast_ratio, pareto_frontier, render_scatter_plot  # noqa: E402

DATA = [
    {"label": "fast-baseline", "latency": 10, "quality": 0.60},
    {"label": "balanced", "latency": 50, "quality": 0.85},
    {"label": "accurate-slow", "latency": 200, "quality": 0.95},
    {"label": "dominated", "latency": 60, "quality": 0.70},
]

def test_render_accessible_svg_with_frontier():
    svg = render_scatter_plot(DATA, title="Quality vs latency")
    assert svg.startswith("<svg ") and svg.rstrip().endswith("</svg>")
    assert 'role="img"' in svg and 'aria-labelledby=' in svg
    assert '<title id="quality-vs-latency-title">Quality vs latency</title>' in svg
    assert 'class="pareto-frontier"' in svg
    assert svg.count("<circle") == 4
    assert "dominated: quality 0.7, latency 60" in svg
    assert 'data-schema="l3-portfolio/svg-scatter-plot/v1"' in svg

def test_pareto_frontier_excludes_dominated():
    frontier = pareto_frontier(DATA)
    assert [p["label"] for p in frontier] == [
        "fast-baseline", "balanced", "accurate-slow"]
    # Equal latency+quality duplicates: neither strictly dominates the other.
    dup = [{"label": "a", "latency": 10, "quality": 0.5},
           {"label": "b", "latency": 10, "quality": 0.5}]
    assert len(pareto_frontier(dup)) == 2

def test_contrast_ratio_known_values():
    assert contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert contrast_ratio("#ffffff", "#ffffff") == pytest.approx(1.0)
    for colour in ("#1d4ed8", "#047857", "#b45309", "#be185d", "#6d28d9", "#0f766e"):
        assert contrast_ratio(colour, "#ffffff") >= 4.5

def test_validation_errors():
    for bad in ([], "nope", [{"label": "x", "latency": -1, "quality": 0.5}],
                [{"label": "x", "latency": 1, "quality": 1.5}],
                [{"label": "x", "latency": True, "quality": 0.5}],
                [{"label": "x", "latency": float("inf"), "quality": 0.5}],
                [{"label": "x", "latency": 1, "quality": 0.5},
                 {"label": "x", "latency": 2, "quality": 0.6}]):
        with pytest.raises(ChartError):
            render_scatter_plot(bad, title="T")
    with pytest.raises(ChartError):
        render_scatter_plot(DATA, title="L2 GlassThorn chart")
    with pytest.raises(ChartError):
        render_scatter_plot(DATA, title="T", palette=("#ffff00",))  # low contrast
    with pytest.raises(ChartError):
        render_scatter_plot(DATA, title="T", width=200)

def test_escaping_and_zero_latency():
    svg = render_scatter_plot(
        [{"label": "a<b>&\"c\"", "latency": 0, "quality": 0.0}],
        title="T <x> & y")
    assert "a&lt;b&gt;&amp;&quot;c&quot;" in svg
    assert "T &lt;x&gt; &amp; y" in svg
    assert 'class="pareto-frontier"' not in svg  # single point: no polyline
