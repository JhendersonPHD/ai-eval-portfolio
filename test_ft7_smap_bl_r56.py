import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone

import pytest

from ft7_smap_bl_r56 import (
    SitemapBuildError, build_entries, build_sitemap, canonical_base_url,
    canonical_loc, normalize_lastmod, render_markdown,
)

BASE = "https://example.com/portfolio/"
TODAY = date(2027, 1, 2)


def test_canonical_base_and_loc():
    assert canonical_base_url("https://EXAMPLE.com:443/x/?q=1#f") == "https://example.com/x"
    assert canonical_loc(BASE, "case-studies/my-eval") == \
        "https://example.com/portfolio/case-studies/my-eval"
    assert canonical_loc(BASE, "") == "https://example.com/portfolio/"
    with pytest.raises(SitemapBuildError):
        canonical_base_url("http://example.com")
    with pytest.raises(SitemapBuildError):
        canonical_loc(BASE, "Bad_Slug")
    with pytest.raises(SitemapBuildError):
        canonical_loc(BASE, "https://other.example.com/x")


def test_lastmod_normalization():
    assert normalize_lastmod(None, today=TODAY) == "2027-01-02"
    assert normalize_lastmod("2026-12-31", today=TODAY) == "2026-12-31"
    # Offset datetime converts to UTC date before comparison.
    assert normalize_lastmod("2027-01-02T01:00:00+02:00", today=TODAY) == "2027-01-01"
    assert normalize_lastmod(datetime(2026, 12, 30, tzinfo=timezone.utc),
                            today=TODAY) == "2026-12-30"
    with pytest.raises(SitemapBuildError):
        normalize_lastmod("2027-01-03", today=TODAY)
    with pytest.raises(SitemapBuildError):
        normalize_lastmod("31/12/2026", today=TODAY)


def test_build_entries_defaults_dedupe_sort():
    projects = [
        {"slug": "demos/widget", "kind": "demo", "published_at": "2026-12-01"},
        {"slug": "case-studies/widget-eval", "kind": "case-study",
         "updated_at": "2026-12-20"},
        {"slug": "demos/widget", "kind": "demo", "updated_at": "2026-12-25"},
        {"slug": "", "kind": "index"},
    ]
    entries = build_entries(projects, BASE, today=TODAY)
    assert [e["loc"] for e in entries] == sorted(e["loc"] for e in entries)
    assert len(entries) == 3  # duplicate demo loc collapsed
    demo = next(e for e in entries if e["loc"].endswith("/demos/widget"))
    assert demo["lastmod"] == "2026-12-25"  # latest wins
    assert demo["priority"] == 0.7 and demo["changefreq"] == "weekly"
    index = next(e for e in entries if e["loc"].endswith("/portfolio/"))
    assert index["priority"] == 1.0 and index["changefreq"] == "daily"
    assert index["lastmod"] == "2027-01-02"  # injected today


def test_build_sitemap_xml_and_markdown():
    report = build_sitemap(
        [{"slug": "case-studies/x", "kind": "case-study",
          "updated_at": "2026-12-01", "priority": 0.85, "changefreq": "daily"}],
        BASE, today=TODAY)
    assert report["count"] == 1
    root = ET.fromstring(report["xml"])
    assert root.tag.endswith("urlset")
    url = root.find("{http://www.sitemaps.org/schemas/sitemap/0.9}url")
    assert url.findtext("{http://www.sitemaps.org/schemas/sitemap/0.9}priority") == "0.9"  # half-up
    assert "case-studies/x" in render_markdown(report)


def test_validation_errors():
    with pytest.raises(SitemapBuildError):
        build_entries([{"slug": "x", "kind": "unknown"}], BASE, today=TODAY)
    with pytest.raises(SitemapBuildError):
        build_entries([{"slug": "x", "kind": "project", "priority": 1.5}],
                      BASE, today=TODAY)
    with pytest.raises(SitemapBuildError):
        build_entries([], BASE, today=TODAY)
    with pytest.raises(SitemapBuildError):
        build_entries([{"slug": "GlassThorn", "kind": "project"}], BASE, today=TODAY)
