import pytest

from ft7_readme_badge_chk import (
    BadgeChkError,
    check_file,
    check_markdown,
    parse_cards,
    render_markdown,
)

GOOD_CARD = """# Showcase

Intro text is ignored.

## Eval Poster Tool

- **Outcome:** Shipped a poster audit used by 3 lanes.
- **Method:** Pure-stdlib slug validator with targeted tests.
"""


def test_good_card_passes():
    report = check_markdown(GOOD_CARD)
    assert report["cards_checked"] == 1 and report["ok_count"] == 1
    assert report["results"][0]["ok"] is True


def test_plain_field_lines_pass():
    doc = "## Card\nOutcome: Improved recall by 12%.\nMethod: Ablation over 200 cases.\n"
    assert check_markdown(doc)["ok_count"] == 1


def test_missing_and_empty_fields():
    doc = "## Card\nMethod:\n"
    result = check_markdown(doc)["results"][0]
    assert result["ok"] is False
    assert {i["code"] for i in result["issues"]} == {"missing_outcome", "empty_method"}


def test_empty_title_and_badge_requirement():
    doc = "##\nOutcome: x\nMethod: y\n"
    assert "empty_title" in {i["code"] for i in check_markdown(doc)["results"][0]["issues"]}
    doc2 = "## Card\nOutcome: x\nMethod: y\n"
    assert "missing_badge" in {i["code"] for i in check_markdown(doc2, require_badge=True)["results"][0]["issues"]}
    doc3 = "## Card\nOutcome: x\nMethod: y\n![badge](https://img.shields.io/badge/x-y)\n"
    assert check_markdown(doc3, require_badge=True)["ok_count"] == 1


def test_multiple_cards_and_parse():
    doc = GOOD_CARD + "\n## Second Card\nOutcome: done\n"
    report = check_markdown(doc)
    assert report["cards_checked"] == 2 and report["ok_count"] == 1 and report["bad_count"] == 1
    assert [c["title"] for c in parse_cards(doc)] == ["Eval Poster Tool", "Second Card"]
    with pytest.raises(BadgeChkError):
        parse_cards(123)


def test_check_file_and_render(tmp_path):
    path = tmp_path / "README.md"
    path.write_text(GOOD_CARD, encoding="utf-8")
    report = check_file(path)
    assert report["ok_count"] == 1 and report["path"] == str(path)
    assert "Eval Poster Tool" in render_markdown(report)
    with pytest.raises(BadgeChkError):
        check_file(tmp_path / "missing.md")
