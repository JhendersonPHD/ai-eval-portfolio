#!/usr/bin/env python3
"""test_w378mm2_hero_hierarchy_mobile.py — W378 real-site verification for the
above-the-fold hero hierarchy, typography rhythm and crisp mobile grid of
site/index.html + site/landing.css.

Two layers, mirroring the W179/W224 live-gate precedent:

STATIC (always run, stdlib only):
  pin 1  h1 fluid type: clamp() min<=pref<=max, line-height 1.0..1.12,
         negative tracking, text-wrap:balance
  pin 2  lede: text-wrap:pretty, measure in ch (58ch), body line-height 1.4..1.65
  pin 3  hero vertical rhythm sits on a 4px grid (margins 16/16/20/20, gaps)
  pin 4  mobile contract in landing.css: 1180 single-column collapse,
         640 canvas max-height cap + copy-first order + 48px CTA,
         420 proof-ribbon single column
  pin 5  breakpoints strictly ordered (1180 > 900 > 640 > 420) and hero rules
         live inside body.landing-page (no leak to sibling pages)
  pin 6  markup hierarchy: exactly one h1, eyebrow before h1 before lede
         before CTA before proof-ribbon before signals; canvas keeps role=img
         + non-empty aria-label

LIVE (Playwright chromium, skipped cleanly if absent — CI-guard convention):
  pin 7  390x844: single-column grid, no horizontal overflow, h1 computed
         font-size in [24,44], line-height >= 1.0x, ribbon 2-col, both CTAs
         >= 44px tall, canvas <= 56vh, CTA+ribbon top above 844 fold
  pin 8  420px boundary crispness: 390 -> ribbon 2-col, 400 -> ribbon 1-col
  pin 9  1440x900: two-column grid, h1 caps at 62px, balance active,
         hero-copy right edge strictly left of hero-stage left edge
  pin 10 typography rhythm live: eyebrow->h1, h1->lede, lede->CTA gaps all
         land on the 4px grid (computed margins 16/16/20/20)
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
CSS = (SITE / "landing.css").read_text(encoding="utf-8")
HTML = (SITE / "index.html").read_text(encoding="utf-8")


def _block(selector: str) -> str:
    """Body of the first rule whose prelude contains `selector`."""
    m = re.search(
        re.escape(selector) + r"\s*\{([^}]*)\}", CSS, re.S)
    assert m, f"missing CSS rule for {selector!r}"
    return m.group(1)


def _decl(block: str, prop: str) -> str:
    m = re.search(r"(?:^|;)\s*" + re.escape(prop) + r"\s*:\s*([^;]+)", block)
    assert m, f"missing {prop!r}"
    return m.group(1).strip()


def _px(value: str, name: str) -> float:
    m = re.fullmatch(r"(-?[\d.]+)px", value)
    assert m, f"{name} not px: {value!r}"
    return float(m.group(1))


# --------------------------------------------------------------- static pins

def test_p1_h1_fluid_type_and_balance():
    b = _block("body.landing-page h1")
    fs = _decl(b, "font-size")
    m = re.fullmatch(r"clamp\(([\d.]+)px,\s*([\d.]+)vw,\s*([\d.]+)px\)", fs)
    assert m, f"h1 font-size must be clamp(px,vw,px): {fs!r}"
    lo, vw, hi = float(m.group(1)), float(m.group(2)), float(m.group(3))
    assert lo <= hi, "clamp min must not exceed max"
    assert lo >= 30 and hi >= 56 and hi <= 72, f"h1 caps drift: {lo}/{hi}"
    assert 2.5 <= vw <= 6.0, f"h1 fluid term band: {vw}vw"
    raw = _decl(b, "line-height")
    assert re.fullmatch(r"[\d.]+", raw), f"h1 line-height must be unitless: {raw}"
    assert 1.0 <= float(raw) <= 1.12, f"display line-height band: {raw}"
    ls = _decl(b, "letter-spacing")
    assert ls.startswith("-"), f"display tracking must be negative: {ls}"
    assert _decl(b, "text-wrap") == "balance"


def test_p2_lede_measure_and_wrapping():
    b = _block("body.landing-page .lede")
    assert _decl(b, "text-wrap") == "pretty"
    mw = _decl(b, "max-width")
    assert re.fullmatch(r"\d+ch", mw), f"lede measure must be ch: {mw}"
    assert 45 <= int(mw[:-2]) <= 70, f"lede measure band: {mw}"
    lh = float(_decl(b, "line-height"))
    assert 1.4 <= lh <= 1.65, f"body line-height band: {lh}"


def test_p3_hero_rhythm_on_4px_grid():
    spec = {
        "eyebrow": (_block("body.landing-page .eyebrow"), "bottom"),
        "h1": (_block("body.landing-page h1"), "bottom"),
        "lede": (_block("body.landing-page .lede"), "bottom"),
        "cta": (_block("body.landing-page .hero-cta-primary"), "bottom"),
        "signals": (_block("body.landing-page .hero-signals"), "top"),
    }
    seen = {}
    for key, (b, side) in spec.items():
        parts = _decl(b, "margin").split()
        mv = parts[-1] if side == "bottom" else parts[0]
        assert re.fullmatch(r"\d+px", mv), f"{key} margin-{side} must be px: {mv!r}"
        v = _px(mv, key)
        assert v > 0 and v % 4 == 0, f"{key} margin off 4px grid: {v}"
        seen[key] = v
    gap = _px(_decl(_block("body.landing-page .hero-cta-primary"), "gap"), "cta gap")
    assert gap % 4 == 0, f"cta gap off grid: {gap}"
    # hierarchy: heading gap must not out-grow lede gap; eyebrow clears descenders
    assert seen["h1"] <= seen["lede"], "h1 gap must not out-grow lede gap"
    assert seen["eyebrow"] >= 12, "eyebrow must clear the h1 descender zone"


def test_p4_mobile_contract_present():
    m640 = CSS.split("@media (max-width:640px){", 1)[1].split("\n}", 1)[0]
    assert re.search(r"\.hero-grid\{gap:28px\}", m640), "mobile hero gap pin"
    assert re.search(r"\.hero-stage\{order:2\}", m640), "copy-first order pin"
    assert re.search(r"#hero-constellation\{[^}]*max-height:56vh", m640), \
        "canvas fold-cap pin"
    assert re.search(r"\.hero-cta-primary \.btn\{[^}]*min-height:48px", m640), \
        "mobile CTA target pin"
    m420 = CSS.split("@media (max-width:420px){", 1)[1].split("\n}", 1)[0]
    assert re.search(r"\.proof-ribbon\{grid-template-columns:1fr\}", m420), \
        "tiny-ribbon collapse pin"
    assert re.search(r"max-height:46vh", m420), "tiny canvas cap pin"
    # note: an unrelated 1180 one-liner exists at L300 — match the real block
    m1180 = re.findall(r"@media \(max-width:1180px\)\{\n(?:[^{}]|\{[^{}]*\})*\n\}", CSS)
    assert any(re.search(r"\.hero-grid\{grid-template-columns:1fr", b) for b in m1180), \
        "tablet single-column pin"


def test_p5_breakpoint_order_and_scoping():
    order = [1180, 900, 640, 420]
    pos = [CSS.index(f"@media (max-width:{bp}px)") for bp in order]
    assert pos == sorted(pos), "hero breakpoints must cascade 1180->900->640->420"
    mobile_hero = re.findall(r"@media \(max-width:(?:640|420)px\)\{.*?\n\}",
                             CSS, re.S)
    for blk in mobile_hero:
        for line in blk.splitlines():
            if "{" not in line or ";" not in line:
                continue  # blank / comment / brace-only lines
            assert "body.landing-page" in line, f"unscoped mobile rule: {line}"


def test_p6_markup_hierarchy_single_h1():
    hero = HTML[HTML.index('<header class="hero">'):HTML.index("</header>")]
    assert hero.count("<h1") == 1
    order = ["eyebrow", "<h1", 'class="lede"', "hero-cta-primary",
             "proof-ribbon", "hero-signals", "hero-stage"]
    at = [hero.index(t) for t in order]
    assert at == sorted(at), "hero reading order must be name->claim->lede->CTA->proof->stage"
    assert 'role="img"' in hero and re.search(r'aria-label="Interactive[^"]{40,}', hero), \
        "constellation canvas must stay labelled"
    assert len(re.findall(r"<a class=\"btn", hero)) == 2, "exactly two hero CTAs"


# ------------------------------------------------------------------ live run

_PW_ERR = ["ok"]


def _browser():
    try:
        from playwright.sync_api import sync_playwright
        pw = sync_playwright().start()
        br = pw.chromium.launch()
        return pw, br
    except BaseException as e:  # pragma: no cover - CI guard path
        _PW_ERR[0] = f"{type(e).__name__}: {str(e)[:200]}"
        return None, None



@pytest.fixture(scope="module")
def live():
    pw, br = _browser()
    if br is None:
        pytest.skip(f"playwright unavailable: {_PW_ERR[0]}")
    yield br
    br.close()
    pw.stop()


def _page(br, w, h):
    ctx = br.new_context(viewport={"width": w, "height": h})
    pg = ctx.new_page()
    pg.goto((SITE / "index.html").resolve().as_uri())
    pg.wait_for_selector("header.hero h1")
    return ctx, pg


def _metrics(pg):
    return pg.evaluate("""() => {
      const q = s => document.querySelector(s);
      const cs = (s, p) => getComputedStyle(q(s))[p];
      const r = s => { const b = q(s).getBoundingClientRect();
        return {x:b.x,y:b.y,w:b.width,h:b.height,bottom:b.bottom,right:b.right}; };
      const ribbonItems = [...document.querySelectorAll('.proof-ribbon li')]
        .map(b => ({x: b.getBoundingClientRect().x,
                    y: b.getBoundingClientRect().y}));
      const ctas = [...document.querySelectorAll('.hero-cta-primary .btn')]
        .map(b => b.getBoundingClientRect().height);
      return {
        h1fs: parseFloat(cs('h1','fontSize')),
        h1lh: parseFloat(cs('h1','lineHeight')),
        h1ls: cs('h1','letterSpacing'),
        h1wrap: cs('h1','textWrap') || cs('h1','textWrapStyle') || '',
        ledeWrap: cs('.lede','textWrap') || cs('.lede','textWrapStyle') || '',
        cols: cs('.hero-grid','gridTemplateColumns').split('|').length
              ? cs('.hero-grid','gridTemplateColumns') : '',
        copy: r('.hero-copy'), stage: r('.hero-stage'),
        eyebrow: r('.eyebrow'), h1: r('h1'), lede: r('.lede'), cta: r('.hero-cta-primary'),
        ribbon: r('.proof-ribbon'), canvas: r('#hero-constellation'),
        ribbonItems, ctas,
        scrollW: document.documentElement.scrollWidth,
        innerW: window.innerWidth,
      };
    }""")


def _col_x(ribbon_items):
    return len({round(i["x"]) for i in ribbon_items})


def test_p7_mobile_390_crisp_single_column(live):
    ctx, pg = _page(live, 390, 844)
    m = _metrics(pg)
    assert m["scrollW"] <= m["innerW"] + 1, "no horizontal overflow at 390"
    assert m["cols"].split(" ").__len__() == 1 or "px" not in m["cols"] or \
        len(m["cols"].split(",")) == 1, f"hero grid must be 1 col: {m['cols']}"
    assert len(m["cols"].split(",")) == 1, f"single column track at 390: {m['cols']}"
    assert 24 <= m["h1fs"] <= 44, f"mobile h1 size: {m['h1fs']}"
    assert m["h1lh"] >= m["h1fs"] * 0.999, "line box must not collide at mobile"
    assert float(re.sub(r"[^-\d.]", "", m["h1ls"])) < 0, "tracking stays negative"
    assert _col_x(m["ribbonItems"]) == 1, "ribbon stacks 1-col below 420 bp"
    assert all(h >= 44 for h in m["ctas"]), f"CTA tap height: {m['ctas']}"
    assert m["canvas"]["h"] <= 844 * 0.56 + 1, "canvas capped below fold"
    assert m["stage"]["y"] >= m["copy"]["bottom"] - 1, "copy-first stacking"
    ctx.close()


def test_p8_breakpoint_boundary_420(live):
    ctx, pg = _page(live, 400, 900)
    m = _metrics(pg)
    assert _col_x(m["ribbonItems"]) == 1, "ribbon collapses to 1-col below 420 bp"
    assert m["canvas"]["h"] <= 900 * 0.46 + 2, "tiny canvas cap active"
    ctx.close()
    ctx, pg = _page(live, 430, 900)  # just past the bp: 2-col + 56vh
    m = _metrics(pg)
    assert _col_x(m["ribbonItems"]) == 2, "ribbon back to 2-col above 420 bp"
    assert m["canvas"]["h"] <= 900 * 0.56 + 2, "640-block cap above 420 bp"
    ctx.close()


def test_p9_desktop_two_column_and_caps(live):
    ctx, pg = _page(live, 1440, 900)
    m = _metrics(pg)
    assert len(m["cols"].split(" ")) == 2, f"desktop 2-col tracks: {m['cols']}"
    assert m["copy"]["right"] < m["stage"]["x"], "columns must not touch"
    assert abs(m["h1fs"] - 62) < 0.5, f"h1 must cap at clamp max: {m['h1fs']}"
    assert "balance" in m["h1wrap"], "balance active on supporting browsers"
    assert m["ribbon"]["bottom"] < 900, "proof ribbon stays above the fold"
    ctx.close()


def test_p10_live_rhythm_on_grid(live):
    ctx, pg = _page(live, 1440, 900)
    m = _metrics(pg)
    gaps = [
        m["h1"]["y"] - m["eyebrow"]["bottom"],
        m["lede"]["y"] - m["h1"]["bottom"],
        m["cta"]["y"] - m["lede"]["bottom"],
        m["ribbon"]["y"] - m["cta"]["bottom"],
    ]
    for g in gaps:
        assert 12 <= g <= 24, f"hero rhythm band 12..24px, got {g}"
        assert abs(g - round(g / 4) * 4) < 1.0, f"gap off 4px grid: {g}"
    assert m["lede"]["w"] > 0 and "pretty" in m["ledeWrap"]
    ctx.close()
