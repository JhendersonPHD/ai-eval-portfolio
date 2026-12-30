"""Wave 316 (2026-12-22) — explainer-card poster lazy-load & CLS guard.

PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md, Directive C: every 30s
explainer <video> card on site/index.html and site/case-studies/*.html
must carry the full CLS=0 attribute set — WebP poster that exists on disk,
preload="none" (poster-only lazy load), width/height intrinsic attributes,
playsinline, and an INLINE style="aspect-ratio:1280/720" so the reserved
box survives even if the stylesheet is slow or fails — backed by the
landing.css .explainer-card video rule (width:100% + aspect-ratio).

Pinned laws:
  1. MARKUP law: every <video> block in index.html + case-studies/*.html
     carries poster=*.webp (file exists), preload="none", width="1280",
     height="720", playsinline, and inline aspect-ratio:1280/720; every
     <source> MP4 exists on disk.
  2. DOM WIRING law: all manifest MP4s appear as <source> in index.html
     (14/14 after W136 Directive B Batch 1), and each dedicated
     case-study page embeds exactly ONE explainer — its own
     `<slug>-30s.mp4` — with an "Open Deep Dive ->" CTA resolving to a
     single `#deep-dive` anchor on the same page.
  3. CSS law: landing.css .explainer-card video rule keeps width:100%,
     height:auto and an aspect-ratio declaration.
  4. AIR-GAP law: the explainer-band section (kickers, titles, copy)
     carries zero GlassThorn/adult/NSFW references (strict L2/L3).
  5. CLS law (Playwright, desktop 1280x720 + mobile 375x812): load
     index.html with a buffered layout-shift PerformanceObserver and
     assert cumulative CLS == 0.0.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
VIDEOS = REPO / "site" / "media" / "videos"

VIEWPORTS = [
    pytest.param({"width": 1280, "height": 720}, id="desktop-1280x720"),
    pytest.param({"width": 375, "height": 812}, id="mobile-375x812"),
]

VIDEO_BLOCK = re.compile(r"<video\b([^>]*)>(.*?)</video>", re.S)
SOURCE_TAG = re.compile(r'<source\b[^>]*\bsrc="([^"]+)"')


def _audit_pages() -> list[Path]:
    return [SITE / "index.html", *sorted((SITE / "case-studies").glob("*.html"))]


def _manifest_mp4s() -> set[str]:
    man = json.loads((VIDEOS / "manifest.json").read_text())
    return {e["mp4"] for e in man}


# ------------------------------------------------------- law 1: markup laws

def test_every_video_card_carries_full_cls_attribute_set():
    checked = 0
    for page in _audit_pages():
        html = page.read_text()
        for attrs, inner in VIDEO_BLOCK.findall(html):
            checked += 1
            tag = f"{page.name}: {attrs.strip()[:80]}"
            m = re.search(r'\bposter="([^"]+)"', attrs)
            assert m, f"{tag}: no poster"
            poster = m.group(1)
            assert poster.endswith(".webp"), f"{tag}: poster not webp: {poster}"
            assert (page.parent / poster).is_file(), f"{tag}: poster missing: {poster}"
            assert 'preload="none"' in attrs, f"{tag}: preload not none"
            assert 'width="1280"' in attrs, f"{tag}: no intrinsic width"
            assert 'height="720"' in attrs, f"{tag}: no intrinsic height"
            assert "playsinline" in attrs, f"{tag}: no playsinline"
            assert re.search(r'style="[^"]*aspect-ratio:\s*1280/720', attrs), \
                f"{tag}: no inline aspect-ratio guard"
            for src in SOURCE_TAG.findall(inner):
                assert (page.parent / src).is_file(), f"{tag}: source missing: {src}"
    # W136 (Directive B Batch 1): index carries reel + 14 manifest explainers,
    # and each of the 6 dedicated case-study pages carries exactly 1 explainer.
    assert checked == 21, f"expected 21 videos (index reel + 14 index + 6 study), got {checked}"


# --------------------------------------------------------- law 2: DOM wiring

def test_manifest_videos_wired_in_index_and_each_study_embeds_its_own():
    html = (SITE / "index.html").read_text()
    sources = {Path(s).name for s in SOURCE_TAG.findall(html)}
    man = _manifest_mp4s()
    embedded = sources & man
    assert len(embedded) >= 14, f"index.html embeds fewer than 14 manifest MP4s: {len(embedded)}"
    for page in sorted((SITE / "case-studies").glob("*.html")):
        blocks = VIDEO_BLOCK.findall(page.read_text())
        assert len(blocks) == 1, f"{page.name}: expected exactly 1 explainer video, got {len(blocks)}"
        srcs = SOURCE_TAG.findall(blocks[0][1])
        assert len(srcs) == 1, f"{page.name}: expected exactly 1 <source>, got {srcs}"
        src = srcs[0]
        assert src == f"../media/videos/{page.stem}-30s.mp4", \
            f"{page.name}: explainer must be its own slug, got {src}"
        assert 'href="#deep-dive"' in page.read_text(), \
            f"{page.name}: explainer has no Open Deep Dive CTA target"
        assert page.read_text().count('id="deep-dive"') == 1, \
            f"{page.name}: #deep-dive anchor must exist exactly once"


# ---------------------------------------------------------------- law 3: CSS

def test_landing_css_reserves_video_box():
    css = (SITE / "landing.css").read_text()
    m = re.search(r"\.explainer-card\s+video\s*\{([^}]*)\}", css)
    assert m, "landing.css lost the .explainer-card video rule"
    rule = m.group(1)
    assert "width:100%" in rule, rule
    assert "height:auto" in rule, rule
    assert "aspect-ratio:" in rule, rule


# ------------------------------------------------------------- law 4: air-gap

def test_explainer_band_air_gapped():
    html = (SITE / "index.html").read_text()
    start = html.index('<div class="explainer-band')
    end = html.index("</section>", start) if "</section>" in html[start:] else start + 12000
    band = html[start:end]
    hits = re.findall(r"glassthorn|adult|nsfw", band, re.I)
    assert not hits, f"air-gap leak in explainer band: {hits[:5]}"


# --------------------------------------------------------------- law 5: CLS

@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_playwright_cumulative_cls_is_zero(viewport):
    from playwright.sync_api import sync_playwright

    init = (
        "window.__cls = 0;"
        "new PerformanceObserver((l) => {"
        "  for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value;"
        "}).observe({type: 'layout-shift', buffered: true});"
    )
    pw = sync_playwright().start()
    browser = pw.chromium.launch()
    try:
        page = browser.new_page(viewport=viewport)
        page.add_init_script(init)
        page.goto((SITE / "index.html").as_uri())
        page.wait_for_timeout(900)
        cls = page.evaluate("() => window.__cls")
        shifts = page.evaluate(
            "() => performance.getEntriesByType('layout-shift').length"
        )
    finally:
        browser.close()
        pw.stop()
    assert cls == 0.0, f"{viewport}: cumulative CLS {cls} (entries seen: {shifts})"
