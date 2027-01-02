import pytest

from ft7_toc_gen_r28 import (
    TocGenError, build_toc, extract_headings, render_toc_html,
    render_toc_markdown, slugify_github,
)

MD = """---
title: Demo
---
# Guide
## Install
### Advanced Install
## Install
```md
# Not a heading
```
## Usage
"""


def test_github_slug_rules():
    assert slugify_github("Hello, World! (v2)") == "hello-world-v2"
    assert slugify_github("Café & Crème") == "café-crème"
    assert slugify_github("!!!") == "section"


def test_extract_unique_slugs_and_fences():
    entries = extract_headings(MD)
    assert [(e["level"], e["slug"]) for e in entries] == [
        (1, "guide"), (2, "install"), (3, "advanced-install"),
        (2, "install-1"), (2, "usage")]
    assert extract_headings(MD, min_level=2)[0]["slug"] == "install"


def test_tree_and_renderers():
    toc = build_toc(MD)
    assert len(toc["tree"]) == 1
    guide = toc["tree"][0]
    assert [c["slug"] for c in guide["children"]] == ["install", "install-1", "usage"]
    assert guide["children"][0]["children"][0]["slug"] == "advanced-install"
    md = render_toc_markdown(toc)
    assert "- [Install](#install-1)" in md
    nav = render_toc_html(toc)
    assert '<a href="#advanced-install">Advanced Install</a>' in nav
    assert 'aria-current' not in nav
    with pytest.raises(TocGenError):
        extract_headings(MD, min_level=4, max_level=2)
