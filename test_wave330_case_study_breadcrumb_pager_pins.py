#!/usr/bin/env python3
"""test_wave330_case_study_breadcrumb_pager_pins.py — W330 breadcrumb +
prev/next pager across the six case-study pages (Wave 150).

Laws pinned here:
  * static — every case-study page carries exactly one
    nav.cs-crumb[aria-label="Breadcrumb"] as the first child of <main>, an
    <ol> of three <li> (Home link, Case Studies link, aria-current="page"
    span that is NOT a link), separators marked aria-hidden, and exactly
    one nav.cs-pager[aria-label="Case study pagination"] as the LAST child
    of <main> with rel="prev"/rel="next" anchors;
  * ring — the six pages form ONE closed ring in CS-number order
    (21 -> 22 -> 23 -> 24 -> 25 -> 26 -> 21): next(prev(p)) == p for all
    six, no page links to itself, and every target file exists;
  * CSS — the crumb/pager block uses the house tokens (no hard-coded
    colours), stacks under 640px, hides the pager in print, and gives both
    surfaces a :focus-visible ring;
  * air-gap — no adult/GlassThorn vocabulary in the new surface;
  * Playwright — landmarks are exposed with the right accessible names,
    the current page is announced once, the crumb trail renders on one
    line above the h1, both pager links are keyboard-focusable with a
    visible ring, clicking Next lands on the next study in the ring, and
    nothing leaks into the print layout.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
CS = SITE / "case-studies"
CSS_MARKER = "W330 case-study breadcrumb"

# CS number -> (filename, short label used in the crumb + pager)
RING = [
    ("21", "unified-kv-vulkan-inference-recovery.html"),
    ("22", "rdna4-moe-speculative-inference-failover.html"),
    ("23", "zero-flicker-viseme-motion-graph-avatar.html"),
    ("24", "streaming-voice-vision-taint-a11y-verification.html"),
    ("25", "qwen4-3toad-mtp-cache-agent914.html"),
    ("26", "realtime-multimodal-agent-chat-and-fleet-orchestration.html"),
]
BY_FILE = {f: n for n, f in RING}
CSS_FILE = SITE / "style.css"


def _html(name: str) -> str:
    return (CS / name).read_text(encoding="utf-8")


def _crumb_block(html: str) -> str:
    m = re.search(r'<nav class="cs-crumb"[^>]*>.*?</nav>', html, re.S)
    assert m, "cs-crumb nav missing"
    return m.group(0)


def _pager_block(html: str) -> str:
    m = re.search(r'<nav class="cs-pager"[^>]*>.*?</nav>', html, re.S)
    assert m, "cs-pager nav missing"
    return m.group(0)


def _prev_next(html: str) -> tuple[str, str]:
    block = _pager_block(html)
    prev = re.search(r'<a class="cs-pager-prev" rel="prev" href="([^"]+)"', block)
    nxt = re.search(r'<a class="cs-pager-next" rel="next" href="([^"]+)"', block)
    assert prev and nxt, block
    return prev.group(1), nxt.group(1)


# ------------------------------------------------------------ static laws

def test_crumb_structure_on_all_six_pages():
    for num, name in RING:
        html = _html(name)
        assert html.count('<nav class="cs-crumb"') == 1, name
        assert html.count('<nav class="cs-pager"') == 1, name
        # crumb is the FIRST child of <main>, pager the LAST
        main_open = html.index("<main")
        assert main_open < html.index('<nav class="cs-crumb"'), name
        assert html.index('<nav class="cs-pager"') < html.index("</main>"), name
        assert html.index('<nav class="cs-crumb"') < html.index("<h1"), name
        assert html.index("</h1>") < html.index('<nav class="cs-pager"'), name
        block = _crumb_block(html)
        assert 'aria-label="Breadcrumb"' in block
        assert "<ol>" in block and "</ol>" in block, "trail must be an ordered list"
        assert block.count("<li>") == 3 == block.count("</li>")
        assert '<a href="../index.html">Home</a>' in block
        assert '<a href="../index.html#studies">Case Studies</a>' in block
        current = re.search(r'<span aria-current="page">([^<]+)</span>', block)
        assert current, name
        assert current.group(1).startswith(f"CS {num} "), current.group(1)
        # the current page is not a link, and there is exactly one of it
        assert block.count('aria-current="page"') == 1
        assert "<a" not in block[block.index('aria-current="page"') - 40:]
        # separators are decorative
        assert block.count('<span class="cs-crumb-sep" aria-hidden="true">/</span>') == 2


def test_pager_ring_is_closed_and_consistent():
    for num, name in RING:
        prev, nxt = _prev_next(_html(name))
        assert prev != name and nxt != name, name
        assert (CS / prev).is_file() and (CS / nxt).is_file(), (name, prev, nxt)
        i = int(num) - 21
        assert int(BY_FILE[nxt]) == (i + 1) % 6 + 21, (name, nxt)
        assert int(BY_FILE[prev]) == (i - 1) % 6 + 21, (name, prev)
        # each neighbour's back-link points home again
        back_prev, back_next = _prev_next(_html(prev))
        assert back_next == name, (name, prev, back_next)
        back_prev2, back_next2 = _prev_next(_html(nxt))
        assert back_prev2 == name, (name, nxt, back_prev2)


def test_pager_labels_name_the_neighbour():
    for num, name in RING:
        block = _pager_block(_html(name))
        prev, nxt = _prev_next(_html(name))
        for href in (prev, nxt):
            label = re.search(r'href="%s"[^>]*>(.*?)</a>' % re.escape(href), block, re.S)
            assert label, (name, href)
            text = re.sub(r"<[^>]+>", "", label.group(1))
            assert f"CS {BY_FILE[href]} " in text, (name, href, text)
        assert "&larr; Previous" in block and "Next &rarr;" in block


def test_css_block_laws():
    css = CSS_FILE.read_text(encoding="utf-8")
    block = css[css.index(CSS_MARKER):]
    assert ".cs-crumb ol{list-style:none" in block
    assert ".cs-crumb [aria-current=\"page\"]{color:var(--fg);font-weight:600}" in block
    assert ".cs-pager-next{text-align:right" in block
    assert ".cs-crumb a:focus-visible,.cs-pager a:focus-visible{outline:2px solid var(--accent)" in block
    assert "@media (max-width:640px)" in block
    assert "@media print{.cs-pager{display:none}}" in block
    # house tokens only — no hard-coded colours in the new block
    assert not re.search(r"#[0-9a-f]{3,8}\b", block, re.I), "use var(--*) tokens"
    assert "aria-hidden:true" not in block, "aria-hidden is not a CSS property"


def test_new_surface_air_gapped():
    surfaces = {"style.css W330 block": CSS_FILE.read_text(encoding="utf-8")[
        CSS_FILE.read_text(encoding="utf-8").index(CSS_MARKER):]}
    for _, name in RING:
        html = _html(name)
        surfaces[name] = _crumb_block(html) + _pager_block(html)
    for name, text in surfaces.items():
        hits = re.findall(r"glassthorn|adult|nsfw", text, re.I)
        assert not hits, f"air-gap leak in {name}: {hits[:5]}"


# --------------------------------------------------------- Playwright laws

def test_playwright_landmarks_aria_and_ring_navigation():
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto((CS / RING[0][1]).as_uri())
        page.wait_for_load_state("load")
        names = page.evaluate(
            "() => Array.from(document.querySelectorAll('main > nav'))"
            ".map(n => n.getAttribute('aria-label'))")
        assert names == ["Breadcrumb", "Case study pagination"], names
        current = page.evaluate(
            "() => Array.from(document.querySelectorAll('[aria-current=\"page\"]'))"
            ".map(e => e.tagName + ':' + e.textContent.trim().slice(0, 6))")
        assert current == ["SPAN:CS 21 "], current
        # crumb renders above the h1 and on one line at desktop width
        geom = page.evaluate(
            "() => { const c = document.querySelector('.cs-crumb').getBoundingClientRect();"
            " const h = document.querySelector('h1').getBoundingClientRect();"
            " return [c.bottom <= h.top, c.height]; }")
        assert geom[0] is True and geom[1] < 60, geom
        # both pager links are real, focusable, and show a ring
        for sel in (".cs-pager-prev", ".cs-pager-next"):
            loc = page.locator(sel)
            assert loc.count() == 1
            loc.focus()
            outline = loc.evaluate("e => getComputedStyle(e).outlineStyle")
            assert outline == "solid", (sel, outline)
        # walk the ring forward through all six pages
        seen = []
        for _ in range(6):
            seen.append(page.evaluate("() => document.querySelector('[aria-current=\"page\"]').textContent.trim().slice(0, 5)"))
            with page.expect_navigation():
                page.locator(".cs-pager-next").click()
            page.wait_for_load_state("load")
        assert seen == ["CS 21", "CS 22", "CS 23", "CS 24", "CS 25", "CS 26"], seen
        assert page.evaluate("() => document.querySelector('[aria-current=\"page\"]').textContent.trim().slice(0, 5)") == "CS 21"
        browser.close()
    assert not errors, errors


def test_playwright_mobile_stack_and_print():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto((CS / RING[3][1]).as_uri())
        page.wait_for_load_state("load")
        boxes = page.evaluate(
            "() => Array.from(document.querySelectorAll('.cs-pager a'))"
            ".map(a => { const r = a.getBoundingClientRect(); return [r.left, r.top, r.width]; })")
        assert len(boxes) == 2
        assert boxes[0][1] < boxes[1][1], "pager must stack under 640px"
        assert all(b[2] <= 390 for b in boxes), boxes
        # tap targets stay usable
        heights = page.evaluate(
            "() => Array.from(document.querySelectorAll('.cs-pager a'))"
            ".map(a => a.getBoundingClientRect().height)")
        assert all(h >= 40 for h in heights), heights
        page.emulate_media(media="print")
        assert page.locator(".cs-pager").evaluate("e => getComputedStyle(e).display") == "none"
        browser.close()
