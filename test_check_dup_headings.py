import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "cdh", pathlib.Path(__file__).parent / "scripts" / "check_dup_headings.py")
CDH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CDH)


def test_slugify_github_style():
    assert CDH.slugify("Results & Discussion!") == "results-discussion"
    assert CDH.slugify("  Café: Methods  ") == "café-methods"


def test_md_duplicate_text_case_insensitive():
    text = "# Results\n\nbody\n\n## results\n"
    assert CDH.find_duplicates(CDH.parse_md_headings(text)) == [
        "duplicate text 'results' at line 1, line 5",
        "duplicate slug 'results' at line 1, line 5",
    ]


def test_md_slug_collision_distinct_text():
    text = "# Results!\n\n# Results\n"
    assert CDH.find_duplicates(CDH.parse_md_headings(text)) == [
        "duplicate slug 'results' at line 1, line 3"]


def test_md_fenced_code_ignored():
    text = "# Real\n\n```md\n# Real\n```\n\n~~~\n# Real\n~~~\n"
    assert CDH.find_duplicates(CDH.parse_md_headings(text)) == []


def test_md_case_sensitive_distinguishes():
    text = "# Results\n\n# results\n"
    assert CDH.find_duplicates(CDH.parse_md_headings(text),
                               case_sensitive=True) == [
        "duplicate slug 'results' at line 1, line 3"]


def test_html_nested_markup_and_duplicate_id():
    text = ('<h1 id="top">Overview <em>2026</em></h1>'
            '<h2 id="top">Overview 2026</h2>'
            '<h2>Unique</h2>')
    assert CDH.find_duplicates(CDH.parse_html_headings(text)) == [
        "duplicate text 'overview 2026' at line 1, line 1",
        "duplicate slug 'overview-2026' at line 1, line 1",
        "duplicate id 'top' at line 1, line 1",
    ]


def test_check_file_and_roots(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "a.html").write_text(
        "<h1>Guide</h1><h2>Guide</h2>")
    (tmp_path / "site" / "clean.html").write_text("<h1>Guide</h1>")
    (tmp_path / "notes.md").write_text("# A\n\n# B\n")
    rows, issues = CDH.check_roots([tmp_path / "site", tmp_path / "notes.md"])
    assert [r["file"] for r in rows] == [str(tmp_path / "site" / "a.html")]
    assert len(issues) == 2  # text + slug


def test_main_live_tree_reports_known_state():
    # Live tree currently has duplicates; assert the CLI runs and is
    # deterministic rather than pinning a count that drifts with content.
    first, second = CDH.main(["--json"]), CDH.main(["--json"])
    assert first == second and first in (0, 1)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
