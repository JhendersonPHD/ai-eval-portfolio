"""W404 — mobile table scroll polish.

The .tw floors were blanket literals (560px desktop / 480px mobile), which
forced a horizontal swipe on every table narrower than the floor: measured
2026-12-30 at 390px, 147 .tw wrappers overflowed, 82 of them purely
artificially (natural content width already fit). Fix: clamp both floors to
min(560px,100%) / min(480px,100%) — the floor survives on wide viewports and
collapses to the container on narrow ones — and give genuinely-wide tables a
pure-CSS scroll affordance (scrolling-shadows: content-pinned `local` covers
over viewport-pinned `scroll` shadows) so "there is more to the right" is
visible without JS.
"""
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
CSS = (SITE / "style.css").read_text(encoding="utf-8")

MOBILE_CLAMP = ".tw table{min-width:min(480px,100%)}"
DESKTOP_CLAMP = ".tw table{min-width:min(560px,100%)}"


def test_style_css_floors_are_clamped():
    assert DESKTOP_CLAMP in CSS
    assert MOBILE_CLAMP in CSS
    # blanket literals must be gone from the shared stylesheet
    assert not re.search(r"\.tw table\{min-width:480px\}", CSS)
    assert not re.search(r"\.tw table\{min-width:560px\}", CSS)


def test_no_blanket_floor_survives_inline():
    hits = [
        p.name
        for p in sorted(SITE.glob("*.html"))
        if re.search(
            r"\.tw table\{min-width:(480|560)px\}",
            p.read_text(encoding="utf-8", errors="ignore"),
        )
    ]
    assert hits == [], hits


def test_scroll_affordance_declared():
    block = re.search(r"\.tw\{background:(.*?)\}\n", CSS, re.S)
    assert block, ".tw background affordance rule missing"
    body = block.group(1)
    # two local content-edge covers + two scroll viewport-edge shadows
    assert body.count("local") == 2, body
    assert body.count("scroll") >= 2, body
    assert "linear-gradient(90deg" in body and "linear-gradient(-90deg" in body
    assert "var(--panel)" in body and "var(--line)" in body


MOBILE_PAGES = [
    "index.html",
    "eval-pipeline-production.html",
    "audit.html",
    "golden-set-construction.html",
    "case-study-readability-lab.html",
]

JS = """() => {
  const tws = [...document.querySelectorAll('.tw')];
  const overflowing = tws.filter(t => t.scrollWidth > t.clientWidth + 1);
  return {
    pageScroll: document.documentElement.scrollWidth,
    twCount: tws.length,
    overflowCount: overflowing.length,
    // every overflowing wrapper must carry the multi-layer affordance
    affordanceMissing: overflowing.filter(t =>
      (getComputedStyle(t).backgroundImage.match(/linear-gradient/g) || [])
        .length < 4).length,
    // a fitting table must not be forced wide by a blanket floor
    forcedWide: tws.filter(t => {
      const tb = t.querySelector('table');
      return tb && parseFloat(getComputedStyle(t).width) < 480
        && tb.getBoundingClientRect().width > t.clientWidth + 1
        && t.scrollWidth <= t.clientWidth + 1;
    }).length,
    // mobile pinned row headers still engage where they exist
    pinnedRowHeads: tws.reduce((n, t) => n + [...t.querySelectorAll('tbody th')]
      .filter(th => getComputedStyle(th).position === 'sticky').length, 0),
  };
}"""


@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.mark.parametrize("page", MOBILE_PAGES)
def test_390px_scroll_behaviour(browser, page):
    pg = browser.new_page(viewport={"width": 390, "height": 844})
    pg.goto((SITE / page).resolve().as_uri())
    pg.wait_for_timeout(250)
    m = pg.evaluate(JS)
    pg.close()
    assert m["pageScroll"] <= 390, (page, m)
    assert m["twCount"] > 0, (page, m)
    assert m["affordanceMissing"] == 0, (page, m)
    assert m["forcedWide"] == 0, (page, m)


def test_wide_table_still_scrolls(browser):
    """Genuinely-wide tables keep swiping AND can be scrolled to the end."""
    pg = browser.new_page(viewport={"width": 390, "height": 844})
    pg.goto((SITE / "eval-pipeline-production.html").resolve().as_uri())
    pg.wait_for_timeout(250)
    wide = pg.evaluate("""() => {
      const t = [...document.querySelectorAll('.tw')]
        .find(w => w.scrollWidth > w.clientWidth + 1);
      if (!t) return null;
      t.scrollLeft = 9999;
      return {scrollable: t.scrollWidth > t.clientWidth + 1,
              reachedEnd: t.scrollLeft > 0};
    }""")
    pg.close()
    assert wide and wide["scrollable"] and wide["reachedEnd"], wide
