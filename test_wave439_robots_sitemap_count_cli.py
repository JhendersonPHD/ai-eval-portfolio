#!/usr/bin/env python3
"""test_wave439_robots_sitemap_count_cli.py — W439 pins for
``scripts/robots_sitemap_count_cli.py``.

Five targeted laws over tmp_path fixtures (no repo crawl):
T1 InputLaw rc-2 family (missing root / missing sitemap / zero locs /
   zero pages).
T2 clean parity rc 0 (every loc on disk, every page registered; counts +
   CLEAN verdict in the sheet).
T3 exact R1 law + A1 advisory rc-neutrality (stale loc -> finding;
   off-host loc -> advisory only).
T4 exact R2 + R3 laws + determinism (unregistered page and duplicate
   <loc> findings; payload + render_md byte-equal across runs; findings
   sorted by law).
T5 outputs schema parity (--md-out / --json-out writes, schema string,
   summary totals internally consistent, Markdown counts table).
"""
from __future__ import annotations

import json
from importlib import util
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parent / "scripts" / "robots_sitemap_count_cli.py"


def _load_cli():
    spec = util.spec_from_file_location("robots_sitemap_count_cli", CLI)
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cli = _load_cli()

BASE = "https://ex.com"


def _site(root: Path, *pages: str) -> Path:
    site = root / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name in pages:
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"<!doctype html><title>{name}</title>\n",
                     encoding="utf-8")
    return site


def _sitemap(site: Path, *locs: str) -> Path:
    entries = "".join(f"<url><loc>{l}</loc></url>" for l in locs)
    sp = site / "sitemap.xml"
    sp.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{entries}</urlset>\n",
        encoding="utf-8")
    return sp


def _run(site: Path, *extra: str):
    return cli.main(["--root", str(site), "--base-url", BASE, *extra])


def test_t1_inputlaw_rc2(tmp_path: Path):
    assert _run(tmp_path / "nope") == 2  # missing root
    site = _site(tmp_path, "index.html")
    assert _run(site, "--sitemap", str(tmp_path / "gone.xml")) == 2
    empty = _site(tmp_path / "empty", "index.html")
    _sitemap(empty)  # zero <loc>
    assert _run(empty) == 2
    nopages = tmp_path / "nopages"
    nopages.mkdir()
    _sitemap(nopages, f"{BASE}/index.html")
    assert _run(nopages) == 2


def test_t2_clean_parity_rc0(tmp_path: Path):
    site = _site(tmp_path, "index.html", "about.html")
    _sitemap(site, f"{BASE}/", f"{BASE}/about.html")
    assert _run(site) == 0
    payload = cli.summarize(site, site / "sitemap.xml", BASE)
    s = payload["summary"]
    assert s["sitemap_locs"] == 2 and s["sitemap_unique_locs"] == 2
    assert s["local_pages"] == 2 and s["matched"] == 2
    assert s["findings"] == 0 and s["advisories"] == 0
    assert s["clean"] is True
    assert "verdict: CLEAN" in cli.render_md(payload, "T")
    # trailing-slash loc maps to index.html (T2 proves the mapping law)
    assert cli._loc_to_rel(f"{BASE}/") == "index.html"
    assert cli._loc_to_rel(f"{BASE}/case-studies/x.html") == "case-studies/x.html"

def test_t3_r1_missing_and_a1_host_advisory(tmp_path: Path):
    site = _site(tmp_path, "index.html", "elsewhere.html")
    _sitemap(site, f"{BASE}/index.html", f"{BASE}/ghost.html",
             "https://other.example/elsewhere.html")
    assert _run(site) == 1  # rc 1 driven by the single R1 finding
    payload = cli.summarize(site, site / "sitemap.xml", BASE)
    s = payload["summary"]
    assert s["sitemap_loc_missing_on_disk"] == 1
    by_law = {f["law"] for f in payload["findings"]}
    assert by_law == {"sitemap_loc_missing_on_disk"}
    # A1: off-host loc is an advisory ONLY (rc-neutral; not in findings)
    assert s["advisories"] == 1
    assert payload["advisories"][0]["law"] == "sitemap_host_mismatch"
    assert payload["advisories"][0]["host"] == "other.example"
    ghost = [f for f in payload["findings"]
             if f["law"] == "sitemap_loc_missing_on_disk"][0]
    assert ghost["loc"] == f"{BASE}/ghost.html" and ghost["page"] == "ghost.html"

def test_t4_r2_r3_and_determinism(tmp_path: Path):
    site = _site(tmp_path, "index.html", "about.html", "secret.html")
    _sitemap(site, f"{BASE}/index.html", f"{BASE}/about.html",
             f"{BASE}/about.html")  # duplicate loc; secret.html unregistered
    assert _run(site) == 1
    p1 = cli.summarize(site, site / "sitemap.xml", BASE)
    p2 = cli.summarize(site, site / "sitemap.xml", BASE)
    assert p1 == p2
    assert cli.render_md(p1, "T") == cli.render_md(p2, "T")
    s = p1["summary"]
    assert s["sitemap_duplicate_locs"] == 1
    assert s["page_not_in_sitemap"] == 1
    assert s["by_law"] == {"page_not_in_sitemap": 1,
                           "sitemap_duplicate_loc": 1}
    laws = [f["law"] for f in p1["findings"]]
    assert laws == sorted(laws)  # deterministic sort
    r2 = [f for f in p1["findings"] if f["law"] == "page_not_in_sitemap"]
    assert len(r2) == 1 and r2[0]["page"] == "secret.html"
    dup = [f for f in p1["findings"]
           if f["law"] == "sitemap_duplicate_loc"][0]
    assert dup["loc"] == f"{BASE}/about.html"


def test_t5_outputs_schema_parity(tmp_path: Path):
    site = _site(tmp_path, "index.html", "orphan.html")
    _sitemap(site, f"{BASE}/index.html")
    md_out = tmp_path / "sheet.md"
    json_out = tmp_path / "sheet.json"
    assert _run(site, "--md-out", str(md_out), "--json-out",
                str(json_out)) == 1
    md = md_out.read_text(encoding="utf-8")
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/robots-sitemap-count/v1"
    s = payload["summary"]
    # totals consistency: unique locs = matched + missing-on-disk
    assert (s["sitemap_unique_locs"]
            == s["matched"] + s["sitemap_loc_missing_on_disk"])
    # local pages = matched + unregistered
    assert s["local_pages"] == s["matched"] + s["page_not_in_sitemap"]
    assert "|page_not_in_sitemap|1|" in md
    assert "|local_pages|2|" in md
    assert "verdict: FINDINGS" in md
    assert payload["unregistered_pages"] == ["orphan.html"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
