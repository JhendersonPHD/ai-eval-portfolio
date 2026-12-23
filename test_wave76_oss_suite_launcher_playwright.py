#!/usr/bin/env python3
"""Wave 76 (mm2, 2026-12-23) — pins + Playwright verification for the
8-Tool OSS Evaluation Suite Architecture & Demo Launcher grid on the hub.

Laws under test:
  L1  site/oss-suite-data.js is byte-identical to a fresh build from
      oss-tools/SUITE-VERIFICATION-MATRIX.md (build_oss_suite_data.py --check).
  L2  data island totals: 8 packages, 376 passed, 0 failed, 4 launch_ready,
      4 blocked_hygiene; every tool carries version, test count, verdict,
      category and at least one explorer link.
  L3  every explorer href in the island resolves: relative file exists in
      site/, and any #fragment id exists in the target document.
  L4  hub wiring: stylesheet + scripts + #suite-launcher section + #sl-arch
      inline SVG (no xmlns/http) + static filter pills + #sl-grid; zero-CDN
      law (no http after </head> except .html hrefs).
  L5  index.html links oss-tools-hub.html#suite-launcher from #oss-compare.
  L6  Playwright at desktop 1280x720, tablet 768x1024, mobile 375x812:
      8 cards, filters AND-combine, aria-pressed + aria-live count update,
      SVG text stays inside the 1000-unit viewBox, typography non-zero,
      no page horizontal overflow, no console/page errors, tap >= 44px.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = SITE / "oss-tools-hub.html"
INDEX = SITE / "index.html"
DATA_JS = SITE / "oss-suite-data.js"
LAUNCHER_JS = SITE / "oss-suite-launcher.js"
LAUNCHER_CSS = SITE / "oss-suite-launcher.css"


def _island() -> dict:
    src = DATA_JS.read_text(encoding="utf-8")
    assert src.startswith("window.__OSS_SUITE__=")
    return json.loads(src.split("=", 1)[1].rstrip().rstrip(";"))


def test_data_island_matches_matrix_build():
    r = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "build_oss_suite_data.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "--check: OK" in r.stdout


def test_data_island_totals_and_tool_fields():
    d = _island()
    assert d["schema"] == "mm2.oss_suite_launcher/1"
    assert d["measured"] == "2026-12-23"
    t = d["totals"]
    assert t == {
        "packages": 8,
        "passed": 376,
        "failed": 0,
        "launch_ready": 4,
        "blocked_hygiene": 4,
    }
    assert len(d["tools"]) == 8
    by_id = {x["id"]: x for x in d["tools"]}
    assert set(by_id) == {
        "mcp-firewall-scan",
        "agent-zombie-trace",
        "cua-ruler-bench",
        "h3-video-eval",
        "judge-drift-check",
        "kv-slo-bench",
        "jepa-occlusion-probe",
        "rag-injection-fuzz",
    }
    launch = {k for k, v in by_id.items() if v["verdict"] == "launch_ready"}
    assert launch == {"mcp-firewall-scan", "agent-zombie-trace", "cua-ruler-bench", "judge-drift-check"}
    assert sum(v["passed"] for v in by_id.values()) == 376
    assert all(v["failed"] == 0 for v in by_id.values())
    assert by_id["judge-drift-check"]["version"] == "0.2.0"
    assert all(v["version"] == "0.1.0" for k, v in by_id.items() if k != "judge-drift-check")
    for v in by_id.values():
        assert v["cat"] and v["cat_label"] and v["desc"]
        assert v["explorers"], v["id"]
    assert {v["cat"] for v in by_id.values()} == {
        "security", "tracing", "grounding", "video", "judge", "performance", "world-model"
    }


def test_explorer_links_resolve_to_real_pages_and_ids():
    d = _island()
    n = 0
    for tool in d["tools"]:
        for ex in tool["explorers"]:
            n += 1
            href = ex["href"]
            if href.startswith("#"):
                doc = HUB
                frag = href[1:]
            else:
                path, _, frag = href.partition("#")
                doc = SITE / path
            assert doc.is_file(), f"{tool['id']} -> missing {href}"
            if frag:
                text = doc.read_text(encoding="utf-8")
                assert re.search(r'id="%s"' % re.escape(frag), text), (
                    f"{tool['id']} -> #{frag} missing in {doc.name}"
                )
    assert n == 10


def test_hub_wiring_and_zero_cdn():
    src = HUB.read_text(encoding="utf-8")
    for needle in [
        '<link rel="stylesheet" href="oss-suite-launcher.css">',
        '<script src="oss-suite-data.js"></script>',
        '<script src="oss-suite-launcher.js"></script>',
        'id="suite-launcher"',
        'id="sl-arch"',
        'id="sl-totals"',
        'id="sl-count"',
        'id="sl-grid"',
        'aria-live="polite"',
        'data-group="cat"',
        'data-group="status"',
        'data-value="blocked_hygiene"',
        'data-value="world-model"',
    ]:
        assert needle in src, needle
    # 8 tool boxes in the arch SVG + 8 static category pills + 3 status pills
    svg = src.split('id="sl-arch"', 1)[1].split("</svg>", 1)[0]
    for tool in [
        "mcp-firewall-scan", "agent-zombie-trace", "cua-ruler-bench", "h3-video-eval",
        "judge-drift-check", "kv-slo-bench", "jepa-occlusion-probe", "rag-injection-fuzz",
    ]:
        assert tool in svg, f"arch svg missing {tool}"
    assert "http" not in svg, "arch svg must be namespace-free (zero-CDN law)"
    # zero-CDN law across everything after </head>
    body = src.split("</head>", 1)[1]
    assert "http" not in re.sub(r'href="[^"]*\.html"', "", body)
    for f in (LAUNCHER_JS, LAUNCHER_CSS):
        assert "http" not in f.read_text(encoding="utf-8"), f"{f.name} contains http"


def test_index_links_launcher_anchor():
    src = INDEX.read_text(encoding="utf-8")
    assert 'href="oss-tools-hub.html#suite-launcher"' in src


VIEWPORTS = [(1280, 720), (768, 1024), (375, 812)]


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_playwright_launcher_filters_svg_and_overflow(viewport):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(HUB.as_uri())
        page.wait_for_selector("#sl-grid .sl-card")

        # L6a — 8 cards rendered from the data island, with real metrics
        cards = page.locator("#sl-grid .sl-card")
        assert cards.count() == 8
        ids = page.evaluate(
            "() => Array.from(document.querySelectorAll('#sl-grid .sl-card')).map(c => c.dataset.tool)"
        )
        assert set(ids) == {
            "mcp-firewall-scan", "agent-zombie-trace", "cua-ruler-bench", "h3-video-eval",
            "judge-drift-check", "kv-slo-bench", "jepa-occlusion-probe", "rag-injection-fuzz",
        }
        card_text = page.locator("#sl-grid .sl-card").all_inner_texts()
        joined = "\n".join(card_text)
        for needle in ["23 passed", "81 passed", "51 passed", "32 passed",
                       "42 passed", "41 passed", "46 passed", "60 passed",
                       "v0.1.0", "v0.2.0", "launch_ready", "blocked_hygiene"]:
            assert needle in joined, needle
        assert page.locator("#sl-grid .sl-link").count() == 10
        assert page.locator("#sl-totals li").count() == 4
        assert "376 passed / 0 failed" in page.locator("#sl-totals").inner_text()

        # L6b — category filter
        page.locator('#suite-launcher .sl-pill[data-value="security"]').click()
        assert page.locator("#sl-count").inner_text().strip() == "Showing 2 of 8 tools"
        vis = page.evaluate(
            "() => Array.from(document.querySelectorAll('#sl-grid .sl-card'))"
            ".filter(c => !c.hidden).map(c => c.dataset.tool).sort()"
        )
        assert vis == ["mcp-firewall-scan", "rag-injection-fuzz"]
        assert page.get_attribute(
            '#suite-launcher .sl-pill[data-value="security"]', "aria-pressed"
        ) == "true"

        # L6c — AND combination with status
        page.locator('#suite-launcher .sl-pill[data-value="blocked_hygiene"]').click()
        assert page.locator("#sl-count").inner_text().strip() == "Showing 1 of 8 tools"
        vis = page.evaluate(
            "() => Array.from(document.querySelectorAll('#sl-grid .sl-card'))"
            ".filter(c => !c.hidden).map(c => c.dataset.tool)"
        )
        assert vis == ["rag-injection-fuzz"]

        # L6d — reset to all
        page.locator('#suite-launcher .sl-pill[data-group="cat"][data-value="all"]').click()
        page.locator('#suite-launcher .sl-pill[data-group="status"][data-value="all"]').click()
        assert page.locator("#sl-count").inner_text().strip() == "Showing 8 of 8 tools"
        vis = page.evaluate(
            "() => Array.from(document.querySelectorAll('#sl-grid .sl-card'))"
            ".filter(c => !c.hidden).length"
        )
        assert vis == 8

        # L6e — SVG rendered, all text inside viewBox, typography non-zero
        svg_check = page.evaluate(
            """() => {
              const svg = document.getElementById('sl-arch');
              const r = svg.getBoundingClientRect();
              const texts = Array.from(svg.querySelectorAll('text'));
              const bad = texts.filter(t => {
                const b = t.getBBox();
                return b.x < 0 || b.x + b.width > 1000 || b.y < 0 || b.y + b.height > 352;
              }).map(t => ({t: t.textContent.slice(0, 30), b: t.getBBox()}));
              const zero = texts.filter(t => {
                const fs = parseFloat(getComputedStyle(t).fontSize);
                return !(fs > 0);
              }).length;
              return {w: r.width, h: r.height, nTexts: texts.length, bad, zero,
                      fs: parseFloat(getComputedStyle(texts[0]).fontSize)};
            }"""
        )
        assert svg_check["w"] > 0 and svg_check["h"] > 0, svg_check
        assert svg_check["nTexts"] == 24, svg_check
        assert svg_check["bad"] == [], svg_check["bad"][:5]
        assert svg_check["zero"] == 0 and svg_check["fs"] > 0, svg_check

        # L6f — arch wrapper is its own horizontal scroll container
        ow = page.evaluate(
            "() => getComputedStyle(document.querySelector('.sl-archwrap')).overflowX"
        )
        assert ow == "auto", ow
        fonts = page.evaluate("() => document.fonts.status")
        assert fonts == "loaded", fonts

        # L6g — no horizontal page overflow, no console/page errors
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors at {viewport}: {errors}"

        # L6h — launcher tap targets >= 44px at every viewport
        small = page.evaluate(
            """() => Array.from(document.querySelectorAll('#suite-launcher button, #suite-launcher a'))
                 .map(el => { const r = el.getBoundingClientRect();
                              return {t: el.textContent.trim().slice(0, 30), w: r.width, h: r.height}; })
                 .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], f"launcher tap targets under 44px at {viewport}: {small}"
        browser.close()
