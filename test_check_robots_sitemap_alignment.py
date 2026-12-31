#!/usr/bin/env python3
"""test_check_robots_sitemap_alignment.py — pins for W251's robots<->sitemap CLI.

Behaviour over the Google robots.txt matching semantics (longest path wins,
allow-on-tie, '*' fallback group, wildcard/`$` grammar, most-specific UA) and
the three finding laws S1/S2/S3 plus the advisory census. Deterministic: no
network, no clock; every site fixture is a tmp_path tree.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "scripts" / "check_robots_sitemap_alignment.py"

spec = __import__("importlib.util", fromlist=["util"])
import importlib.util  # noqa: E402

_sp = importlib.util.spec_from_file_location("rsa", TOOL)
mod = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(mod)

HOST = "example.org"
BASE = f"https://{HOST}"


def write(p: Path, text: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def sitemap(locs, root="urlset"):
    if root == "urlset":
        body = "".join(f"<url><loc>{u}</loc></url>" for u in locs)
        return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
                f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                f"{body}</urlset>\n")
    body = "".join(f"<sitemap><loc>{u}</loc></sitemap>" for u in locs)
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f"{body}</sitemapindex>\n")


# ---------------------------------------------------------------- parsing
def test_empty_disallow_is_ignored_allow_all():
    parsed = mod.parse_robots("User-agent: *\nDisallow:\n")
    g = mod.group_for("anybot", parsed["groups"])
    assert mod.decide(g["rules"], "/anything/") == ("allow", None)


def test_orphan_rule_before_group_is_advisory_not_applied():
    parsed = mod.parse_robots("Disallow: /orphan/\nUser-agent: *\nAllow: /\n")
    assert parsed["orphans"][0][0] == "rule_before_group"
    g = parsed["groups"][0]
    assert all(p != "/orphan/" for _, p, _ in g["rules"])


def test_comments_strip_after_hash_anywhere():
    parsed = mod.parse_robots("Allow: /x  # trailing\nUser-agent: *\n")
    assert parsed["orphans"][0][0] == "rule_before_group"  # bare Allow w/o group


def test_repeated_user_agent_lines_extend_group_new_group_after_rules():
    text = ("User-agent: A\nUser-agent: B\nDisallow: /a\n"
            "User-agent: A\nAllow: /b\n")
    parsed = mod.parse_robots(text)
    assert len(parsed["groups"]) == 2
    assert parsed["groups"][0]["agents"] == ["a", "b"]
    assert parsed["groups"][1]["agents"] == ["a"]


def test_case_insensitive_field_names():
    parsed = mod.parse_robots("USER-AGENT: *\nDISALLOW: /x\nSITEMAP: %s/s.xml\n" % BASE)
    assert parsed["groups"][0]["rules"][0][0] == "disallow"
    assert parsed["sitemaps"][0][0] == f"{BASE}/s.xml"


# ---------------------------------------------------------------- matching
@pytest.mark.parametrize("pat,path,want", [
    ("/", "/anything", True),
    ("/priv", "/private/x", True),
    ("/priv", "/privx", True),
    ("/priv", "/Priv", False),                 # case-sensitive (Google law)
    ("/a/*/c", "/a/b/c", True),                # wildcard run
    ("/x$", "/x", True),
    ("/x$", "/xy", False),                     # trailing $ anchors
    ("/exa$m", "/exa$m", True),                # interior $ literal
    ("*", "/anything", True),
    ("/media/videos/", "/media/videos/a.mp4", True),
])
def test_rule_matches(pat, path, want):
    assert mod.rule_matches(pat, path) is want


def test_longest_path_wins():
    rules = [("disallow", "/docs", 1), ("allow", "/docs/open", 2)]
    kind, hit = mod.decide(rules, "/docs/open/a.html")
    assert kind == "allow" and hit[1] == "/docs/open"


def test_equal_specificity_prefers_allow():
    rules = [("disallow", "/a", 1), ("allow", "/a", 2)]
    assert mod.decide(rules, "/a/b")[0] == "allow"
    rules = [("allow", "/a", 1), ("disallow", "/a", 2)]
    assert mod.decide(rules, "/a/b")[0] == "allow"


def test_trailing_dollar_adds_no_specificity_allow_wins_tie():
    # Google: specificity = length of the path value; an equal-length conflict
    # resolves to the more permissive rule, even when one side is $-anchored.
    rules = [("allow", "/a/b", 1), ("disallow", "/a/b$", 2)]
    assert mod.decide(rules, "/a/b")[0] == "allow"


def test_longer_anchor_beats_shorter_prefix():
    rules = [("allow", "/a/b", 1), ("disallow", "/a/bcd$", 2)]
    kind, hit = mod.decide(rules, "/a/bcd")
    assert kind == "disallow" and hit[1] == "/a/bcd$"


def test_group_for_most_specific_agent_wins_and_star_fallback():
    parsed = mod.parse_robots(
        "User-agent: *\nDisallow: /x\n\nUser-agent: Googlebot\nAllow: /\n")
    g = mod.group_for("googlebot", parsed["groups"])
    assert g["agents"] == ["googlebot"]
    g2 = mod.group_for("bingbot", parsed["groups"])
    assert g2["agents"] == ["*"]


def test_agent_prefix_matching_slash_and_star_equivalent():
    parsed = mod.parse_robots("User-agent: googlebot/2.1\nDisallow: /z\n")
    assert mod.group_for("Googlebot-Image", parsed["groups"]) is parsed["groups"][0]
    parsed2 = mod.parse_robots("User-agent: googlebot*\nDisallow: /z\n")
    assert mod.group_for("googlebot", parsed2["groups"]) is parsed2["groups"][0]


# ---------------------------------------------------------------- findings
def make_site(tmp_path, robots_text, sm_text, sm_name="sitemap.xml"):
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    write(root / "CNAME", HOST + "\n")
    write(root / "robots.txt", robots_text)
    write(root / sm_name, sm_text)
    return root


def test_clean_open_policy_and_declared_sitemap_no_findings(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    assert p["findings"] == []
    assert p["counts"]["S3"] == 0


def test_s3_disallow_blocks_announced_url(tmp_path):
    root = make_site(
        tmp_path,
        f"User-agent: Googlebot\nDisallow: /case-studies/\n"
        f"Sitemap: {BASE}/sitemap.xml\n",
        sitemap([f"{BASE}/index.html", f"{BASE}/case-studies/rag.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    kinds = [f["kind"] for f in p["findings"]]
    assert kinds.count("S3_url_blocked_by_robots") == 1
    assert "case-studies/rag.html" in p["findings"][0]["detail"]


def test_s3_star_group_blocks_bots_without_own_group(tmp_path):
    root = make_site(
        tmp_path,
        f"User-agent: *\nDisallow: /private/\n\nUser-agent: Googlebot\n"
        f"Allow: /\n\nSitemap: {BASE}/sitemap.xml\n",
        sitemap([f"{BASE}/private/secret.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    # googlebot allowed (own group) but generic crawlers blocked -> S3 once
    s3 = [f for f in p["findings"] if f["kind"] == "S3_url_blocked_by_robots"]
    assert len(s3) == 1 and "User-agent:*" in s3[0]["detail"]


def test_s3_allow_override_inside_disallow_parent(tmp_path):
    root = make_site(
        tmp_path,
        f"User-agent: *\nDisallow: /media/\nAllow: /media/videos/\n"
        f"Sitemap: {BASE}/sitemap.xml\n",
        sitemap([f"{BASE}/a.html", f"{BASE}/media/videos/v.mp4",
                 f"{BASE}/media/soft404"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    blocked = [f for f in p["findings"]
               if f["kind"] == "S3_url_blocked_by_robots"]
    assert len(blocked) == 1 and "media/soft404" in blocked[0]["detail"]
    assert not any("videos" in f["detail"] for f in blocked)


def test_s3_covers_video_asset_urls(tmp_path):
    body = (f'<url><loc>{BASE}/watch.html</loc>'
            f'<video:video xmlns:video="urn:x"><video:content_loc>'
            f'{BASE}/media/private/v.mp4</video:content_loc>'
            f'<video:thumbnail_loc>{BASE}/t.png</video:thumbnail_loc>'
            f'</video:video></url>')
    sm = ('<?xml version="1.0"?>'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
          'xmlns:video="urn:x">' + body + "</urlset>\n")
    root = make_site(tmp_path,
                     f"User-agent: *\nDisallow: /media/private/\n"
                     f"Sitemap: {BASE}/sitemap.xml\n", sm)
    p = mod.audit(root, root / "robots.txt", HOST)
    s3 = [f for f in p["findings"] if f["kind"] == "S3_url_blocked_by_robots"]
    assert len(s3) == 1 and "asset" in s3[0]["detail"]


def test_s1_declared_sitemap_not_https(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nSitemap: http://{HOST}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    assert any(f["kind"] == "S1_declared_sitemap_unusable" and "scheme" in f["detail"]
               for f in p["findings"])


def test_s1_declared_sitemap_missing_on_disk(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    write(root / "robots.txt", f"User-agent: *\nSitemap: {BASE}/gone.xml\n")
    p = mod.audit(root, root / "robots.txt", HOST)
    assert any(f["kind"] == "S1_declared_sitemap_unusable" and "not a file" in f["detail"]
               for f in p["findings"])


def test_s1_declared_sitemap_malformed_xml(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nSitemap: {BASE}/sitemap.xml\n",
                     "<urlset><url>")
    p = mod.audit(root, root / "robots.txt", HOST)
    assert any(f["kind"] == "S1_declared_sitemap_unusable" and "well-formed" in f["detail"]
               for f in p["findings"])


def test_s2_undiscovered_sitemap_on_disk(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    write(root / "news.xml", sitemap([f"{BASE}/b.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    s2 = [f for f in p["findings"] if f["kind"] == "S2_sitemap_undiscovered"]
    assert len(s2) == 1 and "news.xml" in s2[0]["detail"]


def test_s2_zero_when_declared(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    assert not [f for f in p["findings"] if f["kind"] == "S2_sitemap_undiscovered"]


def test_sitemap_index_children_recursed_and_blocked(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    write(root / "CNAME", HOST + "\n")
    write(root / "sitemap-index.xml",
          sitemap([f"{BASE}/child.xml"], root="sitemapindex"))
    write(root / "child.xml", sitemap([f"{BASE}/hidden/deep.html"]))
    write(root / "robots.txt",
          f"User-agent: *\nDisallow: /hidden/\nSitemap: {BASE}/sitemap-index.xml\n")
    p = mod.audit(root, root / "robots.txt", HOST)
    s3 = [f for f in p["findings"] if f["kind"] == "S3_url_blocked_by_robots"]
    assert len(s3) == 1 and "hidden/deep.html" in s3[0]["detail"]


def test_child_sitemap_missing_is_s1(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    write(root / "CNAME", HOST + "\n")
    write(root / "sitemap-index.xml",
          sitemap([f"{BASE}/child.xml"], root="sitemapindex"))
    write(root / "robots.txt",
          f"User-agent: *\nSitemap: {BASE}/sitemap-index.xml\n")
    p = mod.audit(root, root / "robots.txt", HOST)
    assert any(f["kind"] == "S1_declared_sitemap_unusable" and "child sitemap" in f["detail"]
               for f in p["findings"])


def test_declared_sitemap_itself_blocked(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nDisallow: /sitemap.xml\n"
                     f"Sitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    s3 = [f for f in p["findings"] if f["kind"] == "S3_url_blocked_by_robots"]
    assert len(s3) == 1 and "declared sitemap" in s3[0]["detail"]


# ---------------------------------------------------------------- advisory census
def test_a2_offhost_declared_sitemap_advisory(tmp_path):
    root = make_site(tmp_path,
                     "User-agent: *\nSitemap: https://cdn.example/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    assert any(a["kind"] == "A2_offhost_sitemap_decl" for a in p["advisories"])
    assert not [f for f in p["findings"] if "cdn.example" in f["detail"]]


def test_a3_declared_xml_that_is_not_a_sitemap(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    write(root / "feed.xml", '<?xml version="1.0"?>\n<feed></feed>\n')
    write(root / "robots.txt",
          (root / "robots.txt").read_text() + f"Sitemap: {BASE}/feed.xml\n")
    p = mod.audit(root, root / "robots.txt", HOST)
    assert any(a["kind"] == "A3_declared_not_sitemap" for a in p["advisories"])
    assert not [a for a in p["advisories"]
                if a["kind"] == "A2_offhost_sitemap_decl"]


def test_a4_external_url_listed_census(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html", "https://elsewhere.test/x"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    a4 = [a for a in p["advisories"] if a["kind"] == "A4_external_url_listed"]
    assert len(a4) == 1 and "elsewhere.test" in a4[0]["detail"]


def test_a5_named_agent_block_census_never_finding(tmp_path):
    root = make_site(
        tmp_path,
        f"User-agent: *\nAllow: /\n\nUser-agent: CCBot\nDisallow: /\n"
        f"Sitemap: {BASE}/sitemap.xml\n",
        sitemap([f"{BASE}/a.html", f"{BASE}/b.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    assert p["findings"] == []
    a5 = [a for a in p["advisories"] if a["kind"] == "A5_named_agent_blocked"]
    assert len(a5) == 1 and a5[0]["blocked"] == 2


# ---------------------------------------------------------------- rc + CLI
def _run(args, cwd=HERE):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, cwd=str(cwd))


def test_cli_rc0_clean_site(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    r = _run(["--root", str(root), "--robots", str(root / "robots.txt"),
              "--host", HOST, "--quiet"])
    assert r.returncode == 0, r.stderr


def test_cli_rc2_blocked(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nDisallow: /\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    r = _run(["--root", str(root), "--robots", str(root / "robots.txt"),
              "--host", HOST, "--quiet"])
    assert r.returncode == 2


def test_cli_rc1_missing_robots(tmp_path):
    r = _run(["--root", str(tmp_path), "--quiet"])
    assert r.returncode == 1 and "rc1" in r.stderr


def test_cli_json_envelope(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    r = _run(["--root", str(root), "--host", HOST, "--json"])
    assert r.returncode == 0
    d = json.loads(r.stdout)  # --json must emit pure JSON on stdout
    assert d["schema"] == mod.SCHEMA
    assert set(d) >= {"findings", "advisories", "counts", "groups",
                      "declared_sitemaps", "documents", "announced_urls"}


def test_cli_deterministic_two_runs(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nDisallow: /p/\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html", f"{BASE}/p/x.html"]))
    r1 = _run(["--root", str(root), "--host", HOST, "--json"])
    r2 = _run(["--root", str(root), "--host", HOST, "--json"])
    assert r1.stdout == r2.stdout


def test_cli_extra_positional_file_audited(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nDisallow: /p/\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a.html"]))
    other = write(tmp_path / "elsewhere.xml", sitemap([f"{BASE}/p/hidden.html"]))
    r = _run(["--root", str(root), "--host", HOST, "--json", str(other)])
    d = json.loads(r.stdout)
    assert r.returncode == 2
    assert any(f["kind"] == "S3_url_blocked_by_robots" and "hidden.html" in f["detail"]
               for f in d["findings"])


def test_cname_host_discovered_when_host_absent(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    write(root / "CNAME", HOST + "\n")
    write(root / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    write(root / "sitemap.xml", sitemap([f"{BASE}/a.html"]))
    p = mod.audit(root, root / "robots.txt", HOST)
    assert p["host"] == HOST and p["findings"] == []


def test_percent_encoded_loc_resolves_for_disk(tmp_path):
    root = make_site(tmp_path,
                     f"User-agent: *\nSitemap: {BASE}/sitemap.xml\n",
                     sitemap([f"{BASE}/a%20b.html"]))
    write(root / "a b.html", "<html></html>")
    p = mod.audit(root, root / "robots.txt", HOST)
    assert p["findings"] == []


# ---------------------------------------------------------------- live site
REPO_SITE = HERE / "site"


def test_live_portfolio_self_consistent():
    if not (REPO_SITE / "robots.txt").is_file():
        pytest.skip("site/ not present")
    p = mod.audit(REPO_SITE, REPO_SITE / "robots.txt", mod.DEFAULT_HOST)
    assert p["findings"] == []
    assert p["counts"]["S3"] == 0
    assert p["announced_urls"] >= 129  # 81 locs + 48 video assets (W251 audit)
    assert any(g["agents"] == ["*"] for g in p["groups"])
    assert p["googlebot_group"] is not None
    # the W27-336 policy stays intact: cited bots allowed, trainers blocked
    a5 = [a for a in p["advisories"] if a["kind"] == "A5_named_agent_blocked"]
    assert {a["group"] for a in a5} == {"google-extended", "ccbot", "anthropic-ai"}
