import pytest

from ft7_r0905_read_time import (
    ReadTimeError, estimate_header, format_header_badge, format_read_time,
    render_markdown,
)


def _words(n, token="word"):
    return " ".join([token] * n)


def test_header_vs_whole_document():
    header = _words(200)  # exactly 1.0 min prose
    body = _words(400)  # 2.0 min prose
    text = f"# Case Study\n\n{header}\n\n## Details\n\n{body}\n"
    result = estimate_header(text)
    assert result["header_minutes"] == 1
    assert result["minutes"] == 3
    assert format_header_badge(result) == "1 min read"
    assert format_read_time(result) == "3 min read"
    assert result["header_prose_words"] == 200


def test_code_blocks_count_at_code_wpm():
    # 120 code words in a fence = 1.0 min at code_wpm=120.
    text = "# Case\n\n```python\n" + _words(120, "token") + "\n```\n\n## Next\n\n"
    result = estimate_header(text)
    assert result["code_words"] == 120
    assert result["header_code_words"] == 120
    assert result["header_minutes"] == 1
    # Indented code block also counts as code, not prose.
    indented = "# Case\n\n    " + _words(120, "token") + "\n\n## Next\n"
    assert estimate_header(indented)["code_words"] == 120


def test_frontmatter_images_and_h2_in_fence():
    text = ("---\ntitle: " + _words(500) + "\n---\n\n# Case\n\n"
            "![alt " + _words(100) + "](https://example.com/x.png)\n\n"
            "```\n## not a heading\n```\n\n" + _words(10) + "\n")
    result = estimate_header(text)
    # Frontmatter + image alt excluded; fenced ## does not end the header.
    assert result["header_prose_words"] == 10
    assert result["prose_words"] == 10


def test_empty_and_validation():
    result = estimate_header("")
    assert result["minutes"] == 0 and result["header_minutes"] == 0
    assert format_header_badge(result) == "0 min read"
    with pytest.raises(ReadTimeError):
        estimate_header("text", wpm=0)
    with pytest.raises(ReadTimeError):
        estimate_header(42)
    assert "# Read time" in render_markdown(result)
