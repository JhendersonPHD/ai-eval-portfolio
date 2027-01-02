import pytest

from ft7_h_tree_r54 import (
    HTreeError, build_outline, check_hierarchy, check_many, is_hierarchy_ok,
    parse_headings, render_markdown,
)

GOOD = """<html><body>
<h1>Case Study</h1>
<h2>Results</h2>
<h3>Grounding <em>details</em></h3>
<h2>Limitations</h2>
<script>var s = "<h2>not a heading</h2>";</script>
<template><h2>also not</h2></template>
</body></html>"""


def test_good_outline_and_exclusions():
    headings = parse_headings(GOOD)
    assert [(h["level"], h["text"]) for h in headings] == [
        (1, "Case Study"), (2, "Results"), (3, "Grounding details"),
        (2, "Limitations")]
    report = check_hierarchy(GOOD)
    assert report["ok"] is True and report["counts"]["h1"] == 1
    assert report["counts"]["h2"] == 2 and report["counts"]["h3"] == 1
    outline = build_outline(headings)
    assert outline[0]["text"] == "Case Study"
    assert [c["text"] for c in outline[0]["children"]] == ["Results", "Limitations"]
    assert outline[0]["children"][0]["children"][0]["text"] == "Grounding details"
    assert is_hierarchy_ok(GOOD) is True
    assert "PASS" in render_markdown(report)


def test_single_h1_and_skip_rules():
    codes = lambda html: [i["code"] for i in check_hierarchy(html)["issues"]]
    assert codes("<h2>Starts low</h2>") == ["first_not_h1", "no_h1"]
    assert codes("<h1>One</h1><h1>Two</h1>") == ["multiple_h1"]
    assert codes("<h1>Top</h1><h3>Skipped</h3>") == ["skipped_level"]
    assert codes("<h1>Top</h1><h2>Sub</h2><h1>Again</h1>") == ["multiple_h1"]
    assert codes("<h1>Top</h1><h2></h2>") == ["empty_heading"]
    assert codes("<p>no headings</p>") == ["no_headings"]
    # Upward jumps of any size are fine; single-H1 can be relaxed.
    assert check_hierarchy("<h1>A</h1><h2>B</h2><h1>C</h1>",
                           require_single_h1=False)["ok"] is True


def test_check_many_and_validation():
    results = check_many({"good": GOOD, "bad": "<h1>A</h1><h4>B</h4>"})
    assert [r["id"] for r in results] == ["good", "bad"]
    assert results[0]["ok"] is True and results[1]["ok"] is False
    assert check_many([]) == []
    with pytest.raises(HTreeError):
        parse_headings(None)
    with pytest.raises(HTreeError):
        check_many([("only-id",)])
    with pytest.raises(HTreeError):
        render_markdown({"schema": "nope"})
