from sitemap_entry_sort import (build_sitemap, normalize_lastmod,
                                normalize_priority, normalize_url, to_xml)


def test_normalize_url_canonicalizes():
    assert normalize_url("HTTPS://Example.COM:443/a/b/#frag") == "https://example.com/a/b"
    assert normalize_url("http://example.com:80/") == "http://example.com/"
    assert normalize_url("/case", base="https://example.com/site/") == "https://example.com/case"
    try:
        normalize_url("relative/path")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_normalize_lastmod_and_priority():
    assert normalize_lastmod("2027-01-01T23:30:00-02:00") == "2027-01-02"  # UTC date
    assert normalize_lastmod("2027-01-01") == "2027-01-01"
    assert normalize_lastmod(None) is None
    assert normalize_priority(1.4) == 1.0 and normalize_priority(-0.2) == 0.0
    assert normalize_priority(None) == 0.5 and normalize_priority("0.85") == 0.85


def test_build_sitemap_dedupes_and_sorts():
    report = build_sitemap([
        {"url": "https://example.com/a/", "priority": 0.3, "lastmod": "2027-01-01"},
        {"url": "https://example.com/a", "priority": 0.9, "lastmod": "2027-01-02"},
        {"url": "https://example.com/b", "priority": 0.9, "lastmod": "2027-01-03"},
        {"url": "bad", "priority": 0.5},
    ])
    assert report["count"] == 2 and report["duplicates_removed"] == 1
    assert report["skipped"] == 1
    assert [e["url"] for e in report["entries"]] == [
        "https://example.com/b", "https://example.com/a"]  # priority, then lastmod desc


def test_to_xml_escapes_and_formats_priority():
    report = build_sitemap([{"url": "https://example.com/x?a=1&b=2",
                             "lastmod": "2027-01-01", "priority": 0.8,
                             "changefreq": "Weekly"}])
    xml = to_xml(report)
    assert "https://example.com/x?a=1&amp;b=2" in xml
    assert "<priority>0.8</priority>" in xml and "<changefreq>weekly</changefreq>" in xml
