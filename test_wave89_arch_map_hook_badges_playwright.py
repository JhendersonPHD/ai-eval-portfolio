#!/usr/bin/env python3
"""Wave 89 (mm2, 2026-12-23) — per-tool H3 hook badge rows + clip-preview
hover cards on architecture-map.html.

Why: the SVG diagram only paints the 4 hooks that sit on the H3 render
corridor, while 9 clips exist on disk (measured from
site/media/hooks/hooks.json + the showcase promo). A reader could not see
"which tools have a rendered hook and how many" without opening the media
folder. The builder now emits a badge row per tool plus a hover/focus/tap
preview card.

Laws (measured in Chromium on the shipped file):
  W89-1  inventory honesty: one row per OSS tool (8), and every
         data-count equals the number of clips the builder can measure on
         disk for that tool (mp4 + poster both present); the badge label
         matches the count. h3-video-eval carries 2 (hook + promo).
  W89-2  air-gap: every img src / a href inside the new section is
         same-site relative (no http(s)://, no RFC1918).
  W89-3  hover opens (WCAG 1.4.13): mouseenter on a row shows its card,
         the poster <img> actually DECODES (naturalWidth>0), and the card
         is hoverable (pointer can move from button into card without the
         card disappearing) — dismiss delay, not instant hide.
  W89-4  Escape dismisses and STAYS dismissed while the pointer is still
         over the row; leaving and re-entering re-opens.
  W89-5  keyboard: Enter on a focused badge button opens the card with
         aria-expanded=true, the button keeps a >= 2px ring, Escape
         closes it and returns aria-expanded=false.
  W89-6  touch: with has_touch, a tap toggles the card open and a
         second tap closes it.
  W89-7  tap targets: every .am-hkbtn >= 44x44 CSS px at 390x844, and the
         mobile card renders inline without horizontal overflow.
  W89-8  no horizontal overflow at 1280x720 (desktop) or 390x844 (mobile),
         zero console errors; screenshots land in notes/wave89/ for human
         review.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

HERE = Path(__file__).resolve().parent
SITE = HERE / "site"
ARCH = SITE / "architecture-map.html"
SHOTS = HERE / "notes/wave89"

ARGS = ["--autoplay-policy=no-user-gesture-required", "--allow-file-access-from-files"]
RFC1918 = re.compile(r"https?://(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)")
def open_page(browser, w=1280, h=720, reduced=False, touch=False):
    ctx = browser.new_context(viewport={"width": w, "height": h},
                              reduced_motion="reduce" if reduced else "no-preference",
                              has_touch=touch)
    errs: list[str] = []
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(ARCH.as_uri())
    pg.wait_for_selector(".am-hkrow")
    return ctx, pg, errs


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


# ---------------------------------------------------------------- W89-1

def test_w89_1_badge_counts_match_disk_inventory(browser):
    ctx, pg, errs = open_page(browser)
    rows = pg.evaluate("""() => [...document.querySelectorAll('.am-hkrow')]
        .map(r => ({tool: r.dataset.tool, count: +r.dataset.count,
                    drawn: +r.dataset.drawn,
                    badge: r.querySelector('.am-badge').textContent.trim(),
                    cards: r.querySelectorAll('.am-clip').length}))""")
    assert len(rows) == 8, f"expected 8 badge rows, got {len(rows)}"
    # independent re-measurement straight from the on-disk sources
    inv: dict[str, int] = {}
    for r in json.loads((SITE / "media/hooks/hooks.json").read_text()):
        if (SITE / f"media/hooks/{r['slug']}.mp4").exists() and \
           (SITE / f"media/hooks/{r['slug']}.webp").exists():
            inv[r["title"]] = inv.get(r["title"], 0) + 1
    promo = SITE / "media/hooks/h3-promo-w351-preview-12s.mp4"
    if promo.exists() and promo.with_suffix(".webp").exists():
        inv["h3-video-eval"] = inv.get("h3-video-eval", 0) + 1
    for row in rows:
        want = inv.get(row["tool"], 0)
        assert row["count"] == want, \
            f"{row['tool']}: badge says {row['count']}, disk holds {want}"
        assert row["cards"] == want, \
            f"{row['tool']}: {row['cards']} preview cards for {want} clips"
        label = "no clip yet" if want == 0 else \
            (f"{want} clip" if want == 1 else f"{want} clips")
        assert row["badge"] == label, f"{row['tool']}: badge text {row['badge']!r}"
    assert inv["h3-video-eval"] == 2, "h3-video-eval must carry hook + promo"
    assert sum(row["drawn"] for row in rows) == 4, "diagram paints exactly 4"
    assert not errs, f"console errors: {errs}"
    ctx.close()


# ---------------------------------------------------------------- W89-2

def test_w89_2_section_airgap():
    html = ARCH.read_text(encoding="utf-8")
    sec = html.split('<section id="am-hooks"')[1].split("</section>")[0]
    urls = re.findall(r'(?:src|href)="([^"]+)"', sec)
    assert urls, "hook section lost its media links"
    for u in urls:
        assert not u.startswith(("http://", "https://", "//", "/", "../")), \
            f"off-site resource in hook section: {u}"
        assert not RFC1918.search(u), f"RFC1918 literal: {u}"
        target = (SITE / u.split("#")[0]).resolve()
        assert target.is_relative_to(SITE) and target.exists(), \
            f"target escapes site/ or is missing: {u}"


# ---------------------------------------------------------------- W89-3

def test_w89_3_hover_opens_and_poster_decodes(browser):
    ctx, pg, errs = open_page(browser)
    row = pg.locator(".am-hkrow[data-tool='h3-video-eval']")
    assert not row.locator(".am-hkcard").is_visible(), "card open before hover"
    row.hover()
    card = row.locator(".am-hkcard")
    card.wait_for(state="visible")
    assert row.locator(".am-hkbtn").get_attribute("aria-expanded") == "true"
    dec = card.evaluate("""el => [...el.querySelectorAll('img')].map(i =>
        ({src: i.getAttribute('src'), nw: i.naturalWidth, nh: i.naturalHeight}))""")
    assert len(dec) == 2, f"expected hook+promo posters, got {dec}"
    for d in dec:
        assert d["nw"] > 0 and d["nh"] > 0, f"poster never decoded: {d}"
    # hoverable: cross into the card itself; it must stay open
    pg.locator(".am-hkrow[data-tool='h3-video-eval'] .am-clip").first.hover()
    pg.wait_for_timeout(400)  # past the dismiss delay
    assert card.is_visible(), "card vanished when the pointer entered it"
    assert not errs, f"console errors: {errs}"
    ctx.close()


# ---------------------------------------------------------------- W89-4

def test_w89_4_escape_dismisses_and_stays_dismissed(browser):
    ctx, pg, errs = open_page(browser)
    row = pg.locator(".am-hkrow[data-tool='mcp-firewall-scan']")
    row.hover()
    row.locator(".am-hkcard").wait_for(state="visible")
    pg.keyboard.press("Escape")
    assert not row.locator(".am-hkcard").is_visible(), "Escape failed to dismiss"
    assert row.locator(".am-hkbtn").get_attribute("aria-expanded") == "false"
    # pointer is STILL over the row — 1.4.13 requires it stays hidden
    pg.wait_for_timeout(500)
    assert not row.locator(".am-hkcard").is_visible(), \
        "card re-opened under the pointer after Escape"
    # leaving and coming back re-arms hover
    pg.locator("h1").hover()
    pg.wait_for_timeout(300)
    row.hover()
    row.locator(".am-hkcard").wait_for(state="visible")
    assert not errs, f"console errors: {errs}"
    ctx.close()


# ---------------------------------------------------------------- W89-5

def test_w89_5_keyboard_enter_opens_escape_closes(browser):
    ctx, pg, errs = open_page(browser)
    btn = pg.locator(".am-hkrow[data-tool='kv-slo-bench'] .am-hkbtn")
    btn.focus()
    pg.keyboard.press("Enter")
    card = pg.locator(".am-hkrow[data-tool='kv-slo-bench'] .am-hkcard")
    card.wait_for(state="visible")
    assert btn.get_attribute("aria-expanded") == "true"
    ring = btn.evaluate("""el => { const c = getComputedStyle(el);
        return [c.outlineStyle, parseFloat(c.outlineWidth)]; }""")
    assert ring[0] != "none" and ring[1] >= 2, f"no focus ring: {ring}"
    pg.keyboard.press("Escape")
    assert not card.is_visible()
    assert btn.get_attribute("aria-expanded") == "false"
    assert not errs, f"console errors: {errs}"
    ctx.close()


# ---------------------------------------------------------------- W89-6

def test_w89_6_touch_tap_toggles(browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844},
                              has_touch=True)
    errs: list[str] = []
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(ARCH.as_uri())
    pg.wait_for_selector(".am-hkrow")
    row = pg.locator(".am-hkrow[data-tool='rag-injection-fuzz']")
    card = row.locator(".am-hkcard")
    row.locator(".am-hkbtn").tap()
    assert card.is_visible(), "tap never opened the card"
    row.locator(".am-hkbtn").tap()
    assert not card.is_visible(), "second tap failed to close"
    assert not errs, f"console errors on touch: {errs}"
    ctx.close()


# ---------------------------------------------------------------- W89-7

def test_w89_7_tap_targets_at_390(browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844},
                              has_touch=True)
    pg = ctx.new_page()
    pg.goto(ARCH.as_uri())
    pg.wait_for_selector(".am-hkrow")
    small = pg.evaluate("""() => [...document.querySelectorAll('.am-hkbtn')]
        .filter(b => { const r = b.getBoundingClientRect();
            return r.width < 44 || r.height < 44; })
        .map(b => [b.closest('.am-hkrow').dataset.tool,
                   Math.round(b.getBoundingClientRect().width),
                   Math.round(b.getBoundingClientRect().height)])""")
    assert not small, f"sub-44px badge buttons at 390px: {small}"
    # mobile card renders inline (static), no horizontal overflow
    pg.locator(".am-hkrow[data-tool='cua-ruler-bench'] .am-hkbtn").tap()
    pg.wait_for_timeout(250)
    ov = pg.evaluate("""() => {
        const c = document.querySelector('.am-hkrow[data-tool="cua-ruler-bench"] .am-hkcard');
        return {x: c.getBoundingClientRect().right, doc: document.documentElement.scrollWidth};
    }""")
    assert ov["x"] <= 391, f"mobile card overflows: {ov}"
    assert ov["doc"] <= 391, f"page grew horizontally: {ov}"
    ctx.close()


# ---------------------------------------------------------------- W89-8

def test_w89_8_no_overflow_screenshots(browser, tmp_path):
    shots = tmp_path / "wave89"
    shots.mkdir(parents=True, exist_ok=True)
    ctx, pg, errs = open_page(browser, 1280, 720)
    assert pg.evaluate("document.documentElement.scrollWidth") <= 1281, \
        "desktop horizontal overflow"
    pg.locator(".am-hkrow[data-tool='h3-video-eval']").hover()
    pg.wait_for_timeout(450)
    pg.locator("#am-hooks").screenshot(path=str(shots / "badges-desktop-hover.png"))
    pg.screenshot(path=str(shots / "page-desktop.png"), full_page=True)
    assert not errs, f"desktop console errors: {errs}"
    ctx.close()
    ctx, pg, errs = open_page(browser, 390, 844, touch=True)
    assert pg.evaluate("document.documentElement.scrollWidth") <= 391, \
        "mobile horizontal overflow"
    pg.locator(".am-hkrow[data-tool='h3-video-eval'] .am-hkbtn").tap()
    pg.wait_for_timeout(500)
    pg.locator("#am-hooks").screenshot(path=str(shots / "badges-mobile-open.png"))
    pg.screenshot(path=str(shots / "page-mobile.png"), full_page=True)
    assert not errs, f"mobile console errors: {errs}"
    ctx.close()
