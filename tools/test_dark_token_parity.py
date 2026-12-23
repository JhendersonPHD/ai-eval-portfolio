#!/usr/bin/env python3
"""Unit tests for tools/dark_token_parity.py.

Each test pins behaviour a wrong implementation would get differently: which
media queries reach the alt plane, which invariant spellings bind to which
token, and what the exit code is. Every stylesheet is written into a
``tempfile.TemporaryDirectory`` — no fixture path in this repo is read, so the
suite cannot pass by dogfooding the tool's own inputs.
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dark_token_parity as m  # noqa: E402


def kinds(rows):
    return sorted(r["kind"] for r in rows)


def tokens_for(rows, kind):
    return sorted(r["token"] for r in rows if r["kind"] == kind)


class Harness(unittest.TestCase):
    """Writes a stylesheet to a temp dir and audits it."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "sheet.css")

    def audit(self, css, **kw):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(css)
        return m.audit_file(self.path, **kw)

    def main(self, css, *argv):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(css)
        return m.main(["--file", self.path, *argv])


class QueryPlanes(unittest.TestCase):
    def test_bare_dark_reaches_only_dark(self):
        self.assertEqual(m.query_planes("(prefers-color-scheme: dark)"),
                         {"schemes": {"dark"}, "mentions": True,
                          "applies_to_screen": True, "unknown": False})

    def test_bare_feature_reaches_light_and_dark_not_no_preference(self):
        # Media Queries 5: the bare form is false only for no-preference.
        self.assertEqual(m.query_planes("(prefers-color-scheme)")["schemes"],
                         {"light", "dark"})

    def test_unknown_keyword_is_flagged_and_classifies_nothing(self):
        q = m.query_planes("(prefers-color-scheme: solarized)")
        self.assertTrue(q["unknown"])
        self.assertEqual(q["schemes"], set())

    def test_not_dark_reaches_every_other_scheme(self):
        q = m.query_planes("not (prefers-color-scheme: dark)")
        self.assertEqual(q["schemes"], {"light", "no-preference"})

    def test_comma_list_unions_schemes(self):
        q = m.query_planes("(prefers-color-scheme: dark), "
                           "(prefers-color-scheme: no-preference)")
        self.assertEqual(q["schemes"], {"dark", "no-preference"})

    def test_scheme_free_query_reaches_all_schemes(self):
        self.assertEqual(m.query_planes("(min-width: 900px)")["schemes"],
                         set(m.SCHEMES))

    def test_print_type_never_applies_to_screen(self):
        self.assertFalse(
            m.query_planes("print and (prefers-color-scheme: dark)")
            ["applies_to_screen"])

    def test_not_print_applies_to_screen(self):
        self.assertTrue(
            m.query_planes("not print and (prefers-color-scheme: dark)")
            ["applies_to_screen"])

    def test_screen_type_applies_to_screen(self):
        self.assertTrue(
            m.query_planes("only screen and (prefers-color-scheme: dark)")
            ["applies_to_screen"])

    def test_feature_only_query_applies_to_screen(self):
        # Media Queries 4: the media type is optional and `all` is implied.
        self.assertTrue(
            m.query_planes("(prefers-color-scheme: dark)")["applies_to_screen"])

    def test_keyword_matching_is_case_insensitive(self):
        self.assertEqual(
            m.query_planes("(PREFERS-COLOR-SCHEME: DARK)")["schemes"],
            {"dark"})


class SelectorMatching(unittest.TestCase):
    def test_exact_root_matches(self):
        self.assertTrue(m.selector_matches(":root", ":root"))

    def test_comma_list_member_matches(self):
        self.assertTrue(m.selector_matches("html, :root", ":root"))

    def test_data_theme_scope_does_not_match_root(self):
        # A different scope is the A3 defect, not a base-plane match.
        self.assertFalse(m.selector_matches("[data-theme=dark]", ":root"))

    def test_descendant_selector_does_not_match(self):
        self.assertFalse(m.selector_matches("body :root", ":root"))

    def test_whitespace_and_case_are_normalised(self):
        self.assertTrue(m.selector_matches("  :ROOT  ", ":root"))


class TokenParity(Harness):
    def test_fully_paired_sheet_has_no_findings(self):
        res = self.audit(
            ":root{--a:#fff;--b:14px /* @invariant */}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual(res["advisories"], [])

    def test_unpaired_token_is_reported(self):
        res = self.audit(
            ":root{--a:#fff;--b:#eee}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(tokens_for(res["findings"], "token_unpaired"), ["--b"])

    def test_no_alt_block_reports_scope_missing_once_not_per_token(self):
        res = self.audit(":root{--a:#fff;--b:#eee;--c:14px}")
        self.assertEqual(kinds(res["findings"]), ["alt_scope_missing"])
        self.assertNotIn("token_unpaired", kinds(res["findings"]))

    def test_identical_override_is_a_finding(self):
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark){:root{--a:#fff}}")
        self.assertEqual(kinds(res["findings"]), ["override_identical"])

    def test_case_only_override_is_an_advisory_not_a_finding(self):
        res = self.audit(
            ":root{--a:#FFF}"
            "@media (prefers-color-scheme:dark){:root{--a:#fff}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual(kinds(res["advisories"]), ["override_case_only"])

    def test_alt_only_token_is_a_finding(self):
        # var(--b) on the base plane substitutes the guaranteed-invalid value.
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark){:root{--a:#000;--b:#111}}")
        self.assertEqual(tokens_for(res["findings"], "alt_only_token"), ["--b"])

    def test_empty_value_is_a_finding_not_a_fallback(self):
        # CSS Variables 2.2: `--x:;` is a valid empty value, not
        # guaranteed-invalid, so consumers go invalid at computed-value time.
        res = self.audit(
            ":root{--a:#fff;--x:;}"
            "@media (prefers-color-scheme:dark){:root{--a:#000;--x:#111}}")
        self.assertIn("empty_token_value", kinds(res["findings"]))

    def test_empty_value_in_alt_plane_is_reported(self):
        res = self.audit(
            ":root{--a:#fff;--x:#111}"
            "@media (prefers-color-scheme:dark){:root{--a:#000;--x:}}")
        self.assertEqual(tokens_for(res["findings"], "empty_token_value"),
                         ["--x"])

    def test_last_declaration_wins_within_a_plane(self):
        res = self.audit(
            ":root{--a:#fff;--a:#eee}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(res["findings"], [])
        row = [r for r in res["tokens"] if r["token"] == "--a"][0]
        self.assertEqual(row["base"], "#eee")

    def test_non_custom_property_is_ignored(self):
        res = self.audit(
            ":root{color:red;--a:#fff}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual([r["token"] for r in res["tokens"]], ["--a"])

    def test_dark_rule_on_other_scope_does_not_satisfy_pairing(self):
        # A dark block exists, so D1 must not fire; the token stays unpaired
        # and A3 names the scope mismatch.
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark){[data-theme=dark]{--a:#000}}")
        self.assertEqual(kinds(res["findings"]), ["token_unpaired"])
        self.assertIn("scope_selector_mismatch", kinds(res["advisories"]))
        self.assertEqual(res["stats"]["alt_tokens"], 0)


class InvariantTags(Harness):
    def test_block_form_names_its_own_tokens(self):
        res = self.audit(
            "/* @invariant --b --c */\n"
            ":root{--a:#fff;--b:14px;--c:Menlo}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(res["findings"], [])

    def test_block_form_naming_unknown_token_is_a_finding(self):
        res = self.audit(
            "/* @invariant --nope */\n"
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(kinds(res["findings"]), ["invariant_tag_unknown"])

    def test_tagged_but_overridden_is_a_finding(self):
        res = self.audit(
            "/* @invariant --a */\n"
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(kinds(res["findings"]), ["invariant_tag_redundant"])

    def test_trailing_tag_binds_only_the_preceding_declaration(self):
        res = self.audit(
            ":root{--a:#fff;--b:14px; /* @invariant */ --c:Menlo}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(tokens_for(res["findings"], "token_unpaired"), ["--c"])

    def test_tag_before_terminating_semicolon_binds_that_declaration(self):
        res = self.audit(
            ":root{--a:#fff;--b:14px /* @invariant */;--c:Menlo}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(tokens_for(res["findings"], "token_unpaired"), ["--c"])

    def test_tag_cannot_leak_across_a_rule_boundary(self):
        # The tag trails the dark block's closing brace; it must not claim the
        # base-plane token that happens to precede it in offset order.
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}} /* @invariant */")
        self.assertEqual(res["findings"], [])
        self.assertEqual(kinds(res["advisories"]), ["invariant_tag_unbound"])

    def test_local_tag_on_bare_line_binds_nothing(self):
        res = self.audit(
            "/* @invariant */\n"
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual(kinds(res["advisories"]), ["invariant_tag_unbound"])

    def test_custom_invariant_keyword_replaces_the_builtin_set(self):
        res = self.audit(
            "/* @theme-stable --b */\n"
            ":root{--a:#fff;--b:14px}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}",
            invariant_tokens=("theme-stable",))
        self.assertEqual(res["findings"], [])
        self.assertEqual(res["stats"]["invariant_tags"], 1)

    def test_builtin_keyword_is_inert_when_replaced(self):
        res = self.audit(
            "/* @invariant --b */\n"
            ":root{--a:#fff;--b:14px}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}",
            invariant_tokens=("theme-stable",))
        self.assertEqual(tokens_for(res["findings"], "token_unpaired"), ["--b"])


class BlockScope(Harness):
    def test_bare_scheme_block_clobbers_base_plane(self):
        # `(prefers-color-scheme)` matches light too, so a light-preferring
        # user gets the dark values. The declarations land in the clobber
        # plane, so --a also has no alt-plane override at all.
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme){:root{--a:#000}}")
        self.assertEqual(kinds(res["findings"]),
                         ["scope_also_matches_base", "token_unpaired"])
        self.assertEqual(res["stats"]["alt_tokens"], 0)
        self.assertEqual(res["stats"]["clobber_tokens"], 1)

    def test_responsive_breakpoint_is_not_a_theme_override(self):
        # Regression: a scheme-free max-width block redefines the token in
        # BOTH planes at that breakpoint, so it must not satisfy pairing.
        res = self.audit(
            ":root{--a:#fff}"
            "@media (max-width:900px){:root{--a:#eee}}")
        self.assertEqual(kinds(res["findings"]), ["alt_scope_missing"])
        self.assertIn("neutral_scope_token", kinds(res["advisories"]))
        self.assertEqual(res["stats"]["alt_blocks"], 0)
        self.assertEqual(res["stats"]["neutral_tokens"], 1)

    def test_nested_media_intersects_schemes(self):
        # min-width outside, prefers-color-scheme:dark inside: the
        # intersection reaches dark only, so it is a real override.
        res = self.audit(
            ":root{--a:#fff}"
            "@media (min-width:320px){"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual(res["stats"]["alt_tokens"], 1)

    def test_nested_media_intersects_rather_than_clobbers(self):
        # The outer bare block reaches {light,dark}; the inner dark block
        # narrows that to {dark}. Intersection cannot widen it, so the outer
        # block contributes no clobber declarations and must not be flagged.
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme){"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual(res["stats"]["alt_tokens"], 1)
        self.assertEqual(res["stats"]["clobber_tokens"], 0)

    def test_intersection_can_still_clobber(self):
        # Outer narrows to dark, inner widens to bare: {dark} ∩ {light,dark}
        # is {dark}, so this one is a legitimate override, not a clobber.
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark){"
            "@media (prefers-color-scheme){:root{--a:#000}}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual(res["stats"]["alt_tokens"], 1)

    def test_outer_clobber_still_flagged_with_inner_narrowing(self):
        # Outer is a max-width block that redefines the token while an inner
        # dark block also does: the outer stays neutral, the inner overrides.
        res = self.audit(
            ":root{--a:#fff}"
            "@media (max-width:900px){:root{--a:#eee}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}}")
        self.assertEqual(res["findings"], [])
        self.assertIn("neutral_scope_token", kinds(res["advisories"]))
        self.assertEqual(res["stats"]["neutral_tokens"], 1)

    def test_comma_list_reaching_light_is_a_finding(self):
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark),(prefers-color-scheme:light)"
            "{:root{--a:#000}}")
        self.assertIn("scope_also_matches_base", kinds(res["findings"]))

    def test_not_dark_block_is_not_an_alt_plane(self):
        res = self.audit(
            ":root{--a:#fff}"
            "@media not (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(kinds(res["findings"]), ["alt_scope_missing"])

    def test_print_gated_dark_block_is_advisory_only(self):
        res = self.audit(
            ":root{--a:#fff}"
            "@media print and (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertIn("scope_not_screen", kinds(res["advisories"]))

    def test_empty_scheme_block_is_an_advisory(self):
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark){}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertIn("scope_empty", kinds(res["advisories"]))

    def test_unknown_scheme_keyword_is_an_advisory(self):
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:solarized){:root{--a:#000}}"
            "@media (prefers-color-scheme:dark){:root{--a:#111}}")
        self.assertIn("scheme_value_unknown", kinds(res["advisories"]))

    def test_supports_wrapped_base_rule_is_flagged_not_counted(self):
        # @supports is walked for declarations but its conditionality is not
        # evaluated, so A7 says so. The rule still populates the base plane,
        # which is why no alt_scope_missing fires.
        res = self.audit(
            "@supports (display:grid){:root{--a:#fff}}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual(kinds(res["advisories"]), ["wrapper_not_traversed"])
        self.assertEqual(res["stats"]["base_tokens"], 1)

    def test_nested_media_inside_supports_is_still_walked(self):
        # The dark block is found inside @supports, so the alt plane is
        # populated and --a is alt-only.
        res = self.audit(
            "@supports (display:grid){"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}}")
        self.assertEqual(tokens_for(res["findings"], "alt_only_token"), ["--a"])
        self.assertEqual(res["stats"]["alt_tokens"], 1)


class Structure(Harness):
    def test_unbalanced_brace_is_a_finding(self):
        res = self.audit(":root{--a:#fff"
                         "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertIn("brace_unbalanced", kinds(res["findings"]))

    def test_unterminated_comment_is_a_finding(self):
        res = self.audit(":root{--a:#fff} /* never closed")
        self.assertIn("comment_unterminated", kinds(res["findings"]))

    def test_declaration_without_colon_is_a_finding(self):
        res = self.audit(
            ":root{--a:#fff;orphans 3}"
            "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(kinds(res["findings"]), ["declaration_malformed"])

    def test_brace_inside_a_comment_does_not_break_the_scan(self):
        res = self.audit(
            ":root{--a:#fff;/* } { ; */--b:14px}"
            "@media (prefers-color-scheme:dark){:root{--a:#000;--b:16px}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual(res["stats"]["base_tokens"], 2)

    def test_semicolon_inside_a_string_value_does_not_split(self):
        res = self.audit(
            ':root{--a:"a;b";--b:14px}'
            '@media (prefers-color-scheme:dark){:root{--a:#000;--b:16px}}')
        self.assertEqual(res["findings"], [])
        row = [r for r in res["tokens"] if r["token"] == "--a"][0]
        self.assertEqual(row["base"], '"a;b"')

    def test_leading_comment_before_at_media_does_not_hide_it(self):
        res = self.audit(
            ":root{--a:#fff}"
            "/* note */\n@media (prefers-color-scheme:dark){:root{--a:#000}}")
        self.assertEqual(res["findings"], [])
        self.assertEqual(res["stats"]["alt_blocks"], 1)

    def test_media_query_with_nested_parens_is_delimited(self):
        res = self.audit(
            ":root{--a:#fff}"
            "@media (prefers-color-scheme:dark) and (min-width:320px)"
            "{:root{--a:#000}}")
        self.assertEqual(res["findings"], [])

    def test_missing_file_reports_error_not_findings(self):
        res = m.audit_file(os.path.join(self._tmp.name, "absent.css"))
        self.assertIsNotNone(res["error"])
        self.assertEqual(res["findings"], [])


class ExitCodes(Harness):
    def test_clean_sheet_exits_zero(self):
        self.assertEqual(
            self.main(":root{--a:#fff}"
                      "@media (prefers-color-scheme:dark){:root{--a:#000}}",
                      "--quiet"), 0)

    def test_findings_exit_two(self):
        self.assertEqual(self.main(":root{--a:#fff;--b:#eee}", "--quiet"), 2)

    def test_advisory_only_exits_zero(self):
        self.assertEqual(
            self.main(":root{--a:#FFF}"
                      "@media (prefers-color-scheme:dark){:root{--a:#fff}}",
                      "--quiet"), 0)

    def test_missing_file_exits_one(self):
        self.assertEqual(
            m.main(["--file", os.path.join(self._tmp.name, "absent.css"),
                    "--quiet"]), 1)

    def test_missing_root_exits_one(self):
        self.assertEqual(
            m.main(["--root", os.path.join(self._tmp.name, "absent"),
                    "--quiet"]), 1)

    def test_no_input_exits_one(self):
        self.assertEqual(m.main(["--quiet"]), 1)

    def test_equal_schemes_rejected(self):
        self.assertEqual(self.main(":root{}", "--base-scheme", "dark",
                                   "--alt-scheme", "dark", "--quiet"), 1)

    def test_unknown_scheme_rejected(self):
        self.assertEqual(self.main(":root{}", "--alt-scheme", "sepia",
                                   "--quiet"), 1)


class OutputShape(Harness):
    def test_json_payload_carries_schema_and_counts(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(":root{--a:#fff}")
        payload = m.audit([self.path])
        self.assertEqual(payload["schema"], "l3-portfolio/dark-token-parity/v1")
        self.assertEqual(payload["counts"]["files"], 1)
        self.assertEqual(payload["counts"]["findings"], 1)
        self.assertEqual(payload["config"]["alt_scheme"], "dark")

    def test_markdown_is_deterministic_across_runs(self):
        css = (":root{--a:#fff;--b:#eee;--c:14px}"
               "@media (prefers-color-scheme:dark){:root{--a:#000}}")
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(css)
        first = m.render_md(m.audit([self.path]))
        second = m.render_md(m.audit([self.path]))
        self.assertEqual(first, second)

    def test_markdown_escapes_a_pipe_in_a_token_value(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(":root{--a:1px|2px}")
        self.assertIn("1px\\|2px", m.render_md(m.audit([self.path])))

    def test_json_main_emits_parseable_payload(self):
        # No alt block, so D1 collapses the two unpaired tokens into one
        # alt_scope_missing finding.
        css = ":root{--a:#fff;--b:#eee}"
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(css)
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            m.main(["--file", self.path, "--json"])
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["counts"]["findings"], 1)
        self.assertEqual(kinds(payload["findings"]), ["alt_scope_missing"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
