import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from metric_badge_builder import BadgeError, build_badge, format_value, render_badge, render_badges  # noqa: E402

GOOD = {"label": "grounding accuracy", "value": 0.8542, "unit": "percent",
        "n": 240, "ci": [0.80, 0.90], "source": "CS 13 run artifact"}


def test_render_badge_structure_and_grounding():
    svg = render_badge(GOOD)
    assert svg.startswith("<svg ") and svg.rstrip().endswith("</svg>")
    assert 'role="img"' in svg and 'aria-label=' in svg
    assert "85.4%" in svg and "grounding accuracy" in svg
    assert "95% CI [0.8, 0.9], n=240" in svg  # grounding in aria/title
    assert 'data-schema="l3-portfolio/metric-badge/v1"' in svg


def test_format_value_units():
    assert format_value(GOOD) == "85.4%"
    assert format_value({**GOOD, "value": 85.4, "ci": [80.0, 90.0]}) == "85.4%"  # already percent
    assert format_value({**GOOD, "unit": "count", "value": 1234,
                         "ci": [1200, 1300]}) == "1,234"
    assert format_value({**GOOD, "unit": "ratio", "value": 0.8542,
                         "ci": [0.8, 0.9]}) == "0.854"
    assert format_value({**GOOD, "unit": "", "value": 42, "ci": [40, 44]}) == "42"


def test_grounding_laws():
    for bad in ({**GOOD, "ci": [0.86, 0.90]},      # value below CI
                {**GOOD, "ci": [0.90, 0.80]},      # inverted CI
                {**GOOD, "n": 0}, {**GOOD, "n": 2.5},
                {**GOOD, "source": ""}, {**GOOD, "value": float("nan")},
                {**GOOD, "label": "L2 GlassThorn score"}, {**GOOD, "unit": "ms"}):
        with pytest.raises(BadgeError):
            build_badge(bad)
    with pytest.raises(BadgeError):
        build_badge(GOOD, color="blue")


def test_render_badges_and_escaping():
    svg = render_badges([GOOD, {**GOOD, "label": "a<b>&c", "value": 0.5,
                                "ci": [0.4, 0.6]}])
    assert svg.count("<svg ") == 2
    assert "a&lt;b&gt;&amp;c" in svg
    with pytest.raises(BadgeError):
        render_badges([])
