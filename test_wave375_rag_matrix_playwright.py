#!/usr/bin/env python3
"""Wave 375 pins — rag-injection-fuzz attack-matrix preview page: zero-CDN
law, 8-pair x 3-family verdict grid, click-through evidence panel, desktop +
mobile Playwright verification, hub cross-link.

Every law is derived from the page's own contract: eight chunker x retriever
pairs rendered from the inline MX_PAIRS table, three verdict chips per pair,
a click-to-read detail panel carrying the fixture evidence, no external CDN
assets, and no horizontal overflow at the 390px mobile floor.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
MATRIX = SITE / "rag-attack-matrix.html"
HUB = SITE / "oss-tools-hub.html"


def _matrix_source() -> str:
    return MATRIX.read_text(encoding="utf-8")


def test_matrix_page_source_laws():
    src = _matrix_source()
    # eight chunker x retriever pairs, each with three family verdicts
    pairs = re.findall(r'\{chunker:"(\w+)",retriever:"(\w+)",v:\{', src)
    assert len(pairs) == 8, f"expected 8 MX_PAIRS, found {len(pairs)}"
    for fam in ("indirect_injection", "delimiter_escape", "retrieval_poisoning"):
        assert f'"{fam}"' in src, f"family {fam} missing from page"
    # zero-CDN: local stylesheet + inline JS/CSS only, no external script src
    for m in re.finditer(
        r'<link[^>]*rel="stylesheet"[^>]*href="([^"]+)"'
        r'|<script[^>]*\bsrc="([^"]+)"',
        src,
    ):
        url = m.group(1) or m.group(2)
        assert not url.startswith("http"), f"external asset: {url}"
    body = src.split("</head>", 1)[1]
    assert "http" not in re.sub(r'href="[^"]*\.html"', "", body), (
        "external http reference outside .html anchors"
    )
    # README anchor + hub cross-link (internalised under site/oss-tools/ in W381)
    assert "oss-tools/rag-injection-fuzz/README.md" in src
    assert 'href="oss-tools-hub.html"' in src
    assert "rag-attack-matrix.html" in HUB.read_text(encoding="utf-8")


def test_matrix_verdict_law_matches_fixture_run():
    """Verdict map mirrors the verified --matrix run: 8 pairs, 8 warn pairs,
    16 warn verdicts; delimiter_escape warns on all eight pairs."""
    src = _matrix_source()
    rows = re.findall(
        r'\{chunker:"\w+",retriever:"\w+",v:\{indirect_injection:"(\w+)",'
        r'delimiter_escape:"(\w+)",retrieval_poisoning:"(\w+)"\}\}',
        src,
    )
    assert len(rows) == 8
    warns = sum(cell == "warn" for row in rows for cell in row)
    assert warns == 16, f"expected 16 warn verdicts, found {warns}"
    assert all(de == "warn" for _, de, _ in rows), "delimiter_escape must warn on all pairs"
    assert sum(ii == "warn" for ii, _, _ in rows) == 4
    assert sum(rp == "warn" for _, _, rp in rows) == 4


@pytest.mark.parametrize("viewport", [(1280, 800), (390, 844)])
def test_playwright_matrix_interactivity_and_overflow(viewport):
    from playwright.sync_api import sync_playwright

    url = MATRIX.as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.wait_for_selector("#mx-grid .mx-card")
        cards = page.locator("#mx-grid .mx-card")
        assert cards.count() == 8
        detail = page.locator("#mx-detail")
        # click a warn chip: detail carries the fixture evidence
        chip = page.locator("#mx-chip-0-delimiter_escape")
        assert chip.get_attribute("data-v") == "warn"
        chip.click()
        text = detail.inner_text()
        assert "WARN" in text and "unbalanced_chunks=true" in text
        chip2 = page.locator("#mx-chip-0-retrieval_poisoning")
        chip2.click()
        text2 = detail.inner_text()
        assert "poison_steals_slot=true" in text2
        # pass chip switches the evidence
        page.locator("#mx-chip-0-indirect_injection").click()
        assert "vulnerable=false" in detail.inner_text()
        # zero overflow at both viewports
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors: {errors}"
        browser.close()


@pytest.mark.parametrize("viewport", [(1280, 800), (390, 844)])
def test_playwright_matrix_tap_targets(viewport):
    from playwright.sync_api import sync_playwright

    url = MATRIX.as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        page.goto(url)
        page.wait_for_selector("#mx-grid .chip")
        small = page.evaluate(
            """() => Array.from(document.querySelectorAll('button, a'))
                 .map(el => { const r = el.getBoundingClientRect();
                              return {t: el.textContent.trim().slice(0, 24),
                                      w: r.width, h: r.height}; })
                 .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], f"tap targets under 44px at {viewport}: {small}"
        browser.close()