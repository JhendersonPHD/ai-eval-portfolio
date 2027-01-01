import re

import pytest

from svg_bar_chart import (DEFAULT_PALETTE, ChartError, contrast_ratio,
                           render_bar_chart)

GOOD = [{"label": "CS 13 grounding", "value": 85.42},
        {"label": "CS 16 baseline", "value": 44.2},
        {"label": "CS 16 with ruler", "value": 98.3}]


def test_contrast_ratio_known_values():
    assert contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert contrast_ratio("#ffffff", "#ffffff") == pytest.approx(1.0)
    assert contrast_ratio("#1d4ed8", "#ffffff") == pytest.approx(
        contrast_ratio("#ffffff", "#1d4ed8"))
    with pytest.raises(ChartError):
        contrast_ratio("blue", "#ffffff")


def test_default_palette_meets_wcag_aa():
    assert all(contrast_ratio(c, "#ffffff") >= 4.5 for c in DEFAULT_PALETTE)


def test_render_structure_and_scaling():
    svg = render_bar_chart(GOOD, title="Benchmark comparison")
    assert svg.startswith('<svg ') and svg.rstrip().endswith("</svg>")
    assert '<title id="benchmark-comparison-title">Benchmark comparison</title>' in svg
    assert svg.index("<title") < svg.index("<desc") < svg.index("<rect")
    assert 'role="img"' in svg and 'aria-labelledby="benchmark-comparison-title benchmark-comparison-desc"' in svg
    assert svg.count('<rect x="150"') == 3
    widths = [int(w) for w in re.findall(r'<rect x="150" y="\d+" width="(\d+)"', svg)]
    assert widths[2] > widths[0] > widths[1]  # 98.3 > 85.42 > 44.2
    assert "CS 13 grounding: 85.42" in svg
    assert render_bar_chart(GOOD, title="Benchmark comparison") == svg  # deterministic


def test_validation_and_palette_rules():
    for data, kwargs in (
            ([], {}), (GOOD, {"max_value": 50}), (GOOD, {"width": 100}),
            ([{"label": "a", "value": -1}], {}),
            ([{"label": "a", "value": 1}, {"label": "a", "value": 2}], {}),
            ([{"label": "L2 GlassThorn", "value": 1}], {}),
            (GOOD, {"palette": ("#cccccc",)}),
            (GOOD, {"palette": ()})):
        with pytest.raises(ChartError):
            render_bar_chart(data, title="T", **kwargs)
    with pytest.raises(ChartError):
        render_bar_chart(GOOD, title="L2 showcase")
    zero = render_bar_chart([{"label": "zero", "value": 0}], title="Zero")
    assert 'width="0"' in zero


def test_escaping():
    svg = render_bar_chart([{"label": "A <b> & C", "value": 1}],
                           title="T <script>")
    assert "<b>" not in svg and "A &lt;b&gt; &amp; C" in svg
    assert "<script>" not in svg and "&lt;script&gt;" in svg
