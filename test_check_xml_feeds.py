"""Wave-294 pins: scripts/check_xml_feeds.py — sitemap.xml + feed.xml
well-formedness & URL-law validator.

Behavior under test (each item is a behavior, not an implementation echo):
  * a clean urlset+atom pair scans with 0 violations;
  * malformed XML -> parse_error (line/col in detail);
  * <url> without <loc> -> url_missing; blank loc -> url_empty;
  * http:// or relative loc -> url_not_https;
  * duplicate loc -> duplicate_url with line = SECOND occurrence;
  * entity-decoded duplicates collide (a&amp;b vs a&b);
  * zero <url>/<entry> -> no_entries; wrong root -> wrong_root;
  * atom entry: missing id -> url_missing, duplicate id -> duplicate_url,
    non-https id -> url_not_https, link without href -> link_empty,
    http link href -> link_not_https;
  * absent target -> target_missing;
  * --include/--exclude globs + payload echo; rc laws 0/2/1;
  * --json payload keys; deterministic rescan.

Run: /usr/bin/python3 -m pytest test_check_xml_feeds.py -q
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
_mod_path = ROOT / "scripts" / "check_xml_feeds.py"
_spec = importlib.util.spec_from_file_location("check_xml_feeds", _mod_path)
xf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(xf)

CLEAN_SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://example.com/a.html</loc>
    <lastmod>2026-12-20</lastmod>
  </url>
  <url>
    <loc>https://example.com/b.html</loc>
  </url>
</urlset>
"""

CLEAN_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <id>https://example.com/feed.xml</id>
  <title>t</title>
  <entry>
    <id>https://example.com/e1</id>
    <title>x</title>
    <link href="https://example.com/e1" rel="alternate"/>
  </entry>
  <entry>
    <id>https://example.com/e2</id>
    <link href="https://example.com/e2" rel="alternate"/>
  </entry>
</feed>
"""


@pytest.fixture
def site(tmp_path: Path) -> Path:
    root = tmp_path / "site"
    root.mkdir()
    (root / "sitemap.xml").write_text(CLEAN_SITEMAP, encoding="utf-8")
    (root / "feed.xml").write_text(CLEAN_FEED, encoding="utf-8")
    return root


def _scan(root: Path, **kw):
    return xf.scan(root, kw.get("includes"), kw.get("excludes"))


def _kinds(res):
    return sorted(v["kind"] for v in res["violations"])


# ---- happy path ----------------------------------------------------------

def test_clean_pair_passes(site):
    res = _scan(site)
    assert res["violations"] == []
    assert res["files"] == 2
    assert res["entries"] == {"sitemap.xml": 2, "feed.xml": 2}
    assert res["by_kind"] == {}


def test_json_payload_keys(site):
    res = _scan(site)
    assert set(res) == {"root", "includes", "excludes", "files",
                        "entries", "violations", "by_kind"}


# ---- sitemap URL laws ----------------------------------------------------

def test_malformed_sitemap_parse_error(site):
    (site / "sitemap.xml").write_text("<urlset><url>", encoding="utf-8")
    res = _scan(site)
    kinds = _kinds(res)
    assert kinds.count("parse_error") >= 1
    pe = next(v for v in res["violations"] if v["kind"] == "parse_error")
    assert "line" in pe["detail"]


def test_url_without_loc_is_missing(site):
    (site / "sitemap.xml").write_text(
        "<urlset><url><lastmod>2026</lastmod></url></urlset>",
        encoding="utf-8")
    res = _scan(site)
    assert "url_missing" in _kinds(res)


def test_blank_loc_is_empty(site):
    (site / "sitemap.xml").write_text(
        "<urlset><url><loc>   </loc></url></urlset>", encoding="utf-8")
    res = _scan(site)
    assert "url_empty" in _kinds(res)


def test_http_loc_is_not_https(site):
    (site / "sitemap.xml").write_text(
        "<urlset><url><loc>http://example.com/a.html</loc></url></urlset>",
        encoding="utf-8")
    res = _scan(site)
    v = next(v for v in res["violations"] if v["kind"] == "url_not_https")
    assert "http://example.com" in v["detail"]


def test_relative_loc_is_not_https(site):
    (site / "sitemap.xml").write_text(
        "<urlset><url><loc>/a.html</loc></url></urlset>", encoding="utf-8")
    res = _scan(site)
    assert "url_not_https" in _kinds(res)


def test_duplicate_loc_line_is_second_occurrence(site):
    (site / "sitemap.xml").write_text(
        "<urlset>\n"
        "  <url><loc>https://example.com/dup.html</loc></url>\n"
        "  <url><loc>https://example.com/other.html</loc></url>\n"
        "  <url><loc>https://example.com/dup.html</loc></url>\n"
        "</urlset>\n", encoding="utf-8")
    res = _scan(site)
    dup = next(v for v in res["violations"] if v["kind"] == "duplicate_url")
    assert dup["line"] == 4  # the SECOND occurrence, not line 2
    assert "occurrence 2" in dup["detail"]


def test_entity_decoded_duplicates_collide(site):
    (site / "sitemap.xml").write_text(
        "<urlset>\n"
        "  <url><loc>https://example.com/?a=b&amp;c=d</loc></url>\n"
        "  <url><loc>https://example.com/?a=b&#38;c=d</loc></url>\n"
        "</urlset>\n", encoding="utf-8")
    res = _scan(site)
    assert "duplicate_url" in _kinds(res)


def test_empty_urlset_is_no_entries(site):
    (site / "sitemap.xml").write_text("<urlset></urlset>", encoding="utf-8")
    res = _scan(site)
    assert "no_entries" in _kinds(res)
    assert res["entries"]["sitemap.xml"] == 0


def test_wrong_root_element(site):
    (site / "sitemap.xml").write_text("<rss></rss>", encoding="utf-8")
    res = _scan(site)
    assert "wrong_root" in _kinds(res)


# ---- atom entry laws -----------------------------------------------------

def test_entry_without_id_is_missing(site):
    (site / "feed.xml").write_text(
        '<feed><entry><title>x</title></entry></feed>', encoding="utf-8")
    res = _scan(site)
    assert "url_missing" in _kinds(res)


def test_duplicate_entry_id(site):
    (site / "feed.xml").write_text(
        '<feed>\n'
        '  <entry><id>https://example.com/x</id></entry>\n'
        '  <entry><id>https://example.com/x</id></entry>\n'
        '</feed>\n', encoding="utf-8")
    res = _scan(site)
    dup = next(v for v in res["violations"] if v["kind"] == "duplicate_url")
    assert dup["line"] == 3  # second occurrence


def test_non_https_entry_id(site):
    (site / "feed.xml").write_text(
        '<feed><entry><id>http://example.com/x</id></entry></feed>',
        encoding="utf-8")
    res = _scan(site)
    assert "url_not_https" in _kinds(res)


def test_entry_link_without_href(site):
    (site / "feed.xml").write_text(
        '<feed><entry><id>https://example.com/x</id>'
        '<link rel="alternate"/></entry></feed>', encoding="utf-8")
    res = _scan(site)
    assert "link_empty" in _kinds(res)


def test_entry_link_http_href(site):
    (site / "feed.xml").write_text(
        '<feed><entry><id>https://example.com/x</id>'
        '<link href="http://example.com/x" rel="alternate"/></entry></feed>',
        encoding="utf-8")
    res = _scan(site)
    assert "link_not_https" in _kinds(res)


def test_empty_feed_is_no_entries(site):
    (site / "feed.xml").write_text("<feed></feed>", encoding="utf-8")
    res = _scan(site)
    assert "no_entries" in _kinds(res)
    assert res["entries"]["feed.xml"] == 0


# ---- targets, globs, rc laws ---------------------------------------------

def test_absent_target_is_target_missing(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    (root / "sitemap.xml").write_text(CLEAN_SITEMAP, encoding="utf-8")
    res = _scan(root)
    assert "target_missing" in _kinds(res)
    assert res["files"] == 1


@pytest.mark.parametrize("includes,expected", [
    (["sitemap.xml"], ["sitemap.xml"]),
    (["*.xml"], ["sitemap.xml", "feed.xml"]),
    ([], ["sitemap.xml", "feed.xml"]),
])
def test_include_filter(site, includes, expected):
    res = _scan(site, includes=includes)
    assert sorted(res["entries"]) == sorted(expected)
    assert res["includes"] == includes


def test_exclude_filter_echoes_payload(site):
    res = _scan(site, excludes=["feed.xml"])
    assert sorted(res["entries"]) == ["sitemap.xml"]
    assert res["excludes"] == ["feed.xml"]


def test_rc_laws(site):
    assert xf.main(["--root", str(site)]) == 0
    (site / "feed.xml").write_text("<feed>", encoding="utf-8")
    assert xf.main(["--root", str(site)]) == 2
    assert xf.main(["--root", str(site / "nope")]) == 1


def test_cli_json_flag(site, capsys):
    rc = xf.main(["--root", str(site), "--json"])
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert rc == 0
    assert payload["files"] == 2


def test_violations_sorted_deterministically(site):
    (site / "sitemap.xml").write_text(
        "<urlset>\n"
        "  <url><loc>http://example.com/z.html</loc></url>\n"
        "  <url><loc>http://example.com/a.html</loc></url>\n"
        "</urlset>\n", encoding="utf-8")
    a = _scan(site)["violations"]
    b = _scan(site)["violations"]
    assert a == b
    assert a == sorted(a, key=lambda v: (v["file"], v["line"], v["kind"]))


def test_check_xml_importable_api(site):
    vs, n = xf.check_xml(CLEAN_SITEMAP, "sitemap.xml")
    assert vs == []
    assert n == 2
