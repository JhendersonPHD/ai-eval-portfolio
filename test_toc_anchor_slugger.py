import pytest

from toc_anchor_slugger import (
    Slugger,
    build_toc_tree,
    extract_headings,
    render_toc_html,
    render_toc_markdown,
    slugify,
)

DOC = """# Case Study Title

## Methods & Results!

### **Detailed** [Analysis](https://example.com) `code`

## Methods & Results!

```md
## Not A Heading
```

## Custom Section {#my-anchor}

Setext Section
==============



## Results
"""


def test_slugify_strips_inline_and_punctuation():
    assert slugify("**Detailed** [Analysis](x) `code`") == "detailed-analysis-code"
    assert slugify("Methods & Results!") == "methods-results"
    assert slugify("!!!") == "section"
    assert slugify("Café — 100%") == "café-100"
    with pytest.raises(ValueError):
        slugify(42)


def test_slugger_unique_and_skips_literal_suffix():
    slugger = Slugger()
    assert slugger.slug("Foo") == "foo"
    assert slugger.slug("Foo 1") == "foo-1"
    assert slugger.slug("Foo") == "foo-2"
    assert slugger.slug("Foo") == "foo-3"
    assert "foo-2" in slugger.used


def test_extract_headings_fences_explicit_and_setext():
    headings = extract_headings(DOC)
    by_line = {h["line"]: h for h in headings}
    assert by_line[3]["slug"] == "methods-results"
    assert by_line[5]["text"] == "Detailed Analysis code"
    assert by_line[5]["slug"] == "detailed-analysis-code"
    assert by_line[7]["slug"] == "methods-results-1"
    assert "Not A Heading" not in {h["text"] for h in headings}
    assert by_line[13]["slug"] == "my-anchor"
    assert by_line[13]["text"] == "Custom Section"
    assert by_line[15]["level"] == 1  # setext ===
    assert by_line[15]["slug"] == "setext-section"


def test_build_toc_tree_nests_by_level_and_excludes_h1():
    tree = build_toc_tree(DOC)
    assert [n["slug"] for n in tree] == ["methods-results",
                                         "methods-results-1",
                                         "my-anchor", "results"]
    assert tree[0]["children"][0]["slug"] == "detailed-analysis-code"
    assert tree[0]["href"] == "#methods-results"


def test_build_toc_tree_skipped_levels_nest_under_nearest_lower():
    tree = build_toc_tree("## Parent\n\n#### Deep Child\n\n## Sibling\n")
    assert [n["slug"] for n in tree] == ["parent", "sibling"]
    assert tree[0]["children"][0]["slug"] == "deep-child"


def test_render_html_and_markdown():
    tree = build_toc_tree("## Parent <b>Bold</b>\n\n### Child\n")
    markup = render_toc_html(tree)
    assert '<nav aria-label="Table of contents">' in markup
    assert 'href="#parent-bold"' in markup
    assert "Parent &lt;b&gt;Bold&lt;/b&gt;" in markup or "Parent Bold" in markup
    assert markup.count("<ul") == 2
    md = render_toc_markdown(tree)
    assert md == "- [Parent Bold](#parent-bold)\n  - [Child](#child)"
    with pytest.raises(ValueError):
        render_toc_html([])
