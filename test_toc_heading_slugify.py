import pytest

from toc_heading_slugify import (
    SlugError,
    UniqueSlugger,
    build_toc,
    extract_headings,
    render_toc_markdown,
    slugify_heading,
    slugify_headings,
)


def test_slugify_github_style():
    assert slugify_heading("Hello, World!") == "hello-world"
    assert slugify_heading("  **Bold** `code` [Link](https://x.test)  ") == "bold-code-link"
    assert slugify_heading("Café & Crème brûlée") == "café-crème-brûlée"
    assert slugify_heading("!!!") == "heading"
    assert slugify_heading("!!!", fallback="untitled") == "untitled"
    assert slugify_heading("foo_bar baz") == "foo-bar-baz"
    with pytest.raises(SlugError):
        slugify_heading(42)


def test_unique_slugger_collision_suffixes():
    slugger = UniqueSlugger()
    assert slugger.slug("Setup") == "setup"
    assert slugger.slug("Setup") == "setup-1"
    assert slugger.slug("Setup 1") == "setup-1-1"  # literal heading, base taken
    assert slugger.slug("Setup") == "setup-2"
    assert slugger.used == {"setup", "setup-1", "setup-1-1", "setup-2"}
    slugger.reset()
    assert slugger.slug("Setup") == "setup"


def test_extract_headings_skips_fences():
    markdown = (
        "# Real Heading\n"
        "```\n# Not a heading\n```\n"
        "## Second Heading ##\n"
        "text\n"
        "### Third\n"
    )
    assert extract_headings(markdown) == [
        {"level": 1, "text": "Real Heading", "line": 1},
        {"level": 2, "text": "Second Heading", "line": 5},
        {"level": 3, "text": "Third", "line": 7},
    ]


def test_build_toc_and_render():
    markdown = "# Guide\n## Install\n## Install\n### Deep\n"
    entries = build_toc(markdown, max_depth=2)
    assert [(e["text"], e["slug"]) for e in entries] == [
        ("Guide", "guide"),
        ("Install", "install"),
        ("Install", "install-1"),
    ]
    assert render_toc_markdown(entries) == (
        "- [Guide](#guide)\n"
        "  - [Install](#install)\n"
        "  - [Install](#install-1)"
    )
    assert slugify_headings(["Dup", {"level": 2, "text": "Dup"}]) == [
        {"level": None, "text": "Dup", "slug": "dup"},
        {"level": 2, "text": "Dup", "slug": "dup-1"},
    ]
    with pytest.raises(SlugError):
        build_toc(markdown, max_depth=7)
