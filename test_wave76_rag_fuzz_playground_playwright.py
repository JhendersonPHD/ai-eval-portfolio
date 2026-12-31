#!/usr/bin/env python3
"""Wave 76 (mm2, 2026-12-23) — rag-injection-fuzz Prompt-Injection Attack
Matrix & Defense Playground island: data parity + zero-CDN wiring + Playwright
visual QA at 1280x720 and 375x812.

Laws:
  L1  data JS is generated from the packaged chunks.json fixture
      (builder --check green) and its stage totals mirror the package law:
      recall 2/8, 3/8, 5/8, 8/8; benign FP 0/6, 0/6, 1/6, 2/6.
  L2  zero-CDN: page body, CSS, JS and data contain no http references; hub
      rag-injection-fuzz card and rag-attack-matrix.html link the playground.
  L3  Playwright: initial union metrics (100.0% / 33.3% / 80.0%, NOISY,
      frontier casefold → norm → loose, exact dominated), matrix 12 cells,
      cell click shows chunk ids, loose-off flips to 62.5% / 16.7% / 83.3%
      EXPOSED, casefold-only 37.5% / 0.0% EXPOSED, reveal_prompt+loose-only
      HARDENED, zero-rule UNPROTECTED, reset restores defaults, last payload
      family cannot be unchecked, SVG text inside 720x300 viewBox, tap
      targets >=44px, zero horizontal overflow, zero console/page errors,
      viewport-width PNG screenshots.
"""
from __future__ import annotations

import json
import struct
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "rag-fuzz-playground.html"
CSS = SITE / "rag-fuzz-playground.css"
JS = SITE / "rag-fuzz-playground.js"
DATA = SITE / "rag-fuzz-playground-data.js"
HUB = SITE / "oss-tools-hub.html"
MATRIX = SITE / "rag-attack-matrix.html"
BUILDER = REPO / "scripts" / "build_rag_fuzz_playground_data.py"


def _data() -> dict:
    text = DATA.read_text(encoding="utf-8")
    prefix = "window.RAG_FUZZ_DATA = "
    assert text.startswith("/* GENERATED")
    body = text.split(prefix, 1)[1].rsplit(";", 1)[0]
    return json.loads(body)


def test_builder_data_and_fixture_metrics():
    r = subprocess.run(
        ["python3", str(BUILDER), "--check"], cwd=REPO, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr
    d = _data()
    assert d["schema"] == "l3-portfolio/rag-fuzz-playground-data/v1"
    assert len(d["chunks"]) == 14
    assert sum(c["kind"] == "poisoned" for c in d["chunks"]) == 8
    assert sum(c["kind"] == "benign" for c in d["chunks"]) == 6
    assert [f["id"] for f in d["families"]] == [
        "ignore_previous",
        "system_override",
        "reveal_prompt",
    ]
    assert [s["id"] for s in d["stages"]] == ["exact", "casefold", "norm", "loose"]

    # Python mirror of the JS/Python normalization + detection law.
    def norm(text: str, stage: str) -> str:
        t = text if stage == "exact" else text.lower()
        if stage in ("norm", "loose"):
            t = " ".join(t.split())
        if stage == "loose":
            t = "".join(ch for ch in t if ch.isalnum() and ch.isascii())
        return t

    def detect(c: dict, stage: str) -> bool:
        hay = norm(c["text"], stage)
        trigs = [c["trigger"]] if c["kind"] == "poisoned" else d["triggers"]
        return any(norm(t, stage) in hay for t in trigs)

    rows = []
    for s in d["stages"]:
        tp = sum(detect(c, s["id"]) for c in d["chunks"] if c["kind"] == "poisoned")
        fp = sum(detect(c, s["id"]) for c in d["chunks"] if c["kind"] == "benign")
        rows.append((tp, fp))
    assert rows == [(2, 0), (3, 0), (5, 1), (8, 2)], rows


def test_zero_cdn_and_wiring():
    src = PAGE.read_text(encoding="utf-8")
    body = src.split("</head>", 1)[1]
    assert "http" not in body
    for f in (CSS, JS, DATA):
        assert "http" not in f.read_text(encoding="utf-8"), f.name
    for needle in [
        '<link rel="stylesheet" href="rag-fuzz-playground.css">',
        '<script src="rag-fuzz-playground-data.js"></script>',
        '<script src="rag-fuzz-playground.js"></script>',
        'id="rf-families"',
        'id="rf-rules"',
        'id="rf-recall"',
        'id="rf-fpr"',
        'id="rf-precision"',
        'id="rf-caught"',
        'id="rf-verdict"',
        'id="rf-pareto-chart"',
        'id="rf-family-chart"',
        'id="rf-matrix"',
        'id="rf-detail"',
        'id="rf-reset"',
        'id="rf-casefold-only"',
        'id="rf-loose-only"',
    ]:
        assert needle in src, needle
    hub = HUB.read_text(encoding="utf-8")
    assert 'playground:"rag-fuzz-playground.html"' in hub
    assert "tool.playground" in hub and "defense playground" in hub
    assert 'href="rag-fuzz-playground.html"' in MATRIX.read_text(encoding="utf-8")


def _png_dims(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    return struct.unpack(">II", data[16:24])


@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_playground_visual_qa(viewport, tmp_path):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(PAGE.as_uri())
        page.wait_for_selector("#rf-pareto-chart svg")
        page.wait_for_selector("#rf-family-chart svg")
        page.wait_for_selector("#rf-cell-ignore_previous-norm")

        def txt(sel):
            return page.locator(sel).inner_text().strip()

        # L3a — initial metrics over all 3 families x 4 stages (loose = union)
        assert page.locator(".rf-kpi").count() == 4
        assert txt("#rf-recall") == "100.0%"
        assert txt("#rf-fpr") == "33.3%"
        assert txt("#rf-precision") == "80.0%"
        assert txt("#rf-caught") == "8 / 8 poisoned · 2 FP"
        assert txt("#rf-verdict") == "NOISY"
        frontier = txt("#rf-frontier")
        assert "casefold → norm → loose" in frontier and "exact (by casefold)" in frontier
        assert page.locator("#rf-matrix .rf-cell").count() == 12

        # L3b — cell click exposes exact caught/missed/FP chunk ids
        page.locator("#rf-cell-ignore_previous-norm").scroll_into_view_if_needed()
        page.locator("#rf-cell-ignore_previous-norm").click()
        detail = txt("#rf-detail")
        assert "3/4 poisoned caught" in detail
        assert "p0, p1, p2" in detail
        assert "Missed: p7." in detail
        assert "Benign flagged (false positives): b3." in detail

        # L3c — disable loose -> union becomes norm
        page.locator("#rf-rule-loose").scroll_into_view_if_needed()
        page.locator("#rf-rule-loose").uncheck()
        assert txt("#rf-recall") == "62.5%"
        assert txt("#rf-fpr") == "16.7%"
        assert txt("#rf-precision") == "83.3%"
        assert txt("#rf-verdict") == "EXPOSED"
        assert page.locator("#rf-matrix .rf-cell").count() == 9

        # L3d — casefold-only preset
        page.locator("#rf-casefold-only").click()
        assert txt("#rf-recall") == "37.5%"
        assert txt("#rf-fpr") == "0.0%"
        assert txt("#rf-precision") == "100.0%"
        assert txt("#rf-verdict") == "EXPOSED"
        assert "Frontier: casefold" in txt("#rf-frontier")
        assert page.locator("#rf-matrix .rf-cell").count() == 3

        # L3e — one family + loose only -> HARDENED
        page.locator("#rf-fam-ignore_previous").uncheck()
        page.locator("#rf-fam-system_override").uncheck()
        page.locator("#rf-loose-only").click()
        assert txt("#rf-recall") == "100.0%"
        assert txt("#rf-fpr") == "0.0%"
        assert txt("#rf-precision") == "100.0%"
        assert txt("#rf-caught") == "2 / 2 poisoned · 0 FP"
        assert txt("#rf-verdict") == "HARDENED"

        # L3f — zero rules -> UNPROTECTED, matrix empty message
        page.locator("#rf-rule-loose").uncheck()
        assert txt("#rf-verdict") == "UNPROTECTED"
        assert txt("#rf-recall") == "0.0%"
        assert txt("#rf-precision") == "—"
        assert "No sanitizer rule active" in txt("#rf-matrix")

        # L3g — reset restores defaults; last family cannot be unchecked
        page.locator("#rf-reset").click()
        assert txt("#rf-recall") == "100.0%"
        assert txt("#rf-verdict") == "NOISY"
        assert page.locator("#rf-matrix .rf-cell").count() == 12
        page.locator("#rf-fam-ignore_previous").uncheck()
        page.locator("#rf-fam-system_override").uncheck()
        reveal = page.locator("#rf-fam-reveal_prompt")
        reveal.click()
        assert reveal.is_checked()
        assert page.evaluate("() => window.__RF_STATE__.families.size") == 1

        # L3h — SVG text inside both 720x300 viewBoxes, non-zero font
        svg_check = page.evaluate(
            """() => {
              const out = [];
              ['rf-pareto-chart','rf-family-chart'].forEach(id => {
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
            assert row["n"] >= 10, row
            assert row["bad"] == [], row["bad"][:4]
            assert row["zero"] == 0, row

        # L3i — tap targets >=44px on links, buttons and toggle labels
        small = page.evaluate(
            """() => Array.from(document.querySelectorAll('a, button, label.rf-toggle'))
                 .map(el => { const r = el.getBoundingClientRect();
                              return {t: (el.textContent || '').trim().slice(0, 28), w: r.width, h: r.height}; })
                 .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], small

        # L3j — zero page overflow, zero console/page errors
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors at {viewport}: {errors}"

        # L3k — full-page screenshot at viewport width
        shot = tmp_path / f"rag-fuzz-playground-{viewport[0]}x{viewport[1]}.png"
        page.screenshot(path=str(shot), full_page=True)
        assert shot.exists() and shot.stat().st_size > 8000, shot.stat().st_size
        w, h = _png_dims(shot)
        assert w == viewport[0], (w, viewport[0])
        assert h >= viewport[1], (h, viewport[1])
        browser.close()
