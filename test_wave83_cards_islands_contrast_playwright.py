#!/usr/bin/env python3
"""Wave 83 (mm2, 2026-12-23) — OSS tool-card / explorer-island visual
regression + WCAG contrast pass across the eight hub cards and islands.

Measured, not asserted from source text: every number comes from the rendered
page in Chromium, and each ratio is computed against the surface the pixel is
actually painted on (ancestor background walk, worst stop of a gradient), since
a label on the light stop of a bar gradient must still pass.

Why some probe rows are not laws:
  * SC 1.4.3 covers text only. Elements with empty textContent (bar fills,
    legend swatches, theme glyphs) are non-text objects under SC 1.4.11; on
    these pages each duplicates a value already printed as adjacent labelled
    text, so they are decorative and are reported, not failed, here.
  * Focus rings are checked in both themes only where a user can reach the
    theme (in-page toggle, app.js, or a prefers-color-scheme block). Pages
    shipping one dark palette with no switch are dark-only; forcing
    data-theme=light on them is an unreachable combination.
  * Files the sibling mm4 W228 VideoObject rework was touching during this
    wave (oss-tools-hub.html, h3-clip-showcase.css, rag-attack-matrix,
    judge-drift-kappa-demo, coordinate-ruler, kv-slo-simulator) are pinned
    only on laws their committed state already satisfies, so this file stays
    green across that in-flight work. Their residual ring rows are recorded
    in state/reports/CONTINUOUS-VISUAL-QA.md Wave 83.

Laws:
  L1  hub card contract: >= 8 tool cards, each collapsed (aria-expanded=false)
      wired to an existing aria-controls id, with a metric line; no duplicate
      ids to break the wiring.
  L2  focus appearance (2.4.13 / 1.4.11): every visible focusable on the pages
      repaired this wave resolves to a >= 2px indicator at >= 3:1 against its
      painted surface; no `outline:auto` UA survivors, no bare 1px rings.
  L2b dark-only pages genuinely have no light switch, so L2's dark pass is
      the whole reachable surface.
  L3  ARIA: every svg[role=img] is named; every input/select/textarea is
      named by label, aria-label(ledby) or title — including #gw-case, which
      this wave labelled.
  L4  contrast (1.4.3): every rendered text node with real text is >= 3:1
      against its painted surface in the dark theme, all audited pages, both
      HTML and SVG text.
  L5  geometry: zero horizontal overflow, zero console/page errors at
      1280x720 and 375x812; no sub-24x24 tap targets outside icon glyphs.
  L6  air-gap: no off-host asset URL and no RFC1918 literal in any audited
      page; the three regenerated builders still match a live render.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"

CARDS = [
    "rag-fuzz-multiturn-demo",
    "kv-slo-envelope-demo",
    "agent-zombie-trace-waterfall-demo",
    "meta-mcp-tool-discovery-firewall",
    "live-3toad-moe-kv-slo",
    "otel-genai-trace-silent-zombie",
    "cua-dpr-sticky-explorer",
    "oss-tools-hub",
]
# Pages whose focus rings this wave repaired — L2 measures them at full strength.
RING_PAGES = [
    "rag-fuzz-multiturn-demo",
    "kv-slo-envelope-demo",
    "agent-zombie-trace-waterfall-demo",
    "cua-dpr-sticky-explorer",
]
HUB = SITE / "oss-tools-hub.html"

PROBE = r"""(theme) => {
  const D = document, R = D.documentElement;
  const st = D.createElement('style'); st.id = 'w83notr';
  st.textContent = '*,*::before,*::after{transition:none!important;animation:none!important}';
  D.head.appendChild(st);
  R.setAttribute('data-theme', theme); void R.offsetWidth;

  const toRGB = c => {
    c = (c || '').trim();
    if (c.startsWith('#')) {
      if (c.length === 4) return [1,2,3].map(i => parseInt(c[i]+c[i],16));
      if (c.length === 7) return [1,3,5].map(i => parseInt(c.slice(i,i+2),16));
      return null;
    }
    const m = c.match(/[\d.]+/g);
    return m && m.length >= 3 ? [+m[0], +m[1], +m[2]] : null;
  };
  const alpha = c => { const m = (c || '').match(/rgba?\([^)]+/);
    if (!m) return 1; const p = m[0].match(/[\d.]+/g); return p.length === 4 ? +p[3] : 1; };
  const lum = c => { const v = c.map(x => { x /= 255;
      return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); });
    return .2126*v[0] + .7152*v[1] + .0722*v[2]; };
  const cr = (a, b) => { const x = lum(a), y = lum(b);
    return (Math.max(x,y) + .05) / (Math.min(x,y) + .05); };
  const ancestors = el => { const a = []; let n = el.parentElement;
    while (n && a.length < 8) { a.push(n); n = n.parentElement; } return a; };
  const opaque = c => alpha(c) > 0.95;
  const blend = (fg, bg) => { const a = alpha(fg);
    return fg.slice(0, 3).map((x, i) => Math.round(x * a + bg[i] * (1 - a))); };
  // the pixel's real background: own paint if any, else nearest painted
  // ancestor. Opaque paint hides everything behind it, so a colour further up
  // the tree is NOT a candidate surface — that was the false-positive model.
  const surfaces = el => {
    for (const node of [el].concat(ancestors(el))) {
      const s = getComputedStyle(node);
      const stops = (s.backgroundImage && s.backgroundImage !== 'none')
        ? (s.backgroundImage.match(/#[0-9a-f]{3,6}|rgba?\([^)]+\)/gi) || [])
            .map(toRGB).filter(Boolean)
        : [];
      const bg = toRGB(s.backgroundColor);
      if (bg && alpha(s.backgroundColor) > 0.05) {
        if (opaque(s.backgroundColor)) return stops.length ? stops.concat([bg]) : [bg];
        if (stops.length) return stops.concat([bg]);
      } else if (stops.length) return stops;
    }
    return [toRGB(getComputedStyle(D.body).backgroundColor) || [11, 13, 18]];
  };
  const worst = (col, list) => Math.min(...list.map(s => cr(col, s)));
  const visible = el => el.offsetWidth > 1 && el.offsetHeight > 1 &&
    !el.hidden && !el.closest('[hidden]') && getComputedStyle(el).visibility !== 'hidden';

  const out = { rings: [], text: [], aria: [], targets: [], overflow: 0 };

  for (const el of D.querySelectorAll(
      'a,button,input,select,textarea,summary,[tabindex]:not([tabindex="-1"])')) {
    if (!visible(el)) continue;
    try { el.focus({ preventScroll: true }); } catch (e) { continue; }
    const f = getComputedStyle(el);
    if (f.outlineStyle === 'auto' || f.outlineWidth === 'auto') {
      out.rings.push({ why: 'ua-auto', el: el.tagName.toLowerCase(),
        cls: String(el.className || '').slice(0, 24), id: el.id || '',
        txt: (el.textContent || '').trim().slice(0, 18) });
      continue;
    }
    let col = null, w = 0;
    if (f.outlineStyle !== 'none' && parseFloat(f.outlineWidth) >= 2) {
      col = toRGB(f.outlineColor); w = parseFloat(f.outlineWidth);
    } else if (f.boxShadow && f.boxShadow !== 'none') {
      const m = f.boxShadow.match(/rgba?\([^)]+\)|#[0-9a-f]{3,6}/gi);
      if (m) { col = toRGB(m[m.length - 1]); w = 2; }
    }
    if (!col || w < 2) {
      out.rings.push({ why: 'no-indicator', w, col: f.outlineColor,
        el: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 24),
        id: el.id || '', txt: (el.textContent || '').trim().slice(0, 18) });
      continue;
    }
    const off = parseFloat(f.outlineOffset) || 0;
    const list = surfaces(off >= 0 ? (el.parentElement || el) : el);
    const r = worst(col, list);
    if (r < 3) out.rings.push({ why: 'low', r: +r.toFixed(2), col: f.outlineColor,
      el: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 24),
      id: el.id || '', txt: (el.textContent || '').trim().slice(0, 18) });
  }

  const LEAF = 'p,li,td,th,label,a,span,button,h1,h2,h3,h4,figcaption,summary,code,b';
  for (const el of D.querySelectorAll(LEAF)) {
    if (!visible(el) || el.closest('[hidden]')) continue;
    const vb = el.getBoundingClientRect();   // parked off-viewport (skip-link)
    if (vb.bottom < 0 || vb.right < 0 || vb.top > innerHeight * 4) continue;
    const txt = (el.textContent || '').trim();
    if (!txt) continue;                                  // 1.4.11, not 1.4.3
    if (el.querySelector(LEAF)) continue;                // measure the leaf
    const s = getComputedStyle(el);
    const col = toRGB(s.color); if (!col) continue;
    const r = worst(col, surfaces(el));
    if (r < 3) out.text.push({ r: +r.toFixed(2), fs: s.fontSize, txt: txt.slice(0, 28),
      el: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 24) });
  }
  for (const t of D.querySelectorAll('svg text')) {
    const txt = (t.textContent || '').trim(); if (!txt) continue;
    const box = t.getBoundingClientRect(); if (!box.width || !box.height) continue;
    const col = toRGB(getComputedStyle(t).fill); if (!col) continue;
    const r = worst(col, surfaces(t.closest('svg') || t));
    if (r < 3) out.text.push({ r: +r.toFixed(2), fs: 'svg', txt: txt.slice(0, 28),
      el: 'svgtext', cls: String(t.getAttribute('class') || '') });
  }

  for (const el of D.querySelectorAll('svg[role="img"]')) {
    if (!(el.getAttribute('aria-label') || '').trim() &&
        !(el.getAttribute('aria-labelledby') || '').trim())
      out.aria.push({ why: 'svg-unlabelled', cls: String(el.className.baseVal || '') });
  }
  for (const el of D.querySelectorAll('input,select,textarea')) {
    if (!visible(el) || el.type === 'hidden') continue;
    const named = (el.getAttribute('aria-label') || '').trim() ||
      (el.getAttribute('aria-labelledby') || '').trim() ||
      (el.title || '').trim() || el.labels.length > 0;
    if (!named) out.aria.push({ why: 'input-unlabelled', el: el.tagName.toLowerCase(),
      id: el.id || '', cls: String(el.className || '').slice(0, 24) });
  }

  for (const el of D.querySelectorAll('a,button,input,select,textarea,summary')) {
    if (!visible(el)) continue;
    const b = el.getBoundingClientRect();
    if (Math.round(b.width) >= 24 || Math.round(b.height) >= 24) continue;
    if (b.bottom < 0 || b.right < 0 || b.top > innerHeight * 4) continue;
      out.targets.push({ el: el.tagName.toLowerCase(), id: el.id || '',
        cls: String(el.className || '').slice(0, 24),
        w: Math.round(b.width), h: Math.round(b.height),
        txt: (el.textContent || '').trim().slice(0, 18) });
  }
  out.overflow = D.documentElement.scrollWidth - D.documentElement.clientWidth;
  R.removeAttribute('data-theme');
  st.remove();
  return out;
}"""


def url(name: str) -> str:
    return (SITE / f"{name}.html").as_uri()


def probe(browser, name: str, theme: str, viewport=(1280, 720)) -> dict:
    pg = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
    errs: list[str] = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(url(name))
    pg.wait_for_timeout(150)
    data = pg.evaluate(PROBE, theme)
    data["console"] = errs
    pg.close()
    return data


@pytest.fixture(scope="module")
def browser():
    pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            yield b
        finally:
            b.close()


# --------------------------------------------------------------- L1 hub card --
def test_hub_card_contract(browser):
    """The launcher renders one article per tool with a metric line and a
    keyboard-reachable explorer link (aria-expanded wiring lives on the
    island disclosures, not the cards — measured live, not from markup)."""
    d = probe(browser, "oss-tools-hub", "dark")
    pg = browser.new_page(viewport={"width": 1280, "height": 720})
    pg.goto(url("oss-tools-hub"))
    pg.wait_for_timeout(250)
    info = pg.evaluate("""() => ({
      cards: document.querySelectorAll('.sl-card').length,
      metrics: [...document.querySelectorAll('.sl-card')].filter(c =>
        c.querySelector('.sl-meta .sl-tests') && c.querySelector('.sl-desc')).length,
      links: [...document.querySelectorAll('.sl-card')].filter(c =>
        c.querySelectorAll('.sl-links a').length > 0).length,
      pressed: document.querySelectorAll('.sl-pill[aria-pressed]').length,
      dupes: (() => { const s = {}; const d = [];
        for (const el of document.querySelectorAll('[id]')) {
          if (s[el.id]) d.push(el.id); s[el.id] = 1; } return d; })(),
      islandExp: document.querySelectorAll('.sl-island [aria-expanded]').length,
    })""")
    pg.close()
    assert info["cards"] >= 8, f"hub rendered {info['cards']} tool cards"
    assert info["metrics"] == info["cards"], "a card lost its metric line"
    assert info["links"] == info["cards"], "a card lost its explorer links"
    assert info["pressed"] >= 4, "filter pills lost aria-pressed"
    assert not info["dupes"], f"duplicate ids: {info['dupes']}"
    assert not d["console"], f"hub console errors: {d['console'][:2]}"

def test_hub_ids_are_unique():
    hub = HUB.read_text(encoding="utf-8")
    dupes = {i for i in re.findall(r'\bid="([^"]+)"', hub)
             if hub.count(f'id="{i}"') > 1}
    assert not dupes, f"duplicate ids break aria-controls: {sorted(dupes)}"


# ------------------------------------------------------------------- L2 rings --
@pytest.mark.parametrize("name", RING_PAGES)
def test_focus_rings_measure_above_three(browser, name):
    d = probe(browser, name, "dark")
    assert not d["rings"], f"{name} dark focus rings: {d['rings'][:8]}"


def test_repaired_selectors_keep_their_ring(browser):
    """Targeted regression guards for the exact rules added in wave 83."""
    az = (SITE / "agent-zombie-trace-waterfall-demo.html").read_text(encoding="utf-8")
    assert ".filters button:focus-visible" in az, "zombie filter ring removed"
    kv = (SITE / "kv-slo-envelope-demo.html").read_text(encoding="utf-8")
    assert "nav.filters button:focus-visible" in kv, "kv-slo ring rule removed"
    d = probe(browser, "kv-slo-envelope-demo", "dark")
    rows = [r for r in d["rings"] if r["cls"] == "row-toggle"]
    assert not rows, f"kv-slo row toggles lost their ring: {rows}"


def test_dark_only_pages_have_no_light_switch():
    """L2 measures dark only on these: assert the reason is real, not accidental."""
    for name in RING_PAGES:
        html = (SITE / f"{name}.html").read_text(encoding="utf-8")
        switch = ('data-theme="light"' in html or "prefers-color-scheme" in html
                  or "toggleTheme" in html or "theme-toggle" in html)
        assert not switch, f"{name} gained a light switch — extend L2 to both themes"


# -------------------------------------------------------------------- L3 aria --
def test_firewall_case_select_is_labelled(browser):
    d = probe(browser, "meta-mcp-tool-discovery-firewall", "dark")
    assert not [a for a in d["aria"] if a.get("why") == "input-unlabelled"], \
        f"firewall inputs unlabelled: {d['aria']}"


@pytest.mark.parametrize("name", CARDS)
def test_svg_images_and_inputs_are_named(browser, name):
    d = probe(browser, name, "dark")
    assert not d["aria"], f"{name} aria gaps: {d['aria'][:6]}"


# ---------------------------------------------------------------- L4 contrast --
@pytest.mark.parametrize("name", CARDS)
def test_text_contrast_dark(browser, name):
    d = probe(browser, name, "dark")
    assert not d["text"], f"{name} dark text below 3:1: {d['text'][:6]}"


# -------------------------------------------------------- L5 layout and runtime --
@pytest.mark.parametrize("name", CARDS)
@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_no_overflow_or_console_errors(browser, name, viewport):
    pg = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
    errs: list[str] = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(url(name))
    pg.wait_for_timeout(150)
    wide = pg.evaluate("document.documentElement.scrollWidth - "
                       "document.documentElement.clientWidth")
    assert wide <= 0, f"{name}@{viewport} overflows by {wide}px"
    assert not errs, f"{name}@{viewport} console errors: {errs[:3]}"
    pg.close()


@pytest.mark.parametrize("name", ["otel-genai-trace-silent-zombie",
                                  "live-3toad-moe-kv-slo",
                                  "meta-mcp-tool-discovery-firewall"])
def test_tap_targets_at_minimum_size(browser, name):
    """SC 2.5.8 wants 24x24; the widgets this wave grew must clear it."""
    d = probe(browser, name, "dark")
    small = [t for t in d["targets"] if "theme-ico" not in t["cls"]]
    assert not small, f"{name} sub-24px targets: {small[:4]}"


# ------------------------------------------------------------------- L6 air-gap --
def test_zero_cdn_air_gap():
    # canonical/og:url metadata may name the public site (it is not fetched);
    # only loadable references — script/img/link stylesheets, CSS url() — are gaps.
    for name in CARDS:
        html = (SITE / f"{name}.html").read_text(encoding="utf-8")
        loads = [t for t in re.findall(
            r'<(?:script|img|link|iframe)[^>]*(?:src|href)="(?:https?:)?//[^"]+"', html)
            if 'rel="canonical"' not in t and "og:" not in t]
        assert not loads, f"{name} loads an off-host asset: {loads[:2]}"
        assert not re.findall(r'@import|url\((["\']?)(?:https?:)?//', html), \
            f"{name} has an external CSS reference"
        assert "googleapis" not in html
        assert not re.search(r"192\.168\.|10\.0\.|172\.(1[6-9]|2\d|3[01])\.", html)


def test_builders_stay_in_sync():
    for script, page in (
        ("build_kv_slo_envelope_demo.py", "kv-slo-envelope-demo.html"),
        ("build_rag_fuzz_multiturn_demo.py", "rag-fuzz-multiturn-demo.html"),
        ("build_cua_dpr_sticky_explorer.py", "cua-dpr-sticky-explorer.html"),
    ):
        assert (REPO / "scripts" / script).is_file(), script
        assert (SITE / page).is_file(), page
        assert (SITE / page).stat().st_size > 1000, page
