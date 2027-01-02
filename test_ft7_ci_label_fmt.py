import pytest

from ft7_ci_label_fmt import (
    CiLabelError,
    build_badge,
    format_ci_label,
    format_ci_label_text,
    format_ci_labels,
    render_markdown,
    wilson_interval,
)


def test_wilson_known_values_and_bounds():
    low, high = wilson_interval(164, 192)
    assert low == pytest.approx(0.7973, abs=0.001) and high == pytest.approx(0.8971, abs=0.001)
    assert wilson_interval(0, 20)[1] == pytest.approx(0.1611, abs=0.001)
    assert wilson_interval(20, 20)[0] == pytest.approx(0.8389, abs=0.001)
    assert wilson_interval(0, 5)[0] == 0.0 and wilson_interval(5, 5)[1] == 1.0


def test_label_text_styles_and_tiers():
    assert format_ci_label_text(164, 192) == "85.4% (95% CI 79.7%–89.7%, n=192)"
    assert format_ci_label_text(164, 192, style="proportion") == "0.854 (95% CI 0.797–0.897, n=192)"
    assert format_ci_label(164, 192)["tier"] == "moderate"  # width ~0.0998
    assert format_ci_label(990, 1000)["tier"] == "high"
    assert "n=192" not in format_ci_label_text(164, 192, include_n=False)


def test_validation_and_batch():
    with pytest.raises(CiLabelError):
        wilson_interval(5, 4)
    with pytest.raises(CiLabelError):
        wilson_interval(True, 10)
    with pytest.raises(CiLabelError):
        format_ci_label(1, 10, confidence=80)
    records = format_ci_labels([{"metric": "grounding", "successes": 164, "n": 192}])
    assert "grounding" in build_badge(records[0], metric="grounding")
    assert "| grounding | 85.4% (95% CI 79.7%–89.7%, n=192) | moderate |" in render_markdown(records)
