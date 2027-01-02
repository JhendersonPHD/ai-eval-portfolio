import pytest

from wt4_type_act_norm import (edit_distance, exact_match,
                               normalize_typed, score_type_action,
                               score_type_actions, typed_accuracy)


def test_trailing_whitespace_ignored():
    assert normalize_typed("hello   \t\n") == "hello"
    assert normalize_typed("line1  \nline2\t\n\n  \n") == "line1\nline2"
    assert exact_match("hello   ", "hello")
    assert exact_match("a \nb\t", "a\nb")
    assert typed_accuracy("hello   ", "hello") == 1.0
    assert score_type_action("hello  \n", "hello")["match"]


def test_leading_internal_and_case_preserved():
    assert normalize_typed("  indented  text ") == "  indented  text"
    assert not exact_match(" hello", "hello")
    assert not exact_match("Hello", "hello")
    assert not exact_match("a  b", "a b")
    assert typed_accuracy("Hello", "hello") == 0.8


def test_accuracy_and_empty():
    assert typed_accuracy("", "") == 1.0
    assert typed_accuracy("   ", "") == 1.0
    assert typed_accuracy("x", "") == 0.0
    assert typed_accuracy("kitten", "sitting") == pytest.approx(1 - 3 / 7)
    assert edit_distance("abc", "abd") == 1
    assert edit_distance("", "abc") == 3
    assert normalize_typed(None) == ""


def test_score_and_batch():
    result = score_type_action("helo", "hello", threshold=0.8)
    assert result["schema"] == "l3-portfolio/wt4-type-act-norm/v1"
    assert result["score"] == 0.8 and result["match"] and not result["exact"]
    with pytest.raises(ValueError):
        score_type_action("a", "a", threshold=1.5)
    results, report = score_type_actions(
        [("hello  ", "hello"), ("bye", "bye!")], threshold=0.8)
    assert report["checked"] == 2 and report["matched"] == 1
    assert report["exact"] == 1 and report["mean_score"] == 0.875
    assert len(results) == 2
    assert score_type_actions([], threshold=0.8)[1]["mean_score"] == 0.0
