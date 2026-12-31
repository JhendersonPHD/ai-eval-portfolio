#!/usr/bin/env python3
"""Offline tests for port_preload_hint_audit_cli (W466). tmp_path fixtures only.
No network, no clock, no site writes, no repo reads. 5 tests per wave contract."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import port_preload_hint_audit_cli as m  # noqa: E402

CLI = Path(__file__).parent / "port_preload_hint_audit_cli.py"


def _write(root: Path, name: str, html: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")
    return p


def _laws(findings, law=None):
    return [f for f in findings if law is None or f["law"] == law]


def _hrefs(fs):
    return {f["message"].split("href='")[1].split("'")[0] for f in fs if "href='" in f["message"]}


def test_duplicate_keys_exact_and_normalized():
    html = """<html><head>
<link rel="preload" href="/a.woff2" as="font" crossorigin>
<link rel="preload" href="/a.woff2" as="font" crossorigin>
<link rel="preload" href="/b.js?v=2&k=1" as="script">
<link rel="preload" href="/b.js?k=1&v=2" as="script">
<link rel="preload" href="/c.png#x" as="image">
<link rel="preload" href="/c.png" as="image">
</head><body><script src="/b.js?k=1&v=2"></script><img src="/c.png">
<style>@font-face{src:url(/a.woff2)}</style></body></html>"""
    fs = m.analyze_html(html, "p.html")
    d1 = _laws(fs, "D1")
    assert len(d1) == 1 and "/a.woff2" in d1[0]["message"], d1
    assert d1[0]["severity"] == "error"
    d2 = _laws(fs, "D2")
    # two distinct normalized-variant groups: query-order shuffle, fragment strip
    assert len(d2) == 2, [(f["law"], f["message"]) for f in fs]
    assert any("b.js" in f["message"] for f in d2) and any("c.png" in f["message"] for f in d2)
    # every hinted resource here IS consumed -> no dead-reference noise
    assert _laws(fs, "U1") == [], _laws(fs, "U1")


def test_media_split_demotes_and_empty_href_advisory():
    html = """<html><head>
<link rel="preload" href="/d.css" as="style" media="print">
<link rel="preload" href="/d.css" as="style" media="all">
<link rel="preload" href="" as="image">
</head><body><link rel="stylesheet" href="/d.css" media="print"></body></html>"""
    fs = m.analyze_html(html, "m.html")
    assert _laws(fs, "D1") == [] and _laws(fs, "D2") == [], \
        "a media-only difference must not fire a duplicate error"
    a3 = _laws(fs, "A3")
    assert len(a3) == 1 and a3[0]["severity"] == "advisory", a3
    a4 = _laws(fs, "A4")
    assert len(a4) == 1 and a4[0]["severity"] == "advisory", a4
    # the /d.css pair is consumed by the print stylesheet link -> no U1
    assert _laws(fs, "U1") == [], _laws(fs, "U1")


def test_as_token_laws_missing_and_invalid():
    html = """<html><head>
<link rel="preload" href="/e.js">
<link rel="modulepreload" href="/f.js" as="banana">
<link rel="preload" href="/g.jpg" as="foto">
<link rel="preload" href="/h.woff2" as="font" crossorigin>
</head><body><script type="module" src="/f.js"></script>
<img srcset="/g.jpg 1x"></body></html>"""
    fs = m.analyze_html(html, "as.html")
    a1 = _laws(fs, "A1")
    assert len(a1) == 1 and "/e.js" in a1[0]["message"], a1
    assert a1[0]["severity"] == "error"
    a2 = _laws(fs, "A2")
    # as= governs preload only: modulepreload ignores the token, so no A2 there
    assert len(a2) == 1 and "foto" in a2[0]["message"], a2
    # /e.js and /h.woff2 are preloaded but never referenced -> two U1 errors
    u1 = _laws(fs, "U1")
    assert _hrefs(u1) == {"/e.js", "/h.woff2"}, [(f["law"], f["message"]) for f in fs]
    assert all(f["severity"] == "error" for f in u1), u1


def test_placement_and_dead_reference_origin_join():
    html = """<html><head>
<link rel="preload" href="/hero.png" as="image">
<link rel="preload" href="/orphan.woff2" as="font" crossorigin>
<link rel="preconnect" href="https://cdn.example.org">
<link rel="dns-prefetch" href="https://api.example.org">
<link rel="preconnect" href="/relative-not-an-origin">
</head><body>
<img src="/hero.png">
<script src="https://api.example.org/v1.js"></script>
<link rel="preload" href="/late.js" as="script">
<script src="/late.js"></script></body></html>"""
    fs = m.analyze_html(html, "ph.html")
    h1 = _laws(fs, "H1")
    assert len(h1) == 1 and h1[0]["line"] == 10, h1  # the in-body hint only
    assert h1[0]["severity"] == "advisory"
    u1 = _laws(fs, "U1")
    assert len(u1) == 1 and "/orphan.woff2" in u1[0]["message"], u1
    u2 = _laws(fs, "U2")
    # cdn.example.org is used by nothing -> dead hint; api.example.org is live.
    # the relative preconnect has no origin (W456 E1 owns it) -> no U2.
    assert len(u2) == 1 and "cdn.example.org" in u2[0]["message"], u2
    assert u2[0]["severity"] == "advisory"


def test_cli_rc_contract_excusals_and_determinism(tmp_path):
    site = tmp_path / "site"
    clean = _write(site, "clean.html", """<html><head>
<link rel="modulepreload" href="app.js">
</head><body><script type="module">import('./app.js')</script></body></html>""")
    _write(site, "app.js", "export const x = 1;\n")
    bad = _write(site, "bad.html", """<html><head>
<link rel="preload" href="/dead.png" as="image">
<link rel="preload" href="/dead.png" as="image">
</head><body></body></html>""")

    def run(*argv):
        return subprocess.run([sys.executable, str(CLI), "--repo", str(tmp_path), *argv],
                              capture_output=True, text=True)

    # --scan-js excuses the modulepreload (dynamic import) -> clean alone is rc 0
    assert run("--page", str(clean), "--scan-js", "--quiet").returncode == 0
    # without --scan-js the same page still fires U1, but as ADVISORY -> rc 0
    assert run("--page", str(clean), "--quiet").returncode == 0
    assert run("--page", str(clean), "--strict", "--quiet").returncode == 1, \
        "--strict must count the modulepreload U1 advisory"
    # findings move rc; D1 fires, U1 excused by --allow-keyword
    r = run("--page", str(bad), "--allow-keyword", ".png", "--json")
    assert r.returncode == 1, r.stdout
    payload = json.loads(r.stdout)
    assert payload["counts"]["error"] == 1 and payload["link_tags"] == 2, payload
    assert [f["law"] for f in payload["findings"]] == ["D1"], payload["findings"]
    # --root scan: both pages, deterministic byte-identical rerun
    a = run("--root", str(site), "--scan-js", "--json")
    b = run("--root", str(site), "--scan-js", "--json")
    assert a.stdout == b.stdout, "output must be md5-stable across reruns"
    assert json.loads(a.stdout)["pages"] == 2
    # markdown shape
    md = run("--root", str(site), "--scan-js", "--md")
    assert md.returncode == 1 and "|D1|" in md.stdout, md.stdout
    # input laws -> rc 2
    assert run("--root", str(tmp_path / "nope"), "--quiet").returncode == 2
    assert run("--page", str(tmp_path / "nope.html"), "--quiet").returncode == 2
    assert run("--page", str(site), "--quiet").returncode == 2       # dir, not file
    empty = tmp_path / "empty-here"
    empty.mkdir()
    assert run("--root", str(empty), "--quiet").returncode == 2      # zero pages
    assert run("--page", str(bad), "--max-depth", "0", "--quiet").returncode == 2
