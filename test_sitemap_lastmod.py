import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from sitemap_lastmod import (  # noqa: E402
    SitemapError, build_sitemap, normalize_entry, normalize_lastmod,
    normalize_url, parse_sitemap, validate_priority,
)

TODAY = date(2027, 1, 1)


def test_lastmod_normalization():
    assert normalize_lastmod("2026-12-31", today=TODAY) == "2026-12-31"
    assert normalize_lastmod(date(2026, 12, 31), today=TODAY) == "2026-12-31"
    assert normalize_lastmod("2026-12-31T23:30:00-02:00", today=TODAY) == "2027-01-01"
    assert normalize_lastmod("2026-12-31T10:00:00Z", today=TODAY) == "2026-12-31"
    assert normalize_lastmod(datetime(2026, 12, 31, 23, tzinfo=timezone.utc),
                            today=TODAY) == "2026-12-31"
    for bad in ("2027-01-02", "2026-13-01", "31/12/2026", 42, "", "2026-12-31T25:00:00"):
        with pytest.raises(SitemapError):
            normalize_lastmod(bad, today=TODAY)


def test_url_canonicalization():
    assert normalize_url("HTTPS://Example.COM:443/Case-Study/?x=1#frag") == \
        "https://example.com/Case-Study?x=1"
    assert normalize_url("https://example.com") == "https://example.com/"
    assert normalize_url("https://example.com:8443/a/") == "https://example.com:8443/a"
    for bad in ("http://example.com/", "/relative", "https://example.com/a b",
                "https://user@example.com/", "https://example.com/GlassThorn"):
        with pytest.raises(SitemapError):
            normalize_url(bad)


def test_priority_and_changefreq():
    assert validate_priority(0) == 0.0
    assert validate_priority("0.5") == 0.5
    assert validate_priority(1) == 1.0
    for bad in (-0.1, 1.1, "high", True, float("nan"), float("inf")):
        with pytest.raises(SitemapError):
            validate_priority(bad)
    assert normalize_entry({"loc": "https://example.com/", "changefreq": "WEEKLY"})[
        "changefreq"] == "weekly"
    with pytest.raises(SitemapError):
        normalize_entry({"loc": "https://example.com/", "changefreq": "sometimes"})
    with pytest.raises(SitemapError):
        normalize_entry({"lastmod": "2026-01-01"})


def test_build_and_parse_round_trip():
    entries = [
        {"loc": "https://example.com/b/", "lastmod": "2026-12-01", "priority": 0.5,
         "changefreq": "monthly"},
        {"loc": "https://example.com/a", "lastmod": "2026-12-31T10:00:00Z",
         "priority": 1},
        {"loc": "https://example.com/b", "priority": 0.9},  # duplicate: first wins
    ]
    xml_text = build_sitemap(entries, today=TODAY)
    assert xml_text.startswith("<?xml version='1.0'")
    assert 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"' in xml_text
    assert xml_text.index("/a") < xml_text.index("/b")  # sorted by loc
    assert "<priority>0.5</priority>" in xml_text and "<priority>1.0</priority>" in xml_text
    assert xml_text.count("<url>") == 2
    parsed = parse_sitemap(xml_text, today=TODAY)
    assert parsed == [
        {"loc": "https://example.com/a", "lastmod": "2026-12-31", "priority": 1.0},
        {"loc": "https://example.com/b", "lastmod": "2026-12-01",
         "changefreq": "monthly", "priority": 0.5},
    ]
    with pytest.raises(SitemapError):
        build_sitemap([], today=TODAY)
    with pytest.raises(SitemapError):
        parse_sitemap("<feed/>", today=TODAY)
