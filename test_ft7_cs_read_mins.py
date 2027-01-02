import pytest

from ft7_cs_read_mins import (
    ReadMinsError,
    estimate_markdown,
    format_read_time,
    render_markdown,
)

DOC = """---
title: Case Study
draft: true
---
# Case Study

This is a test case study with [a link label](https://example.com/page) and `inline code` here.

```python
print("hello world")
```

![alt text here](poster.webp)

- bullet one with words
- bullet two with words
"""


def test_clean_totals_exclude_frontmatter_images_and_syntax():
    result = estimate_markdown(DOC)
    # Prose: heading words (2) + paragraph (excluding link URL, inline code) + bullets (8)
    # Code: fenced (2) + inline (2)
    assert result["code_words"] == 5  # fenced 3 (print/hello/world) + inline 2
    assert result["words"] == 22  # heading 2 + paragraph 12 + bullets 8
    assert result["total_words"] == result["words"] + result["code_words"]
    assert result["minutes"] == 1  # ceil of a small fraction


def test_minutes_ceil_and_empty():
    assert estimate_markdown("")["minutes"] == 0
    assert estimate_markdown("   \n\n")["words"] == 0
    text = "word " * 200
    assert estimate_markdown(text)["minutes"] == 1
    assert estimate_markdown("word " * 201)["minutes"] == 2
    assert estimate_markdown(text, wpm=100)["minutes"] == 2


def test_format_and_render():
    result = estimate_markdown("word " * 201)
    assert format_read_time(result) == "2 min read"
    assert "2 min read" in render_markdown(result)
    with pytest.raises(ReadMinsError):
        estimate_markdown(42)
    with pytest.raises(ReadMinsError):
        estimate_markdown("x", wpm=0)
