import pytest

from portfolio_tag_cloud import (build_tag_index, normalize_tag,
                                 projects_for_tag, render_tag_cloud_html)

PROJECTS = [
    {"id": "rag-lab", "tags": ["RAG", "evaluation", "rag"]},
    {"id": "judge-toolkit", "tags": ["evaluation", "judges"]},
    {"id": "agent-bench", "tags": ["agents", "evaluation"]},
]


def test_counts_sorted_and_deduped_per_project():
    index = build_tag_index(PROJECTS)
    assert index["total_projects"] == 3
    assert index["unique_tags"] == 4
    assert index["counts"][0] == {"tag": "evaluation", "count": 3,
                                  "projects": ["rag-lab", "judge-toolkit",
                                               "agent-bench"],
                                  "weight": 5}
    # "RAG" + "rag" in one project count once.
    assert index["by_tag"]["rag"] == ["rag-lab"]
    assert [c["tag"] for c in index["counts"]] == [
        "evaluation", "agents", "judges", "rag"]


def test_weights_scale_with_count():
    index = build_tag_index(PROJECTS)
    weights = {c["tag"]: c["weight"] for c in index["counts"]}
    assert weights["evaluation"] == 5
    assert weights["rag"] == 2  # round(5 * 1/3) = 2
    assert all(1 <= w <= 5 for w in weights.values())


def test_min_count_filter_keeps_lookup_maps():
    index = build_tag_index(PROJECTS, min_count=2)
    assert [c["tag"] for c in index["counts"]] == ["evaluation"]
    assert index["by_tag"]["rag"] == ["rag-lab"]  # lookup maps unfiltered


def test_projects_for_tag_normalizes():
    index = build_tag_index(PROJECTS)
    assert projects_for_tag(index, "  Evaluation ") == [
        "rag-lab", "judge-toolkit", "agent-bench"]
    assert projects_for_tag(index, "missing") == []


def test_by_project_map_and_string_tags():
    index = build_tag_index(
        [{"name": "demo", "tags": "RAG, agents; evaluation"}])
    assert index["by_project"]["demo"] == ["agents", "evaluation", "rag"]


def test_validation_errors():
    with pytest.raises(ValueError):
        build_tag_index([])
    with pytest.raises(ValueError):
        build_tag_index([{"id": "a"}, {"id": "a"}])
    with pytest.raises(ValueError):
        build_tag_index([{"tags": ["x"]}])
    with pytest.raises(ValueError):
        build_tag_index([{"id": "a", "tags": ["GlassThorn"]}])
    with pytest.raises(ValueError):
        build_tag_index([{"id": "a", "tags": ["  "]}])
    with pytest.raises(ValueError):
        normalize_tag(42)


def test_render_tag_cloud_html():
    index = build_tag_index(PROJECTS)
    html_out = render_tag_cloud_html(index)
    assert '<div class="tag-cloud">' in html_out
    assert 'href="#tag-evaluation"' in html_out
    assert 'class="tag tag-w5"' in html_out
    limited = render_tag_cloud_html(index, max_tags=1)
    assert limited.count("<a ") == 1
    assert "evaluation" in limited and "rag" not in limited
    with pytest.raises(ValueError):
        render_tag_cloud_html(index, max_tags=0)


def test_wrapper_input():
    index = build_tag_index({"projects": PROJECTS})
    assert index["total_projects"] == 3
