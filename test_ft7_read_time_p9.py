import pytest

from ft7_read_time_p9 import (
    ReadTimeError,
    badge_for_words,
    count_prose_words,
    estimate_read_time,
    format_badge,
    render_markdown,
)


def test_fenced_and_indented_code_excluded():
    text = (
        "Prose words here only.\n\n"
        "```python\n" + "code word " * 50 + "\n```\n\n"
        "    indented code words here\n"
        "More prose.\n"
    )
    result = estimate_read_time(text)
    assert result["words"] == 6  # "Prose words here only." + "More prose."
    assert result["code_words"] >= 50
    assert result["minutes"] == 1
    assert result["badge"] == "1 min read"


def test_unclosed_fence_swallows_rest_and_frontmatter_stripped():
    text = ("---\ntitle: Hidden Words Here\n---\n"
            "Visible prose only.\n```\n" + "hidden code " * 20)
    result = estimate_read_time(text)
    assert result["words"] == 3
    assert result["code_words"] == 40


def test_markup_inline_code_and_links():
    text = ("# Heading Words Count\n"
            "Read [the guide](https://example.invalid/x) and `inline code` now.\n"
            "<!-- hidden comment words -->\n"
            "![alt text counts](img.png)\n")
    # Heading(3) + Read/the guide/and/now(5) + alt text counts(3) = 11.
    assert count_prose_words(text) == 11


def test_minutes_ceil_and_badge_thresholds():
    assert badge_for_words(0) == "No prose"
    assert badge_for_words(1) == "1 min read"
    assert badge_for_words(200) == "1 min read"
    assert badge_for_words(201) == "2 min read"
    assert badge_for_words(201, wpm=100) == "3 min read"
    result = estimate_read_time("word " * 201)
    assert result["minutes"] == 2 and result["minutes_exact"] == 1.005
    assert format_badge(result) == "2 min read"
    assert "badge: `2 min read`" in render_markdown(result)


def test_validation():
    with pytest.raises(ReadTimeError):
        estimate_read_time(123)
    with pytest.raises(ReadTimeError):
        estimate_read_time("text", wpm=0)
    with pytest.raises(ReadTimeError):
        badge_for_words(-1)
    assert estimate_read_time("")["badge"] == "No prose"
