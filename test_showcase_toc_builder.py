import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from showcase_toc_builder import TocError, build_toc, extract_headings, render_toc_html, slugify  # noqa: E402

MD = """# Case Study 99 — Demo

Intro text.

## Context & Background

Body.

### Sub-detail <script>

Body.

## Context & Background

Duplicate heading.

```markdown
## Not a heading (fenced)
```

## Results
"""


def test_slugify():
    assert slugify("Context & Background!") == "context-background"
    assert slugify("  Hello, World  ") == "hello-world"
    assert slugify("!!!") == "section"


def test_extract_headings_skips_fences_and_dedupes():
    headings = extract_headings(MD)
    assert [(h["level"], h["slug"]) for h in headings] == [
        (1, "case-study-99-demo"),
        (2, "context-background"),
        (3, "sub-detail-script"),
        (2, "context-background-1"),
        (2, "results"),
    ]


def test_build_toc_excludes_h1_and_validates():
    toc = build_toc(MD)
    assert [e["slug"] for e in toc] == [
        "context-background", "sub-detail-script",
        "context-background-1", "results"]
    with pytest.raises(TocError):
        build_toc("# Only a title\n")
    with pytest.raises(TocError):
        build_toc("## L2 GlassThorn leak\n")
    with pytest.raises(TocError):
        extract_headings("")


def test_render_toc_html_accessible_and_escaped():
    html_out = render_toc_html(MD)
    assert '<nav aria-label="Table of contents"' in html_out
    assert 'href="#context-background"' in html_out
    assert 'href="#context-background-1"' in html_out
    assert "Sub-detail &lt;script&gt;" in html_out
    assert 'href="#case-study-99-demo"' not in html_out  # H1 excluded
    assert html_out.count("<ul>") >= 2  # nested list for H3
    with pytest.raises(TocError):
        render_toc_html(MD, title="  ")
