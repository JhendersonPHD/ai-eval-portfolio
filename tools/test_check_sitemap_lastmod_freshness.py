#!/usr/bin/env python3
"""test_check_sitemap_lastmod_freshness.py — W360 pins.

Deterministic: every fixture is a tmp_path sitemap (+ optional mapped files)
and every date-sensitive law passes an explicit --as-of. No network, no writes
outside tmp_path.
"""
import datetime as dt
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
_spec = importlib.util.spec_from_file_location(
    "freshtool", ROOT / "tools" / "check_sitemap_lastmod_freshness.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

AS_OF = dt.date(2026, 12, 26)
GOOD = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
        "  <url><loc>https://ex.com/a.html</loc>"
        "<lastmod>2026-12-01</lastmod></url>\n</urlset>\n")


def _write(tmp_path, text, name="sitemap.xml"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def _laws(res):
    return [f["law"] for f in res["findings"]]


def _adv(res):
    return [a["law"] for a in res["advisories"]]


def _touch(path, iso_date):
    """Create a file with an explicit mtime (UTC midnight of iso_date)."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("<html/>", encoding="utf-8")
    epoch = dt.datetime.strptime(iso_date, "%Y-%m-%d").replace(
        tzinfo=dt.timezone.utc).timestamp()
    os.utime(path, (epoch, epoch))


def test_clean_sitemap_no_findings(tmp_path):
    f = _write(tmp_path, GOOD)
    res = T.audit([f], as_of=AS_OF)
    assert _laws(res) == []
    assert res["files_scanned"] == 1 and res["urls_total"] == 1


def test_u1_http_scheme(tmp_path):
    f = _write(tmp_path, GOOD.replace("https://ex.com", "http://ex.com"))
    assert "U1" in _laws(T.audit([f], as_of=AS_OF))


def test_u2_non_canonical_host(tmp_path):
    f = _write(tmp_path, GOOD)
    res = T.audit([f], as_of=AS_OF, canonical_host="other.com")
    assert "U2" in _laws(res)


def test_u2_uppercase_host_without_canonical(tmp_path):
    f = _write(tmp_path, GOOD.replace("ex.com", "Ex.COM"))
    assert "U2" in _laws(T.audit([f], as_of=AS_OF))


def test_u3_fragment_and_query(tmp_path):
    f = _write(tmp_path, GOOD.replace("a.html</loc>", "a.html#x</loc>"))
    g = _write(tmp_path, GOOD.replace("a.html</loc>", "a.html?utm=1</loc>"),
               "q.xml")
    assert "U3" in _laws(T.audit([f], as_of=AS_OF))
    assert "U3" in _laws(T.audit([g], as_of=AS_OF))


def test_u4_invalid_double_escape_and_nonascii(tmp_path):
    a = _write(tmp_path, GOOD.replace("a.html", "p%zzq.html"))
    b = _write(tmp_path, GOOD.replace("a.html", "%252e%252e/x"), "b.xml")
    c = _write(tmp_path, GOOD.replace("a.html", "caf\u00e9.html"), "c.xml")
    assert "U4" in _laws(T.audit([a], as_of=AS_OF))
    assert "U4" in _laws(T.audit([b], as_of=AS_OF))
    assert "U4" in _laws(T.audit([c], as_of=AS_OF))


def test_f1_missing_mapped_file(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    f = _write(tmp_path, GOOD)
    res = T.audit([f], root=str(site), base_prefix="/", as_of=AS_OF)
    assert "F1" in _laws(res)


def test_f2_stale_lastmod_vs_mtime(tmp_path):
    site = tmp_path / "site"
    _touch(site / "a.html", "2026-12-20")   # newer than lastmod 12-01
    f = _write(tmp_path, GOOD)
    res = T.audit([f], root=str(site), as_of=AS_OF)
    assert "F2" in _laws(res)


def test_f3_future_lastmod_respects_grace(tmp_path):
    future = GOOD.replace("2026-12-01", "2026-12-30")
    f = _write(tmp_path, future)
    assert "F3" in _laws(T.audit([f], as_of=AS_OF))
    res = T.audit([f], as_of=AS_OF, allow_future_days=10)
    assert "F3" not in _laws(res)


def test_b3_index_loc_not_xml(tmp_path):
    idx = ("<?xml version=\"1.0\"?>\n<sitemapindex "
           "xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
           "  <sitemap><loc>https://ex.com/part1.html</loc></sitemap>\n"
           "  <sitemap><loc>https://ex.com/part2.xml.gz</loc></sitemap>\n"
           "</sitemapindex>\n")
    f = _write(tmp_path, idx, "index.xml")
    res = T.audit([f], as_of=AS_OF)
    assert _laws(res) == ["B3"]          # .xml.gz sibling stays clean


def test_j1_parse_error_and_j2_wrong_root(tmp_path):
    bad = _write(tmp_path, "<urlset><url>")
    wrong = _write(tmp_path, "<feed><entry/></feed>", "w.xml")
    assert "J1" in _laws(T.audit([bad], as_of=AS_OF))
    assert "J2" in _laws(T.audit([wrong], as_of=AS_OF))


def test_n1_bulk_uniform_lastmod_advisory(tmp_path):
    body = "".join(
        "  <url><loc>https://ex.com/p%d.html</loc>"
        "<lastmod>2026-12-03</lastmod></url>\n" % i for i in range(6))
    doc = ("<?xml version=\"1.0\"?>\n<urlset "
           "xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
           + body + "</urlset>\n")
    f = _write(tmp_path, doc)
    res = T.audit([f], as_of=AS_OF)
    assert _laws(res) == [] and _adv(res) == ["N1"]


def test_n2_changefreq_contradicts_age(tmp_path):
    doc = GOOD.replace("</url>",
                       "<changefreq>daily</changefreq></url>")
    f = _write(tmp_path, doc)
    res = T.audit([f], as_of=AS_OF, max_age_days=10)
    assert _laws(res) == [] and _adv(res) == ["N2"]


def test_map_loc_index_and_strip(tmp_path):
    assert T.map_loc("https://ex.com/ai/", "r", "/ai/") == ("index.html", False)
    assert T.map_loc("https://ex.com/ai/p.html", "r", "/ai/") == ("p.html",
                                                                  False)
    assert T.map_loc("https://ex.com/other/p.html", "r", "/ai/") is None
    assert T.map_loc("https://ex.com/ai/%2e%2e/x", "r", "/ai/")[1] is True


def test_exit_codes_and_payload(tmp_path, capsys):
    dirty = _write(tmp_path, GOOD.replace("https://", "http://"))
    clean = _write(tmp_path, GOOD, "clean.xml")
    missing = str(tmp_path / "nope.xml")
    assert T.main([dirty, "--as-of", "2026-12-26", "--quiet"]) == 1
    assert T.main([clean, "--as-of", "2026-12-26", "--quiet"]) == 0
    assert T.main([missing, "--as-of", "2026-12-26"]) == 2
    assert T.main([clean, "--as-of", "not-a-date"]) == 2
    assert T.main([clean, "--root", str(tmp_path / "nowhere")]) == 2


def test_b2_file_bytes_over_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "_BYTES_CAP", 10)
    f = _write(tmp_path, GOOD)
    assert "B2" in _laws(T.audit([f], as_of=AS_OF))


def test_b1_url_count_over_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "_URL_CAP", 2)
    body = "".join(
        "  <url><loc>https://ex.com/p%d.html</loc></url>\n" % i
        for i in range(3))
    doc = ("<?xml version=\"1.0\"?>\n<urlset "
           "xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
           + body + "</urlset>\n")
    f = _write(tmp_path, doc)
    assert "B1" in _laws(T.audit([f], as_of=AS_OF))


def test_example_fixture_self_demo():
    path = ROOT / "tools" / "check_sitemap_lastmod_freshness_example.xml"
    res = T.audit([str(path)], as_of=AS_OF,
                  canonical_host="jhendersonphd.github.io")
    laws = set(_laws(res))
    assert {"U1", "U2", "U3", "U4", "F3"} <= laws
    assert "N1" in _adv(res)
