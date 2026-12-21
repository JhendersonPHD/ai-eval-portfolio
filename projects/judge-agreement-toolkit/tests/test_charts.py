"""SVG chart templates: structure, dark mode, determinism, escaping."""
import pytest

from judge_agreement import charts, stats


def _assert_svg(doc: str) -> None:
    assert doc.startswith("<svg ")
    assert doc.rstrip().endswith("</svg>")
    assert f'fill="{charts.BG}"' in doc          # dark background panel
    assert "<text" in doc
    assert doc.count("<text") == doc.count("</text>")


def test_reliability_summary_svg():
    svg = charts.reliability_summary_svg(
        [
            ("Observed agreement (po)", 0.82, charts.GREEN),
            ("Expected agreement (pe)", 0.55, charts.MUTED),
            ("Cohen's kappa", 0.61, charts.PURPLE),
            ("Krippendorff's alpha", 0.58, charts.BLUE),
        ],
        subtitle="test subtitle",
        footnote="test footnote",
    )
    _assert_svg(svg)
    assert "Observed agreement (po)" in svg
    assert "0.820" in svg
    assert "test footnote" in svg
    assert svg.count('rx="3"') == 4               # one bar per input


def test_reliability_summary_negative_value():
    svg = charts.reliability_summary_svg([("kappa", -0.4, charts.RED)])
    _assert_svg(svg)
    assert "-0.400" in svg


def test_reliability_summary_validation():
    with pytest.raises(ValueError):
        charts.reliability_summary_svg([])
    with pytest.raises(ValueError):
        charts.reliability_summary_svg([("kappa", "nope", charts.RED)])


def test_confusion_matrix_svg():
    counts = stats.confusion_counts(
        [["a", "a"], ["a", "b"], ["b", "a"], ["b", "b"], ["a", "a"]]
    )
    svg = charts.confusion_matrix_svg(counts, ["a", "b"], title="CM")
    _assert_svg(svg)
    assert svg.count('rx="6"') == 4               # cell rects only (bg rect has no rx)
    assert "column totals" in svg


def test_confusion_matrix_missing_categories_render():
    counts = stats.confusion_counts([["a", "a"]])
    svg = charts.confusion_matrix_svg(counts, ["a", "b", "c"])
    _assert_svg(svg)
    with pytest.raises(ValueError):
        charts.confusion_matrix_svg(counts, [])


def test_bootstrap_ci_svg():
    svg = charts.bootstrap_ci_svg(
        [
            ("kappa", 0.6, 0.45, 0.75, charts.PURPLE),
            ("alpha", 0.55, 0.40, 0.70, charts.BLUE),
        ]
    )
    _assert_svg(svg)
    assert svg.count("<circle") == 2
    assert "[0.450, 0.750]" in svg
    with pytest.raises(ValueError):
        charts.bootstrap_ci_svg([])


def test_charts_are_deterministic():
    bars = [("a", 0.5, charts.BLUE)]
    assert charts.reliability_summary_svg(bars) == charts.reliability_summary_svg(bars)


def test_chart_escapes_markup_in_labels():
    svg = charts.reliability_summary_svg([("<b>&x</b>", 0.5, charts.BLUE)])
    assert "&lt;b&gt;&amp;x&lt;/b&gt;" in svg
