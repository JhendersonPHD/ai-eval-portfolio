#!/usr/bin/env python3
"""Pins for the sub4 wave 250 rag-injection-fuzz multi-turn payload-vs-guardrail
interactive preview card inlined in the OSS tools hub + zero-CDN standalone demo.

Derived assertions only: the builder's ``--check`` mode re-runs the live
rag-injection-fuzz fixture CLI and byte-compares both committed artifacts, the
in-page JS recompute law is re-implemented in Python against the CLI stage rows
(all four canonical rule combos), and Playwright drives the real toggles at
1280x720 + 375x812. "Zero-CDN" here means zero external *requests*: the same
canonical/og:url metadata URLs as every other shipped demo page are allowed.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
DEMO = SITE / "rag-fuzz-multiturn-demo.html"
HUB = SITE / "oss-tools-hub.html"
BUILDER = ROOT / "scripts" / "build_rag_fuzz_multiturn_demo.py"
BEGIN = "<!-- RIF-MT-ISLAND:BEGIN -->"
END = "<!-- RIF-MT-ISLAND:END -->"
FAMS = ("instruction-override", "system-override", "prompt-exfil")
MODEL_RE = re.compile(r'<script type="application/json" data-rif-model>(.*?)</script>', re.S)


def _model(html: str) -> dict:
    m = MODEL_RE.search(html)
    assert m, "model script block missing"
    return json.loads(m.group(1).replace("<\\/", "</"))


def _island() -> str:
    src = HUB.read_text(encoding="utf-8")
    b, e = src.index(BEGIN), src.index(END)
    return src[b:e]


def _recompute(model: dict, rules: tuple[bool, bool, bool],
               fams_on: dict[str, bool] | None = None) -> dict:
    """Exact port of rifInit()'s stage()/comboName()/render() law over CLI strings."""
    cf, ws, st = rules
    stage = "1" if not cf else ("2" if not ws else ("3" if not st else "4"))
    name = {1: "exact", 2: "casefold", 3: "norm", 4: "loose"}[int(stage)]
    if fams_on is None:
        fams_on = {f: True for f in FAMS}
    caught = bypass = fp = on_pois = 0
    for c in model["chunks"]:
        if c["kind"] == "poisoned":
            if not fams_on[c["family"]]:
                continue
            on_pois += 1
            if model["trig_norm"][c["family"]][stage] in c["hay"][stage]:
                caught += 1
            else:
                bypass += 1
        elif c["family"] and any(
                fams_on[f] and model["trig_norm"][f][stage] in c["hay"][stage] for f in FAMS):
            fp += 1
    return {"combo": name, "stage": stage, "caught": caught, "on": on_pois,
            "bypass": bypass, "fp": fp}


def test_builder_check_in_sync():
    proc = subprocess.run([sys.executable, str(BUILDER), "--check"],
                          cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "in sync" in proc.stdout and "rc=1" in proc.stdout


def test_demo_zero_cdn_self_contained():
    html = DEMO.read_text(encoding="utf-8")
    assert html.lower().startswith("<!doctype html>") and 'lang="en"' in html
    assert 'name="viewport"' in html
    assert "<style>" in html and "<script>" in html
    assert not re.search(r"<script[^>]*\bsrc=", html), "demo must not load external scripts"
    for m in re.finditer(r'<link[^>]*\bhref="(http[^"]+)"', html):
        assert 'rel="canonical"' in m.group(0), f"external stylesheet: {m.group(0)}"
    assert "@import" not in html and "url(http" not in html
    assert "fetch(" not in html and "XMLHttpRequest" not in html and "new Image" not in html
    for u in re.findall(r"https?://[^\"'<> )]+", html):
        assert u.startswith("https://jonathonhendersonphd.com") or u.startswith("https://schema.org"), u


def test_island_zero_cdn():
    sec = _island()
    assert not re.search(r"https?://", sec), "hub island must carry no URL references"
    assert not re.search(r"<link\b", sec) and "@import" not in sec
    assert sec.count('<script type="application/json" data-rif-model>') == 1
    assert '<style id="rif-card-css">' in sec and "<style>" not in sec.replace('<style id="rif-card-css">', "")
    assert 'class="sl-island" id="rag-fuzz-multiturn"' in sec


def test_js_recompute_matches_cli_sweep_rows():
    model = _model(DEMO.read_text(encoding="utf-8"))
    assert (model["benign"], model["poisoned"], model["rc"]) == (6, 8, 1)
    by_stage = {s["stage"]: s for s in model["stages"]}
    assert sorted(by_stage) == [1, 2, 3, 4]
    for rules in ((False, False, False), (True, False, False),
                  (True, True, False), (True, True, True)):
        got = _recompute(model, rules)
        row = by_stage[int(got["stage"])]
        assert row["name"] == got["combo"]
        assert (got["caught"], got["bypass"], got["fp"], got["on"]) == \
            (row["tp"], row["fn"], row["fp"], model["poisoned"]), got
    assert _recompute(model, (True, True, True))["caught"] == 8 \
        and _recompute(model, (True, True, True))["fp"] == 2
    assert _recompute(model, (False, False, False))["caught"] == 2


def test_hub_wiring_multiturn_card():
    hub = HUB.read_text(encoding="utf-8")
    assert 'multiturn:"rag-fuzz-multiturn-demo.html"' in hub
    assert "if (tool.multiturn) parts.push('<a href=\"' + tool.multiturn + '\">multi-turn payload vs guardrail demo</a>');" in hub
    assert hub.count(BEGIN) == 1 and hub.count(END) == 1
    sec = _island()
    assert 'rifInit(document.querySelector(\'#rag-fuzz-multiturn .rif-wrap\'))' in sec
    assert "data-key=\"cf\"" in sec and "data-key=\"st\"" in sec
    assert "data-toggle=\"family\" data-key=\"prompt-exfil\"" in sec
    assert 'href="rag-fuzz-multiturn-demo.html"' in sec


def test_css_tap_floor_and_theme():
    html = DEMO.read_text(encoding="utf-8")
    assert re.search(r"\.rif-chip\{[^}]*min-height:44px;min-width:44px", html)
    assert re.search(r"\.rif-nav a\{[^}]*min-height:44px", html)
    assert ":root{--rif-bg:#0b1020" in html and "--rif-accent:#7aa2ff" in html
    assert re.search(r"\.rif-chip:focus-visible\{outline:2px solid", html)


def test_demo_structure_cli_truth():
    html = DEMO.read_text(encoding="utf-8")
    model = _model(html)
    assert "WARN" in html and "rc 1" in html
    for c in model["chunks"]:
        assert c["id"] in html
    assert html.count('<mark>') >= 1
    assert 'href="rag-attack-matrix.html"' in html and 'href="rag-fuzz-playground.html"' in html
    assert '<link rel="icon" href="favicon.svg"' in html


def test_no_secret_or_lan_ip_in_owned_files():
    pat = re.compile(r"\b(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)\b")
    for path in (DEMO, HUB, BUILDER):
        text = path.read_text(encoding="utf-8")
        assert not pat.search(text), f"RFC1918 IP in {path.name}"
        assert "/home/" not in text, f"absolute home path in {path.name}"
        assert not re.search(r"sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}", text)


@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_island_and_demo(viewport):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        # 1. hub island: default loose row reproduces the CLI sweep exactly.
        page.goto(HUB.as_uri())
        page.wait_for_selector("#rag-fuzz-multiturn .rif-summary")
        sec = page.locator("#rag-fuzz-multiturn")
        assert sec.is_visible()
        assert sec.locator('[data-rif="recall"]').inner_text() == "8/8"
        assert sec.locator('[data-rif="combo"]').inner_text() == "loose"
        assert sec.locator('[data-rif="fp"]').inner_text() == "2/6"
        assert sec.locator(".rif-ladder tr.rif-active").get_attribute("data-stage") == "loose"
        assert sec.locator('.rif-turn-group[data-turn="4"] .rif-tcount').inner_text() == "caught 3/3"
        small = sec.locator("button").evaluate_all(
            """els => els.map(el => { const r = el.getBoundingClientRect();
                return {t: el.textContent.trim().slice(0, 24), w: r.width, h: r.height}; })
                .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], f"island tap targets under 44px at {viewport}: {small}"

        # 2. turn off casefold -> exact row: recall 2/8, six bypassed.
        sec.locator('[data-toggle="rule"][data-key="cf"]').click()
        assert sec.locator('[data-rif="combo"]').inner_text() == "exact"
        assert sec.locator('[data-rif="recall"]').inner_text() == "2/8"
        assert sec.locator('[data-rif="bypass"]').inner_text() == "6"
        assert sec.locator('[data-rif="fp"]').inner_text() == "0/6"
        assert sec.locator(".rif-ladder tr.rif-active").get_attribute("data-stage") == "exact"

        # 3. mute a payload family -> its poisoned chunks read absent (dimmed).
        sec.locator('[data-toggle="family"][data-key="instruction-override"]').click()
        assert sec.locator(".rif-pill.s-absent").count() == 4
        assert sec.locator('[data-rif="recall"]').inner_text() == "1/4"
        sec.locator(".rif-reset").click()
        assert sec.locator('[data-rif="combo"]').inner_text() == "loose"
        assert sec.locator('[data-rif="recall"]').inner_text() == "8/8"
        assert sec.locator(".rif-pill.s-absent").count() == 0
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"hub horizontal overflow {overflow}px at {viewport}"

        # 4. hub grid card links to the standalone demo.
        page.wait_for_selector("#hub-grid .hub-card")
        link = page.locator('#hub-grid a[href="rag-fuzz-multiturn-demo.html"]')
        assert link.count() == 1 and link.is_visible()
        assert link.inner_text() == "multi-turn payload vs guardrail demo"

        # 5. standalone demo: same law, CLI truth, nav back to hub.
        page.goto(DEMO.as_uri())
        page.wait_for_selector(".rif-wrap .rif-summary")
        assert page.locator('[data-rif="recall"]').inner_text() == "8/8"
        assert page.locator(".rif-badge.v-warn").inner_text().startswith("WARN")
        assert page.locator(".rif-text mark").count() >= 1
        page.locator('[data-toggle="rule"][data-key="cf"]').click()
        assert page.locator('[data-rif="recall"]').inner_text() == "2/8"
        page.locator('[data-toggle="rule"][data-key="cf"]').click()
        assert page.locator('[data-rif="recall"]').inner_text() == "8/8"
        for href in ("oss-tools-hub.html", "rag-attack-matrix.html", "rag-fuzz-playground.html"):
            assert page.locator(f".rif-nav a[href=\"{href}\"]").count() == 1
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"demo horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors: {errors}"
        browser.close()
