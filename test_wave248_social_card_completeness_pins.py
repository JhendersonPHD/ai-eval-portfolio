"""Wave 248 (2026-12-24) — pytest pins for scripts/check_social_card_completeness.py.

PUBLIC-scoped OG/Twitter/canonical completeness (C1-C5) plus rc-neutral
card-identity advisories (X1 og:image shared, X2 og:title shared).

Why a second CLI next to W293 check_open_graph_meta.py (44 violations) and
W343 check_og_twitter_meta.py (66 findings / 46 advisories): both scan EVERY
site/**/*.html, so they keep red on files the sitemap never publishes
(kv-slo-cliff-explorer, oss-tools/status, print-checklist, ztb-flame,
oss-tools/rag-injection-fuzz/rag-attack-matrix, …). W248's S0 law scopes
findings to sitemap-published pages and demotes the rest to a census. The
card-identity axis (Screaming Frog "Duplicate OG Title"; myog.social
"Find Pages That Share One Default OG Image") is owned by neither sibling
(verified: W343 by_kind has no shared/dup class).

Root-pin convention per test_wave247 (nested CI collects from the repo root);
importlib unique-spec, no sys.path binding. Live tests derive expectations
from the corpus itself (floors, never frozen page counts).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "w248_social_card_completeness",
    _ROOT / "scripts" / "check_social_card_completeness.py")
assert _SPEC and _SPEC.loader
S = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(S)

FULL = ('<meta property="og:title" content="T">'
        '<meta property="og:description" content="D">'
        '<meta property="og:image" content="https://x.dev/i.png">'
        '<meta name="twitter:card" content="summary_large_image">'
        '<link rel="canonical" href="https://x.dev/a.html">')


def _site(tmp_path: Path, pages: dict, locs=("a.html",)) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for rel, html in pages.items():
        p = site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    (site / "sitemap.xml").write_text(
        "<urlset>" + "".join(f"<loc>https://x.dev/{loc}</loc>" for loc in locs)
        + "</urlset>", encoding="utf-8")
    return site


def _kinds(payload: dict) -> set:
    return {(f["law"], f["kind"], f["page"]) for f in payload["findings"]}


# ---------- S0 public scope ----------

def test_non_public_file_is_census_not_finding(tmp_path):
    site = _site(tmp_path, {"a.html": FULL, "draft.html": "<p>no meta</p>"})
    p = S.audit_site(site, site / "sitemap.xml")
    assert _kinds(p) == set() and p["clean"]
    assert p["public_pages"] == ["a.html"]
    assert p["non_public_pages"] == ["draft.html"]


def test_root_and_dir_locs_resolve_to_index(tmp_path):
    site = _site(tmp_path, {"index.html": FULL, "d/index.html": FULL},
                 locs=("", "d/"))
    p = S.audit_site(site, site / "sitemap.xml")
    assert p["public_pages"] == ["d/index.html", "index.html"]
    assert p["non_public_pages"] == []


def test_loc_without_file_is_unmapped_not_a_page(tmp_path):
    site = _site(tmp_path, {"a.html": FULL}, locs=("a.html", "ghost.html"))
    p = S.audit_site(site, site / "sitemap.xml")
    assert p["public_pages"] == ["a.html"] and p["unmapped_locs"] == 1
    assert p["clean"]  # W175 owns stale-sitemap-url


def test_query_and_fragment_stripped_from_loc(tmp_path):
    site = _site(tmp_path, {"a.html": FULL}, locs=("a.html?v=2#s",))
    assert S.loc_to_rel("https://x.dev/a.html?v=2#s", site) == "a.html"
    assert S.loc_to_rel("https://x.dev/ghost.html", site) is None
    assert S.loc_to_rel("mailto:a@b.c", site) is None


def test_sitemap_locs_sorted_unique_and_index_parsed(tmp_path):
    f = tmp_path / "sitemap.xml"
    f.write_text('<sitemapindex><loc>https://x.dev/b</loc>'
                 '<loc>https://x.dev/a</loc>'
                 '<loc>https://x.dev/a</loc></sitemapindex>', encoding="utf-8")
    assert S.sitemap_locs(f) == ["https://x.dev/a", "https://x.dev/b"]


# ---------- C1-C5 completeness ----------

def test_missing_tag_reports_line_zero_and_empty_reports_line(tmp_path):
    html = ('<meta property="og:title" content="   ">\n'
            '<meta property="og:description" content="D">\n'
            '<meta property="og:image" content="https://x.dev/i.png">\n'
            '<meta name="twitter:card" content="summary">\n'
            '<link rel="canonical" href="https://x.dev/a.html">')
    p = S.audit_site(_site(tmp_path, {"a.html": html}),
                     tmp_path / "site" / "sitemap.xml")
    f = {(x["law"], x["kind"]): x for x in p["findings"]}
    assert f[("C1", "og_title_empty")]["line"] == 1
    assert f[("C1", "og_title_empty")]["page"] == "a.html"
    assert not any(k[1] == "og_description_missing" for k in f)
    assert S.surface_value(html, "og_description")[0] == "D"


def test_invalid_twitter_card_and_relative_canonical(tmp_path):
    html = FULL.replace('content="summary_large_image"', 'content="big"') \
               .replace('href="https://x.dev/a.html"', 'href="/a.html"')
    p = S.audit_site(_site(tmp_path, {"a.html": html}),
                     tmp_path / "site" / "sitemap.xml")
    assert _kinds(p) == {("C4", "twitter_card_invalid", "a.html"),
                         ("C5", "canonical_relative", "a.html")}
    assert p["coverage"]["twitter_card"]["present"] == 1  # present, invalid


def test_both_attribute_orders_parse():
    fwd = ('<meta property="og:title" content="F">'
           '<link rel="canonical" href="https://x.dev/f">')
    rev = ('<meta content="R" property="og:title">'
           '<link href="https://x.dev/r" rel="canonical">')
    assert S.surface_value(fwd, "og_title") == ("F", 1)
    assert S.surface_value(rev, "og_title") == ("R", 1)
    assert S.surface_value(fwd, "canonical")[0] == "https://x.dev/f"
    assert S.surface_value(rev, "canonical")[0] == "https://x.dev/r"
    assert S.surface_value("<p>x</p>", "og_image") == (None, 0)


def test_twitter_card_is_name_not_property():
    html = '<meta property="twitter:card" content="summary">'
    assert S.surface_value(html, "twitter_card") == (None, 0)


def test_coverage_counts_match_findings(tmp_path):
    p = S.audit_site(_site(tmp_path, {"a.html": "<p>x</p>"}),
                     tmp_path / "site" / "sitemap.xml")
    n = p["public_page_count"]
    for surf, cov in p["coverage"].items():
        assert cov["present"] + cov["missing"] == n
        assert cov["missing"] == sum(1 for f in p["findings"]
                                     if f["kind"].startswith(surf))
    assert p["by_law"] == {"C1": 1, "C2": 1, "C3": 1, "C4": 1, "C5": 1}
    assert sum(p["by_kind"].values()) == len(p["findings"])


# ---------- X1/X2 card identity ----------

def test_shared_og_image_is_advisory_and_never_gates_rc(tmp_path):
    def page(img, title):
        return FULL.replace("https://x.dev/i.png", img) \
                   .replace('content="T"', f'content="{title}"')
    site = _site(tmp_path, {"a.html": page("https://x.dev/same.png", "A"),
                            "b.html": page("https://x.dev/same.png", "B"),
                            "c.html": page("https://x.dev/i.png", "C")},
                 locs=("a.html", "b.html", "c.html"))
    p = S.audit_site(site, site / "sitemap.xml")
    assert p["clean"] and not p["findings"]
    adv = {(a["law"], a["kind"], a["count"], tuple(a["pages"]))
           for a in p["advisories"]}
    assert adv == {("X1", "og_image_shared", 2, ("a.html", "b.html"))}


def test_shared_og_title_advisory_and_identity_is_per_surface(tmp_path):
    a = FULL.replace('content="T"', 'content="Same"')
    b = FULL.replace('content="T"', 'content="Same"') \
            .replace("https://x.dev/i.png", "https://x.dev/b.png")
    site = _site(tmp_path, {"a.html": a, "b.html": b},
                 locs=("a.html", "b.html"))
    p = S.audit_site(site, site / "sitemap.xml")
    kinds = {(x["law"], x["kind"], x["value"]) for x in p["advisories"]}
    assert kinds == {("X2", "og_title_shared", "Same")}  # X1 stays silent


def test_identity_ignores_non_public_and_empty_values(tmp_path):
    site = _site(tmp_path, {"a.html": FULL.replace("i.png", "same.png"),
                            "draft.html": FULL.replace("i.png", "same.png")},
                 locs=("a.html",))
    p = S.audit_site(site, site / "sitemap.xml")
    assert p["advisories"] == []


# ---------- CLI contract ----------

def test_main_rc_out_and_json(tmp_path, capsys):
    site = _site(tmp_path, {"a.html": FULL})
    sm = site / "sitemap.xml"
    assert S.main(["--site", str(site), "--sitemap", str(sm), "--quiet"]) == 0
    out = tmp_path / "r.md"
    (site / "a.html").write_text("<p>x</p>")
    assert S.main(["--site", str(site), "--sitemap", str(sm),
                   "--out", str(out), "--quiet"]) == 1
    assert "## Findings" in out.read_text()
    assert S.main(["--site", str(site), "--sitemap", str(sm), "--json"]) == 1
    d = json.loads(capsys.readouterr().out)
    assert d["schema"] == S.SCHEMA and not d["clean"]
    assert S.main(["--site", str(tmp_path / "nope"), "--sitemap", str(sm)]) == 2
    assert S.main(["--site", str(site),
                   "--sitemap", str(tmp_path / "no.xml")]) == 2


def test_report_md_has_no_absolute_or_clock_content(tmp_path):
    site = _site(tmp_path, {"a.html": "<p>x</p>", "d.html": FULL},
                 locs=("a.html",))
    md = S.render_md(S.audit_site(site, site / "sitemap.xml"))
    assert "## Card-identity advisories" not in md  # none computed
    assert "## Non-public pages (census)" in md and "`d.html`" in md
    assert "2026-" not in md  # no wall clock in output


def test_determinism_two_runs(tmp_path):
    site = _site(tmp_path, {"a.html": "<p>x</p>", "b.html": FULL},
                 locs=("a.html", "b.html"))
    a = json.dumps(S.audit_site(site, site / "sitemap.xml"), sort_keys=True)
    b = json.dumps(S.audit_site(site, site / "sitemap.xml"), sort_keys=True)
    assert a == b


# ---------- live corpus (derived invariants) ----------

def test_live_public_scope_partitions_every_html():
    p = S.audit_site(S.DEFAULT_SITE, S.DEFAULT_SITEMAP)
    htmls = {x.relative_to(S.DEFAULT_SITE).as_posix()
             for x in S.DEFAULT_SITE.rglob("*.html")}
    assert set(p["public_pages"]) | set(p["non_public_pages"]) == htmls
    assert not set(p["public_pages"]) & set(p["non_public_pages"])
    assert p["public_page_count"] >= 60
    assert p["unmapped_locs"] == 0


def test_live_findings_are_public_scoped_and_consistent():
    p = S.audit_site(S.DEFAULT_SITE, S.DEFAULT_SITEMAP)
    assert {f["page"] for f in p["findings"]} <= set(p["public_pages"])
    for f in p["findings"]:
        assert f["law"] in {"C1", "C2", "C3", "C4", "C5"}
        assert f["kind"].endswith(("_missing", "_empty",
                                   "twitter_card_invalid",
                                   "canonical_relative"))
    assert sum(p["by_law"].values()) == len(p["findings"])
    # siblings (W293/W343) flag non-public files; W248 must be a strict subset
    assert p["non_public_pages"]


def test_live_advisories_are_shared_values_with_rc_neutral():
    p = S.audit_site(S.DEFAULT_SITE, S.DEFAULT_SITEMAP)
    for a in p["advisories"]:
        assert a["count"] == len(a["pages"]) > 1
        assert set(a["pages"]) <= set(p["public_pages"])
        assert (a["law"], a["kind"]) in {("X1", "og_image_shared"),
                                         ("X2", "og_title_shared")}
    assert p["clean"] == (not p["findings"])  # advisories never gate rc


def test_live_main_rc_matches_findings():
    p = S.audit_site(S.DEFAULT_SITE, S.DEFAULT_SITEMAP)
    assert S.main(["--quiet"]) == (0 if p["clean"] else 1)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
