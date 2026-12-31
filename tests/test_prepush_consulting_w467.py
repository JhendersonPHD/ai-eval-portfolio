#!/usr/bin/env python3
"""W467 tests: pre-push consulting-scrub & zero-leak gate."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "w467", HERE / "scripts" / "check_prepush_consulting_w467.py")
w467 = importlib.util.module_from_spec(SPEC)
sys.modules["w467"] = w467
SPEC.loader.exec_module(w467)


def _site(tmp_path: Path, files: dict[str, str]) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, html in files.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    return site


def test_clean_page(tmp_path):
    site = _site(tmp_path, {"page.html": "<html><body>AI eval, air-gapped.</body></html>"})
    assert w467.check(site) == []


def test_jsonld_glassthorn_leak(tmp_path):
    # The W1580 gap: script bodies were stripped, so this shipped before.
    html = ('<html><head><script type="application/ld+json">'
            '{"@type":"VideoObject","name":"GlassThorn demo"}'
            '</script></head><body>ok</body></html>')
    site = _site(tmp_path, {"page.html": html})
    assert any("GlassThorn" in i for i in w467.check(site))


def test_visible_sow_and_grant_allowlist(tmp_path):
    site = _site(tmp_path, {
        "page.html": "<p>Statement of Work (SOW) attached.</p>",
        "phd-grant-eval-crosswalk.html": "<p>State-grant SOW &amp; deliverable milestones</p>",
    })
    issues = w467.check(site)
    assert any("page.html" in i and "SOW" in i for i in issues)
    assert not any("phd-grant" in i for i in issues)


def test_audit_file_and_link(tmp_path):
    site = _site(tmp_path, {
        "audit-notes.html": "<p>x</p>",
        "page.html": '<a href="audit-deep-dive.html">audit</a>',
    })
    issues = w467.check(site)
    assert any("audit-notes.html" in i for i in issues)
    assert any("audit-deep-dive.html" in i for i in issues)


def test_hostname_visible_vs_allowlist(tmp_path):
    site = _site(tmp_path, {
        "page.html": "<p>Rendered on koopa overnight.</p>",
        "kv-slo-envelope-demo.html": "<p>row kingboo 33.4</p>",
    })
    issues = w467.check(site)
    assert any("koopa" in i for i in issues)
    assert not any("kingboo" in i for i in issues)


def test_rfc1918_visible(tmp_path):
    site = _site(tmp_path, {"page.html": "<p>Server at 192.168.1.20:8188</p>"})
    assert any("192.168.1.20" in i for i in w467.check(site))


def test_live_site_clean():
    assert w467.check() == []
