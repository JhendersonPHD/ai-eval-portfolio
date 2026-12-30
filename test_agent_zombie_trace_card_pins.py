#!/usr/bin/env python3
"""Pins for the CS 32 agent-zombie-trace interactive span-waterfall preview card (sub4 wave).

Derived assertions only: the fixture is re-read from the agent-zombie-trace tool,
the CLI is re-run to prove the committed demo HTML is its verbatim output, and
every number on the card is cross-checked against that run's JSON totals.
"""
from __future__ import annotations

import collections
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
DEMO = SITE / "agent-zombie-trace-waterfall-demo.html"
PAGE = SITE / "otel-genai-trace-silent-zombie.html"
CSS = SITE / "azt-card.css"
HUB = SITE / "oss-tools-hub.html"
TOOL_DIR = ROOT.parent / "oss-tools" / "agent-zombie-trace"
FIXTURE = (
    TOOL_DIR
    / "src"
    / "agent_zombie_trace"
    / "fixtures"
    / "otel_demo.jsonl"
)


def _fixture_spans() -> list[dict]:
    spans = []
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            spans.append(json.loads(line))
    return spans


def _run_cli(tmp_path: Path) -> tuple[int, dict, str]:
    out = tmp_path / "demo.html"
    js = tmp_path / "report.json"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_zombie_trace.cli",
            "--fixture",
            "--out",
            str(out),
            "--json-out",
            str(js),
        ],
        cwd=TOOL_DIR,
        env={**os.environ, "PYTHONPATH": str(TOOL_DIR / "src")},
        capture_output=True,
        text=True,
        timeout=60,
    )
    return proc.returncode, json.loads(js.read_text(encoding="utf-8")), out.read_text(encoding="utf-8")


def _card_section() -> str:
    src = PAGE.read_text(encoding="utf-8")
    m = re.search(r'<section id="azt-demo-preview".*?</section>', src, re.S)
    assert m, "card section missing on CS 32 page"
    return m.group(0)


def test_demo_is_verbatim_cli_output_and_totals_match_fixture(tmp_path):
    assert FIXTURE.exists(), "cross-repo fixture must exist for the pins"
    spans = _fixture_spans()
    rc, report, html = _run_cli(tmp_path)
    rc2, _, html2 = _run_cli(tmp_path)
    assert rc == 2 and rc2 == 2 and report["verdict"] == "zombie" and report["exit_code"] == 2
    assert html == html2, "CLI render must be deterministic across repeated runs"
    demo_html = DEMO.read_text(encoding="utf-8")
    for t in report["traces"]:
        assert f'data-trace="{t["trace_id"]}"' in demo_html
    totals = report["totals"]
    assert totals["spans"] == len(spans) == 14
    assert totals["tokens_in"] == sum(
        s["attributes"].get("gen_ai.usage.input_tokens", 0) for s in spans
    )
    assert totals["tokens_out"] == sum(
        s["attributes"].get("gen_ai.usage.output_tokens", 0) for s in spans
    )
    assert totals["wasted_tokens"] == 3400
    assert totals["zombie_runs"] == 1 and totals["retry_runs"] == 1
    assert [t["trace_id"] for t in report["traces"]] == ["t-clean", "t-zombie", "t-retry"]
    assert [t["verdict"] for t in report["traces"]] == ["clean", "zombie", "retry"]


def test_demo_zero_cdn_self_contained():
    html = DEMO.read_text(encoding="utf-8")
    assert html.lower().startswith("<!doctype html>") and 'lang="en"' in html
    assert "<style>" in html and "<script>" in html
    for u in re.findall(r"https?://[^\"'<> )]+", html):
        assert u.startswith(("https://jonathonhendersonphd.com", "https://schema.org")), f"remote URL: {u}"
    assert not re.search(r"<script[^>]*\bsrc=", html), "demo must not load external scripts"
    for m in re.finditer(r"<link\b[^>]*>", html):
        assert re.search(r'rel="(?:canonical|icon)"', m.group(0)), f"external link: {m.group(0)}"
    assert "@import" not in html and "url(http" not in html
    assert not re.search(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b", html)


def test_demo_renders_verdicts_and_interaction_hooks():
    spans = _fixture_spans()
    by_trace = collections.Counter(s["trace_id"] for s in spans)
    assert by_trace == {"t-clean": 4, "t-zombie": 6, "t-retry": 4}
    zombie_len = sum(1 for s in spans if s["trace_id"] == "t-zombie" and s["name"] == "tool.fetch_page")
    retry_len = sum(1 for s in spans if s["trace_id"] == "t-retry" and s["name"] == "tool.http_call")
    assert zombie_len == 4 and retry_len == 3
    html = DEMO.read_text(encoding="utf-8")
    assert html.count('class="row"') == len(spans)
    fam = collections.Counter(re.findall(r'data-family="([a-z]+)"', html))
    assert fam == {
        "ok": len(spans) - zombie_len - retry_len,
        "zombie": zombie_len,
        "retry": retry_len,
    }
    assert {"all", "retry", "zombie"} <= set(re.findall(r'data-filter="([a-z]+)"', html))
    assert html.count('class="detail" hidden') == len(spans)
    assert "SILENT ZOMBIE LOOP" in html and "RETRY LOOP" in html
    assert "3,400" in html and ">14<" in html


def test_card_wiring_on_cs32_page(tmp_path):
    _, report, _ = _run_cli(tmp_path)
    totals = report["totals"]
    src = PAGE.read_text(encoding="utf-8")
    head = src.split("</head>", 1)[0]
    assert head.index('href="ot-span.css"') < head.index('href="azt-card.css"')
    sec = _card_section()
    assert 'aria-labelledby="azt-demo-h"' in sec
    assert '<h2 id="azt-demo-h">' in sec
    assert 'href="agent-zombie-trace-waterfall-demo.html"' in sec
    assert 'href="oss-tools-hub.html"' in sec
    assert DEMO.exists()
    assert "<noscript>" in sec
    assert re.search(r'class="azt-mini" role="img" aria-label="[^"]+t-clean[^"]+t-zombie[^"]+t-retry', sec)
    # stats on the card equal the CLI totals
    assert f'<b>{totals["spans"]}</b><span>spans</span>' in sec
    assert f'<b>{totals["zombie_runs"]}</b><span>silent-zombie run</span>' in sec
    assert f'<b>{totals["retry_runs"]}</b><span>retry run</span>' in sec
    assert f'<b>{totals["wasted_tokens"]:,}</b><span>wasted tokens</span>' in sec
    # mini bars: one segment per span of each trace
    by_trace = collections.Counter(s["trace_id"] for s in _fixture_spans())
    assert sec.count('<i class="azt-c"></i>') == by_trace["t-clean"]
    assert sec.count('<i class="azt-z"></i>') == by_trace["t-zombie"]
    assert sec.count('<i class="azt-r"></i>') == by_trace["t-retry"]
    # size claim derived from the committed file
    assert f"{len(DEMO.read_bytes()) / 1000:.1f} KB" in sec
    assert not re.search(r"https?://", sec), "card must be zero-CDN"
    assert src.index('id="azt-demo-preview"') < src.index("<h2>Reproducibility</h2>")


def test_card_css_contract():
    css = CSS.read_text(encoding="utf-8")
    for cls in (".azt-card", ".azt-stats", ".azt-mini-row", ".azt-mini-bar", ".azt-btn", ".azt-link", ".azt-note"):
        assert cls in css, f"{cls} missing from azt-card.css"
    btn = re.search(r"\.azt-btn\s*\{([^}]*)\}", css)
    link = re.search(r"\.azt-link\s*\{([^}]*)\}", css)
    assert btn and "min-height: 44px" in btn.group(1)
    assert link and "min-height: 44px" in link.group(1)
    assert "@media (max-width: 420px)" in css
    assert not re.search(r"https?://|@import|url\(", css)


def test_hub_card_links_demo():
    hub = HUB.read_text(encoding="utf-8")
    assert 'id:"agent-zombie-trace",featured:true,study:"otel-genai-trace-silent-zombie.html",demo:"agent-zombie-trace-waterfall-demo.html"' in hub
    assert "if (tool.demo) parts.push('<a href=\"' + tool.demo + '\">waterfall demo</a>');" in hub
    assert DEMO.exists() and DEMO.parent == HUB.parent
    body = hub.split("</head>", 1)[1]
    assert "http" not in re.sub(r'href="[^"]*\.html"', "", body)


def test_no_secret_or_lan_ip_in_owned_files():
    pat = re.compile(r"\b(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)\b")
    for path in (DEMO, CSS, PAGE, HUB, Path(__file__)):
        text = path.read_text(encoding="utf-8")
        assert not pat.search(text), f"RFC1918 IP in {path.name}"
        assert not re.search(r"sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}", text)


@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_card_and_demo(viewport):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        # 1. CS 32 page: card visible, tap targets >= 44px, zero overflow.
        page.goto(PAGE.as_uri())
        page.wait_for_selector("#azt-demo-preview")
        card = page.locator("#azt-demo-preview")
        assert card.is_visible()
        assert card.locator(".azt-card-title").inner_text() == "agent-zombie-trace — interactive span waterfall"
        assert "3,400" in card.inner_text()
        small = card.locator("a, button").evaluate_all(
            """els => els.map(el => { const r = el.getBoundingClientRect();
                return {t: el.textContent.trim().slice(0, 24), w: r.width, h: r.height}; })
                .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], f"card tap targets under 44px at {viewport}: {small}"
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"CS32 horizontal overflow {overflow}px at {viewport}"

        # 2. Click through to the demo: interactive filters + row detail toggle.
        card.locator(".azt-btn").click()
        page.wait_for_selector(".row")
        assert page.url.endswith("agent-zombie-trace-waterfall-demo.html")
        assert page.locator(".row").count() == 14
        assert "ZOMBIE" in page.locator(".banner").first.inner_text()
        page.locator('[data-filter="zombie"]').click()
        assert page.locator(".row:not([hidden])").count() == 4
        page.locator('[data-filter="retry"]').click()
        assert page.locator(".row:not([hidden])").count() == 3
        page.locator('[data-filter="all"]').click()
        assert page.locator(".row:not([hidden])").count() == 14
        row = page.locator(".row").first
        detail = row.locator(".detail")
        assert detail.is_hidden()
        row.locator(".rowline").click()
        assert detail.is_visible()
        row.locator(".rowline").click()
        assert detail.is_hidden()
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"demo horizontal overflow {overflow}px at {viewport}"

        # 3. Hub card carries the demo link at both viewports.
        page.goto(HUB.as_uri())
        page.wait_for_selector("#hub-grid .hub-card")
        link = page.locator('#hub-grid a[href="agent-zombie-trace-waterfall-demo.html"]')
        assert link.count() == 1 and link.is_visible()
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"hub horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors: {errors}"
        browser.close()
