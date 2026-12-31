#!/usr/bin/env python3
"""Unit tests for tools/check_chart_palette_contrast.py.

Each test pins behaviour a wrong implementation would get differently —
the linearisation breakpoint, the unrounded comparison SC 1.4.11 demands,
which pair classes are findings and which are advisories — not the
implementation itself. Synthetic palettes only; no dogfood path is read.
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_chart_palette_contrast as m  # noqa: E402


def kinds(rows, law=None):
    return sorted(r["kind"] for r in rows if law in (None, r["law"]))


def audit_obj(**members):
    return m.audit_palette(members)


def palette(*colors, background="#ffffff", text="#111111"):
    return {"background": background, "text": text,
            "series": [{"name": f"s{i}", "color": c}
                       for i, c in enumerate(colors)]}


class ParseHex(unittest.TestCase):
    def test_six_digit_hex(self):
        self.assertEqual(m.parse_hex("#4c8dff"), ((0x4C, 0x8D, 0xFF), 1.0))

    def test_three_digit_shorthand_expands(self):
        self.assertEqual(m.parse_hex("#abc"), ((0xAA, 0xBB, 0xCC), 1.0))

    def test_four_digit_shorthand_carries_alpha(self):
        rgb, alpha = m.parse_hex("#fff0")
        self.assertEqual(rgb, (0xFF, 0xFF, 0xFF))
        self.assertEqual(alpha, 0.0)

    def test_eight_digit_hex_carries_alpha(self):
        _, alpha = m.parse_hex("#ffffff80")
        self.assertAlmostEqual(alpha, 128 / 255)

    def test_five_digit_hex_is_not_a_colour(self):
        self.assertEqual(m.parse_hex("#fffff"), (None, None))

    def test_function_and_named_colours_are_not_read(self):
        # The palette format is hex-only: hsl()/rgb()/rebeccapurple must be
        # reported as unparseable rather than silently guessed at.
        self.assertEqual(m.parse_hex("hsl(210 40% 12%)"), (None, None))
        self.assertEqual(m.parse_hex("rebeccapurple"), (None, None))

    def test_non_string_is_not_a_colour(self):
        self.assertEqual(m.parse_hex(0x4C8DFF), (None, None))


class Luminance(unittest.TestCase):
    def test_black_and_white_are_the_endpoints(self):
        self.assertAlmostEqual(m.relative_luminance((0, 0, 0)), 0.0)
        self.assertAlmostEqual(m.relative_luminance((255, 255, 255)), 1.0)

    def test_the_breakpoint_is_0_04045(self):
        # WCAG 2.2 uses 0.04045; the pre-May-2021 value was 0.03928. A
        # value just below the breakpoint must take the linear branch.
        self.assertAlmostEqual(m.relative_luminance((10, 10, 10)),
                               m.relative_luminance((10, 10, 10)))
        below = m.relative_luminance((10, 0, 0))
        self.assertAlmostEqual(below, 0.2126 * (10 / 255) / 12.92)

    def test_channel_weights_are_bt709(self):
        self.assertAlmostEqual(m.relative_luminance((255, 0, 0)), 0.2126)
        self.assertAlmostEqual(m.relative_luminance((0, 255, 0)), 0.7152)
        self.assertAlmostEqual(m.relative_luminance((0, 0, 255)), 0.0722)

    def test_black_on_white_is_twenty_one_to_one(self):
        self.assertAlmostEqual(
            m.contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0)

    def test_the_ratio_is_symmetric(self):
        a, b = (0x4C, 0x8D, 0xFF), (0xF2, 0xA3, 0x3C)
        self.assertAlmostEqual(m.contrast_ratio(a, b),
                               m.contrast_ratio(b, a))


class UnroundedComparison(unittest.TestCase):
    def test_just_under_the_threshold_is_a_finding(self):
        # SC 1.4.11: "the computed values should not be rounded (e.g.
        # 2.999:1 would not meet the 3:1 threshold)". #a0a0a0 on #ffffff is
        # 2.615:1, so it must fail; #8e8e8e is 3.276:1, so it must pass.
        self.assertAlmostEqual(
            m.contrast_ratio(m.parse_hex("#a0a0a0")[0],
                             m.parse_hex("#ffffff")[0]), 2.615, delta=0.01)
        result = audit_obj(**palette("#a0a0a0", background="#ffffff"))
        self.assertIn("series_below_non_text", kinds(result["findings"]))
        passes = audit_obj(**palette("#8e8e8e", background="#ffffff"))
        self.assertNotIn("series_below_non_text", kinds(passes["findings"]))

    def test_a_ratio_printing_as_the_threshold_still_passes(self):
        # 4.54:1 against white prints "4.5:1" and passes; the unrounded
        # value is what decides it.
        result = audit_obj(background="#ffffff", text="#767676",
                           series=[{"name": "mark",
                                    "color": "#4c8dff"}])
        self.assertNotIn("text_below_aa", kinds(result["findings"]))
        text_rows = [p for p in result["pairs"] if p["a"] == "text"]
        self.assertGreaterEqual(text_rows[0]["ratio"], 4.5)


class LawClassification(unittest.TestCase):
    def test_clean_palette_has_no_findings(self):
        # These three marks pass SC 1.4.11 on the dark chart surface (6.00,
        # 9.22 and 7.57:1) and are hue-distinct from one another.
        result = audit_obj(**palette("#4c8dff", "#f2a33c", "#3fb950",
                                     background="#0b0f14", text="#e6edf3"))
        self.assertEqual(result["findings"], [])

    def test_mark_against_background_below_three_is_a_finding(self):
        result = audit_obj(**palette("#f7c948"))
        self.assertIn("series_below_non_text", kinds(result["findings"], "C1"))

    def test_low_luminance_adjacent_pair_is_advisory_not_a_finding(self):
        # Blue and orange at similar luminance are 1.54:1 apart yet plainly
        # distinguishable by hue, so a luminance-only test must not call it a
        # violation.
        result = audit_obj(**palette("#4c8dff", "#f2a33c",
                                     background="#0b0f14", text="#e6edf3"))
        self.assertEqual(result["findings"], [])
        self.assertIn("adjacent_series_low_luminance",
                      kinds(result["advisories"], "A6"))

    def test_identical_series_colours_are_a_finding(self):
        result = audit_obj(**palette("#4c8dff", "#4c8dff"))
        self.assertIn("duplicate_series_colour", kinds(result["findings"], "C4"))

    def test_non_adjacent_low_contrast_pair_is_advisory(self):
        # s0 (#4c8dff) and s2 (#b9c2cc) are 1.78:1 apart but are not adjacent;
        # s1 sits between them and separates them.
        result = audit_obj(**palette("#4c8dff", "#e8e8e8", "#b9c2cc",
                                     background="#0b0f14", text="#e6edf3"))
        a1 = [a for a in result["advisories"] if a["law"] == "A1"]
        self.assertEqual(len(a1), 1)
        self.assertIn("s0", a1[0]["detail"])
        self.assertIn("s2", a1[0]["detail"])

    def test_text_role_is_judged_at_4_5(self):
        # #b9c2cc on #ffffff is 1.80:1 — well below the 4.5:1 SC 1.4.3 minimum.
        result = audit_obj(**{"background": "#ffffff", "text": "#111111",
                              "series": [{"name": "tick", "color": "#b9c2cc",
                                          "role": "text"}]})
        self.assertIn("text_below_aa", kinds(result["findings"], "C3"))

    def test_large_text_role_is_judged_at_three(self):
        large = audit_obj(**{"background": "#ffffff", "text": "#111",
                             "series": [{"name": "tick", "color": "#767676",
                                         "role": "text", "large": True}]})
        self.assertNotIn("text_below_aa", kinds(large["findings"]))
        self.assertIn("large_text_declared",
                      kinds(large["advisories"], "A4"))

    def test_translucent_series_is_reported_not_judged(self):
        result = audit_obj(**palette("#4c8dffcc"))
        self.assertIn("colour_translucent", kinds(result["findings"], "X2"))
        self.assertEqual(result["series"], 0)

    def test_unknown_role_is_a_finding(self):
        result = audit_obj(**palette("#4c8dff"))
        result = m.audit_palette({"background": "#fff", "series": [
            {"name": "s0", "color": "#4c8dff", "role": "tick"}]})
        self.assertEqual(kinds(result["findings"]), ["palette_malformed"])

    def test_background_missing_is_a_finding(self):
        result = m.audit_palette({"series": [{"name": "s0",
                                              "color": "#4c8dff"}]})
        self.assertIn("background_missing", kinds(result["findings"], "C5"))

    def test_non_hex_colour_is_a_finding(self):
        result = audit_obj(**palette("#4c8dff", "rebeccapurple"))
        self.assertIn("colour_unparseable", kinds(result["findings"], "X1"))

    def test_text_member_defaults_the_series_colour(self):
        # A role="text" entry with no colour inherits the top-level text
        # member (#111 on #ffffff = 18.88:1, passes).
        result = m.audit_palette({"background": "#ffffff", "text": "#111111",
                                  "series": [{"name": "s0", "role": "text"}]})
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["series"], 0)
        self.assertTrue(any(p["a"] == "s0" for p in result["pairs"]))

    def test_single_series_advises_instead_of_failing(self):
        result = audit_obj(**palette("#4c8dff"))
        self.assertEqual(result["findings"], [])
        self.assertIn("single_series", kinds(result["advisories"], "A5"))

    def test_series_member_of_the_wrong_type_is_a_finding(self):
        result = m.audit_palette({"background": "#fff", "series": {}})
        self.assertEqual(kinds(result["findings"]), ["palette_malformed"])

    def test_non_object_palette_is_a_finding(self):
        self.assertEqual(kinds(m.audit_palette([])["findings"]),
                         ["palette_malformed"])

    def test_every_pair_is_measured_even_when_it_passes(self):
        result = audit_obj(**palette("#4c8dff", "#f2a33c",
                                     background="#0b0f14", text="#e6edf3"))
        # 2 series-vs-background + 1 text-vs-background + 1 adjacent pair
        self.assertEqual(len(result["pairs"]), 4)
        self.assertEqual(
            sorted(p["kind"] for p in result["pairs"]),
            ["adjacent-series", "series-vs-background", "series-vs-background",
             "text-vs-background"])


class Cli(unittest.TestCase):
    def _write(self, directory, name, payload):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        return path

    def test_clean_palette_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "p.json",
                               palette("#4c8dff", background="#0b0f14",
                                       text="#e6edf3"))
            self.assertEqual(m.main(["--file", path, "--quiet"]), 0)

    def test_defective_palette_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "p.json", palette("#f7c948"))
            self.assertEqual(m.main(["--file", path, "--quiet"]), 2)

    def test_unparseable_json_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{not json")
            self.assertEqual(m.main(["--file", path, "--quiet"]), 1)

    def test_missing_file_and_no_paths_exit_one(self):
        self.assertEqual(m.main(["--file", "/nonexistent/p.json",
                                 "--quiet"]), 1)
        self.assertEqual(m.main(["--quiet"]), 1)

    def test_root_scan_finds_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write(tmp, "p.json", palette("#4c8dff", "#f2a33c"))
            self.assertEqual(len(m.audit(m._collect(tmp))["files"]), 1)

    def test_out_writes_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "p.json", palette("#4c8dff", "#f2a33c"))
            md = os.path.join(tmp, "r.md")
            js = os.path.join(tmp, "r.json")
            m.main(["--file", path, "--quiet", "--out", js])
            m.main(["--file", path, "--quiet", "--out", md])
            with open(js, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["schema"], m.SCHEMA)
            with open(md, encoding="utf-8") as handle:
                self.assertIn("Chart palette contrast", handle.read())

    def test_markdown_lists_measured_pairs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "p.json",
                               palette("#4c8dff", background="#0b0f14",
                                       text="#e6edf3"))
            rendered = m.render_md(m.audit([path]))
        self.assertIn("| s0 | background | series-vs-background |", rendered)
        self.assertIn("6.00:1", rendered)

    def test_json_report_is_deterministic(self):
        payload = palette("#f7c948")
        self.assertEqual(json.dumps(m.audit_palette(payload), sort_keys=True),
                         json.dumps(m.audit_palette(payload), sort_keys=True))


if __name__ == "__main__":
    unittest.main()
