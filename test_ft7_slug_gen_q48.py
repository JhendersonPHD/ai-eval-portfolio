import pytest

from ft7_slug_gen_q48 import (
    AnchorSlugger,
    SlugGenError,
    extract_heading_slugs,
    is_valid_slug,
    render_markdown,
    slugify_heading,
    slugify_headings,
)


def test_slugify_rules():
    assert slugify_heading("Café & Crème: Results!") == "cafe-creme-results"
    assert slugify_heading("**Bold** `code` [Link](https://x.invalid)") == "bold-code-link"
    assert slugify_heading("Hello,  World--Again") == "hello-world-again"
    assert slugify_heading("!!!") == "section"
    assert slugify_heading("!!!", fallback="untitled") == "untitled"
    assert is_valid_slug("a-b_c1") and not is_valid_slug("A b") and not is_valid_slug("-x")


def test_stateful_dedupe_reserved_and_reset():
    slugger = AnchorSlugger(reserved={"overview"})
    assert slugger.slug("Overview") == "overview-1"
    assert slugger.slug("Results") == "results"
    assert slugger.slug("Results") == "results-1"
    assert slugger.slug("Results") == "results-2"
    slugger.reset()
    assert slugger.slug("Results") == "results"
    assert slugify_headings(["Dup", "Dup"]) == ["dup", "dup-1"]


def test_extract_headings_ignores_fences_and_frontmatter():
    md = ("---\ntitle: x\n---\n# Real Heading\n"
          "```\n# Not a heading\n```\n## Real **Sub** Section\n")
    entries = extract_heading_slugs(md)
    assert [(e["level"], e["slug"], e["line"]) for e in entries] == [
            (1, "real-heading", 4), (2, "real-sub-section", 8)]
    assert extract_heading_slugs(md, min_level=2)[0]["slug"] == "real-sub-section"
    assert "| 4 | 1 | Real Heading | `#real-heading` |" in render_markdown(entries)


def test_validation():
    with pytest.raises(SlugGenError):
        slugify_heading(42)
    with pytest.raises(SlugGenError):
        extract_heading_slugs("# x", min_level=3, max_level=2)
    with pytest.raises(SlugGenError):
        slugify_headings("not a list")
