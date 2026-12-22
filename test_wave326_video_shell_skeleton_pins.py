"""Wave 326 (W146, 2026-12-22) — poster aspect-ratio skeleton + reduced-motion poster transition.

PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md polish: every ``.video-shell``
(index hero reel + 14 index explainers + 6 case-study embeds = 21) gets a
clean skeleton that reserves the exact 16:9 poster footprint while the WebP
poster loads, a JS handoff (``site/video-shell.js``) that fades the skeleton
out once the poster decodes (``data-poster-ready``) or flattens it on error
(``data-poster-failed``), and a ``prefers-reduced-motion`` override that
kills the shimmer animation and the fade transition. Targeted Playwright
checks keep cumulative CLS at 0.0 and prove the handoff fires.

Cited practice (search_hub 2026-12-22): skeleton screens must match the
final component footprint exactly so content replacement causes no layout
shift, shimmer should use GPU-friendly gradients/transforms
(progressivewebapps.com/design/app-like-ux/, lobehub.com skeleton-screen
skill).

Pinned laws:
  1. CSS law: style.css carries the ``.video-shell::before`` skeleton
     (absolute inset:0, pointer-events:none, gradient background, sweep
     animation + opacity transition), the ``@keyframes vs-skeleton-sweep``,
     the ``[data-poster-ready]`` opacity-0 fade, the
     ``[data-poster-failed]`` flat fallback, the ``:has(> video:playing)``
     no-JS playback fallback, and a ``prefers-reduced-motion`` block that
     sets ``animation:none`` and ``transition:none``.
  2. Wiring law: site/video-shell.js exists, < 2 KiB, sets both handoff
     attributes, and is referenced by index.html and all six case-study
     pages; every .video-shell in those pages wraps a video[poster].
  3. Air-gap law: zero glassthorn/adult/nsfw tokens in the new CSS block
     and in video-shell.js (strict L2/L3).
  4. Playwright CLS law (desktop 1280x720 + mobile 375x812): index.html and
     one case-study page keep cumulative CLS == 0.0 AND every .video-shell
     reaches data-poster-ready after settle (skeleton faded, no shift).
  5. Playwright reduced-motion law: under reduced_motion=reduce the
     skeleton ::before computes animation-name none and, once ready,
     transition-duration 0s; with motion allowed the sweep animation runs.
  6. Playwright no-JS law: with JS disabled the skeleton still occupies the
     shell (absolute, pointer-events none) and the reserved video box
     measures 16:9 (+-1%).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"

VIEWPORTS = [
    pytest.param({"width": 1280, "height": 720}, id="desktop-1280x720"),
    pytest.param({"width": 375, "height": 812}, id="mobile-375x812"),
]

CLS_PAGES = [
    pytest.param(SITE / "index.html", id="index"),
    pytest.param(SITE / "case-studies" / "qwen4-3toad-mtp-cache-agent914.html", id="cs25"),
]

SKELETON_MARKER = "W326 poster skeleton"
SHELL_TAG = re.compile(r'<div class="video-shell">')
VIDEO_POSTER_TAG = re.compile(r"<video\b[^>]*\bposter=\"[^\"]+\"")


def _study_pages() -> list[Path]:
    return sorted((SITE / "case-studies").glob("*.html"))


def _skeleton_css() -> str:
    """The W326 skeleton block; it sits at the end of style.css."""
    css = (SITE / "style.css").read_text()
    return css[css.index(SKELETON_MARKER):]


# ------------------------------------------------------------- law 1: CSS

def test_style_css_carries_skeleton_and_reduced_motion_laws():
    css = (SITE / "style.css").read_text()
    start = css.index(SKELETON_MARKER)
    block = css[start:start + 1800]
    assert ".video-shell::before{" in block
    rule = block[block.index(".video-shell::before{"):]
    rule = rule[:rule.index("}")]
    assert "position:absolute" in rule and "inset:0" in rule, rule
    assert "pointer-events:none" in rule, rule
    assert "linear-gradient(" in rule, rule
    assert "animation:vs-skeleton-sweep" in rule, rule
    assert "transition:opacity" in rule, rule
    assert "@keyframes vs-skeleton-sweep{" in block
    assert ".video-shell[data-poster-ready]::before{opacity:0}" in block
    assert ".video-shell[data-poster-failed]::before{animation:none" in block
    assert ":has(> video:playing)" in block
    rm = block[block.index("@media (prefers-reduced-motion:reduce){", block.index("@keyframes")):]
    assert ".video-shell::before{animation:none}" in rm, rm
    assert ".video-shell[data-poster-ready]::before{transition:none}" in rm, rm


# ----------------------------------------------------------- law 2: wiring

def test_video_shell_js_exists_small_and_is_referenced_everywhere():
    js = SITE / "video-shell.js"
    assert js.is_file(), "site/video-shell.js missing"
    text = js.read_text()
    assert len(text.encode()) < 2048, f"video-shell.js grew past 2 KiB: {len(text.encode())}"
    assert 'data-poster-ready' in text and 'data-poster-failed' in text
    idx = (SITE / "index.html").read_text()
    assert '<script src="video-shell.js" defer></script>' in idx
    pages = _study_pages()
    assert len(pages) == 6
    for page in pages:
        html = page.read_text()
        assert '<script src="../video-shell.js" defer></script>' in html, page.name


def test_every_video_shell_wraps_a_poster_video():
    pages = [SITE / "index.html", *_study_pages()]
    checked = 0
    for page in pages:
        html = page.read_text()
        shells = SHELL_TAG.findall(html)
        checked += len(shells)
        assert len(VIDEO_POSTER_TAG.findall(html)) == len(shells), \
            f"{page.name}: {len(shells)} shells but {len(VIDEO_POSTER_TAG.findall(html))} video[poster]"
    assert checked == 21, f"expected 21 video shells (1 reel + 14 index + 6 study), got {checked}"


# ------------------------------------------------------------ law 3: air-gap

def test_skeleton_surface_air_gapped():
    css_block = _skeleton_css()
    js_text = (SITE / "video-shell.js").read_text()
    for name, text in (("style.css skeleton block", css_block), ("video-shell.js", js_text)):
        hits = re.findall(r"glassthorn|adult|nsfw", text, re.I)
        assert not hits, f"air-gap leak in {name}: {hits[:5]}"


# -------------------------------------------------- law 4: Playwright CLS

def _open_page(pw, browser, page_path: Path, viewport: dict, **kw):
    context = browser.new_context(viewport=viewport, **kw)
    page = context.new_page()
    page.add_init_script(
        "window.__cls = 0;"
        "new PerformanceObserver((l) => {"
        "  for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value;"
        "}).observe({type: 'layout-shift', buffered: true});"
    )
    page.goto(page_path.as_uri())
    return context, page


@pytest.mark.parametrize("page_path", CLS_PAGES)
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_playwright_cls_zero_and_skeleton_handoff(page_path, viewport):
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    browser = pw.chromium.launch()
    try:
        context, page = _open_page(pw, browser, page_path, viewport)
        try:
            page.wait_for_function(
                "() => Array.from(document.querySelectorAll('.video-shell'))"
                ".every(s => s.hasAttribute('data-poster-ready'))",
                timeout=8000,
            )
            page.wait_for_timeout(700)  # fade settle (0.4s transition) + margin
            cls = page.evaluate("() => window.__cls")
            ready = page.evaluate(
                "() => document.querySelectorAll('.video-shell[data-poster-ready]').length"
            )
            shells = page.evaluate("() => document.querySelectorAll('.video-shell').length")
        finally:
            context.close()
    finally:
        browser.close()
        pw.stop()
    assert shells > 0
    assert ready == shells, f"{page_path.name} @ {viewport}: {ready}/{shells} posters handed off"
    assert cls == 0.0, f"{page_path.name} @ {viewport}: cumulative CLS {cls}"


# ------------------------------------------- law 5: reduced-motion (Playwright)

def test_reduced_motion_kills_skeleton_animation_and_transition():
    from playwright.sync_api import sync_playwright

    read_before = (
        "() => { const el = document.querySelector('.video-shell');"
        "const cs = getComputedStyle(el, '::before');"
        "return {anim: cs.animationName, trans: cs.transitionDuration}; }"
    )
    pw = sync_playwright().start()
    browser = pw.chromium.launch()
    try:
        # motion allowed: sweep animation runs
        context, page = _open_page(browser=browser, pw=pw, page_path=SITE / "index.html",
                                   viewport={"width": 1280, "height": 720})
        try:
            page.wait_for_function(
                "() => Array.from(document.querySelectorAll('.video-shell'))"
                ".every(s => s.hasAttribute('data-poster-ready'))", timeout=8000)
            anim_default = page.evaluate(read_before)["anim"]
        finally:
            context.close()

        # reduced motion: no animation, and the ready fade is instant
        context, page = _open_page(pw, browser, SITE / "index.html",
                                   {"width": 1280, "height": 720},
                                   reduced_motion="reduce")
        try:
            page.wait_for_function(
                "() => Array.from(document.querySelectorAll('.video-shell'))"
                ".every(s => s.hasAttribute('data-poster-ready'))", timeout=8000)
            styles = page.evaluate(read_before)
        finally:
            context.close()
    finally:
        browser.close()
        pw.stop()
    assert anim_default == "vs-skeleton-sweep", anim_default
    assert styles["anim"] == "none", styles
    # Chromium normalizes transition:none to 1e-05s in computed styles.
    assert float(styles["trans"].rstrip("s")) < 1e-3, styles


# ------------------------------------------------ law 6: no-JS fallback

def test_skeleton_reserves_box_without_js():
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    browser = pw.chromium.launch()
    try:
        context, page = _open_page(pw, browser, SITE / "index.html",
                                   {"width": 1280, "height": 720},
                                   java_script_enabled=False)
        try:
            page.wait_for_timeout(500)
            probe = page.evaluate(
                """() => {
                    const shell = document.querySelector('.video-shell');
                    const cs = getComputedStyle(shell, '::before');
                    const video = shell.querySelector('video');
                    const r = video.getBoundingClientRect();
                    return {pos: cs.position, pe: cs.pointerEvents,
                            w: r.width, h: r.height,
                            ready: shell.hasAttribute('data-poster-ready')};
                }"""
            )
        finally:
            context.close()
    finally:
        browser.close()
        pw.stop()
    assert probe["pos"] == "absolute", probe
    assert probe["pe"] == "none", probe
    assert not probe["ready"], "no-JS page must NOT gain data-poster-ready"
    ratio = probe["w"] / probe["h"]
    assert abs(ratio - 16 / 9) < 0.01 * (16 / 9), f"box ratio {ratio:.4f} not 16:9"
