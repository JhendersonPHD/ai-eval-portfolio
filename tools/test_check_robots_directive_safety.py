#!/usr/bin/env python3
"""test_check_robots_directive_safety.py — W361 pins.

Deterministic tmp_path fixtures; the RFC 9309 engine is pinned directly
(pattern/resolve units) plus the law-level behaviour of ``audit``/``main``.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
_spec = importlib.util.spec_from_file_location(
    "robotool", ROOT / "tools" / "check_robots_directive_safety.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

OPEN = ("User-agent: *\nAllow: /\n\n"
        "User-agent: CCBot\nDisallow: /\n\n"
        "Sitemap: https://ex.com/sitemap.xml\n")


def _write(tmp_path, text, name="robots.txt"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def _laws(res):
    return [f["law"] for f in res["findings"]]


def _adv(res):
    return [a["law"] for a in res["advisories"]]


# ---- matching engine units (RFC 9309 §2.2.2.1) ----

def test_pattern_semantics():
    assert T.pattern_matches("", "/anything") is False        # empty = allow
    assert T.pattern_matches("/private/", "/private/x.html") is True
    assert T.pattern_matches("/private/", "/priv/") is False  # prefix exact
    assert T.pattern_matches("/a*b", "/a/xx/b") is True       # wildcard
    assert T.pattern_matches("/x.mp4$", "/x.mp4") is True     # end anchor
    assert T.pattern_matches("/x.mp4$", "/x.mp4?v=1") is False
    assert T.pattern_matches("/a.b", "/axb") is False         # dot escaped
    assert T.pattern_matches("/p$x", "/p$x") is True          # inner $ literal


def test_resolve_longest_match_wins():
    groups = T.parse_robots("User-agent: *\nDisallow: /a/\n"
                            "Allow: /a/b.html\n")["groups"]
    assert T.resolve(groups, "*", "/a/b.html")["verb"] == "allow"
    assert T.resolve(groups, "*", "/a/c.html")["verb"] == "disallow"
    assert T.resolve(groups, "*", "/z.html") is None          # no match


def test_resolve_first_group_precedence_then_wildcard():
    parsed = T.parse_robots("User-agent: Bot\nDisallow: /x\n"
                            "User-agent: Bot\nAllow: /\n"
                            "User-agent: *\nDisallow: /y\n")
    g = parsed["groups"]
    # §3.2.1: FIRST matching group only; the second Bot group is dead
    assert T.resolve(g, "bot", "/x").get("verb") == "disallow"
    assert T.resolve(g, "bot", "/y") is None       # no wildcard fallback
    assert T.resolve(g, "other", "/y")["verb"] == "disallow"


def test_resolve_tie_prefers_allow_with_flag():
    parsed = T.parse_robots("User-agent: *\nAllow: /t.html\n"
                            "Disallow: /t.html\n")["groups"]
    res = T.resolve(parsed, "*", "/t.html")
    assert res["verb"] == "allow" and res["tie"] is True


def test_orphan_rule_behaves_as_wildcard_group():
    parsed = T.parse_robots("Disallow: /private/\n")["groups"]
    assert len(parsed) == 1
    assert T.resolve(parsed, "anything", "/private/a.html")["verb"] == "disallow"


# ---- laws ----

def test_clean_production_shape(tmp_path):
    f = _write(tmp_path, OPEN)
    res = T.audit([f], requires=("/index.html",),
                  check_agents=("*",), canonical_host="ex.com")
    assert _laws(res) == [] and _adv(res) == []


def test_s1_wildcard_blocks_required_route(tmp_path):
    f = _write(tmp_path, "User-agent: *\nDisallow: /videos/\n")
    res = T.audit([f], requires=("/videos/intro.mp4",),
                  check_agents=("*",))
    assert _laws(res) == ["S1"]


def test_s1_named_agent_via_check_agent(tmp_path):
    f = _write(tmp_path, "User-agent: *\nAllow: /\n\nUser-agent: GPTBot\n"
                         "Disallow: /reward-matrix.html\n")
    res = T.audit([f], requires=("/reward-matrix.html",),
                  check_agents=("*", "GPTBot"))
    assert _laws(res) == ["S1"]
    assert _laws(T.audit([f], requires=("/reward-matrix.html",),
                         check_agents=("*",))) == []


def test_sitemap_locs_become_required_routes(tmp_path):
    sm = _write(tmp_path,
                '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org'
                '/schemas/sitemap/0.9"><url><loc>https://ex.com/deep/page'
                '.html</loc></url></urlset>', "sitemap.xml")
    f = _write(tmp_path, "User-agent: *\nAllow: /\nDisallow: /deep/\n")
    res = T.audit([f], sitemaps=[sm], check_agents=("*",))
    assert "/deep/page.html" in res["routes_required"]
    assert _laws(res) == ["S1"]


def test_s2_block_intent_leaks(tmp_path):
    f = _write(tmp_path, "User-agent: *\nAllow: /\n\nUser-agent: CCBot\n"
                         "Disallow: /private/\n")
    res = T.audit([f], requires=("/case-study.html",), check_agents=("*",))
    laws = _laws(res)
    assert "S2" in laws and "N3" in _adv(res)
    assert res["by_law"]["S2"] == 1


def test_s3_overlong_line_is_dead_text(tmp_path):
    big = "Disallow: /x/" + "a" * 520
    f = _write(tmp_path, "User-agent: *\nAllow: /\n" + big + "\n")
    res = T.audit([f], requires=("/xa",), check_agents=("*",))
    assert _laws(res) == ["S3"]          # ignored, so route stays open


def test_s5_sitemap_host_mismatch(tmp_path):
    f = _write(tmp_path, "User-agent: *\nAllow: /\nSitemap: http://"
                         "cdn-other.com/sitemap.xml\n")
    res = T.audit([f], requires=("/a.html",), check_agents=("*",),
                  canonical_host="ex.com")
    assert _laws(res) == ["S5"]


def test_n1_case_drift(tmp_path):
    f = _write(tmp_path, "User-agent: ClaudeBot\nDisallow: /i/\n\n"
                         "User-agent: claudebot\nDisallow: /\n")
    res = T.audit([f], requires=(), check_agents=("*",))
    assert _laws(res) == []
    assert _adv(res) == ["N3", "N1"]   # block-intent seen before case-drift


def test_n5_tie_advisory_only(tmp_path):
    f = _write(tmp_path, "User-agent: *\nAllow: /t.html\nDisallow: /t.html\n")
    res = T.audit([f], requires=("/t.html",), check_agents=("*",))
    assert _laws(res) == [] and _adv(res) == ["N5"]


def test_declared_sitemap_path_joins_routes(tmp_path):
    f = _write(tmp_path, "User-agent: *\nAllow: /\nDisallow: /sitemap.xml\n"
                         "Sitemap: https://ex.com/sitemap.xml\n")
    res = T.audit([f], check_agents=("*",), canonical_host="ex.com")
    assert "/sitemap.xml" in res["routes_required"]
    assert _laws(res) == ["S1"]          # sitemap declared but blocked


def test_exit_codes(tmp_path):
    dirty = _write(tmp_path, "User-agent: *\nDisallow: /\n")
    clean = _write(tmp_path, OPEN, "clean.txt")
    assert T.main([dirty, "--require", "/index.html", "--quiet"]) == 1
    assert T.main([clean, "--require", "/index.html", "--quiet",
                   "--canonical-host", "ex.com"]) == 0
    assert T.main([str(tmp_path / "nope.txt")]) == 2
    assert T.main([clean, "--sitemap", str(tmp_path / "nope.xml")]) == 2


def test_comments_and_crlf(tmp_path):
    f = _write(tmp_path, "# robots\r\nUser-agent: *\r\n"
                         "Allow: /  # open\r\n\r\n")
    res = T.audit([f], requires=("/index.html",), check_agents=("*",))
    assert _laws(res) == []


def test_example_self_demo():
    path = ROOT / "tools" / "check_robots_directive_safety_example.txt"
    res = T.audit([str(path)],
                  requires=("/index.html", "/reward-matrix.html",
                            "/videos/intro.mp4", "/agent-index.html"),
                  check_agents=("*", "GPTBot"),
                  canonical_host="jonathonhendersonphd.com")
    assert set(_laws(res)) == {"S1", "S2", "S3", "S5"}
    assert set(_adv(res)) >= {"N1", "N3", "N5"}
