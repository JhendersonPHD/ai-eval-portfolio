#!/usr/bin/env python3
"""test_bundle_cdn_pins.py — targeted tests for the wave-234 deterministic
bundle-size & zero-CDN verifier (scripts/check_bundle_and_cdn.py).

Fixture-driven red/green pins per law (B1 external_subresource,
B2 bundle_over_budget, B3 page_bundle_over_budget, B4 missing_local_bundle,
B5 duplicate_bundle_bytes) + determinism + live-site relation laws on the
real site tree. tmp_path only; the live laws are read-only.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"


def _load():
    path = REPO / "scripts" / "check_bundle_and_cdn.py"
    spec = importlib.util.spec_from_file_location("check_bundle_and_cdn_mod",
                                                  path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()
BASE = "https://jonathonhendersonphd.com"


def _page(site: Path, name: str, body: str) -> Path:
    p = site / name
    p.write_text(f"<html><head>{body}</head><body></body></html>",
                 encoding="utf-8")
    return p


def _bundle(site: Path, name: str, kb: int) -> Path:
    f = site / name
    f.write_bytes(b"x" * (kb * 1024))
    return f


def _rules(report: dict) -> list[str]:
    return [v["rule"] for v in report["violations"]]


# ---------- B1 zero-CDN ----------

def test_b1_flags_external_script_and_stylesheet(tmp_path):
    _page(tmp_path, "a.html",
          '<script src="https://cdn.example.com/analytics.js"></script>'
          '<link rel="stylesheet" href="https://fonts.example.com/f.css">')
    rep = MOD.audit(tmp_path)
    ext = [v for v in rep["violations"] if v["rule"] == "external_subresource"]
    assert len(ext) == 2
    assert {v["detail"].split("host=")[1].split(" ")[0] for v in ext} == \
        {"cdn.example.com", "fonts.example.com"}


def test_b1_exempts_same_host_absolute_and_editorial_links(tmp_path):
    _page(tmp_path, "a.html",
          f'<script src="{BASE}/app.js"></script>'
          '<a href="https://github.com/jonathonh">repo</a>'
          '<link rel="canonical" href="https://jonathonhendersonphd.com/a">')
    rep = MOD.audit(tmp_path)
    assert "external_subresource" not in _rules(rep)


def test_b1_protocol_relative_and_allow_host(tmp_path):
    _page(tmp_path, "a.html", '<img src="//cdn.example.com/x.png">')
    assert "external_subresource" in _rules(MOD.audit(tmp_path))
    rep = MOD.audit(tmp_path, allowed_hosts={"cdn.example.com"})
    assert "external_subresource" not in _rules(rep)


def test_b1_data_and_fragment_refs_are_not_subresources(tmp_path):
    _page(tmp_path, "a.html",
          '<img src="data:image/png;base64,AAA"><a href="#top">t</a>'
          '<script src="/local.js"></script>')
    rep = MOD.audit(tmp_path)
    assert "external_subresource" not in _rules(rep)
    # the local.js ref is dangling here -> B4, proving the ref parsed
    assert "missing_local_bundle" in _rules(rep)


# ---------- B1 bypass classes (adversary-check 2026-12-23) ----------

def test_b1_srcset_and_poster_and_style_url(tmp_path):
    _page(tmp_path, "a.html",
          '<img srcset="https://cdn.example.com/a.png 1x,'
          'https://cdn.example.com/b.png 2x" src="https://cdn.example.com/a.png">'
          '<video poster="//poster.example.com/p.jpg"></video>'
          '<style>.x{background:url("https://bg.example.com/i.png")}'
          '@import url(https://fonts.example.com/f.css);}</style>')
    rep = MOD.audit(tmp_path)
    ext = {v["ref"] for v in rep["violations"]
           if v["rule"] == "external_subresource"}
    assert "https://cdn.example.com/b.png" in ext   # 2x descriptor stripped
    assert "//poster.example.com/p.jpg" in ext      # protocol-relative poster
    assert "https://bg.example.com/i.png" in ext    # style-block url()
    assert "https://fonts.example.com/f.css" in ext  # @import bare url()


def test_b1_css_file_on_disk_url_import(tmp_path):
    f = tmp_path / "a.css"
    f.write_text('@import url("https://evil.example/x.css");\n'
                 '.a{background:url(https://evil.example/y.png)}\n'
                 '.b{background:url(local.png)}\n', encoding="utf-8")
    _page(tmp_path, "p.html", '<link rel="stylesheet" href="a.css">')
    rep = MOD.audit(tmp_path)
    v = {(x["file"], x["ref"]) for x in rep["violations"]
         if x["rule"] == "external_subresource"}
    assert v == {("a.css", "https://evil.example/x.css"),
                 ("a.css", "https://evil.example/y.png")}


# ---------- B2 per-file budget ----------

def test_b2_oversized_bundle(tmp_path):
    _bundle(tmp_path, "big.js", 10)
    _bundle(tmp_path, "ok.js", 1)
    _page(tmp_path, "a.html", "")
    rep = MOD.audit(tmp_path, max_asset_kb=5)
    v = [v for v in rep["violations"] if v["rule"] == "bundle_over_budget"]
    assert len(v) == 1 and v[0]["file"] == "big.js"
    rep2 = MOD.audit(tmp_path, max_asset_kb=20)
    assert "bundle_over_budget" not in _rules(rep2)


# ---------- B3 page budget ----------

def test_b3_page_total_and_query_strip(tmp_path):
    _bundle(tmp_path, "a.js", 4)
    _bundle(tmp_path, "b.css", 4)
    _page(tmp_path, "p.html", '<script src="a.js"></script>'
          '<script src="./sub/../b.css?v=3"></script>')
    rep = MOD.audit(tmp_path, max_page_kb=6, max_asset_kb=100,
                    max_total_kb=100)
    v = [v for v in rep["violations"]
         if v["rule"] == "page_bundle_over_budget"]
    assert len(v) == 1 and "8192 bytes" in v[0]["detail"]
    rep2 = MOD.audit(tmp_path, max_page_kb=10, max_asset_kb=100,
                     max_total_kb=100)
    assert "page_bundle_over_budget" not in _rules(rep2)


# ---------- B4 missing bundle ----------

def test_b4_missing_and_present(tmp_path):
    _bundle(tmp_path, "here.js", 1)
    _page(tmp_path, "p.html", '<script src="here.js"></script>'
          '<script src="gone.js"></script>')
    rep = MOD.audit(tmp_path, max_total_kb=100)
    v = [v for v in rep["violations"] if v["rule"] == "missing_local_bundle"]
    assert len(v) == 1 and v[0]["ref"] == "gone.js"


# ---------- B5 site ratchet ----------

def test_b5_total_ratchet(tmp_path):
    _bundle(tmp_path, "a.js", 3)
    _bundle(tmp_path, "b.js", 3)
    _page(tmp_path, "p.html", "")
    rep = MOD.audit(tmp_path, max_asset_kb=10, max_page_kb=10,
                    max_total_kb=5)
    v = [v for v in rep["violations"] if v["rule"] == "duplicate_bundle_bytes"]
    assert len(v) == 1 and "6144 bytes" in v[0]["detail"]


# ---------- determinism ----------

def test_audit_is_deterministic(tmp_path):
    _bundle(tmp_path, "big.js", 10)
    _page(tmp_path, "z.html", '<script src="big.js"></script>'
          '<script src="https://cdn.example.com/x.js"></script>')
    a = json.dumps(MOD.audit(tmp_path, max_asset_kb=5), sort_keys=True)
    b = json.dumps(MOD.audit(tmp_path, max_asset_kb=5), sort_keys=True)
    assert a == b
    rep = MOD.audit(tmp_path, max_asset_kb=5)
    assert rep["violations"] == sorted(
        rep["violations"], key=lambda v: (v["rule"], v["file"], v["ref"]))


# ---------- live site relation laws ----------

LIVE = MOD.audit(SITE)


def test_live_zero_cdn_holds():
    """The air-gap claim: no page fetches a subresource off-origin."""
    assert LIVE["violation_counts"].get("external_subresource", 0) == 0, \
        LIVE["violations"]


def test_live_all_laws_clean():
    non_budget = [
        v for v in LIVE["violations"]
        if v["rule"] not in {"bundle_over_budget", "duplicate_bundle_bytes"}
    ]
    assert non_budget == [], non_budget


def test_live_scanned_the_real_surface():
    assert LIVE["pages_scanned"] == len(list(SITE.rglob("*.html")))
    assert LIVE["bundles_on_disk"] == len(
        list(SITE.rglob("*.css")) + list(SITE.rglob("*.js")))
    assert LIVE["bundles_on_disk"] > 0 and LIVE["pages_scanned"] > 0


def test_live_referenced_bundles_resolve():
    # B4 empty on live implies every local css/js ref resolves
    assert LIVE["violation_counts"].get("missing_local_bundle", 0) == 0
    assert LIVE["referenced_bundles"] > 0


# ---------- CLI ----------

def test_cli_rc_law(tmp_path):
    _page(tmp_path, "bad.html",
          '<script src="https://evil.example/x.js"></script>')
    assert MOD.main(["--site", str(tmp_path)]) == 1
    _bundle(tmp_path, "x.js", 1)
    _page(tmp_path, "clean.html", '<script src="x.js"></script>')
    assert MOD.main(["--site", str(tmp_path), "--files",
                     str(tmp_path / "clean.html")]) == 0
    assert MOD.main(["--site", str(tmp_path / "nope")]) == 2
