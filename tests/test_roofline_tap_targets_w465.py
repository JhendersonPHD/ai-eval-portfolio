"""Wave 465: roofline lab 375px tap-target audit + no-overflow regression.

Wave 438 covered page overflow, contrast, and tab order at 375px but never
measured hit-box sizes. The caveat CS links (CS 21/22/31) rendered 36x19 —
below even the WCAG 2.2 inline-link 24px floor. The .rf-caveat a padding fix
lifts them; this test locks the floor so future CSS edits cannot regress it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

HERE = Path(__file__).resolve().parent.parent  # ai-eval-portfolio/
HTML = HERE / "site" / "llm-serving-roofline-lab.html"

PROBE = """
[...document.querySelectorAll('a[href],button,input,summary')]
  .filter(e => e.offsetParent !== null)
  .map(e => ({
    tag: e.tagName,
    cls: (e.className || '').toString(),
    label: (e.innerText || e.getAttribute('aria-label') || e.id || '').trim(),
    w: e.getBoundingClientRect().width,
    h: e.getBoundingClientRect().height
  }))
"""

CONTROL_HINTS = ("rf-btn", "rf-preset-btn", "rf-range", "ss-trigger",
                 "rf-foot-links", "rf-skip")


@pytest.fixture(scope="module")
def probe():
    if not HTML.exists():
        pytest.skip("roofline lab page missing")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 375, "height": 800})
        page.goto(HTML.as_uri())
        page.wait_for_timeout(400)
        rows = page.evaluate(PROBE)
        overflow = page.evaluate("document.documentElement.scrollWidth")
        browser.close()
    return rows, overflow


def test_every_visible_target_meets_24px_inline_floor(probe):
    rows, _ = probe
    assert len(rows) >= 20, "probe found too few interactive elements — markup changed?"
    bad = [f"{r['tag']}#{r['label'][:20]} {r['w']:.0f}x{r['h']:.0f}"
           for r in rows if r["w"] < 24.0 or r["h"] < 24.0]
    assert bad == []


def test_discrete_controls_keep_44px_min_height(probe):
    rows, _ = probe
    controls = [r for r in rows
                if any(h in r["cls"] for h in CONTROL_HINTS)
                or r["tag"] in ("INPUT", "SUMMARY")]
    bad = [f"{r['tag']}#{r['label'][:20]} h={r['h']:.0f}"
           for r in controls if r["h"] < 43.5]
    assert controls, "no discrete controls matched — class names changed?"
    assert bad == []


def test_no_page_overflow_at_375(probe):
    _, overflow = probe
    assert overflow <= 375
