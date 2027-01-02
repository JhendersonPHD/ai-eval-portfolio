import pytest

from ft7_ext_rel_safe import (
    ExtRelSafeError,
    check_anchor,
    fix_anchor,
    is_external_href,
    render_markdown,
    sanitize_anchors,
    sanitize_html,
    sanitize_rel,
)


def test_external_detection_and_rel_sanitize():
    assert is_external_href("https://example.com/x")
    assert is_external_href("//cdn.example.com/x")
    assert not is_external_href("/local") and not is_external_href("mailto:a@b.c")
    assert sanitize_rel(None) == "noopener noreferrer"
    assert sanitize_rel("NoOpener tag") == "noopener tag noreferrer"
    assert sanitize_rel("noopener noreferrer") == "noopener noreferrer"


def test_anchor_fix_and_html():
    anchor = {"href": "https://example.com", "target": "_blank", "rel": "tag"}
    assert fix_anchor(anchor)["rel"] == "tag noopener noreferrer"
    assert fix_anchor({"href": "/local", "target": "_blank"}) == {
        "href": "/local", "target": "_blank"}
    assert check_anchor({"href": "https://x.dev", "target": "_blank"})["issues"] == ["missing_rel"]
    report = sanitize_anchors([anchor, {"href": "#top", "target": "_self"}])
    assert report["fixed"] == 1 and report["counts"] == {"missing_noopener": 1, "missing_noreferrer": 1}
    html = '<a href="https://x.dev" target="_blank">x</a> <a href="/in" target="_blank">y</a>'
    fixed = sanitize_html(html)
    assert 'rel="noopener noreferrer"' in fixed and fixed.count("rel=") == 1
    assert "| 0 | `https://example.com` | False | missing_noopener, missing_noreferrer | tag noopener noreferrer |" in render_markdown(report)
    with pytest.raises(ExtRelSafeError):
        sanitize_rel(42)
