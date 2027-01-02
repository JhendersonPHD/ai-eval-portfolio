import pytest

from ft7_nav_tree_r05 import (
    NavTreeError, build_trail, build_trails, check_index, find_orphans,
    humanize_segment, normalize_route, render_markdown, render_nav_html,
    to_json_ld,
)

INDEX = [
    {"route": "/", "name": "Home"},
    {"route": "/demos", "name": "Demos"},
    {"route": "/demos/eval-latency", "name": "Eval Latency Demo"},
    {"route": "/demos/orphan-demo", "name": "Orphan Demo",
     "parent": "/demos/missing-section"},
]


def test_normalize_and_humanize():
    assert normalize_route("//demos//eval-latency/?x=1#frag") == "/demos/eval-latency"
    assert normalize_route("/") == "/"
    assert normalize_route("demos") == "/demos"
    assert humanize_segment("eval-latency_p95") == "Eval Latency P95"
    with pytest.raises(NavTreeError):
        normalize_route("")


def test_trail_from_index_and_path_fallback():
    trail = build_trail("/demos/eval-latency", INDEX)
    assert [(t["name"], t["route"], t["is_current"]) for t in trail] == [
        ("Home", "/", False), ("Demos", "/demos", False),
        ("Eval Latency Demo", "/demos/eval-latency", True)]
    assert [t["position"] for t in trail] == [1, 2, 3]
    fallback = build_trail("/demos/some-new-demo")
    assert fallback[-1]["name"] == "Some New Demo"
    assert fallback[1]["name"] == "Demos"
    with pytest.raises(NavTreeError):
        build_trail("/demos/not-indexed", INDEX)


def test_orphans_and_check_index():
    assert find_orphans(INDEX) == [
        {"route": "/demos/orphan-demo", "name": "Orphan Demo",
         "missing_parent": "/demos/missing-section"}]
    report = check_index(INDEX)
    assert report["ok"] is False and report["total"] == 4
    assert [i["code"] for i in report["issues"]] == ["missing_parent"]
    assert "FAIL" in render_markdown(report)
    cyclic = [{"route": "/a", "parent": "/b"}, {"route": "/b", "parent": "/a"}]
    assert any(i["code"] == "cycle" for i in check_index(cyclic)["issues"])
    assert "/demos/eval-latency" in build_trails(INDEX)


def test_render_html_and_json_ld():
    trail = build_trail("/demos/eval-latency", INDEX)
    nav = render_nav_html(trail)
    assert '<a href="/demos">Demos</a>' in nav
    assert '<li aria-current="page"><span>Eval Latency Demo</span></li>' in nav
    ld = to_json_ld(trail)
    assert ld["@type"] == "BreadcrumbList"
    assert ld["itemListElement"][-1] == {"@type": "ListItem", "position": 3,
                                          "name": "Eval Latency Demo"}
