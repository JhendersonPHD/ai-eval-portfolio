from heading_outline_chk import (check_file, check_html, check_markdown,
                                 check_text, extract_markdown_headings)


def _codes(report):
    return {i["code"] for i in report["issues"]}


def test_valid_markdown_outline_passes():
    report = check_markdown("# Title\n\n## Section\n\n### Detail\n\n## Other\n")
    assert report["ok"] is True and report["issues"] == []
    assert [h["level"] for h in report["headings"]] == [1, 2, 3, 2]


def test_skipped_level_and_first_not_h1():
    assert "skipped_level" in _codes(check_markdown("# T\n\n### Deep\n"))
    assert "first_not_h1" in _codes(check_markdown("## Sub first\n"))


def test_duplicate_h1_and_empty_heading():
    report = check_markdown("# One\n\n# Two\n\n## \n")
    assert {"duplicate_h1", "empty_heading"} <= _codes(report)
    assert report["ok"] is False


def test_fenced_code_headings_ignored_and_setext_supported():
    md = "# Real\n\n```\n# not a heading\n```\n\nSetext Title\n===\n"
    headings = extract_markdown_headings(md)
    assert [(h["level"], h["text"]) for h in headings] == [
        (1, "Real"), (1, "Setext Title")]


def test_duplicate_text_is_warning_only():
    report = check_markdown("# T\n\n## Same\n\n## Same\n")
    assert report["ok"] is True
    assert "duplicate_heading" in _codes(report)


def test_html_outline_and_aria_label():
    html = ("<html><body><h2>Starts wrong</h2><h1>Real</h1>"
            "<h3>Skip</h3><h2 aria-label='Named'></h2>"
            "<script>var x = '<h1>fake</h1>';</script></body></html>")
    report = check_html(html)
    assert {"first_not_h1", "skipped_level"} <= _codes(report)
    assert not any(h["text"] == "fake" for h in report["headings"])
    assert any(h["text"] == "Named" for h in report["headings"])


def test_check_text_auto_and_check_file(tmp_path):
    assert check_text("# T\n\n## S\n")["ok"] is True
    assert check_text("<h1>T</h1><h2>S</h2>")["ok"] is True
    path = tmp_path / "page.md"
    path.write_text("# T\n\n### Skip\n", encoding="utf-8")
    assert "skipped_level" in _codes(check_file(path))
