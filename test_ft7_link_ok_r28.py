import pytest

from ft7_link_ok_r28 import (
    LinkOkError, classify_link, extract_links, render_markdown, validate_links,
)

MD = """# Case
[Good](other.md#setup) [Bad](missing.md) [Dead](#nope) [Ext](https://example.com)
<a href="other.md">HTML</a>
```md
[Hidden](ghost.md)
```
"""
FILES = {"docs/case.md", "docs/other.md"}
ANCHORS = {"docs/case.md": {"case"}, "docs/other.md": {"setup"}}


def test_extract_and_classify():
    links = extract_links(MD)
    assert [l["target"] for l in links] == [
        "other.md#setup", "missing.md", "#nope", "https://example.com", "other.md"]
    assert classify_link("#x") == "anchor"
    assert classify_link("mailto:a@b.c") == "external"
    assert classify_link("../up.md") == "relative"
    with pytest.raises(LinkOkError):
        classify_link("")


def test_validate_missing_and_dead_anchors():
    report = validate_links(MD, source_path="docs/case.md", files=FILES,
                            anchors=ANCHORS)
    assert report["ok"] is False and report["checked"] == 4
    assert [(i["reason"], i["resolved"]) for i in report["issues"]] == [
        ("missing_file", "docs/missing.md"), ("dead_anchor", "docs/case.md")]
    assert "FAIL" in render_markdown(report)
    good = validate_links("[Good](other.md#setup)",
                          source_path="docs/case.md", files=FILES, anchors=ANCHORS)
    assert good["ok"] is True
