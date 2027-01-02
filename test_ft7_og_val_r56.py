import pytest

from ft7_og_val_r56 import OgValError, render_markdown, validate

GOOD_HTML = """<html><head>
<meta property="og:title" content="Short Title">
<meta property="og:description" content="A sufficiently long description for the share card that exceeds fifty characters.">
<meta property="og:image" content="https://example.com/og/card.png">
<meta property="og:type" content="article">
<meta property="og:url" content="https://example.com/post">
<meta name="twitter:card" content="summary_large_image">
</head></html>"""


def test_good_html_passes_with_fallbacks():
    result = validate(GOOD_HTML)
    assert result["ok"] is True and result["errors"] == []
    assert result["effective"]["twitter:title"] == "Short Title"
    assert result["effective"]["twitter:image"] == "https://example.com/og/card.png"
    assert "PASS" in render_markdown(result)


def test_length_and_image_windows():
    result = validate({
        "og:title": "x" * 61,
        "og:description": "short",
        "og:image": "/relative/card.png",
        "og:type": "weird",
        "og:url": "https://example.com/post",
        "twitter:card": "hero",
        "twitter:title": "y" * 71,
    })
    codes = {(e["key"], e["code"]) for e in result["errors"]}
    assert ("og:title", "too_long") in codes
    assert ("twitter:title", "too_long") in codes
    assert ("og:image", "not_absolute_https") in codes
    assert ("og:type", "invalid_value") in codes
    assert ("twitter:card", "invalid_value") in codes
    assert any(w["code"] == "too_short" for w in result["warnings"])
    assert result["ok"] is False


def test_missing_required_and_bad_input():
    result = validate("<html><head></head></html>")
    assert {e["key"] for e in result["errors"]} == {
        "og:title", "og:description", "og:image", "og:type", "og:url",
        "twitter:card"}
    with pytest.raises(OgValError):
        validate(42)
    with pytest.raises(OgValError):
        validate({}, required=[])
