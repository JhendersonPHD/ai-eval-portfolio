import pytest

from ft7_proj_tag_match import (
    ProjTagMatchError,
    filter_projects,
    match_projects,
    normalize_tag,
    render_markdown,
)

PROJECTS = [
    {"id": "rag-eval", "title": "RAG evaluation harness", "summary": "Grounding metrics for retrieval pipelines.",
     "tags": ["RAG", "LLM Evals"], "outcomes": ["Cut hallucination rate by 40%"]},
    {"id": "video-poster", "title": "Showcase poster pack", "summary": "Poster hygiene for video clips.",
     "tags": ["video", "poster"], "outcomes": ["Shipped 12 posters"]},
    {"id": "agent-bench", "title": "Agent benchmark suite", "summary": "Multi-agent task completion benchmarks.",
     "tags": ["agents", "benchmarks"], "outcomes": ["Published leaderboard"]},
]

def test_tag_alias_and_mode():
    assert normalize_tag("LLM Evals!") == "evaluation"
    assert filter_projects(PROJECTS, tags=["evals"]) == ["rag-eval"]
    assert filter_projects(PROJECTS, tags=["agent", "benchmark"], mode="all") == ["agent-bench"]
    assert filter_projects(PROJECTS, tags=["agent", "benchmark"], mode="any") == ["agent-bench"]


def test_keyword_scoring_and_phrases():
    results = match_projects(PROJECTS, keywords=["hallucination"])
    assert [r["id"] for r in results] == ["rag-eval"] and results[0]["score"] == 1
    results = match_projects(PROJECTS, keywords=["agent"])
    assert results[0]["id"] == "agent-bench" and results[0]["score"] == 3  # title + body hit
    assert filter_projects(PROJECTS, keywords=["cut hallucination"]) == ["rag-eval"]


def test_combined_dimensions_and_validation():
    assert filter_projects(PROJECTS, tags=["rag"], keywords=["poster"]) == []
    assert filter_projects(PROJECTS, tags=["rag"], keywords=["grounding"]) == ["rag-eval"]
    with pytest.raises(ProjTagMatchError):
        match_projects(PROJECTS, mode="some")
    with pytest.raises(ProjTagMatchError):
        match_projects([{"title": "no id"}], tags=["rag"])
    assert len(match_projects(PROJECTS)) == 3  # empty query returns all
    assert "rag-eval" in render_markdown(match_projects(PROJECTS, tags=["rag"]))
