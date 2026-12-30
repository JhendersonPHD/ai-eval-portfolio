"""W357 — test suite for tools/check_sitemap.py (canonical-URL & hreflang
sitemap checker, schema l3-portfolio/sitemap-audit/v1). 16 pins P1-P16.
Loader name: check_sitemap_w357 (unique basename/module discipline)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_sitemap.py"
EXAMPLE = HERE / "tools" / "check_sitemap_example.xml"


def _load():
    spec = importlib.util.spec_from_file_location("check_sitemap_w357", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CS = _load()

BASE = '''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://example.com/clean/</loc>
    <lastmod>2026-12-20T09:00:00Z</lastmod>
  </url>
</urlset>
'''


def entry(loc: str, lastmod=None, links: str = "") -> str:
    s = "  <url>\n    <loc>%s</loc>\n" % loc
    if lastmod is not None:
        s += "    <lastmod>%s</lastmod>\n" % lastmod
    if links:
        s += links
    return s + "  </url>\n"


def doc(*entries: str) -> str:
    return BASE.replace("</urlset>", "".join(entries) + "</urlset>")


def line_of(txt: str, needle: str) -> int:
    return 1 + txt[:txt.index(needle)].count("\n")


# P1 ----------------------------------------------------------------------
def test_clean_base_silent():
    r = CS.check(BASE)
    assert r["findings"] == []
    assert r["advisories"] == []
    assert r["census"] == {"entries_seen": 1, "locs_seen": 1,
                           "lastmods_seen": 1, "hreflang_links_seen": 0}
    assert r["by_law"] == {}
    assert r["by_code"] == {}


# P2 ----------------------------------------------------------------------
def test_duplicate_url_fires_on_repeat(tmp_path):
    txt = doc(entry("https://example.com/dup/", "2026-12-20"),
              entry("https://example.com/dup/", "2026-12-21"))
    r = CS.check(txt)
    assert len(r["findings"]) == 1
    f = r["findings"][0]
    assert f["law"] == "duplicate_url"
    assert f["line"] == line_of(txt, "<loc>https://example.com/dup/</loc>\n    <lastmod>2026-12-21")
    assert "first seen line" in f["detail"]
    p = tmp_path / "s.xml"
    p.write_text(txt, encoding="utf-8")
    assert CS.main([str(p), "--quiet"]) == 1


# P3 ----------------------------------------------------------------------
def test_duplicate_canonicalization_rules():
    # whole-string lowercase canonicalization: case variants collapse
    r = CS.check(doc(entry("https://example.com/About/"),
                     entry("https://example.com/about/")))
    assert len(r["findings"]) == 1
    assert r["findings"][0]["law"] == "duplicate_url"
    # different paths -> not duplicates
    r = CS.check(doc(entry("https://example.com/a1/"),
                     entry("https://example.com/a2/")))
    assert [f["law"] for f in r["findings"]] == []
    # scheme/host case collapses -> duplicates
    r = CS.check(doc(entry("https://EXAMPLE.com/x/"),
                     entry("https://example.com/x/")))
    assert len(r["findings"]) == 1
    assert r["findings"][0]["law"] == "duplicate_url"


# P4 ----------------------------------------------------------------------
def test_non_https_loc():
    r = CS.check(doc(entry("http://example.com/a/", "2026-12-20")))
    laws = [f["law"] for f in r["findings"]]
    assert laws == ["non_https_loc"]
    assert "not https" in r["findings"][0]["detail"]
    # empty <loc></loc>
    r = CS.check(doc("  <url>\n    <loc></loc>\n"
                     "    <lastmod>2026-12-20</lastmod>\n  </url>\n"))
    assert r["findings"][0]["detail"] == "empty <loc>"
    assert r["census"]["locs_seen"] == 2
    # missing <loc> entirely
    txt = doc("  <url>\n    <lastmod>2026-12-20</lastmod>\n  </url>\n")
    r = CS.check(txt)
    assert r["findings"][0]["detail"] == "empty <loc>"
    assert r["findings"][0]["line"] == line_of(txt, "  <url>\n    <lastmod>2026-12-20</lastmod>")
    assert r["census"]["locs_seen"] == 1


# P5 ----------------------------------------------------------------------
def test_lastmod_valid_formats():
    valid = ["2026-12-23", "2026-12-23T04:00:00Z",
             "2026-12-23T04:00:00+05:00", "2026-12-23T04:00:00-0500",
             "2026-12-23T04:00:00.123Z"]
    r = CS.check(doc(*[entry("https://example.com/v%d/" % i, v)
                       for i, v in enumerate(valid)]))
    assert r["findings"] == []
    assert r["census"]["lastmods_seen"] == len(valid) + 1


# P6 ----------------------------------------------------------------------
def test_lastmod_stale_formats():
    stale = ["2026-12-23 04:00:00", "12/23/2026", "2026-12-23T04:00:00",
             "", "2026-12-23T04:00:00+05", "yesterday"]
    txt = doc(*[entry("https://example.com/s%d/" % i, v)
                for i, v in enumerate(stale)])
    r = CS.check(txt)
    assert len(r["findings"]) == len(stale)
    assert {f["law"] for f in r["findings"]} == {"lastmod_stale_format"}
    assert all(f["line"] == line_of(txt, "<lastmod>%s</lastmod>" % v)
               for f, v in zip(sorted(r["findings"],
                                      key=lambda f: f["line"]), stale))


# P7 ----------------------------------------------------------------------
def test_entry_without_lastmod_advisory_rc_neutral(tmp_path):
    txt = doc(entry("https://example.com/nolm/"))
    r = CS.check(txt)
    assert r["findings"] == []
    assert len(r["advisories"]) == 1
    a = r["advisories"][0]
    assert a["law"] == "entry_without_lastmod"
    assert a["line"] == line_of(txt, "  <url>\n    <loc>https://example.com/nolm/")
    p = tmp_path / "s.xml"
    p.write_text(txt, encoding="utf-8")
    assert CS.main([str(p), "--quiet"]) == 0


# P8 ----------------------------------------------------------------------
def test_hreflang_alternate_advisory():
    http_link = ('    <xhtml:link rel="alternate" hreflang="es"'
                 ' href="http://example.com/es/" />\n')
    txt = doc(entry("https://example.com/h/", "2026-12-20", links=http_link))
    r = CS.check(txt)
    assert r["findings"] == []
    assert len(r["advisories"]) == 1
    assert r["advisories"][0]["law"] == "hreflang_alternate_non_https"
    assert r["advisories"][0]["line"] == line_of(txt, "<xhtml:link")
    assert r["census"]["hreflang_links_seen"] == 1
    # https alternate -> silent
    https_link = ('    <xhtml:link rel="alternate" hreflang="es"'
                  ' href="https://example.com/es/" />\n')
    r = CS.check(doc(entry("https://example.com/h2/", "2026-12-20",
                           links=https_link)))
    assert r["advisories"] == []
    assert r["census"]["hreflang_links_seen"] == 1
    # rel != alternate -> no A2, but hreflang still counted
    canon_link = ('    <xhtml:link rel="canonical"'
                  ' hreflang="es" href="http://example.com/es/" />\n')
    r = CS.check(doc(entry("https://example.com/h3/", "2026-12-20",
                           links=canon_link)))
    assert r["advisories"] == []
    assert r["census"]["hreflang_links_seen"] == 1


# P9 ----------------------------------------------------------------------
def test_census_determinism_and_sorting():
    txt = doc(entry("https://example.com/z/", "http://x"),
              entry("http://example.com/y/"),
              entry("https://example.com/a/"))
    r1 = CS.check(txt)
    r2 = CS.check(txt)
    assert r1 == r2
    assert r1["census"] == {"entries_seen": 4, "locs_seen": 4,
                            "lastmods_seen": 2, "hreflang_links_seen": 0}
    keys = [(f["law"], f["line"], f["detail"]) for f in r1["findings"]]
    assert keys == sorted(keys)


# P10 ---------------------------------------------------------------------
def test_main_rc_paths(tmp_path):
    assert CS.main([str(tmp_path / "missing.xml"), "--quiet"]) == 2
    clean = tmp_path / "clean.xml"
    clean.write_text(BASE, encoding="utf-8")
    assert CS.main([str(clean), "--quiet"]) == 0
    assert CS.main([str(EXAMPLE), "--quiet"]) == 1


# P11 ---------------------------------------------------------------------
def test_md_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr(CS, "REPO", tmp_path)
    assert CS.main([str(EXAMPLE), "--md", "--quiet"]) == 1
    md = (tmp_path / "reports" / "sitemap-audit.md").read_text(encoding="utf-8")
    assert md.startswith("# Sitemap audit")
    assert "Schema: l3-portfolio/sitemap-audit/v1" in md
    assert "Entries: 6 | Locs: 6 | Lastmods: 5 | hreflang links: 1" in md
    assert "duplicate_url @ L18" in md
    assert "_No findings._" not in md
    md0 = CS.render_md(CS.check(BASE), "base.xml")
    assert md0.startswith("# Sitemap audit")
    assert "_No findings._" in md0

# P12 ---------------------------------------------------------------------
def test_json_artifact_and_quiet(capsys):
    assert CS.main([str(EXAMPLE), "--json", "--quiet"]) == 1
    d = json.loads(capsys.readouterr().out)
    assert d["schema"] == "l3-portfolio/sitemap-audit/v1"
    assert set(d) == {"schema", "findings", "advisories", "census",
                      "by_law", "by_code"}
    assert CS.main([str(EXAMPLE)]) == 1
    summary = capsys.readouterr().out
    assert "entries=6" in summary
    assert "duplicate_url" in summary

# P13 ---------------------------------------------------------------------
def test_comments_stripped_newline_preserving():
    commented = ("<!--\n<url>\n<loc>http://hidden/</loc>\n</url>\n-->\n")
    txt = commented + doc(entry("https://example.com/dup/", "2026-12-20"),
                          entry("https://example.com/dup/", "2026-12-21"))
    r = CS.check(txt)
    assert r["census"]["entries_seen"] == 3
    assert "hidden" not in json.dumps(r)
    dup = [f for f in r["findings"] if f["law"] == "duplicate_url"]
    assert len(dup) == 1
    assert dup[0]["line"] == line_of(txt, "<loc>https://example.com/dup/</loc>\n    <lastmod>2026-12-21")


# P14 ---------------------------------------------------------------------
def test_extra_children_and_loc_trim():
    txt = doc(entry("https://example.com/t/", "2026-12-20",
                    links="    <changefreq>daily</changefreq>\n"
                          "    <priority>0.5</priority>\n"))
    r = CS.check(txt)
    assert r["findings"] == []
    assert r["advisories"] == []
    # surrounding whitespace in <loc> is trimmed -> https match
    r = CS.check(doc(entry("   https://example.com/w/   ", "2026-12-20")))
    assert r["findings"] == []
    # whitespace variants still canonicalize to one key -> U1
    r = CS.check(doc(entry(" https://example.com/dup/ "),
                     entry("https://example.com/dup/   ")))
    assert [f["law"] for f in r["findings"]] == ["duplicate_url"]


# P15 ---------------------------------------------------------------------
def test_empty_urlset():
    txt = BASE.replace("  <url>\n    <loc>https://example.com/clean/</loc>\n"
                       "    <lastmod>2026-12-20T09:00:00Z</lastmod>\n"
                       "  </url>\n", "")
    r = CS.check(txt)
    assert r["census"]["entries_seen"] == 0
    assert r["findings"] == [] and r["advisories"] == []
    md = CS.render_md(r, "empty.xml")
    assert "_No findings._" in md
    assert "Entries: 0 | Locs: 0 | Lastmods: 0 | hreflang links: 0" in md

# P16 ---------------------------------------------------------------------
def test_example_census_exact():
    r = CS.check(EXAMPLE.read_text(encoding="utf-8"))
    assert r["census"] == {"entries_seen": 6, "locs_seen": 6,
                           "lastmods_seen": 5, "hreflang_links_seen": 1}
    assert sorted((f["law"], f["line"]) for f in r["findings"]) == [
        ("duplicate_url", 18), ("lastmod_stale_format", 27),
        ("non_https_loc", 22)]
    assert sorted((a["law"], a["line"]) for a in r["advisories"]) == [
        ("entry_without_lastmod", 29), ("hreflang_alternate_non_https", 35)]
    assert r["by_law"] == {"duplicate_url": 1, "non_https_loc": 1,
                           "lastmod_stale_format": 1}
    assert r["by_code"] == {"entry_without_lastmod": 1,
                            "hreflang_alternate_non_https": 1}
    assert "first seen line 14" in r["findings"][0]["detail"] or any(
        "first seen line 14" in f["detail"] for f in r["findings"])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
