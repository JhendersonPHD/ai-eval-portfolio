import pytest

from ft7_r0905_study_flt import (
    StudyFltError, build_study_index, facet_counts, filter_studies,
    render_markdown, study_facets,
)

STUDIES = [
    {"id": "rag-eval", "domain": "Retrieval-Augmented Generation",
     "metric_family": ["faithfulness", "latency"], "demo_type": "interactive",
     "status": "published"},
    {"id": "agent-eval", "domain": "agents", "metric_family": "accuracy",
     "demo_type": "video", "published": True},
    {"id": "draft-cost", "domain": "agents", "metric_family": "cost",
     "demo_type": "static", "status": "draft"},
    {"id": "prompt-eval", "domain": "prompting", "demo_type": "notebook"},
]


def test_build_index_published_only_and_aliases():
    index = build_study_index(STUDIES)
    assert index["total"] == 4 and index["published"] == 3
    assert index["excluded"] == 1
    assert index["facets"]["domain"]["rag"] == ["rag-eval"]
    assert index["facets"]["metric_family"]["faithfulness"] == ["rag-eval"]
    assert "draft-cost" not in index["studies"]
    assert study_facets({"domain": "RAG"})["domain"] == ["rag"]


def test_filter_and_across_or_within():
    index = build_study_index(STUDIES)
    assert filter_studies(index, domain="agents") == ["agent-eval"]
    assert filter_studies(index, domain=["agents", "rag"]) == \
        ["agent-eval", "rag-eval"]
    assert filter_studies(index, domain="agents",
                          metric_family="accuracy") == ["agent-eval"]
    assert filter_studies(index, domain="agents",
                          metric_family="latency") == []
    assert filter_studies(index, demo_type="notebook") == ["prompt-eval"]
    assert filter_studies(index) == ["agent-eval", "prompt-eval", "rag-eval"]


def test_unclassified_and_counts():
    index = build_study_index(STUDIES)
    # prompt-eval has no metric_family -> unclassified bucket.
    assert index["facets"]["metric_family"]["unclassified"] == ["prompt-eval"]
    counts = facet_counts(index, "domain")
    assert counts[0] == ("agents", 1) or counts[0][1] == max(c for _, c in counts)
    assert "## domain" in render_markdown(index)
    with pytest.raises(StudyFltError):
        facet_counts(index, "bogus")


def test_validation_errors():
    with pytest.raises(StudyFltError):
        build_study_index([{"id": "x"}, {"id": "x"}])
    with pytest.raises(StudyFltError):
        build_study_index([{"domain": "rag"}])
    with pytest.raises(StudyFltError):
        build_study_index([])
    with pytest.raises(StudyFltError):
        build_study_index([{"id": "GlassThorn-study"}])
