import json
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from project_search_index import IndexError_, build_index, dumps_index, index_markdown, search_index, tokenize, validate_entry  # noqa: E402

ENTRIES = [
    {"id": "zebra-eval", "title": "Zebra Evaluation Harness",
     "summary": "Measures zebra model accuracy on synthetic tasks.",
     "tags": ["evaluation", "accuracy"], "href": "case-studies/zebra.html",
     "category": "Case study"},
    {"id": "alpha-rag", "title": "Alpha RAG Retrieval Audit",
     "summary": "Audits retrieval precision for RAG pipelines.",
     "tags": ["rag", "retrieval"], "href": "case-studies/alpha-rag.html",
     "category": "Case study"},
]


def test_build_index_validates_sorts_and_counts():
    index = build_index(list(reversed(ENTRIES)))
    assert index["schema"] == "l3-portfolio/site-search-index/v1"
    assert index["count"] == 2
    assert [e["id"] for e in index["entries"]] == ["alpha-rag", "zebra-eval"]
    assert json.loads(dumps_index(index))["count"] == 2
    with pytest.raises(IndexError_):
        build_index(ENTRIES + [dict(ENTRIES[0])])  # duplicate id
    with pytest.raises(IndexError_):
        build_index([{"id": "Bad ID!", "title": "T", "href": "x.html"}])
    with pytest.raises(IndexError_):
        validate_entry({"id": "ok", "title": "GlassThorn study", "href": "x.html"})


def test_tokenize_and_search_ranking():
    assert tokenize("Eval, eval! AI a") == ["eval", "ai"]
    index = build_index(ENTRIES)
    hits = search_index(index, "evaluation accuracy")
    assert [h["id"] for h in hits] == ["zebra-eval"]  # title+tag+summary hits
    assert [h["id"] for h in search_index(index, "rag")] == ["alpha-rag"]
    assert search_index(index, "quantum") == []
    assert search_index(index, "a") == []  # single-char tokens dropped


def test_index_markdown_extracts_h1_and_summary():
    md = "# Case Study 99 — Demo Eval\n\nFirst paragraph summary here.\n\n## Details\n"
    entry = index_markdown(md, href="case-studies/demo.html",
                           tags=["eval"])
    assert entry["title"] == "Case Study 99 — Demo Eval"
    assert entry["summary"] == "First paragraph summary here."
    assert entry["id"] == "case-study-99-demo-eval"
    with pytest.raises(IndexError_):
        index_markdown("## No H1 here\n", href="x.html")
