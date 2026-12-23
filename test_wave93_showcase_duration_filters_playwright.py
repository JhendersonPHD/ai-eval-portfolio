#!/usr/bin/env python3
"""Wave 93 (mm2, 2026-12-23) — H3 showcase clip-duration filter row.

The category chips (data-filter) existed since wave 77; this wave adds an
independent clip-length row (data-dur: all/12s/30s/slot) derived from each
clip's duration_s, plus visible group labels in the dark theme. Length
expectations are read from the generated data file, not hard-coded, so later
render waves cannot silently falsify them (wave 84 precedent).
Laws:
  L1  static: both labelled groups exist, exactly 4 duration chips, aria-pressed
      on every chip, group CSS present, both chip selectors scoped, zero "http"
      in body/css/js, node --check green.
  L2  Playwright (1280x720 + 375x812): default shows all cards; each duration
      bucket shows exactly the tools whose duration_s maps there; category +
      duration compose (AND) into the empty state; the two rows toggle
      independently; reset restores the full shelf; chips >=44px, zero
      horizontal overflow at 375, zero console/page errors, PNG screenshot.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "h3-clip-showcase.html"
CSS = SITE / "h3-clip-showcase.css"
JS = SITE / "h3-clip-showcase.js"
DATA = SITE / "h3-clip-showcase-data.js"


def _data() -> dict:
    text = DATA.read_text(encoding="utf-8")
    body = text.split("window.H3_SHOWCASE_DATA = ", 1)[1].rsplit(";", 1)[0]
    return json.loads(body)


def _bucket(c: dict) -> str:
    if c["duration_s"] is None:
        return "slot"
    return "12s" if round(c["duration_s"]) == 12 else "30s"


def test_static_contracts():
    html = PAGE.read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    assert "http" not in html.split("</head>", 1)[1]
    assert "http" not in js
    assert "http" not in css
    for b in ("all", "12s", "30s", "slot"):
        assert f'data-dur="{b}"' in html, b
    assert html.count('data-dur="') == 4
    assert 'aria-labelledby="hs-dur-label"' in html
    assert 'aria-labelledby="hs-cat-label"' in html
    assert "Clip length" in html and "Category" in html
    assert html.count('aria-pressed="true"') == 2
    assert "hs-group-label{" in css and "hs-filter-group{" in css
    assert 'querySelectorAll(".hs-chip[data-filter]")' in js
    assert 'querySelectorAll(".hs-chip[data-dur]")' in js
    assert 'state.dur !== "all"' in js and 'dur: "all"' in js
    r = subprocess.run(["node", "--check", str(JS)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_duration_filters(viewport, tmp_path):
    from playwright.sync_api import sync_playwright

    d = _data()
    total = len(d["clips"])
    expect = {"all": sorted(c["tool_id"] for c in d["clips"])}
    for b in ("12s", "30s", "slot"):
        expect[b] = sorted(c["tool_id"] for c in d["clips"] if _bucket(c) == b)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(PAGE.as_uri())
        page.wait_for_selector("#hs-grid .hs-card")

        def txt(sel):
            return page.locator(sel).inner_text().strip()

        def visible():
            return sorted(str(c.get_attribute("data-tool")) for c in page.locator("#hs-grid .hs-card").all())

        assert txt("#hs-count") == f"Showing {total} of {total} tools"
        assert page.locator('.hs-chip[data-dur="all"]').get_attribute("aria-pressed") == "true"

        for bucket in ("12s", "30s", "slot"):
            page.locator(f'.hs-chip[data-dur="{bucket}"]').click()
            want = expect[bucket]
            assert visible() == want, bucket
            assert txt("#hs-count") == f"Showing {len(want)} of {total} tools", bucket
            assert page.locator(f'.hs-chip[data-dur="{bucket}"]').get_attribute("aria-pressed") == "true"
            assert page.locator('.hs-chip[data-dur="all"]').get_attribute("aria-pressed") == "false"
            # row independence: a duration press never presses a category chip
            cats = page.locator('.hs-chip[data-filter][aria-pressed="true"]').all()
            assert [c.get_attribute("data-filter") for c in cats] == ["all"], bucket

        # category + duration compose with AND
        page.locator('.hs-chip[data-filter="h3-12s"]').click()
        page.locator('.hs-chip[data-dur="30s"]').click()
        assert visible() == []
        assert "No tool matches" in txt("#hs-grid")
        assert page.locator('.hs-chip[data-filter="h3-12s"]').get_attribute("aria-pressed") == "true"
        assert page.locator('.hs-chip[data-dur="30s"]').get_attribute("aria-pressed") == "true"
        assert txt("#hs-count") == f"Showing 0 of {total} tools"

        # same category, compatible length -> the intersection only
        page.locator(f'.hs-chip[data-dur="{"12s" if expect["12s"] else "all"}"]').click()
        h3 = sorted(c["tool_id"] for c in d["clips"]
                    if c["kind"] == "h3-12s" and _bucket(c) == "12s")
        assert visible() == h3

        # reset both rows
        page.locator('.hs-chip[data-filter="all"]').click()
        page.locator('.hs-chip[data-dur="all"]').click()
        assert visible() == expect["all"]
        assert txt("#hs-count") == f"Showing {total} of {total} tools"

        small = page.evaluate("""() => [...document.querySelectorAll('.hs-chip')]
          .map(e => { const r = e.getBoundingClientRect();
            return {t: e.textContent, w: r.width, h: r.height}; })
          .filter(x => x.w < 44 || x.h < 44)""")
        assert small == []
        overflow = page.evaluate(
            "document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0
        page.screenshot(path=str(tmp_path / f"h3-duration-filters-{viewport[0]}.png"))
        assert errors == []
        browser.close()
