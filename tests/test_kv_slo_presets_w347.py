"""Wave 347 — KV SLO preset/reset keyboard controls + mobile table overflow."""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site/kv-slo-simulator.html").resolve().as_uri()
pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402


def _open(page, width=1280):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(PAGE)
    page.wait_for_selector("#kvs-verdict")


def test_preset_buttons_apply_values_via_keyboard():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        _open(page)
        btn = page.locator('button[data-preset="pressure"]')
        btn.focus()
        page.keyboard.press("Enter")
        assert page.locator("#kvs-conc").input_value() == "48"
        assert page.locator("#kvs-ctx").input_value() == "16384"
        assert page.locator("#kvs-cap").input_value() == "4"
        assert page.locator("#kvs-hit").input_value() == "0"
        assert btn.get_attribute("aria-pressed") == "true"
        assert page.locator('button[data-preset="defaults"]').get_attribute("aria-pressed") == "false"
        # Reset via Space (native button behaviour)
        reset = page.locator('button[data-preset="reset"]')
        reset.focus()
        page.keyboard.press("Space")
        assert page.locator("#kvs-conc").input_value() == "8"
        assert page.locator("#kvs-ctx").input_value() == "4096"
        assert page.locator("#kvs-cap").input_value() == "32"
        browser.close()


def test_manual_slider_move_clears_pressed():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        _open(page)
        page.locator('button[data-preset="safe"]').click()
        assert page.locator("#kvs-hit").input_value() == "100"
        page.locator("#kvs-hit").fill("50")
        page.locator("#kvs-hit").dispatch_event("input")
        assert page.locator('button[data-preset="safe"]').get_attribute("aria-pressed") == "false"
        browser.close()


def test_mobile_table_scrolls_without_page_overflow():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        _open(page, width=390)
        page.locator(".kvs-preset-details summary").click()
        outer = page.locator(".kvs-tablewrap")
        inner = page.locator(".kvs-tablewrap .tw")
        assert inner.evaluate("el => el.scrollWidth > el.clientWidth")
        assert page.evaluate("document.documentElement.scrollWidth") <= 391
        assert outer.evaluate("el => getComputedStyle(el).overflowX") == "clip"
        assert inner.evaluate("el => getComputedStyle(el).overflowX") == "auto"
        # W458: the inner .tw carries the visible scroll cue (shadow pair),
        # the outer wrapper is clip so it never silently swallows the scroll.
        att = inner.evaluate("el => getComputedStyle(el).backgroundAttachment")
        assert "local" in att and "scroll" in att
        browser.close()


def test_js_syntax_and_preset_table_matches_js():
    r = subprocess.run(["node", "--check", str(ROOT / "site/kv-slo-sim.js")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    html = (ROOT / "site/kv-slo-simulator.html").read_text()
    js = (ROOT / "site/kv-slo-sim.js").read_text()
    for preset, values in (("pressure", ("48", "16384", "4")), ("safe", ("1", "1024", "64"))):
        assert f'data-preset="{preset}"' in html
        assert preset in js
        for v in values:
            assert v in html and v in js
