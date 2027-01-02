import pytest

from ft7_cache_hdr_map import (
    CacheHdrError,
    build_map,
    cache_headers,
    is_hashed_asset,
    policy_for,
    render_markdown,
)


def test_hashed_vs_html_policies():
    assert policy_for("/assets/app-1a2b3c4d.js")["cache_control"] == "public, max-age=31536000, immutable"
    assert policy_for("/index.html")["cache_control"] == "no-cache"
    assert policy_for("/assets/app.js")["policy"] == "default"
    assert is_hashed_asset("bundle_deadbeef1234.css") and not is_hashed_asset("bundle.css")


def test_media_data_and_headers():
    assert policy_for("/img/poster.png")["cache_control"] == "public, max-age=86400, stale-while-revalidate=604800"
    assert policy_for("/data/metrics.json")["policy"] == "data"
    assert cache_headers("/index.html")["Cache-Control"] == "no-cache"
    assert "ETag" not in cache_headers("/assets/app-1a2b3c4d.js")
    assert policy_for("/page.html?x=1")["extension"] == ".html"


def test_validation_and_map():
    with pytest.raises(CacheHdrError):
        policy_for("")
    with pytest.raises(CacheHdrError):
        build_map("/index.html")
    records = build_map(["/index.html", "/assets/app-1a2b3c4d.js"])
    assert [r["policy"] for r in records] == ["html", "hashed"]
    assert "immutable" in render_markdown(records)
