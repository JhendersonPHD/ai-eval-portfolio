import pytest

from ft7_og_meta_r54 import (
    OgMetaR54Error, check_og, extract_tags, is_og_complete, render_markdown,
)

GOOD = """<html><head>
<meta property="og:title" content="Grounding Eval">
<meta property="og:description" content="A measured grounding evaluation with reproducible harness and published failures.">
<meta property="og:image" content="https://example.com/card.png">
<meta name="twitter:card" content="summary_large_image">
</head><body><meta property="og:title" content="Body ignored"></body></html>"""


def test_good_head_passes_and_head_only():
    fields, duplicates = extract_tags(GOOD)
    assert fields["og:title"] == "Grounding Eval"  # body meta ignored
    assert duplicates == []
    report = check_og(GOOD)
    assert report["ok"] is True and report["errors"] == []
    assert is_og_complete(GOOD) is True
    assert "PASS" in render_markdown(report)


def test_missing_empty_and_relative_image():
    report = check_og('<head><meta property="og:title" content="">'
                      '<meta property="og:image" content="/card.png"></head>')
    codes = {(i["field"], i["code"]) for i in report["errors"]}
    assert ("og:title", "empty") in codes
    assert ("og:description", "missing") in codes
    assert ("twitter:card", "missing") in codes
    assert ("og:image", "not_absolute") in codes
    assert report["ok"] is False


def test_card_value_and_large_image_consistency():
    base = ('<head><meta property="og:title" content="T">'
            '<meta property="og:description" content="x">'
            '<meta name="twitter:card" content="{card}"></head>')
    report = check_og(base.format(card="huge"))
    assert ("twitter:card", "invalid_value") in {(i["field"], i[ "code"]) for i in report["errors"]}
    report = check_og(base.format(card="summary_large_image"))
    assert ("twitter:card", "needs_image") in {(i["field"], i["code"]) for i in report["errors"]}
    report = check_og(base.format(card="summary"))
    assert not [i for i in report["errors"] if i["field"] == "twitter:card"]


def test_duplicate_and_description_length_warnings():
    html = ('<head><meta property="og:title" content="First">'
            '<meta property="og:title" content="Second">'
            '<meta property="og:description" content="short">'
            '<meta property="og:image" content="http://example.com/c.png">'
            '<meta name="twitter:card" content="summary"></head>')
    report = check_og(html)
    assert report["fields"]["og:title"] == "First"
    assert report["ok"] is True  # warnings do not fail
    assert {(i["field"], i["code"]) for i in report["warnings"]} == {
        ("og:title", "duplicate"), ("og:description", "short"), ("og:image", "not_https")}
    with pytest.raises(OgMetaR54Error):
        check_og(None)
    with pytest.raises(OgMetaR54Error):
        render_markdown({"schema": "nope"})
