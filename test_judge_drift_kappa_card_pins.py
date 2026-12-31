#!/usr/bin/env python3
"""Pins for the CS 07 judge-drift-check Cohen's-kappa & calibration-drift
preview card + zero-CDN demo (sub4 wave 247).

Derived assertions only: the judge-drift-check CLI is re-run over its own
bundled fixture, and every number/count on the card and demo is cross-checked
against that JSON report.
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
DEMO = SITE / "judge-drift-kappa-demo.html"
PAGE = SITE / "judge-inter-run-consistency.html"
CSS = SITE / "jdc-card.css"
HUB = SITE / "oss-tools-hub.html"
TOOL_DIR = ROOT.parent / "oss-tools" / "judge-drift-check"
BUILDER = ROOT / "scripts" / "build_judge_drift_kappa_demo.py"


def _run_cli(tmp_path: Path) -> tuple[int, dict]:
    js = tmp_path / "summary.json"
    proc = subprocess.run(
        [sys.executable, "-m", "judge_drift_check.cli", "--fixture", "--json-out", str(js)],
        cwd=TOOL_DIR,
        env={**os.environ, "PYTHONPATH": str(TOOL_DIR / "src")},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 2, proc.stderr
    return proc.returncode, json.loads(js.read_text(encoding="utf-8"))


def _card_section() -> str:
    src = PAGE.read_text(encoding="utf-8")
    m = re.search(r'<section id="jdc-kappa-preview".*?</section>', src, re.S)
    assert m, "jdc card section missing on CS 07 page"
    return m.group(0)


def _kappa_class(k: float) -> str:
    if k >= 0.60:
        return "o"
    if k >= 0.40:
        return "w"
    return "v"


def test_demo_is_in_sync_with_builder_check(tmp_path):
    _, report = _run_cli(tmp_path)
    html = DEMO.read_text(encoding="utf-8")
    assert report["decision"] == "block"
    assert f"score {report['score']}" in html
    assert html.count('data-kind="pair"') == len(report["agreement"])


def test_demo_zero_cdn_self_contained():
    html = DEMO.read_text(encoding="utf-8")
    assert html.lower().startswith("<!doctype html>") and 'lang="en"' in html
    assert 'name="viewport"' in html
    assert "<style>" in html and "<script>" in html
    for u in re.findall(r"https?://[^\"'<> )]+", html):
        assert u.startswith(("https://jonathonhendersonphd.com", "https://schema.org")), f"remote URL: {u}"
    assert not re.search(r"<script[^>]*\bsrc=", html)
    for m in re.finditer(r"<link\b[^>]*>", html):
        tag = m.group(0)
        assert not re.search(r'href="(?:https?:)?//', tag) or 'rel="canonical"' in tag, f"external link: {tag}"
    assert "@import" not in html and "url(http" not in html


def test_demo_rows_match_cli_report(tmp_path):
    rc, report = _run_cli(tmp_path)
    counts = report["counts"]
    html = DEMO.read_text(encoding="utf-8")
    assert report["decision"] == "block" and rc == 2
    assert html.count('class="badge v-block">BLOCK<') == 1
    assert f"items {counts['items']} · judgments {counts['judgments']} · raters {counts['raters']}" in html
    assert f"score {report['score']}" in html
    agreement = report["agreement"]
    assert html.count('data-kind="pair"') == len(agreement)
    for p in agreement:
        assert f'data-kappa="{p["kappa"]:.6f}"' in html
        assert f'{p["kappa"]:.3f}' in html and f'{p["alpha"]:.3f}' in html
        assert f"shared items {p['shared_items']}" in html
    assert html.count('data-kind="checkpoint"') == len(report["checkpoints"]) == 2
    for c in report["checkpoints"]:
        assert f'{c["alpha"]:.3f}' in html
        assert f"judgments {c['judgments']}" in html
        assert f"pairable items {c['pairable_items']}" in html
    drift = [c for c in report["checkpoints"] if c["alpha_drift"] is not None][0]["alpha_drift"]
    assert f"drift +{drift:.3f}" in html
    rubrics = report["rubrics"]
    assert html.count('data-kind="rubric"') == len(rubrics) == 4
    for r in rubrics:
        assert f'{r["variant"]} · alpha {r["alpha"]:.3f}' in html
    signals = report["signals"]
    assert html.count('class="sig"') == len(signals) == 5
    for s in signals:
        sev = "viol" if s["severity"] == "block" else "warn"
        assert f'<span class="code v-{sev}">{s["code"]}</span>' in html
    # filter counts derived from CLI rows
    high = sum(1 for p in agreement if p["kappa"] >= 0.60)
    low = sum(1 for p in agreement if p["kappa"] < 0.40)
    posverb = sum(1 for s in signals if s["code"].startswith(("POS", "VERB")))
    assert f'data-pairfilter="high" aria-pressed="false">kappa ≥ 0.60 ({high})<' in html
    assert f'data-pairfilter="low" aria-pressed="false">kappa &lt; 0.40 ({low})<' in html
    assert f'data-sigfilter="posverb" aria-pressed="false">Position &amp; verbosity ({posverb})<' in html
    assert f'data-sigfilter="rel" aria-pressed="false">Reliability, calibration &amp; rubric ({len(signals) - posverb})<' in html
    assert html.count('class="detail"') == len(agreement) + len(report["checkpoints"]) + len(rubrics)
    assert html.count(' hidden>') == html.count('class="detail"')


def test_card_wiring_on_cs07_page(tmp_path):
    _, report = _run_cli(tmp_path)
    counts = report["counts"]
    agree = report["agreement"]
    mean_kappa = sum(p["kappa"] for p in agree) / len(agree)
    drift = [c for c in report["checkpoints"] if c["alpha_drift"] is not None][0]["alpha_drift"]
    src = PAGE.read_text(encoding="utf-8")
    head = src.split("</head>", 1)[0]
    assert head.index('href="style.css"') < head.index('href="jdc-card.css"')
    sec = _card_section()
    assert 'aria-labelledby="jdc-kappa-h"' in sec
    assert '<h2 id="jdc-kappa-h">' in sec
    assert 'href="judge-drift-kappa-demo.html"' in sec
    assert 'href="oss-tools-hub.html"' in sec
    assert "<noscript>" in sec
    assert f'<b>{mean_kappa:.3f}</b><span>mean Cohen kappa</span>' in sec
    assert f'<b>{report["reliability"]["alpha"]:.3f}</b><span>Krippendorff alpha (unreliable)</span>' in sec
    assert f'<b>+{drift:.3f}</b><span>calibration drift (block)</span>' in sec
    assert f'<b>{report["score"]}</b><span>score · {counts["signals_block"]} block signals</span>' in sec
    mini = re.search(r'<div class="jdc-mini"[^>]*>(.*?)</div>', sec, re.S).group(1)
    assert re.findall(r'<i class="jdc-([owv])"></i>', mini) == [_kappa_class(p["kappa"]) for p in agree]
    assert f"{len(DEMO.read_bytes()) / 1000:.1f} KB" in sec
    assert "BLOCK" in sec
    assert not re.search(r"https?://", sec), "card must be zero-CDN"
    assert src.index('id="jdc-kappa-preview"') < src.index("<h2>Artifacts — every number traces here</h2>")


def test_card_css_contract():
    css = CSS.read_text(encoding="utf-8")
    for cls in (".jdc-card", ".jdc-stats", ".jdc-mini", ".jdc-btn", ".jdc-link", ".jdc-note"):
        assert cls in css, f"{cls} missing from jdc-card.css"
    hit = re.search(r"\.jdc-btn\s*,\s*\.jdc-link\s*\{([^}]*)\}", css)
    assert hit and "min-height:44px" in hit.group(1).replace(" ", "")
    assert "min-width:44px" in hit.group(1).replace(" ", "")
    assert "@media (max-width:420px)" in css.replace(" ", "").replace("@media(max-width:420px)", "@media (max-width:420px)")
    assert not re.search(r"https?://|@import|url\(", css)


def test_hub_card_links_kappa_demo():
    hub = HUB.read_text(encoding="utf-8")
    assert re.search(r'\{id:"judge-drift-check",[^}]*kappa:"judge-drift-kappa-demo\.html",', hub)
    assert "if (tool.kappa) parts.push('<a href=\"' + tool.kappa + '\">kappa & calibration demo</a>');" in hub
    assert "if (tool.envelope) parts.push('<a href=\"' + tool.envelope + '\">latency envelope demo</a>');" in hub
    assert DEMO.exists() and DEMO.parent == HUB.parent


def test_no_secret_home_or_lan_ip_in_owned_files():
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

        # 1. CS 07 page: card visible, tap targets >= 44px, zero overflow.
        page.goto(PAGE.as_uri())
        page.wait_for_selector("#jdc-kappa-preview")
        card = page.locator("#jdc-kappa-preview")
        assert card.is_visible()
        txt = card.inner_text()
        assert "0.430" in txt and "0.421" in txt and "+1.159" in txt and "204" in txt
        small = card.locator("a, button").evaluate_all(
            """els => els.map(el => { const r = el.getBoundingClientRect();
                return {t: el.textContent.trim().slice(0, 24), w: r.width, h: r.height}; })
                .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], f"card tap targets under 44px at {viewport}: {small}"
        overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"CS07 horizontal overflow {overflow}px at {viewport}"

        # 2. Click through to the demo: kappa pairs, filters, detail toggle, signals.
        card.locator(".jdc-btn").click()
        page.wait_for_selector(".row")
        assert page.url.endswith("judge-drift-kappa-demo.html")
        assert page.locator('#pairs .row').count() == 3
        assert page.locator('#checkpoints .row').count() == 2
        assert page.locator('#rubrics .row').count() == 4
        assert page.locator('#signals .sig').count() == 5
        assert "BLOCK" in page.locator(".badge").first.inner_text()
        demo_small = page.locator("nav.filters button, .row-toggle, a.back").evaluate_all(
            """els => els.map(el => { const r = el.getBoundingClientRect();
                return {t: (el.textContent || '').trim().slice(0, 24), w: r.width, h: r.height}; })
                .filter(x => x.w > 0 && x.h > 0 && (x.h < 44))"""
        )
        assert demo_small == [], f"demo tap targets under 44px at {viewport}: {demo_small}"
        page.locator('button[data-pairfilter="high"]').click()
        assert page.locator("#pairs .row:not(.off)").count() == 1
        assert "Showing 1 of 3 rater pairs" in page.locator("#pair-count").inner_text()
        page.locator('button[data-pairfilter="low"]').click()
        assert page.locator("#pairs .row:not(.off)").count() == 2
        assert page.locator('button[data-pairfilter="low"]').get_attribute("aria-pressed") == "true"
        page.locator('button[data-pairfilter="all"]').click()
        assert page.locator("#pairs .row:not(.off)").count() == 3
        first = page.locator('#pairs .row').first
        det = first.locator(".detail")
        assert det.is_hidden()
        first.locator(".row-toggle").click()
        assert det.is_visible()
        assert "shared items" in det.inner_text()
        first.locator(".row-toggle").click()
        assert det.is_hidden()
        page.locator('button[data-sigfilter="posverb"]').click()
        assert page.locator("#signals .sig:not(.off)").count() == 2
        page.locator('button[data-sigfilter="rel"]').click()
        assert page.locator("#signals .sig:not(.off)").count() == 3
        assert "Showing 3 of 5 signals" in page.locator("#sig-count").inner_text()
        page.locator('button[data-sigfilter="all"]').click()
        assert page.locator("#signals .sig:not(.off)").count() == 5
        overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"demo horizontal overflow {overflow}px at {viewport}"

        # 3. Hub card carries the kappa & calibration demo link at both viewports.
        page.goto(HUB.as_uri())
        page.wait_for_selector("#hub-grid .hub-card")
        link = page.locator('#hub-grid a[href="judge-drift-kappa-demo.html"]')
        assert link.count() == 1 and link.is_visible()
        assert link.inner_text() == "kappa & calibration demo"
        overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"hub horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors: {errors}"
        browser.close()
