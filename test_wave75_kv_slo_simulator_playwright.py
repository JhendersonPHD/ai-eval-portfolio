#!/usr/bin/env python3
"""Wave 75 (mm2, 2026-12-23) — kv-slo-bench Live KV-Cache Pressure and
Tail-Latency Simulator card: pins + Playwright visual QA.

Laws:
  L1  zero-CDN: simulator page, CSS and JS contain no external assets or
      http references; local cliff data script only.
  L2  wiring: CS 31 study page and OSS hub card both link the simulator.
  L3  Playwright at desktop 1280x720 and mobile 375x812: 4 KPI cards with
      ms/% values, initial default verdict OK, sliders re-render P50/P95/P99
      and headroom, high concurrency -> VIOLATED, low pressure -> OK, chart
      click sets concurrency, all SVG text inside viewBox, zero horizontal
      overflow, zero console/page errors, screenshots captured and non-empty
      PNGs at the viewport width.
"""
from __future__ import annotations

import struct
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "kv-slo-simulator.html"
CSS = SITE / "kv-slo-sim.css"
JS = SITE / "kv-slo-sim.js"
HUB = SITE / "oss-tools-hub.html"
CS31 = SITE / "live-3toad-moe-kv-slo.html"


def test_zero_cdn_and_wiring():
    src = PAGE.read_text(encoding="utf-8")
    body = src.split("</head>", 1)[1]
    assert "http" not in body, "simulator body contains http"
    for f in (CSS, JS):
        text = f.read_text(encoding="utf-8")
        assert "http" not in text, f"{f.name} contains http"
    for needle in [
        '<link rel="stylesheet" href="kv-slo-sim.css">',
        '<script src="kv-slo-cliff-data.js"></script>',
        '<script src="kv-slo-sim.js"></script>',
        'id="kvs-head-chart"',
        'id="kvs-lat-chart"',
        'id="kvs-verdict"',
        'id="kvs-conc"',
        'id="kvs-ctx"',
        'id="kvs-cap"',
        'id="kvs-hit"',
        'id="kvs-floor"',
        'id="kvs-ttft"',
        'id="kvs-tpot"',
        'id="kvs-p50"',
        'id="kvs-p95"',
        'id="kvs-p99"',
        'id="kvs-head"',
    ]:
        assert needle in src, needle
    assert 'href="kv-slo-simulator.html"' in CS31.read_text(encoding="utf-8")
    hub = HUB.read_text(encoding="utf-8")
    assert 'sim:"kv-slo-simulator.html"' in hub
    assert "tool.sim" in hub and "KV pressure simulator" in hub


def _png_dims(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    w, h = struct.unpack(">II", data[16:24])
    return w, h


@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_simulator_visual_qa(viewport, tmp_path):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(PAGE.as_uri())
        page.wait_for_selector("#kvs-head-chart svg")
        page.wait_for_selector("#kvs-lat-chart svg")

        # L3a — four KPI cards populated with live values
        assert page.locator(".kvs-kpi").count() == 4
        assert "ms" in page.locator("#kvs-p50").inner_text()
        assert "ms" in page.locator("#kvs-p95").inner_text()
        assert "ms" in page.locator("#kvs-p99").inner_text()
        assert "%" in page.locator("#kvs-head").inner_text()
        assert page.locator("#kvs-verdict").inner_text().strip() == "OK"
        p50_initial = page.locator("#kvs-p50").inner_text()

        # L3b — raise concurrency to the ceiling -> pressure cliff and verdict flip
        page.evaluate(
            """() => { const el = document.getElementById('kvs-conc');
                        el.value = '48'; el.dispatchEvent(new Event('input', {bubbles: true})); }"""
        )
        assert page.locator("#kvs-verdict").inner_text().strip() == "VIOLATED"
        assert page.locator("#kvs-p99").inner_text() != p50_initial
        detail = page.locator("#kvs-detail").inner_text()
        assert "TTFT p50/p95/p99" in detail and "KV used" in detail
        assert page.get_attribute("#kvs-conc", "aria-valuetext") == "48 active requests"

        # L3c — low-pressure corner returns OK
        page.evaluate(
            """() => {
              const set = (id, v) => { const el = document.getElementById(id);
                el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); };
              set('kvs-conc', '1'); set('kvs-ctx', '1024'); set('kvs-cap', '64');
              set('kvs-hit', '100'); set('kvs-floor', '5');
              set('kvs-ttft', '1200'); set('kvs-tpot', '90');
            }"""
        )
        assert page.locator("#kvs-verdict").inner_text().strip() == "OK"
        assert page.locator("#kvs-head").inner_text().strip() == "99.2%"

        # L3d — chart click sets concurrency (click ~88% across the latency plot)
        lat_svg = page.locator("#kvs-lat-chart svg")
        lat_svg.scroll_into_view_if_needed()
        box = lat_svg.bounding_box()
        assert box and box["width"] > 0 and box["height"] > 0
        page.mouse.click(box["x"] + box["width"] * 0.88, box["y"] + box["height"] * 0.5)
        conc = int(page.locator("#kvs-conc").input_value())
        assert conc >= 36, conc

        # L3e — SVG text stays inside each 720x300 viewBox and is non-zero sized
        svg_check = page.evaluate(
            """() => {
              const out = [];
              ['kvs-head-chart','kvs-lat-chart'].forEach(id => {
                const svg = document.querySelector('#' + id + ' svg');
                const rect = svg.getBoundingClientRect();
                const texts = Array.from(svg.querySelectorAll('text'));
                const bad = texts.filter(t => {
                  const b = t.getBBox();
                  return b.x < -0.5 || b.x + b.width > 720.5 || b.y < -0.5 || b.y + b.height > 300.5;
                }).map(t => ({t: t.textContent.slice(0, 24), b: t.getBBox()}));
                const zero = texts.filter(t => !(parseFloat(getComputedStyle(t).fontSize) > 0)).length;
                out.push({id, w: rect.width, h: rect.height, n: texts.length, bad, zero});
              });
              return out;
            }"""
        )
        for row in svg_check:
            assert row["w"] > 0 and row["h"] > 0, row
            assert row["n"] >= 8, row
            assert row["bad"] == [], row["bad"][:4]
            assert row["zero"] == 0, row

        # L3f — tap targets >= 44px (links/buttons)
        small = page.evaluate(
            """() => Array.from(document.querySelectorAll('a, button'))
                 .map(el => { const r = el.getBoundingClientRect();
                              return {t: el.textContent.trim().slice(0, 28), w: r.width, h: r.height}; })
                 .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], small

        # L3g — zero horizontal page overflow and zero console/page errors
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors at {viewport}: {errors}"

        # L3h — screenshot at viewport size, non-empty PNG with correct width
        shot = tmp_path / f"kv-slo-sim-{viewport[0]}x{viewport[1]}.png"
        page.screenshot(path=str(shot), full_page=True)
        assert shot.exists() and shot.stat().st_size > 8000, shot.stat().st_size
        w, h = _png_dims(shot)
        assert w == viewport[0], (w, viewport[1])
        assert h >= viewport[1], (h, viewport[1])
        browser.close()
