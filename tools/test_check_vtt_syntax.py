#!/usr/bin/env python3
"""Unit tests for tools/check_vtt_syntax.py (stdlib unittest, tmp fixtures)."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import check_vtt_syntax as m  # noqa: E402


def cue(start, end, *payload, ident=None, settings="") -> str:
    out = [f"{ident}\n"] if ident else []
    tail = f" {settings}" if settings else ""
    out.append(f"{start} --> {end}{tail}\n")
    out.extend(f"{p}\n" for p in payload)
    out.append("\n")
    return "".join(out)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, text, name="t.vtt"):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def audit(self, text, **kw):
        return m.audit([self.write(text)], **kw)

    def kinds(self, payload, bucket="findings"):
        return sorted(i["kind"] for i in payload[bucket])

    def one(self, payload, kind, bucket="findings"):
        rows = [i for i in payload[bucket] if i["kind"] == kind]
        self.assertEqual(len(rows), 1, f"expected exactly one {kind}")
        return rows[0]


class TestHeader(Base):
    def test_clean_header(self):
        p = self.audit("WEBVTT\n\n" + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.assertEqual(p["findings"], [])

    def test_missing_header(self):
        p = self.audit("NOTVTT\n\n" + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.assertEqual(self.kinds(p), ["header_missing"])

    def test_bom_is_stripped(self):
        p = self.audit("\ufeffWEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.assertEqual(p["findings"], [])

    def test_header_text_allowed(self):
        p = self.audit("WEBVTT This file has no cues.\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.assertEqual(p["findings"], [])

    def test_header_text_arrow(self):
        p = self.audit("WEBVTT a --> b\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.assertEqual(self.kinds(p), ["header_text_arrow"])

    def test_header_not_separated(self):
        p = self.audit("WEBVTTX\n\n" + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.assertEqual(self.kinds(p), ["header_not_separated"])

    def test_empty_file_is_header_missing(self):
        self.assertEqual(self.kinds(self.audit("")), ["header_missing"])


class TestTimestamps(Base):
    def test_hh_mm_ss_form(self):
        self.assertEqual(m._ts_ms("00:00:01.500"), 1500)
        self.assertEqual(m._ts_ms("01:02:03.004"), 3723004)

    def test_mm_ss_form(self):
        self.assertEqual(m._ts_ms("02:03.004"), 123004)

    def test_hours_may_exceed_two_digits(self):
        self.assertEqual(m._ts_ms("9999:00:00.000"), 9999 * 3600 * 1000)

    def test_minutes_out_of_range(self):
        self.assertIsNone(m._ts_ms("00:99:00.000"))

    def test_seconds_out_of_range(self):
        self.assertIsNone(m._ts_ms("00:00:61.000"))

    def test_short_milliseconds_rejected(self):
        self.assertIsNone(m._ts_ms("00:00:01.50"))

    def test_single_digit_minutes_rejected(self):
        self.assertIsNone(m._ts_ms("0:01.000"))

    def test_missing_milliseconds_rejected(self):
        self.assertIsNone(m._ts_ms("00:00:01"))

    def test_invalid_timestamp_reported_twice(self):
        p = self.audit("WEBVTT\n\n00:99:01.000 --> 00:99:02.000\nHi\n")
        self.assertEqual(self.kinds(p),
                         ["timestamp_invalid", "timestamp_invalid"])

    def test_valid_timestamp_not_reported(self):
        p = self.audit("WEBVTT\n\n" + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.assertEqual(p["findings"], [])


class TestTimingLaws(Base):
    def test_malformed_separator(self):
        p = self.audit("WEBVTT\n\n00:00:01.000->00:00:02.000\nHi\n")
        self.assertEqual(self.kinds(p), ["timing_malformed"])

    def test_missing_spacing(self):
        p = self.audit("WEBVTT\n\n00:00:01.000-->00:00:02.000\nHi\n")
        self.assertEqual(self.kinds(p), ["timing_malformed"])

    def test_block_without_arrow(self):
        p = self.audit("WEBVTT\n\njust some text\n")
        self.assertEqual(self.kinds(p), ["timing_malformed"])

    def test_two_identifier_lines_rejected(self):
        p = self.audit("WEBVTT\n\na\nb\n00:00:01.000 --> 00:00:02.000\nHi\n")
        self.assertEqual(self.kinds(p), ["timing_malformed"])

    def test_end_equal_start(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:05.000", "00:00:05.000", "Hi"))
        self.assertIn("end_not_after_start", self.kinds(p))

    def test_end_before_start(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:05.000", "00:00:04.000", "Hi"))
        self.assertIn("end_not_after_start", self.kinds(p))

    def test_start_not_monotonic(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:05.000", "00:00:06.000", "a")
                       + cue("00:00:01.000", "00:00:02.000", "b"))
        self.assertIn("start_not_monotonic", self.kinds(p))

    def test_equal_start_times_are_monotonic(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:05.000", "00:00:06.000", "a")
                       + cue("00:00:05.000", "00:00:07.000", "b"))
        self.assertNotIn("start_not_monotonic", self.kinds(p))

    def test_empty_payload(self):
        p = self.audit("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n")
        self.assertEqual(self.kinds(p), ["cue_empty_payload"])

    def test_empty_payload_still_counts_as_cue(self):
        p = self.audit("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n")
        self.assertEqual(p["counts"]["cues"], 1)


class TestOverlapAndGaps(Base):
    def test_overlap_detected(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:00.000", "00:00:08.000", "a")
                       + cue("00:00:07.000", "00:00:09.000", "b"))
        self.assertIn("cue_overlap", self.kinds(p))

    def test_abutting_cues_are_gap_too_small(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:00.000", "00:00:02.000", "a")
                       + cue("00:00:02.000", "00:00:04.000", "b"))
        self.assertEqual(self.kinds(p), ["gap_too_small"])

    def test_adequate_gap_clean(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:00.000", "00:00:02.000", "a")
                       + cue("00:00:02.100", "00:00:04.000", "b"))
        self.assertEqual(p["findings"], [])

    def test_gap_threshold_is_configurable(self):
        text = ("WEBVTT\n\n"
                + cue("00:00:00.000", "00:00:02.000", "a")
                + cue("00:00:02.100", "00:00:04.000", "b"))
        self.assertEqual(self.audit(text, min_gap_ms=500)["findings"] != [],
                         True)

    def test_overlap_precedes_gap_law(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:00.000", "00:00:08.000", "a")
                       + cue("00:00:07.000", "00:00:09.000", "b"))
        self.assertNotIn("gap_too_small", self.kinds(p))

    def test_overlap_line_points_at_second_cue(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:00.000", "00:00:08.000", "a")
                       + cue("00:00:07.000", "00:00:09.000", "b"))
        # header 1, blank 2, cue-1 timing 3 + payload 4, blank 5, cue-2 timing 6
        self.assertEqual(self.one(p, "cue_overlap")["line"], 6)


class TestLineLengths(Base):
    def test_line_too_long(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "x" * 43))
        self.assertEqual(self.kinds(p), ["line_too_long"])

    def test_line_at_limit_clean(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "x" * 42))
        self.assertEqual(p["findings"], [])

    def test_limit_is_configurable(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "x" * 43),
                       max_chars=50)
        self.assertEqual(p["findings"], [])

    def test_too_many_lines(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "a", "b", "c"))
        self.assertEqual(self.kinds(p), ["too_many_lines"])

    def test_two_lines_clean(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "a", "b"))
        self.assertEqual(p["findings"], [])

    def test_long_line_number_is_the_payload_line(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "short",
                             "x" * 60))
        self.assertEqual(self.one(p, "line_too_long")["line"], 5)

    def test_max_lines_configurable(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "a", "b", "c"),
                       max_lines=3)
        self.assertEqual(p["findings"], [])


class TestBlocks(Base):
    def test_style_before_cue_clean(self):
        p = self.audit("WEBVTT\n\nSTYLE\n::cue { color: red; }\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.assertEqual(p["findings"], [])

    def test_style_after_cue(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi")
                       + "STYLE\n::cue { color: red; }\n\n")
        self.assertEqual(self.kinds(p), ["block_after_cue"])

    def test_region_after_cue(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi")
                       + "REGION id:r\n\n")
        self.assertEqual(self.kinds(p), ["block_after_cue"])

    def test_style_not_first_line(self):
        p = self.audit("WEBVTT\n\nSTYLE ::cue { color: red; }\n")
        self.assertEqual(self.kinds(p), ["style_not_first_line"])

    def test_arrow_in_style(self):
        p = self.audit("WEBVTT\n\nSTYLE\n::cue { content: '-->'; }\n")
        self.assertEqual(self.kinds(p), ["arrow_in_style"])

    def test_unbalanced_style_braces(self):
        p = self.audit("WEBVTT\n\nSTYLE\n::cue { color: red;\n")
        self.assertEqual(self.kinds(p), ["style_unbalanced"])

    def test_balanced_style_braces_clean(self):
        p = self.audit("WEBVTT\n\nSTYLE\n::cue { color: red; }\n")
        self.assertEqual(p["findings"], [])

    def test_note_block_is_not_a_cue(self):
        p = self.audit("WEBVTT\n\nNOTE this is a comment\nspanning lines\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.assertEqual(p["findings"], [])
        self.assertEqual(p["counts"]["cues"], 1)

    def test_identifier_line_is_not_a_finding(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi", ident="1"))
        self.assertEqual(p["findings"], [])

    def test_duplicate_identifier_is_advisory_only(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "a", ident="1")
                       + cue("00:00:05.000", "00:00:07.000", "b", ident="1"))
        self.assertEqual(p["findings"], [])
        self.assertEqual(self.kinds(p, "advisories"), ["duplicate_identifier"])

    def test_duplicate_identifier_keeps_exit_zero(self):
        text = ("WEBVTT\n\n"
                + cue("00:00:01.000", "00:00:03.000", "a", ident="1")
                + cue("00:00:05.000", "00:00:07.000", "b", ident="1"))
        self.assertEqual(m.main(["--file", self.write(text), "--quiet"]), 0)

    def test_identifier_containing_arrow_is_malformed(self):
        p = self.audit("WEBVTT\n\nfoo-->bar\n"
                       "00:00:01.000 --> 00:00:03.000\nHi\n")
        self.assertEqual(self.kinds(p), ["timing_malformed"])

    def test_distinct_identifiers_clean(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "a", ident="1")
                       + cue("00:00:05.000", "00:00:07.000", "b", ident="2"))
        self.assertEqual(p["findings"], [])


class TestAdvisories(Base):
    def test_cue_too_short(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:01.500", "Hi"))
        self.assertEqual(self.kinds(p, "advisories"), ["cue_too_short"])

    def test_cue_too_long(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:10.000", "Hi"))
        self.assertEqual(self.kinds(p, "advisories"), ["cue_too_long"])

    def test_duration_in_range_no_advisory(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:04.000", "Hi"))
        self.assertEqual(p["advisories"], [])

    def test_reading_speed_high(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:02.000", "y" * 42))
        self.assertIn("reading_speed_high", self.kinds(p, "advisories"))

    def test_reading_speed_within_limit(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:04.000", "y" * 42))
        self.assertNotIn("reading_speed_high", self.kinds(p, "advisories"))

    def test_unknown_setting(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi",
                             settings="colour:red"))
        self.assertEqual(self.kinds(p, "advisories"), ["setting_unknown"])

    def test_repeated_setting(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi",
                             settings="line:0 line:5"))
        self.assertEqual(self.kinds(p, "advisories"), ["setting_repeated"])

    def test_known_settings_clean(self):
        p = self.audit("WEBVTT\n\n"
                       + cue("00:00:01.000", "00:00:03.000", "Hi",
                             settings="line:0 position:20% size:60% align:start"))
        self.assertEqual(p["advisories"], [])

    def test_advisories_never_change_the_exit_code(self):
        text = "WEBVTT\n\n" + cue("00:00:01.000", "00:00:01.500", "Hi")
        self.assertEqual(m.main(["--file", self.write(text), "--quiet"]), 0)


class TestPayloadAndCli(Base):
    def test_clean_exit_zero(self):
        self.assertEqual(m.main(["--file", self.write(
            "WEBVTT\n\n" + cue("00:00:01.000", "00:00:03.000", "Hi")),
            "--quiet"]), 0)

    def test_findings_exit_two(self):
        self.assertEqual(m.main(["--file", self.write(
            "WEBVTT\n\n00:00:01.000 --> 00:00:01.000\nHi\n"),
            "--quiet"]), 2)

    def test_no_target_exit_one(self):
        self.assertEqual(m.main(["--quiet"]), 1)

    def test_missing_root_exit_one(self):
        self.assertEqual(m.main(["--root", self.dir + "-nope", "--quiet"]), 1)

    def test_missing_file_exit_one(self):
        self.assertEqual(m.main(["--file", os.path.join(self.dir, "no.vtt"),
                                 "--quiet"]), 1)

    def test_root_scans_vtt_only(self):
        self.write("WEBVTT\n\n" + cue("00:00:01.000", "00:00:03.000", "Hi"))
        self.write("NOTVTT\n", name="notes.txt")
        self.assertEqual(m.main(["--root", self.dir, "--quiet"]), 0)

    def test_json_payload_shape(self):
        p = self.audit("WEBVTT\n\n00:00:01.000 --> 00:00:01.000\nHi\n")
        self.assertEqual(p["schema"], m.SCHEMA)
        self.assertEqual(p["by_kind"]["end_not_after_start"], 1)
        self.assertEqual(p["counts"]["cues"], 1)

    def test_md_sections(self):
        md = m.render_md(self.audit("WEBVTT\n\n"
                                    "00:00:01.000 --> 00:00:01.000\nHi\n"))
        self.assertIn("## Findings", md)
        self.assertIn("## Advisories", md)
        self.assertIn("end_not_after_start", md)

    def test_md_clean_uses_none(self):
        md = m.render_md(self.audit("WEBVTT\n\n"
                                    + cue("00:00:01.000", "00:00:03.000",
                                          "Hi")))
        self.assertEqual(md.count("_none_"), 2)

    def test_deterministic(self):
        text = ("WEBVTT\n\n"
                + cue("00:00:05.000", "00:00:04.000", "x" * 60)
                + cue("00:00:01.000", "00:00:02.000", "b"))
        self.assertEqual(self.audit(text), self.audit(text))

    def test_parse_vtt_block_splitting(self):
        doc = m.parse_vtt("WEBVTT\n\nNOTE hi\n\n"
                          + cue("00:00:01.000", "00:00:03.000", "a", "b"),
                          "t.vtt")
        self.assertEqual(doc["header"], "WEBVTT")
        self.assertEqual([b["kind"] for b in doc["blocks"]], ["note", "cue"])

    def test_unreadable_file_is_read_error(self):
        p = m.audit([os.path.join(self.dir, "absent.vtt")])
        self.assertEqual(self.kinds(p), ["read_error"])


class TestSyntheticFixtures(Base):
    """Pins the checked-in synthetic fixtures, never the live tracks."""

    FIXTURES = os.path.join(os.path.dirname(__file__), "..", "fixtures",
                            "vtt-syntax")

    def path(self, name):
        return os.path.join(self.FIXTURES, name)

    def test_clean_fixture_has_no_output(self):
        p = m.audit([self.path("clean.vtt")])
        self.assertEqual(p["findings"], [])
        self.assertEqual(p["advisories"], [])
        self.assertEqual(p["counts"]["cues"], 3)

    def test_clean_fixture_exits_zero(self):
        self.assertEqual(m.main(["--file", self.path("clean.vtt"),
                                 "--quiet"]), 0)

    def test_defects_fixture_exits_two(self):
        self.assertEqual(m.main(["--file", self.path("defects.vtt"),
                                 "--quiet"]), 2)

    def test_defects_fixture_law_coverage(self):
        p = m.audit([self.path("defects.vtt")])
        self.assertEqual(sorted({f["kind"] for f in p["findings"]}), [
            "arrow_in_style", "block_after_cue", "cue_empty_payload",
            "cue_overlap", "end_not_after_start", "gap_too_small",
            "header_not_separated", "header_text_arrow", "line_too_long",
            "start_not_monotonic", "style_not_first_line",
            "style_unbalanced", "too_many_lines",
        ])
        self.assertEqual(sorted({a["kind"] for a in p["advisories"]}), [
            "cue_too_long", "duplicate_identifier", "setting_repeated",
            "setting_unknown",
        ])

    def test_defects_fixture_finding_lines_are_in_range(self):
        p = m.audit([self.path("defects.vtt")])
        with open(self.path("defects.vtt"), encoding="utf-8") as fh:
            total = len(fh.read().splitlines())
        for row in p["findings"] + p["advisories"]:
            self.assertTrue(1 <= row["line"] <= total, row)


if __name__ == "__main__":
    unittest.main()
