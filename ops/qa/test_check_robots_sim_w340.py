#!/usr/bin/env python3
"""test_check_robots_sim_w340.py - unit + CLI tests for check_robots_sim.py.

Wave 340. Pure pytest, no clock dependencies (the tool itself has no
clock). Fixture corpus = ops/qa/robots_fixture/ (4 robots files + 16-URL
synthetic list); live corpus = site/robots.txt +
runs/site-sitemap-robots/robots.txt + runs/robots-sim/urls_live.json.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent          # ops/qa
ROOT = HERE.parent.parent                        # ai-eval-portfolio
FIX = HERE / "robots_fixture"
CLI = HERE / "check_robots_sim.py"
LIVE_ROBOTS = ["site/robots.txt", "runs/site-sitemap-robots/robots.txt"]
LIVE_URLS = "runs/robots-sim/urls_live.json"


def load_tool():
    spec = importlib.util.spec_from_file_location("check_robots_sim_w340", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TOOL = load_tool()


def run_cli(*args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, cwd=ROOT)


def fixture_args(*extra, ua=None):
    args = ["--robots", "ops/qa/robots_fixture/open.txt",
            "ops/qa/robots_fixture/blocked.txt",
            "ops/qa/robots_fixture/mixed.txt",
            "ops/qa/robots_fixture/malformed.txt",
            "--urls", "ops/qa/robots_fixture/urls_fixture.json"]
    if ua is not None:
        args += ["--user-agent", ua]
    return args + list(extra)


def json_payload(stdout: str):
    head, _, tail = stdout.partition("\n{\n")
    assert tail, "no JSON payload found in stdout"
    return json.loads("{\n" + tail.rstrip("\n"))


# ---------------------------------------------------------------- parse laws

def test_parse_open_fixture():
    rf = TOOL.parse_robots((FIX / "open.txt").read_text(), "open.txt")
    assert rf.empty is False and rf.unreadable is False
    assert len(rf.groups) == 1
    assert rf.groups[0]["agents"] == ["*"]
    assert rf.groups[0]["rules"] == [("allow", "/", 3)]
    assert rf.sitemaps == [("https://example.com/sitemap.xml", 4)]


def test_parse_blocked_two_groups():
    rf = TOOL.parse_robots((FIX / "blocked.txt").read_text(), "blocked.txt")
    assert len(rf.groups) == 2
    assert rf.groups[0]["agents"] == ["*"]
    assert rf.groups[0]["rules"] == [("disallow", "/admin", 2),
                                     ("disallow", "/private$", 3),
                                     ("allow", "/admin/public", 4)]
    assert rf.groups[1]["agents"] == ["TestBot"]
    assert rf.groups[1]["rules"] == [("disallow", "/deep/*", 6)]
    assert rf.sitemaps == [("https://example.com/sitemap.xml", 7),
                           ("https://example.com/sitemap.xml", 8)]


def test_consecutive_ua_lines_merge_one_group(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("User-agent: A\nUser-agent: B\nDisallow: /x\n")
    rf = TOOL.parse_robots(f.read_text(), str(f))
    assert len(rf.groups) == 1
    assert rf.groups[0]["agents"] == ["A", "B"]
    assert rf.groups[0]["rules"] == [("disallow", "/x", 3)]


def test_field_names_are_case_insensitive(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("USER-AGENT: *\nALLOW: /a\nDISALLOW: /b\n")
    rf = TOOL.parse_robots(f.read_text(), str(f))
    assert rf.groups[0]["agents"] == ["*"]
    assert rf.groups[0]["rules"] == [("allow", "/a", 2),
                                     ("disallow", "/b", 3)]


def test_inline_comment_is_stripped(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("User-agent: *\nDisallow: /x # inline comment\n")
    rf = TOOL.parse_robots(f.read_text(), str(f))
    assert rf.groups[0]["rules"] == [("disallow", "/x", 2)]


def test_dangling_rule_is_malformed(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("Disallow: /x\nUser-agent: *\n")
    rf = TOOL.parse_robots(f.read_text(), str(f))
    assert rf.malformed == [(1, "Disallow: /x")]
    assert rf.groups[0]["rules"] == []


def test_empty_ua_value_is_malformed(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("User-agent:\nDisallow: /x\n")
    rf = TOOL.parse_robots(f.read_text(), str(f))
    assert rf.malformed == [(1, "User-agent:")]
    assert rf.groups[0]["agents"] == []


def test_empty_sitemap_value_is_malformed(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("User-agent: *\nSitemap:\n")
    rf = TOOL.parse_robots(f.read_text(), str(f))
    assert rf.malformed == [(2, "Sitemap:")]
    assert rf.sitemaps == []


def test_ignored_vs_unknown_fields(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("User-agent: *\nCrawl-delay: 5\nHost: h\n"
                 "Clean-param: u\nBogus: x\n")
    rf = TOOL.parse_robots(f.read_text(), str(f))
    assert [(fld, ln) for fld, ln in rf.ignored_fields] == [
        ("crawl-delay", 2), ("host", 3), ("clean-param", 4)]
    assert rf.unknown_fields == [("bogus", 5)]
    assert rf.malformed == []


def test_empty_and_comment_only_files(tmp_path):
    empty = tmp_path / "e.txt"
    empty.write_text("")
    rf = TOOL.parse_robots("", "e.txt")
    assert rf.empty and rf.groups == [] and rf.sitemaps == []
    comments = tmp_path / "c.txt"
    comments.write_text("# hi\n\n# there\n")
    rf2 = TOOL.parse_robots(comments.read_text(), "c.txt")
    assert rf2.empty and rf2.malformed == []


# ------------------------------------------------------------ pattern laws

def test_pattern_wildcard_matches_any_chars():
    rx = TOOL.pattern_re("/a*b")
    assert rx.match("/ab") and rx.match("/axxb") and rx.match("/a/x/y/b")
    assert not rx.match("/ax")


def test_pattern_dollar_anchor():
    rx = TOOL.pattern_re("/p$")
    assert rx.match("/p")
    assert not rx.match("/p/x")
    assert not rx.match("/px")


def test_pattern_escapes_regex_metachars():
    rx = TOOL.pattern_re("/a.b")
    assert rx.match("/a.b")
    assert not rx.match("/axb")


def test_pattern_is_case_sensitive_and_prefix_anchored():
    assert not TOOL.pattern_re("/A").match("/a")
    assert TOOL.pattern_re("/ad").match("/admin")   # prefix semantics
    assert not TOOL.pattern_re("/min").match("/admin")


# ------------------------------------------------------- best_group laws

MIXED_GROUPS = TOOL.parse_robots((FIX / "mixed.txt").read_text(), "mixed.txt").groups


def test_best_group_exact_beats_substring():
    groups = [{"agents": ["Bot"], "rules": [], "line": 1},
              {"agents": ["Bot/2"], "rules": [], "line": 2}]
    assert TOOL.best_group("Bot/2", groups) is groups[1]


def test_best_group_longest_token_wins():
    g = TOOL.best_group("AlphaBot/1.0", MIXED_GROUPS)
    assert g["agents"] == ["AlphaBot"]


def test_best_group_star_is_pure_fallback():
    g = TOOL.best_group("Whatever/9", MIXED_GROUPS)
    assert g["agents"] == ["*"]


def test_best_group_tie_keeps_first_group():
    groups = [{"agents": ["Zed"], "rules": [("disallow", "/a", 2)], "line": 1},
              {"agents": ["Zed"], "rules": [("disallow", "/b", 4)], "line": 3}]
    assert TOOL.best_group("Zed", groups) is groups[0]


def test_best_group_no_match_returns_none():
    groups = [{"agents": ["AlphaBot"], "rules": [], "line": 1}]
    assert TOOL.best_group("Zeta", groups) is None


def test_best_group_token_match_is_case_insensitive():
    g = TOOL.best_group("testbot-x", TOOL.parse_robots(
        (FIX / "blocked.txt").read_text(), "b.txt").groups)
    assert g["agents"] == ["TestBot"]


# ------------------------------------------------------ resolve_rule laws

def test_resolve_longest_match_wins():
    rules = [("disallow", "/admin", 2), ("allow", "/admin/public", 4)]
    assert TOOL.resolve_rule(rules, "/admin/public/x") == ("allow", "/admin/public", 4)
    assert TOOL.resolve_rule(rules, "/admin/x") == ("disallow", "/admin", 2)


def test_resolve_tie_allow_beats_disallow():
    rules = [("allow", "/tie", 8), ("disallow", "/tie", 9)]
    assert TOOL.resolve_rule(rules, "/tie") == ("allow", "/tie", 8)


def test_resolve_empty_disallow_matches_everything():
    assert TOOL.resolve_rule([("disallow", "", 2)], "/anything") == ("disallow", "", 2)


def test_resolve_empty_disallow_loses_to_any_pattern():
    rules = [("disallow", "", 1), ("allow", "/x", 2)]
    assert TOOL.resolve_rule(rules, "/x") == ("allow", "/x", 2)


def test_resolve_empty_allow_is_noop():
    assert TOOL.resolve_rule([("allow", "", 1)], "/x") is None


def test_resolve_no_match_returns_none():
    assert TOOL.resolve_rule([("disallow", "/z", 1)], "/a") is None


def test_resolve_wildcard_pattern():
    assert TOOL.resolve_rule([("disallow", "/deep/*", 6)], "/deep/two/x") == \
        ("disallow", "/deep/*", 6)


# -------------------------------------------------------- url_target laws

def test_url_target_https_with_query_and_fragment():
    assert TOOL.url_target("https://h/x?q=1#f") == (True, "/x?q=1")


def test_url_target_bare_path_fragment_stripped():
    assert TOOL.url_target("/admin#frag") == (True, "/admin")


def test_url_target_host_only_maps_to_root():
    assert TOOL.url_target("https://h") == (True, "/")


@pytest.mark.parametrize("bad", ["mailto:a@b", "admin/x", "", "ftp://x/y", None])
def test_url_target_unparseable(bad):
    assert TOOL.url_target(bad) == (False, "")


# ------------------------------------------------------------ load_urls laws

def test_load_urls_shapes(tmp_path):
    bare = tmp_path / "bare.json"
    bare.write_text('["/a", "/b"]')
    assert TOOL.load_urls(bare) == (["/a", "/b"], None)
    wrapped = tmp_path / "wrapped.json"
    wrapped.write_text('{"urls": [{"url": "/a"}, 7]}')
    urls, err = TOOL.load_urls(wrapped)
    assert err is None and urls == ["/a", None]


def test_load_urls_missing_file(tmp_path):
    urls, err = TOOL.load_urls(tmp_path / "nope.json")
    assert urls is None and err.startswith("urls: unreadable")


def test_load_urls_bad_shape(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text('{"a": 1}')
    urls, err = TOOL.load_urls(f)
    assert urls is None and "must be a list" in err


# ---------------------------------------------------------------- CLI laws

def test_cli_fixture_corpus_rc_header_and_summary():
    r = run_cli(*fixture_args())
    assert r.returncode == 2
    lines = r.stdout.splitlines()
    assert lines[2] == "robots: 4 file(s) | user-agent: * | URLs: 16 per file"
    assert lines[-1] == ("robots: 4 file(s); URL evaluations: 64; allowed: 59; "
                         "blocked: 5; fallback: 0; findings: 4 (P1 2 / P2 2).")


def test_cli_blocked_rows_are_exact():
    r = run_cli(*fixture_args())
    rows = [ln for ln in r.stdout.splitlines() if ln.startswith("| BLOCKED")]
    assert rows == [
        "| BLOCKED | /admin | Disallow: /admin | * | 2 |",
        "| BLOCKED | /admin/x | Disallow: /admin | * | 2 |",
        "| BLOCKED | /admin/other#frag | Disallow: /admin | * | 2 |",
        "| BLOCKED | /private | Disallow: /private$ | * | 3 |",
        "| BLOCKED | /x | Disallow: /x | * | 12 |",
    ]


def test_cli_findings_exact_sorted_order():
    r = run_cli(*fixture_args())
    found = [ln for ln in r.stdout.splitlines()
             if ln.startswith("| P1 |") or ln.startswith("| P2 |")]
    assert found == [
        "| P1 | malformed_line | ops/qa/robots_fixture/malformed.txt | 2 | This is not a field line |",
        "| P1 | malformed_line | ops/qa/robots_fixture/malformed.txt | 8 | Disallow |",
        "| P2 | duplicate_sitemap | ops/qa/robots_fixture/blocked.txt | 8 | https://example.com/sitemap.xml |",
        "| P2 | unknown_field | ops/qa/robots_fixture/malformed.txt | 7 | bogus-field |",
    ]


def test_cli_open_file_allows_everything_via_line3():
    r = run_cli("--robots", str(FIX / "open.txt"),
                "--urls", str(FIX / "urls_fixture.json"))
    assert r.returncode == 0
    rows = [ln for ln in r.stdout.splitlines() if ln.startswith("| ALLOWED")]
    assert len(rows) == 16
    assert all(ln == "| ALLOWED | %s | Allow: / | * | 3 |"
               % ln.split(" | ")[1] for ln in rows)
    assert "- https://example.com/sitemap.xml (line 4)" in r.stdout
    assert "## Findings" not in r.stdout


def test_cli_user_agent_testbot_switches_group():
    r = run_cli("--robots", str(FIX / "blocked.txt"),
                "--urls", str(FIX / "urls_fixture.json"),
                "--user-agent", "TestBot")
    assert "| BLOCKED | /deep/one | Disallow: /deep/* | TestBot | 6 |" in r.stdout
    assert "| BLOCKED | /deep/two/x | Disallow: /deep/* | TestBot | 6 |" in r.stdout
    # TestBot group has no /admin rule -> default allow, group switched
    assert "| ALLOWED | /admin | (no matching rule) | TestBot | 0 |" in r.stdout


def test_cli_tie_law_allow_wins_for_tiebot():
    r = run_cli("--robots", str(FIX / "mixed.txt"),
                "--urls", str(FIX / "urls_fixture.json"),
                "--user-agent", "TieBot")
    assert "| ALLOWED | /tie | Allow: /tie | TieBot | 8 |" in r.stdout


def test_cli_no_matching_group_falls_back(tmp_path):
    rf = tmp_path / "nobots.txt"
    rf.write_text("User-agent: TestBot\nDisallow: /deep/*\n")
    r = run_cli("--robots", str(rf),
                "--urls", str(FIX / "urls_fixture.json"),
                "--user-agent", "Zeta")
    assert r.returncode == 2
    assert "| P2 | no_matching_group | %s | 0 | Zeta |" % rf in r.stdout
    fallback = [ln for ln in r.stdout.splitlines()
                if ln.startswith("| FALLBACK")]
    assert len(fallback) == 16
    assert all("(no matching group)" in ln and "| (none) |" in ln for ln in fallback)


def test_cli_empty_robots_file(tmp_path):
    f = tmp_path / "empty.txt"
    f.write_text("")
    r = run_cli("--robots", str(f), "--urls", str(FIX / "urls_fixture.json"))
    assert r.returncode == 2
    assert "| P1 | empty_robots | %s | 0 | %s |" % (f, f) in r.stdout
    assert all(ln.startswith("| FALLBACK") for ln in r.stdout.splitlines()
               if ln.startswith("| FALLBACK") or ln.startswith("| ALLOWED")
               or ln.startswith("| BLOCKED"))


def test_cli_unreadable_robots_file(tmp_path):
    r = run_cli("--robots", str(tmp_path / "missing.txt"),
                "--urls", str(FIX / "urls_fixture.json"))
    assert r.returncode == 2
    assert "| P1 | robots_unreadable | %s | 0 |" % (tmp_path / "missing.txt") in r.stdout
    unreadable = [ln for ln in r.stdout.splitlines() if "(robots unreadable)" in ln]
    assert len(unreadable) == 16


def test_cli_missing_urls_file_returns_1(tmp_path):
    r = run_cli("--robots", str(FIX / "open.txt"),
                "--urls", str(tmp_path / "nope.json"))
    assert r.returncode == 1
    assert r.stderr.startswith("urls: unreadable")


def test_cli_misuse_returns_1_and_help_returns_0():
    assert run_cli().returncode == 1          # no args -> ap.error -> rc 1
    assert run_cli("--help").returncode == 0  # --help exits 0 through wrapper


def test_cli_out_parity_with_and_without_json(tmp_path):
    out = tmp_path / "o.md"
    r1 = run_cli(*fixture_args(), "--out", str(out))
    assert out.read_text() == r1.stdout
    out2 = tmp_path / "o2.md"
    r2 = run_cli(*fixture_args("--json"), "--out", str(out2))
    assert out2.read_text() == r2.stdout


def test_cli_json_payload_schema_and_totals():
    r = run_cli(*fixture_args("--json"))
    d = json_payload(r.stdout)
    assert d["schema"] == "l3-portfolio/check-robots-sim/v1"
    assert d["tool"] == "check_robots_sim"
    assert d["rc"] == 2 and d["user_agent"] == "*"
    t = d["totals"]
    assert t == {"robots": 4, "urls": 16, "allowed": 59, "blocked": 5,
                 "fallback": 0, "findings": 4,
                 "findings_by_kind": {"malformed_line": 2,
                                      "duplicate_sitemap": 1,
                                      "unknown_field": 1},
                 "findings_by_priority": {"P1": 2, "P2": 2}}
    mal = [x for x in d["robots"] if x["file"].endswith("malformed.txt")][0]
    ignored = [(x["field"], x["line"]) for x in mal["ignored_fields"]]
    assert ignored == [("crawl-delay", 5), ("host", 6)]
    assert all(set(row) == {"url", "verdict", "rule", "group", "rule_line"}
               for rb in d["robots"] for row in rb["rows"])


def test_cli_determinism_same_bytes_twice():
    a = run_cli(*fixture_args())
    b = run_cli(*fixture_args())
    assert a.stdout == b.stdout and a.returncode == b.returncode


def test_cli_pipe_in_url_is_escaped(tmp_path):
    urls = tmp_path / "u.json"
    urls.write_text('["https://h/a|b"]')
    r = run_cli("--robots", str(FIX / "open.txt"), "--urls", str(urls))
    assert r.returncode == 0
    assert "| ALLOWED | https://h/a\\|b | Allow: / | * | 3 |" in r.stdout


def test_cli_live_corpus_rows_and_summary():
    r = run_cli("--robots", *LIVE_ROBOTS, "--urls", LIVE_URLS)
    assert r.returncode == 2
    assert r.stdout.splitlines()[-1] == (
        "robots: 2 file(s); URL evaluations: 12; allowed: 10; blocked: 2; "
        "fallback: 0; findings: 0 (P1 0 / P2 0).")
    assert "| BLOCKED | https://vexpivot.com/admin | Disallow: /admin | * | 3 |" in r.stdout
    assert "| BLOCKED | https://vexpivot.com/admin/settings | Disallow: /admin | * | 3 |" in r.stdout
    site_rows = [ln for ln in r.stdout.splitlines()
                 if ln.startswith("| ALLOWED | https://jonathonhendersonphd.com")]
    assert len(site_rows) == 4
    assert all("Allow: / | * | 13 |" in ln for ln in site_rows[:2])
    assert "## Findings" not in r.stdout   # omitted when zero
    assert "- https://jonathonhendersonphd.com/sitemap.xml (line 41)" in r.stdout
    assert "- https://vexpivot.com/sitemap.xml (line 5)" in r.stdout
