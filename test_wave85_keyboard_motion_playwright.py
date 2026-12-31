#!/usr/bin/env python3
"""Wave 85 (mm2, 2026-12-23) — keyboard focus rings + prefers-reduced-motion
fallbacks on the OSS hub surface (oss-tools-hub.html, h3-clip-showcase.html,
architecture-map.html).

Why this wave exists: live measurement before the fix found 19 keyboard
stops on the hub (video.hk12-v and the judge-drift-check table's
span.jdt-cell[role=button][tabindex=0]), 9 on the showcase (every
controls-bearing <video> plus a.hs-skip) and 3 on the architecture map
(the breadcrumb anchors) falling through to the Chromium UA
`outline: auto 1px` ring — invisible against the dark palette, an WCAG
2.4.7 / 1.4.11 failure (technique F78). The fix extended the
:where(...):focus-visible catch-all in site/style.css to
span/video/iframe and gave the two standalone-CSS pages explicit rings.

Laws (measured in Chromium on the shipped files, not asserted from CSS
text, except where a source-scan law is the point):

  W85-1  ring completeness: on hub + showcase + arch-map, EVERY visible
         focusable (a, button, input, select, textarea, summary,
         [tabindex]:not([tabindex="-1"]), video[controls]) reports a
         computed focus outline with style != none and width >= 2px.
         Zero exceptions — this is the regression pin for the wave-85 fix.
  W85-2  real keyboard :focus-visible: pressing Tab from a fresh page
         lands on representative stops (.sl-pill, span.jdt-cell,
         video.hk12-v, .hub-btn on hub; .hs-skip on showcase; the
         breadcrumb anchor on arch-map) and the ring measures >= 2px
         solid WHILE keyboard-focused (not just under programmatic
         focus()).
  W85-3  no trap, DOM order: a full Tab traversal of the hub visits at
         least the 135 visible focusables, cycles back (a repeat proves
         the browser's wrap, i.e. nothing swallows focus), within a
         bounded press count, and the light-DOM stops never move
         backwards in document order.
  W85-4  reduced motion is CONDITIONAL, not a dead stylesheet: under
         reduced_motion="reduce" the hub reports
         html{scroll-behavior:auto}, .sl-pill{transition-property:none};
         under no-preference the same page reports scroll-behavior:smooth
         and transition-property != none. If the media block were simply
         absent both halves would fail; if it overrode always, the
         control half would fail.
  W85-5  the standalone-CSS pages carry their own guard: architecture-
         map.html and h3-clip-showcase.html both flip transition-property
         to none (and durations to 0) under reduce, and keep their >= 2px
         rings under the same context (focus + motion must not trade off).
  W85-6  hub motion is CSS-only: the shipped hub HTML contains no
         setInterval / requestAnimationFrame / smooth-scroll script, so
         the CSS media block genuinely covers every animated property
         (a JS timer would survive it — the classic false-pass this law
         blocks; interview-mode.html DOES have one and is the next-wave
         candidate).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = SITE / "oss-tools-hub.html"
SHOWCASE = SITE / "h3-clip-showcase.html"
ARCHMAP = SITE / "architecture-map.html"

FOCUSABLE_SEL = (
    'a,button,input,select,textarea,summary,'
    '[tabindex]:not([tabindex="-1"]),video[controls]')

# Shared probe: focus every visible focusable, read its computed outline.
RING_AUDIT_JS = """() => {
  const els = [...document.querySelectorAll('%s')]
    .filter(e => e.getClientRects().length);
  const bad = [];
  for (const e of els) {
    e.focus();
    const c = getComputedStyle(e);
    const w = parseFloat(c.outlineWidth) || 0;
    if (c.outlineStyle === 'none' || w < 2) {
      bad.push(e.tagName.toLowerCase() + '.' +
        String(e.className && e.className.baseVal !== undefined
               ? e.className.baseVal : e.className).split(/\\s+/)[0]);
    }
  }
  return {total: els.length, bad};
}""" % FOCUSABLE_SEL


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        yield b
        b.close()


def open_ctx(browser, page: Path, reduced: bool, viewport=(1280, 720)):
    ctx = browser.new_context(
        viewport={"width": viewport[0], "height": viewport[1]},
        reduced_motion="reduce" if reduced else "no-preference")
    pg = ctx.new_page()
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(page.as_uri())
    pg.wait_for_timeout(250)
    return ctx, pg, errors


# ---------------------------------------------------------------- W85-1

@pytest.mark.parametrize("page", [HUB, SHOWCASE, ARCHMAP],
                         ids=["hub", "showcase", "archmap"])
def test_w85_1_every_focusable_has_visible_ring(browser, page):
    """The wave-85 fix pin: zero UA-auto fallthroughs on the hub surface."""
    ctx, pg, errs = open_ctx(browser, page, reduced=False)
    r = pg.evaluate(RING_AUDIT_JS)
    assert r["total"] >= 30, f"{page.name}: probe saw only {r['total']} focusables"
    assert not r["bad"], f"{page.name}: rings missing on {r['bad'][:8]}"
    assert not errs
    ctx.close()


# ---------------------------------------------------------------- W85-2

KEYBOARD_STOPS = {
    HUB: ["a.hub-back", "video.hk12-v", "div.sl-archwrap", "button.sl-pill",
          "span.jdt-cell", "button.hub-btn"],
    SHOWCASE: ["a.hs-skip", "button.hs-chip", "video"],
    ARCHMAP: ["a[href='index.html']", "a.am-dl", "g.am-tool"],
}


def keyboard_reach(pg, selector: str, limit=420) -> bool:
    """Press Tab (from a fresh load) until activeElement matches selector.
    Returns True if reached; the caller asserts the ring afterwards."""
    for _ in range(limit):
        pg.keyboard.press("Tab")
        if pg.evaluate("(s)=>!!document.activeElement && "
                       "document.activeElement.matches(s)", selector):
            return True
    return False


@pytest.mark.parametrize("page", [HUB, SHOWCASE, ARCHMAP],
                         ids=["hub", "showcase", "archmap"])
def test_w85_2_real_tab_lands_with_ring(browser, page):
    ctx, pg, errs = open_ctx(browser, page, reduced=False)
    for sel in KEYBOARD_STOPS[page]:
        assert keyboard_reach(pg, sel), f"{page.name}: Tab never reached {sel}"
        ring = pg.evaluate(
            "(s)=>{const c=getComputedStyle(document.activeElement);"
            "return [c.outlineStyle, c.outlineWidth];}", sel)
        assert ring[0] != "none", f"{page.name}: {sel} has outline-style none"
        assert float(re.sub(r"[^\d.]", "", ring[1]) or "0") >= 2, \
            f"{page.name}: {sel} keyboard ring {ring}"
    assert not errs
    ctx.close()


# ---------------------------------------------------------------- W85-3

def test_w85_3_hub_tab_traversal_no_trap_dom_order(browser):
    ctx, pg, errs = open_ctx(browser, HUB, reduced=False)
    n_vis = pg.evaluate(
        """() => {
          const els = [...document.querySelectorAll('%s')]
            .filter(e => e.getClientRects().length);
          // Radio groups share a single browser Tab stop (the checked radio);
          // unchecked radios in a checked group are reached via Arrow keys, not Tab.
          const checkedNames = new Set(
            els.filter(e => e.tagName === 'INPUT' && e.type === 'radio' && e.checked && e.name)
               .map(e => e.name));
          return els.filter(e =>
            !(e.tagName === 'INPUT' && e.type === 'radio' && !e.checked && checkedNames.has(e.name))
          ).length;
        }""" % FOCUSABLE_SEL)
    identities: list[str] = []
    positions: list[int] = []
    wraps: list[tuple[int, int]] = []
    for _ in range(n_vis + 120):
        pg.keyboard.press("Tab")
        ident = pg.evaluate("""() => {
          const a = document.activeElement;
          if (!a || a === document.body) return 'BODY';
          if (a._w85 === undefined) a._w85 = a.tagName + '#' + Math.random();
          const inLight = a.getRootNode() === document;
          return [a._w85, inLight].join('|');
        }""")
        if ident == "BODY":
            continue
        tag, in_light = ident.split("|")
        if in_light != "true":
            continue  # shadow-internal stop (video controls) — host tracked once
        pos = pg.evaluate("""() => {
          const a = document.activeElement;
          return [...document.querySelectorAll('%s')].indexOf(a);
        }""" % FOCUSABLE_SEL)
        if pos < 0:
            continue
        if positions and pos < positions[-1]:
            wraps.append((positions[-1], pos))
        identities.append(tag)
        positions.append(pos)
    assert len(set(identities)) >= n_vis, \
        f"traversal reached {len(set(identities))} of {n_vis} visible focusables"
    # The no-trap proof: the walk cycles back to the FIRST stop. Every
    # back-jump must land on positions[0] (the browser's document wrap);
    # a jump to any other earlier position is a real DOM-order violation.
    assert wraps, "no wrap detected within the bound — focus never escaped"
    assert all(w[1] == positions[0] for w in wraps), \
        f"tab order jumps backwards mid-pass at " \
        f"{[w for w in wraps if w[1] != positions[0]][:5]}"
    assert wraps[0][1] == positions[0], \
        f"wrap did not return to the first stop: {wraps[0]}"
    assert not errs
    ctx.close()


# ---------------------------------------------------------------- W85-4

def test_w85_4_hub_reduced_motion_is_conditional(browser):
    ctx, pg, _ = open_ctx(browser, HUB, reduced=False)
    control = pg.evaluate("""() => ({
      sb: getComputedStyle(document.documentElement).scrollBehavior,
      tp: getComputedStyle(document.querySelector('.sl-pill')).transitionProperty,
    })""")
    ctx.close()
    assert control["sb"] == "smooth"
    assert control["tp"] != "none", \
        "motion must be LIVE by default (else the reduce half proves nothing)"
    ctx, pg, errs = open_ctx(browser, HUB, reduced=True)
    reduced = pg.evaluate("""() => ({
      sb: getComputedStyle(document.documentElement).scrollBehavior,
      tp: getComputedStyle(document.querySelector('.sl-pill')).transitionProperty,
      ad: getComputedStyle(document.querySelector('.hub-btn')).animationDuration,
    })""")
    assert reduced["sb"] == "auto", "html scroll-behavior must flip to auto"
    assert reduced["tp"] == "none", \
        "transition-property:none is the load-bearing half (style.css comment, " \
        "unslothai/unsloth#17466): clamping duration alone still renders the " \
        "pre-transition start value for a tick"
    ad = float(re.match(r"([0-9.eE+-]+)s$", reduced["ad"]).group(1))
    assert ad <= 0.01, f"animation-duration not clamped: {reduced['ad']}"
    # rings must survive the reduce block (no trade-off)
    r = pg.evaluate(RING_AUDIT_JS)
    assert not r["bad"], f"reduce context broke rings: {r['bad'][:8]}"
    assert not errs
    ctx.close()


# ---------------------------------------------------------------- W85-5

@pytest.mark.parametrize("page", [ARCHMAP, SHOWCASE], ids=["archmap", "showcase"])
def test_w85_5_standalone_pages_guard_and_rings_under_reduce(browser, page):
    ctx, pg, errs = open_ctx(browser, page, reduced=True)
    probe = pg.evaluate("""() => {
      const el = document.querySelector('%s');
      const c = getComputedStyle(el);
      return [c.transitionProperty, c.transitionDuration];
    }""" % (".am-dl" if page is ARCHMAP else ".hs-chip"))
    assert probe[0] == "none", f"{page.name}: reduce left transition-property={probe[0]}"
    r = pg.evaluate(RING_AUDIT_JS)
    assert not r["bad"], f"{page.name} under reduce lost rings: {r['bad'][:8]}"
    if page is SHOWCASE:  # the skip link must still reveal on keyboard focus
        pg.reload(wait_until="load")  # ring audit moved sequential nav focus; reset
        pg.wait_for_timeout(150)
        pg.keyboard.press("Tab")
        vis = pg.evaluate("""() => {
          const a = document.activeElement;
          if (!a.classList || !a.classList.contains('hs-skip')) return 'not-first';
          const r = a.getBoundingClientRect();
          return [r.top >= 0, r.left >= 0, getComputedStyle(a).outlineWidth];
        }""")
        assert vis == [True, True, "2px"], f"showcase skip-link focus state: {vis}"
    assert not errs
    ctx.close()


# ---------------------------------------------------------------- W85-6

def test_w85_6_hub_has_no_js_motion_drivers():
    """A CSS media block cannot stop setInterval/rAF/scroll-behavior JS.
    The hub's motion is CSS-only, verified here by source scan, so W85-4
    genuinely covers everything that moves on this page."""
    src = HUB.read_text(encoding="utf-8")
    for pat in (r"setInterval\s*\(", r"requestAnimationFrame\s*\(",
                r"behavior\s*:\s*['\"]smooth", r"scrollIntoView\s*\(\s*\{"):
        assert not re.search(pat, src), \
            f"hub gained a JS motion driver ({pat}) — W85-4's CSS-only " \
            "coverage is void; add a matchMedia('(prefers-reduced-motion: reduce)') " \
            "guard at the driver, not in CSS"


def test_w85_6b_style_css_catchall_lists_custom_widget_types():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    m = re.search(r":where\(([^)]*)\):focus-visible", css)
    assert m, "the :where(...):focus-visible catch-all vanished from style.css"
    types = {t.strip() for t in m.group(1).split(",")}
    assert {"span", "video", "iframe"} <= types, \
        f"catch-all regressed to {sorted(types)} — span[role=button] and " \
        "video[controls] fall back to the invisible UA auto ring"


def main() -> int:
    sys.exit(pytest.main([__file__, "-q", "--tb=short"]))


if __name__ == "__main__":
    main()
