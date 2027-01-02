import pytest

from ft7_case_read_min import (
    CaseReadMinError,
    estimate_case_study,
    estimate_file,
    format_read_time,
    render_markdown,
)

_PROSE = " ".join(["word"] * 250)  # 250 words -> 2 min at 200 wpm


def test_section_density_and_ceil_minutes():
    text = (
        "Preamble " + " ".join(["intro"] * 10) + "\n\n"
        "# Case Study\n\n" + _PROSE + "\n\n"
        "## Evidence\n\nShort note.\n\n"
        "## Empty Section\n"
    )
    result = estimate_case_study(text)
    assert result["total_words"] == 11 + 250 + 2  # "Preamble" + 10 intro words
    assert result["minutes"] == 2  # ceil(262 / 200)
    by_heading = {s["heading"]: s for s in result["sections"]}
    assert by_heading["Case Study"]["minutes"] == 2
    assert by_heading["Case Study"]["density"] == "standard"  # 250 in [100, 600)
    assert by_heading["Evidence"]["density"] == "thin"
    assert by_heading["Empty Section"]["density"] == "empty"
    assert result["thin_sections"] == 2  # preamble (10 words) + Evidence
    assert result["empty_sections"] == 1
    assert result["max_section_words"] == 250
    assert format_read_time(result) == "2 min read"


def test_fenced_code_and_frontmatter_excluded_from_prose():
    text = (
        "---\ntitle: Hidden frontmatter words here\n---\n"
        "# Methods\n\n"
        "Real prose only.\n\n"
        "```\n" + " ".join(["codeword"] * 500) + "\n```\n"
        "## Results\n\n" + " ".join(["finding"] * 600) + "\n"
    )
    result = estimate_case_study(text)
    assert result["total_words"] == 3 + 600
    assert result["code_words"] == 500
    methods = result["sections"][0]
    assert methods["heading"] == "Methods" and methods["words"] == 3
    results = result["sections"][1]
    assert results["density"] == "dense" and results["share"] == round(600 / 603, 4)
    assert result["dense_sections"] == 1


def test_validation_empty_and_render(tmp_path):
    assert estimate_case_study("")["sections"] == []
    assert estimate_case_study("")["minutes"] == 0
    assert estimate_case_study("   \n\n")["total_words"] == 0
    with pytest.raises(CaseReadMinError):
        estimate_case_study("hi", wpm=0)
    with pytest.raises(CaseReadMinError):
        estimate_case_study("hi", dense_threshold=100, thin_threshold=100)
    with pytest.raises(CaseReadMinError):
        estimate_case_study(42)
    path = tmp_path / "case.md"
    path.write_text("# Case\n\n" + " ".join(["word"] * 200), encoding="utf-8")
    assert estimate_file(path)["minutes"] == 1
    table = render_markdown(estimate_case_study("# Case\n\nSome prose here."))
    assert "| Case | 1 | 3 | 1 | 1.0 | thin |" in table
