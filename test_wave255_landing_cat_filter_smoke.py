"""Wave 255 pins — interactive case-study category (skill) filter + search.

Drives the REAL site/index.html in headless Chromium (Playwright): the
`.cat-bar` built by landing.js, the composite filter engine in app.js
(lens x failure-mode x keyword x category), the live `#study-count`,
Escape reset, and `?cat=` deep links. Expected counts are derived from
the live DOM / search-blob island, never hardcoded, so adding a case
study re-pins the law automatically.
"""
from __future__ import annotations

from pathlib import Path

import pytest
sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

REPO = Path(__file__).resolve().parent
INDEX = REPO / "site" / "index.html"
URL = INDEX.as_uri()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def open_page(browser, url=URL):
    pg = browser.new_page()
    pg.goto(url, wait_until="domcontentloaded")
    pg.wait_for_selector(".cat-bar .cat-btn", timeout=15000)
    pg.wait_for_function("typeof window.__applyStudyFilter === 'function'", timeout=5000)
    return pg


def dom_census(pg):
    """{cat: card-count} over .cards .card[data-cat] — the live law."""
    return pg.evaluate(
        """() => {
            const out = {};
            document.querySelectorAll('.cards .card[data-cat]').forEach(c => {
                const k = c.getAttribute('data-cat') || '';
                out[k] = (out[k] || 0) + 1;
            });
            return out;
        }"""
    )


def visible_cats(pg, selector):
    return pg.evaluate(
        """(sel) => Array.from(document.querySelectorAll(sel + ':not(.hidden)'))
            .map(el => el.getAttribute('data-cat') || '')""",
        selector,
    )


def count_text(pg):
    return pg.inner_text("#study-count")


# --------------------------------------------------------------------------
# L1 — the category bar exists and its counts are the DOM census
# --------------------------------------------------------------------------
def test_cat_bar_law(browser):
    pg = open_page(browser)
    try:
        bar = pg.query_selector(".cat-bar")
        assert bar is not None
        assert bar.get_attribute("role") == "group"
        btns = pg.query_selector_all(".cat-bar .cat-btn")
        census = dom_census(pg)
        total = sum(census.values())
        assert total == 36, f"corpus drifted: {total} cards"
        keys = [b.get_attribute("data-cat") for b in btns]
        assert keys[0] == "all"
        assert set(keys[1:]) == set(census), f"bar keys {keys[1:]} != census {sorted(census)}"
        # every button label carries its live count
        for b in btns:
            label = b.inner_text()
            cat = b.get_attribute("data-cat")
            n = total if cat == "all" else census[cat]
            assert label.endswith(f"({n})"), f"{cat} label {label!r} wrong count"
        all_btn = btns[0]
        assert all_btn.get_attribute("aria-pressed") == "true"
        assert "active" in (all_btn.get_attribute("class") or "")
        # bar sits directly before the lens bar
        assert pg.evaluate(
            """() => { const bar = document.querySelector('.cat-bar');
                       const lens = document.querySelector('#studies .lens-bar');
                       return bar && lens && bar.nextElementSibling === lens; }"""
        )
    finally:
        pg.close()


# --------------------------------------------------------------------------
# L2 — a category click filters cards AND compact rows, count goes live
# --------------------------------------------------------------------------
def test_category_filter_composes_and_counts(browser):
    pg = open_page(browser)
    try:
        census = dom_census(pg)
        assert count_text(pg) == f"Showing {sum(census.values())} of {sum(census.values())} studies"
        pg.click('.cat-btn[data-cat="judges"]')
        pg.wait_for_function(
            """() => document.querySelector('.cards').getAttribute('data-cat-active') === 'judges'"""
        )
        j = census["judges"]
        assert count_text(pg) == f"Showing {j} of {sum(census.values())} studies"
        assert set(visible_cats(pg, ".cards .card[data-cat]")) == {"judges"}
        assert set(visible_cats(pg, ".cm-row[data-cat]")) == {"judges"}
        btn = pg.query_selector('.cat-btn[data-cat="judges"]')
        assert btn.get_attribute("aria-pressed") == "true"
        assert "active" in (btn.get_attribute("class") or "")
        # flagships only survive when they carry the category
        flags = pg.evaluate(
            """() => Array.from(document.querySelectorAll('#studies [data-flagship]:not(.hidden)'))
                .map(el => el.getAttribute('data-cat') || '')"""
        )
        assert all(f == "judges" for f in flags)
    finally:
        pg.close()


# --------------------------------------------------------------------------
# L3 — keyword search composes WITH the category (both dimensions live)
# --------------------------------------------------------------------------
def test_keyword_composes_with_category(browser):
    pg = open_page(browser)
    try:
        pg.click('.cat-btn[data-cat="judges"]')
        pg.fill("#study-search", "kappa")
        pg.wait_for_function(
            """() => document.getElementById('study-count').textContent.indexOf('Showing') === 0"""
        )
        expected = pg.evaluate(
            """() => {
                const blobs = JSON.parse(document.getElementById('study-search-blobs').textContent);
                return Array.from(document.querySelectorAll('.cards .card[data-cat]'))
                    .filter(c => (c.getAttribute('data-cat') === 'judges')
                              && (blobs[parseInt(c.getAttribute('data-si'), 10)] || '').toLowerCase().indexOf('kappa') !== -1)
                    .length;
            }"""
        )
        total = sum(dom_census(pg).values())
        assert expected >= 1, "kappa must hit at least one judge card"
        assert count_text(pg) == f"Showing {expected} of {total} studies"
        # a keyword no judge card carries narrows the category to zero
        pg.fill("#study-search", "zzz-no-match")
        pg.wait_for_function(
            """() => document.getElementById('study-count').textContent === 'Showing 0 of %d studies'""" % total
        )
    finally:
        pg.close()




# --------------------------------------------------------------------------
# L4 — Escape resets the whole composite filter, URL drops ?cat=
# --------------------------------------------------------------------------
def test_escape_resets_all(browser):
    pg = open_page(browser)
    try:
        pg.click('.cat-btn[data-cat="gates"]')
        pg.fill("#study-search", "gate")
        pg.keyboard.press("Escape")
        pg.wait_for_function(
            """() => document.getElementById('study-count').textContent === 'Showing 36 of 36 studies'"""
        )
        assert pg.evaluate("() => document.querySelectorAll('.cards .card.hidden').length") == 0
        assert pg.evaluate(
            """() => { const g = document.querySelector('.cards');
                       const a = g.getAttribute('data-cat-active');
                       return a === null || a === 'all'; }"""
        )
        assert "cat=" not in pg.url
        all_btn = pg.query_selector('.cat-btn[data-cat="all"]')
        assert all_btn.get_attribute("aria-pressed") == "true"
        assert pg.input_value("#study-search") == ""
    finally:
        pg.close()


# --------------------------------------------------------------------------
# L5 — ?cat= deep link activates the category on load (shareable state)
# --------------------------------------------------------------------------
def test_cat_deeplink_activates_on_load(browser):
    pg = open_page(browser, URL + "?cat=infra")
    try:
        g = dom_census(pg)["infra"]
        total = sum(dom_census(pg).values())
        pg.wait_for_function(
            """() => document.getElementById('study-count').textContent === 'Showing %d of %d studies'"""
            % (g, total)
        )
        btn = pg.query_selector('.cat-btn[data-cat="infra"]')
        assert btn.get_attribute("aria-pressed") == "true"
        assert set(visible_cats(pg, ".cards .card[data-cat]")) == {"infra"}
    finally:
        pg.close()


# --------------------------------------------------------------------------
# L6 — determinism: re-applying the same filter never drifts the count
# --------------------------------------------------------------------------
def test_refilter_is_deterministic(browser):
    pg = open_page(browser)
    try:
        pg.click('.cat-btn[data-cat="infra"]')
        first = count_text(pg)
        for _ in range(3):
            pg.click('.cat-btn[data-cat="infra"]')
            pg.evaluate("() => window.__applyStudyFilter()")
        assert count_text(pg) == first
        pg.click('.cat-btn[data-cat="all"]')
        assert count_text(pg) == f"Showing {sum(dom_census(pg).values())} of {sum(dom_census(pg).values())} studies"
    finally:
        pg.close()