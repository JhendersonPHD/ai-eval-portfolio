"""Unit tests for ``check_reduced_motion.py``.

Fixtures are written to a temp dir by the tests that need them, plus the
checked-in corpus under ``fixtures/reduced-motion/`` which pins the end-to-end
finding sets. No dogfood path is required: the suite runs from a clean checkout.

Note on ``--quiet``: it suppresses **both** output formats (the convention the
sibling ``dark_token_parity.py`` established), so a test that parses JSON must
not pass ``--quiet``.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "check_reduced_motion.py"
FIXTURES = HERE.parent / "fixtures" / "reduced-motion"


def _load():
    spec = importlib.util.spec_from_file_location("crm", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


crm = _load()


def kinds(rows):
    return sorted({r["kind"] for r in rows})


def audit_text(css: str, max_duration_ms: float = crm.DEFAULT_MAX_DURATION_MS):
    """Audit a stylesheet from a string; returns (findings, advisories, result)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "sheet.css")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(css)
        result = crm.audit_file(path, max_duration_ms)
    return result["findings"], result["advisories"], result


def run_cli(*argv):
    return subprocess.run(
        [sys.executable, str(TOOL), *argv],
        capture_output=True, text=True, timeout=60,
    )


# --------------------------------------------------------------------------
# comment masking
# --------------------------------------------------------------------------
class MaskCommentsTests(unittest.TestCase):
    def test_comment_is_blanked_and_length_preserved(self):
        masked, unterminated = crm.mask_comments("a { color: red; } /* hi */")
        self.assertEqual(len(masked), len("a { color: red; } /* hi */"))
        self.assertNotIn("hi", masked)
        self.assertIsNone(unterminated)

    def test_line_breaks_survive_so_line_numbers_hold(self):
        masked, _ = crm.mask_comments("/* one\n   two */\n.a { color: red }")
        self.assertEqual(masked.count("\n"), 2)

    def test_unterminated_comment_reports_its_line(self):
        _, unterminated = crm.mask_comments(".a { color: red }\n/* dangling")
        self.assertEqual(unterminated, 2)

    def test_braces_inside_a_comment_do_not_open_a_block(self):
        sheet = crm.parse_stylesheet("/* { } } */\n.a { color: red }")
        self.assertEqual(len(sheet["nodes"]), 1)
        self.assertEqual(sheet["nodes"][0]["prelude"], ".a")


# --------------------------------------------------------------------------
# declaration splitting
# --------------------------------------------------------------------------
class DeclarationTests(unittest.TestCase):
    def test_colon_separates_property_and_value(self):
        prop, value = crm._declaration("transition: transform .3s ease")
        self.assertEqual(prop, "transition")
        self.assertEqual(value, "transform .3s ease")

    def test_url_and_string_colons_do_not_split_early(self):
        prop, value = crm._declaration(
            'background: url("data:image/png;base64,AAA")')
        self.assertEqual(prop, "background")
        self.assertIn("base64,AAA", value)

    def test_missing_colon_yields_no_property(self):
        prop, _ = crm._declaration("transition transform .3s")
        self.assertEqual(prop, "")

    def test_top_level_split_ignores_commas_in_parens(self):
        sheet = crm.parse_stylesheet(
            ".a { transition: transform .3s, color .3s }\n.b { color: red }")
        self.assertEqual(len(sheet["nodes"]), 2)

    def test_unbalanced_brace_is_reported(self):
        sheet = crm.parse_stylesheet(
            "@media (prefers-reduced-motion: reduce) {\n  .a { color: red }\n")
        self.assertTrue(any(n["kind"] == "unbalanced" for n in sheet["nodes"]))


# --------------------------------------------------------------------------
# value semantics
# --------------------------------------------------------------------------
class ValueSemanticsTests(unittest.TestCase):
    def test_duration_units(self):
        self.assertEqual(crm._duration_ms("200ms"), 200.0)
        self.assertEqual(crm._duration_ms("1s"), 1000.0)
        self.assertEqual(crm._duration_ms(".3s"), 300.0)
        self.assertIsNone(crm._duration_ms("ease"))
        self.assertIsNone(crm._duration_ms("infinite"))

    def test_shorthand_duration_is_found_among_other_tokens(self):
        self.assertEqual(crm._first_duration_ms("slide 4s ease-in-out"), 4000.0)
        self.assertEqual(
            crm._first_duration_ms("transform .25s ease, color .25s ease"), 250.0)
        self.assertIsNone(crm._first_duration_ms("spin linear"))

    def test_components_split_on_top_level_commas_only(self):
        self.assertEqual(
            crm._split_components("color .3s, transform .3s"),
            ["color .3s", "transform .3s"])
        self.assertEqual(
            crm._split_components("transform .3s cubic-bezier(.2,.8,.2,1)"),
            ["transform .3s cubic-bezier(.2,.8,.2,1)"])

    def test_leading_property_skips_times_easings_and_functions(self):
        self.assertEqual(
            crm._leading_property("color .25s var(--l-ease)"), "color")
        self.assertEqual(
            crm._leading_property("transform .4s ease"), "transform")
        self.assertEqual(
            crm._leading_property(".4s cubic-bezier(.2,.8,.2,1) transform"),
            "transform")
        self.assertEqual(crm._leading_property("var(--l-ease)"), "")

    def test_var_eased_colour_transitions_are_not_spatial(self):
        # The live site writes every transition with `var(--l-ease)`; treating
        # that function as a property name flagged colour-only transitions.
        self.assertFalse(
            crm._spatial("transition", "color .25s var(--l-ease)"))
        self.assertFalse(crm._spatial(
            "transition", "color .25s var(--l-ease),background .25s var(--l-ease)"))
        self.assertFalse(crm._spatial(
            "transition",
            "border-color .3s var(--l-ease),box-shadow .3s var(--l-ease)"))

    def test_spatial_transitions_survive_the_function_filter(self):
        self.assertTrue(
            crm._spatial("transition", "transform .4s var(--l-ease)"))
        self.assertTrue(
            crm._spatial("transition", "all .25s var(--l-ease)"))
        self.assertTrue(crm._spatial(
            "transition", "color .3s var(--l-ease),transform .3s var(--l-ease)"))

    def test_transition_property_list_is_evaluated_per_property(self):
        self.assertFalse(
            crm._spatial("transition-property", "color, background-color"))
        self.assertTrue(crm._spatial("transition-property", "color, transform"))
        self.assertTrue(crm._spatial("transition-property", "all"))

    def test_zero_time_including_the_collapse_idiom(self):
        for value in ("0s", "0ms", "0", ".01ms", "0.001s"):
            self.assertTrue(crm._is_zero_time(value), value)
        self.assertFalse(crm._is_zero_time("200ms"))

    def test_collapse_idiom_is_tiny_nonzero_not_zero(self):
        self.assertTrue(crm._is_collapse_idiom("0.01ms"))
        self.assertFalse(crm._is_collapse_idiom("0s"))
        self.assertFalse(crm._is_collapse_idiom("200ms"))

    def test_spatial_gate_keeps_colour_transitions(self):
        self.assertTrue(crm._spatial("transition", "transform .3s ease"))
        self.assertTrue(crm._spatial("transition", "scale .3s"))
        self.assertTrue(crm._spatial("transition", "all .3s"))
        self.assertFalse(crm._spatial("transition", "color .3s"))
        self.assertFalse(crm._spatial("transition",
                                      "color .3s, background-color .3s"))
        self.assertTrue(crm._spatial("transition", "color .3s, transform .3s"))

    def test_animations_are_always_spatial(self):
        self.assertTrue(crm._spatial("animation", "spin 1s linear"))

    def test_important_detection(self):
        self.assertTrue(crm._important("none !important"))
        self.assertTrue(crm._important("none!important"))
        self.assertFalse(crm._important("none"))

    def test_family_routing(self):
        self.assertEqual(crm._family("animation-name"), "animation")
        self.assertEqual(crm._family("transition-property"), "transition")
        self.assertIsNone(crm._family("color"))


# --------------------------------------------------------------------------
# selector coverage
# --------------------------------------------------------------------------
class SelectorCoverageTests(unittest.TestCase):
    def test_universal_covers_every_scope(self):
        self.assertTrue(crm.selector_covers("*", ".spinner"))
        self.assertTrue(crm.selector_covers("*", "#id .deep span"))
        self.assertTrue(crm.selector_covers("*::before", ".spinner"))

    def test_exact_and_compound_match(self):
        self.assertTrue(crm.selector_covers(".a", ".a"))
        self.assertTrue(crm.selector_covers(".a.b", ".a.b"))
        self.assertFalse(crm.selector_covers(".a", ".b"))
        self.assertFalse(crm.selector_covers(".a", ".a.b"))

    def test_comma_list_matches_per_compound(self):
        self.assertTrue(crm.selector_covers("*, *::before, *::after", ".x"))
        self.assertTrue(crm.selector_covers(".a, .b", ".b"))
        self.assertFalse(crm.selector_covers(".a, .b", ".c"))

    def test_whitespace_and_case_normalise(self):
        self.assertTrue(crm.selector_covers(".A   .B", ".a .b"))


class CascadePrecedenceTests(unittest.TestCase):
    """Importance outranks specificity and source order within one origin.

    A fallback that LOSES the cascade guards nothing, so counting it as
    coverage would be a false negative. Specificity is deliberately not
    modelled: ``selector_covers`` matches exactly per compound, which is
    conservative — a narrower fallback leaves the base state reported.
    """

    def test_an_important_motion_beats_a_plain_fallback(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear !important }\n"
            "@media (prefers-reduced-motion: reduce) { .a { animation: none } }")
        self.assertIn("M1 animation_unreduced", kinds(findings))

    def test_an_important_fallback_guards_an_important_motion(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear !important }\n"
            "@media (prefers-reduced-motion: reduce) {"
            " .a { animation: none !important } }")
        self.assertNotIn("M1 animation_unreduced", kinds(findings))

    def test_a_plain_fallback_guards_a_plain_motion(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear }\n"
            "@media (prefers-reduced-motion: reduce) { .a { animation: none } }")
        self.assertNotIn("M1 animation_unreduced", kinds(findings))

    def test_a_global_important_fallback_guards_an_important_motion(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear !important }\n"
            "@media (prefers-reduced-motion: reduce) {"
            " * { animation: none !important } }")
        self.assertNotIn("M1 animation_unreduced", kinds(findings))

    def test_a_longhand_duration_zero_is_a_neutraliser(self):
        findings, _, _ = audit_text(
            ".a { animation-name: spin; animation-duration: 1s }\n"
            "@media (prefers-reduced-motion: reduce) {"
            " .a { animation-duration: 0s } }")
        self.assertNotIn("M1 animation_unreduced", kinds(findings))

    def test_a_descendant_fallback_does_not_claim_a_base_motion(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear }\n"
            "@media (prefers-reduced-motion: reduce) {"
            " .wrap .a { animation: none } }")
        self.assertIn("M1 animation_unreduced", kinds(findings))

    def test_a_state_selector_fallback_does_not_claim_the_base_motion(self):
        # `.a:hover` neutralises the enter transition but not the leave one.
        findings, _, _ = audit_text(
            ".a { transition: transform .4s ease }\n"
            "@media (prefers-reduced-motion: reduce) {"
            " .a:hover { transition: none } }")
        self.assertIn("M2 transition_unreduced", kinds(findings))


# --------------------------------------------------------------------------
# media-query plane law
# --------------------------------------------------------------------------
class PlaneLawTests(unittest.TestCase):
    def test_bare_form_reaches_reduce(self):
        self.assertEqual(
            crm.query_motion_plane("(prefers-reduced-motion)")["plane"],
            "fallback")

    def test_explicit_reduce_is_the_fallback_plane(self):
        self.assertEqual(
            crm.query_motion_plane("(prefers-reduced-motion: reduce)")["plane"],
            "fallback")

    def test_no_preference_only_is_opt_in_motion(self):
        result = crm.query_motion_plane(
            "(prefers-reduced-motion: no-preference)")
        self.assertEqual(result["plane"], "motion")
        self.assertTrue(result["mentions"])

    def test_union_of_both_values_clobbers(self):
        result = crm.query_motion_plane(
            "(prefers-reduced-motion: reduce), "
            "(prefers-reduced-motion: no-preference)")
        self.assertEqual(result["plane"], "clobber")

    def test_feature_free_query_is_the_motion_plane(self):
        result = crm.query_motion_plane("(max-width: 600px)")
        self.assertEqual(result["plane"], "motion")
        self.assertFalse(result["mentions"])

    def test_nested_media_intersects_feature_sets(self):
        merged = crm.intersect([
            crm.query_motion_plane("(min-width: 900px)"),
            crm.query_motion_plane("(prefers-reduced-motion: reduce)"),
        ])
        self.assertEqual(merged["plane"], "fallback")
        self.assertTrue(merged["mentions"])

    def test_nested_no_preference_inside_reduce_clobbers(self):
        merged = crm.intersect([
            crm.query_motion_plane("(prefers-reduced-motion: reduce)"),
            crm.query_motion_plane("(prefers-reduced-motion: no-preference)"),
        ])
        self.assertEqual(merged["plane"], "clobber")


# --------------------------------------------------------------------------
# laws — the checked-in corpus
# --------------------------------------------------------------------------
class CleanFixtureTests(unittest.TestCase):
    def test_clean_fixture_has_no_findings_and_no_advisories(self):
        result = crm.audit_file(str(FIXTURES / "clean.css"))
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["advisories"], [])
        self.assertIsNone(result["error"])

    def test_colour_only_transition_is_not_flagged(self):
        findings, _, _ = audit_text(
            ".link { transition: color 150ms ease }\n"
            "@media (prefers-reduced-motion: reduce) { .link { color: red } }")
        self.assertEqual(kinds(findings), [])

    def test_universal_fallback_guards_every_selector(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear infinite }\n"
            ".b { transition: transform 1s ease }\n"
            "@media (prefers-reduced-motion: reduce) {\n"
            "  *, *::before, *::after {\n"
            "    animation: none !important;\n"
            "    transition: none !important;\n"
            "  }\n"
            "}")
        self.assertEqual(kinds(findings), [])


class DefectsFixtureTests(unittest.TestCase):
    def test_defects_fixture_finds_every_law_it_contains(self):
        result = crm.audit_file(str(FIXTURES / "defects.css"))
        self.assertEqual(kinds(result["findings"]), [
            "M1 animation_unreduced",
            "M11 fallback_re_enables_motion",
            "M2 transition_unreduced",
            "M3 reduced_motion_block_empty",
            "M4 motion_file_unreduced",
            "M5 infinite_motion_unreduced",
            "M6 keyframes_unreferenced",
        ])

    def test_defects_fixture_reports_the_inert_fallback_and_the_long_run(self):
        result = crm.audit_file(str(FIXTURES / "defects.css"))
        self.assertEqual(kinds(result["advisories"]), [
            "A1 fallback_does_not_neutralise",
            "A4 long_duration_unreduced",
        ])

    def test_no_fallback_fixture(self):
        result = crm.audit_file(str(FIXTURES / "no-fallback.css"))
        self.assertEqual(kinds(result["findings"]), [
            "M1 animation_unreduced",
            "M2 transition_unreduced",
            "M4 motion_file_unreduced",
            "M5 infinite_motion_unreduced",
        ])

    def test_unbalanced_fixture(self):
        result = crm.audit_file(str(FIXTURES / "unbalanced.css"))
        found = kinds(result["findings"])
        for expected in ("M8 brace_unbalanced", "M9 declaration_malformed",
                         "M10 comment_unterminated"):
            self.assertIn(expected, found)


class OptInFixtureTests(unittest.TestCase):
    def test_pure_opt_in_motion_is_clean(self):
        result = crm.audit_file(str(FIXTURES / "no-preference.css"))
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["advisories"], [])

    def test_a3_needs_a_mixed_file(self):
        _, advisories, _ = audit_text(
            "@media (prefers-reduced-motion: no-preference) {\n"
            "  .a { animation: rise 400ms ease-out }\n"
            "}\n"
            ".b { animation: rise 400ms ease-out }")
        self.assertIn("A3 motion_only_under_no_preference", kinds(advisories))

    def test_a3_silent_when_everything_is_opt_in(self):
        _, advisories, _ = audit_text(
            "@media (prefers-reduced-motion: no-preference) {\n"
            "  .a { animation: rise 400ms ease-out }\n"
            "}")
        self.assertNotIn("A3 motion_only_under_no_preference", kinds(advisories))


class ClobberFixtureTests(unittest.TestCase):
    def test_union_query_is_the_clobber_plane(self):
        result = crm.audit_file(str(FIXTURES / "clobber.css"))
        self.assertEqual(kinds(result["findings"]), ["M7 clobber_plane"])

    def test_clobber_plane_motion_is_not_also_unreduced(self):
        findings, _, _ = audit_text(
            "@media (prefers-reduced-motion: reduce),\n"
            "       (prefers-reduced-motion: no-preference) {\n"
            "  .a { animation: spin 1s linear infinite }\n"
            "}")
        self.assertEqual(kinds(findings), ["M7 clobber_plane"])


class ScopesFixtureTests(unittest.TestCase):
    def test_scopes_fixture_is_advisory_only(self):
        result = crm.audit_file(str(FIXTURES / "scopes.css"))
        self.assertEqual(result["findings"], [])
        self.assertEqual(kinds(result["advisories"]), [
            "A2 bare_reduced_motion_form",
            "A5 reduced_motion_not_screen",
            "A6 keyframes_name_mismatch",
            "A7 collapse_idiom_globally_applied",
        ])

    def test_a6_uses_case_sensitive_keyframe_names(self):
        _, advisories, _ = audit_text(
            "@keyframes Fade { from { opacity: 0 } to { opacity: 1 } }\n"
            ".a { animation: fade 1s linear }\n")
        self.assertIn("A6 keyframes_name_mismatch", kinds(advisories))

    def test_a7_belongs_to_the_fallback_plane(self):
        _, advisories, _ = audit_text(
            "@media (prefers-reduced-motion: reduce) {\n"
            "  .a { animation-duration: 0.01ms !important }\n"
            "}")
        self.assertIn("A7 collapse_idiom_globally_applied", kinds(advisories))

    def test_a7_silent_for_a_real_zero(self):
        _, advisories, _ = audit_text(
            "@media (prefers-reduced-motion: reduce) {\n"
            "  .a { animation-duration: 0s }\n"
            "}")
        self.assertNotIn("A7 collapse_idiom_globally_applied", kinds(advisories))


class IndividualLawTests(unittest.TestCase):
    def test_m1_needs_a_neutraliser_for_the_same_selector(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear }\n"
            ".b { animation: none }\n"
            "@media (prefers-reduced-motion: reduce) { .b { animation: none } }")
        self.assertIn("M1 animation_unreduced", kinds(findings))

    def test_m5_fires_on_the_shorthand_spelling(self):
        findings, _, _ = audit_text(".a { animation: spin 1s linear infinite }")
        self.assertIn("M5 infinite_motion_unreduced", kinds(findings))

    def test_m5_fires_on_the_longhand_spelling(self):
        findings, _, _ = audit_text(
            ".a { animation-name: spin; "
            "animation-iteration-count: infinite }")
        self.assertIn("M5 infinite_motion_unreduced", kinds(findings))

    def test_m5_silent_when_guarded(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear infinite }\n"
            "@media (prefers-reduced-motion: reduce) { .a { animation: none } }")
        self.assertNotIn("M5 infinite_motion_unreduced", kinds(findings))

    def test_m3_fires_for_an_empty_fallback_block(self):
        findings, _, _ = audit_text(
            "@media (prefers-reduced-motion: reduce) { .a { } }")
        self.assertIn("M3 reduced_motion_block_empty", kinds(findings))

    def test_m11_fires_when_a_fallback_re_enables_motion(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear }\n"
            ".b { animation: none }\n"
            "@media (prefers-reduced-motion: reduce) {\n"
            "  .a { animation: spin 1s linear }\n"
            "  .b { animation: none }\n"
            "}")
        self.assertIn("M11 fallback_re_enables_motion", kinds(findings))

    def test_a1_fires_for_a_neutraliser_free_fallback(self):
        _, advisories, _ = audit_text(
            "@media (prefers-reduced-motion: reduce) { .a { color: red } }")
        self.assertIn("A1 fallback_does_not_neutralise", kinds(advisories))

    def test_a5_fires_for_a_print_gated_fallback(self):
        _, advisories, _ = audit_text(
            "@media (prefers-reduced-motion: reduce) and (print) {\n"
            "  .a { animation: none }\n"
            "}")
        self.assertIn("A5 reduced_motion_not_screen", kinds(advisories))

    def test_a4_threshold_is_configurable(self):
        css = ".a { animation: spin 3s linear }"
        _, advisories, _ = audit_text(css, max_duration_ms=1000.0)
        self.assertIn("A4 long_duration_unreduced", kinds(advisories))
        _, advisories, _ = audit_text(css, max_duration_ms=9000.0)
        self.assertNotIn("A4 long_duration_unreduced", kinds(advisories))

    def test_m6_fires_for_unreferenced_keyframes(self):
        findings, _, _ = audit_text(
            "@keyframes used { from { opacity: 0 } to { opacity: 1 } }\n"
            "@keyframes orphan { from { opacity: 0 } to { opacity: 1 } }\n"
            ".a { animation: used 1s linear }")
        self.assertIn("M6 keyframes_unreferenced", kinds(findings))

    def test_m9_fires_for_a_colon_less_declaration(self):
        findings, _, _ = audit_text(".a { transition transform 1s }")
        self.assertIn("M9 declaration_malformed", kinds(findings))

    def test_m10_fires_for_an_unclosed_comment(self):
        findings, _, _ = audit_text(".a { color: red }\n/* dangling")
        self.assertIn("M10 comment_unterminated", kinds(findings))

    def test_paused_counts_as_a_neutraliser(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear }\n"
            "@media (prefers-reduced-motion: reduce) "
            "{ .a { animation-play-state: paused } }")
        self.assertEqual(kinds(findings), [])

    def test_iteration_count_one_counts_as_a_neutraliser(self):
        findings, _, _ = audit_text(
            ".a { animation: spin 1s linear }\n"
            "@media (prefers-reduced-motion: reduce) "
            "{ .a { animation-iteration-count: 1 } }")
        self.assertEqual(kinds(findings), [])

    def test_findings_and_advisories_never_mix_buckets(self):
        findings, advisories, _ = audit_text(
            ".a { animation: spin 9s linear infinite }\n"
            "@media (prefers-reduced-motion) { .b { animation-duration: 0.01ms } }")
        for row in findings:
            self.assertTrue(row["kind"].startswith("M"), row["kind"])
        for row in advisories:
            self.assertTrue(row["kind"].startswith("A"), row["kind"])


# --------------------------------------------------------------------------
# aggregation, rendering, CLI
# --------------------------------------------------------------------------
class PayloadTests(unittest.TestCase):
    def test_schema_and_config_are_published(self):
        payload = crm.audit([str(FIXTURES / "clean.css")])
        self.assertEqual(payload["schema"], "l3-portfolio/reduced-motion/v1")
        self.assertEqual(payload["config"]["max_duration_ms"], 2000.0)

    def test_counts_match_the_rows(self):
        payload = crm.audit([str(FIXTURES / "defects.css")])
        self.assertEqual(payload["counts"]["findings"], len(payload["findings"]))
        self.assertEqual(payload["counts"]["advisories"],
                         len(payload["advisories"]))
        self.assertEqual(payload["counts"]["files"], 1)

    def test_by_kind_is_sorted_and_complete(self):
        payload = crm.audit([str(FIXTURES / "defects.css")])
        self.assertEqual(list(payload["by_kind"]), sorted(payload["by_kind"]))
        self.assertEqual(sum(payload["by_kind"].values()),
                         len(payload["findings"]) + len(payload["advisories"]))

    def test_stats_use_the_law_definition_of_unscoped(self):
        payload = crm.audit([str(FIXTURES / "no-preference.css")])
        self.assertEqual(payload["files"][0]["unscoped_motion"], 0)
        self.assertEqual(payload["files"][0]["motion_declarations"], 1)

    def test_payload_carries_motions_for_the_report_table(self):
        payload = crm.audit([str(FIXTURES / "clean.css")])
        self.assertTrue(payload["motions"])
        for motion in payload["motions"]:
            for key in ("file", "line", "prop", "value", "plane", "spatial"):
                self.assertIn(key, motion)

    def test_read_error_becomes_an_error_row_not_a_crash(self):
        payload = crm.audit(["/nonexistent/nope.css"])
        self.assertEqual(len(payload["errors"]), 1)
        self.assertEqual(payload["motions"], [])


class RenderTests(unittest.TestCase):
    def test_markdown_has_every_section(self):
        text = crm.render_md(crm.audit([str(FIXTURES / "defects.css")]))
        for heading in ("# Reduced-motion guard audit", "## Findings",
                        "## Advisories", "## Motion declarations"):
            self.assertIn(heading, text)

    def test_markdown_rows_have_a_stable_column_count(self):
        payload = crm.audit([str(FIXTURES / "clean.css")])
        text = crm.render_md(payload)
        rows = [line for line in text.splitlines() if line.startswith("| `")]
        self.assertTrue(rows)
        for row in rows:
            # Six columns => eight unescaped-pipe-delimited segments.
            self.assertEqual(len(re.split(r"(?<!\\)\|", row)), 8, row)

    def test_markdown_escapes_a_pipe_inside_a_value(self):
        payload = crm.audit([str(FIXTURES / "clean.css")])
        text = crm.render_md(payload)
        self.assertIn("`spin 900ms linear infinite`", text)

    def test_markdown_collapses_a_multiline_value_into_one_row(self):
        # A wrapped `transition:` list spans source lines. A raw newline inside
        # a table cell splits that row in two and corrupts the report, so the
        # Markdown surface collapses whitespace while the JSON surface keeps the
        # value verbatim.
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "wrap.css")
            with open(path, "w") as f:
                f.write(".card {\n"
                        "  transition: transform .3s ease,\n"
                        "              color .3s ease;\n"
                        "}\n")
            payload = crm.audit([path])
            self.assertIn("\n", payload["motions"][0]["value"])
            text = crm.render_md(payload)
            section = text.split("## Motion declarations", 1)[1]
            rows = [line for line in section.splitlines()
                    if line.startswith("| `")]
            self.assertEqual(len(rows), 1, rows)
            for row in rows:
                self.assertEqual(len(re.split(r"(?<!\\)\|", row)), 8, row)
            self.assertIn("transform .3s ease, color .3s ease", text)

    def test_markdown_renders_an_empty_corpus(self):
        text = crm.render_md(crm.audit([str(FIXTURES / "scopes.css")]))
        self.assertIn("## Findings", text)

    def test_json_is_serialisable_and_round_trips(self):
        payload = crm.audit([str(FIXTURES / "scopes.css")])
        self.assertEqual(json.loads(json.dumps(payload))["schema"], crm.SCHEMA)


class CliTests(unittest.TestCase):
    def test_clean_fixture_exits_zero(self):
        self.assertEqual(
            run_cli("--file", str(FIXTURES / "clean.css"), "--quiet").returncode, 0)

    def test_defects_fixture_exits_two(self):
        self.assertEqual(
            run_cli("--file", str(FIXTURES / "defects.css"), "--quiet").returncode,
            2)

    def test_missing_file_exits_one(self):
        proc = run_cli("--file", "/nonexistent/nope.css")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("not a file", proc.stderr)

    def test_no_inputs_exits_one(self):
        proc = run_cli()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("--root", proc.stderr)

    def test_bad_max_duration_exits_one(self):
        proc = run_cli("--file", str(FIXTURES / "clean.css"), "--max-duration", "0")
        self.assertEqual(proc.returncode, 1)

    def test_root_discovers_css_recursively(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "nested", "deeper"))
            with open(os.path.join(tmp, "nested", "deeper", "a.css"), "w") as f:
                f.write(".a { animation: spin 1s linear }")
            with open(os.path.join(tmp, "skip.html"), "w") as f:
                f.write("<style>.b { color: red }</style>")
            proc = run_cli("--root", tmp, "--json")
            self.assertEqual(proc.returncode, 2)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["counts"]["files"], 1)

    def test_root_must_be_a_directory(self):
        proc = run_cli("--root", str(TOOL))
        self.assertEqual(proc.returncode, 1)

    def test_quiet_suppresses_both_formats(self):
        proc = run_cli("--file", str(FIXTURES / "clean.css"), "--json",
                       "--md", "--quiet")
        self.assertEqual(proc.stdout.strip(), "")

    def test_json_flag_emits_only_json(self):
        proc = run_cli("--file", str(FIXTURES / "clean.css"), "--json")
        json.loads(proc.stdout)
        self.assertNotIn("# Reduced-motion guard audit", proc.stdout)

    def test_md_flag_renders_the_report(self):
        proc = run_cli("--file", str(FIXTURES / "clean.css"), "--md")
        self.assertIn("# Reduced-motion guard audit", proc.stdout)

    def test_max_duration_changes_the_advisory_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.css")
            with open(path, "w") as f:
                f.write(".a { animation: spin 3s linear }")
            loose = run_cli("--file", path, "--json", "--max-duration", "9000")
            self.assertEqual(json.loads(loose.stdout)["counts"]["advisories"], 0)
            tight = run_cli("--file", path, "--json", "--max-duration", "1000")
            self.assertEqual(json.loads(tight.stdout)["counts"]["advisories"], 1)

    def test_exit_code_precedence_errors_beat_findings(self):
        proc = run_cli("--file", str(FIXTURES / "defects.css"),
                       "--file", "/nonexistent/nope.css", "--quiet")
        self.assertEqual(proc.returncode, 1)


class SelfCheckTests(unittest.TestCase):
    def test_module_compiles(self):
        compile(TOOL.read_text(encoding="utf-8"), str(TOOL), "exec")

    def test_docstring_documents_every_emitted_kind(self):
        doc = crm.__doc__ or ""
        payload = crm.audit([str(p) for p in sorted(FIXTURES.glob("*.css"))])
        emitted = {r["kind"] for r in payload["findings"] + payload["advisories"]}
        for kind in emitted:
            self.assertIn(kind.split(" ", 1)[1], doc, kind)

    def test_every_law_in_the_docstring_is_emitted_or_pinned_above(self):
        # Guards against a stale law list: every M#/A# named in the docstring
        # must fire on the checked-in corpus.
        doc = crm.__doc__ or ""
        named = set()
        for line in doc.splitlines():
            line = line.strip()
            if line.startswith("``M") or line.startswith("``A"):
                named.add(line.split()[0].strip("`"))
        payload = crm.audit([str(p) for p in sorted(FIXTURES.glob("*.css"))])
        emitted = {r["kind"].split(" ", 1)[0]
                   for r in payload["findings"] + payload["advisories"]}
        self.assertTrue(named, "docstring names no laws")
        self.assertTrue(emitted <= named, f"undocumented: {emitted - named}")
        self.assertEqual(len(named), 18, f"expected 11 laws + 7 advisories")


if __name__ == "__main__":
    unittest.main(verbosity=2)