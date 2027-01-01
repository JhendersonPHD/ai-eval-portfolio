import pytest

from ft7_heading_skip_ok import (
    HeadingSkipError,
    check_heading_skips,
    is_heading_skip_ok,
    render_markdown,
    scan_headings,
)


def test_markdown_skip_and_un_nesting():
    bad = "# Title\n\n## Section\n\n#### Too deep\n"
    report = check_heading_skips(bad)
    assert not report["ok"]
    assert report["issues"][0]["kind"] == "skip"
    assert report["issues"][0]["previous_level"] == 2
    assert report["issues"][0]["level"] == 4
    assert report["issues"][0]["line"] == 5
    assert is_heading_skip_ok("# Title\n\n## Section\n\n# Other\n")  # up is fine
    assert is_heading_skip_ok("# Title\n\n## Section\n\n### Sub\n")


def test_markdown_ignores_fences_front_matter_and_setext():
    text = ("---\ntitle: x\n---\n\n# Real\n\n```\n## Not a heading\n```\n\n"
            "Setext Title\n============\n\n## Section\n")
    headings = scan_headings(text, format="markdown")
    assert [(h["level"], h["text"]) for h in headings] == [
        (1, "Real"), (1, "Setext Title"), (2, "Section")]
    assert not is_heading_skip_ok("# Real\n\nSetext\n---\n\n#### Deep\n")


def test_html_scan_strips_tags_entities_and_blocks():
    text = ("<h1>Title &amp; Intro</h1><script>var x = '<h2>no</h2>';</script>"
            "<!-- <h3>comment</h3> --><h2 class='x'>Section <em>one</em></h2>"
            "<h4>Deep</h4>")
    headings = scan_headings(text, format="html")
    assert [(h["level"], h["text"]) for h in headings] == [
        (1, "Title & Intro"), (2, "Section one"), (4, "Deep")]
    report = check_heading_skips(text)
    assert report["issues"][0]["kind"] == "skip" and report["issues"][0]["line"] == 1


def test_first_not_h1_and_empty_headings():
    report = check_heading_skips("## Starts deep\n\n## Section\n")
    assert report["issues"][0]["kind"] == "first_not_h1"
    assert is_heading_skip_ok("## Starts deep\n", require_h1_start=False)
    empty = check_heading_skips("# Title\n\n##\n")
    assert any(i["kind"] == "empty" for i in empty["issues"])
    with pytest.raises(HeadingSkipError):
        check_heading_skips("# x", format="xml")
    with pytest.raises(HeadingSkipError):
        scan_headings(42)


def test_render_markdown():
    md = render_markdown(check_heading_skips("# Title\n\n## Section\n"))
    assert "OK: no heading-order issues" in md
    md_bad = render_markdown(check_heading_skips("# Title\n\n#### Deep\n"))
    assert "line 3" in md_bad
