import pytest

from ft7_rd_tim_r56 import RdTimError, render_markdown, score_case_study


def test_per_section_counts_and_ratios():
    text = ("# Case Study\n\nIntro prose here now.\n\n"
            "## Method\n\nRun `train.py` now.\n\n```python\nx = 1\ny = 2\n```\n")
    result = score_case_study(text)
    assert result["prose_words"] == 6  # intro(4) + Run/now(2); headings excluded
    assert result["code_words"] == 6  # inline train.py(2) + x=1,y=2(4)
    assert result["code_to_prose_ratio"] == 1.0
    assert result["seconds"] == round(6 / 200 * 60 + 6 / 120 * 60, 2)
    titles = [s["title"] for s in result["sections"]]
    assert titles == ["Case Study", "Method"]
    method = result["sections"][1]
    assert method["prose_words"] == 2 and method["code_words"] == 6
    assert method["code_to_prose_ratio"] == 3.0
    assert "Method" in render_markdown(result)


def test_frontmatter_excluded_and_empty():
    result = score_case_study("---\ntitle: Hidden words here\n---\n\n# T\n\nVisible words only.\n")
    assert result["frontmatter_words"] == 4  # title + Hidden words here
    assert result["prose_words"] == 3
    empty = score_case_study("")
    assert empty["sections"] == [] and empty["minutes"] == 0
    assert empty["code_to_prose_ratio"] is None
    with pytest.raises(RdTimError):
        score_case_study("x", prose_wpm=0)
    with pytest.raises(RdTimError):
        score_case_study(None)
