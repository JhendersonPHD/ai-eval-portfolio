import pytest

from ft7_card_flt_r28 import (
    CardFltError, available_metrics, facet_counts, filter_facets,
    filter_projects, render_markdown,
)

PROJECTS = [
    {"id": "cs13", "title": "Grounding", "domain": "Vision",
     "stack": ["Python", "pytest"],
     "metrics": {"grounding_accuracy": 0.8542, "n": 240}},
    {"id": "cs10", "title": "MCP firewall", "domains": ["agents", "Agents"],
     "technologies": ["python", "pytest"],
     "metrics": [{"name": "pass_rate", "value": 1.0}]},
    {"id": "cs34", "title": "Citation Pareto", "domain": "rag",
     "stack": ["Python", "numpy"], "metrics": {"faithfulness": None, "n": 0}},
    {"id": "draft", "title": "Draft", "domain": "rag", "stack": ["Rust"],
     "metrics": []},
]


def _ids(projects):
    return [p["id"] for p in projects]


def test_domain_stack_and_metric_facets():
    # OR within domain, AND across facets, case-insensitive.
    assert _ids(filter_projects(PROJECTS, domains=["VISION", "rag"],
                                stack="python")) == ["cs13", "cs34"]
    # require_metrics: all present; zero counts, None does not.
    assert _ids(filter_projects(PROJECTS, require_metrics=["n"])) == ["cs13", "cs34"]
    assert _ids(filter_projects(PROJECTS, require_metrics=["faithfulness"])) == []
    assert _ids(filter_projects(PROJECTS, any_metrics=["pass_rate", "n"])) == [
        "cs13", "cs10", "cs34"]
    assert _ids(filter_projects(PROJECTS, has_metrics=False)) == ["draft"]
    assert _ids(filter_projects(PROJECTS, has_metrics=True)) == ["cs13", "cs10", "cs34"]
    assert _ids(filter_projects(PROJECTS)) == ["cs13", "cs10", "cs34", "draft"]


def test_available_metrics_and_facet_counts():
    assert available_metrics(PROJECTS[0]) == {"grounding_accuracy", "n"}
    assert available_metrics(PROJECTS[2]) == {"n"}  # None excluded, 0 kept
    assert available_metrics(PROJECTS[3]) == set()
    # Deduped per project ("agents" twice on cs10 counts once); desc then asc.
    assert list(facet_counts(PROJECTS, "domain").items()) == [
        ("rag", 2), ("agents", 1), ("vision", 1)]
    assert facet_counts(PROJECTS, "stack") == {
        "python": 3, "pytest": 2, "numpy": 1, "rust": 1}
    with pytest.raises(CardFltError):
        facet_counts(PROJECTS, "tags")


def test_filter_facets_report_and_render():
    report = filter_facets(PROJECTS, domains="rag", has_metrics=True)
    assert report["total"] == 4 and report["matched"] == 1
    assert report["project_ids"] == ["cs34"]
    # Facet counts describe the unfiltered catalogue.
    assert report["facets"]["domain"]["rag"] == 2
    md = render_markdown(report)
    assert "# Project filter facets: 1/4 matched" in md and "- cs34" in md
    with pytest.raises(CardFltError):
        render_markdown({"schema": "nope"})


def test_validation_and_no_mutation():
    snapshot = [dict(p) for p in PROJECTS]
    filter_projects(PROJECTS, domains="rag")
    assert PROJECTS == snapshot
    with pytest.raises(CardFltError):
        filter_projects([{"title": "no id"}])
    with pytest.raises(CardFltError):
        filter_projects(PROJECTS, has_metrics="yes")
    with pytest.raises(CardFltError):
        filter_projects(PROJECTS, domains=42)
    with pytest.raises(CardFltError):
        available_metrics({"metrics": 42})
