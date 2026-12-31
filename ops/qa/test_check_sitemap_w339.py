#!/usr/bin/env python3
"""Targeted pins for ops/qa/check_sitemap_freshness.py (wave 339, w339).

42 pins: subprocess CLI truth (rc, markdown, --json schema) + importlib
unit pins for parse_lastmod_date / loc_prefix / derive_prefix. tmp_path
fixtures only; NO full-repo pytest per the wave lock.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "check_sitemap_freshness.py"
FIXTURE = HERE / "sitemap_fixture"


def run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(TOOL), *[str(a) for a in args]],
        capture_output=True,
        text=True,
        cwd=cwd,
    )


def jrun(*args, cwd=None):
    p = run("--json", *args, cwd=cwd)
    assert p.returncode in (0, 1, 2), p.stderr
    return p, json.loads(p.stdout)


def load_tool():
    spec = importlib.util.spec_from_file_location("csf_w339", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
HEAD = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset {NS}>\n'


def url(loc=None, lastmod=None):
    s = "  <url>\n"
    if loc is not None:
        s += f"    <loc>{loc}</loc>\n"
    if lastmod is not None:
        s += f"    <lastmod>{lastmod}</lastmod>\n"
    return s + "  </url>\n"


def doc(*urls):
    return HEAD + "".join(urls) + "</urlset>\n"


def write_xml(tmp_path, name, text):
    f = tmp_path / name
    f.write_text(text, encoding="utf-8")
    return f


# ---------------------------------------------------------------- units

def test_unit_parse_lastmod_valid_matrix():
    m = load_tool()
    assert m.parse_lastmod_date("2026-12-01").isoformat() == "2026-12-01"
    assert m.parse_lastmod_date("2026-12-10T08:30:00Z").isoformat() == "2026-12-10"
    assert m.parse_lastmod_date("2026-12-10T08:30:00+01:00").isoformat() == "2026-12-10"
    assert m.parse_lastmod_date("2026-12-10T08:30:00.123Z").isoformat() == "2026-12-10"
    assert m.parse_lastmod_date("2026-12-10t08:30:00z").isoformat() == "2026-12-10"
    assert m.parse_lastmod_date(" 2026-12-01 ").isoformat() == "2026-12-01"


def test_unit_parse_lastmod_invalid_matrix():
    m = load_tool()
    assert m.parse_lastmod_date("") is None
    assert m.parse_lastmod_date("   ") is None
    assert m.parse_lastmod_date("not-a-date") is None
    assert m.parse_lastmod_date("2026-13-01") is None      # month 13
    assert m.parse_lastmod_date("2026-02-30") is None      # Feb 30
    assert m.parse_lastmod_date("2026/01/05") is None      # slashes
    assert m.parse_lastmod_date("2026-12-10T25:00:00Z") is None  # hour 25
    assert m.parse_lastmod_date("10-12-2026") is None


def test_unit_loc_prefix():
    m = load_tool()
    assert m.loc_prefix("https://example.com/a") == "https://example.com"
    assert m.loc_prefix("HTTPS://Example.COM/a") == "https://example.com"
    assert m.loc_prefix("/relative/path") == ""
    assert m.loc_prefix("https://example.com/") == "https://example.com"
    assert m.loc_prefix("//example.com/x") == ""  # scheme-relative


def test_unit_derive_prefix():
    m = load_tool()
    p, src = m.derive_prefix(["https://a.com/1", "https://b.com/1", "https://a.com/2"])
    assert (p, src) == ("https://a.com", "derived")
    p, src = m.derive_prefix(["https://b.com/1", "https://a.com/1"])
    assert (p, src) == ("https://a.com", "derived")  # tie -> lexicographic least
    p, src = m.derive_prefix(["/rel", "also-rel"])
    assert (p, src) == (None, "none")


# ------------------------------------------------------------- fixtures

def test_good_fixture_rc0_clean():
    p = run(FIXTURE / "good.xml")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "findings: 0 (P1 0 / P2 0)" in p.stdout
    assert "canonical prefix: https://example.com (derived)" in p.stdout
    assert "as-of: 2026-12-15 (derived-max-lastmod)" in p.stdout
    assert "stale threshold: 90 days (strictly greater)" in p.stdout


def test_good_fixture_json_schema():
    _, d = jrun(FIXTURE / "good.xml")
    assert d["schema"] == "l3-portfolio/check-sitemap-freshness/v1"
    assert d["tool"] == "check_sitemap_freshness"
    assert d["total_locs"] == 3
    assert d["canonical_prefix"] == "https://example.com"
    assert d["canonical_prefix_source"] == "derived"
    assert d["as_of"] == "2026-12-15"
    assert d["as_of_source"] == "derived-max-lastmod"
    assert d["rc"] == 0
    assert d["findings"] == []
    assert d["totals"] == {"findings": 0, "by_priority": {"1": 0, "2": 0}, "by_kind": {}}


def test_dup_fixture_two_duplicates_pinned():
    _, d = jrun(FIXTURE / "dup.xml")
    assert d["rc"] == 2
    f = d["findings"]
    assert len(f) == 2
    assert (f[0]["line"], f[0]["kind"], f[0]["found"]) == (
        12, "duplicate_loc", "https://example.com/ (x2, lines 4,12)")
    assert (f[1]["line"], f[1]["kind"], f[1]["found"]) == (
        16, "duplicate_loc", "https://example.com/about (x2, lines 8,16)")


def test_dup_whitespace_padded_loc_still_duplicates(tmp_path):
    f = write_xml(tmp_path, "pad.xml", doc(
        url(" https://example.com/ ", "2026-12-01"),
        url("https://example.com/", "2026-12-02"),
    ))
    _, d = jrun(f)
    assert len(d["findings"]) == 1
    assert d["findings"][0]["kind"] == "duplicate_loc"


def test_bad_dates_fixture_pinned():
    _, d = jrun(FIXTURE / "bad_dates.xml")
    f = d["findings"]
    assert [(x["kind"], x["line"], x["found"]) for x in f] == [
        ("malformed_lastmod", 4, "https://example.com/a | lastmod=not-a-date"),
        ("malformed_lastmod", 8, "https://example.com/b | lastmod=2026-13-01"),
        ("malformed_lastmod", 12, "https://example.com/c | lastmod="),
        ("missing_lastmod", 16, "https://example.com/d"),
    ]
    assert d["rc"] == 2
    assert d["totals"]["by_kind"] == {"malformed_lastmod": 3, "missing_lastmod": 1}


def test_bad_prefix_fixture_pinned():
    _, d = jrun(FIXTURE / "bad_prefix.xml")
    f = d["findings"]
    assert d["canonical_prefix"] == "https://example.com"
    assert [(x["kind"], x["line"], x["found"]) for x in f] == [
        ("off_canonical_prefix", 12, "http://example.com/b"),
        ("off_canonical_prefix", 16, "https://www.example.com/c"),
    ]
    assert d["rc"] == 2


# ------------------------------------------------------------ lastmod law

def test_valid_lastmod_formats_pass(tmp_path):
    f = write_xml(tmp_path, "ok.xml", doc(
        url("https://example.com/a", "2026-12-01"),
        url("https://example.com/b", "2026-12-01T08:30:00Z"),
        url("https://example.com/c", "2026-12-01T08:30:00+01:00"),
        url("https://example.com/d", "2026-12-01T08:30:00.123Z"),
    ))
    p = run(f)
    assert p.returncode == 0, p.stdout


def test_stale_explicit_as_of_351_days():
    _, d = jrun(FIXTURE / "bad_dates.xml", "--as-of", "2026-12-22")
    stale = [x for x in d["findings"] if x["kind"] == "stale_lastmod"]
    assert len(stale) == 1
    assert stale[0]["found"] == "https://example.com/e lastmod 2026-01-05 (351d old)"
    assert stale[0]["line"] == 19


def test_stale_boundary_exactly_threshold_not_stale(tmp_path):
    # 2026-03-03 -> 2026-06-01 is exactly 90 days: NOT stale (strictly greater)
    f = write_xml(tmp_path, "b90.xml", doc(url("https://example.com/a", "2026-03-03")))
    _, d = jrun(f, "--as-of", "2026-06-01", "--stale-days", "90")
    assert d["findings"] == []
    # 91 days: stale
    f2 = write_xml(tmp_path, "b91.xml", doc(url("https://example.com/a", "2026-03-02")))
    _, d2 = jrun(f2, "--as-of", "2026-06-01", "--stale-days", "90")
    assert len(d2["findings"]) == 1
    assert d2["findings"][0]["kind"] == "stale_lastmod"


def test_stale_default_as_of_is_corpus_max(tmp_path):
    f = write_xml(tmp_path, "mixed.xml", doc(
        url("https://example.com/old", "2026-01-01"),
        url("https://example.com/new", "2026-12-01"),
    ))
    p = run(f)
    assert "as-of: 2026-12-01 (derived-max-lastmod)" in p.stdout
    _, d = jrun(f)
    stale = [x for x in d["findings"] if x["kind"] == "stale_lastmod"]
    assert len(stale) == 1
    assert "334d old" in stale[0]["found"]


def test_future_lastmod_never_stale(tmp_path):
    f = write_xml(tmp_path, "fut.xml", doc(url("https://example.com/a", "2026-12-11")))
    _, d = jrun(f, "--as-of", "2026-12-01")
    assert d["findings"] == []


def test_no_parseable_lastmod_skips_stale_law(tmp_path):
    f = write_xml(tmp_path, "noparse.xml", doc(
        url("https://example.com/a", "garbage"),
        url("https://example.com/b"),
    ))
    p = run(f)
    assert "as-of: n/a (no parseable lastmod; stale law skipped)" in p.stdout
    _, d = jrun(f)
    kinds = sorted(x["kind"] for x in d["findings"])
    assert kinds == ["malformed_lastmod", "missing_lastmod"]


def test_stale_days_zero_flags_any_age(tmp_path):
    f = write_xml(tmp_path, "z.xml", doc(
        url("https://example.com/y", "2026-11-30"),
        url("https://example.com/t", "2026-12-01"),
    ))
    _, d = jrun(f, "--as-of", "2026-12-01", "--stale-days", "0")
    stale = [x for x in d["findings"] if x["kind"] == "stale_lastmod"]
    assert len(stale) == 1
    assert stale[0]["found"].startswith("https://example.com/y")


# ------------------------------------------------------- canonical prefix

def test_prefix_tie_goes_lexicographic_least(tmp_path):
    f = write_xml(tmp_path, "tie.xml", doc(
        url("https://a.com/1", "2026-12-01"),
        url("https://b.com/1", "2026-12-01"),
        url("https://c.com/1", "2026-12-01"),
    ))
    _, d = jrun(f)
    assert d["canonical_prefix"] == "https://a.com"
    flagged = sorted(x["found"] for x in d["findings"] if x["kind"] == "off_canonical_prefix")
    assert flagged == ["https://b.com/1", "https://c.com/1"]


def test_domain_override_forces_prefix(tmp_path):
    f = write_xml(tmp_path, "ov.xml", doc(
        url("https://example.com/", "2026-12-01"),
        url("https://example.com/a", "2026-12-01"),
        url("http://example.com/b", "2026-12-01"),
        url("https://www.example.com/c", "2026-12-01"),
    ))
    _, d = jrun(f, "--domain", "https://www.example.com")
    assert d["canonical_prefix_source"] == "override"
    off = sorted(x["found"] for x in d["findings"] if x["kind"] == "off_canonical_prefix")
    assert off == ["http://example.com/b", "https://example.com/", "https://example.com/a"]


def test_relative_loc_is_off_prefix(tmp_path):
    f = write_xml(tmp_path, "rel.xml", doc(
        url("https://example.com/a", "2026-12-01"),
        url("/about", "2026-12-01"),
    ))
    _, d = jrun(f)
    off = [x for x in d["findings"] if x["kind"] == "off_canonical_prefix"]
    assert len(off) == 1
    assert off[0]["found"] == "/about"


def test_subdomain_lookalike_is_off_prefix(tmp_path):
    # prefix law is scheme://netloc EQUALITY, not startswith
    f = write_xml(tmp_path, "evil.xml", doc(
        url("https://example.com/a", "2026-12-01"),
        url("https://example.com/b", "2026-12-01"),
        url("https://example.com.evil.com/c", "2026-12-01"),
    ))
    _, d = jrun(f)
    off = [x for x in d["findings"] if x["kind"] == "off_canonical_prefix"]
    assert len(off) == 1
    assert off[0]["found"] == "https://example.com.evil.com/c"


# ------------------------------------------------------- structural laws

def test_missing_loc_pinned(tmp_path):
    f = write_xml(tmp_path, "noloc.xml", HEAD + "  <url>\n    <lastmod>2026-12-01</lastmod>\n  </url>\n" + url("https://example.com/ok", "2026-12-01") + "</urlset>\n")
    _, d = jrun(f)
    assert len(d["findings"]) == 1
    assert d["findings"][0]["kind"] == "missing_loc"
    assert d["findings"][0]["line"] == 0
    assert d["findings"][0]["found"] == "entry at line 3"


def test_blank_loc_pinned(tmp_path):
    f = write_xml(tmp_path, "blank.xml", doc(url("   ", "2026-12-01")))
    _, d = jrun(f)
    kinds = [x["kind"] for x in d["findings"]]
    assert "blank_loc" in kinds


def test_empty_sitemap_p1(tmp_path):
    f = write_xml(tmp_path, "empty.xml", HEAD + "</urlset>\n")
    p = run(f)
    assert p.returncode == 2
    _, d = jrun(f)
    assert d["findings"][0]["kind"] == "empty_sitemap"
    assert d["findings"][0]["found"] == "zero usable <loc> entries"


def test_unreadable_xml_rc2_with_finding(tmp_path):
    f = write_xml(tmp_path, "broken.xml", "<urlset>\n  <url>\n    <loc>https://example.com/</loc>\n")
    p = run(f)
    assert p.returncode == 2  # finding, not CLI misuse
    _, d = jrun(f)
    assert d["findings"][0]["kind"] == "url_unreadable"


def test_wrong_root_element(tmp_path):
    f = write_xml(tmp_path, "foo.xml", "<?xml version=\"1.0\"?>\n<foo/>\n")
    _, d = jrun(f)
    assert d["findings"][0]["kind"] == "url_unreadable"
    assert d["findings"][0]["found"] == "root <foo> not urlset/sitemapindex"


def test_namespace_optional(tmp_path):
    f = write_xml(tmp_path, "nons.xml",
                  '<?xml version="1.0"?>\n<urlset>\n  <url>\n    <loc>https://example.com/</loc>\n    <lastmod>2026-12-01</lastmod>\n  </url>\n</urlset>\n')
    assert run(f).returncode == 0


def test_sitemapindex_dup_and_no_missing_lastmod(tmp_path):
    f = write_xml(tmp_path, "idx.xml",
                  '<?xml version="1.0"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                  "  <sitemap>\n    <loc>https://example.com/s1.xml</loc>\n  </sitemap>\n"
                  "  <sitemap>\n    <loc>https://example.com/s1.xml</loc>\n  </sitemap>\n"
                  "  <sitemap>\n    <loc>https://example.com/s2.xml</loc>\n  </sitemap>\n"
                  "</sitemapindex>\n")
    _, d = jrun(f)
    assert len(d["findings"]) == 1
    assert d["findings"][0]["kind"] == "duplicate_loc"
    assert d["findings"][0]["line"] == 7  # second <loc> line


def test_sitemapindex_off_prefix(tmp_path):
    f = write_xml(tmp_path, "idx2.xml",
                  '<?xml version="1.0"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                  "  <sitemap>\n    <loc>https://example.com/s1.xml</loc>\n  </sitemap>\n"
                  "  <sitemap>\n    <loc>https://example.com/s2.xml</loc>\n  </sitemap>\n"
                  "  <sitemap>\n    <loc>http://other.com/s3.xml</loc>\n  </sitemap>\n"
                  "</sitemapindex>\n")
    _, d = jrun(f)
    off = [x for x in d["findings"] if x["kind"] == "off_canonical_prefix"]
    assert len(off) == 1
    assert off[0]["found"] == "http://other.com/s3.xml"


# ------------------------------------------------------------ CLI surface

def test_missing_path_is_url_unreadable(tmp_path):
    p = run(tmp_path / "nope.xml")
    assert p.returncode == 2
    _, d = jrun(tmp_path / "nope.xml")
    assert d["findings"][0]["kind"] == "url_unreadable"
    assert d["findings"][0]["found"] == "no such file or directory"
    assert d["findings"][0]["file"] == str(tmp_path / "nope.xml")


def test_dir_corpus_recursive_and_rel_names(tmp_path):
    corpus = tmp_path / "corpus"
    (corpus / "sub").mkdir(parents=True)
    (corpus / "y.xml").write_text(doc(url("https://example.com/a", "2026-12-01")), encoding="utf-8")
    (corpus / "sub" / "x.xml").write_text(doc(url("https://example.com/b", "2026-12-02")), encoding="utf-8")
    _, d = jrun(corpus)
    assert d["files"] == ["sub/x.xml", "y.xml"]  # sorted, dir-relative posix
    assert d["rc"] == 0


def test_no_paths_rc1():
    p = run()
    assert p.returncode == 1
    assert "no input paths" in p.stderr


def test_bad_as_of_rc1():
    p = run(FIXTURE / "good.xml", "--as-of", "yesterday")
    assert p.returncode == 1
    assert "not a W3C date" in p.stderr


def test_negative_stale_days_rc1():
    p = run(FIXTURE / "good.xml", "--stale-days", "-1")
    assert p.returncode == 1


def test_help_rc0_documents_flags():
    p = run("--help")
    assert p.returncode == 0
    for flag in ("--domain", "--as-of", "--stale-days", "--json", "--out", "--limit"):
        assert flag in p.stdout


def test_out_parity_markdown(tmp_path):
    out = tmp_path / "table.md"
    p = run(FIXTURE / "bad_dates.xml", "--out", out)
    assert out.read_text(encoding="utf-8") == p.stdout


def test_out_parity_json(tmp_path):
    out = tmp_path / "table.json"
    p = run(FIXTURE / "bad_dates.xml", "--json", "--out", out)
    assert out.read_text(encoding="utf-8") == p.stdout
    json.loads(out.read_text(encoding="utf-8"))


def test_limit_truncates_shown_not_totals():
    _, d = jrun(FIXTURE / "dup.xml", "--limit", "1")
    assert len(d["findings"]) == 1
    assert d["totals"]["findings"] == 2


def test_markdown_table_shape_and_sort_order():
    _, d = jrun(FIXTURE)  # whole fixture dir
    seq = [(x["file"], x["kind"], x["line"]) for x in d["findings"]]
    # sorted by (priority, file, line, kind, found). Corpus-wide as_of =
    # 2026-12-15 (max of good.xml), so bad_dates' /e lastmod of
    # 2026-01-05 IS stale across the corpus.
    assert seq == [
        ("bad_dates.xml", "malformed_lastmod", 4),
        ("bad_dates.xml", "malformed_lastmod", 8),
        ("bad_dates.xml", "malformed_lastmod", 12),
        ("bad_prefix.xml", "off_canonical_prefix", 12),
        ("bad_prefix.xml", "off_canonical_prefix", 16),
        ("dup.xml", "duplicate_loc", 12),
        ("dup.xml", "duplicate_loc", 16),
        ("bad_dates.xml", "missing_lastmod", 16),
        ("bad_dates.xml", "stale_lastmod", 19),
    ]
    p = run(FIXTURE)
    assert p.stdout.startswith("# Sitemap freshness & duplicate-URL check\n")
    assert "| priority | file | line | kind | found | fix |" in p.stdout


def test_markdown_clean_row_and_escape(tmp_path):
    f = write_xml(tmp_path, "pipe.xml", doc(
        url("https://example.com/a|b", "2026-12-01"),
        url("https://example.com/a|b", "2026-12-02"),
    ))
    p = run(f)
    assert "a\\|b" in p.stdout  # pipe escaped in the found column


def test_json_totals_by_priority_and_kind():
    _, d = jrun(FIXTURE / "bad_dates.xml")
    assert d["totals"]["by_priority"] == {"1": 3, "2": 1}
    assert d["totals"]["by_kind"]["malformed_lastmod"] == 3
    assert d["rc"] == 2


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))