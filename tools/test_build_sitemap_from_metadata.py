import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_sitemap_from_metadata import (  # noqa: E402
    build_entries, extract_entries, main, render_xml,
)


def test_url_resolution_url_path_slug():
    urls, error = build_entries({"entries": [
        {"id": "a", "url": "https://example.test/a.html"},
        {"id": "b", "path": "site/case-studies/b.html"},
        {"slug": "c"},
    ]}, base_url="https://example.test")
    assert error is None
    assert [u["loc"] for u in urls] == [
        "https://example.test/a.html",
        "https://example.test/case-studies/b.html",
        "https://example.test/case-studies/c.html",
    ]


def test_dedupe_sort_and_optional_fields():
    urls, error = build_entries([
        {"id": "z", "url": "https://x.test/z", "lastmod": "2026-12-01",
         "changefreq": "weekly", "priority": 0.8},
        {"id": "a", "url": "https://x.test/a"},
        {"id": "z-dup", "url": "https://x.test/z"},
    ])
    assert error is None and len(urls) == 2
    assert urls[0]["loc"] == "https://x.test/a"
    assert urls[1] == {"loc": "https://x.test/z", "lastmod": "2026-12-01",
                       "changefreq": "weekly", "priority": "0.8"}
    assert urls[0]["priority"] is None and urls[0]["lastmod"] is None


def test_invalid_fields_fail_closed():
    assert build_entries([{"id": "a", "lastmod": "2026-13-01"}])[1]
    assert build_entries([{"id": "a", "url": "https://x.test/a",
                           "priority": 1.5}])[1]
    assert build_entries([{"id": "a", "url": "https://x.test/a",
                           "priority": "high"}])[1]
    assert build_entries([{"title": "no locator"}])[1]
    urls, error = build_entries([{"id": "a", "url": "https://x.test/a",
                                  "changefreq": "sometimes"}])
    assert error is None and urls[0]["changefreq"] is None


def test_render_xml_escapes_and_orders():
    xml = render_xml([{"loc": "https://x.test/a?x=1&y=2", "lastmod": "2026-12-01",
                       "changefreq": None, "priority": None}])
    assert xml.startswith('<?xml version="1.0" encoding="UTF-8"?>\n')
    assert "<loc>https://x.test/a?x=1&amp;y=2</loc>" in xml
    assert "<lastmod>2026-12-01</lastmod>" in xml
    assert "<priority>" not in xml and xml.endswith("</urlset>\n")


def test_extract_entries_shapes():
    assert extract_entries({"projects": [{"id": "a"}]}) == [{"id": "a"}]
    assert extract_entries([{"id": "a"}, "skip"]) == [{"id": "a"}]
    assert extract_entries({"url": "https://x.test"}) == []


def test_main_out_and_json(tmp_path, capsys):
    src = tmp_path / "meta.json"
    src.write_text(json.dumps({"entries": [
        {"id": "b", "path": "site/case-studies/b.html"},
        {"id": "a", "url": "https://example.test/a.html"}]}))
    out = tmp_path / "nested" / "sitemap.xml"
    assert main([str(src), "--out", str(out), "--base-url",
                 "https://example.test"]) == 0
    assert out.read_text().count("<url>") == 2
    assert main([str(src), "--json", "--base-url", "https://example.test"]) == 0
    assert json.loads(capsys.readouterr().out)["url_count"] == 2
    assert main([str(tmp_path / "missing.json")]) == 2
