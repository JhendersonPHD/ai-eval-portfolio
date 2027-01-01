import pytest

from eval_tag_taxonomy import (
    TaxonomyError,
    canonical_taxonomy,
    normalize_tags,
    render_taxonomy_markdown,
    summarize_taxonomy,
    validate_manifests,
    validate_tags,
)

GOOD = {"domain": "reasoning", "difficulty": "hard", "modality": "text"}
BAD = {"domain": "philosophy", "difficulty": "extreme", "modality": "smell"}


def test_valid_tags_and_normalization():
    assert validate_tags(GOOD) == []
    assert normalize_tags(
        {"domain": "Reasoning", "difficulty": "HARD", "modality": ["Text", "text", "IMAGE"]}
    ) == {"domain": ["reasoning"], "difficulty": ["hard"], "modality": ["text", "image"]}
    assert canonical_taxonomy()["difficulty"] == ["easy", "expert", "hard", "medium"]


def test_issue_reporting():
    issues = validate_tags(BAD)
    assert len(issues) == 3
    assert any("philosophy" in issue for issue in issues)
    assert validate_tags({"difficulty": "easy"}) == ["domain: missing"]
    assert validate_tags({"domain": "coding", "difficulty": "easy", "topic": "x"})[0].startswith("topic: unknown dimension")
    assert validate_tags({"domain": [], "difficulty": "easy"}) == ["domain: expected a string or non-empty list"]
    assert validate_tags("nope") == ["tags: expected a dict"]
    with pytest.raises(TaxonomyError):
        normalize_tags(BAD)


def test_manifest_batch_duplicates_and_summary():
    manifests = [
        {"id": "bench-a", "tags": GOOD},
        {"id": "bench-b", "tags": {"domain": "coding", "difficulty": "medium", "modality": "code"}},
        {"id": "bench-a", "tags": GOOD},
        {"id": "bench-c", "tags": BAD},
    ]
    results = validate_manifests(manifests)
    assert results[0]["issues"] == []
    assert results[2]["issues"] == ["id: duplicate 'bench-a'"]
    assert len(results[3]["issues"]) == 3
    summary = summarize_taxonomy(manifests)
    assert summary["total"] == 4 and summary["valid"] == 2 and summary["invalid"] == 2
    assert summary["counts"]["domain"] == {"reasoning": 1, "coding": 1}
    assert summary["counts"]["difficulty"] == {"hard": 1, "medium": 1}
    with pytest.raises(TaxonomyError):
        validate_manifests([])


def test_markdown_render():
    markdown = render_taxonomy_markdown(
        [{"id": "bench-a", "tags": GOOD}, {"id": "bench-c", "tags": BAD}]
    )
    assert "| Manifest | domain | difficulty | modality | status |" in markdown
    assert "| bench-a | reasoning | hard | text | valid |" in markdown
    assert "| bench-c | philosophy | extreme | smell | 3 issue(s) |" in markdown
