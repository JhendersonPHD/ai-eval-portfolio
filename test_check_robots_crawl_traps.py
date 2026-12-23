#!/usr/bin/env python3
"""test_check_robots_crawl_traps.py — pins for tools/check_robots_crawl_traps.py.

Loaded by path with importlib, like ``test_estimate_reading_time.py`` and
``test_md_citation_links.py``, so the suite runs with no installed package and
no conftest on ``sys.path``.

Every pin is a law a crawler actually obeys (RFC 9309 / Google's published
interpretation), not a restatement of the implementation. Fixtures are
``tmp_path`` strings only — no live site tree, no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_robots_crawl_traps.py"
EXAMPLES = HERE / "tools" / "robots_crawl_trap_examples"


def _load():
    spec = importlib.util.spec_from_file_location("rct", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RCT = _load()

CLEAN = "User-agent: *\nDisallow: /private/\nSitemap: https://example.com/sitemap.xml\n"


def _audit(text, name="robots.txt"):
    return RCT.analyze_files({name: text})


def _doc(report, name="robots.txt"):
    return [d for d in report["documents"] if d["name"] == name][0]


def _laws(report):
    return sorted({f["law"] for f in report["findings"]})


def _adv(report):
    return sorted({a["advisory"] for a in report["advisories"]})


def _kinds(report):
    return sorted({f["kind"] for f in report["findings"]})


# ------------------------------------------------------------------ contract

def test_schema_and_exit_constants_are_stable():
    assert RCT.SCHEMA == "l3-portfolio/robots-crawl-traps/v1"
    assert (RCT.EXIT_CLEAN, RCT.EXIT_USAGE, RCT.EXIT_FINDINGS) == (0, 1, 2)


def test_every_declared_law_and_advisory_is_reachable():
    # A law no fixture can trigger is dead weight; this pins the vocabulary.
    for law in ("T1", "T2", "T3", "T4", "T5", "T6", "T7"):
        assert law in RCT.__doc__
    for advisory in ("A1", "A2", "A3", "A4", "A5"):
        assert advisory in RCT.__doc__


def test_a_clean_file_reports_nothing():
    report = _audit(CLEAN)
    assert report["findings"] == []
    assert report["advisories"] == []
    assert report["exit_code"] == RCT.EXIT_CLEAN


# ------------------------------------------------------------------- parsing

def test_comments_and_blank_lines_are_ignored():
    text = "# policy note\n\nUser-agent: *  # the wildcard\nDisallow: /x/\n" \
           "Sitemap: https://example.com/sitemap.xml\n"
    report = _audit(text)
    assert report["findings"] == []
    assert _doc(report)["groups"] == 1


def test_a_whole_line_comment_cannot_hide_a_disallow():
    # "# Disallow: /" is a comment, not a rule: T1 must NOT fire.
    report = _audit("# Disallow: /\n" + CLEAN)
    assert "T1" not in _laws(report)


def test_field_names_are_case_insensitive():
    report = _audit("USER-AGENT: *\nDISALLOW: /x/\n"
                    "SITEMAP: https://example.com/sitemap.xml\n")
    assert report["findings"] == []
    assert _doc(report)["rules"] == 1


def test_consecutive_user_agents_share_one_group():
    report = _audit("User-agent: a\nUser-agent: b\nDisallow: /x/\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    doc = _doc(report)
    assert doc["groups"] == 1
    assert doc["user_agents"] == ["a", "b"]


def test_a_rule_starts_a_new_group():
    report = _audit("User-agent: a\nDisallow: /x/\nUser-agent: b\nDisallow: /y/\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert _doc(report)["groups"] == 2


def test_sitemap_is_global_not_group_scoped():
    # A Sitemap: line written inside a group still applies to every crawler.
    report = _audit("User-agent: *\nDisallow: /x/\n"
                    "Sitemap: https://example.com/sitemap.xml\n"
                    "User-agent: badbot\nDisallow: /\n")
    assert _doc(report)["sitemaps"] == ["https://example.com/sitemap.xml"]


# ----------------------------------------------------------------- T1 trap

def test_site_wide_disallow_is_a_law():
    report = _audit("User-agent: *\nDisallow: /\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T1" in _laws(report)
    assert "site_wide_disallow" in _kinds(report)
    assert _doc(report)["site_wide_disallow"] is True
    assert report["exit_code"] == RCT.EXIT_FINDINGS


def test_wildcard_splat_disallow_is_also_site_wide():
    report = _audit("User-agent: *\nDisallow: /*\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T1" in _laws(report)


def test_named_agent_blocking_itself_is_not_a_trap():
    # Blocking a named scraper is the whole point of the format.
    report = _audit("User-agent: *\nDisallow: /private/\n"
                    "User-agent: badbot\nDisallow: /\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T1" not in _laws(report)
    assert _doc(report)["site_wide_disallow"] is False


def test_a_narrow_disallow_is_not_a_trap():
    report = _audit(CLEAN)
    assert "T1" not in _laws(report)


def test_site_wide_disallow_in_one_of_two_star_groups_still_fires():
    report = _audit("User-agent: *\nDisallow: /a/\n"
                    "User-agent: *\nDisallow: /\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T1" in _laws(report)


# ----------------------------------------------------------------- T2 trap

def test_sitemap_blocked_by_its_own_disallow_is_a_law():
    report = _audit("User-agent: *\nDisallow: /sitemap.xml\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T2" in _laws(report)
    assert "sitemap_blocked" in _kinds(report)


def test_sitemap_blocked_by_a_directory_disallow_is_a_law():
    report = _audit("User-agent: *\nDisallow: /sitemaps/\n"
                    "Sitemap: https://example.com/sitemaps/sitemap.xml\n")
    assert "T2" in _laws(report)


def test_a_longer_allow_overrides_the_blocking_disallow():
    # Most-specific-rule-wins: /sitemaps/ blocked, /sitemaps/sitemap.xml allowed.
    report = _audit("User-agent: *\nDisallow: /sitemaps/\n"
                    "Allow: /sitemaps/sitemap.xml\n"
                    "Sitemap: https://example.com/sitemaps/sitemap.xml\n")
    assert "T2" not in _laws(report)


def test_an_allow_and_disallow_tie_resolves_to_allow():
    # Same pattern length: the less restrictive rule wins (Google).
    report = _audit("User-agent: *\nDisallow: /sitemap.xml\n"
                    "Allow: /sitemap.xml\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T2" not in _laws(report)


def test_a_named_agent_disallow_does_not_block_the_sitemap():
    # Only User-agent: * rules are judged; a scraper block is not a trap.
    report = _audit("User-agent: badbot\nDisallow: /\n"
                    "User-agent: *\nDisallow: /private/\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T2" not in _laws(report)


# --------------------------------------------------------------- T3 / T4

def test_relative_sitemap_is_not_absolute():
    report = _audit("User-agent: *\nSitemap: /sitemap.xml\n")
    assert "T3" in _laws(report)
    assert "sitemap_not_absolute" in _kinds(report)


def test_host_only_sitemap_without_scheme_is_not_absolute():
    report = _audit("User-agent: *\nSitemap: example.com/sitemap.xml\n")
    assert "T3" in _laws(report)


def test_a_relative_sitemap_is_not_also_flagged_for_scheme():
    # One defect, one law: a value with no scheme cannot also fail the https check.
    report = _audit("User-agent: *\nSitemap: /sitemap.xml\n")
    assert "T4" not in _laws(report)


def test_http_sitemap_is_a_law():
    report = _audit("User-agent: *\nSitemap: http://example.com/sitemap.xml\n")
    assert "T4" in _laws(report)
    assert "sitemap_not_https" in _kinds(report)
    assert "T3" not in _laws(report)


def test_https_sitemap_passes():
    report = _audit(CLEAN)
    assert "T3" not in _laws(report)
    assert "T4" not in _laws(report)


def test_scheme_comparison_is_case_insensitive():
    report = _audit("User-agent: *\nSitemap: HTTPS://example.com/sitemap.xml\n")
    assert "T4" not in _laws(report)


def test_sitemap_may_live_on_another_host():
    # The spec: the URL "doesn't have to be on the same host as the robots.txt".
    report = _audit("User-agent: *\n"
                    "Sitemap: https://cdn.example.net/sitemap.xml\n")
    assert report["findings"] == []


# ------------------------------------------------------------- T5 / T6 / T7

def test_missing_sitemap_is_a_law():
    report = _audit("User-agent: *\nDisallow: /private/\n")
    assert _laws(report) == ["T5"]
    assert report["exit_code"] == RCT.EXIT_FINDINGS


def test_an_empty_file_is_missing_its_sitemap():
    report = _audit("")
    assert _laws(report) == ["T5"]


def test_duplicate_sitemap_is_a_law():
    report = _audit("User-agent: *\n"
                    "Sitemap: https://example.com/sitemap.xml\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T6" in _laws(report)
    assert "sitemap_duplicate" in _kinds(report)


def test_two_distinct_sitemaps_are_not_a_duplicate():
    report = _audit("User-agent: *\n"
                    "Sitemap: https://example.com/sitemap.xml\n"
                    "Sitemap: https://example.com/sitemap-index.xml\n")
    assert "T6" not in _laws(report)
    assert len(_doc(report)["sitemaps"]) == 2


def test_rule_before_any_user_agent_is_a_law():
    report = _audit("Disallow: /private/\nUser-agent: *\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T7" in _laws(report)
    assert "rule_outside_group" in _kinds(report)


def test_a_orphan_rule_does_not_join_the_next_group():
    # The stray rule is ignored, so the group that follows has no rules at all.
    report = _audit("Disallow: /x/\nUser-agent: *\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert _doc(report)["rules"] == 0
    assert "A3" in _adv(report)


# ------------------------------------------------------------------ advisories

def test_crawl_delay_is_advisory_only():
    report = _audit("User-agent: *\nCrawl-delay: 10\nDisallow: /x/\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "A1" in _adv(report)
    assert report["exit_code"] == RCT.EXIT_CLEAN


def test_noindex_in_robots_txt_is_advisory_only():
    report = _audit("User-agent: *\nNoindex: /drafts/\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "A1" in _adv(report)
    assert report["findings"] == []


def test_empty_disallow_is_advisory_only():
    report = _audit("User-agent: *\nDisallow:\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "A2" in _adv(report)
    assert report["exit_code"] == RCT.EXIT_CLEAN


def test_empty_disallow_does_not_block_the_sitemap():
    # "Crawlers ignore the rule without a path", so it cannot trigger T2.
    report = _audit("User-agent: *\nDisallow:\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "T2" not in _laws(report)


def test_group_without_rules_is_advisory_only():
    report = _audit("User-agent: *\nDisallow: /x/\nUser-agent: badbot\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "A3" in _adv(report)
    assert report["findings"] == []


def test_malformed_line_is_advisory_only():
    report = _audit("User-agent: *\nthis is not a directive\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "A4" in _adv(report)
    assert report["exit_code"] == RCT.EXIT_CLEAN


def test_unknown_field_is_advisory_only():
    report = _audit("User-agent: *\nDisallow: /x/\nFoo: bar\n"
                    "Sitemap: https://example.com/sitemap.xml\n")
    assert "A4" in _adv(report)
    assert report["findings"] == []


def test_non_xml_sitemap_suffix_is_advisory_only():
    report = _audit("User-agent: *\nSitemap: https://example.com/sitemap\n")
    assert "A5" in _adv(report)
    assert report["findings"] == []


def test_gzipped_sitemap_suffix_is_accepted():
    report = _audit("User-agent: *\nSitemap: https://example.com/sitemap.xml.gz\n")
    assert "A5" not in _adv(report)


def test_an_advisory_never_changes_the_exit_code():
    report = _audit("User-agent: *\nCrawl-delay: 5\nDisallow:\n"
                    "Sitemap: https://example.com/sitemap\n")
    assert report["advisories"]
    assert report["findings"] == []
    assert report["exit_code"] == RCT.EXIT_CLEAN


# ---------------------------------------------------------------- rule matching

def test_wildcard_in_the_middle_of_a_pattern_matches():
    assert RCT.decide([{"field": "disallow", "value": "/a/*/b"}], "/a/x/b") \
        == "disallow"


def test_trailing_dollar_anchors_the_pattern():
    rules = [{"field": "disallow", "value": "/a$"}]
    assert RCT.decide(rules, "/a") == "disallow"
    assert RCT.decide(rules, "/ab") is None


def test_a_pattern_is_a_prefix_match_without_a_dollar():
    assert RCT.decide([{"field": "disallow", "value": "/a"}], "/abc") == "disallow"


def test_the_longest_matching_pattern_wins():
    rules = [{"field": "disallow", "value": "/a/"},
             {"field": "allow", "value": "/a/b/c"}]
    assert RCT.decide(rules, "/a/b/c/d") == "allow"


def test_no_matching_rule_allows():
    assert RCT.decide([{"field": "disallow", "value": "/x/"}], "/y/") is None


def test_rule_matching_is_case_sensitive():
    # Google: "Rules are case-sensitive."
    assert RCT.decide([{"field": "disallow", "value": "/A/"}], "/a/") is None


def test_regex_metacharacters_in_a_pattern_are_literal():
    # A "." in a robots pattern is a literal dot, not "any character".
    assert RCT.decide([{"field": "disallow", "value": "/a.b"}], "/axb") is None


# --------------------------------------------------------------------- reports

def test_documents_are_sorted_by_name():
    report = RCT.analyze_files({"b.txt": CLEAN, "a.txt": CLEAN})
    assert [d["name"] for d in report["documents"]] == ["a.txt", "b.txt"]


def test_analysis_is_deterministic_across_runs():
    text = "Disallow: /orphan\nUser-agent: *\nDisallow: /\nCrawl-delay: 3\n"
    a = _audit(text)
    b = _audit(text)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_findings_are_sorted_by_file_law_and_line():
    text = ("Sitemap: /rel.xml\n"
            "User-agent: *\n"
            "Disallow: /\n"
            "Sitemap: http://example.com/s.xml\n")
    findings = _audit(text)["findings"]
    keys = [(f["file"], f["law"], f["line"]) for f in findings]
    assert keys == sorted(keys)


def test_markdown_report_lists_every_document_and_law():
    rendered = RCT.render_markdown(_audit("User-agent: *\nDisallow: /\n"), None)
    assert rendered.startswith("# ")
    assert "robots.txt" in rendered
    assert "T1" in rendered
    assert RCT.SCHEMA in rendered


def test_json_report_round_trips():
    report = _audit("User-agent: *\nDisallow: /\n")
    assert json.loads(RCT.render_json(report, None)) == report


def test_title_override_reaches_both_renderers():
    report = _audit(CLEAN)
    assert "Custom" in RCT.render_markdown(report, "Custom")
    assert json.loads(RCT.render_json(report, "Custom"))["title"] == "Custom"


def test_example_fixtures_report_every_law_they_plant():
    documents = {p.name: p.read_text(encoding="utf-8")
                 for p in sorted(EXAMPLES.glob("*.txt"))}
    assert len(documents) == 3
    report = RCT.analyze_files(documents)
    # T5 lives in missing_sitemap.txt; the other six in trap.txt.
    assert set(_laws(report)) == {"T1", "T2", "T3", "T4", "T5", "T6", "T7"}
    assert report["exit_code"] == RCT.EXIT_FINDINGS


def test_the_clean_fixture_reports_nothing():
    report = RCT.analyze_files(
        {"clean.txt": (EXAMPLES / "clean.txt").read_text(encoding="utf-8")})
    assert report["findings"] == []
    assert report["exit_code"] == RCT.EXIT_CLEAN


# ------------------------------------------------------------------------ CLI

def test_cli_writes_markdown_and_returns_findings_exit_code(tmp_path, capsys):
    src = tmp_path / "robots.txt"
    src.write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    out = tmp_path / "report.md"
    rc = RCT.main([str(src), "--out", str(out), "--quiet"])
    assert rc == RCT.EXIT_FINDINGS
    assert capsys.readouterr().out == ""
    assert "T1" in out.read_text(encoding="utf-8")


def test_cli_on_a_clean_file_returns_zero(tmp_path):
    src = tmp_path / "robots.txt"
    src.write_text(CLEAN, encoding="utf-8")
    assert RCT.main([str(src), "--quiet"]) == RCT.EXIT_CLEAN


def test_cli_json_flag_writes_json(tmp_path):
    src = tmp_path / "robots.txt"
    src.write_text(CLEAN, encoding="utf-8")
    out = tmp_path / "report.json"
    assert RCT.main([str(src), "--json", "--out", str(out), "--quiet"]) \
        == RCT.EXIT_CLEAN
    assert json.loads(out.read_text(encoding="utf-8"))["schema"] == RCT.SCHEMA


def test_cli_missing_file_is_a_usage_error(tmp_path, capsys):
    assert RCT.main([str(tmp_path / "nope.txt"), "--quiet"]) == RCT.EXIT_USAGE
    assert "cannot read" in capsys.readouterr().err


def test_cli_with_no_arguments_is_a_usage_error():
    assert RCT.main([]) == RCT.EXIT_USAGE
