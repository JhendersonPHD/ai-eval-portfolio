#!/usr/bin/env python3
"""Wave 374 pins — OSS Tools Hub page: zero-CDN law, interactive metric
previews, desktop + mobile Playwright verification, index entry link.

Every law is derived from the page's own contract: eight tool cards built
from the inline OSS_TOOLS table, featured cards for mcp-firewall-scan and
agent-zombie-trace, click-to-expand metric panels, no external CDN
assets, and no horizontal overflow at the 390px mobile floor.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = SITE / "oss-tools-hub.html"
INDEX = SITE / "index.html"


def _hub_source() -> str:
    return HUB.read_text(encoding="utf-8")


def test_hub_links_all_eight_oss_tools():
    src = _hub_source()
    tools = [
        "mcp-firewall-scan",
        "agent-zombie-trace",
        "rag-injection-fuzz",
        "kv-slo-bench",
        "cua-ruler-bench",
        "judge-drift-check",
        "jepa-occlusion-probe",
        "h3-video-eval",
    ]
    for tool in tools:
        assert f'id:"{tool}"' in src, f"missing card for {tool}"
    assert src.count('featured:true') == 2
    assert 'id:"mcp-firewall-scan",featured:true' in src
    assert 'id:"agent-zombie-trace",featured:true' in src


def test_hub_zero_cdn_law():
    """No external script/style/asset: only style.css (local) + inline JS/CSS.
    Absolute URLs live in meta/canonical/JSON-LD only."""
    src = _hub_source()
    for m in re.finditer(
        r'<link[^>]*rel="stylesheet"[^>]*href="([^"]+)"'
        r'|<script[^>]*\bsrc="([^"]+)"',
        src,
    ):
        url = m.group(1) or m.group(2)
        assert not url.startswith("http"), f"external asset: {url}"
    body = src.split("</head>", 1)[1]
    assert "http" not in re.sub(r'href="[^"]*\.html"', "", body), (
        "external href outside head meta"
    )


def test_index_links_the_hub():
    src = INDEX.read_text(encoding="utf-8")
    assert 'href="oss-tools-hub.html"' in src


@pytest.mark.parametrize("viewport", [(1280, 800), (390, 844)])
def test_playwright_hub_interactivity_and_overflow(viewport):
    from playwright.sync_api import sync_playwright

    url = HUB.as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.wait_for_selector("#hub-grid .hub-card")
        cards = page.locator("#hub-grid .hub-card")
        assert cards.count() == 8
        # interactivity: featured card metric panel expands on click
        btn = page.locator("#hub-btn-mcp-firewall-scan")
        panel = page.locator("#hub-metrics-mcp-firewall-scan")
        assert panel.is_hidden()
        btn.click()
        assert panel.is_visible()
        assert "Risk score 155" in panel.inner_text()
        assert btn.get_attribute("aria-expanded") == "true"
        btn.click()
        assert panel.is_hidden()
        # zero overflow at both viewports
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors: {errors}"
        browser.close()


@pytest.mark.parametrize("viewport", [(1280, 800), (390, 844)])
def test_playwright_hub_tap_targets(viewport):
    from playwright.sync_api import sync_playwright

    url = HUB.as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        page.goto(url)
        page.wait_for_selector("#hub-grid .hub-btn")
        small = page.evaluate(
            """() => Array.from(document.querySelectorAll('button, a'))
                 .map(el => { const r = el.getBoundingClientRect();
                              return {t: el.textContent.trim().slice(0, 24),
                                      w: r.width, h: r.height}; })
                 .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], f"tap targets under 44px at {viewport}: {small}"
        browser.close()