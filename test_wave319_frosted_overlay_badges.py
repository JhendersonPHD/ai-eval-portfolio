"""Wave 319 — frosted-glass play overlay + duration badge pins.

5 laws for the video-shell overlay/badge upgrade:
  L1 census: every DOM <video> in site/index.html (14 explainer cards + the
     eager hero reel = 15) and each of the 6 case-study pages is wrapped in
     <div class="video-shell"> carrying a .play-overlay (frosted disc,
     pointer-events none) and a .duration-badge — 21 total, zero unwrapped.
  L2 badge truth: every badge reads 0:30 and that matches the manifest —
     duration_s 30.0 formats to m:ss == "0:30" (badge text derived, not typed).
  L3 CSS laws: .video-shell position:relative; .play-overlay/.duration-badge
     absolute + pointer-events:none + backdrop-filter blur (frosted glass);
     the .po-disc hover transition lists ONLY transform/opacity/background
     (no layout-affecting properties -> CLS stays 0 on hover).
  L4 air-gap: zero glassthorn/adult/nsfw tokens in index.html, the 6 study
     pages, and style.css.
  L5 Playwright: cumulative layout-shift == 0.0 at 1440x900 INCLUDING a hover
     sweep over every explainer card (buffered observer, goto=load + 900ms).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

NESTED = Path(__file__).resolve().parent
SITE = NESTED / "site"
INDEX = SITE / "index.html"
STUDIES = sorted((SITE / "case-studies").glob("*.html"))
STYLE = SITE / "style.css"
MANIFEST = SITE / "media" / "videos" / "manifest.json"

VIDEO_OPEN = re.compile(r"<video[\s>]")
SHELL = 'class="video-shell"'


def _study_pages_with_videos():
    return [p for p in STUDIES if VIDEO_OPEN.search(p.read_text())]


def _mmss(seconds: float) -> str:
    total = int(round(seconds))
    return f"{total // 60}:{total % 60:02d}"


def test_l1_shell_overlay_badge_census():
    text = INDEX.read_text()
    n_video = len(VIDEO_OPEN.findall(text))
    n_shell = text.count(SHELL)
    assert n_video == 15, n_video  # 14 explainer cards + eager hero reel
    assert n_shell == n_video, f"unwrapped videos: index {n_video} vs {n_shell}"
    assert text.count('class="play-overlay"') == n_video
    assert text.count('class="duration-badge"') == n_video
    pages = _study_pages_with_videos()
    assert len(pages) == 6, [p.name for p in pages]
    for p in pages:
        t = p.read_text()
        assert len(VIDEO_OPEN.findall(t)) == 1
        assert t.count(SHELL) == 1 and t.count('class="play-overlay"') == 1
        assert t.count('class="duration-badge"') == 1
    # overlay never eats clicks
    css = STYLE.read_text()
    assert re.search(r"\.play-overlay\{[^}]*pointer-events:none", css)
    assert re.search(r"\.duration-badge\{[^}]*pointer-events:none", css)


def test_l2_badge_text_matches_manifest_duration():
    manifest = json.loads(MANIFEST.read_text())
    expected = {_mmss(e["duration_s"]) for e in manifest}
    assert "0:30" in expected and expected <= {"0:12", "0:30"}, expected
    pages = [INDEX] + _study_pages_with_videos()
    for p in pages:
        badges = re.findall(r'class="duration-badge">([^<]+)<', p.read_text())
        assert badges, p.name
        for b in badges:
            assert b in expected, f"{p.name}: badge {b!r} not in {expected}"


def test_l3_css_frosted_and_cls0_hover():
    css = STYLE.read_text()
    assert re.search(r"\.video-shell\{position:relative\}", css)
    assert re.search(r"\.play-overlay\{[^}]*position:absolute[^}]*inset:0", css)
    assert "backdrop-filter:blur(10px)" in css and "-webkit-backdrop-filter:blur(10px)" in css
    assert re.search(r"\.duration-badge\{[^}]*position:absolute", css)
    # hover transition: transform/opacity/background ONLY (no layout props)
    m = re.search(r"\.po-disc\{[^}]*transition:([^;}]+)", css)
    assert m, "no .po-disc transition rule"
    props = {p.strip().split()[0] for p in m.group(1).split(",")}
    assert props <= {"transform", "opacity", "background"}, props
    hover = re.search(r"\.video-shell:hover \.po-disc[^{]*\{([^}]+)\}", css)
    assert hover and "transform:scale(1.07)" in hover.group(1)
    assert "prefers-reduced-motion" in css


def test_l4_air_gap():
    pages = [INDEX, STYLE] + _study_pages_with_videos()
    for p in pages:
        low = p.read_text().lower()
        for tok in ("glassthorn", "adult", "nsfw"):
            assert tok not in low, f"{p.name}: {tok}"


def test_l5_playwright_cls_zero_with_hover(tmp_path):
    from playwright.sync_api import sync_playwright

    url = INDEX.resolve().as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(url, wait_until="load")
        page.wait_for_timeout(900)
        page.evaluate(
            """() => { window.__ls = 0;
                new PerformanceObserver((l) => { for (const e of l.getEntries())
                    if (!e.hadRecentInput) window.__ls += e.value; })
                  .observe({type: 'layout-shift', buffered: true}); }"""
        )
        # hover sweep: every explainer card + the reel
        cards = page.locator(".explainer-card .video-shell, .reel .video-shell")
        n = cards.count()
        assert n == 15, n
        for i in range(n):
            cards.nth(i).hover()
            page.wait_for_timeout(120)
        page.wait_for_timeout(400)
        ls = page.evaluate("() => window.__ls")
        browser.close()
    assert ls == 0.0, f"CLS with hover sweep = {ls}"


if __name__ == "__main__":
    sys.exit(__import__("pytest").main([__file__, "-q"]))
