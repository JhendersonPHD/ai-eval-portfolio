import pytest

from anchor_id_dedupe import (
    AnchorDeduplicator,
    AnchorError,
    build_outline,
    dedupe_headings,
    dedupe_ids,
    extract_html_headings,
    find_duplicate_ids,
    inject_ids_into_html,
    slugify_heading,
    validate_ids,
)


def test_slugify_url_safe_and_transliterates():
    assert slugify_heading("Café: Results & Analysis!") == "cafe-results-analysis"
    assert slugify_heading("  <b>Pass@k</b>  Metrics ") == "pass-k-metrics"
    assert slugify_heading("!!!") == "section"
    assert slugify_heading("Results (v2.1)") == "results-v2-1"


def test_dedupe_headings_suffixes_repeats_and_skips_literal_suffix():
    out = dedupe_headings([
        {"level": 2, "text": "Results"},
        {"level": 2, "text": "Results"},
        {"level": 2, "text": "Results 2"},  # literal takes results-2
        {"level": 2, "text": "Results"},
    ])
    assert [h["id"] for h in out] == [
        "results", "results-2", "results-2-2", "results-3",
    ]
    assert all(h["slug"] == "results" or h["slug"] == "results-2" for h in out)


def test_explicit_ids_kept_when_valid_and_free():
    deduper = AnchorDeduplicator(reserved=["overview"])
    assert deduper.register("Intro", explicit_id="Overview") == "overview-2"
    assert deduper.register("Intro", explicit_id="Custom_ID") == "custom_id"
    assert deduper.register("Intro", explicit_id="not valid!") == "intro"


def test_build_outline_nests_by_level():
    out = dedupe_headings([
        (1, "Case Study"),
        (2, "Method"),
        (3, "Data"),
        (2, "Results"),
        (3, "Data"),  # duplicate text under a different parent
    ])
    outline = build_outline(out)
    assert [n["id"] for n in outline] == ["case-study"]
    method, results = outline[0]["children"]
    assert method["id"] == "method"
    assert [c["id"] for c in method["children"]] == ["data"]
    assert [c["id"] for c in results["children"]] == ["data-2"]


def test_extract_and_inject_preserves_other_attributes():
    source = (
        '<h1 id="old">Case Study</h1>'
        '<h2 class="x">Results</h2>'
        '<p id="results">body</p>'
        "<h2>Results</h2>"
    )
    headings = extract_html_headings(source)
    assert [(h["level"], h["text"], h["id"]) for h in headings] == [
        (1, "Case Study", "old"),
        (2, "Results", None),
        (2, "Results", None),
    ]
    rewritten, assigned = inject_ids_into_html(source, reserved=["results"])
    assert [h["id"] for h in assigned] == ["old", "results-2", "results-3"]
    assert '<h1 id="old">Case Study</h1>' in rewritten
    assert '<h2 id="results-2" class="x">Results</h2>' in rewritten
    assert '<h2 id="results-3">Results</h2>' in rewritten
    assert '<p id="results">body</p>' in rewritten


def test_audit_helpers_and_air_gap():
    assert find_duplicate_ids(["a", "B", "a", "c"]) == {"a": 2}
    assert validate_ids(["ok", "Bad ID", "ok"]) == [
        {"id": "Bad ID", "problem": "not URL-safe"},
        {"id": "ok", "problem": "duplicate"},
    ]
    assert dedupe_ids(["Results", "results", "RESULTS"]) == [
        "results", "results-2", "results-3",
    ]
    with pytest.raises(AnchorError):
        dedupe_headings([{"level": 2, "text": "GlassThorn consulting SOW"}])
    assert dedupe_headings(
        [{"level": 2, "text": "GlassThorn consulting SOW"}], strict_air_gap=False
    )[0]["id"] == "glassthorn-consulting-sow"
