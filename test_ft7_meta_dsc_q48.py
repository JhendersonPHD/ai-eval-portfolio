import pytest

from ft7_meta_dsc_q48 import (
    MetaDscError,
    check_description,
    check_descriptions,
    check_html,
    extract_descriptions,
    is_description_ok,
    render_markdown,
)


def _desc(n, fill="x"):
    return (fill * n)[:n]


def test_bounds_are_strict_and_inclusive():
    assert check_description(_desc(119))["status"] == "short"
    assert check_description(_desc(120))["ok"] is True
    assert check_description(_desc(160))["ok"] is True
    assert check_description(_desc(161))["status"] == "long"
    assert check_description(None)["status"] == "missing"
    assert check_description("   ")["length"] == 0


def test_quality_issues_use_stripped_length():
    text = "  " + _desc(130) + "  "
    result = check_description(text)
    assert result["length"] == 130 and result["status"] == "ok"
    assert result["issues"] == ["whitespace"] and result["ok"] is False
    assert "double_space" in check_description(_desc(60) + "  " + _desc(60))["issues"]
    assert "trailing_ellipsis" in check_description(_desc(130) + "...")["issues"]


def test_html_extraction_duplicates_and_ok():
    html = ('<meta name="description" content="' + _desc(130) + '">'
            '<meta name="DESCRIPTION" content="short">')
    assert len(extract_descriptions(html)) == 2
    report = check_html(html)
    assert report["count"] == 2 and report["ok"] is False
    assert check_html('<meta name="description" content="' + _desc(130) + '">')["ok"]
    assert not check_html("<p>no meta</p>")["ok"]
    assert is_description_ok(_desc(130)) and not is_description_ok(_desc(10))
    assert "description tags: 2" in render_markdown(report)


def test_batch_and_validation():
    results = check_descriptions([_desc(130), _desc(5)])
    assert [r["status"] for r in results] == ["ok", "short"]
    with pytest.raises(MetaDscError):
        check_description(_desc(130), min_len=200, max_len=100)
    with pytest.raises(MetaDscError):
        check_description(42)
