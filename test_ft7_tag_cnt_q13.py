import pytest

from ft7_tag_cnt_q13 import (
    TagCntError,
    build_tag_counts,
    count_tags,
    normalize_tag,
    render_markdown,
    top_tags,
)


def test_normalize_and_sort():
    assert count_tags([["Eval", "eval", " LLM "], ["llm", "RAG"], []]) == [
        {"tag": "llm", "count": 2},
        {"tag": "eval", "count": 1},
        {"tag": "rag", "count": 1},
    ]


def test_build_tag_counts_and_min_count():
    cards = [
        {"id": "a", "tags": ["Eval", "eval"]},
        {"id": "b", "tags": ["eval", "llm"]},
        {"id": "c"},
    ]
    report = build_tag_counts(cards)
    assert report["counts"] == [{"tag": "eval", "count": 2},
                                {"tag": "llm", "count": 1}]
    assert report["total_cards"] == 3 and report["total_tags"] == 2
    assert build_tag_counts(cards, min_count=2)["counts"] == [
        {"tag": "eval", "count": 2}]
    assert top_tags(report["counts"], limit=1) == [{"tag": "eval", "count": 2}]
    assert "| `eval` | 2 |" in render_markdown(report)


def test_validation():
    with pytest.raises(TagCntError):
        count_tags(["eval"])
    with pytest.raises(TagCntError):
        build_tag_counts([{"tags": "eval"}])
    with pytest.raises(TagCntError):
        build_tag_counts([], min_count=0)
    with pytest.raises(TagCntError):
        normalize_tag(42)
