from datetime import date

import pytest

from ft7_sitemap_canon import (
    SitemapCanonError,
    canonical_loc,
    check_sitemap,
    is_canonical_loc,
    parse_sitemap,
    render_markdown,
)

GOOD = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://example.com/</loc><lastmod>2027-01-01</lastmod><changefreq>weekly</changefreq><priority>1.0</priority></url>
  <url><loc>https://example.com/case-studies/eval-metrics</loc><lastmod>2027-01-01T10:00:00Z</lastmod></url>
</urlset>"""


def test_good_sitemap_passes():
    report = parse_sitemap(GOOD, today=date(2027, 1, 2))
    assert report["ok"] and report["issues"] == [] and report["total"] == 2
    assert report["entries"][1]["lastmod"] == "2027-01-01"


def test_noncanonical_and_duplicate_locs():
    xml = GOOD.replace("https://example.com/case-studies/eval-metrics",
                       "https://EXAMPLE.com:443/case-studies/eval-metrics/")
    codes = {i["code"] for i in parse_sitemap(xml, today=date(2027, 1, 2))["issues"]}
    assert {"uppercase_host", "default_port", "trailing_slash"} <= codes
    dup = GOOD.replace("https://example.com/case-studies/eval-metrics", "https://example.com/")
    assert any(i["code"] == "duplicate_loc" for i in parse_sitemap(dup, today=date(2027, 1, 2))["issues"])


def test_bad_dates_and_relative_locs():
    xml = GOOD.replace("<lastmod>2027-01-01</lastmod>", "<lastmod>2027-13-40</lastmod>")
    xml = xml.replace("https://example.com/case-studies/eval-metrics", "/case-studies/eval-metrics")
    codes = {i["code"] for i in parse_sitemap(xml, today=date(2027, 1, 2))["issues"]}
    assert {"bad_lastmod", "not_https", "not_absolute"} <= codes
    future = GOOD.replace("<lastmod>2027-01-01</lastmod>", "<lastmod>2027-01-03</lastmod>")
    assert any(i["code"] == "future_lastmod" for i in parse_sitemap(future, today=date(2027, 1, 2))["issues"])


def test_canonical_helpers_and_bad_roots():
    assert canonical_loc("https://EXAMPLE.com:443/a/") == "https://example.com/a"
    assert is_canonical_loc("https://example.com/a")
    assert not is_canonical_loc("https://example.com/a/")
    assert canonical_loc("http://example.com/a") is None
    with pytest.raises(SitemapCanonError):
        parse_sitemap("<sitemapindex/>")
    with pytest.raises(SitemapCanonError):
        parse_sitemap("<urlset><url>")
    assert "PASS" in render_markdown(check_sitemap(GOOD, today=date(2027, 1, 2)))
