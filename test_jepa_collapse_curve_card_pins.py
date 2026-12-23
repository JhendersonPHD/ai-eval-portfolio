#!/usr/bin/env python3
"""Pins for the sub4 wave 251 jepa-occlusion-probe latent-collapse curve card:
standalone demo site/jepa-collapse-curve-demo.html + the oss-tools-hub island.
Zero-CDN law, the live judge ported to Python must reproduce the CLI fixture
verdict (jepa-base pass, jepa-weak block, suite BLOCK rc 2) at default
thresholds and under every gate-off / slider combination, and Playwright must
see the same at 1280x720 and 375x812 with no console errors."""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
DEMO = SITE / "jepa-collapse-curve-demo.html"
HUB = SITE / "oss-tools-hub.html"
BUILDER = ROOT / "scripts" / "build_jepa_collapse_curve_demo.py"
BEGIN = "<!-- JCC-ISLAND:BEGIN -->"
END = "<!-- JCC-ISLAND:END -->"
MODEL_RE = re.compile(r'<script type="application/json" class="jcc-data">(.*?)</script>', re.S)
ORDER = {"pass": 0, "warn": 1, "block": 2}


def _model(html: str) -> dict:
    m = MODEL_RE.search(html)
    assert m, "model script block missing"
    return json.loads(m.group(1).replace("<\\/", "</"))


def _island() -> str:
    src = HUB.read_text(encoding="utf-8")
    b, e = src.index(BEGIN), src.index(END)
    return src[b:e]


def _q2(v: float) -> float:
    return math.floor(v * 100 + 0.5) / 100


def _rankme(sp: list[float]) -> float:
    """Exact port of the in-page rankme(): exp(-sum p*ln p) over x^2 spectrum."""
    e = [x * x for x in sp]
    tot = sum(e)
    h = 0.0
    for x in e:
        if x > 0:
            p = x / tot
            h += p * math.log(p)
    return math.exp(-h)


def _judge(m: dict, t: dict, cos_on: bool, ratio_on: bool,
           pr: float, wr: float) -> dict:
    """Exact port of jccInit()'s judge() law over embedded CLI numbers."""
    rr = _q2(m["ee"] / m["eb"]) if m["ee"] is not None and m["eb"] else None
    cos_pass = m["ce"] >= t["pc"]
    cos_warn = m["ce"] >= t["wc"]
    r_pass = rr is None or rr >= pr
    r_warn = rr is None or rr >= wr
    ok_pass = (not cos_on or cos_pass) and (not ratio_on or r_pass)
    ok_warn = (not cos_on or cos_warn) and (not ratio_on or r_warn)
    fired = []
    if cos_on and m["ce"] < t["pc"]:
        fired.append("cosine")
    if ratio_on and rr is not None and rr < pr:
        fired.append("collapse")
    return {"dec": "pass" if ok_pass else ("warn" if ok_warn else "block"),
            "rr": rr, "fired": fired}


def _suite(model: dict, cos_on: bool, ratio_on: bool,
           pr: float, wr: float) -> str:
    worst = "pass"
    for m in model["models"]:
        d = _judge(m, model["t"], cos_on, ratio_on, pr, wr)["dec"]
        if ORDER[d] > ORDER[worst]:
            worst = d
    return worst


def test_builder_check_in_sync():
    proc = subprocess.run([sys.executable, str(BUILDER), "--check"],
                          cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "in sync" in proc.stdout and "rc=2" in proc.stdout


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
        assert u.startswith("https://jonathonhendersonphd.com"), u


def test_island_zero_cdn():
    sec = _island()
    assert not re.search(r"https?://", sec), "hub island must carry no URL references"
    assert not re.search(r"<link\b", sec) and "@import" not in sec
    assert sec.count('<script type="application/json" class="jcc-data">') == 1
    assert '<style id="jcc-card-css">' in sec and "<style>" not in sec.replace('<style id="jcc-card-css">', "")
    assert 'id="jepa-collapse-curve" class="sl-island"' in sec


def test_js_recompute_matches_cli_fixture():
    model = _model(DEMO.read_text(encoding="utf-8"))
    t = model["t"]
    assert (model["suite"], model["rc"], model["decision"]) == ("jepa-occlusion-demo", 2, "block")
    assert t == {"pc": 0.8, "wc": 0.6, "pr": 0.6, "wr": 0.35}
    assert [m["dec"] for m in model["models"]] == ["pass", "block"]
    for m in model["models"]:
        assert _judge(m, t, True, True, t["pr"], t["wr"])["dec"] == m["dec"], m["label"]
    assert _suite(model, True, True, t["pr"], t["wr"]) == "block"
    # cosine gate off: jepa-weak survives on rank_ratio 0.65 >= 0.60 -> suite PASS
    assert _suite(model, False, True, t["pr"], t["wr"]) == "pass"
    # collapse gate off: weak still blocked by cosine 0.41 < 0.60
    assert _suite(model, True, False, t["pr"], t["wr"]) == "block"
    # both off: everything passes
    assert _suite(model, False, False, t["pr"], t["wr"]) == "pass"
    # pass_ratio 0.95: base (0.93) drops to warn, weak (0.65) gains collapse gate
    jb = _judge(model["models"][0], t, True, True, 0.95, t["wr"])
    jw = _judge(model["models"][1], t, True, True, 0.95, t["wr"])
    assert jb["dec"] == "warn" and jb["fired"] == ["collapse"]
    assert jw["dec"] == "block" and jw["fired"] == ["cosine", "collapse"]


def test_rankme_mirror_matches_cli_eff_rank():
    model = _model(DEMO.read_text(encoding="utf-8"))
    for m in model["models"]:
        for p in m["probes"]:
            assert abs(_rankme(p["sp"]) - p["er"]) <= 0.005, (m["label"], p["id"])
            assert _q2(_rankme(p["sp"])) == p["er"], (m["label"], p["id"])


def test_hub_wiring_collapse_card():
    hub = HUB.read_text(encoding="utf-8")
    assert 'collapse:"jepa-collapse-curve-demo.html"' in hub
    assert "if (tool.collapse) parts.push('<a href=\"' + tool.collapse + '\">latent-collapse curve demo</a>');" in hub
    assert hub.count(BEGIN) == 1 and hub.count(END) == 1
    sec = _island()
    assert 'window.jccInit(r)' in sec
    assert 'data-jcc-gate="cos"' in sec and 'data-jcc-gate="ratio"' in sec
    assert 'id="jcc-pr-i"' in sec and 'id="jcc-wr-i"' in sec
    assert 'href="jepa-collapse-curve-demo.html"' in sec


def test_css_tap_floor_and_theme():
    html = DEMO.read_text(encoding="utf-8")
    assert re.search(r"\.jcc-chip\{[^}]*min-height:44px;min-width:44px", html)
    assert re.search(r"\.jcc-reset\{[^}]*min-height:44px", html)
    assert re.search(r"\.jcc-chip:focus-visible\{outline:2px solid", html)
    assert "--jcc-accent,#7aa2ff" in html


def test_demo_structure_cli_truth():
    html = DEMO.read_text(encoding="utf-8")
    model = _model(html)
    assert "BLOCK" in html and "rc 2" in html
    assert "jepa-base" in html and "jepa-weak" in html
    assert "RankMe" in html and "2303.07276" in html
    for m in model["models"]:
        for p in m["probes"]:
            assert p["id"] in html

def test_no_secret_or_lan_ip_in_owned_files():
    pat = re.compile(r"\b(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)\b")
    for path in (DEMO, HUB, BUILDER):
        text = path.read_text(encoding="utf-8")
        assert not pat.search(text), f"RFC1918 IP in {path.name}"
        assert "/home/" not in text, f"absolute home path in {path.name}"
        assert not re.search(r"sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}", text)


def _set_range(page, locator, value: str) -> None:
    locator.evaluate(
        """(el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); }""",
        value)


@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_island_and_demo(viewport):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        # 1. hub island: default state reproduces the CLI fixture exactly.
        page.goto(HUB.as_uri())
        page.wait_for_selector("#jepa-collapse-curve .jcc-summary")
        sec = page.locator("#jepa-collapse-curve")
        assert sec.is_visible()
        assert sec.locator('[data-jcc="sum"]').inner_text() == "BLOCK"
        assert sec.locator('svg.jcc-chart circle.jcc-pt').count() == 18
        rows = sec.locator("[data-jcc=tbl] tr")
        assert rows.count() == 3
        assert "cosine" in rows.nth(2).inner_text() and "collapse" not in rows.nth(2).inner_text()
        assert "pass" in rows.nth(1).inner_text().lower()
        assert sec.locator('[data-jcc="cos"]').inner_text() == "gates: cosine ON · collapse ON"
        small = sec.locator("button").evaluate_all(
            """els => els.map(el => { const r = el.getBoundingClientRect();
                return {t: el.textContent.trim().slice(0, 24), w: r.width, h: r.height}; })
                .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
        )
        assert small == [], f"island tap targets under 44px at {viewport}: {small}"

        # 2. cosine gate off -> weak survives on rank ratio -> suite PASS.
        sec.locator('[data-jcc-gate="cos"]').click()
        assert sec.locator('[data-jcc="sum"]').inner_text() == "PASS"
        assert sec.locator('[data-jcc="cos"]').inner_text() == "gates: cosine off · collapse ON"
        assert sec.locator("[data-jcc=tbl] tr").nth(2).inner_text().lower().count("pass") >= 1
        sec.locator(".jcc-reset").click()
        assert sec.locator('[data-jcc="sum"]').inner_text() == "BLOCK"

        # 3. collapse gate off -> weak still blocked by cosine.
        sec.locator('[data-jcc-gate="ratio"]').click()
        assert sec.locator('[data-jcc="sum"]').inner_text() == "BLOCK"
        sec.locator(".jcc-reset").click()

        # 4. pass_ratio 0.95 -> base warn, weak gains collapse in fired list.
        _set_range(page, sec.locator('[data-jcc="pr"]'), "0.95")
        assert sec.locator('[data-jcc="pr-out"]').inner_text() == "0.95"
        r2 = sec.locator("[data-jcc=tbl] tr").nth(2)
        assert "cosine + collapse" in r2.inner_text()
        assert "warn" in sec.locator("[data-jcc=tbl] tr").nth(1).inner_text().lower()

        # 5. clamp law: warn_ratio above pass_ratio snaps pass_ratio up.
        _set_range(page, sec.locator('[data-jcc="wr"]'), "0.99")
        assert sec.locator('[data-jcc="pr-out"]').inner_text() == "0.99"
        assert sec.locator('[data-jcc="wr-out"]').inner_text() == "0.99"
        sec.locator(".jcc-reset").click()
        assert sec.locator('[data-jcc="pr-out"]').inner_text() == "0.60"
        assert sec.locator('[data-jcc="wr-out"]').inner_text() == "0.35"
        assert sec.locator('[data-jcc="sum"]').inner_text() == "BLOCK"

        # 6. clicking the weak 80% point updates the probe readout.
        sec.locator('circle[data-jcc-pt="p-weak-80"]').click()
        assert "probe p-weak-80" in sec.locator('[data-jcc="spec"]').inner_text()
        assert "3.29" in sec.locator('[data-jcc="specinfo"]').inner_text()
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"hub horizontal overflow {overflow}px at {viewport}"

        # 7. hub grid card links to the standalone demo.
        page.wait_for_selector("#hub-grid .hub-card")
        link = page.locator('#hub-grid a[href="jepa-collapse-curve-demo.html"]')
        assert link.count() == 1 and link.is_visible()
        assert link.inner_text() == "latent-collapse curve demo"

        # 8. standalone demo: same law, CLI truth, nav back to hub.
        page.goto(DEMO.as_uri())
        page.wait_for_selector(".jcc-wrap .jcc-summary")
        assert page.locator('[data-jcc="sum"]').inner_text() == "BLOCK"
        assert page.locator('svg.jcc-chart circle.jcc-pt').count() == 18
        page.locator('[data-jcc-gate="cos"]').click()
        assert page.locator('[data-jcc="sum"]').inner_text() == "PASS"
        page.locator(".jcc-reset").click()
        assert page.locator('[data-jcc="sum"]').inner_text() == "BLOCK"
        assert page.locator('.jcc-prov a[href="oss-tools-hub.html"]').count() == 1
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"demo horizontal overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors: {errors}"
        browser.close()
