import pytest

from ft7_heading_outline import (
    HeadingOutlineError,
    audit_outline,
    is_outline_ok,
    parse_html_headings,
    render_markdown,
)

GOOD = ("<html><body><h1>Case Study</h1><h2>Background</h2>"
        "<h3>Evidence</h3><h2>Method</h2><h3>Data</h3></body></html>")


def test_good_outline_builds_tree():
    report = audit_outline(GOOD)
    assert report["ok"] and report["counts"]["h1"] == 1
    assert report["counts"]["h2"] == 2 and report["counts"]["h3"] == 2
    assert len(report["outline"]) == 1
    assert [c["text"] for c in report["outline"][0]["children"]] == [
        "Background", "Method"]
    assert [c["text"] for c in report["outline"][0]["children"][0]["children"]] == ["Evidence"]
    assert is_outline_ok(GOOD)


def test_skip_first_and_h1_count():
    bad = "<h2>Starts deep</h2><h4>Deep</h4><h1>Late</h1><h1>Again</h1>"
    report = audit_outline(bad)
    kinds = [i["kind"] for i in report["issues"]]
    assert kinds == ["first_not_h1", "skip", "h1_count"]
    assert not report["ok"]
    assert is_outline_ok(bad, require_single_h1=False) is False  # still first/skip
    assert audit_outline("<p>no headings</p>")["issues"][0]["kind"] == "no_headings"


def test_empty_and_duplicate_siblings():
    report = audit_outline("<h1>T</h1><h2></h2><h2>Same</h2><h2>Same</h2><h2>Other</h2>")
    kinds = [i["kind"] for i in report["issues"]]
    assert kinds == ["empty", "duplicate"]
    assert report["issues"][1]["detail"].endswith("Same")


def test_parse_line_numbers_and_render():
    headings = parse_html_headings("<html>\n<body>\n<h1>Title</h1>\n<h2>Sub</h2>")
    assert [(h["level"], h["line"]) for h in headings] == [(1, 3), (2, 4)]
    md = render_markdown(audit_outline(GOOD))
    assert "- H1 (line 1): Case Study" in md and "OK: sequential" in md
    with pytest.raises(HeadingOutlineError):
        parse_html_headings("")
