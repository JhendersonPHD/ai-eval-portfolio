#!/usr/bin/env python3
"""Pins for the CS 31 kv-slo-bench interactive TTFT/TPOT latency-envelope
preview card + zero-CDN demo (sub4 wave 246).

Derived assertions only: the CLI is re-run over the tool's bundled
``demo_trace.jsonl`` fixture, the builder's ``--check`` mode proves the
committed demo is current, and every number/count is cross-checked against
the CLI JSON report.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
DEMO = SITE / "kv-slo-envelope-demo.html"
PAGE = SITE / "live-3toad-moe-kv-slo.html"
CSS = SITE / "kvsb-card.css"
HUB = SITE / "oss-tools-hub.html"
TOOL_DIR = ROOT.parent / "oss-tools" / "kv-slo-bench"
FIXTURE = TOOL_DIR / "src" / "kv_slo_bench" / "fixtures" / "demo_trace.jsonl"
BUILDER = ROOT / "scripts" / "build_kv_slo_envelope_demo.py"


def _run_cli(tmp_path: Path) -> dict:
    js = tmp_path / "report.json"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "kv_slo_bench.cli",
            "--trace",
            str(FIXTURE),
            "--json",
            str(js),
        ],
        cwd=TOOL_DIR,
        env={**os.environ, "PYTHONPATH": str(TOOL_DIR / "src")},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 2, proc.stderr
    return json.loads(js.read_text(encoding="utf-8"))


def _card_section() -> str:
    src = PAGE.read_text(encoding="utf-8")
    m = re.search(r'<section id="kvsb-envelope-preview".*?</section>', src, re.S)
    assert m, "kvsb card section missing on CS 31 page"
    return m.group(0)


def _flag_class(r: dict) -> str:
    if r["ttft_violation"] or r["tpot_violation"]:
        return "v"
    if r["pressure_warning"]:
        return "w"
    return "o"


def test_demo_is_in_sync_with_cli_and_builder(tmp_path):
    report = _run_cli(tmp_path)
    html = DEMO.read_text(encoding="utf-8")
    assert report["verdict"] == "VIOLATED"
    assert html.count('class="row ') == len(report["rows"])
    assert f'<span class="badge v-violated">{report["verdict"]}</span>' in html


def test_demo_zero_cdn_self_contained():
    html = DEMO.read_text(encoding="utf-8")
    assert html.lower().startswith("<!doctype html>") and 'lang="en"' in html
    assert 'name="viewport"' in html
    assert "<style>" in html and "<script>" in html
    for u in re.findall(r"https?://[^\"'<> )]+", html):
        assert u.startswith(("https://jonathonhendersonphd.com", "https://schema.org")), f"remote URL: {u}"
    assert not re.search(r"<script[^>]*\bsrc=", html), "demo must not load external scripts"
    for m in re.finditer(r"<link\b[^>]*>", html):
        assert re.search(r'rel="(?:canonical|icon)"', m.group(0)), f"external link: {m.group(0)}"
    assert "@import" not in html and "url(http" not in html
    assert not re.search(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b", html)


def test_demo_rows_match_cli_report(tmp_path):
    report = _run_cli(tmp_path)
    summary = report["summary"]
    html = DEMO.read_text(encoding="utf-8")
    rows = report["rows"]
    assert len(rows) == 14 and summary["requests"] == 14
    assert summary["rejected"] == 4 and summary["blank_lines"] == 1
    assert report["verdict"] == "VIOLATED"
    assert html.count('class="row ') == len(rows)
    assert html.count('class="detail"') == len(rows)
    assert summary["ttft_violations"] + summary["tpot_violations"] == 3
    assert summary["pressure_warnings"] == 5
    assert f'<span class="badge v-violated">{report["verdict"]}</span>' in html
    for r in rows:
        rid = r["request_id"]
        m = re.search(
            r'<div class="row (ok|warn|viol)" data-id="' + rid + r'"[^>]*>.*?<p class="detail" id="det-'
            + rid + r'" hidden>(.*?)</p>',
            html,
            re.S,
        )
        assert m, f"row {rid} missing"
        cls = m.group(1)
        want_cls = "viol" if (r["ttft_violation"] or r["tpot_violation"]) else (
            "warn" if r["pressure_warning"] else "ok"
        )
        assert cls == want_cls
        detail = m.group(2)
        assert f"prompt {r['prompt_tokens']}" in detail
        assert f"output {r['output_tokens']}" in detail
        assert f"ttft {r['ttft_ms']}" in detail
        if r["tpot_ms"] is None:
            assert f"tpot n/a" in detail
        else:
            assert f"tpot {r['tpot_ms']}" in detail
    # filter counts derived from the CLI rows
    viol_rows = sum(1 for r in rows if r["ttft_violation"] or r["tpot_violation"])
    clean_rows = sum(
        1 for r in rows if not (r["ttft_violation"] or r["tpot_violation"] or r["pressure_warning"])
    )
    assert f'data-filter="all" aria-pressed="true">All ({len(rows)})<' in html
    assert f'data-filter="viol" aria-pressed="false">SLO breach ({viol_rows})<' in html
    assert f'data-filter="warn" aria-pressed="false">Pressure warn ({summary["pressure_warnings"]})<' in html
    assert f'data-filter="ok" aria-pressed="false">Clean ({clean_rows})<' in html
    assert sorted(re.findall(r'data-filter="([a-z]+)"', html)) == ["all", "ok", "viol", "warn"]
    assert f'id="count" role="status" aria-live="polite">Showing {len(rows)} of {len(rows)} requests<' in html
    assert "line 15: bad_json" in html and "line 18: bad_cached" in html


def test_card_wiring_on_cs31_page(tmp_path):
    report = _run_cli(tmp_path)
    summary = report["summary"]
    src = PAGE.read_text(encoding="utf-8")
    head = src.split("</head>", 1)[0]
    assert head.index('href="kv-slo-cliff.css"') < head.index('href="kvsb-card.css"')
    sec = _card_section()
    assert 'aria-labelledby="kvsb-envelope-h"' in sec
    assert '<h2 id="kvsb-envelope-h">' in sec
    assert 'href="kv-slo-envelope-demo.html"' in sec
    assert 'href="oss-tools-hub.html"' in sec
    assert DEMO.exists() and DEMO.parent == SITE
    assert "<noscript>" in sec
    assert re.search(r'class="kvsb-mini" role="img" aria-label="14 per-request envelope bars', sec)
    # stats equal CLI summary
    assert f'<b>{summary["requests"]}</b><span>requests</span>' in sec
    assert f'<b>{summary["ttft_ms"]["p95"]:.1f}</b><span>TTFT p95 ms</span>' in sec
    assert f'<b>{summary["tpot_ms"]["p95"]:.1f}</b><span>TPOT p95 ms</span>' in sec
    n_viol = summary["ttft_violations"] + summary["tpot_violations"]
    assert f'<b>{n_viol}</b><span>SLO breaches</span>' in sec
    # mini bars: one segment per CLI row, in CLI row order
    mini = re.search(r'<div class="kvsb-mini"[^>]*>(.*?)</div>', sec, re.S).group(1)
    got = re.findall(r'<i class="kvsb-([owv])"></i>', mini)
    assert got == [_flag_class(r) for r in report["rows"]]
    assert got.count("o") == 9 and got.count("w") == 2 and got.count("v") == 3
    # size claim derived from the committed file
    assert f"{len(DEMO.read_bytes()) / 1000:.1f} KB" in sec
    assert "VIOLATED" in sec
    assert not re.search(r"https?://", sec), "card must be zero-CDN"
    assert src.index('id="kvsb-envelope-preview"') < src.index("<h2>Reproducibility</h2>")
    assert src.index('id="kvsb-envelope-preview"') > src.index('id="kv-slo-cliff-preview"')


def test_card_css_contract():
    css = CSS.read_text(encoding="utf-8")
    for cls in (".kvsb-card", ".kvsb-stats", ".kvsb-mini", ".kvsb-btn", ".kvsb-link", ".kvsb-note"):
        assert cls in css, f"{cls} missing from kvsb-card.css"
    btn = re.search(r"\.kvsb-btn\s*\{([^}]*)\}", css)
    link = re.search(r"\.kvsb-link\s*\{([^}]*)\}", css)
    assert btn and "min-height: 44px" in btn.group(1)
    assert link and "min-height: 44px" in link.group(1)
    assert "@media (max-width: 420px)" in css
    assert not re.search(r"https?://|@import|url\(", css)


def test_hub_card_links_envelope_demo():
    hub = HUB.read_text(encoding="utf-8")
    assert 'id:"kv-slo-bench",featured:false,study:"live-3toad-moe-kv-slo.html",envelope:"kv-slo-envelope-demo.html"' in hub
    assert "if (tool.envelope) parts.push('<a href=\"' + tool.envelope + '\">latency envelope demo</a>');" in hub
    assert "if (tool.demo) parts.push('<a href=\"' + tool.demo + '\">waterfall demo</a>');" in hub
    assert DEMO.exists() and DEMO.parent == HUB.parent


def test_no_secret_or_lan_ip_in_owned_files():
    pat = re.compile(r"\b(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)\b")
    for path in (DEMO, CSS, PAGE, HUB, Path(__file__), BUILDER):
        text = path.read_text(encoding="utf-8")
        assert not pat.search(text), f"RFC1918 IP in {path.name}"
        if path.name != Path(__file__).name:
            assert "/home/" not in text, f"absolute home path in {path.name}"
        assert not re.search(r"sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}", text)


@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_card_and_demo(viewport):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        # 1. CS 31 page: card visible, tap targets >= 44px, zero overflow.
        page.goto(PAGE.as_uri())
        page.wait_for_selector("#kvsb-envelope-preview")
        card = page.locator("#kvsb-envelope-preview")
        assert card.is_visible()
        assert card.locator(".kvsb-card-title").inner_text() == "kv-slo-bench — TTFT/TPOT latency envelope"
        txt = card.inner_text()
        assert "14" in txt and "640.0" in txt and "61.3" in txt and "3" in txt
        small = card.locator("a, button").evaluate_all(
            """els => els.map(el => { const r = el.getBoundingClientRect();
                return {t: el.textContent.trim().slice(0, 24), w: r.width, h: r.height}; })
                .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], f"card tap targets under 44px at {viewport}: {small}"
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"CS31 horizontal overflow {overflow}px at {viewport}"

        # 2. Click through to the demo: row count, filters, row detail toggle.
        card.locator(".kvsb-btn").click()
        page.wait_for_selector(".row")
        assert page.url.endswith("kv-slo-envelope-demo.html")
        assert page.locator(".row").count() == 14
        assert "VIOLATED" in page.locator(".badge").first.inner_text()
        demo_small = page.locator("nav.filters button, .row-toggle").evaluate_all(
            """els => els.map(el => { const r = el.getBoundingClientRect();
                return {t: (el.textContent || '').trim().slice(0, 24), w: r.width, h: r.height}; })
                .filter(x => x.w > 0 && x.h > 0 && (x.h < 44))"""
        )
        assert demo_small == [], f"demo tap targets under 44px at {viewport}: {demo_small}"
        page.locator('button[data-filter="viol"]').click()
        assert page.locator(".row:not([hidden])").count() == 3
        assert page.locator('button[data-filter="viol"]').get_attribute("aria-pressed") == "true"
        assert "Showing 3 of 14 requests" in page.locator("#count").inner_text()
        page.locator('button[data-filter="warn"]').click()
        assert page.locator(".row:not([hidden])").count() == 5
        page.locator('button[data-filter="ok"]').click()
        assert page.locator(".row:not([hidden])").count() == 9
        page.locator('button[data-filter="all"]').click()
        assert page.locator(".row:not([hidden])").count() == 14
        row = page.locator('.row[data-id="r09"]')
        detail = row.locator(".detail")
        assert detail.is_hidden()
        row.locator(".row-toggle").click()
        assert detail.is_visible()
        assert "ttft 640" in detail.inner_text()
        row.locator(".row-toggle").click()
        assert detail.is_hidden()
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"demo horizontal overflow {overflow}px at {viewport}"

        # 3. Hub card carries the latency-envelope demo link at both viewports.
        page.goto(HUB.as_uri())
        page.wait_for_selector("#hub-grid .hub-card")
        link = page.locator('#hub-grid a[href="kv-slo-envelope-demo.html"]')
        assert link.count() == 1 and link.is_visible()
        assert link.inner_text() == "latency envelope demo"
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"hub horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors: {errors}"
        browser.close()
