import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from citation_bib_fmt import (  # noqa: E402
    BibError, dedupe_entries, format_bibliography, format_entry,
    normalize_entry, normalize_url, render_bibliography_html,
)

GOOD = {"title": "EvalBench: Reproducible LLM Evaluation Harness",
        "authors": ["Henderson, J."], "year": 2026,
        "url": "https://example.org/evalbench?utm_source=news&id=42.",
        "publisher": "EvalBench Project", "accessed": "2027-01-01",
        "note": "Version 1.2.0"}


def test_format_bibliography_numbered_and_url_hygiene():
    out = format_bibliography([GOOD])
    assert out == (
        "[1] Henderson, J. EvalBench: Reproducible LLM Evaluation Harness. "
        "EvalBench Project. 2026. https://example.org/evalbench?id=42 "
        "(accessed 2027-01-01). Version 1.2.0.\n")


def test_normalize_url_strips_tracking_and_punctuation():
    assert normalize_url(" https://example.org/x?fbclid=1&utm_medium=m&a=2); ") == \
        "https://example.org/x?a=2"
    assert normalize_url("https://example.org/x?utm_source=only") == "https://example.org/x"
    for bad in ("ftp://x", "https://exa mple.org", "", 42, "example.org/x"):
        with pytest.raises(BibError):
            normalize_url(bad)


def test_dedupe_by_url_then_title_year_first_wins():
    entries = [
        {"title": "Paper A", "url": "https://example.org/a?utm_campaign=x"},
        {"title": "Paper A (duplicate)", "url": "https://example.org/a"},
        {"title": "Paper B", "year": 2025},
        {"title": "paper b!", "year": 2025},
        {"title": "Paper B", "year": 2026},
    ]
    deduped = dedupe_entries(entries)
    assert [e["title"] for e in deduped] == ["Paper A", "Paper B", "Paper B"]
    assert deduped[0]["url"] == "https://example.org/a"
    assert format_bibliography(entries).count("\n") == 3


def test_validation_and_aliases():
    assert normalize_entry({"title": "T", "source": "Docs"})["publisher"] == "Docs"
    for bad in ({"authors": ["A"]}, {"title": "T", "authors": []},
                {"title": "T", "year": 1800}, {"title": "T", "accessed": "2027-02-30"},
                {"title": "GlassThorn study", "authors": ["A"]},
                {"title": "T", "authors": ["L2 Team"]}, "nope"):
        with pytest.raises(BibError):
            normalize_entry(bad)
    assert format_entry({"title": "Solo"}, 1) == "[1] Solo."
    with pytest.raises(BibError):
        format_entry({"title": "Solo"}, 0)


def test_html_escaped_linked_and_sorted():
    out = render_bibliography_html([
        {"title": "Zebra <Study>", "authors": ["Zed, A."], "url": "https://example.org/z"},
        {"title": "Alpha", "authors": ["Able, B."]},
    ], sort=True)
    assert out.startswith('<ol data-schema="l3-portfolio/citation-bib/v1">')
    assert out.index("Able, B.") < out.index("Zed, A.")
    assert "Zebra &lt;Study&gt;" in out
    assert '<a href="https://example.org/z">https://example.org/z</a>' in out
    assert render_bibliography_html([]) == \
        '<ol data-schema="l3-portfolio/citation-bib/v1"></ol>\n'
