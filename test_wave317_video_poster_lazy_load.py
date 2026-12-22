"""Wave 317 (2026-12-22) — poster lazy-load & CLS=0 aspect-ratio guard.

Directive (T3 Code dispatch, ft5_l3_jobhunt_outreach_packs W317): verify and
tighten width/height, aspect-ratio, preload='none', and WebP poster
attributes on ALL 30s explainer <video> cards in site/index.html and
case-studies/*.html, and add poster lazy-loading (loading="lazy" +
decoding="async") so below-fold explainer posters cost nothing at first
paint while the hero reel stays eager for LCP.

Cited practice: native lazy-loading guides for HTML videos
(imagekit.io/blog/lazy-loading-html-videos/, vitalsfixer.com/blog/
lazy-loading-guide) and media fetch-priority guidance
(media-delivery.com/lazy-loading-preloading-fetch-priorities/).

Five laws:
  1. Every explainer <video> (14 index + 6 case-study) carries the FULL
     tightened attribute set: WebP poster that exists on disk,
     preload="none", width="1280"/height="720", playsinline, inline
     aspect-ratio:1280/720, loading="lazy", decoding="async", and a
     <source> mp4 that exists on disk. Census pinned at 20.
  2. The index hero reel (media/reel-poster.webp) carries NO loading
     attribute — it is the eager LCP candidate and must not be deferred.
  3. Manifest parity: every mp4 in site/media/videos/manifest.json is
     embedded in index.html as a <source> (set equality by basename).
  4. Air-gap: the index explainer band and every case-study page contain
     zero glassthorn/adult/nsfw tokens.
  5. Playwright: cumulative CLS == 0.0 at desktop and mobile viewports
     (buffered layout-shift observer; goto=load + 900ms settle — the
     site's interval fetches mean networkidle never settles).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
VIDEOS = SITE / "media" / "videos"

VIEWPORTS = [
    {"width": 1440, "height": 900},   # desktop
    {"width": 390, "height": 844},    # mobile
]

VIDEO_BLOCK = re.compile(r"<video\b([^>]*)>(.*?)</video>", re.S)
SOURCE_TAG = re.compile(r'<source\b[^>]*\bsrc="([^"]+)"')

REEL_POSTER = "media/reel-poster.webp"


def _index_html() -> str:
    return (SITE / "index.html").read_text()


def _study_pages() -> list[Path]:
    return sorted((SITE / "case-studies").glob("*.html"))


# ------------------------------------------------- law 1: tightened attr set

def test_every_explainer_video_carries_lazy_load_and_cls_attribute_set():
    checked = 0
    pages = [SITE / "index.html", *_study_pages()]
    for page in pages:
        html = page.read_text()
        for attrs, inner in VIDEO_BLOCK.findall(html):
            if REEL_POSTER in attrs:
                continue  # hero reel: law 2 owns it
            checked += 1
            tag = f"{page.name}: {attrs.strip()[:90]}"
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
            assert 'loading="lazy"' in attrs, f"{tag}: poster not lazy-loaded"
            assert 'decoding="async"' in attrs, f"{tag}: no async decode hint"
            for src in SOURCE_TAG.findall(inner):
                assert (page.parent / src).is_file(), f"{tag}: source missing: {src}"
    # W316 census minus nothing: 14 index explainers + 6 study pages.
    assert checked == 20, f"expected 20 explainer videos, got {checked}"


# ---------------------------------------------------- law 2: eager hero reel

def test_index_hero_reel_stays_eager_for_lcp():
    html = _index_html()
    reels = [(a, i) for a, i in VIDEO_BLOCK.findall(html) if REEL_POSTER in a]
    assert len(reels) == 1, f"expected exactly 1 reel, got {len(reels)}"
    attrs = reels[0][0]
    assert "loading=" not in attrs, f"reel must not be lazy-loaded: {attrs[:120]}"
    assert 'preload="none"' in attrs, f"reel preload regressed: {attrs[:120]}"
    assert 'width="1280"' in attrs and 'height="720"' in attrs, \
        f"reel intrinsic dims regressed: {attrs[:120]}"


# ------------------------------------------------------ law 3: manifest parity

def test_manifest_mp4s_all_embedded_in_index():
    man = json.loads((VIDEOS / "manifest.json").read_text())
    manifest_names = {Path(e["mp4"]).name for e in man}
    dom_names = {Path(s).name for s in SOURCE_TAG.findall(_index_html())}
    missing = manifest_names - dom_names
    assert not missing, f"manifest MP4s not embedded in index.html: {sorted(missing)}"
    assert len(manifest_names) == 14, f"manifest census drifted: {len(manifest_names)}"


# --------------------------------------------------------- law 4: air-gap law

def test_explainer_surfaces_air_gapped():
    html = _index_html()
    start = html.index('<div class="explainer-band')
    end = html.index("</section>", start) if "</section>" in html[start:] else start + 12000
    band_hits = re.findall(r"glassthorn|adult|nsfw", html[start:end], re.I)
    assert not band_hits, f"air-gap leak in explainer band: {band_hits[:5]}"
    for page in _study_pages():
        hits = re.findall(r"glassthorn|adult|nsfw", page.read_text(), re.I)
        assert not hits, f"air-gap leak in {page.name}: {hits[:5]}"


# ------------------------------------------------------------- law 5: CLS law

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