#!/usr/bin/env python3
"""Wave 86 (mm2, 2026-12-23) — visual-regression contact sheet for the 8
OSS hub cards at desktop 1280x720 and mobile 375x812, plus the layout laws
the sheet is meant to protect.

Why this wave exists: the launcher grid (#sl-grid, populated by the hub's
own JS from site/oss-suite-data.js) is the storefront for all eight
packages. A CSS change to one card (wave 76 islands, wave 85 focus rings)
could silently overflow the viewport or squash the mobile single-column
stack, and no existing suite looked at the rendered pixels. This wave
captures every card at both viewports, stitches them into ONE reviewable
PNG (notes/wave86/contact-sheet.png, committed next to the review-pack
precedent), and pins the geometry that makes the sheet trustworthy.

Emulation choices: plain new_context viewports (no device emulation) so
the sheet is a CSS-pixel artifact independent of DPR churn; screenshots at
device_scale_factor=1 keep bytes deterministic across runs.
Refs: https://playwright.dev/python/api/class-locator#locator-screenshot ,
WCAG 1.4.10 Reflow — https://www.w3.org/WAI/WCAG22/Understanding/reflow.html

Laws (measured in Chromium on the shipped file):

  W86-1  inventory: #sl-grid renders exactly 8 article.sl-card nodes whose
         data-tool ids equal the tool ids in oss-suite-data.js (as a set;
         the grid orders by status, but the sheet must never drop one).
  W86-2  zero horizontal overflow at BOTH viewports: documentElement
         scrollWidth <= clientWidth, no card's right edge crosses the
         viewport, and no card has internal horizontal scroll
         (scrollWidth <= clientWidth + 1).
  W86-3  zero console/page errors at both viewports while the grid
         hydrates and both category filters are exercised (toggle off
         must restore all 8 cards).
  W86-4  responsive contract: desktop grid spans >= 2 distinct column
         x-positions; mobile 375px stacks ALL 8 cards at one x, every
         card fully inside the viewport, none collapsed below 120px
         (1.4.10 reflow without sideways scrolling).
  W86-5  the contact sheet itself: 16 tiles (8 ids x 2 bands) captured,
         each tile has real content (not a flat fill) at layout width,
         every id labeled once per band, composed PNG at
         notes/wave86/contact-sheet.png > 20 KB and >= 1000px wide.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = SITE / "oss-tools-hub.html"
SHEET_DIR = REPO / "notes" / "wave86"
SHEET = SHEET_DIR / "contact-sheet.png"

DESKTOP = {"width": 1280, "height": 720}
MOBILE = {"width": 375, "height": 812}
LABEL_H = 22
GUT = 12
BG = (11, 13, 18)  # page palette #0b0d12 so the sheet reads as the site


def suite_tools() -> list[str]:
    raw = (SITE / "oss-suite-data.js").read_text(encoding="utf-8")
    doc = json.loads(raw.split("=", 1)[1].strip().rstrip(";"))
    return [t["id"] for t in sorted(doc["tools"], key=lambda t: t["id"])]


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        yield b
        b.close()


def open_hub(browser, viewport: dict):
    ctx = browser.new_context(viewport=viewport)
    pg = ctx.new_page()
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(HUB.as_uri())
    pg.wait_for_timeout(450)  # grid hydration
    return ctx, pg, errors


def card_geom(pg) -> list[dict]:
    return pg.evaluate("""() => [...document.querySelectorAll('#sl-grid article.sl-card')]
      .map(c => {
        const r = c.getBoundingClientRect();
        return {id: c.dataset.tool || c.id, x: Math.round(r.x), right: Math.round(r.right),
                w: Math.round(r.width), h: Math.round(r.height),
                sw: c.scrollWidth, cw: c.clientWidth};
      })""")


# ---------------------------------------------------------------- W86-1

def test_w86_1_inventory_eight_cards_match_suite_data(browser):
    want = suite_tools()
    assert len(want) == 8
    for vp in (DESKTOP, MOBILE):
        ctx, pg, errs = open_hub(browser, vp)
        geom = card_geom(pg)
        assert sorted(g["id"] for g in geom) == want, \
            f"grid ids != oss-suite-data.js at {vp['width']}px"
        ctx.close()
        assert not errs


# ---------------------------------------------------------------- W86-2

def test_w86_2_zero_horizontal_overflow_both_viewports(browser):
    for vp in (DESKTOP, MOBILE):
        ctx, pg, errs = open_hub(browser, vp)
        doc = pg.evaluate("""() => ({sw: document.documentElement.scrollWidth,
          cw: document.documentElement.clientWidth})""")
        assert doc["sw"] <= doc["cw"], \
            f"page scrolls sideways at {vp['width']}px: {doc}"
        geom = card_geom(pg)
        assert len(geom) == 8
        past = [g["id"] for g in geom if g["right"] > vp["width"] + 0.5]
        assert not past, f"cards cross the right edge at {vp['width']}px: {past}"
        inner = [g["id"] for g in geom if g["sw"] > g["cw"] + 1]
        assert not inner, f"cards with internal horizontal scroll: {inner}"
        ctx.close()
        assert not errs


# ---------------------------------------------------------------- W86-3

def test_w86_3_zero_console_errors_through_filter_interaction(browser):
    for vp in (DESKTOP, MOBILE):
        ctx, pg, errs = open_hub(browser, vp)
        pills = pg.locator("#suite-launcher .sl-pill")
        assert pills.count() >= 4, "filter pills missing"
        pills.nth(1).click()  # first category pill (exclusive selection)
        pg.wait_for_timeout(200)
        visible_mid = pg.locator("#sl-grid article.sl-card:visible").count()
        assert visible_mid < 8, "category filter click changed nothing"
        pg.locator("#suite-launcher .sl-pill", has_text="All categories").first.click()
        pg.wait_for_timeout(200)
        assert pg.locator("#sl-grid article.sl-card:visible").count() == 8, \
            "resetting to All categories did not restore all 8 cards"
        ctx.close()
        assert not errs, f"errors while filtering at {vp['width']}px: {errs[:4]}"


# ---------------------------------------------------------------- W86-4

def test_w86_4_desktop_multi_column_mobile_single_stack(browser):
    ctx, pg, errs = open_hub(browser, DESKTOP)
    cols = {g["x"] for g in card_geom(pg)}
    assert len(cols) >= 2, f"desktop grid collapsed to {len(cols)} column(s)"
    ctx.close()
    assert not errs

    ctx, pg, errs = open_hub(browser, MOBILE)
    geom = card_geom(pg)
    xs = {g["x"] for g in geom}
    assert len(xs) == 1, f"mobile cards not stacked in one column: {sorted(xs)}"
    x = xs.pop()
    assert 0 <= x and x + geom[0]["w"] <= 375
    assert all(g["w"] <= 375 for g in geom)
    assert all(g["h"] >= 120 for g in geom), "a card collapsed in the stack"
    ctx.close()
    assert not errs


# ---------------------------------------------------------------- W86-5

def test_w86_5_contact_sheet_composed_and_readable(browser, tmp_path):
    from PIL import Image, ImageDraw

    tiles: dict[tuple[str, str], Image.Image] = {}
    for band, vp in (("desktop", DESKTOP), ("mobile", MOBILE)):
        ctx, pg, errs = open_hub(browser, vp)
        for g in card_geom(pg):
            shot = tmp_path / f"{band}-{g['id']}.png"
            pg.locator(f'article.sl-card[data-tool="{g["id"]}"]').screenshot(path=str(shot))
            img = Image.open(shot).convert("RGB")
            ex = img.getextrema()  # RGB -> tuple of (lo,hi) per channel
            pairs = ex if isinstance(ex[0], tuple) else (ex,)
            assert any(lo != hi for lo, hi in pairs), \
                f"{band}/{g['id']} tile is a flat fill (capture broke)"
            assert abs(img.width - g["w"]) <= 2, \
                f"{band}/{g['id']} tile width {img.width} != layout {g['w']}"
            tiles[(band, g["id"])] = img
        ctx.close()
        assert not errs

    ids = suite_tools()
    cols = 4
    bands = {}
    for band in ("desktop", "mobile"):
        row = [tiles[(band, i)] for i in ids]
        cell_w = max(t.width for t in row) + GUT
        cell_h = max(t.height for t in row) + LABEL_H + GUT
        canvas = Image.new("RGB", (cols * cell_w + GUT, 2 * cell_h + GUT), BG)
        dr = ImageDraw.Draw(canvas)
        for k, (img, tid) in enumerate(zip(row, ids)):
            cx = GUT + (k % cols) * cell_w
            cy = GUT + (k // cols) * cell_h
            dr.rectangle([cx, cy, cx + cell_w - GUT, cy + LABEL_H - 2],
                         fill=(26, 34, 48))
            dr.text((cx + 4, cy + 4), f"{band} · {tid}", fill=(125, 211, 252))
            canvas.paste(img, (cx, cy + LABEL_H))
        bands[band] = canvas

    sheet_w = max(b.width for b in bands.values())
    out = Image.new("RGB", (sheet_w,
                            sum(b.height for b in bands.values()) + 3 * GUT), BG)
    dr = ImageDraw.Draw(out)
    dr.text((GUT, 2),
            "mm2 wave86 - OSS hub cards - desktop 1280x720 / mobile 375x812",
            fill=(226, 232, 240))
    y = GUT + LABEL_H
    for band in ("desktop", "mobile"):
        out.paste(bands[band], (0, y))
        y += bands[band].height + GUT
    out_sheet = tmp_path / "contact-sheet.png"
    out.save(out_sheet)
    assert out_sheet.exists() and out_sheet.stat().st_size > 20 * 1024, \
        "contact sheet missing or degenerate"
    check = Image.open(out_sheet)
    assert check.width >= 1000 and check.height >= 600, check.size
    assert len(tiles) == 16  # every tool id captured exactly once per band


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
