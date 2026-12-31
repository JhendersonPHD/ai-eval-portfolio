#!/usr/bin/env python3
"""W1564 (mm2 wave 455): case-study `.tw` scrollers are keyboard-OPERABLE.

The w567/w435/w446 line of work made wide tables horizontally scrollable on
touch. Headless Chromium (and any engine without the Chrome-130
"focusable-scrollers" behavior) does NOT move a focused div's scrollLeft on
Arrow keys -- verified against
developer.chrome.com/blog/keyboard-focusable-scrollers. Without a handler a
keyboard-only user cannot read the 17-column case-study tables at all.

Every case-study page now links ../scrollport-keys.js, which listens at the
document for keydown whose target is an overflowing `.tw` region and maps:
  ArrowRight/ArrowLeft -> step scrollLeft by max(80, 0.6 * clientWidth)
  Home -> scrollLeft = 0
  End  -> scrollLeft = scrollWidth - clientWidth
Non-overflowing regions are skipped; ctrl/meta/alt chords are left alone;
handled keys preventDefault so the page doesn't also jump.

Tests: S1 static census (file exists, linked on all 6 pages, keys handled,
air-gap clean); S2 live keyboard drive in headless Chromium. Each live test
opens and fully closes its own `with sync_playwright()` -- a module- or
session-scoped started Playwright leaves a driver running and poisons every
LATER test file that starts its own ("Sync API inside the asyncio loop",
playwright-python #1760 / #2053), which is exactly the sweep-wide failure
class this wave also closes.
"""
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "site" / "case-studies"
JS = ROOT / "site" / "scrollport-keys.js"
PAGES = sorted(CS.glob("*.html"))

sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright


# ---------------------------------------------------------------- S1: static
def test_handler_script_exists_and_covers_the_four_keys():
    src = JS.read_text(encoding="utf-8")
    for key in ("ArrowRight", "ArrowLeft", "Home", "End"):
        assert key in src, f"{key} not handled"
    assert 'classList.contains("tw")' in src, "handler not scoped to .tw"
    assert "scrollLeft" in src


def test_handler_is_linked_on_every_case_study():
    assert len(PAGES) == 6, [p.name for p in PAGES]
    for p in PAGES:
        html = p.read_text(encoding="utf-8")
        assert 'src="../scrollport-keys.js"' in html, p.name


def test_handler_is_air_gap_clean():
    src = JS.read_text(encoding="utf-8")
    assert not re.search(r"https?://", src), "network reference in scroll handler"
    assert not re.search(r"\b10\.\d+\.\d+\.\d+\b|\b192\.168\.\d+\.\d+\b", src), "LAN IP"


# ------------------------------------------------------------------ S2: live
_STATE = """(h) => { const el = document.querySelector(h);
  return { sl: Math.round(el.scrollLeft), max: el.scrollWidth - el.clientWidth,
           w: el.clientWidth, focused: document.activeElement === el }; }"""


def _pick_overflowing(pg):
    """Handle of a .tw whose content actually overflows horizontally."""
    return pg.evaluate(
        """() => { for (const el of document.querySelectorAll('.tw')) {
            if (el.scrollWidth - el.clientWidth > 40) {
              if (!el.id) el.id = 'w1564-tw';
              return '#' + el.id; } }
          return null; }"""
    )


def test_overflowing_tw_scrolls_with_arrow_keys():
    page = next((p for p in PAGES if "rdna4" in p.name), PAGES[0])
    with sync_playwright() as p:
        br = p.chromium.launch()
        try:
            ctx = br.new_context(viewport={"width": 390, "height": 844})
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(page.as_uri())
            h = _pick_overflowing(pg)
            assert h is not None, page.name
            pg.focus(h)
            before = pg.evaluate(_STATE, h)
            assert before["focused"], "region not focusable"
            assert before["sl"] == 0
            pg.keyboard.press("ArrowRight")
            mid = pg.evaluate(_STATE, h)
            assert mid["sl"] >= 80, f"ArrowRight did not scroll: {mid}"
            assert mid["sl"] <= mid["max"]
            pg.keyboard.press("End")
            end = pg.evaluate(_STATE, h)
            assert end["sl"] == end["max"], f"End did not reach max: {end}"
            pg.keyboard.press("Home")
            home = pg.evaluate(_STATE, h)
            assert home["sl"] == 0, f"Home did not reset: {home}"
            pg.keyboard.press("ArrowLeft")  # at floor: must not go negative
            floor = pg.evaluate(_STATE, h)
            assert floor["sl"] == 0
            assert not errs, errs
            ctx.close()
        finally:
            br.close()


def test_non_overflowing_tw_is_untouched():
    """A .tw with no horizontal overflow must not be moved by the handler."""
    page = next((p for p in PAGES if "qwen4" in p.name), PAGES[0])
    with sync_playwright() as p:
        br = p.chromium.launch()
        try:
            ctx = br.new_context(viewport={"width": 1280, "height": 900})
            pg = ctx.new_page()
            pg.goto(page.as_uri())
            h = pg.evaluate(
                """() => { for (const el of document.querySelectorAll('.tw')) {
                    if (el.scrollWidth - el.clientWidth <= 2) {
                      if (!el.id) el.id = 'w1564-fit';
                      return '#' + el.id; } }
                  return null; }"""
            )
            if h is None:
                pytest.skip("no non-overflowing .tw at this viewport")
            pg.focus(h)
            before = pg.evaluate(_STATE, h)
            pg.keyboard.press("ArrowRight")
            after = pg.evaluate(_STATE, h)
            assert after["sl"] == before["sl"], f"handler moved a fitting table: {after}"
            ctx.close()
        finally:
            br.close()
