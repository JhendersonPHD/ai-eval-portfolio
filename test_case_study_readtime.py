import pytest

from case_study_readtime import analyze_markdown, format_read_time

PROSE_400 = "word " * 400  # 400 prose words -> 2 min at 200 wpm
CODE_100 = "token " * 100  # 100 code words -> 1 min at 100 wpm


def test_prose_only_reading_time():
    result = analyze_markdown(PROSE_400)
    assert result["prose_words"] == 400
    assert result["code_words"] == 0
    assert result["reading_minutes"] == 2
    assert result["code_share"] == 0.0


def test_code_counted_at_slower_rate():
    result = analyze_markdown("```python\n" + CODE_100 + "\n```\n")
    assert result["code_blocks"] == 1
    assert result["code_words"] == 100
    assert result["reading_minutes"] == 1
    assert result["code_share"] == 1.0


def test_mixed_content_rounds_up():
    result = analyze_markdown(PROSE_400 + "\n```\n" + CODE_100 + "\n```\n")
    assert result["total_words"] == 500
    assert result["reading_seconds"] == pytest.approx(180.0)
    assert result["reading_minutes"] == 3
    assert result["code_share"] == pytest.approx(0.2)

def test_links_and_html_stripped_from_prose():
    result = analyze_markdown(
        "See [the guide](https://example.invalid) and <b>bold</b> text.")
    assert result["prose_words"] == 6  # See, the, guide, and, bold, text


def test_section_balance_flags_skew():
    text = "# Case\n" + ("word " * 90) + "\n## Appendix\n" + ("word " * 10) + "\n"
    result = analyze_markdown(text)
    assert [s["title"] for s in result["sections"]] == ["Case", "Appendix"]
    assert result["sections"][0]["words"] == 90
    assert result["section_balance"]["ratio"] == pytest.approx(9.0)
    assert result["section_balance"]["balanced"] is False


def test_balanced_sections_pass():
    text = "# A\n" + ("word " * 10) + "\n# B\n" + ("word " * 10) + "\n"
    assert analyze_markdown(text)["section_balance"]["balanced"] is True


def test_empty_and_invalid():
    result = analyze_markdown("")
    assert result["total_words"] == 0
    assert result["reading_minutes"] == 0
    assert result["sections"] == []
    with pytest.raises(ValueError):
        analyze_markdown(42)
    with pytest.raises(ValueError):
        analyze_markdown("x", prose_wpm=0)
    with pytest.raises(ValueError):
        analyze_markdown("x", code_wpm=-1)


def test_format_read_time():
    assert format_read_time(0) == "0 min read"
    assert format_read_time(1) == "1 min read"
    assert format_read_time(12) == "12 min read"
    with pytest.raises(ValueError):
        format_read_time(-1)
