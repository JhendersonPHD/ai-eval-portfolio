#!/usr/bin/env python3
"""test_check_oss_hub_validation.py — targeted tests for the wave-232 unified
OSS hub verifier (scripts/check_oss_hub_validation.py).

Fixture-driven per violation kind (S1-S4, O1-O4, J1-J5) + live relation laws
for the real OSS hub surface (derived from the oss-suite-data.js island).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
SITE_BASE = "https://jonathonhendersonphd.com"


def _load():
    path = REPO / "scripts" / "check_oss_hub_validation.py"
    spec = importlib.util.spec_from_file_location(
        "check_oss_hub_validation_mod", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()
_MISSING = object()


def _ld(url: str, typ: str = "TechArticle") -> str:
    return ('<script type="application/ld+json">'
            + json.dumps({"@context": "https://schema.org", "@type": typ,
                          "name": "Fixture", "url": url})
            + "</script>")


def _page(title="Fixture Page", *, og_title=_MISSING, desc="Fixture description.",
          og_desc=_MISSING, url=None, jsonld=_MISSING, body="",
          extra_head="") -> str:
    ogt = title if og_title is _MISSING else og_title
    ogd = desc if og_desc is _MISSING else og_desc
    head = [f"<title>{title}</title>"]
    if ogt is not None:
        head.append(f'<meta property="og:title" content="{ogt}">')
    if ogd is not None:
        head.append(f'<meta property="og:description" content="{ogd}">')
    if desc is not None:
        head.append(f'<meta name="description" content="{desc}">')
    if extra_head:
        head.append(extra_head)
    if jsonld is _MISSING:
        if url is not None:
            head.append(_ld(url))
    elif jsonld is not None:
        head.append(jsonld)
    return ("<!doctype html>\n<html><head>\n" + "\n".join(head)
            + "\n</head><body>" + body + "</body></html>\n")


def _write_site(site: Path, pages: dict[str, str], *,
                locs: list[str] | None = None,
                island_tools: list[dict] | None = None,
                island_raw: str | None = None) -> Path:
    site.mkdir(parents=True, exist_ok=True)
    for rel, text in pages.items():
        p = site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    if island_raw is None:
        if island_tools is None:
            island_tools = [
                {"id": "t1", "explorers": [{"href": "hub-tool.html#sim"}]},
                {"id": "t2", "explorers": [{"href": "#g-t2"}]},
            ]
        island_raw = ("window.__OSS_SUITE__="
                      + json.dumps({"schema": "mm2.oss_suite_launcher/1",
                                    "tools": island_tools})
                      + ";")
    (site / "oss-suite-data.js").write_text(island_raw, encoding="utf-8")
    if locs is None:
        locs = [SITE_BASE + "/oss-tools-hub.html",
                SITE_BASE + "/hub-tool.html"]
    urls = "".join(f"<url><loc>{loc}</loc></url>" for loc in locs)
    (site / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + urls + "</urlset>", encoding="utf-8")
    return site


def _clean_site(tmp_path: Path) -> Path:
    hub = _page("OSS Hub", url=SITE_BASE + "/oss-tools-hub.html",
                body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    return _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool})


def _kinds(payload: dict) -> list[str]:
    return [f["kind"] for f in payload["findings"]]


def _by_kind(payload: dict, kind: str) -> list[dict]:
    return [f for f in payload["findings"] if f["kind"] == kind]


def test_clean_fixture_site_scans_clean(tmp_path):
    site = _clean_site(tmp_path)
    payload = MOD.scan(site)
    assert payload["findings"] == []
    assert payload["clean"] is True
    assert payload["pages_audited"] == 2
    assert payload["surface"] == ["hub-tool.html", "oss-tools-hub.html"]
    assert payload["anchors_checked"] == 2
    assert MOD.main(["--root", str(site), "--json"]) == 0


def test_sitemap_loc_missing_for_surface_page(tmp_path):
    hub = _page("OSS Hub", url=SITE_BASE + "/oss-tools-hub.html",
                body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool},
                       locs=[SITE_BASE + "/oss-tools-hub.html"])
    payload = MOD.scan(site)
    hits = _by_kind(payload, "sitemap_loc_missing")
    assert [f["file"] for f in hits] == ["hub-tool.html"]
    assert MOD.main(["--root", str(site)]) == 2


def test_sitemap_loc_for_absent_oss_page(tmp_path):
    site = _clean_site(tmp_path)
    sm = site / "sitemap.xml"
    sm.write_text(sm.read_text(encoding="utf-8").replace(
        "</urlset>",
        f"<url><loc>{SITE_BASE}/oss-ghost.html</loc></url></urlset>"),
        encoding="utf-8")
    payload = MOD.scan(site)
    hits = _by_kind(payload, "sitemap_loc_no_file")
    assert [f["file"] for f in hits] == ["oss-ghost.html"]


def test_missing_page_and_missing_anchor(tmp_path):
    hub = _page("OSS Hub", url=SITE_BASE + "/oss-tools-hub.html")
    tool = _page("Hub Tool", url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(
        tmp_path / "site",
        {"oss-tools-hub.html": hub, "hub-tool.html": tool},
        island_tools=[
            {"id": "t1", "explorers": [{"href": "hub-tool.html#sim"}]},
            {"id": "t2", "explorers": [{"href": "#g-t2"}]},
            {"id": "t3", "explorers": [{"href": "gone.html"}]},
        ])
    payload = MOD.scan(site)
    assert [f["file"] for f in _by_kind(payload, "page_missing")] == ["gone.html"]
    anchor_hits = _by_kind(payload, "anchor_missing")
    assert [(f["file"], "g-t2" in f["detail"]) for f in anchor_hits] == [
        ("oss-tools-hub.html", True)]


def test_og_title_mismatch_and_missing(tmp_path):
    hub = _page("OSS Hub", og_title="Different Hub", url=SITE_BASE + "/oss-tools-hub.html",
                body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", og_title=None, url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool})
    payload = MOD.scan(site)
    assert [f["file"] for f in _by_kind(payload, "og_title_mismatch")] == [
        "oss-tools-hub.html"]
    assert [f["file"] for f in _by_kind(payload, "og_title_missing")] == [
        "hub-tool.html"]


def test_og_description_mismatch_and_missing(tmp_path):
    hub = _page("OSS Hub", desc="Hub description", og_desc="Drifted description",
                url=SITE_BASE + "/oss-tools-hub.html", body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", og_desc=None, url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool})
    payload = MOD.scan(site)
    assert [f["file"] for f in _by_kind(payload, "og_description_mismatch")] == [
        "oss-tools-hub.html"]
    assert [f["file"] for f in _by_kind(payload, "og_description_missing")] == [
        "hub-tool.html"]


def test_og_norm_entity_and_whitespace_parity(tmp_path):
    hub = _page("A & B C", og_title="A &amp; B  C",
                desc="One — two", og_desc="One &mdash; two",
                url=SITE_BASE + "/oss-tools-hub.html", body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool})
    payload = MOD.scan(site)
    assert payload["findings"] == []


def test_jsonld_missing(tmp_path):
    hub = _page("OSS Hub", jsonld=None, body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool})
    payload = MOD.scan(site)
    assert [f["file"] for f in _by_kind(payload, "jsonld_missing")] == [
        "oss-tools-hub.html"]


def test_jsonld_invalid_json(tmp_path):
    hub = _page("OSS Hub", jsonld='<script type="application/ld+json">{bad json</script>',
                body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool})
    payload = MOD.scan(site)
    assert [f["file"] for f in _by_kind(payload, "jsonld_invalid")] == [
        "oss-tools-hub.html"]


def test_jsonld_context_missing(tmp_path):
    block = ('<script type="application/ld+json">'
             + json.dumps({"@type": "TechArticle", "name": "No ctx",
                           "url": SITE_BASE + "/oss-tools-hub.html"})
             + "</script>")
    hub = _page("OSS Hub", jsonld=block, body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool})
    payload = MOD.scan(site)
    assert [f["file"] for f in _by_kind(payload, "jsonld_context_missing")] == [
        "oss-tools-hub.html"]


def test_jsonld_type_missing(tmp_path):
    block = ('<script type="application/ld+json">'
             + json.dumps({"@context": "https://schema.org", "name": "No type",
                           "url": SITE_BASE + "/oss-tools-hub.html"})
             + "</script>")
    hub = _page("OSS Hub", jsonld=block, body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool})
    payload = MOD.scan(site)
    assert [f["file"] for f in _by_kind(payload, "jsonld_type_missing")] == [
        "oss-tools-hub.html"]


def test_jsonld_url_mismatch(tmp_path):
    hub = _page("OSS Hub",
                jsonld=_ld(SITE_BASE + "/wrong-page.html"),
                body='<div id="g-t2"></div>')
    tool = _page("Hub Tool", url=SITE_BASE + "/hub-tool.html",
                 body='<span id="sim"></span>')
    site = _write_site(tmp_path / "site",
                       {"oss-tools-hub.html": hub, "hub-tool.html": tool})
    payload = MOD.scan(site)
    hits = _by_kind(payload, "jsonld_url_mismatch")
    assert [f["file"] for f in hits] == ["oss-tools-hub.html"]
    assert "wrong-page.html" in hits[0]["detail"]


def test_page_outside_island_surface_is_ignored(tmp_path):
    site = _clean_site(tmp_path)
    (site / "extra-page.html").write_text(
        _page("No meta", og_title="Mismatch", og_desc="Drift", jsonld=None,
              url=None),
        encoding="utf-8")
    payload = MOD.scan(site)
    assert payload["findings"] == []
    assert "extra-page.html" not in payload["surface"]


def test_bad_input_returns_rc_1(tmp_path):
    site = _clean_site(tmp_path)
    with pytest.raises(MOD.BadInput):
        MOD.scan(site, Path(site) / "nope.xml")
    (site / "oss-suite-data.js").write_text("window.__OSS_SUITE__={not json",
                                            encoding="utf-8")
    with pytest.raises(MOD.BadInput):
        MOD.scan(site)
    assert MOD.main(["--root", str(site)]) == 1


def test_live_oss_hub_surface_and_anchors_resolve():
    """Live law: every surface page derived from the island exists, every
    island anchor resolves, every surface canonical is in sitemap <loc>."""
    data = MOD.load_island(SITE)
    surface = MOD.surface_from_island(data)
    locs = MOD.load_sitemap_locs(SITE / "sitemap.xml")
    assert surface["tools"] > 0
    texts = {}
    for rel in surface["targets"]:
        path = SITE / rel
        assert path.is_file(), f"surface page missing on disk: {rel}"
        texts[rel] = path.read_text(encoding="utf-8", errors="replace")
        assert MOD.expected_canonical(rel) in locs, (
            f"surface canonical absent from sitemap: {rel}")
    for target, frag in surface["anchors"]:
        assert f'id="{frag}"' in texts[target] or f"id='{frag}'" in texts[target], (
            f"island anchor #{frag} missing in {target}")
