import pytest

from ft7_tag_norm_r19 import (
    TagNormError, canonical_tag, clean_project, normalize_tags,
    render_markdown,
)


def test_canonical_tag_aliases_and_variants():
    assert canonical_tag("Machine-Learning") == "Machine Learning"
    assert canonical_tag("MACHINE_LEARNING") == "Machine Learning"
    assert canonical_tag("llm") == "LLM"
    assert canonical_tag("Large Language Model") == "LLM"
    assert canonical_tag("k8s") == "Kubernetes"
    assert canonical_tag("  custom   skill  ") == "custom skill"
    assert canonical_tag("   ") == ""
    with pytest.raises(TagNormError):
        canonical_tag(42)


def test_normalize_tags_dedup_first_seen():
    assert normalize_tags(
        ["Python", "python", "PYTHON", "machine-learning",
         "Machine Learning", "custom skill", "Custom Skill", "  "]
    ) == ["Python", "Machine Learning", "custom skill"]
    assert normalize_tags("Python, pytest; machine learning") == [
        "Python", "pytest", "Machine Learning"]
    assert normalize_tags([{"name": "RAG"}, {"label": "rag"}]) == ["RAG"]
    with pytest.raises(TagNormError):
        normalize_tags(42)


def test_clean_project_copies_and_reports():
    project = {"id": "cs1", "tags": ["Python", "python", "k8s"]}
    result = clean_project(project)
    assert result["tags"] == ["Python", "Kubernetes"]
    assert result["dropped"] == ["python"]
    assert project["tags"] == ["Python", "python", "k8s"]  # unmutated
    assert "Python" in render_markdown(result)
    with pytest.raises(TagNormError):
        clean_project(["not-a-dict"])
