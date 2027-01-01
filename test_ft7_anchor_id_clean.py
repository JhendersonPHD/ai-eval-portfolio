import pytest

from ft7_anchor_id_clean import (
    AnchorIdError,
    is_valid_anchor_id,
    normalize_anchor_href,
    normalize_anchor_id,
    normalize_anchor_ids,
    render_markdown,
)


def test_normalize_bare_and_href_forms():
    assert normalize_anchor_id("Section 1.2: Results!") == "section-1-2-results"
    assert normalize_anchor_id("#My_ID") == "my-id"
    assert normalize_anchor_id("https://example.test/page#Metrics & Methods") == "metrics-methods"
    assert normalize_anchor_id("caf%C3%A9%20results") == "cafe-results"
    assert normalize_anchor_id("  Café — Résultats  ") == "cafe-resultats"
    assert normalize_anchor_id("!!!") == "section"
    assert normalize_anchor_id("!!!", fallback="untitled") == "untitled"
    with pytest.raises(AnchorIdError):
        normalize_anchor_id(42)


def test_validity_href_and_truncation():
    assert is_valid_anchor_id("metrics-2026") is True
    assert is_valid_anchor_id("Metrics") is False
    assert is_valid_anchor_id("-leading") is False
    assert is_valid_anchor_id("") is False
    assert normalize_anchor_href("My Section") == "#my-section"
    assert normalize_anchor_id("very long section title here", max_length=12) == "very-long"
    assert normalize_anchor_id("abcdefghijklmnop", max_length=5) == "abcde"
    with pytest.raises(AnchorIdError):
        normalize_anchor_id("x", max_length=0)


def test_batch_dedupe_and_markdown():
    assert normalize_anchor_ids(["Results", "#results", "RESULTS!", "Other"]) == [
        "results", "results-2", "results-3", "other"]
    md = render_markdown([("My Section", "#my-section")])
    assert "| `My Section` | `#my-section` |" in md
    assert "| _(none)_ | _(none)_ |" in render_markdown([])
