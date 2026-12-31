"""W857: 360px Playwright QA for the six case-study pages.

W836 pinned the same invariants for seven site pages but never ran the
case studies — the pages with the widest .tw tables (up to 17 rows).
Each case study must, at 360px: not scroll the page horizontally, scroll
every .tw internally, and expose every .tw as a focusable labelled region.
"""
import pathlib

import pytest

sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

SITE = pathlib.Path(__file__).resolve().parent.parent / "site" / "case-studies"
PAGES = sorted(p.name for p in SITE.glob("*.html"))
assert PAGES, "no case-study pages"

JS = """() => {
  const tws = [...document.querySelectorAll('.tw')];
  return {
    pageScrollWidth: document.documentElement.scrollWidth,
    twCount: tws.length,
    twNoScroll: tws.filter(t => t.scrollWidth > t.clientWidth + 1
        && !['auto', 'scroll'].includes(getComputedStyle(t).overflowX)).length,
    twNoRegion: tws.filter(t => t.getAttribute('role') !== 'region'
        || !t.getAttribute('aria-label')).length,
    twNoTabindex: tws.filter(t => t.getAttribute('tabindex') !== '0').length,
  };
}"""


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.mark.parametrize("page", PAGES)
def test_case_study_360px_tw_qa(browser, page):
    pg = browser.new_page(viewport={"width": 360, "height": 800})
    pg.goto((SITE / page).resolve().as_uri())
    pg.wait_for_timeout(300)
    m = pg.evaluate(JS)
    pg.close()
    assert m["pageScrollWidth"] <= 360, (page, m)
    assert m["twCount"] > 0, (page, m)
    assert m["twNoScroll"] == 0, (page, m)
    assert m["twNoRegion"] == 0, (page, m)
    assert m["twNoTabindex"] == 0, (page, m)
