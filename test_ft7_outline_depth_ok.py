import pytest

from ft7_outline_depth_ok import (
    OutlineDepthError,
    check_file,
    check_outline,
    parse_headings,
    render_markdown,
)


def test_valid_nesting_passes():
    doc = "# Case Study\n\n## Background\n\n### Details\n\n## Outcome\n"
    report = check_outline(doc)
    assert report["ok"] is True and report["headings_checked"] == 4


def test_heading_skip_flagged():
    report = check_outline("# Title\n\n### Too Deep\n")
    assert report["ok"] is False
    assert report["issues"][0]["code"] == "heading_skip"


def test_first_heading_must_be_h1():
    report = check_outline("## Starts Too Deep\n")
    assert report["issues"][0]["code"] == "first_heading_not_h1"


def test_multiple_h1_and_empty_heading():
    report = check_outline("# One\n\n# Two\n\n## \n")
    codes = [i["code"] for i in report["issues"]]
    assert "multiple_h1" in codes and "empty_heading" in codes
    assert check_outline("# One\n\n# Two\n", require_single_h1=False)["ok"] is True


def test_fenced_code_headings_ignored():
    doc = "# Title\n\n```\n### Not A Heading\n```\n\n## Real Section\n"
    assert [h["level"] for h in parse_headings(doc)] == [1, 2]
    assert check_outline(doc)["ok"] is True
    with pytest.raises(OutlineDepthError):
        parse_headings(None)


def test_check_file_and_render(tmp_path):
    path = tmp_path / "case-study.md"
    path.write_text("# Title\n\n### Skip\n", encoding="utf-8")
    report = check_file(path)
    assert report["ok"] is False and report["path"] == str(path)
    assert "heading_skip" in render_markdown(report)
    with pytest.raises(OutlineDepthError):
        check_file(tmp_path / "missing.md")
