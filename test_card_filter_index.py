import json

import pytest

from card_filter_index import (
    CardError,
    build_filter_index,
    dumps_index,
    filter_cards,
    loads_index,
    query_index,
    tokenize,
    validate_card,
)

CARDS = [
    {"id": "eval-harness", "title": "Eval harness for LLM agents",
     "summary": "Deterministic scoring of agent trajectories.",
     "tags": ["evals", "agents"], "categories": ["evaluation"],
     "status": "published", "href": "/case-studies/eval-harness"},
    {"id": "rag-benchmark", "title": "RAG retrieval benchmark",
     "summary": "Comparing embedding models on retrieval quality.",
     "tags": ["rag", "benchmark"], "categories": ["evaluation"],
     "status": "draft"},
    {"id": "prompt-library", "title": "Prompt library for support agents",
     "summary": "Versioned prompts with eval coverage.",
     "tags": ["prompts", "agents"], "categories": ["tooling"],
     "status": "published"},
]


def test_build_inverted_index_and_facets():
    index = build_filter_index(CARDS)
    assert index["terms"]["agents"] == ["eval-harness", "prompt-library"]
    assert index["terms"]["evaluation"] == ["eval-harness", "rag-benchmark"]
    assert index["facets"]["categories"] == {"evaluation": 2, "tooling": 1}
    assert index["facets"]["status"] == {"published": 2, "draft": 1}
    assert index["stats"] == {"cards": 3, "terms": len(index["terms"])}


def test_query_and_or_ranking():
    index = build_filter_index(CARDS)
    assert query_index(index, "agents evals") == ["eval-harness"]
    assert query_index(index, "agents") == ["eval-harness", "prompt-library"]
    assert query_index(index, "agents rag", mode="or") == [
        "eval-harness", "prompt-library", "rag-benchmark"]
    assert query_index(index, "nonexistentterm") == []
    assert query_index(index, "") == [
        "eval-harness", "rag-benchmark", "prompt-library"]
    with pytest.raises(CardError):
        query_index(index, "agents", mode="xor")


def test_filter_cards_facets_and_query():
    index = build_filter_index(CARDS)
    assert filter_cards(index, categories=["evaluation"]) == [
        "eval-harness", "rag-benchmark"]
    assert filter_cards(index, tags=["agents"], status="Published") == [
        "eval-harness", "prompt-library"]
    assert filter_cards(index, query="retrieval") == ["rag-benchmark"]
    assert filter_cards(index, categories=["tooling"],
                        tags=["agents"]) == ["prompt-library"]


def test_roundtrip_compact_json():
    index = build_filter_index(CARDS)
    text = dumps_index(index)
    assert "\n" not in text.rstrip("\n") and text.endswith("\n")
    assert loads_index(text) == index
    with pytest.raises(CardError):
        loads_index('{"schema": "other"}')


def test_validation_air_gap_and_duplicates():
    assert validate_card(CARDS[0])["href"] == "/case-studies/eval-harness"
    with pytest.raises(CardError):
        build_filter_index([CARDS[0], CARDS[0]])
    with pytest.raises(CardError):
        validate_card({"id": "Bad ID", "title": "x"})
    with pytest.raises(CardError):
        validate_card({"id": "ok", "title": "GlassThorn showcase"})
    assert tokenize("The AI eval harness") == ["ai", "eval", "harness"]
