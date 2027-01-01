import pytest

from ft7_demo_link_check import (
    DemoRouteError,
    is_valid_demo_route,
    render_markdown,
    validate_demo_route,
    validate_showcase_entries,
)


def test_internal_and_https_routes_pass():
    assert validate_demo_route("/demos/rag-faithfulness-lab/")["ok"]
    assert validate_demo_route("/site/demo.html")["ok"]
    assert validate_demo_route("https://example.com/demo?x=1#top")["ok"]
    assert is_valid_demo_route("https://example.com:8443/demo")
    assert validate_demo_route("/demos/x/")["kind"] == "internal"


def test_rejects_http_relative_protocol_relative_and_placeholders():
    for bad in ["http://example.com/demo", "//example.com/demo", "demos/x",
                "www.example.com/demo", "TODO", "...", "#", "", "   ",
                "javascript:alert(1)", "ftp://example.com/x"]:
        assert not validate_demo_route(bad)["ok"], bad
    assert validate_demo_route("http://example.com/demo")["errors"][0].startswith("scheme")


def test_internal_segment_hygiene():
    assert not validate_demo_route("/")["ok"]
    assert not validate_demo_route("/a//b")["ok"]
    assert not validate_demo_route("/a/../b")["ok"]
    assert not validate_demo_route("/a\\b")["ok"]
    assert not validate_demo_route("/a b")["ok"]
    assert validate_demo_route("/a/b?x=1#frag")["ok"]


def test_https_hygiene_and_known_routes():
    assert not validate_demo_route("https://")["ok"]
    assert not validate_demo_route("https://user@example.com/x")["ok"]
    assert not validate_demo_route("https://example.com:99999/x")["ok"]
    assert not validate_demo_route("https://localhost/x")["ok"]
    known = {"/demos/known/"}
    assert validate_demo_route("/demos/known/", known_routes=known)["ok"]
    assert not validate_demo_route("/demos/other/", known_routes=known)["ok"]
    with pytest.raises(DemoRouteError):
        validate_demo_route("/x/", known_routes="/x/")


def test_batch_entries_and_markdown():
    results = validate_showcase_entries([
        {"id": "rag", "demo_route": "/demos/rag/"},
        {"slug": "judge", "demo_url": "https://example.com/judge"},
        {"id": "broken", "demo": "http://example.com/x"},
        {"id": "missing"},
        "not-a-mapping",
    ])
    assert [r["ok"] for r in results] == [True, True, False, False, False]
    assert results[0]["field"] == "demo_route" and results[1]["id"] == "judge"
    md = render_markdown(results)
    assert "[OK] rag" in md and "[FAIL] broken" in md
    with pytest.raises(DemoRouteError):
        validate_showcase_entries({"id": "x"})
