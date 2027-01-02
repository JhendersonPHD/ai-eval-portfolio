import pytest

from ft7_tag_facet_idx import (
    TagFacetIdxError,
    build_index,
    cards_for_tag,
    classify_slug,
    query_index,
    render_markdown,
    slugify,
    top_tags,
)

_CARDS = [
    {"id": "eval-lab", "title": "Eval Lab",
     "tags": ["LLM Eval", "benchmark", "latency"]},
    {"id": "safety-audit", "title": "Safety Audit",
     "tags": ["safety", "hallucination", "LLM Eval"]},
    {"id": "untagged", "title": "Untagged Card", "tags": []},
]


def test_dimension_classification_and_index():
    assert classify_slug("llm-eval") == "eval"
    assert classify_slug("latency-cost") == "systems"
    assert classify_slug("poetry") == "other"
    assert slugify("LLM Eval") == "llm-eval"
    index = build_index(_CARDS)
    eval_dim = index["dimensions"]["eval"]
    assert eval_dim["total_cards"] == 2
    # Case/punctuation-insensitive: both cards under one slug.
    assert eval_dim["tags"]["llm-eval"]["card_ids"] == ["eval-lab", "safety-audit"]
    assert eval_dim["tags"]["llm-eval"]["count"] == 2
    assert index["dimensions"]["systems"]["tags"]["latency"]["card_ids"] == ["eval-lab"]
    assert index["totals"] == {"cards": 3, "tagged_cards": 2, "untagged_cards": 1}
    assert query_index(index, "eval", "LLM Eval") == ["eval-lab", "safety-audit"]
    assert query_index(index, "eval", "missing") == []
    assert cards_for_tag(index, "safety") == ["safety-audit"]
    assert top_tags(index, "eval", limit=1)[0][0] == "llm-eval"


def test_validation_and_render():
    with pytest.raises(TagFacetIdxError):
        build_index([])
    with pytest.raises(TagFacetIdxError):
        build_index([{"id": "a"}, {"id": "a"}])
    with pytest.raises(TagFacetIdxError):
        build_index([{"id": "a", "tags": ["GlassThorn art"]}])
    with pytest.raises(TagFacetIdxError):
        query_index(build_index(_CARDS), "nope", "eval")
    table = render_markdown(build_index(_CARDS))
    assert "| eval | `llm-eval` | 2 | eval-lab, safety-audit |" in table
    assert "| systems | `latency` | 1 | eval-lab |" in table
