#!/usr/bin/env python3
"""Unit tests for tools/check_print_media_rules.py.

Each test pins behaviour a wrong implementation would get differently, not the
implementation itself: which media queries count as print, which hide spellings
satisfy a law, and what the exit code is.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_print_media_rules as m  # noqa: E402


def kinds(rows):
    return sorted(r["kind"] for r in rows)


class PrintQuery(unittest.TestCase):
    def test_bare_print_matches(self):
        self.assertTrue(m.applies_to_print("print"))

    def test_only_print_and_feature_matches(self):
        self.assertTrue(m.applies_to_print("only print and (min-width: 1px)"))

    def test_comma_list_with_print_matches(self):
        self.assertTrue(m.applies_to_print("screen, print"))

    def test_all_matches(self):
        self.assertTrue(m.applies_to_print("all"))

    def test_bare_feature_list_matches_because_all_is_implied(self):
        # MDN: "the media type is optional and the all type is implied".
        self.assertTrue(m.applies_to_print("(min-width: 1px)"))

    def test_not_print_does_not_match(self):
        self.assertFalse(m.applies_to_print("not print"))

    def test_not_all_does_not_match(self):
        self.assertFalse(m.applies_to_print("not all and (hover: hover)"))

    def test_screen_does_not_match(self):
        self.assertFalse(m.applies_to_print("only screen and (color)"))

    def test_feature_named_print_is_not_a_media_type(self):
        # A feature containing the word print must not be read as the type.
        self.assertFalse(m.applies_to_print("screen and (--print-mock)"))

    def test_empty_query_does_not_match(self):
        self.assertFalse(m.applies_to_print(""))

    def test_not_print_in_a_comma_list_leaves_only_that_branch_dead(self):
        # "not print, screen" negates print and the second branch is screen,
        # so no branch of this list applies when printing.
        self.assertFalse(m.applies_to_print("not print, screen"))

    def test_not_screen_in_a_comma_list_still_leaves_print_alive(self):
        self.assertTrue(m.applies_to_print("not screen, print"))


class StripComments(unittest.TestCase):
    def test_line_count_is_preserved(self):
        text = "a{}\n/* two\nlines */\nb{}"
        self.assertEqual(m.strip_comments(text).count("\n"), text.count("\n"))

    def test_comment_braces_do_not_affect_balance(self):
        sheet = m.parse_stylesheet("/* } */ @media print { .n { display: none; } }")
        self.assertFalse(sheet["unbalanced"])

    def test_unterminated_comment_is_not_fatal(self):
        sheet = m.parse_stylesheet("@media print { .n { display: none; } } /* open")
        self.assertFalse(sheet["unbalanced"])

    def test_commented_out_rule_is_not_audited(self):
        sheet = m.parse_stylesheet("/* .site-nav { display: none; } */")
        self.assertEqual(sheet["rules"], [])


class Parse(unittest.TestCase):
    def test_nested_media_is_a_print_block(self):
        sheet = m.parse_stylesheet("@media print { .n { display: none; } }")
        self.assertEqual(len(sheet["media"]), 1)
        self.assertEqual(len(sheet["media"][0]["rules"]), 1)

    def test_nested_at_rule_inside_media_is_not_a_rule(self):
        sheet = m.parse_stylesheet(
            "@media print { @supports (display: grid) { .a { color: red; } } }")
        self.assertEqual(sheet["media"][0]["rules"], [])

    def test_import_without_block_is_skipped(self):
        sheet = m.parse_stylesheet('@import url("a.css"); .b { color: red; }')
        self.assertEqual(len(sheet["rules"]), 1)
        self.assertEqual(sheet["rules"][0]["selector"], ".b")

    def test_page_rule_is_flagged(self):
        sheet = m.parse_stylesheet("@page { margin: 1cm; }")
        self.assertTrue(sheet["rules"][0]["at_page"])

    def test_stray_close_brace_is_unbalanced(self):
        self.assertTrue(m.parse_stylesheet("} .a { color: red; }")["unbalanced"])

    def test_unclosed_media_block_is_reported_unbalanced(self):
        sheet = m.parse_stylesheet("@media print { .n { display: none; }")
        self.assertTrue(sheet["unbalanced"])
        self.assertTrue(sheet["media"][0]["unbalanced"])


class SelectorMatching(unittest.TestCase):
    def test_nav_token_matches_a_class(self):
        self.assertTrue(m._selector_matches(".site-nav", m.DEFAULT_NAV_TOKENS))

    def test_nav_token_does_not_match_a_superstring_word(self):
        # "nav" must not match "navigate-results", a different element.
        self.assertFalse(
            m._selector_matches(".navigate-results", ("nav",)))

    def test_heading_tag_matches(self):
        self.assertTrue(m._selector_matches("h2", m.HEADING_TOKENS))

    def test_heading_class_matches(self):
        self.assertTrue(m._selector_matches(".section-heading", m.HEADING_TOKENS))


class Important(unittest.TestCase):
    def test_display_none_important_hides(self):
        rule = {"declarations": [("display", "none !important")]}
        self.assertEqual(m._hides(rule)[0], "display")

    def test_visibility_hidden_important_is_weak(self):
        rule = {"declarations": [("visibility", "hidden !important")]}
        self.assertEqual(m._hides(rule)[0], "visibility")

    def test_display_none_beats_later_visibility_hidden(self):
        rule = {"declarations": [("display", "none"),
                                 ("visibility", "hidden")]}
        self.assertEqual(m._hides(rule)[0], "display")

    def test_display_block_does_not_hide(self):
        rule = {"declarations": [("display", "block")]}
        self.assertEqual(m._hides(rule), ("", ""))

    def test_orphans_important_is_a_valid_positive_integer(self):
        self.assertTrue(m.POSITIVE_INT.match(m._important("3 !important")))


class AuditFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        here = os.path.dirname(os.path.abspath(__file__))
        cls.fx = os.path.join(os.path.dirname(here), "fixtures", "print-media")
        cls.clean = os.path.join(cls.fx, "clean.css")
        cls.defects = os.path.join(cls.fx, "defects.css")
        cls.unbalanced = os.path.join(cls.fx, "unbalanced.css")

    def test_clean_fixture_has_no_findings(self):
        payload = m.audit([self.clean])
        self.assertEqual(payload["findings"], [])
        self.assertEqual(payload["advisories"], [])
        self.assertEqual(payload["counts"]["findings"], 0)
        self.assertEqual(payload["files"][0]["print_blocks"], 1)

    def test_clean_fixture_exits_zero(self):
        self.assertEqual(m.main(["--file", self.clean, "--quiet"]), 0)

    def test_defects_fixture_exits_two(self):
        self.assertEqual(m.main(["--file", self.defects, "--quiet"]), 2)

    def test_defects_fixture_reports_nav_and_fragmentation(self):
        payload = m.audit([self.defects])
        self.assertEqual(kinds(payload["findings"]),
                         ["declaration_malformed", "fragmentation_invalid",
                          "fragmentation_invalid", "nav_not_hidden"])

    def test_defects_fixture_finds_the_four_advisories(self):
        payload = m.audit([self.defects])
        self.assertEqual(kinds(payload["advisories"]),
                         ["chrome_hidden_globally", "chrome_visibility_only",
                          "legacy_page_break_alias", "print_scope_empty"])

    def test_orphans_zero_is_invalid(self):
        payload = m.audit([self.defects])
        details = [f["detail"] for f in payload["findings"]
                   if f["kind"] == "fragmentation_invalid"]
        self.assertTrue(any("orphans: '0'" in d for d in details))

    def test_widows_negative_is_invalid(self):
        payload = m.audit([self.defects])
        details = [f["detail"] for f in payload["findings"]
                   if f["kind"] == "fragmentation_invalid"]
        self.assertTrue(any("widows: '-1'" in d for d in details))

    def test_screen_and_not_print_blocks_do_not_count_as_print_scope(self):
        # 6 @media blocks: screen, not print, print, print and (min-width),
        # only screen, all -> 3 print-matching.
        payload = m.audit([self.defects])
        self.assertEqual(payload["files"][0]["print_blocks"], 3)

    def test_unbalanced_fixture_reports_the_imbalance(self):
        payload = m.audit([self.unbalanced])
        self.assertIn("at_rule_unbalanced", kinds(payload["findings"]))

    def test_root_scan_covers_every_css_file(self):
        payload = m.audit(m._collect(self.fx))
        self.assertEqual(payload["counts"]["files"], 3)


class Laws(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "s.css")

    def tearDown(self):
        self.tmp.cleanup()

    def audit(self, css, **kw):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(css)
        return m.audit([self.path], **kw)

    def finding_kinds(self, css, **kw):
        return kinds(self.audit(css, **kw)["findings"])

    def test_missing_print_block_is_the_only_finding(self):
        self.assertEqual(self.finding_kinds(".a { color: red; }"),
                         ["print_media_missing"])

    def test_print_block_with_no_chrome_gives_all_three_chrome_laws(self):
        css = "@media print { p { orphans: 3; widows: 3; } h2 { break-after: avoid; } }"
        self.assertEqual(self.finding_kinds(css),
                         ["chrome_not_hidden", "nav_not_hidden",
                          "video_not_hidden"])

    def test_chrome_not_hidden_is_not_reported_when_chrome_is_hidden(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), [])

    def test_nav_only_satisfies_chrome_but_not_video(self):
        css = ("@media print { .site-nav { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), ["video_not_hidden"])

    def test_visibility_hidden_does_not_satisfy_a_chrome_law(self):
        css = ("@media print { .site-nav { visibility: hidden; } "
               ".vp-video { visibility: hidden; } "
               "h2 { break-after: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css),
                         ["chrome_not_hidden", "nav_not_hidden",
                          "video_not_hidden"])

    def test_missing_heading_guard_is_reported(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), ["heading_guard_missing"])

    def test_break_inside_avoid_is_not_a_heading_guard(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-inside: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), ["heading_guard_missing"])

    def test_legacy_page_break_after_satisfies_the_guard(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { page-break-after: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), [])
        self.assertIn("legacy_page_break_alias",
                      kinds(self.audit(css)["advisories"]))

    def test_guard_on_a_non_heading_selector_does_not_count(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "p { break-after: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), ["heading_guard_missing"])

    def test_break_after_page_is_not_avoid(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: page; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), ["heading_guard_missing"])

    def test_missing_orphans_and_widows_are_separate_laws(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } }")
        self.assertEqual(self.finding_kinds(css),
                         ["orphans_missing", "widows_missing"])

    def test_default_orphans_and_widows_are_advisory_not_findings(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 2; widows: 2; } }")
        self.assertEqual(self.finding_kinds(css), [])
        self.assertIn("orphans_widows_default",
                      kinds(self.audit(css)["advisories"]))

    def test_orphans_at_three_clears_the_default_advisory(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 3; widows: 2; } }")
        self.assertEqual(self.audit(css)["advisories"], [])

    def test_zero_orphans_is_invalid(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 0; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), ["fragmentation_invalid"])

    def test_fractional_orphans_is_invalid(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 2.5; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), ["fragmentation_invalid"])

    def test_orphans_keyword_is_invalid(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: initial; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), ["fragmentation_invalid"])

    def test_orphans_important_is_valid(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } "
               "p { orphans: 3 !important; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), [])

    def test_declaration_without_a_colon_is_malformed(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 3; widows: 3; } "
               "q { color red; } }")
        self.assertEqual(self.finding_kinds(css), ["declaration_malformed"])

    def test_declaration_outside_print_scope_is_not_malformed(self):
        css = ("q { color red; } "
               "@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), [])

    def test_empty_print_block_is_advisory_only(self):
        css = "@media print { }"
        self.assertNotIn("print_scope_empty", self.finding_kinds(css))
        self.assertIn("print_scope_empty", kinds(self.audit(css)["advisories"]))

    def test_globally_hidden_chrome_does_not_satisfy_the_laws(self):
        css = (".site-nav, .vp-video { display: none; } "
               "@media print { h2 { break-after: avoid; } "
               "p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css),
                         ["chrome_not_hidden", "nav_not_hidden",
                          "video_not_hidden"])
        self.assertIn("chrome_hidden_globally",
                      kinds(self.audit(css)["advisories"]))

    def test_custom_nav_token_replaces_the_built_in_set(self):
        css = ("@media print { .vp-video { display: none; } "
               ".my-chrome { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(
            self.finding_kinds(css, nav_tokens=("my-chrome",)), [])

    def test_builtin_nav_token_stops_matching_once_overridden(self):
        css = ("@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(
            self.finding_kinds(css, nav_tokens=("my-chrome",)),
            ["nav_not_hidden"])

    def test_page_rule_counts_toward_chrome_hiding(self):
        css = ("@page { margin: 1cm; } "
               "@media print { .site-nav, .vp-video { display: none; } "
               "h2 { break-after: avoid; } p { orphans: 3; widows: 3; } }")
        self.assertEqual(self.finding_kinds(css), [])

    def test_unreadable_file_is_an_error_not_a_finding(self):
        payload = m.audit([os.path.join(self.tmp.name, "missing.css")])
        self.assertEqual(payload["counts"]["errors"], 1)
        self.assertEqual(payload["findings"], [])

    def test_error_exit_code_is_one(self):
        self.assertEqual(
            m.main(["--file", os.path.join(self.tmp.name, "no.css"), "--quiet"]),
            1)

    def test_no_arguments_is_a_usage_error(self):
        self.assertEqual(m.main(["--quiet"]), 1)

    def test_missing_root_is_a_usage_error(self):
        self.assertEqual(
            m.main(["--root", os.path.join(self.tmp.name, "nope"), "--quiet"]), 1)


class Render(unittest.TestCase):
    def setUp(self):
        self.payload = m.audit([os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "fixtures", "print-media", "defects.css")])

    def test_markdown_lists_the_finding_kinds(self):
        md = m.render_md(self.payload)
        for kind in ("nav_not_hidden", "fragmentation_invalid"):
            self.assertIn(kind, md)

    def test_markdown_ends_with_a_newline(self):
        self.assertTrue(m.render_md(self.payload).endswith("\n"))

    def test_json_mode_prints_parseable_json(self):
        import contextlib
        import io
        import json
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = m.main(["--file", os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "fixtures", "print-media", "defects.css"), "--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(buf.getvalue())["schema"], m.SCHEMA)

    def test_quiet_prints_nothing(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            m.main(["--file", os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "fixtures", "print-media", "clean.css"), "--quiet"])
        self.assertEqual(buf.getvalue(), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
