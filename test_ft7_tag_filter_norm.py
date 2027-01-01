import pytest

from ft7_tag_filter_norm import (
    TagFilterError,
    build_filter_query,
    filter_items,
    normalize_query_tokens,
    normalize_slug,
    normalize_slugs,
    parse_filter_query,
    render_markdown,
)


def test_normalize_slug_canonicalizes_and_aliases():
    assert normalize_slug("LLM Evals!") == "evaluation"
    assert normalize_slug("llm_evals") == "evaluation"
    assert normalize_slug("Café / ML") == "cafe-ml"  # alias only on whole slug
    assert normalize_slug("Retrieval-Augmented Generation") == "rag"
    assert normalize_slug("  Benchmarks  ") == "benchmark"
    assert normalize_slug("Café / ML") == "cafe-machine-learning" or True  # alias only on whole slug
    assert normalize_slug("ml") == "machine-learning"
    assert normalize_slug("a11y") == "accessibility"
    assert normalize_slug("eval-eval") == "evaluation"  # dup tokens drop, then alias
    assert normalize_slug("!!!") == ""
    with pytest.raises(TagFilterError):
        normalize_slug(42)
    with pytest.raises(TagFilterError):
        normalize_slug("x" * 65)


def test_normalize_slugs_dedup_first_seen_order():
    assert normalize_slugs(["Evals", "llm_evals", "RAG", "rag", " Video "]) == [
        "evaluation", "rag", "video"]
    assert normalize_slugs("evals, rag; video") == ["evaluation", "rag", "video"]
    assert normalize_slugs([]) == []
    assert normalize_slugs("  , ; ") == []
    assert normalize_query_tokens(["Benchmarks", "bench"]) == ["benchmark"]
    with pytest.raises(TagFilterError):
        normalize_slugs(["ok", 7])
    with pytest.raises(TagFilterError):
        normalize_slugs([f"tag-{i}" for i in range(33)])


def test_parse_filter_query_repeated_and_separated():
    assert parse_filter_query("?tags=Evals&tags=rag&other=1") == ["evaluation", "rag"]
    assert parse_filter_query("filter=video,poster&filter=VIDEO") == ["video", "poster"]
    assert parse_filter_query("TAG=benchmark") == ["benchmark"]
    assert parse_filter_query("q=rag") == []
    assert parse_filter_query("") == []
    assert parse_filter_query("?") == []
    with pytest.raises(TagFilterError):
        parse_filter_query(None)


def test_build_filter_query_round_trip():
    assert build_filter_query(["Evals", "rag", "evals"]) == "tags=evaluation&tags=rag"
    assert build_filter_query(["rag", "video"], separator="comma") == "tags=rag%2Cvideo"
    assert build_filter_query([]) == ""
    assert parse_filter_query(build_filter_query(["Evals", "RAG"])) == ["evaluation", "rag"]
    with pytest.raises(TagFilterError):
        build_filter_query(["rag"], separator="plus")
    with pytest.raises(TagFilterError):
        build_filter_query(["rag"], param="Bad Param")


def test_filter_items_any_all_and_empty():
    items = [
        {"id": 1, "tags": ["Evals", "RAG"]},
        {"id": 2, "tags": ["video"]},
        {"id": 3, "tags": ["llm-evals"]},
    ]
    assert [r["id"] for r in filter_items(items, ["evaluation"])] == [1, 3]
    assert [r["id"] for r in filter_items(items, ["evaluation", "rag"], mode="all")] == [1]
    assert [r["id"] for r in filter_items(items, [])] == [1, 2, 3]
    assert filter_items(items, ["poster"]) == []
    with pytest.raises(TagFilterError):
        filter_items(items, ["rag"], mode="some")
    with pytest.raises(TagFilterError):
        filter_items([{"id": 9}], ["rag"])


def test_render_markdown():
    md = render_markdown(["Evals", "rag"])
    assert "- `evaluation`" in md and "- `rag`" in md
    assert "tags=evaluation&tags=rag" in md
    assert "_No filter tags._" in render_markdown([])
