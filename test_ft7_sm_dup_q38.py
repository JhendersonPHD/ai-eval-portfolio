import pytest

from ft7_sm_dup_q38 import (
    SmDupError, check_locs, check_sitemap, dedupe_locs, dedupe_sitemap,
    find_duplicates, is_https_loc, normalize_loc, parse_locs, render_markdown,
)

XML = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://example.com/a</loc><lastmod>2027-01-01</lastmod></url>
  <url><loc>https://example.com/a/</loc></url>
  <url><loc>http://example.com/b</loc></url>
  <url><loc>https://EXAMPLE.com:443/c#frag</loc></url>
  <url><loc>https://example.com/d</loc></url>
</urlset>"""


def test_normalize_and_https():
    assert normalize_loc("HTTPS://Example.COM:443/a/?x=1#frag") == "https://example.com/a?x=1"
    assert normalize_loc("https://example.com/") == "https://example.com/"
    assert normalize_loc("https://example.com/a?b=2&a=1", ignore_query_order=True) \
        == "https://example.com/a?a=1&b=2"
    assert normalize_loc("not-a-url") is None and normalize_loc("") is None
    assert is_https_loc("https://example.com/a") and not is_https_loc("http://example.com/a")


def test_check_locs_duplicate_kinds():
    report = check_locs(["https://example.com/a", "https://example.com/a",
                         "https://example.com/a/", "http://example.com/b",
                         "relative/path", ""])
    assert report["total"] == 6 and report["unique"] == 2 and report["ok"] is False
    codes = [i["code"] for i in report["issues"]]
    assert codes == ["duplicate_exact", "duplicate_normalized", "non_https",
                     "invalid_loc", "empty_loc"]
    assert find_duplicates(["https://example.com/a", "https://example.com/a/"])[0]["indexes"] == [0, 1]


def test_check_and_dedupe_sitemap_xml():
    report = check_sitemap(XML)
    assert report["locs"] == ["https://example.com/a", "https://example.com/a/",
                              "http://example.com/b",
                              "https://EXAMPLE.com:443/c#frag",
                              "https://example.com/d"]
    assert [i["code"] for i in report["issues"]] == ["duplicate_normalized", "non_https"]
    cleaned = dedupe_sitemap(XML)
    assert parse_locs(cleaned) == ["https://example.com/a", "http://example.com/b",
                                   "https://EXAMPLE.com:443/c#frag",
                                   "https://example.com/d"]
    assert "<lastmod>2027-01-01</lastmod>" in cleaned  # kept entry children preserved
    assert dedupe_locs(["https://example.com/a", "https://example.com/a/"], keep="last") \
        == ["https://example.com/a/"]
    with pytest.raises(SmDupError):
        parse_locs("<urlset><url>")
    assert "FAIL" in render_markdown(report)
