import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from tag_facet_counts import (  # noqa: E402
    FacetError, count_facets, render_chips, slugify, top_facets,
)

CARDS = [
    {"id": "evalbench", "title": "EvalBench", "categories": ["Benchmarks"],
     "tags": ["LLM Eval", "llm-eval", "reproducibility"], "techniques": ["LLM judge"]},
    {"id": "ragbench", "title": "RAGBench", "categories": ["Benchmarks", "RAG"],
     "tags": ["llm eval", "retrieval"], "techniques": ["LLM judge", "human review"]},
    {"id": "posterkit", "title": "PosterKit", "categories": ["Tooling"],
     "tags": ["retrieval"], "techniques": []},
]


def test_counts_dedupe_per_card_and_slug_collapse():
    result = count_facets(CARDS)
    assert result["schema"] == "l3-portfolio/tag-facet-counts/v1"
    assert result["totals"] == {"cards": 3, "fields": ["categories", "tags", "techniques"]}
    tags = {e["slug"]: e for e in result["facets"]["tags"]}
    assert tags["llm-eval"]["count"] == 2  # evalbench dup + ragbench, once each
    assert tags["llm-eval"]["ids"] == ["evalbench", "ragbench"]
    assert tags["retrieval"]["count"] == 2
    assert result["facets"]["techniques"][0]["slug"] == "llm-judge"


def test_stable_tie_break_count_desc_slug_asc():
    result = count_facets(CARDS)
    categories = result["facets"]["categories"]
    assert [(e["slug"], e["count"]) for e in categories] == [
        ("benchmarks", 2), ("rag", 1), ("tooling", 1)]
    # Reversed input order must not change facet order.
    assert count_facets(list(reversed(CARDS)))["facets"] == result["facets"]
    assert top_facets(result, "tags", limit=1)[0]["slug"] == "llm-eval"
    with pytest.raises(FacetError):
        top_facets(result, "status")


def test_min_count_and_string_field_and_validation():
    assert count_facets(CARDS, min_count=2)["facets"]["categories"] == [
        {"value": "Benchmarks", "slug": "benchmarks", "count": 2,
         "ids": ["evalbench", "ragbench"]}]
    single = count_facets([{"id": "x", "tags": "Solo Tag"}])
    assert single["facets"]["tags"][0]["slug"] == "solo-tag"
    for bad in ([{"title": "No id but title ok", "tags": []}],  # title fallback ok
                ):
        assert count_facets(bad)["totals"]["cards"] == 1
    for bad in ([{"tags": []}], [{"id": "x", "tags": [42]}],
                [{"id": "x", "title": "GlassThorn card", "tags": []}],
                [{"id": "x", "tags": ["L2 set"]}], "notalist"):
        with pytest.raises(FacetError):
            count_facets(bad)
    with pytest.raises(FacetError):
        count_facets(CARDS, min_count=0)
    assert slugify("LLM Eval!") == "llm-eval"
    with pytest.raises(FacetError):
        slugify("!!!")


def test_render_chips_escaped_active_and_empty():
    result = count_facets(CARDS)
    chips = render_chips(result, "tags", active=["LLM Eval"])
    assert 'data-value="llm-eval" data-count="2" aria-pressed="true"' in chips
    assert 'aria-pressed="false"' in chips
    assert "LLM Eval (2)" in chips
    assert render_chips(count_facets([{"id": "x", "tags": []}]), "tags") == ""
    with pytest.raises(FacetError):
        render_chips(result, "nope")
