#!/usr/bin/env python3
"""Unit tests for tools/check_webmanifest_consistency.py.

Each test pins behaviour a wrong implementation would get differently — which
icon satisfies a required size, which purpose keywords disable an entry, which
colours count as transparent, and what the exit code is — not the
implementation itself. Synthetic manifests only; no repository path is read.
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_webmanifest_consistency as m  # noqa: E402


def kinds(rows, law=None):
    return sorted(r["kind"] for r in rows if law in (None, r["law"]))


def audit_obj(**members):
    return m.audit_manifest(members)


def icon(src, sizes=None, type_=None, purpose=None):
    entry = {"src": src}
    if sizes is not None:
        entry["sizes"] = sizes
    if type_ is not None:
        entry["type"] = type_
    if purpose is not None:
        entry["purpose"] = purpose
    return entry


def installable():
    """A manifest that satisfies every law, as a base for single-law probes."""
    return {"display": "standalone", "theme_color": "#10131a", "icons": [
        icon("icons/icon-192.png", "192x192", "image/png"),
        icon("icons/icon-512.png", "512x512", "image/png"),
    ]}


class ParseSizes(unittest.TestCase):
    def test_space_separated_tokens_all_parse(self):
        sizes, malformed = m.parse_sizes("48x48 96x96")
        self.assertEqual(sizes, {(48, 48), (96, 96)})
        self.assertEqual(malformed, [])

    def test_any_is_its_own_token(self):
        self.assertEqual(m.parse_sizes("any"), ({"any"}, []))

    def test_zero_and_bare_number_are_malformed(self):
        self.assertEqual(m.parse_sizes("0x48"), (set(), ["0x48"]))
        self.assertEqual(m.parse_sizes("512"), (set(), ["512"]))

    def test_uppercase_x_is_not_a_size_token(self):
        # The spec spelling is a lowercase "x"; "192X192" must not silently
        # parse into a usable size.
        self.assertEqual(m.parse_sizes("192X192"), (set(), ["192X192"]))

    def test_non_string_is_malformed_not_empty(self):
        sizes, malformed = m.parse_sizes(192)
        self.assertEqual(sizes, set())
        self.assertEqual(malformed, ["<not a string>"])


class ParsePurpose(unittest.TestCase):
    def test_omitted_purpose_is_any(self):
        self.assertEqual(m.parse_purpose(None), (set(), set()))

    def test_keywords_are_case_sensitive(self):
        known, unknown = m.parse_purpose("Maskable")
        self.assertEqual(known, set())
        self.assertEqual(unknown, {"Maskable"})

    def test_mixed_known_and_unknown_splits(self):
        self.assertEqual(m.parse_purpose("monochrome fizzbuzz"),
                         ({"monochrome"}, {"fizzbuzz"}))


class ParseColor(unittest.TestCase):
    def test_six_digit_hex_is_opaque(self):
        self.assertEqual(m.parse_color("#42b5f4"), ("hex", 1.0))

    def test_eight_digit_hex_carries_alpha(self):
        kind, alpha = m.parse_color("#42b5f480")
        self.assertEqual(kind, "hex")
        self.assertAlmostEqual(alpha, 128 / 255)

    def test_four_digit_hex_shorthand_expands(self):
        self.assertEqual(m.parse_color("#fff0"), ("hex", 0.0))

    def test_modern_rgb_space_slash_alpha(self):
        self.assertEqual(m.parse_color("rgb(66 133 244 / 50%)"), ("rgb", 0.5))

    def test_legacy_rgba_comma_alpha(self):
        self.assertEqual(m.parse_color("rgba(16, 19, 26, 0.4)"), ("rgb", 0.4))

    def test_hsl_is_read(self):
        self.assertEqual(m.parse_color("hsl(210 40% 12%)"), ("hsl", 1.0))

    def test_named_colour_is_a_keyword_not_a_hex_value(self):
        self.assertEqual(m.parse_color("rebeccapurple"), ("keyword", None))

    def test_out_of_range_alpha_is_invalid(self):
        self.assertEqual(m.parse_color("rgba(1, 2, 3, 2)"), ("invalid", None))

    def test_non_string_is_invalid(self):
        self.assertEqual(m.parse_color(16777226), ("invalid", None))


class IconLaws(unittest.TestCase):
    def test_base_manifest_is_clean(self):
        result = audit_obj(**installable())
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["satisfied_sizes"], ["192x192", "512x512"])

    def test_missing_required_size_is_a_finding(self):
        members = installable()
        members["icons"] = [icon("icons/icon-192.png", "192x192", "image/png")]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"]), ["required_icon_size_missing"])
        self.assertIn("512x512", result["findings"][0]["detail"])

    def test_maskable_only_icon_does_not_satisfy_a_required_size(self):
        members = installable()
        members["icons"] = [
            icon("icons/icon-192.png", "192x192", "image/png"),
            icon("icons/icon-512.png", "512x512", "image/png", "maskable"),
        ]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"]), ["required_icon_size_missing"])

    def test_omitted_purpose_satisfies_a_required_size(self):
        members = installable()
        members["icons"] = [
            icon("icons/icon-192.png", "192x192", "image/png"),
            icon("icons/icon-512.png", "512x512", "image/png"),
        ]
        result = audit_obj(**members)
        self.assertEqual(result["findings"], [])
        self.assertIn("512x512", result["satisfied_sizes"])

    def test_multi_size_entry_satisfies_both_required_sizes(self):
        members = installable()
        members["icons"] = [icon("icons/icon.png", "192x192 512x512",
                                 "image/png")]
        self.assertEqual(audit_obj(**members)["findings"], [])

    def test_vector_any_icon_satisfies_every_required_size(self):
        members = installable()
        members["icons"] = [icon("icons/logo.svg", "any", "image/svg+xml")]
        self.assertEqual(audit_obj(**members)["findings"], [])

    def test_any_on_a_raster_icon_is_advisory_and_satisfies_nothing(self):
        members = installable()
        members["icons"] = [icon("icons/logo.png", "any", "image/png")]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"]), ["required_icon_size_missing"])
        self.assertIn("sizes_any_on_raster", kinds(result["advisories"]))

    def test_absent_sizes_on_a_raster_is_a_finding(self):
        members = installable()
        members["icons"] = [icon("icons/icon-192.png", None, "image/png"),
                            icon("icons/icon-512.png", "512x512", "image/png")]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"], "I2"), ["icon_sizes_malformed"])

    def test_missing_src_is_a_finding(self):
        members = installable()
        members["icons"] = [icon("", "192x192", "image/png"),
                            icon("icons/icon-192.png", "192x192", "image/png"),
                            icon("icons/icon-512.png", "512x512", "image/png")]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"], "I3"), ["icon_src_missing"])

    def test_declared_type_contradicting_the_extension_is_a_finding(self):
        members = installable()
        members["icons"] = [icon("icons/logo.svg", "any", "image/png")]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"], "I4"), ["icon_type_mismatch"])

    def test_type_mismatched_icon_does_not_satisfy_a_required_size(self):
        members = installable()
        members["icons"] = [
            icon("icons/icon-192.png", "192x192", "image/png"),
            icon("icons/icon-512.svg", "512x512", "image/png"),
        ]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"]),
                         ["icon_type_mismatch", "required_icon_size_missing"])

    def test_query_string_does_not_hide_the_extension(self):
        members = installable()
        members["icons"] = [
            icon("icons/icon-192.png", "192x192", "image/png"),
            icon("icons/icon-512.svg?v=2", "512x512", "image/png"),
        ]
        self.assertIn("icon_type_mismatch", kinds(audit_obj(**members)["findings"]))

    def test_purpose_with_only_unknown_keywords_disables_the_icon(self):
        members = installable()
        members["icons"] = [
            icon("icons/icon-192.png", "192x192", "image/png"),
            icon("icons/icon-512.png", "512x512", "image/png", "fizzbuzz"),
        ]
        result = audit_obj(**members)
        self.assertIn("purpose_unrecognized_only", kinds(result["findings"]))
        self.assertIn("required_icon_size_missing", kinds(result["findings"]))

    def test_unknown_keyword_beside_a_valid_one_is_only_advisory(self):
        members = installable()
        members["icons"].append(
            icon("icons/badge-512.png", "512x512", "image/png",
                 "monochrome fizzbuzz"))
        result = audit_obj(**members)
        self.assertEqual(result["findings"], [])
        self.assertIn("purpose_keyword_unknown", kinds(result["advisories"]))

    def test_monochrome_only_icon_does_not_satisfy_a_required_size(self):
        # "monochrome" is a valid keyword, but a monochrome badge is not the
        # plain launcher icon the install criteria ask for.
        members = installable()
        members["icons"] = [
            icon("icons/icon-192.png", "192x192", "image/png"),
            icon("icons/badge-512.png", "512x512", "image/png", "monochrome"),
        ]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"]),
                         ["required_icon_size_missing"])

    def test_icons_member_of_the_wrong_type_is_a_finding(self):
        members = installable()
        members["icons"] = {"src": "icons/icon-192.png"}
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"]), ["icons_not_array"])

    def test_absent_icons_member_is_a_finding(self):
        members = installable()
        del members["icons"]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"], "I1"),
                         ["required_icon_size_missing"])

    def test_maskable_absence_is_advisory_not_a_finding(self):
        result = audit_obj(**installable())
        self.assertIn("maskable_icon_missing", kinds(result["advisories"]))
        self.assertEqual(result["findings"], [])

    def test_any_and_maskable_on_one_image_is_advisory(self):
        members = installable()
        members["icons"] = [
            icon("icons/icon-192.png", "192x192", "image/png"),
            icon("icons/icon-512.png", "512x512", "image/png", "any maskable"),
        ]
        result = audit_obj(**members)
        self.assertIn("any_and_maskable_combined", kinds(result["advisories"]))
        self.assertEqual(result["findings"], [])

    def test_duplicate_entry_is_advisory(self):
        members = installable()
        members["icons"].append(icon("icons/icon-192.png", "192x192",
                                     "image/png"))
        result = audit_obj(**members)
        self.assertIn("duplicate_icon_entry", kinds(result["advisories"]))

    def test_required_sizes_are_configurable(self):
        members = installable()
        members["icons"] = [icon("icons/icon-192.png", "192x192", "image/png")]
        result = m.audit_manifest(members, required_sizes=("192x192",))
        self.assertEqual(result["findings"], [])


class ThemeLaws(unittest.TestCase):
    def test_missing_theme_color_is_a_finding(self):
        members = installable()
        del members["theme_color"]
        self.assertEqual(kinds(audit_obj(**members)["findings"], "T1"),
                         ["theme_color_missing"])

    def test_transparent_theme_color_is_a_finding(self):
        members = installable()
        members["theme_color"] = "rgba(16, 19, 26, 0)"
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"], "T3"),
                         ["theme_color_transparent"])
        self.assertNotIn("theme_color_alpha", kinds(result["advisories"]))

    def test_partly_transparent_theme_color_is_a_finding_and_an_advisory(self):
        members = installable()
        members["theme_color"] = "#10131a66"
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"], "T3"),
                         ["theme_color_transparent"])
        self.assertIn("theme_color_alpha", kinds(result["advisories"]))

    def test_opaque_theme_color_is_clean(self):
        members = installable()
        members["theme_color"] = "rgb(16 19 26)"
        self.assertEqual(audit_obj(**members)["findings"], [])

    def test_unreadable_theme_color_is_invalid(self):
        members = installable()
        members["theme_color"] = "#10131"
        self.assertEqual(kinds(audit_obj(**members)["findings"], "T2"),
                         ["theme_color_invalid"])

    def test_named_colour_is_advisory_not_validated(self):
        members = installable()
        members["theme_color"] = "rebeccapurple"
        result = audit_obj(**members)
        self.assertEqual(result["findings"], [])
        self.assertIn("theme_color_named", kinds(result["advisories"]))


class DisplayLaws(unittest.TestCase):
    def test_missing_display_is_a_finding(self):
        members = installable()
        del members["display"]
        self.assertEqual(kinds(audit_obj(**members)["findings"], "D1"),
                         ["display_missing"])

    def test_browser_display_is_a_finding(self):
        members = installable()
        members["display"] = "browser"
        self.assertEqual(kinds(audit_obj(**members)["findings"], "D3"),
                         ["display_browser"])

    def test_unknown_display_is_invalid(self):
        members = installable()
        members["display"] = "kiosk"
        self.assertEqual(kinds(audit_obj(**members)["findings"], "D2"),
                         ["display_invalid"])

    def test_every_installable_mode_is_clean(self):
        for mode in ("fullscreen", "standalone", "minimal-ui",
                     "window-controls-overlay"):
            members = installable()
            members["display"] = mode
            self.assertEqual(audit_obj(**members)["findings"], [], mode)

    def test_invalid_display_override_entry_is_a_finding(self):
        members = installable()
        members["display_override"] = ["standalone", "kiosk"]
        result = audit_obj(**members)
        self.assertEqual(kinds(result["findings"], "D4"),
                         ["display_override_invalid"])
        self.assertIn("display_override_present", kinds(result["advisories"]))

    def test_empty_display_override_is_a_finding(self):
        members = installable()
        members["display_override"] = []
        self.assertEqual(kinds(audit_obj(**members)["findings"], "D4"),
                         ["display_override_invalid"])


class Cli(unittest.TestCase):
    def _write(self, directory, name, payload):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        return path

    def test_clean_manifest_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "site.webmanifest", installable())
            self.assertEqual(m.main(["--file", path, "--quiet"]), 0)

    def test_defective_manifest_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = installable()
            payload["display"] = "browser"
            path = self._write(tmp, "site.webmanifest", payload)
            self.assertEqual(m.main(["--file", path, "--quiet"]), 2)

    def test_unparseable_manifest_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "site.webmanifest")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{not json")
            self.assertEqual(m.main(["--file", path, "--quiet"]), 1)

    def test_missing_file_exits_one(self):
        self.assertEqual(m.main(["--file", "/nonexistent/x.webmanifest",
                                 "--quiet"]), 1)

    def test_no_paths_exits_one(self):
        self.assertEqual(m.main(["--quiet"]), 1)

    def test_bad_require_size_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "site.webmanifest", installable())
            self.assertEqual(m.main(["--file", path, "--require-size", "192",
                                     "--quiet"]), 1)

    def test_root_scan_finds_webmanifest_and_manifest_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write(tmp, "site.webmanifest", installable())
            self._write(tmp, "manifest.json", installable())
            self._write(tmp, "package.json", {"name": "not a manifest"})
            payload = m.audit(m._collect(tmp))
            self.assertEqual(len(payload["files"]), 2)
            self.assertEqual(payload["findings"], [])

    def test_out_writes_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "site.webmanifest", installable())
            md = os.path.join(tmp, "report.md")
            js = os.path.join(tmp, "report.json")
            self.assertEqual(m.main(["--file", path, "--quiet", "--out", js]), 0)
            self.assertEqual(m.main(["--file", path, "--quiet", "--out", md]), 0)
            with open(js, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["schema"], m.SCHEMA)
            with open(md, encoding="utf-8") as handle:
                self.assertIn("Web app manifest consistency", handle.read())

    def test_markdown_escapes_pipes_in_a_detail(self):
        payload = installable()
        payload["theme_color"] = "#1013|1a"
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "site.webmanifest", payload)
            rendered = m.render_md(m.audit([path]))
        self.assertIn("\\|", rendered)

    def test_json_report_is_deterministic(self):
        payload = installable()
        payload["display"] = "browser"
        first = json.dumps(m.audit_manifest(payload), sort_keys=True)
        second = json.dumps(m.audit_manifest(payload), sort_keys=True)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
