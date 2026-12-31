"""W379 mm2 — portfolio nav, skip-link focus, dark/light contrast polish.

Covers site/style.css, site/architecture.html, site/audit.html,
site/index.html + site/landing.js:
  * skip-link: exactly one per page, href="#main", target exists,
    48px min-height, focus ring outline >= 2px (WCAG 2.4.7 / 2.4.13).
  * self-locating nav: aria-current="page" links on architecture/audit
    styled with the accent token (new .nav nav a[aria-current] rule);
    landing scroll-spy mirrors is-current with aria-current="true".
  * contrast: h1 / nav-link / active-nav-link / skip-link pairs >= 4.5:1
    (WCAG SC 1.4.3) in BOTH themes for style.css pages, dark for landing.

Static pins run first; live Chromium pins use the W378 fixture pattern
(launch inside the fixture, verbatim skip reason — never at collection).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"
PAGES = ["index.html", "architecture.html", "audit.html"]
HTML = {p: (SITE / p).read_text(encoding="utf-8") for p in PAGES}
CSS = (SITE / "style.css").read_text(encoding="utf-8")
LANDING_JS = (SITE / "landing.js").read_text(encoding="utf-8")

ACCENT_DARK = "rgb(91, 157, 255)"     # --accent #5b9dff
ACCENT_LIGHT = "rgb(29, 78, 216)"      # --accent #1d4ed8


# ------------------------------------------------------------- static pins
@pytest.mark.parametrize("page", PAGES)
def test_p1_skip_link_unique_and_target_exists(page):
    h = HTML[page]
    links = re.findall(r'<a class="skip-link" href="([^"]+)">', h)
    assert links == ["#main"], f"{page}: exactly one skip-link -> #main"
    assert re.search(r'<main id="main"', h), f"{page}: <main id=main> must exist"


def test_p2_focus_ring_hardened():
    # global focus-visible rule must keep 2px outline AND gain the halo
    m = re.search(r"a:focus-visible,button:focus-visible[^\n]*", CSS)
    assert m, "global focus-visible rule missing"
    rule = m.group(0)
    assert "outline:2px solid var(--accent)" in rule
    assert "box-shadow:0 0 0 5px color-mix(in srgb,var(--accent) 30%,transparent)" in rule, \
        "W379 halo (WCAG 2.4.13 area/thickness aid) missing"


def test_p3_nav_active_indicator_rule():
    assert re.search(r"\.nav nav a\[aria-current=\"page\"\]", CSS), \
        "style.css must style the active nav link"
    rule = re.search(r"\.nav nav a\[aria-current=\"page\"\][^\n]*\{([^}]*)\}", CSS).group(1)
    assert "color:var(--accent)" in rule and "font-weight:650" in rule


def test_p4_skip_link_min_height_48():
    m = re.search(r"\.skip-link\{[^}]*\}", CSS).group(0)
    assert "min-height:48px" in m, "skip-link tap target must be >= 48px"


def test_p5_architecture_self_locating_link():
    nav = re.search(r'<div class=nav-links>.*?</div>', HTML["architecture.html"], re.S).group(0)
    assert 'href="architecture.html" aria-current="page"' in nav, \
        "architecture.html nav must link to itself with aria-current"
    assert nav.count("aria-current") == 1
    assert "Playground" in nav and "Proof matrix" in nav, "existing links preserved"


def test_p6_audit_active_marker_present():
    nav = re.search(r'<div class="nav-links">.*?</div>', HTML["audit.html"], re.S).group(0)
    assert 'href="audit.html" aria-current="page"' in nav


def test_p7_landing_scrollspy_sets_aria_current():
    assert "a.setAttribute('aria-current', 'true')" in LANDING_JS
    assert "a.removeAttribute('aria-current')" in LANDING_JS
    assert "classList.toggle('is-current', cur)" in LANDING_JS, \
        "visual is-current must keep its class path"


@pytest.mark.parametrize("page", ["architecture.html", "audit.html"])
def test_p8_all_nav_file_links_resolve(page):
    m = re.search(r'<div class="?(?:nav-links|nav-shell)[^>]*>(.*?)</div>', HTML[page], re.S)
    assert m, f"{page}: nav-links block not found"
    nav = m.group(1)
    for href in re.findall(r'href="([^"#]+\.html)"', nav):
        assert (SITE / href).exists(), f"{page} nav dead link: {href}"


# ---------------------------------------------------------------- live pins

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


def _open(br, page):
    ctx = br.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.goto((SITE / page).resolve().as_uri())
    pg.wait_for_selector(".skip-link")
    return ctx, pg


_CONTRAST_FN = """([fgSel, bgFallback]) => {
  // Chromium resolves color-mix() to `color(srgb r g b / a)` with 0-1
  // components, rgb()/rgba() with 0-255. Normalise both before luminance.
  const chan = s => { const m = s.match(/[-\\d.]+/g) || []; return m[0] !== undefined && Number(m[0]) <= 1 && /^color\\(/.test(s) ? m.slice(0,3).map(n => Number(n)*255) : m.slice(0,3).map(Number); };
  const lin = c => { c /= 255; return c <= 0.03928 ? c/12.92 : Math.pow((c+0.055)/1.055, 2.4); };
  const lum = s => { const [r,g,b] = chan(s);
    return 0.2126*lin(r) + 0.7152*lin(g) + 0.0722*lin(b); };
  const eff = el => {  // first non-transparent ancestor bg under the element
    let n = el;
    while (n && n !== document.documentElement) {
      const b = getComputedStyle(n).backgroundColor;
      const m = (b.match(/[-\\d.]+/g) || []);
      if (m.length && !(m.length === 4 && Number(m[3]) === 0)) return b;
      n = n.parentElement;
    }
    return getComputedStyle(document.body).backgroundColor;
  };
  const el = document.querySelector(fgSel);
  if (!el) return null;
  const fg = getComputedStyle(el).color;
  const bg = eff(el) || bgFallback;
  const L1 = lum(fg), L2 = lum(bg);
  return {ratio: (Math.max(L1,L2)+0.05)/(Math.min(L1,L2)+0.05), fg, bg};
}"""


@pytest.mark.parametrize("page", PAGES)
def test_p9_skip_link_revealed_on_tab(live, page):
    ctx, pg = _open(live, page)
    pg.keyboard.press("Tab")
    info = pg.evaluate("""() => {
      const a = document.activeElement;
      const cs = getComputedStyle(a);
      const r = a.getBoundingClientRect();
      return {cls: a.className, outline: cs.outlineWidth,
              style: cs.outlineStyle, top: r.top, left: r.left,
              h: r.height, visible: r.width > 60 && r.top >= 0 && r.top < 80};
    }""")
    assert "skip-link" in info["cls"], f"{page}: first Tab must focus the skip-link, got {info}"
    assert info["visible"], f"{page}: skip-link must land inside viewport top on focus {info}"
    assert info["h"] >= 44, f"{page}: skip-link height {info['h']}"
    ow = float(info["outline"].replace("px", ""))
    assert ow >= 2 and info["style"] == "solid", f"{page}: focus outline {info}"
    ctx.close()


@pytest.mark.parametrize("page", ["architecture.html", "audit.html"])
def test_p10_active_nav_accent_both_themes(live, page):
    ctx, pg = _open(live, page)
    for theme, want in (("dark", ACCENT_DARK), ("light", ACCENT_LIGHT)):
        pg.evaluate("t => document.documentElement.setAttribute('data-theme', t)", theme)
        got = pg.evaluate("""() => {
          const a = document.querySelector('.nav-links a[aria-current="page"]');
          return {color: getComputedStyle(a).color,
                  weight: getComputedStyle(a).fontWeight};
        }""")
        assert got["color"] == want, f"{page}/{theme}: active link color {got}"
        assert int(got["weight"]) >= 600, f"{page}/{theme}: active link weight {got}"
    ctx.close()


@pytest.mark.parametrize("page", ["architecture.html", "audit.html"])
def test_p11_contrast_floor_both_themes(live, page):
    ctx, pg = _open(live, page)
    for theme in ("dark", "light"):
        pg.evaluate("t => document.documentElement.setAttribute('data-theme', t)", theme)
        pg.wait_for_timeout(60)
        for sel in ("h1", ".nav-links a", '.nav-links a[aria-current="page"]', ".skip-link"):
            res = pg.evaluate(_CONTRAST_FN, [sel, None])
            assert res, f"{page}/{theme}: {sel} missing"
            assert res["ratio"] >= 4.5, \
                f"{page}/{theme}: {sel} contrast {res['ratio']:.2f} < 4.5 ({res['fg']} on {res['bg']})"
    ctx.close()


def test_p12_theme_toggle_click_flips(live):
    for page in ("architecture.html", "audit.html"):
        ctx, pg = _open(live, page)
        before = pg.evaluate("document.documentElement.getAttribute('data-theme')")
        assert before == "dark", f"{page}: default theme dark, got {before}"
        pg.click("button.tbtn.theme")
        after = pg.evaluate("document.documentElement.getAttribute('data-theme')")
        assert after == "light", f"{page}: theme click must flip to light, got {after}"
        ctx.close()


def test_p13_landing_contrast_floor_dark(live):
    ctx, pg = _open(live, "index.html")
    for sel in ("h1", ".nav-shell .nav-links a"):
        res = pg.evaluate(_CONTRAST_FN, [sel, None])
        assert res, f"index: {sel} missing"
        assert res["ratio"] >= 4.5, f"index: {sel} contrast {res['ratio']:.2f} < 4.5 {res}"
    ctx.close()
