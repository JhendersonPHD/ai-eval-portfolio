#!/usr/bin/env python3
"""Wave 390 pins — interactive walkthrough pages with 12s hook MP4
preview players for cua-ruler-bench and h3-video-eval on the OSS
tools hub shelf.

Laws (offline, deterministic):
  1. hub cards declare walk: AND hook: fields, pages exist, renderer
     honors both (tool.hook video builder + tool.walk link push)
  2. zero-CDN + SFW airgap: no external resource loads, no RFC1918/10.x/
     op:// leaks, canonical + og:url present, JSON-LD @graph parses with
     SoftwareApplication (MIT) AND VideoObject (PT12S, mp4 + webp on disk)
  3. structure: back-link to hub, >= 5 wt-step sections, >= 1 inline SVG,
     44px tap-target CSS law, aria-pressed toggle buttons, and the hk12
     player law (poster webp + preload=none + controls + playsinline +
     1280x720 + <source> mp4 + text fallback + figcaption), hook12.css linked
  4. sitemap registration: both locs exactly once, https, W3C lastmod,
     priority 0.7 (walkthrough precedent), W390 comment marker
  5. fixture-receipt cross-law: the cua page cites the README BLOCK
     receipt (8/12, 66.67%, som/ruler 4/6, tolerance 10px); the h3 page
     cites the DETECTORS laws, SILENCE_EPS 0.01 no-gap-merging, P6 PPM,
     demo.wav
  6. Playwright mobile 390: every toggle button flips aria-pressed +
     panel visibility, the video element is present with preload=none,
     no console errors, no horizontal overflow, hub renders the walk
     link AND the hook video player for both cards, screenshots under
     runs/wave390-walkthrough-player-pages/

Playwright smoke only runs when chromium is importable + launchable.
"""
from __future__ import annotations

import json
import re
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
    "cua-ruler-bench": SITE / "cua-ruler-bench-walkthrough.html",
    "h3-video-eval": SITE / "h3-video-eval-walkthrough.html",
}
HOOKS = {
    "cua-ruler-bench": "cua-ruler-bench-hook-12s",
    "h3-video-eval": "h3-video-eval-hook-12s",
}
PAGE_TEXT = {t: p.read_text(encoding="utf-8") for t, p in PAGES.items()}

LD_RE = re.compile(
    r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', re.S)


def _ld(tool_id: str):
    m = LD_RE.search(PAGE_TEXT[tool_id])
    assert m, f"{tool_id}: no JSON-LD block"
    return json.loads(m.group(1))


# ---------------- 1. hub wiring ----------------

def test_hub_cards_declare_walk_and_hook():
    for tool_id, page in PAGES.items():
        assert f'walk:"{page.name}"' in HUB_TEXT, tool_id
        assert f'hook:"{HOOKS[tool_id]}"' in HUB_TEXT, tool_id
        assert page.is_file(), page
    assert "if (tool.hook) {" in HUB_TEXT
    assert 'if (tool.walk) parts.push(' in HUB_TEXT


# ---------------- 2. zero-CDN + airgap + JSON-LD + video assets ----------------

def test_pages_zero_cdn_airgap_and_jsonld():
    for tool_id, text in PAGE_TEXT.items():
        assert "<script src=" not in text, tool_id
        assert '<link rel="stylesheet" href="http' not in text, tool_id
        assert '<img src="http' not in text, tool_id
        assert not re.search(
            r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.", text), tool_id
        assert "op://" not in text, tool_id
        assert "canonical" in text and "og:url" in text, tool_id
        # og:image is the hook webp (parity law)
        hook = HOOKS[tool_id]
        assert (f'og:image" content="https://jonathonhendersonphd.com/'
                f"media/hooks/{hook}.webp") in text, tool_id
        assert (SITE / f"media/hooks/{hook}.mp4").is_file(), tool_id
        assert (SITE / f"media/hooks/{hook}.webp").is_file(), tool_id
        ld = _ld(tool_id)
        nodes = {n["@type"]: n for n in ld["@graph"]}
        assert "SoftwareApplication" in nodes and "VideoObject" in nodes, tool_id
        app = nodes["SoftwareApplication"]
        assert app["name"] == tool_id, tool_id
        assert app["license"].endswith("/MIT"), tool_id
        vid = nodes["VideoObject"]
        assert vid["duration"] == "PT12S", tool_id
        assert vid["contentUrl"].endswith(f"media/hooks/{hook}.mp4"), tool_id
        assert vid["thumbnailUrl"].endswith(f"media/hooks/{hook}.webp"), tool_id


# ---------------- 3. structure + hk12 player laws ----------------

def test_page_structure_and_player_laws():
    for tool_id, text in PAGE_TEXT.items():
        hook = HOOKS[tool_id]
        assert '<a class="wt-back" href="oss-tools-hub.html">' in text, tool_id
        assert text.count('<section class="wt-step"') >= 5, tool_id
        assert text.count("<svg") >= 1, tool_id  # inline diagram law
        assert "min-height:44px" in text and "min-width:44px" in text, tool_id
        assert 'aria-pressed="true"' in text and 'aria-pressed="false"' in text, tool_id
        assert 'role="group"' in text, tool_id
        # hk12 player law
        assert 'href="hook12.css"' in text, tool_id
        assert f'<video class="hk12-v" poster="media/hooks/{hook}.webp"' in text, tool_id
        assert 'preload="none"' in text and "controls" in text and "playsinline" in text, tool_id
        assert 'width="1280" height="720"' in text, tool_id
        assert f'<source src="media/hooks/{hook}.mp4" type="video/mp4">' in text, tool_id
        assert f"File: media/hooks/{hook}.mp4" in text, tool_id  # text fallback
        assert "hk12-cap" in text and "hk12-k" in text and "hk12-m" in text, tool_id


# ---------------- 4. sitemap registration ----------------

def test_sitemap_registers_both_walkthroughs():
    for tool_id, page in PAGES.items():
        loc = f"<loc>https://jonathonhendersonphd.com/{page.name}</loc>"
        assert SM_TEXT.count(loc) == 1, (tool_id, SM_TEXT.count(loc))
        block = SM_TEXT[SM_TEXT.index(loc):SM_TEXT.index(loc) + 260]
        assert "<lastmod>2026-12-23</lastmod>" in block, tool_id
        assert "<priority>0.7</priority>" in block, tool_id
    assert "W390 (ft5)" in SM_TEXT


# ---------------- 5. fixture-receipt cross-law ----------------

def test_fixture_receipts_cited():
    cua = PAGE_TEXT["cua-ruler-bench"]
    for receipt in ("BLOCK: checkout-page-demo | 8/12 hits (66.67%) | "
                    "som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px",
                    "mean", "median", "worst", "--tolerance 0",
                    "--json-out summary.json", "USB stick"):
        assert receipt in cua, receipt
    h3 = PAGE_TEXT["h3-video-eval"]
    for receipt in ("DETECTORS", "temporal_flicker", "frame_freeze",
                    "mouth_seam", "SILENCE_EPS", "0.01", "P6 PPM",
                    "demo.wav", "no gap merging", "trim_silence",
                    "lead_n, trail_n"):
        assert receipt in h3, receipt


# ---------------- 6. Playwright mobile 390 ----------------

def _launch(p):
    return p.chromium.launch()


def test_walkthrough_pages_mobile390(tmp_path):
    pytest.importorskip("playwright.sync_api", reason="no playwright")
    from playwright.sync_api import sync_playwright

    shots = tmp_path / "wave390-walkthrough-player-pages"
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
            if pg.locator('a.wt-back[href="oss-tools-hub.html"]').count() != 1:
                failures.append(f"{tool_id}: hub back-link missing")
            for btn in pg.locator(".wt-fambtn[data-fam]").all():
                val = btn.get_attribute("data-fam")
                btn.click()
                if btn.get_attribute("aria-pressed") != "true":
                    failures.append(f"{tool_id}: data-fam={val} not pressed")
                panel = pg.locator(f'.wt-panel[data-panel="{val}"]')
                if panel.count() != 1 or not panel.first.is_visible():
                    failures.append(f"{tool_id}: panel {val} not visible")
            # the hook player is present and lazy (preload=none)
            vid = pg.locator("video.hk12-v")
            if vid.count() != 1:
                failures.append(f"{tool_id}: hk12 video missing")
            elif vid.first.get_attribute("preload") != "none":
                failures.append(f"{tool_id}: hk12 video not preload=none")
            overflow = pg.evaluate(
                "() => document.documentElement.scrollWidth - window.innerWidth")
            if overflow > 1:
                failures.append(f"{tool_id}: horizontal overflow {overflow}px @390")
            pg.screenshot(path=str(shots / f"{tool_id}-mobile-390.png"),
                          full_page=True)

        # hub renders the walk link AND the hook player for both cards
        pg.goto((SITE / "oss-tools-hub.html").as_uri())
        pg.wait_for_selector(".hub-card")
        for tool_id, page in PAGES.items():
            card = pg.locator(f"#hub-card-{tool_id}")
            if card.locator(f'a[href="{page.name}"]').count() != 1:
                failures.append(f"{tool_id}: hub walk link missing")
            if card.locator("video").count() < 1:
                failures.append(f"{tool_id}: hub hook player missing")

        pg.close()
        browser.close()

    assert not errors, "\n".join(errors)
    assert not failures, "\n".join(failures)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))