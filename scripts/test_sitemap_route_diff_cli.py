#!/usr/bin/env python3
"""Offline pytest pins for sitemap_route_diff_cli.py (W477).

Tiny tmp_path fixtures only: no network, no clock, no shared repo state.
Run: /usr/bin/python3 -m pytest --noconftest -q -p no:cacheprovider \
       scripts/test_sitemap_route_diff_cli.py
"""
from __future__ import annotations

import json
from pathlib import Path


from sitemap_route_diff_cli import (LAW_LABELS, Entry, classify, loc_parts,
                                    main, parse_locs, route_id, scan)

BASE = "https://jonathonhendersonphd.com"


def site(tmp_path: Path, pages: list, sitemap_locs: list) -> Path:
    root = tmp_path / "site"
    for rel in pages:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("<html><body>x</body></html>\n", encoding="utf-8")
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc in sitemap_locs:
        xml.append(f"  <url><loc>{loc}</loc></url>")
    xml.append("</urlset>")
    root.mkdir(parents=True, exist_ok=True)
    (root / "sitemap.xml").write_text("\n".join(xml) + "\n", encoding="utf-8")
    return root


# ---- route_id normalization -------------------------------------------------

def test_route_id_folds_ext_slash_case():
    assert route_id("/index.html") == "index"
    assert route_id("/") == "index"
    assert route_id("") == "index"
    assert route_id("/Case.HTML") == "case"
    assert route_id("/a//") == "a"
    assert route_id("case-studies/r2.html") == "case-studies/r2"
    assert route_id("/dir/x/index.html") == "dir/x"       # dir index folds to dir


def test_route_id_unquotes():
    assert route_id("/a%20b.html") == "a b"


# ---- loc_parts --------------------------------------------------------------

def test_loc_parts_absolute_ok():
    path, rid, err = loc_parts(f"{BASE}/rag.html?x=1#y")
    assert (path, rid, err) == ("/rag.html", "rag", "")


def test_loc_parts_relative_and_http():
    assert loc_parts("/rag.html")[2].startswith("relative")
    assert "http" in loc_parts("http://x.com/a.html")[2]
    assert loc_parts("")[2] == "empty <loc>"


# ---- classify ---------------------------------------------------------------

def test_classify_bands():
    assert classify("print-checklist.html") == "print"
    assert classify("page.html") == "scratch"
    assert classify("rag-fuzz-multiturn-demo.html") == "demo"
    assert classify("oss-tools/status.html") == "utility"
    assert classify("oss-tools/kv-slo-bench/README.html") == "deep-dive"
    assert classify("case-studies/agent-eval.html") == "canonical"
    assert classify("index.html") == "canonical"


# ---- scan: the diff directions ----------------------------------------------

def test_clean_fixture_no_findings(tmp_path):
    root = site(tmp_path, ["index.html", "rag.html"], [f"{BASE}/", f"{BASE}/rag.html"])
    findings, stats = scan(root, (root / "sitemap.xml").read_text())
    assert findings == []
    assert (stats["severe"], stats["advisory"]) == (0, 0)
    assert stats["pages"] == 2


def test_c5_orphan_severe_for_canonical(tmp_path):
    root = site(tmp_path, ["index.html", "flagship.html"], [f"{BASE}/"])
    findings, stats = scan(root, (root / "sitemap.xml").read_text())
    ks = [(f["kind"], f["severity"]) for f in findings]
    assert ks == [("C5", "SEVERE")]
    assert findings[0]["page"] == "flagship.html"
    assert stats["orphans"] == 1


def test_c5_demo_orphan_is_advisory_only(tmp_path):
    root = site(tmp_path, ["index.html", "x-demo.html"], [f"{BASE}/"])
    findings, stats = scan(root, (root / "sitemap.xml").read_text())
    assert [f["severity"] for f in findings] == ["ADVISORY"]
    assert stats["severe"] == 0
    rc = main(["--site-root", str(root), "--quiet",
               "--md", str(tmp_path / "m.md"), "--json", str(tmp_path / "m.json")])
    assert rc == 0  # advisory never trips rc
    rc2 = main(["--site-root", str(root), "--quiet", "--advisory-as-error",
                "--md", str(tmp_path / "m.md"), "--json", str(tmp_path / "m.json")])
    assert rc2 == 1


def test_c1_phantom_without_sibling(tmp_path):
    root = site(tmp_path, ["index.html"], [f"{BASE}/", f"{BASE}/gone.html"])
    findings, _ = scan(root, (root / "sitemap.xml").read_text())
    assert [(f["kind"], f.get("loc")) for f in findings] == \
        [("C1", f"{BASE}/gone.html")]


def test_c2_move_pair_single_finding(tmp_path):
    # page moved: sitemap still says /old/keep.html; the file lives at /new/keep.html
    root = site(tmp_path, ["index.html", "new/keep.html"],
                [f"{BASE}/", f"{BASE}/old/keep.html"])
    findings, stats = scan(root, (root / "sitemap.xml").read_text())
    kinds = [f["kind"] for f in findings]
    assert kinds == ["C2"]
    f = findings[0]
    assert "old/keep.html" in f["loc"] and f["file"] == "new/keep.html"
    # the raw-string W175 tool would emit stale+orphan (2 rows) — ours is 1
    assert stats["findings"] == 1


def test_c3_dir_form_without_index(tmp_path):
    # raw Pages server: /oss-tools/tool/ has no index.html => hard 404
    root = site(tmp_path, ["index.html", "oss-tools/tool/README.md"],
                [f"{BASE}/", f"{BASE}/oss-tools/tool/"])
    findings, _ = scan(root, (root / "sitemap.xml").read_text())
    assert [f["kind"] for f in findings] == ["C3"]
    assert findings[0]["route"] == "oss-tools/tool"


def test_c3_not_fired_when_dir_index_exists(tmp_path):
    root = site(tmp_path, ["index.html", "docs/tool/index.html"],
                [f"{BASE}/", f"{BASE}/docs/tool/"])
    findings, stats = scan(root, (root / "sitemap.xml").read_text())
    assert findings == []
    assert stats["pages"] == 2


def test_c4_dual_spelling(tmp_path):
    root = site(tmp_path, ["index.html", "rag.html"],
                [f"{BASE}/", f"{BASE}/rag.html", f"{BASE}/rag/"])
    findings, _ = scan(root, (root / "sitemap.xml").read_text())
    c4 = [f for f in findings if f["kind"] == "C4"]
    assert len(c4) == 1
    assert c4[0]["forms"] == ["/rag.html", "/rag/"]  # sorted: '.' < '/'
    # on the raw Pages wire the dir form 404s (route covered, literal not)
    assert [f["kind"] for f in findings if f.get("loc") == f"{BASE}/rag/"] == ["C3"]


def test_malformed_loc_is_c1(tmp_path):
    root = site(tmp_path, ["index.html"], [f"{BASE}/"])
    bad = root / "sitemap.xml"
    txt = bad.read_text()
    bad.write_text(txt.replace(f"<loc>{BASE}/</loc>",
                               "<loc>/relative.html</loc>"), encoding="utf-8")
    findings, _ = scan(root, txt.replace(f"<loc>{BASE}/</loc>",
                                         "<loc>/relative.html</loc>"))
    # malformed loc -> C1; and since it was the ONLY loc, index is orphaned -> C5
    assert [(f["kind"], f["severity"]) for f in findings] == [("C1", "SEVERE"), ("C5", "SEVERE")]
    assert "relative" in findings[0]["detail"]


def test_hidden_dirs_skipped_both_sides(tmp_path):
    root = site(tmp_path, ["index.html", ".vendored/secret.html"], [f"{BASE}/"])
    findings, stats = scan(root, (root / "sitemap.xml").read_text())
    assert findings == []
    assert stats["pages"] == 1


# ---- determinism + report shape ---------------------------------------------

def test_scan_deterministic_and_sorted(tmp_path):
    root = site(tmp_path,
                ["index.html", "b.html", "a-demo.html", "print-checklist.html"],
                [f"{BASE}/", f"{BASE}/ghost.html"])
    f1, s1 = scan(root, (root / "sitemap.xml").read_text())
    f2, s2 = scan(root, (root / "sitemap.xml").read_text())
    assert f1 == f2 and s1 == s2
    keys = [(f["kind"], f.get("loc", "") or f.get("page", "")) for f in f1]
    assert keys == sorted(keys)


def test_render_md_and_json_outputs(tmp_path):
    root = site(tmp_path, ["index.html", "flagship.html"], [f"{BASE}/"])
    out_md, out_js = tmp_path / "r.md", tmp_path / "r.json"
    rc = main(["--site-root", str(root), "--quiet",
               "--md", str(out_md), "--json", str(out_js)])
    assert rc == 1  # SEVERE orphan
    md = out_md.read_text()
    assert "# Sitemap route-coverage diff" in md
    assert "C5|SEVERE|flagship.html" in md
    js = json.loads(out_js.read_text())
    assert js["stats"]["schema"] == "l3-portfolio/sitemap-route-diff/v1"
    assert js["findings"][0]["law"] == LAW_LABELS["C5"]


def test_main_rc_matrix(tmp_path):
    clean = site(tmp_path / "c", ["index.html"], [f"{BASE}/"])
    dirty = site(tmp_path / "d", ["index.html", "flag.html"], [f"{BASE}/"])
    noxml = tmp_path / "n"
    noxml.mkdir()
    (noxml / "index.html").write_text("<html/>")
    a = dict(md=str(tmp_path / "a.md"), js=str(tmp_path / "a.json"))
    assert main(["--site-root", str(clean), "--quiet",
                 "--md", a["md"], "--json", a["js"]]) == 0
    assert main(["--site-root", str(dirty), "--quiet",
                 "--md", a["md"], "--json", a["js"]]) == 1
    assert main(["--site-root", str(noxml), "--quiet",
                 "--md", a["md"], "--json", a["js"]]) == 2   # zero locs
    assert main(["--site-root", str(tmp_path / "missing"), "--quiet",
                 "--md", a["md"], "--json", a["js"]]) == 2   # root missing


def test_parse_locs_entry_shape(tmp_path):
    root = site(tmp_path, ["index.html"], [f"{BASE}/a.html", f"{BASE}/b.html"])
    es = parse_locs((root / "sitemap.xml").read_text())
    assert [e.rid for e in es] == ["a", "b"]
    assert all(isinstance(e, Entry) for e in es)


def test_census_buckets(tmp_path):
    root = site(tmp_path, ["index.html", "case-studies/x.html",
                           "case-studies/y.html", "oss-tools/t/p.html"],
                [f"{BASE}/", f"{BASE}/case-studies/x.html",
                 f"{BASE}/case-studies/y.html", f"{BASE}/oss-tools/t/p.html"])
    _, stats = scan(root, (root / "sitemap.xml").read_text())
    assert stats["buckets"] == {"(top-level)": 1, "case-studies": 2, "oss-tools": 1}
    assert stats["routes_announced"] == 4
