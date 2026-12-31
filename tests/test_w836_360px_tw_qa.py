"""W836: 360px Playwright QA — no page-level horizontal scroll, every
.tw scrolls internally (overflow-x auto/scroll), and every .tw is a
focusable labelled region. Closes the W823 deferral."""
import pathlib

import pytest

sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
PAGES = [
    "index.html",
    "proof-matrix.html",
    "recruiter-pack.html",
    "audit.html",
    "golden-set-construction.html",
    "case-study-readability-lab.html",
    "eval-benchmark-reproducibility.html",
]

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
def test_360px_tw_qa(browser, page):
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
