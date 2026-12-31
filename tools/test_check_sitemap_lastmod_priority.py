#!/usr/bin/env python3
"""Unit tests for tools/check_sitemap_lastmod_priority.py (stdlib unittest)."""
from __future__ import annotations

import datetime as _dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import check_sitemap_lastmod_priority as m  # noqa: E402

AS_OF = _dt.date(2026, 12, 23)

HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
TAIL = "</urlset>\n"


def url(loc, lastmod=None, priority=None, freq=None) -> str:
    out = ["  <url>\n", f"    <loc>{loc}</loc>\n"]
    if lastmod is not None:
        out.append(f"    <lastmod>{lastmod}</lastmod>\n")
    if priority is not None:
        out.append(f"    <priority>{priority}</priority>\n")
    if freq is not None:
        out.append(f"    <changefreq>{freq}</changefreq>\n")
    out.append("  </url>\n")
    return "".join(out)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, text, name="sitemap.xml"):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def audit(self, text, as_of=AS_OF, max_age_days=0, name="sitemap.xml"):
        return m.audit([self.write(text, name)], as_of, max_age_days)

    def kinds(self, payload, bucket="findings"):
        return sorted(i["kind"] for i in payload[bucket])


class TestDuplicateUrls(Base):
    def test_duplicate_within_file(self):
        doc = HEAD + url("https://x.test/a") + url("https://x.test/a") + TAIL
        p = self.audit(doc)
        self.assertEqual(self.kinds(p), ["duplicate_url"])
        self.assertIn("sitemap.xml:4", p["findings"][0]["detail"])
        self.assertEqual(p["findings"][0]["line"], 7)

    def test_duplicate_across_files(self):
        a = self.write(HEAD + url("https://x.test/a") + TAIL, "a.xml")
        b = self.write(HEAD + url("https://x.test/a") + TAIL, "b.xml")
        p = m.audit([a, b], AS_OF, 0)
        self.assertEqual(self.kinds(p), ["duplicate_url"])
        self.assertEqual(p["counts"]["unique_urls"], 1)

    def test_distinct_urls_clean(self):
        doc = HEAD + url("https://x.test/a") + url("https://x.test/b") + TAIL
        self.assertEqual(self.audit(doc)["findings"], [])

    def test_duplicate_reported_once_per_extra_occurrence(self):
        doc = HEAD + "".join(url("https://x.test/a") for _ in range(3)) + TAIL
        p = self.audit(doc)
        self.assertEqual(len([f for f in p["findings"]
                              if f["kind"] == "duplicate_url"]), 2)

    def test_query_string_makes_urls_distinct(self):
        doc = (HEAD + url("https://x.test/a?p=1") + url("https://x.test/a?p=2")
               + TAIL)
        self.assertEqual(self.audit(doc)["findings"], [])

    def test_entry_counts_and_unique_urls(self):
        doc = (HEAD + url("https://x.test/a") + url("https://x.test/a")
               + url("https://x.test/b") + TAIL)
        p = self.audit(doc)
        self.assertEqual(p["counts"]["entries"], 3)
        self.assertEqual(p["counts"]["unique_urls"], 2)


class TestLastmod(Base):
    def test_date_only_valid(self):
        self.assertEqual(m._valid_lastmod("2026-12-20"), _dt.date(2026, 12, 20))

    def test_full_datetime_with_zone_valid(self):
        self.assertEqual(m._valid_lastmod("2004-12-23T18:00:15+00:00"),
                         _dt.date(2004, 12, 23))

    def test_zulu_valid(self):
        self.assertEqual(m._valid_lastmod("2026-01-02T03:04:05Z"),
                         _dt.date(2026, 1, 2))

    def test_minutes_only_valid(self):
        self.assertEqual(m._valid_lastmod("2026-01-02T03:04"),
                         _dt.date(2026, 1, 2))

    def test_fractional_seconds_valid(self):
        self.assertEqual(m._valid_lastmod("2026-01-02T03:04:05.123Z"),
                         _dt.date(2026, 1, 2))

    def test_impossible_calendar_date_rejected(self):
        self.assertIsNone(m._valid_lastmod("2026-02-30"))

    def test_month_out_of_range_rejected(self):
        self.assertIsNone(m._valid_lastmod("2026-13-01"))

    def test_hour_out_of_range_rejected(self):
        self.assertIsNone(m._valid_lastmod("2026-01-02T24:00:00Z"))

    def test_zone_out_of_range_rejected(self):
        self.assertIsNone(m._valid_lastmod("2026-01-02T03:04:05+24:00"))

    def test_us_slash_date_rejected(self):
        self.assertIsNone(m._valid_lastmod("12/20/2026"))

    def test_two_digit_year_rejected(self):
        self.assertIsNone(m._valid_lastmod("26-12-20"))

    def test_invalid_lastmod_is_finding(self):
        doc = HEAD + url("https://x.test/a", lastmod="20-12-2026") + TAIL
        self.assertEqual(self.kinds(self.audit(doc)), ["lastmod_invalid"])

    def test_future_lastmod_is_finding(self):
        doc = HEAD + url("https://x.test/a", lastmod="2027-01-01") + TAIL
        self.assertEqual(self.kinds(self.audit(doc)), ["lastmod_future"])

    def test_same_day_lastmod_is_not_future(self):
        doc = HEAD + url("https://x.test/a", lastmod="2026-12-23") + TAIL
        self.assertEqual(self.audit(doc)["findings"], [])

    def test_future_check_respects_as_of(self):
        doc = HEAD + url("https://x.test/a", lastmod="2026-12-31") + TAIL
        p = self.audit(doc, as_of=_dt.date(2027, 1, 5))
        self.assertEqual(p["findings"], [])

    def test_stale_lastmod_advisory_only(self):
        doc = HEAD + url("https://x.test/a", lastmod="2020-01-01") + TAIL
        p = self.audit(doc, max_age_days=30)
        self.assertEqual(p["findings"], [])
        self.assertEqual(self.kinds(p, "advisories"), ["lastmod_stale"])

    def test_stale_disabled_by_default(self):
        doc = HEAD + url("https://x.test/a", lastmod="2020-01-01") + TAIL
        self.assertEqual(self.audit(doc)["advisories"], [])

    def test_missing_lastmod_advisory(self):
        doc = HEAD + url("https://x.test/a") + TAIL
        p = self.audit(doc)
        self.assertEqual(p["findings"], [])
        self.assertEqual(self.kinds(p, "advisories"), ["lastmod_missing"])

    def test_lastmod_line_is_reported(self):
        doc = HEAD + url("https://x.test/a", lastmod="nope") + TAIL
        self.assertEqual(self.audit(doc)["findings"][0]["line"], 5)


class TestPriority(Base):
    def test_bounds_inclusive_clean(self):
        for v in ("0.0", "0.5", "1.0"):
            doc = HEAD + url(f"https://x.test/{v}", priority=v) + TAIL
            self.assertEqual(self.audit(doc)["findings"], [], v)

    def test_above_one_is_finding(self):
        doc = HEAD + url("https://x.test/a", priority="1.5") + TAIL
        self.assertEqual(self.kinds(self.audit(doc)),
                         ["priority_out_of_range"])

    def test_negative_is_finding(self):
        doc = HEAD + url("https://x.test/a", priority="-0.1") + TAIL
        self.assertEqual(self.kinds(self.audit(doc)),
                         ["priority_out_of_range"])

    def test_non_numeric_is_finding(self):
        doc = HEAD + url("https://x.test/a", priority="high") + TAIL
        self.assertEqual(self.kinds(self.audit(doc)),
                         ["priority_not_numeric"])

    def test_bare_one_is_clean(self):
        doc = HEAD + url("https://x.test/a", priority="1") + TAIL
        self.assertEqual(self.audit(doc)["findings"], [])

    def test_precision_advisory(self):
        doc = (HEAD + url("https://x.test/a", "2026-12-01", "0.12345")
               + url("https://x.test/b", "2026-12-01", "0.5") + TAIL)
        p = self.audit(doc)
        self.assertEqual(p["findings"], [])
        self.assertEqual(self.kinds(p, "advisories"), ["priority_precision"])

    def test_uniform_priority_advisory(self):
        doc = (HEAD + url("https://x.test/a", "2026-12-01", "0.7")
               + url("https://x.test/b", "2026-12-01", "0.7") + TAIL)
        p = self.audit(doc)
        self.assertEqual(p["findings"], [])
        self.assertEqual(self.kinds(p, "advisories"), ["uniform_priority"])

    def test_varied_priority_no_uniform_advisory(self):
        doc = (HEAD + url("https://x.test/a", "2026-12-01", "0.7")
               + url("https://x.test/b", "2026-12-01", "0.9") + TAIL)
        self.assertNotIn("uniform_priority", self.kinds(self.audit(doc),
                                                       "advisories"))

    def test_single_entry_not_flagged_uniform(self):
        doc = HEAD + url("https://x.test/a", "2026-12-01", "0.7") + TAIL
        self.assertEqual(self.audit(doc)["advisories"], [])

    def test_no_priority_no_advisory(self):
        doc = (HEAD + url("https://x.test/a", "2026-12-01")
               + url("https://x.test/b", "2026-12-01") + TAIL)
        self.assertEqual(self.audit(doc)["advisories"], [])

    def test_out_of_range_does_not_feed_uniform_advisory(self):
        doc = (HEAD + url("https://x.test/a", priority="7")
               + url("https://x.test/b", priority="7") + TAIL)
        self.assertEqual(self.kinds(self.audit(doc)),
                         ["priority_out_of_range", "priority_out_of_range"])


class TestLocAndHost(Base):
    def test_missing_loc_is_finding(self):
        doc = HEAD + "  <url>\n    <lastmod>2026-12-01</lastmod>\n  </url>\n" \
            + TAIL
        self.assertEqual(self.kinds(self.audit(doc)), ["loc_missing"])

    def test_relative_loc_is_finding(self):
        doc = HEAD + url("/a.html") + TAIL
        self.assertEqual(self.kinds(self.audit(doc)), ["loc_not_absolute"])

    def test_overlong_loc_is_finding(self):
        long_loc = "https://x.test/" + "a" * 2100
        doc = HEAD + url(long_loc) + TAIL
        self.assertIn("loc_too_long", self.kinds(self.audit(doc)))

    def test_loc_at_limit_is_clean(self):
        loc = "https://x.test/" + "a" * (2047 - len("https://x.test/"))
        self.assertEqual(len(loc), 2047)
        doc = HEAD + url(loc) + TAIL
        self.assertEqual(self.audit(doc)["findings"], [])

    def test_host_mismatch_is_finding(self):
        doc = (HEAD + url("https://x.test/a") + url("https://y.test/b") + TAIL)
        self.assertEqual(self.kinds(self.audit(doc)), ["host_mismatch"])

    def test_host_case_insensitive(self):
        doc = (HEAD + url("https://X.test/a") + url("https://x.test/b") + TAIL)
        self.assertEqual(self.audit(doc)["findings"], [])

    def test_port_is_ignored_for_host(self):
        doc = (HEAD + url("https://x.test:443/a")
               + url("https://x.test/b") + TAIL)
        self.assertEqual(self.audit(doc)["findings"], [])

    def test_entity_escaped_ampersand_preserved(self):
        doc = HEAD + url("https://x.test/a?p=1&amp;q=2") + TAIL
        p = self.audit(doc)
        self.assertEqual(p["findings"], [])
        self.assertEqual(p["counts"]["unique_urls"], 1)


class TestChangefreqAndParsing(Base):
    def test_valid_changefreq_clean(self):
        doc = (HEAD + url("https://x.test/a", "2026-12-01", freq="weekly")
               + TAIL)
        self.assertEqual(self.audit(doc)["advisories"], [])

    def test_invalid_changefreq_advisory(self):
        doc = HEAD + url("https://x.test/a", "2026-12-01", freq="fortnightly") + TAIL
        self.assertIn("changefreq_invalid", self.kinds(self.audit(doc),
                                                       "advisories"))

    def test_sitemapindex_entries_parsed(self):
        doc = ('<?xml version="1.0"?>\n'
               '<sitemapindex xmlns="http://www.sitemaps.org/schemas/'
               'sitemap/0.9">\n'
               '  <sitemap><loc>https://x.test/s1.xml</loc></sitemap>\n'
               '  <sitemap><loc>https://x.test/s1.xml</loc></sitemap>\n'
               '</sitemapindex>\n')
        p = self.audit(doc)
        self.assertEqual(p["files"][0]["kind"], "sitemapindex")
        self.assertEqual(self.kinds(p), ["duplicate_url"])

    def test_malformed_xml_is_finding(self):
        p = self.audit(HEAD + "  <url><loc>https://x.test/a</url>\n")
        self.assertEqual(self.kinds(p), ["parse_error"])

    def test_namespaced_children_parsed(self):
        doc = (HEAD + '  <url>\n    <loc>https://x.test/a</loc>\n'
               '    <video:video><video:title>T</video:title></video:video>\n'
               '    <lastmod>2026-12-01</lastmod>\n  </url>\n' + TAIL)
        p = self.audit(doc)
        self.assertEqual(p["counts"]["entries"], 1)
        self.assertEqual(p["findings"], [])

    def test_nested_leaf_does_not_leak_into_entry(self):
        doc = (HEAD + '  <url>\n    <loc>https://x.test/a</loc>\n'
               '    <video:video><video:priority>9</video:priority>'
               '</video:video>\n  </url>\n' + TAIL)
        p = self.audit(doc)
        self.assertEqual(self.kinds(p), [])
        self.assertNotIn("priority_out_of_range", p["by_kind"])

    def test_empty_urlset_is_clean(self):
        p = self.audit(HEAD + TAIL)
        self.assertEqual(p["counts"]["entries"], 0)
        self.assertEqual(p["findings"], [])

    def test_missing_file_is_read_error(self):
        p = m.audit([os.path.join(self.dir, "nope.xml")], AS_OF, 0)
        self.assertEqual(self.kinds(p), ["read_error"])


class TestPayloadAndCli(Base):
    def test_clean_exit_zero(self):
        doc = HEAD + url("https://x.test/a", "2026-12-01", "0.5") + TAIL
        self.assertEqual(m.main(["--file", self.write(doc), "--as-of",
                                 "2026-12-23", "--quiet"]), 0)

    def test_findings_exit_two(self):
        doc = HEAD + url("https://x.test/a", "2026-12-01", "9") + TAIL
        self.assertEqual(m.main(["--file", self.write(doc), "--as-of",
                                 "2026-12-23", "--quiet"]), 2)

    def test_bad_as_of_exit_one(self):
        path = self.write(HEAD + TAIL)
        self.assertEqual(m.main(["--file", path, "--as-of", "nope",
                                 "--quiet"]), 1)

    def test_missing_root_exit_one(self):
        self.assertEqual(m.main(["--root", self.dir + "-nope", "--quiet"]), 1)

    def test_no_target_exit_one(self):
        self.assertEqual(m.main(["--quiet"]), 1)

    def test_missing_file_exit_one(self):
        self.assertEqual(m.main(["--file", os.path.join(self.dir, "no.xml"),
                                 "--quiet"]), 1)

    def test_root_scans_xml_only(self):
        self.write(HEAD + url("https://x.test/a", "2026-12-01") + TAIL)
        with open(os.path.join(self.dir, "notes.txt"), "w") as fh:
            fh.write(HEAD + url("https://x.test/a") + TAIL)
        self.assertEqual(m.main(["--root", self.dir, "--as-of", "2026-12-23",
                                 "--quiet"]), 0)

    def test_json_payload_shape(self):
        doc = HEAD + url("https://x.test/a", "2026-12-01", "9") + TAIL
        p = self.audit(doc)
        self.assertEqual(p["schema"], m.SCHEMA)
        self.assertEqual(p["as_of"], "2026-12-23")
        self.assertEqual(p["by_kind"]["priority_out_of_range"], 1)
        self.assertEqual(p["counts"]["findings"], 1)

    def test_md_sections(self):
        doc = HEAD + url("https://x.test/a", "2026-12-01", "9") + TAIL
        md = m.render_md(self.audit(doc))
        self.assertIn("## Findings", md)
        self.assertIn("## Advisories", md)
        self.assertIn("priority_out_of_range", md)

    def test_md_clean_uses_none(self):
        md = m.render_md(self.audit(HEAD + TAIL))
        self.assertEqual(md.count("_none_"), 2)

    def test_deterministic(self):
        doc = (HEAD + url("https://x.test/a", "bad", "9")
               + url("https://x.test/a") + TAIL)
        self.assertEqual(self.audit(doc), self.audit(doc))


if __name__ == "__main__":
    unittest.main()
