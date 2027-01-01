import pytest

from ft7_svg_label_wrap import (
    LabelWrapError,
    render_label_svg,
    render_markdown,
    wrap_axis_label,
    wrap_axis_labels,
)


def test_short_label_stays_one_line():
    assert wrap_axis_label("pass_rate") == ["pass_rate"]
    assert wrap_axis_label("  pass  rate  ") == ["pass rate"]


def test_long_label_balances_into_two_lines():
    lines = wrap_axis_label("citation entailment pareto frontier benchmark", max_chars=24)
    assert lines == ["citation entailment", "pareto frontier…"]
    assert all(len(line) <= 24 for line in lines)
    balanced = wrap_axis_label("alpha beta gamma delta epsilon zeta", max_chars=24)
    assert len(balanced) == 2 and " ".join(balanced) == "alpha beta gamma delta epsilon zeta"
    assert abs(len(balanced[0]) - len(balanced[1])) <= 5  # balanced, not stub

def test_hard_split_and_overflow_ellipsis():
    assert wrap_axis_label("x" * 30, max_chars=24) == ["x" * 24, "x" * 6]
    overflow = wrap_axis_label("alpha beta gamma delta epsilon zeta eta theta", max_chars=10)
    assert len(overflow) == 2 and overflow[1].endswith("…")
    assert wrap_axis_label("some very long label here", max_chars=10, max_lines=1) == [
        "some very…"]
    with pytest.raises(LabelWrapError):
        wrap_axis_label("   ")


def test_render_svg_and_batch():
    svg = render_label_svg(["citation entailment", "pareto frontier"], x=10, y=20)
    assert svg.count("<tspan") == 2 and 'dy="1.2em"' in svg
    assert 'text-anchor="end"' in svg
    assert "&amp;" in render_label_svg(["a & b"], x=0, y=0)
    wrapped = wrap_axis_labels(["short", "citation entailment pareto frontier benchmark"])
    assert wrapped[0] == ["short"] and len(wrapped[1]) == 2
    assert "- `short`" in render_markdown(wrapped)
