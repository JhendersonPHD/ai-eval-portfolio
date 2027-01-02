import pytest

from ft7_kbd_idx_r05 import (
    KbdIdxError, build_index, from_json, render_markdown, search, stats,
    to_json, tokenize,
)

DOCS = [
    {"id": "eval-latency", "title": "Eval Latency Dashboard",
     "tags": ["evaluation", "latency", "dashboard"],
     "summary": "Latency tracking for model evaluation pipelines."},
    {"id": "rag-quality", "title": "RAG Quality Suite",
     "tags": ["rag", "evaluation"],
     "summary": "Retrieval quality evaluation with grounded metrics."},
]


def test_tokenize_folds_and_drops_stopwords():
    assert tokenize("The Café — eval, latency!") == ["cafe", "eval", "latency"]
    assert tokenize("a an the") == []
    with pytest.raises(KbdIdxError):
        tokenize(42)


def test_index_weights_rank_tags_above_summary():
    index = build_index(DOCS)
    assert stats(index)["num_docs"] == 2
    results = search(index, "evaluation")
    assert [r["id"] for r in results] == ["eval-latency", "rag-quality"]
    assert results[0]["score"] == 3 + 1  # tag hit + summary hit
    assert search(index, "evaluation latency", mode="and")[0]["id"] == "eval-latency"
    assert search(index, "evaluation latency", mode="and") != search(
        index, "evaluation latency", mode="or")


def test_duplicate_id_and_json_round_trip():
    with pytest.raises(KbdIdxError):
        build_index([DOCS[0], DOCS[0]])
    index = build_index(DOCS)
    restored = from_json(to_json(index))
    assert search(restored, "rag") == search(index, "rag")
    assert "eval-latency" in render_markdown(search(index, "evaluation"))
