import pytest

from project_tag_taxonomy import (
    TaxonomyError,
    build_taxonomy_index,
    canonicalize_tags,
    normalize_projects,
    normalize_tag,
    render_tag_chips_html,
    render_taxonomy_markdown,
)


def test_normalize_tag_synonyms_and_variants():
    assert normalize_tag("ML") == "Machine Learning"
    assert normalize_tag("#machine-learning") == "Machine Learning"
    assert normalize_tag("llm-eval") == "LLM Evaluation"
    assert normalize_tag("a11y") == "Accessibility"
    assert normalize_tag("  Python  ") == "Python"


def test_normalize_tag_unknown_title_cased_and_errors():
    assert normalize_tag("quantum-computing") == "Quantum Computing"
    with pytest.raises(TaxonomyError):
        normalize_tag("GlassThorn")
    with pytest.raises(TaxonomyError):
        normalize_tag("   ")
    with pytest.raises(TaxonomyError):
        normalize_tag(42)


def test_canonicalize_dedupes_first_seen_order():
    assert canonicalize_tags(["ml", "Python", "machine learning", "#python",
                              "llm-eval", ""]) == [
        "Machine Learning", "Python", "LLM Evaluation"]
    assert canonicalize_tags("ml") == ["Machine Learning"]
    assert canonicalize_tags([]) == []


def test_custom_synonyms_extend_and_conflict():
    custom = {"Robotics": ["robotics", "bots"]}
    assert normalize_tag("bots", synonyms=custom) == "Robotics"
    assert normalize_tag("ml", synonyms=custom) == "Machine Learning"
    with pytest.raises(TaxonomyError):
        normalize_tag("x", synonyms={"A": ["shared"], "B": ["shared"]})
    with pytest.raises(TaxonomyError):
        normalize_tag("x", synonyms={"A": []})


def test_normalize_projects_reports_collapsed_and_preserves_input():
    projects = [{"id": "p1", "tags": ["ml", "machine-learning", "docs"]},
                {"id": "p2", "tags": ["Python"]}]
    out = normalize_projects(projects)
    assert out[0]["canonical_tags"] == ["Machine Learning", "Documentation"]
    assert out[0]["collapsed"] == 1
    assert out[1]["canonical_tags"] == ["Python"]
    assert "canonical_tags" not in projects[0]
    with pytest.raises(TaxonomyError):
        normalize_projects([{"tags": []}])


def test_build_index_sorted_by_count_then_name():
    projects = [{"id": "p1", "tags": ["ml", "docs"]},
                {"id": "p2", "tags": ["machine learning"]},
                {"id": "p3", "tags": ["python"]}]
    index = build_taxonomy_index(projects)
    assert index["total_projects"] == 3
    assert index["entries"][0] == {"tag": "Machine Learning", "count": 2,
                                   "project_ids": ["p1", "p2"]}
    assert [e["tag"] for e in index["entries"][1:]] == [
        "Documentation", "Python"]


def test_renderers_escape_and_format():
    md = render_taxonomy_markdown(build_taxonomy_index(
        [{"id": "p1", "tags": ["ml"]}]))
    assert "| Machine Learning | 1 | p1 |" in md
    assert render_tag_chips_html(["A & B", "Python"]) == (
        '<span class="tag-chip">A &amp; B</span>'
        '<span class="tag-chip">Python</span>')
