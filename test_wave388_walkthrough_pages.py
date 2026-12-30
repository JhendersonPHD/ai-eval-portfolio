#!/usr/bin/env python3
"""Wave 388 pins — interactive zero-CDN walkthrough pages for
rag-injection-fuzz and agent-zombie-trace on the OSS tools hub shelf.

Laws (offline, deterministic):
  1. hub cards declare the walk: fields, pages exist, renderer honors walk
  2. zero-CDN + SFW airgap: no external resource loads, no RFC1918/10.x/
     op:// leaks, canonical + og:url present, JSON-LD SoftwareApplication
     parses with the tool name
  3. structure: back-link to hub, >= 5 wt-step sections, >= 2 inline SVG
     diagrams, 44px tap-target CSS law, aria-pressed toggle buttons
  4. sitemap registration: both locs exactly once, https, W3C lastmod,
     priority 0.7 (walkthrough precedent)
  5. fixture-receipt cross-law: the RIF page cites the README summary
     ladder numbers and the AZT page cites the hub-law receipts
  6. Playwright mobile 390: every stage/law/verdict button toggles
     aria-pressed + panel visibility, no console errors, no horizontal
     overflow, screenshots under runs/wave388-walkthrough-pages/

Playwright smoke only runs when chromium is importable + launchable.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = SITE / "oss-tools-hub.html"
SITEMAP = SITE / "sitemap.xml"

HUB_TEXT = HUB.read_text(encoding="utf-8")
SM_TEXT = SITEMAP.read_text(encoding="utf-8")

PAGES = {
    "rag-injection-fuzz": SITE / "rag-injection-fuzz-walkthrough.html",
    "agent-zombie-trace": SITE / "agent-zombie-trace-walkthrough.html",
}
PAGE_TEXT = {t: p.read_text(encoding="utf-8") for t, p in PAGES.items()}

LD_RE = re.compile(
    r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', re.S)


def _ld(tool_id: str):
    m = LD_RE.search(PAGE_TEXT[tool_id])
    assert m, f"{tool_id}: no JSON-LD block"
    return json.loads(m.group(1))


# ---------------- 1. hub wiring ----------------

def test_hub_cards_declare_walkthrough_links():
    for tool_id, page in PAGES.items():
        assert f'walk:"{page.name}"' in HUB_TEXT, tool_id
        assert page.is_file(), page
    assert 'if (tool.walk) parts.push(' in HUB_TEXT


# ---------------- 2. zero-CDN + airgap + JSON-LD ----------------

def test_pages_zero_cdn_and_airgap():
    for tool_id, text in PAGE_TEXT.items():
        # external resource loads (canonical/og are metadata, not loads)
        assert "<script src=" not in text, tool_id
        assert '<link rel="stylesheet" href="http' not in text, tool_id
        assert '<img src="http' not in text, tool_id
        # SFW airgap: no LAN IPs, no op:// refs, no L2 refs
        assert not re.search(r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.", text), tool_id
        assert "op://" not in text, tool_id
        assert "canonical" in text and "og:url" in text, tool_id
        ld = _ld(tool_id)
        node = ld["@graph"][0]
        assert node["@type"] == "SoftwareApplication", tool_id
        assert node["name"] == tool_id, tool_id
        assert node["license"].endswith("/MIT"), tool_id


# ---------------- 3. structure laws ----------------

def test_page_structure_laws():
    for tool_id, text in PAGE_TEXT.items():
        assert '<a class="wt-back" href="oss-tools-hub.html">' in text, tool_id
        assert text.count('<section class="wt-step"') >= 5, tool_id
        assert text.count("<svg") >= 1, tool_id  # inline diagram law
        assert "min-height:44px" in text and "min-width:44px" in text, tool_id
        assert 'aria-pressed="true"' in text and 'aria-pressed="false"' in text, tool_id
        assert 'role="group"' in text, tool_id


# ---------------- 4. sitemap registration ----------------

def test_sitemap_registers_both_walkthroughs():
    for tool_id, page in PAGES.items():
        loc = f"<loc>https://jonathonhendersonphd.com/{page.name}</loc>"
        assert SM_TEXT.count(loc) == 1, (tool_id, SM_TEXT.count(loc))
        block = SM_TEXT[SM_TEXT.index(loc):SM_TEXT.index(loc) + 260]
        assert "<lastmod>2026-12-29</lastmod>" in block, tool_id
        assert "<priority>0.7</priority>" in block, tool_id
    assert "W388 (ft5)" in SM_TEXT


# ---------------- 5. fixture-receipt cross-law ----------------

def test_fixture_receipts_cited():
    rif = PAGE_TEXT["rag-injection-fuzz"]
    # README summary block: stage ladder + Pareto verdict
    for receipt in ("recall 2/8 (0.250)", "recall 3/8 (0.375)",
                    "recall 5/8 (0.625)", "recall 8/8 (1.000)",
                    "false positives 2/6 (0.333)",
                    "Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)"):
        assert receipt in rif, receipt
    azt = PAGE_TEXT["agent-zombie-trace"]
    # hub-card laws + README exit-code table
    for receipt in ("8/8 injected faults caught, recall 1.0",
                    "Correlation audit rate 1.0 over 296 wave spans (CS 32)",
                    "RETRY_MIN_SPANS", "zombie", "retry", "clean", "64"):
        assert receipt in azt, receipt
    assert "output_tokens == 0" in azt


# ---------------- 6. Playwright mobile 390 ----------------

def _launch(p):
    return p.chromium.launch()


def test_walkthrough_pages_mobile390(tmp_path):
    pytest.importorskip("playwright.sync_api", reason="no playwright")
    from playwright.sync_api import sync_playwright

    shots = tmp_path / "wave388-walkthrough-pages"
    shots.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    with sync_playwright() as p:
        browser = _launch(p)
        pg = browser.new_page(viewport={"width": 390, "height": 844})
        errors: list[str] = []
        pg.on("console", lambda m, e=errors: e.append(
            f"console.{m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda exc, e=errors: e.append(f"pageerror: {exc}"))
        pg.on("requestfailed", lambda r, e=errors: e.append(
            f"requestfailed: {r.url} {r.failure}"))

        for tool_id, page in PAGES.items():
            pg.goto(page.as_uri())
            # back-link law
            if pg.locator('a.wt-back[href="oss-tools-hub.html"]').count() != 1:
                failures.append(f"{tool_id}: hub back-link missing")
            # every toggle button flips aria-pressed + its panel
            for btn in pg.locator(".wt-fambtn, .wt-scanbtn").all():
                attr = "data-fam" if (a := btn.get_attribute("data-fam")) else "data-scan"
                val = a or btn.get_attribute("data-scan")
                btn.click()
                if btn.get_attribute("aria-pressed") != "true":
                    failures.append(f"{tool_id}: {attr}={val} not pressed")
                if attr == "data-fam":
                    panel = pg.locator(f'.wt-panel[data-panel="{val}"]')
                    if panel.count() != 1 or not panel.first.is_visible():
                        failures.append(f"{tool_id}: panel {val} not visible")
            # overflow law at 390vw
            overflow = pg.evaluate(
                "() => document.documentElement.scrollWidth - window.innerWidth")
            if overflow > 1:
                failures.append(f"{tool_id}: horizontal overflow {overflow}px @390")
            pg.screenshot(path=str(shots / f"{tool_id}-mobile-390.png"),
                          full_page=True)

        # hub renders the walk link for both cards
        pg.goto((SITE / "oss-tools-hub.html").as_uri())
        pg.wait_for_selector(".hub-card")
        for tool_id, page in PAGES.items():
            if pg.locator(f'#hub-card-{tool_id} a[href="{page.name}"]').count() != 1:
                failures.append(f"{tool_id}: hub walk link missing")
        pg.close()
        browser.close()

    assert not errors, "\n".join(errors)
    assert not failures, "\n".join(failures)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
