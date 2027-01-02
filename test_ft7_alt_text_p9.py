import pytest

from ft7_alt_text_p9 import (
    AltTextP9Error,
    is_alt_valid,
    render_markdown,
    validate_alt,
    validate_html,
)


def test_missing_empty_and_decorative():
    assert validate_alt(None)["issues"] == ["missing"]
    assert validate_alt("  ")["issues"] == ["empty"]
    assert validate_alt("", decorative=True)["ok"] is True
    assert validate_alt("Eval dashboard showing accuracy gains")["ok"] is True


def test_terse_redundant_filename_generic_too_long():
    assert "terse" in validate_alt("chart")["issues"]
    assert "redundant_prefix" in validate_alt("image of a chart")["issues"]
    assert "filename_like" in validate_alt("eval-dashboard.png",
                                           src="/assets/eval-dashboard.png")["issues"]
    assert "filename_like" in validate_alt("eval dashboard",
                                           src="/assets/eval-dashboard.png")["issues"]
    assert "generic" in validate_alt("poster image")["issues"]
    assert "too_long" in validate_alt("word " * 50, max_chars=20)["issues"]


def test_validate_html_line_numbers_and_decorative_exemption():
    html = (
        '<img src="a.png">\n'
        '<img src="b.png" alt="Benchmark chart comparing model accuracy across tasks">\n'
        '<img src="c.png" alt="" aria-hidden="true">\n'
        '<img src="d.png" alt="poster">\n'
    )
    report = validate_html(html)
    assert [r["line"] for r in report["images"]] == [1, 2, 3, 4]
    assert report["images"][0]["issues"] == ["missing"]
    assert report["images"][1]["ok"] is True
    assert report["images"][2]["ok"] is True  # decorative empty alt
    assert report["issues"] == 2 and report["ok"] is False
    assert not is_alt_valid(html)
    assert "| 1 | a.png | (missing) | missing |" in render_markdown(report)


def test_validation_errors():
    with pytest.raises(AltTextP9Error):
        validate_alt("ok alt text here", min_words=0)
    with pytest.raises(AltTextP9Error):
        validate_html(42)
