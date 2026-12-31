#!/usr/bin/env python3
"""Wave 95 (mm2, 2026-12-24) — chip-group roving tabindex + the focus-ring and
contrast defects the wave-95 sweep measured.

W3C APG radio-group roving-tabindex model
(https://www.w3.org/WAI/ARIA/apg/patterns/radio/examples/radio/): one tab stop
per group (tabindex="0" on one chip, "-1" on the rest), arrow keys move focus
AND check the target, wrapping at both ends, Home/End jump to the ends.

Laws:
  L1  roving tabindex: each .hs-filter-row group exposes exactly one tab stop,
      and that stop is the pressed chip.
  L2  arrows: Right/Down -> next (wrapping), Left/Up -> previous (wrapping),
      Home -> first, End -> last; focus lands on the target and aria-pressed
      moves with it (exactly one pressed chip per group, always).
  L3  the two rows stay independent under arrow navigation, and the shelf
      re-renders (count text tracks the AND of both rows).
  L4  the focused chip paints a >= 2px indicator at >= 3:1 against its surface
      (measured in Chromium, not read from the stylesheet).
  L5  wave-95 defect pins: the seam-lip-sync explorer has no UA `outline:auto`
      survivor at either viewport, and the showcase footer / media-fallback
      anchors are not left at the UA default link colour (< 3:1).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
SHOWCASE = SITE / "h3-clip-showcase.html"
SEAM = SITE / "h3-seam-lipsync-explorer.html"
VIEWPORTS = [(1280, 720), (375, 812)]

RING_JS = r"""() => {
  const toRGB = c => {
    const m = (c || '').match(/[\d.]+/g);
    return m && m.length >= 3 ? [+m[0], +m[1], +m[2]] : null;
  };
  const lum = c => { const v = c.map(x => { x /= 255;
      return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); });
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
  const cr = (a, b) => { const x = lum(a), y = lum(b);
    return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  const bgOf = el => { let n = el;
    while (n && n !== document.documentElement) {
      const s = getComputedStyle(n);
      const c = toRGB(s.backgroundColor);
      if (c && !/rgba\([^)]*,\s*0\s*\)/.test(s.backgroundColor)) return c;
      n = n.parentElement; }
    return toRGB(getComputedStyle(document.body).backgroundColor) || [0, 0, 0]; };
  const el = document.activeElement;
  const cs = getComputedStyle(el);
  const col = toRGB(cs.outlineColor);
  return {
    tag: el.tagName, cls: String(el.className || ''),
    w: parseFloat(cs.outlineWidth) || 0, style: cs.outlineStyle,
    ratio: col ? +cr(col, bgOf(el.parentElement || el)).toFixed(2) : 0,
  };
}"""


def _open(pw, page_path: Path, viewport):
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(page_path.as_uri())
    page.wait_for_selector("#hs-grid .hs-card")
    return browser, page, errors


def _stops(page, attr: str) -> list[str]:
    return page.evaluate(
        """(a) => [...document.querySelectorAll('.hs-chip[' + a + ']')]
            .filter(e => e.tabIndex === 0).map(e => e.getAttribute(a))""", attr)


def _pressed(page, attr: str) -> list[str]:
    return page.evaluate(
        """(a) => [...document.querySelectorAll('.hs-chip[' + a + '][aria-pressed="true"]')]
            .map(e => e.getAttribute(a))""", attr)


# ------------------------------------------------------------------ L1 / L2 --
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_roving_tabindex_and_arrow_keys(viewport):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser, page, errors = _open(pw, SHOWCASE, viewport)
        try:
            for attr, order in (("data-filter", ["all", "h3-12s", "promo-preview",
                                                  "explainer-30s", "storyboard-only"]),
                                ("data-dur", ["all", "12s", "30s", "slot"])):
                # one tab stop per group, and it is the pressed chip
                assert _stops(page, attr) == _pressed(page, attr), attr
                assert len(_stops(page, attr)) == 1, f"{attr}: not one tab stop"

                page.locator(f'.hs-chip[{attr}="{order[0]}"]').focus()
                for i in range(1, len(order) + 1):
                    want = order[i % len(order)]          # wraps on the last step
                    page.keyboard.press("ArrowRight")
                    focused = page.evaluate(
                        "(a) => document.activeElement.getAttribute(a)", attr)
                    assert focused == want, f"{attr}: ArrowRight -> {focused}, want {want}"
                    assert _pressed(page, attr) == [want], f"{attr}: aria-pressed lag"
                    assert _stops(page, attr) == [want], f"{attr}: tab stop did not travel"

                page.keyboard.press("ArrowLeft")
                assert page.evaluate("(a) => document.activeElement.getAttribute(a)", attr) \
                    == order[-1], f"{attr}: ArrowLeft did not wrap to the last chip"
                page.keyboard.press("Home")
                assert page.evaluate("(a) => document.activeElement.getAttribute(a)", attr) \
                    == order[0], f"{attr}: Home"
                page.keyboard.press("End")
                assert page.evaluate("(a) => document.activeElement.getAttribute(a)", attr) \
                    == order[-1], f"{attr}: End"
                assert _pressed(page, attr) == [order[-1]]

                # L4: the chip focus actually landed on has a painted indicator
                ring = page.evaluate(RING_JS)
                assert ring["style"] != "none" and ring["w"] >= 2, f"{attr}: ring {ring}"
                assert ring["ratio"] >= 3, f"{attr}: ring contrast {ring}"

                page.locator(f'.hs-chip[{attr}="{order[0]}"]').click()   # reset row
            assert errors == [], f"console/page errors: {errors[:3]}"
        finally:
            browser.close()


# ----------------------------------------------------------------------- L3 --
def test_rows_stay_independent_under_arrows():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser, page, errors = _open(pw, SHOWCASE, (1280, 720))
        try:
            page.locator('.hs-chip[data-filter="all"]').focus()
            page.keyboard.press("ArrowRight")                    # -> h3-12s
            assert _pressed(page, "data-filter") == ["h3-12s"]
            assert _pressed(page, "data-dur") == ["all"], "category arrow moved the length row"

            page.locator('.hs-chip[data-dur="all"]').focus()
            page.keyboard.press("ArrowRight")                    # -> 12s
            assert _pressed(page, "data-dur") == ["12s"]
            assert _pressed(page, "data-filter") == ["h3-12s"], "length arrow moved the category row"
            assert "Showing" in page.locator("#hs-count").inner_text()

            page.locator('.hs-chip[data-dur="30s"]').click()     # AND -> empty state
            assert page.locator("#hs-grid .hs-card").count() == 0
            assert "No tool matches" in page.locator("#hs-grid").inner_text()
            assert errors == []
        finally:
            browser.close()


# ----------------------------------------------------------------------- L5 --
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_seam_explorer_has_no_ua_auto_outline(viewport):
    import importlib.util
    from playwright.sync_api import sync_playwright

    spec = importlib.util.spec_from_file_location(
        "w83", REPO / "test_wave83_cards_islands_contrast_playwright.py")
    w83 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w83)
    PROBE = w83.PROBE

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(SEAM.as_uri())
        page.wait_for_timeout(250)
        d = page.evaluate(PROBE, "dark")
        browser.close()
    assert not d["rings"], f"seam explorer focus rings @ {viewport[0]}: {d['rings'][:6]}"
    assert not d["text"], f"seam explorer low-contrast text: {d['text'][:4]}"
    assert d["overflow"] <= 0
    assert not errors


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_showcase_anchors_are_not_ua_default_blue(viewport):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser, page, errors = _open(pw, SHOWCASE, viewport)
        try:
            # Only anchors that actually paint count: the "Download MP4"
            # fallback lives inside <video> and renders only when the browser
            # cannot play the clip (0x0 box here), so it is not a contrast row.
            anchors = page.evaluate(
                """() => [...document.querySelectorAll('.hs-foot a, .hs-media a')]
                    .filter(a => a.getClientRects().length)
                    .map(a => getComputedStyle(a).color)""")
            assert anchors, "no rendered footer / media anchors found"
            assert "rgb(0, 0, 238)" not in anchors, f"UA default link colour survived: {anchors}"
            assert not re.search(r"rgba?\(\s*0,\s*0,\s*238", " ".join(anchors))
            assert errors == []
        finally:
            browser.close()
