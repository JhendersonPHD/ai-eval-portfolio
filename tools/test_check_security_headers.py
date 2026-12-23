#!/usr/bin/env python3
"""Unit tests for tools/check_security_headers.py (stdlib, tmp fixtures only).

Every site here is synthetic. No test reads a real host, a real response, or
any path outside a temporary directory.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import check_security_headers as m  # noqa: E402

CSP_OK = "default-src 'self'; script-src 'self'; frame-ancestors 'none'"
HSTS_OK = "max-age=31536000; includeSubDomains"
REST_OK = {"Referrer-Policy": "no-referrer",
           "X-Content-Type-Options": "nosniff"}


def headers(csp=CSP_OK, hsts=HSTS_OK, **extra):
    out = dict(REST_OK)
    if csp is not None:
        out["Content-Security-Policy"] = csp
    if hsts is not None:
        out["Strict-Transport-Security"] = hsts
    out.update(extra)
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def site(self, hdrs, **kw):
        return m.audit_site({"name": "t", "headers": hdrs}, **kw)

    def kinds(self, result, bucket="findings"):
        return sorted(i["kind"] for i in result[bucket])

    def one(self, result, kind, bucket="findings"):
        rows = [i for i in result[bucket] if i["kind"] == kind]
        self.assertEqual(len(rows), 1, f"expected exactly one {kind}")
        return rows[0]

    def write(self, doc, name="c.json"):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        return path


class TestCleanBaseline(Base):
    def test_clean_site_has_no_output(self):
        r = self.site(headers())
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["advisories"], [])

    def test_header_names_are_case_insensitive(self):
        r = self.site({"content-security-policy": CSP_OK,
                       "strict-transport-security": HSTS_OK,
                       "referrer-policy": "no-referrer",
                       "x-content-type-options": "nosniff"})
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["advisories"], [])

    def test_mixed_case_header_names(self):
        r = self.site({"Content-SECURITY-Policy": CSP_OK,
                       "Strict-Transport-SECURITY": HSTS_OK,
                       "Referrer-Policy": "no-referrer",
                       "X-Content-Type-OPTIONS": "nosniff"})
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["advisories"], [])

    def test_directive_names_are_case_insensitive(self):
        r = self.site(headers(csp="DEFAULT-SRC 'self'; Script-Src 'self'; "
                                  "FRAME-ANCESTORS 'none'"))
        self.assertEqual(r["findings"], [])

    def test_nosniff_value_is_case_insensitive(self):
        r = self.site(headers(**{"X-Content-Type-Options": "NoSniff"}))
        self.assertNotIn("nosniff_missing", self.kinds(r, "advisories"))


class TestParsePolicy(Base):
    def test_basic_split(self):
        p = m.parse_policy("default-src 'self'; script-src 'self' https:")
        self.assertEqual(p["directives"]["default-src"], ["'self'"])
        self.assertEqual(p["directives"]["script-src"],
                         ["'self'", "https:"])

    def test_trailing_semicolon_is_not_a_directive(self):
        p = m.parse_policy("default-src 'self';")
        self.assertEqual(list(p["directives"]), ["default-src"])
        self.assertEqual(p["malformed"], [])

    def test_empty_value_yields_no_directives(self):
        self.assertEqual(m.parse_policy("")["directives"], {})

    def test_duplicate_records_only_the_first_occurrence(self):
        p = m.parse_policy("default-src 'self'; default-src 'none'")
        self.assertEqual(p["directives"]["default-src"], ["'self'"])
        self.assertEqual(p["duplicates"], ["default-src"])

    def test_underscore_name_is_malformed(self):
        p = m.parse_policy("script_src 'self'")
        self.assertEqual(p["malformed"], ["script_src 'self'"])
        self.assertEqual(p["directives"], {})

    def test_leading_dash_name_is_grammar_valid(self):
        # CSP3: directive-name = 1*( ALPHA / DIGIT / "-" ), so a leading dash
        # is in-grammar even though no real directive uses one.
        p = m.parse_policy("-src 'self'")
        self.assertEqual(p["malformed"], [])
        self.assertIn("-src", p["directives"])

    def test_dot_in_name_is_malformed(self):
        self.assertEqual(len(m.parse_policy("script.src 'self'")
                             ["malformed"]), 1)

    def test_digits_and_dashes_are_valid_name_characters(self):
        p = m.parse_policy("script-src-elem 'self'")
        self.assertIn("script-src-elem", p["directives"])
        self.assertEqual(p["malformed"], [])


class TestParseHsts(Base):
    def test_max_age_extracted(self):
        self.assertEqual(m.parse_hsts(HSTS_OK)["directives"]["max-age"],
                         "31536000")

    def test_flag_directive_has_empty_value(self):
        self.assertEqual(m.parse_hsts(HSTS_OK)["directives"]
                         ["includesubdomains"], "")

    def test_quoted_max_age_kept_raw(self):
        self.assertEqual(m.parse_hsts('max-age="10"')["directives"]["max-age"],
                         '"10"')

    def test_empty_value(self):
        self.assertEqual(m.parse_hsts("")["directives"], {})


class TestCspPresence(Base):
    def test_csp_missing(self):
        r = self.site(headers(csp=None))
        self.assertIn("csp_missing", self.kinds(r))

    def test_report_only_is_not_enforcement(self):
        r = self.site(headers(csp=None,
                              **{"Content-Security-Policy-Report-Only": CSP_OK}))
        self.assertIn("csp_report_only", self.kinds(r))

    def test_enforcing_plus_report_only_is_not_a_finding(self):
        r = self.site(headers(**{"Content-Security-Policy-Report-Only":
                                 "default-src 'none'"}))
        self.assertEqual(r["findings"], [])

    def test_report_only_duplicates_are_still_reported(self):
        r = self.site(headers(
            csp=None,
            **{"Content-Security-Policy-Report-Only":
               "default-src 'self'; default-src 'none'"}))
        self.assertIn("csp_directive_duplicate", self.kinds(r))

    def test_report_only_frame_ancestors_is_not_enforced(self):
        # With no enforcing policy there is nothing to read frame-ancestors
        # from, so C2 alone reports it; the checker must not double-report a
        # directive the browser never applies.
        r = self.site(headers(
            csp=None,
            **{"Content-Security-Policy-Report-Only":
               "default-src 'self'; frame-ancestors 'none'"}))
        self.assertEqual(self.kinds(r), ["csp_report_only"])
        self.assertEqual(r["advisories"], [])


class TestScriptSrc(Base):
    def test_neither_script_nor_default_src(self):
        r = self.site(headers(csp="frame-ancestors 'none'"))
        self.assertIn("script_src_unrestricted", self.kinds(r))

    def test_script_src_overrides_default_src(self):
        r = self.site(headers(csp="default-src 'none'; "
                                  "script-src 'self' 'unsafe-inline'; "
                                  "frame-ancestors 'none'"))
        self.assertIn("script_src_unsafe_inline", self.kinds(r))

    def test_default_src_governs_when_script_src_absent(self):
        r = self.site(headers(csp="default-src 'unsafe-inline'; "
                                  "frame-ancestors 'none'"))
        self.assertIn("script_src_unsafe_inline", self.kinds(r))

    def test_unsafe_inline_is_a_finding(self):
        r = self.site(headers(csp="default-src 'self'; "
                                  "script-src 'self' 'unsafe-inline'; "
                                  "frame-ancestors 'none'"))
        row = self.one(r, "script_src_unsafe_inline")
        self.assertEqual(row["directive"], "script-src")

    def test_nonce_neutralises_unsafe_inline(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self' "
                                  "'unsafe-inline' 'nonce-r4nd0m'; "
                                  "frame-ancestors 'none'"))
        self.assertEqual(r["findings"], [])
        self.assertIn("unsafe_inline_ignored", self.kinds(r, "advisories"))

    def test_hash_neutralises_unsafe_inline(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self' "
                                  "'unsafe-inline' "
                                  "'sha256-abc123=='; "
                                  "frame-ancestors 'none'"))
        self.assertEqual(r["findings"], [])
        self.assertIn("unsafe_inline_ignored", self.kinds(r, "advisories"))

    def test_strict_dynamic_neutralises_unsafe_inline(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self' "
                                  "'unsafe-inline' 'strict-dynamic'; "
                                  "frame-ancestors 'none'"))
        self.assertEqual(r["findings"], [])
        self.assertIn("unsafe_inline_ignored", self.kinds(r, "advisories"))

    def test_unsafe_hashes_does_not_neutralise(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self' "
                                  "'unsafe-inline' 'unsafe-hashes'; "
                                  "frame-ancestors 'none'"))
        self.assertIn("script_src_unsafe_inline", self.kinds(r))

    def test_uppercase_nonce_is_matched(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self' "
                                  "'unsafe-inline' 'NONCE-abc'; "
                                  "frame-ancestors 'none'"))
        self.assertEqual(r["findings"], [])

    def test_wildcard_source(self):
        r = self.site(headers(csp="default-src 'self'; script-src *; "
                                  "frame-ancestors 'none'"))
        self.assertIn("script_src_wildcard", self.kinds(r))

    def test_scheme_source(self):
        r = self.site(headers(csp="default-src 'self'; script-src https:; "
                                  "frame-ancestors 'none'"))
        self.assertIn("script_src_wildcard", self.kinds(r))

    def test_host_source_is_not_a_wildcard(self):
        r = self.site(headers(csp="default-src 'self'; "
                                  "script-src 'self' https://cdn.example.test; "
                                  "frame-ancestors 'none'"))
        self.assertEqual(r["findings"], [])

    def test_data_uri_scheme_is_a_wildcard(self):
        r = self.site(headers(csp="default-src 'self'; script-src data:; "
                                  "frame-ancestors 'none'"))
        self.assertIn("script_src_wildcard", self.kinds(r))

    def test_unsafe_eval_is_advisory_only(self):
        r = self.site(headers(csp="default-src 'self'; "
                                  "script-src 'self' 'unsafe-eval'; "
                                  "frame-ancestors 'none'"))
        self.assertEqual(r["findings"], [])
        self.assertIn("unsafe_eval_present", self.kinds(r, "advisories"))

    def test_style_src_unsafe_inline_is_not_a_script_finding(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self'; "
                                  "style-src 'self' 'unsafe-inline'; "
                                  "frame-ancestors 'none'"))
        self.assertEqual(r["findings"], [])

    def test_img_src_wildcard_is_not_a_script_finding(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self'; "
                                  "img-src *; frame-ancestors 'none'"))
        self.assertEqual(r["findings"], [])


class TestFrameAncestors(Base):
    def test_missing_frame_ancestors(self):
        r = self.site(headers(csp="default-src 'none'; script-src 'self'"))
        self.assertIn("frame_ancestors_missing", self.kinds(r))

    def test_default_src_none_does_not_imply_frame_protection(self):
        r = self.site(headers(csp="default-src 'none'; script-src 'self'"))
        row = self.one(r, "frame_ancestors_missing")
        self.assertEqual(row["directive"], "frame-ancestors")

    def test_frame_ancestors_none_is_clean(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self'; "
                                  "frame-ancestors 'none'"))
        self.assertEqual(r["findings"], [])

    def test_frame_ancestors_self_is_clean(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self'; "
                                  "frame-ancestors 'self'"))
        self.assertEqual(r["findings"], [])

    def test_frame_ancestors_wildcard(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self'; "
                                  "frame-ancestors *"))
        self.assertIn("frame_ancestors_wildcard", self.kinds(r))

    def test_frame_ancestors_scheme_source(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self'; "
                                  "frame-ancestors https:"))
        self.assertIn("frame_ancestors_wildcard", self.kinds(r))

    def test_frame_ancestors_host_is_clean(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self'; "
                                  "frame-ancestors https://parent.example.test"))
        self.assertEqual(r["findings"], [])

    def test_x_frame_options_alone_does_not_satisfy_the_law(self):
        r = self.site(headers(csp="default-src 'self'; script-src 'self'",
                              **{"X-Frame-Options": "DENY"}))
        self.assertIn("frame_ancestors_missing", self.kinds(r))

    def test_x_frame_options_redundant_when_ancestors_present(self):
        r = self.site(headers(**{"X-Frame-Options": "DENY"}))
        self.assertEqual(r["findings"], [])
        self.assertIn("x_frame_options_redundant", self.kinds(r, "advisories"))

    def test_x_frame_options_not_redundant_without_enforcing_csp(self):
        r = self.site(headers(csp=None, **{"X-Frame-Options": "DENY"}))
        self.assertNotIn("x_frame_options_redundant",
                         self.kinds(r, "advisories"))


class TestDefaultSrc(Base):
    def test_missing_default_src(self):
        r = self.site(headers(csp="script-src 'self'; frame-ancestors 'none'"))
        self.assertIn("default_src_missing", self.kinds(r))

    def test_present_default_src_is_clean(self):
        self.assertEqual(self.site(headers())["findings"], [])


class TestCspStructure(Base):
    def test_duplicate_directive_is_a_finding(self):
        r = self.site(headers(csp="default-src 'self'; default-src 'none'; "
                                  "script-src 'self'; frame-ancestors 'none'"))
        self.assertIn("csp_directive_duplicate", self.kinds(r))

    def test_duplicate_detail_names_the_directive(self):
        r = self.site(headers(csp="default-src 'self'; default-src 'none'; "
                                  "script-src 'self'; frame-ancestors 'none'"))
        self.assertEqual(self.one(r, "csp_directive_duplicate")["directive"],
                         "default-src")

    def test_malformed_directive_is_a_finding(self):
        r = self.site(headers(csp="default-src 'self'; script_src 'self'; "
                                  "frame-ancestors 'none'"))
        self.assertIn("csp_directive_malformed", self.kinds(r))

    def test_first_occurrence_is_the_effective_one(self):
        r = self.site(headers(csp="default-src 'self'; default-src 'none'; "
                                  "script-src 'self'; frame-ancestors 'none'"))
        self.assertNotIn("script_src_unrestricted", self.kinds(r))


class TestHsts(Base):
    def test_missing(self):
        self.assertIn("hsts_missing", self.kinds(self.site(headers(hsts=None))))

    def test_missing_max_age(self):
        r = self.site(headers(hsts="includeSubDomains"))
        self.assertIn("hsts_max_age_missing", self.kinds(r))

    def test_non_integer_max_age(self):
        r = self.site(headers(hsts="max-age=forever"))
        self.assertIn("hsts_max_age_invalid", self.kinds(r))

    def test_quoted_max_age_is_invalid(self):
        r = self.site(headers(hsts='max-age="31536000"'))
        self.assertIn("hsts_max_age_invalid", self.kinds(r))

    def test_negative_max_age_is_invalid(self):
        r = self.site(headers(hsts="max-age=-1"))
        self.assertIn("hsts_max_age_invalid", self.kinds(r))

    def test_zero_disables_hsts(self):
        r = self.site(headers(hsts="max-age=0"))
        self.assertIn("hsts_max_age_zero", self.kinds(r))

    def test_below_floor(self):
        r = self.site(headers(hsts="max-age=86400; includeSubDomains"))
        self.assertIn("hsts_max_age_too_low", self.kinds(r))

    def test_exactly_one_year_is_clean(self):
        r = self.site(headers(hsts="max-age=31536000; includeSubDomains"))
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["advisories"], [])

    def test_floor_is_configurable(self):
        r = self.site(headers(hsts="max-age=86400; includeSubDomains"),
                      min_hsts_age=3600)
        self.assertNotIn("hsts_max_age_too_low", self.kinds(r))

    def test_above_ceiling_is_advisory(self):
        r = self.site(headers(hsts="max-age=999999999; includeSubDomains"))
        self.assertEqual(r["findings"], [])
        self.assertIn("hsts_max_age_very_long", self.kinds(r, "advisories"))

    def test_ceiling_is_configurable(self):
        r = self.site(headers(hsts="max-age=31536000; includeSubDomains"),
                      max_hsts_age=1000)
        self.assertIn("hsts_max_age_very_long", self.kinds(r, "advisories"))

    def test_preload_without_include_subdomains(self):
        r = self.site(headers(hsts="max-age=31536000; preload"))
        self.assertIn("hsts_preload_incomplete", self.kinds(r))

    def test_preload_with_include_subdomains_is_clean(self):
        r = self.site(headers(
            hsts="max-age=31536000; includeSubDomains; preload"))
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["advisories"], [])

    def test_include_subdomains_case_insensitive(self):
        r = self.site(headers(hsts="max-age=31536000; INCLUDESUBDOMAINS"))
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["advisories"], [])

    def test_missing_include_subdomains_is_advisory(self):
        r = self.site(headers(hsts="max-age=31536000"))
        self.assertEqual(r["findings"], [])
        self.assertIn("hsts_no_include_subdomains", self.kinds(r, "advisories"))

    def test_preload_finding_fires_even_when_max_age_invalid(self):
        r = self.site(headers(hsts="max-age=nope; preload"))
        self.assertIn("hsts_preload_incomplete", self.kinds(r))


class TestOtherHeaders(Base):
    def test_referrer_policy_missing(self):
        r = self.site({"Content-Security-Policy": CSP_OK,
                       "Strict-Transport-Security": HSTS_OK,
                       "X-Content-Type-Options": "nosniff"})
        self.assertIn("referrer_policy_missing", self.kinds(r, "advisories"))

    def test_nosniff_missing(self):
        r = self.site({"Content-Security-Policy": CSP_OK,
                       "Strict-Transport-Security": HSTS_OK,
                       "Referrer-Policy": "no-referrer"})
        self.assertIn("nosniff_missing", self.kinds(r, "advisories"))

    def test_wrong_nosniff_value(self):
        r = self.site(headers(**{"X-Content-Type-Options": "sniff"}))
        self.assertIn("nosniff_missing", self.kinds(r, "advisories"))

    def test_empty_headers_object(self):
        r = self.site({})
        self.assertIn("csp_missing", self.kinds(r))
        self.assertIn("hsts_missing", self.kinds(r))

    def test_null_header_value_is_treated_as_absent(self):
        r = self.site({"Content-Security-Policy": None,
                       "Strict-Transport-Security": HSTS_OK, **REST_OK})
        self.assertEqual(self.kinds(r), ["csp_missing"])

    def test_blank_header_value_is_treated_as_absent(self):
        r = self.site({"Content-Security-Policy": "   ",
                       "Strict-Transport-Security": HSTS_OK, **REST_OK})
        self.assertEqual(self.kinds(r), ["csp_missing"])

    def test_blank_hsts_value_is_treated_as_absent(self):
        r = self.site({"Content-Security-Policy": CSP_OK,
                       "Strict-Transport-Security": "", **REST_OK})
        self.assertEqual(self.kinds(r), ["hsts_missing"])

    def test_repeated_header_name_keeps_first(self):
        r = m.audit_site({"name": "t", "headers": {
            "Content-Security-Policy": CSP_OK,
            "content-security-policy": "default-src 'none'",
            "Strict-Transport-Security": HSTS_OK, **REST_OK}})
        self.assertEqual(r["findings"], [])


class TestAdvisoriesNeverFail(Base):
    def test_advisory_only_site_exits_zero(self):
        path = self.write({"sites": [{"name": "t", "headers": headers(
            csp="default-src 'self'; script-src 'self' 'unsafe-eval'; "
                "frame-ancestors 'none'")}]})
        self.assertEqual(m.main(["--config", path, "--quiet"]), 0)

    def test_findings_exit_two(self):
        path = self.write({"sites": [{"name": "t",
                                      "headers": headers(csp=None)}]})
        self.assertEqual(m.main(["--config", path, "--quiet"]), 2)

    def test_clean_exits_zero(self):
        path = self.write({"sites": [{"name": "t", "headers": headers()}]})
        self.assertEqual(m.main(["--config", path, "--quiet"]), 0)


class TestDocumentLoading(Base):
    def test_no_target_exit_one(self):
        self.assertEqual(m.main(["--quiet"]), 1)

    def test_missing_config_exit_one(self):
        self.assertEqual(m.main(["--config", os.path.join(self.dir, "no.json"),
                                 "--quiet"]), 1)

    def test_missing_root_exit_one(self):
        self.assertEqual(m.main(["--root", self.dir + "-nope", "--quiet"]), 1)

    def test_malformed_json_is_a_parse_error(self):
        path = os.path.join(self.dir, "bad.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        payload = m.audit([path])
        self.assertEqual(payload["counts"]["errors"], 1)
        self.assertEqual(m.main(["--config", path, "--quiet"]), 1)

    def test_missing_sites_key_is_a_parse_error_when_explicit(self):
        path = self.write({"schema": "x"})
        self.assertEqual(m.audit([path])["counts"]["errors"], 1)

    def test_missing_sites_key_is_skipped_in_a_scan(self):
        path = self.write({"schema": "x"})
        payload = m.audit([path], scan=True)
        self.assertEqual(payload["counts"]["errors"], 0)
        self.assertEqual(payload["counts"]["sites"], 0)

    def test_site_without_headers_is_a_parse_error(self):
        path = self.write({"sites": [{"name": "t"}]})
        self.assertEqual(m.audit([path])["counts"]["errors"], 1)

    def test_empty_sites_list_is_a_parse_error(self):
        path = self.write({"sites": []})
        self.assertEqual(m.audit([path])["counts"]["errors"], 1)

    def test_single_site_object_is_accepted(self):
        path = self.write({"sites": {"name": "t", "headers": headers()}})
        payload = m.audit([path])
        self.assertEqual(payload["counts"]["sites"], 1)
        self.assertEqual(payload["counts"]["findings"], 0)

    def test_multiple_sites_are_all_audited(self):
        path = self.write({"sites": [
            {"name": "a", "headers": headers()},
            {"name": "b", "headers": headers(csp=None)}]})
        payload = m.audit([path])
        self.assertEqual(payload["counts"]["sites"], 2)
        self.assertEqual(payload["counts"]["findings"], 1)
        self.assertEqual(payload["findings"][0]["site"], "b")

    def test_unnamed_site_falls_back_to_url(self):
        path = self.write({"sites": [{"url": "https://x.test/",
                                      "headers": headers()}]})
        self.assertEqual(m.audit([path])["sites"][0]["name"], "https://x.test/")

    def test_site_name_defaults_when_absent(self):
        r = m.audit_site({"headers": headers()})
        self.assertEqual(r["name"], "<unnamed>")


class TestPayloadAndRender(Base):
    def test_payload_shape(self):
        path = self.write({"sites": [{"name": "t",
                                      "headers": headers(csp=None)}]})
        payload = m.audit([path])
        self.assertEqual(payload["schema"], m.SCHEMA)
        self.assertEqual(payload["counts"]["sites"], 1)
        self.assertIn("csp_missing", payload["by_kind"])

    def test_findings_are_sorted(self):
        path = self.write({"sites": [{"name": "t",
                                      "headers": headers(csp=None, hsts=None)}]})
        payload = m.audit([path])
        rows = [(f["kind"], f["header"], f["directive"], f["detail"])
                for f in payload["findings"]]
        self.assertEqual(rows, sorted(rows))

    def test_deterministic(self):
        path = self.write({"sites": [{"name": "t",
                                      "headers": headers(csp=None, hsts=None)}]})
        self.assertEqual(m.audit([path]), m.audit([path]))

    def test_md_has_both_sections(self):
        path = self.write({"sites": [{"name": "t", "headers": headers()}]})
        md = m.render_md(m.audit([path]))
        self.assertIn("## Findings", md)
        self.assertIn("## Advisories", md)
        self.assertEqual(md.count("_none_"), 2)

    def test_md_lists_a_finding(self):
        path = self.write({"sites": [{"name": "t",
                                      "headers": headers(csp=None)}]})
        md = m.render_md(m.audit([path]))
        self.assertIn("csp_missing", md)
        self.assertEqual(md.count("_none_"), 1)

    def test_json_flag_emits_valid_json(self):
        path = self.write({"sites": [{"name": "t", "headers": headers()}]})
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = m.main(["--config", path, "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(buf.getvalue())["schema"], m.SCHEMA)


class TestSyntheticFixtures(Base):
    """Pins the checked-in synthetic fixtures."""

    FIXTURES = os.path.join(os.path.dirname(__file__), "..", "fixtures",
                            "security-headers")

    def path(self, name):
        return os.path.join(self.FIXTURES, name)

    def test_clean_fixture_is_silent(self):
        payload = m.audit([self.path("clean.json")])
        self.assertEqual(payload["findings"], [])
        self.assertEqual(payload["advisories"], [])
        self.assertEqual(payload["counts"]["sites"], 2)

    def test_clean_fixture_exits_zero(self):
        self.assertEqual(m.main(["--config", self.path("clean.json"),
                                 "--quiet"]), 0)

    def test_defects_fixture_exits_two(self):
        self.assertEqual(m.main(["--config", self.path("defects.json"),
                                 "--quiet"]), 2)

    def test_defects_fixture_law_coverage(self):
        payload = m.audit([self.path("defects.json")])
        self.assertEqual(sorted({f["kind"] for f in payload["findings"]}), [
            "csp_directive_duplicate", "csp_directive_malformed",
            "csp_missing", "csp_report_only", "frame_ancestors_missing",
            "frame_ancestors_wildcard", "hsts_max_age_invalid",
            "hsts_max_age_missing", "hsts_max_age_too_low",
            "hsts_max_age_zero", "hsts_missing", "hsts_preload_incomplete",
            "script_src_unsafe_inline", "script_src_wildcard",
        ])
        self.assertEqual(sorted({a["kind"] for a in payload["advisories"]}), [
            "hsts_max_age_very_long", "hsts_no_include_subdomains",
            "nosniff_missing", "unsafe_eval_present",
            "unsafe_inline_ignored", "x_frame_options_redundant",
        ])

    def test_defects_fixture_every_site_is_flagged(self):
        payload = m.audit([self.path("defects.json")])
        flagged = {s["name"] for s in payload["sites"]
                   if s["findings"] or s["advisories"]}
        self.assertEqual(len(flagged), payload["counts"]["sites"])

    def test_root_scan_ignores_the_manifest(self):
        payload = m.audit([self.path("clean.json"), self.path("defects.json"),
                           self.path("manifest.json")], scan=True)
        self.assertEqual(payload["counts"]["errors"], 0)
        self.assertEqual(payload["counts"]["sites"], 10)


if __name__ == "__main__":
    unittest.main()
