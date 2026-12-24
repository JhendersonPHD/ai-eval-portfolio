#!/usr/bin/env python3
"""test_check_jsonld_inventory.py — targeted pins for
scripts/check_jsonld_inventory.py (W246).

One fixture per law on tmp_path only (never a full-tree copy), plus live
read-only ties asserting DERIVED invariants over the real site (never a
frozen count) and the fail-closed rc contract.

Run: /usr/bin/python3 -m pytest test_check_jsonld_inventory.py -q
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_jsonld_inventory.py"
SITE = REPO / "site"
sys.path.insert(0, str(REPO / "scripts"))

import check_jsonld_inventory as mod  # noqa: E402


def _page(site: Path, name: str, blocks, *, html=True) -> None:
    p = site / name
    p.parent.mkdir(parents=True, exist_ok=True)
    if blocks is None:
        body = "<p>no structured data</p>"
    elif isinstance(blocks, str):  # raw broken body
        body = f"<script type=\"application/ld+json\">{blocks}</script>"
    else:
        body = "".join(
            f"<script type=\"application/ld+json\">"
            f"{json.dumps(b)}</script>\n" for b in blocks)
    if html:
        body = f"<!doctype html><html><head><title>{name}</title></head><body>{body}</body></html>"
    p.write_text(body, encoding="utf-8")


def test_flat_blocks_inventory(tmp_path):
    site = tmp_path / "s"
    _page(site, "a.html", [{"@type": "WebSite", "name": "Home"},
                           {"@type": "Person", "@id": "#me", "name": "J H"}])
    payload = mod.inventory_site(site)
    assert payload["pages_scanned"] == 1
    assert payload["ld_blocks"] == 2 and payload["nodes"] == 2
    assert payload["clean"] and payload["parse_errors"] == []
    rows = payload["rows"]
    assert [r["types"] for r in rows] == [["WebSite"], ["Person"]]
    assert rows[1]["id"] == "#me" and rows[1]["name"] == "J H"
    roll = {t["type"]: t for t in payload["type_rollup"]}
    assert roll["WebSite"]["nodes"] == 1 and roll["Person"]["pages"] == ["a.html"]


def test_graph_container_and_list_type(tmp_path):
    site = tmp_path / "s"
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": ["VideoObject", "CreativeWork"], "name": "Clip",
         "@graph": [{"@type": "Thumbnail", "name": "thumb"}]},
        {"@type": "WebPage"},
    ]}
    _page(site, "g.html", [graph])
    payload = mod.inventory_site(site)
    assert payload["nodes"] == 3  # pure container itself skipped
    paths = {r["path"] for r in payload["rows"]}
    assert "$.@graph[0]" in paths and "$.@graph[0].@graph[0]" in paths
    multi = [r for r in payload["rows"] if len(r["types"]) == 2][0]
    assert multi["types"] == ["VideoObject", "CreativeWork"]


def test_array_form_block(tmp_path):
    site = tmp_path / "s"
    _page(site, "arr.html", [[{"@type": "FAQPage"}, {"@type": "HowTo"}]])
    payload = mod.inventory_site(site)
    # a top-level list block: both items listed, block counted once
    assert payload["ld_blocks"] == 1 and payload["nodes"] == 2
    assert sorted(t["type"] for t in payload["type_rollup"]) == ["FAQPage", "HowTo"]


def test_node_without_type_recorded(tmp_path):
    site = tmp_path / "s"
    _page(site, "t.html", [{"name": "orphan node"}])
    payload = mod.inventory_site(site)
    assert payload["rows"][0]["types"] == []
    assert payload["type_rollup"][0]["type"] == "(no @type)"


def test_parse_error_rows_and_rc(tmp_path):
    site = tmp_path / "s"
    _page(site, "ok.html", [{"@type": "WebSite", "name": "x"}])
    _page(site, "bad.html", "{ this is not json ")
    payload = mod.inventory_site(site)
    assert not payload["clean"]
    errs = payload["parse_errors"]
    assert len(errs) == 1 and errs[0]["page"] == "bad.html"
    assert errs[0]["kind"] == "parse_error" and errs[0]["line"] > 0
    assert payload["pages_scanned"] == 2  # broken page still listed


def test_fragments_skipped_unless_included(tmp_path):
    site = tmp_path / "s"
    _page(site, "frag.html", [{"@type": "Thing", "name": "x"}], html=False)
    assert mod.inventory_site(site)["pages_scanned"] == 0
    payload = mod.inventory_site(site, skip_fragments=False)
    assert payload["pages_scanned"] == 1 and payload["nodes"] == 1


def test_pages_without_ld_listed(tmp_path):
    site = tmp_path / "s"
    _page(site, "nold.html", None)
    payload = mod.inventory_site(site)
    assert payload["pages_without_ld"] == ["nold.html"]
    assert payload["pages"][0]["blocks"] == 0 and payload["nodes"] == 0


def test_name_excerpt_and_cell_escapes(tmp_path):
    assert mod._excerpt({"name": "a" * 80}) == "a" * 60 + "…"
    assert mod._excerpt({"headline": "H", "name": " "}) == "H"
    assert mod._excerpt({"title": "T"}) == "T"
    assert mod._excerpt({}) == ""
    assert mod._cell("a|b\nc") == "a\\|b c"


def test_md_render_sections(tmp_path):
    site = tmp_path / "s"
    _page(site, "a.html", [{"@type": "WebSite", "name": "x"}])
    _page(site, "bad.html", "oops {")
    payload = mod.inventory_site(site)
    md = mod.render_md(payload)
    for needle in ("# JSON-LD structured-data inventory", "## Pages",
                   "## Nodes", "## Type rollup",
                   "## Parse errors (fail-closed)", "**parse errors: 1**"):
        assert needle in md, needle
    assert "| `a.html` | 1 | 1 | WebSite |" in md


def test_main_rc_and_out(tmp_path):
    site = tmp_path / "s"
    _page(site, "a.html", [{"@type": "WebSite", "name": "x"}])
    out = tmp_path / "inv.md"
    assert mod.main(["--site-root", str(site), "--quiet",
                     "--out", str(out)]) == 0
    assert "# JSON-LD structured-data inventory" in out.read_text()
    _page(site, "bad.html", "{ nope")
    assert mod.main(["--site-root", str(site), "--quiet"]) == 1
    assert mod.main(["--site-root", str(tmp_path / "missing")]) == 2


def test_determinism(tmp_path):
    site = tmp_path / "s"
    _page(site, "b.html", [{"@type": "Person", "name": "p2"}])
    _page(site, "a.html", [{"@type": "WebSite", "@graph": None}])
    p1 = json.dumps(mod.inventory_site(site), sort_keys=True)
    p2 = json.dumps(mod.inventory_site(site), sort_keys=True)
    assert p1 == p2


def test_page_glob_subtree(tmp_path):
    site = tmp_path / "s"
    _page(site, "sub/deep.html", [{"@type": "Thing", "name": "x"}])
    payload = mod.inventory_site(site)  # default **/*.html
    assert payload["pages"][0]["page"] == "sub/deep.html"
    flat = mod.inventory_site(site, page_glob="*.html")
    assert flat["pages_scanned"] == 0


def test_live_site_derived_invariants():
    payload = mod.inventory_site(SITE)
    assert payload["schema"] == mod.SCHEMA
    assert payload["pages_scanned"] > 0
    assert payload["ld_blocks"] > 0 and payload["nodes"] >= payload["ld_blocks"]
    assert payload["clean"], payload["parse_errors"][:3]
    assert payload["nodes"] == len(payload["rows"])
    assert sum(t["nodes"] for t in payload["type_rollup"]) >= payload["nodes"]
    listed = [p["page"] for p in payload["pages"]]
    assert listed == sorted(listed)
    assert {r["page"] for r in payload["rows"]} <= set(listed)
    from collections import Counter
    per = Counter(r["page"] for r in payload["rows"])
    for p in payload["pages"]:
        assert p["nodes"] == per.get(p["page"], 0)
    assert (SITE / "index.html").is_file()
    idx = [p for p in payload["pages"] if p["page"] == "index.html"]
    assert idx and idx[0]["nodes"] > 0


def test_live_site_types_are_strings():
    payload = mod.inventory_site(SITE)
    for r in payload["rows"]:
        assert isinstance(r["types"], list)
        assert all(isinstance(t, str) for t in r["types"])
