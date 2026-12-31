#!/usr/bin/env python3
"""test_wave328_study_filter_shortcut_pins.py — W328 "/" search-focus shortcut
+ accessible aria-live count announcements for the case-study explorer.

Wave 148 (neon_1_ci_portfolio, 2026-12-22). Pins:
  * static — the "/" keydown handler exists in site/app.js (guard: no
    modifiers, skips input/textarea/select/contenteditable targets,
    preventDefault + focus + select);
  * static — the count strings carry the "studies" unit in BOTH the JS
    templates and the initial index.html spans (screen readers announce
    "Showing 12 of 36 studies", not a bare "12 of 36");
  * markup — #study-search advertises aria-keyshortcuts="/"; both count
    spans stay aria-live="polite";
  * Playwright — "/" focuses the search from the body; a "/" typed inside
    the field stays typed (no preventDefault recursion); filtering updates
    the announced count; Escape resets to the full census.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
APP_JS = SITE / "app.js"
INDEX = SITE / "index.html"


def _app() -> str:
    return APP_JS.read_text(encoding="utf-8")


def _index() -> str:
    return INDEX.read_text(encoding="utf-8")


def _page():
    from playwright.sync_api import sync_playwright
    return sync_playwright()


def test_slash_handler_wired_static():
    src = _app()
    assert "ev.key!=='/'" in src, "no / keydown guard in app.js"
    assert "fsearch.focus()" in src
    assert "fsearch.select()" in src
    # field targets keep their own "/" (no hijack inside inputs)
    guard = src[src.index("ev.key!=='/'") - 400: src.index("ev.key!=='/'") + 700]
    for tag in ("input", "textarea", "select", "isContentEditable"):
        assert tag in guard, tag


def test_count_units_static():
    src = _app()
    assert "'Showing '+shown+' of '+fcards.length+' studies'" in src
    assert "flagship studies" in src
    html = _index()
    assert ">Showing 36 of 36 studies</span>" in html
    assert ">+ 6 flagship studies (CS 21&ndash;26)</span>" in html


def test_aria_keyshortcuts_and_live_regions():
    html = _index()
    assert 'id="study-search"' in html
    inp = html[html.index('id="study-search"'): html.index(">", html.index('id="study-search"'))]
    assert 'aria-keyshortcuts="/"' in inp
    assert 'aria-label="Search all 36 case studies"' in inp
    for span_id in ("study-count", "flagship-count"):
        seg = html[html.index('id="%s"' % span_id):]
        assert 'aria-live="polite"' in seg[:200], span_id


def test_playwright_slash_focuses_search():
    errors = []
    with _page() as p:
        browser = p.chromium.launch(args=["--allow-file-access-from-files"])
        pg = browser.new_page()
        pg.on("console",
              lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.goto((SITE / "index.html").as_uri())
        pg.wait_for_load_state("load")
        assert pg.evaluate("document.activeElement.tagName") != "INPUT"
        pg.keyboard.press("/")
        assert pg.evaluate("document.activeElement.id") == "study-search"
        browser.close()
    assert not errors, errors


def test_playwright_slash_inside_field_stays_typed():
    with _page() as p:
        browser = p.chromium.launch(args=["--allow-file-access-from-files"])
        pg = browser.new_page()
        pg.goto((SITE / "index.html").as_uri())
        pg.wait_for_load_state("load")
        pg.keyboard.press("/")            # focus via shortcut
        pg.keyboard.type("a/b")           # "/" inside the field types
        assert pg.input_value("#study-search") == "a/b"
        assert pg.evaluate("document.activeElement.id") == "study-search"
        browser.close()


def test_playwright_count_announcement_and_escape_reset():
    errors = []
    with _page() as p:
        browser = p.chromium.launch(args=["--allow-file-access-from-files"])
        pg = browser.new_page()
        pg.on("console",
              lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.goto((SITE / "index.html").as_uri())
        pg.wait_for_load_state("load")
        pg.fill("#study-search", "vulkan")
        text = pg.text_content("#study-count") or ""
        m = re.fullmatch(r"Showing (\d+) of 36 studies", text.strip())
        assert m, text
        n = int(m.group(1))
        assert 0 < n < 36, text           # vulkan narrows but is non-empty
        flagship = pg.text_content("#flagship-count") or ""
        assert "flagship studies" in flagship, flagship
        pg.keyboard.press("Escape")
        assert (pg.text_content("#study-count") or "").strip() \
            == "Showing 36 of 36 studies"
        browser.close()
    assert not errors, errors