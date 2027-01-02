import pytest

from ft7_read_tm_r28 import (
    ReadTmError, count_words, estimate_many, estimate_read_time,
    render_markdown, split_frontmatter, split_prose_and_code,
)

ARTICLE = """---
title: Grounding eval
tags: [vision, eval]
---
# Grounding eval

Prose words here only. [Link text](https://example.com) counts but URL does not.

```python
def hidden_code():
    return "many code words here"
```

More prose after the fence.
"""


def test_frontmatter_and_fence_excluded_with_ledger():
    fm, body = split_frontmatter(ARTICLE)
    assert fm is not None and "title: Grounding eval" in fm
    assert "title:" not in body
    prose, code = split_prose_and_code(body)
    assert "hidden_code" not in prose and "hidden_code" in code
    result = estimate_read_time(ARTICLE)
    assert result["frontmatter_words"] > 0 and result["code_words"] > 0
    assert result["total_words"] == (
        result["prose_words"] + result["code_words"] + result["frontmatter_words"])
    assert result["prose_words"] < result["total_words"]
    assert "Link text" not in render_markdown(result)  # URL/link text not in ledger
    assert result["badge"] in ("1 min read", "0 min read")


def test_unclosed_frontmatter_and_fence():
    fm, body = split_frontmatter("---\ntitle: never closed\n\nBody words here.")
    assert fm is None and "never closed" in body  # opener alone is prose
    prose, code = split_prose_and_code("Keep this.\n```\nDrop this and more.\n")
    assert "Keep this" in prose and "Drop this" in code  # unclosed fence to EOF
    # Closing fence must be same char and at least as long.
    prose, code = split_prose_and_code("A\n````\ncode\n```\nstill code\n````\nB\n")
    assert "still code" in code and "B" in prose


def test_minutes_rounding_and_wpm():
    text = " ".join(["word"] * 250)
    assert estimate_read_time(text, wpm=200)["minutes"] == 2  # ceil default
    assert estimate_read_time(text, wpm=200, rounding="round")["minutes"] == 1
    assert estimate_read_time(text, wpm=200, rounding="floor")["minutes"] == 1
    assert estimate_read_time(text, wpm=100)["minutes"] == 3
    assert estimate_read_time("")["minutes"] == 0
    assert estimate_read_time("")["badge"] == "0 min read"
    assert estimate_read_time("one two three", wpm=200)["estimated_seconds"] == 1
    with pytest.raises(ReadTmError):
        estimate_read_time(text, wpm=0)
    with pytest.raises(ReadTmError):
        estimate_read_time(text, rounding="nearest")
    with pytest.raises(ReadTmError):
        estimate_read_time(42)


def test_count_words_and_batch():
    assert count_words("![alt text](x.png) [link](https://e.com) `code`") == 4
    results = estimate_many({"a": "word " * 10, "b": ""})
    assert [r["id"] for r in results] == ["a", "b"]
    assert results[0]["prose_words"] == 10 and results[1]["prose_words"] == 0
    assert estimate_many([]) == []
    with pytest.raises(ReadTmError):
        estimate_many([("only-id",)])
