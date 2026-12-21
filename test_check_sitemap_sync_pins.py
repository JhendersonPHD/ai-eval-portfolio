#!/usr/bin/env python3
"""test_check_sitemap_sync_pins.py — wave-175 living pins for
scripts/check_sitemap_sync.py (queue head wt4_cua_grounding_v2-w2280-3).

Pins the contract: loc->file mapping (path-only, host-agnostic, '/' ->
index.html), stale_sitemap_url + orphan_page detection, exclude-glob law,
hidden-dir skip, sitemapindex support, deterministic (kind, path) sort,
JSON payload shape, read-only law, exit-code law 0/2/1, and the live
portfolio sitemap cross-check (guarded by existence).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent
SCRIPT = REPO / "scripts" / "check_sitemap_sync.py"

_spec = importlib.util.spec_from_file_location("check_sitemap_sync", SCRIPT)
css = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(css)

BASE = "https://example.com"


def _mk(tmp_path: Path, locs, files, sitemap_name="sitemap.xml",
        index_root="urlset", name="site"):
    site = tmp_path / name
    site.mkdir(parents=True, exist_ok=True)
    for rel in files:
        p = site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"<html>{rel}</html>", encoding="utf-8")
    if index_root == "urlset":
        body = "".join(
            f"  <url><loc>{BASE}/{loc}</loc></url>\n" for loc in locs)
        xml = (f'<?xml version="1.0"?>\n<urlset '
               f'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               f"{body}</urlset>\n")
    else:
        body = "".join(f"  <sitemap><loc>{BASE}/{loc}</loc></sitemap>\n"
                       for loc in locs)
        xml = (f'<?xml version="1.0"?>\n<sitemapindex '
               f'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               f"{body}</sitemapindex>\n")
    (site / sitemap_name).write_text(xml, encoding="utf-8")
    return site


def test_t1_loc_mapping_host_agnostic(tmp_path):
    assert css.loc_to_rel(f"{BASE}/a/b.html") == "a/b.html"
    assert css.loc_to_rel("https://other.host/z.html") == "z.html"
    assert css.loc_to_rel("http://x.io/") == "index.html"
    assert css.loc_to_rel("http://x.io") == "index.html"
    assert css.loc_to_rel(f"{BASE}/p%20q.html") == "p q.html"
    assert css.loc_to_rel(f"{BASE}/a.html?x=1") == "a.html"


def test_t2_clean_sync_rc0(tmp_path):
    site = _mk(tmp_path, ["a.html", "case-studies/b.html"],
               ["a.html", "case-studies/b.html"])
    payload = css.scan(site, site / "sitemap.xml")
    assert payload["violation_count"] == 0
    assert payload["by_kind"] == {}
    assert css.main(["--root", str(site), "--json"]) == 0


def test_t3_stale_url_detected(tmp_path):
    site = _mk(tmp_path, ["a.html", "gone.html"], ["a.html"])
    payload = css.scan(site, site / "sitemap.xml")
    assert payload["by_kind"] == {"stale_sitemap_url": 1}
    assert payload["stale"][0]["path"] == "gone.html"
    assert css.main(["--root", str(site)]) == 2


def test_t4_orphan_detected(tmp_path):
    site = _mk(tmp_path, ["a.html"], ["a.html", "extra.html"])
    payload = css.scan(site, site / "sitemap.xml")
    assert payload["by_kind"] == {"orphan_page": 1}
    assert payload["orphans"][0]["path"] == "extra.html"


def test_t5_mixed_sorted_by_kind_path(tmp_path):
    site = _mk(tmp_path, ["a.html", "a-gone.html"],
               ["b-orphan.html", "a.html"])
    payload = css.scan(site, site / "sitemap.xml")
    assert payload["by_kind"] == {"orphan_page": 1, "stale_sitemap_url": 1}
    assert payload["stale"][0]["path"] == "a-gone.html"
    assert payload["orphans"][0]["path"] == "b-orphan.html"


def test_t6_index_html_root_mapping(tmp_path):
    # '/' loc maps to index.html: present -> clean, absent -> stale.
    site = _mk(tmp_path, [""], ["index.html"])
    assert css.scan(site, site / "sitemap.xml")["violation_count"] == 0
    site2 = _mk(tmp_path, [""], ["other.html"], sitemap_name="s2.xml", name="s2")
    p2 = css.scan(site2, site2 / "s2.xml")
    assert p2["by_kind"] == {"stale_sitemap_url": 1, "orphan_page": 1}


def test_t7_exclude_glob_orphan_side_only(tmp_path):
    site = _mk(tmp_path, ["a.html"], ["a.html", "drafts/x.html", "drafts/y.html"])
    p_all = css.scan(site, site / "sitemap.xml")
    assert p_all["by_kind"] == {"orphan_page": 2}
    p_ex = css.scan(site, site / "sitemap.xml", ["drafts/*"])
    assert p_ex["by_kind"] == {}
    # a stale loc whose FILE would be excluded is still stale
    site3 = _mk(tmp_path, ["drafts/gone.html"], [], sitemap_name="s3.xml", name="s3")
    p3 = css.scan(site3, site3 / "s3.xml", ["drafts/*"])
    assert p3["by_kind"] == {"stale_sitemap_url": 1}


def test_t8_hidden_dirs_skipped(tmp_path):
    site = _mk(tmp_path, ["a.html"], ["a.html"])
    hidden = site / ".hidden"
    hidden.mkdir()
    (hidden / "h.html").write_text("<html/>", encoding="utf-8")
    payload = css.scan(site, site / "sitemap.xml")
    assert payload["files"] == ["a.html"]
    assert payload["by_kind"] == {}


def test_t9_duplicate_loc_flagged(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "a.html").write_text("<html/>", encoding="utf-8")
    (site / "sitemap.xml").write_text(
        f'<urlset><loc>{BASE}/a.html</loc><loc>{BASE}/a.html</loc></urlset>',
        encoding="utf-8")
    payload = css.scan(site, site / "sitemap.xml")
    assert payload["by_kind"] == {"stale_sitemap_url": 1}
    assert payload["stale"][0]["detail"] == "duplicate <loc> path"


def test_t10_bad_inputs_rc1(tmp_path):
    site = _mk(tmp_path, ["a.html"], ["a.html"])
    (site / "bad.xml").write_text("<urlset><loc>x</loc>", encoding="utf-8")
    assert css.main(["--root", str(site), "--sitemap", str(site / "bad.xml")]) == 1
    assert css.main(["--root", str(site), "--sitemap",
                     str(site / "nope.xml")]) == 1
    assert css.main(["--root", str(site / "ghost")]) == 1


def test_t11_sitemapindex_support(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "a.html").write_text("<html/>", encoding="utf-8")
    (site / "b.html").write_text("<html/>", encoding="utf-8")
    (site / "sub.xml").write_text(
        f'<urlset><loc>{BASE}/b.html</loc></urlset>', encoding="utf-8")
    (site / "sitemap.xml").write_text(
        f'<sitemapindex><sitemap><loc>{BASE}/sub.xml</loc></sitemap>'
        f"</sitemapindex>", encoding="utf-8")
    payload = css.scan(site, site / "sitemap.xml")
    assert payload["locs"] == [f"{BASE}/b.html"]  # child page locs only
    # a.html orphan, b.html covered by child sitemap
    assert payload["by_kind"] == {"orphan_page": 1}
    assert payload["orphans"][0]["path"] == "a.html"


def test_t12_child_sitemap_missing(tmp_path):
    site = _mk(tmp_path, [], [], index_root="sitemapindex")
    (site / "sitemap.xml").write_text(
        f'<sitemapindex><sitemap><loc>{BASE}/ghost.xml</loc></sitemap>'
        f"</sitemapindex>", encoding="utf-8")
    payload = css.scan(site, site / "sitemap.xml")
    assert payload["by_kind"] == {"stale_sitemap_url": 1}
    assert payload["stale"][0]["detail"] == "child sitemap missing/unparsable"


def test_t13_parse_locs_api(tmp_path):
    site = _mk(tmp_path, ["a.html", "b.html"], ["a.html", "b.html"])
    text = (site / "sitemap.xml").read_text(encoding="utf-8")
    locs, tag = css.parse_locs(text)
    assert tag == "urlset"
    assert locs == [f"{BASE}/a.html", f"{BASE}/b.html"]  # document order


def test_t14_determinism_law(tmp_path):
    site = _mk(tmp_path, ["z-gone.html", "a-gone.html"],
               ["y-orphan.html", "b-orphan.html"])
    p1 = css.scan(site, site / "sitemap.xml")
    p2 = css.scan(site, site / "sitemap.xml")
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True)
    assert [v["path"] for v in p1["stale"]] == ["a-gone.html", "z-gone.html"]
    assert [v["path"] for v in p1["orphans"]] == ["b-orphan.html", "y-orphan.html"]


def test_t15_json_payload_shape(tmp_path, capsys):
    site = _mk(tmp_path, ["a.html"], ["a.html", "o.html"])
    rc = css.main(["--root", str(site), "--json"])
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert rc == 2
    assert set(payload) >= {"root", "sitemap", "locs", "files", "stale",
                            "orphans", "by_kind", "violation_count"}


def test_t16_read_only_law(tmp_path):
    site = _mk(tmp_path, ["a.html", "gone.html"], ["a.html", "o.html"])
    before = {p: (p.stat().st_mtime_ns, p.stat().st_size)
              for p in sorted(site.rglob("*")) if p.is_file()}
    css.scan(site, site / "sitemap.xml")
    css.main(["--root", str(site)])
    after = {p: (p.stat().st_mtime_ns, p.stat().st_size)
             for p in sorted(site.rglob("*")) if p.is_file()}
    assert before == after


def test_t17_live_portfolio_sitemap_parses():
    sm = REPO / "site" / "sitemap.xml"
    if not sm.is_file():
        return  # guarded: live pin only when the portfolio site exists
    payload = css.scan(REPO / "site", sm)
    assert len(payload["locs"]) >= 49
    assert len(payload["files"]) >= 49
    # every live violation must carry a well-formed shape
    for v in payload["stale"] + payload["orphans"]:
        assert v["kind"] in {"stale_sitemap_url", "orphan_page"}
        assert v["path"]


if __name__ == "__main__":
    import sys
    sys.exit(__import__("pytest").main([__file__, "-q"]))
