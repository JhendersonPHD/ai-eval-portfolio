#!/usr/bin/env python3
"""Wave 78 (mm2, 2026-12-23) — cross-page dark-theme visual audit of the
portfolio interactive explorer islands at 1280x720 and 375x812.

Laws verified on every island page:
  L1  zero console errors / uncaught page errors, zero document overflow.
  L2  dark body surface; visible HTML text and SVG <text> meet >= 3:1 against
      the nearest opaque ancestor background (gradient backgrounds skipped);
      no visible text under 10px.
  L3  internal relative links resolve to files on disk; the OSS hub links
      every explorer island (link parity).
"""
from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = "oss-tools-hub.html"
ISLANDS = [
    "meta-mcp-tool-discovery-firewall.html",
    "otel-genai-trace-silent-zombie.html",
    "live-3toad-moe-kv-slo.html",
    "agent-zombie-trace-waterfall-demo.html",
    "rag-attack-matrix.html",
    "rag-fuzz-playground.html",
    "kv-slo-envelope-demo.html",
    "kv-slo-simulator.html",
    "coordinate-ruler-perceptual-gate.html",
    "judge-drift-kappa-demo.html",
    "h3-clip-showcase.html",
]
PAGES = [HUB, *ISLANDS]

AUDIT_JS = r"""() => {
  const rgba = (s) => {
    if (!s) return null;
    const m = s.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(',').map((x) => parseFloat(x));
    return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1};
  };
  const lum = (c) => {
    const f = (x) => { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); };
    return .2126 * f(c.r) + .7152 * f(c.g) + .0722 * f(c.b);
  };
  const contrast = (f, b) => {
    const l1 = lum(f), l2 = lum(b);
    return (Math.max(l1, l2) + .05) / (Math.min(l1, l2) + .05);
  };
  const bg = (el) => {
    let n = el;
    while (n && n !== document.documentElement) {
      const cs = getComputedStyle(n);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return null;
      const c = rgba(cs.backgroundColor);
      if (c && c.a > 0.8) return c;
      n = n.parentElement;
    }
    return rgba(getComputedStyle(document.body).backgroundColor);
  };
  const lowText = [], lowSvg = [], tiny = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('svg')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    const own = Array.from(el.childNodes).some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!own) continue;
    const fs = parseFloat(cs.fontSize);
    const text = (el.textContent || '').trim().slice(0, 30);
    if (fs < 10) tiny.push({tag: el.tagName, cls: String(el.className).slice(0, 30), text, fs});
    const fg = rgba(cs.color), b = bg(el);
    if (!fg || !b) continue;
    const cr = contrast(fg, b);
    if (cr < 3.0) lowText.push({tag: el.tagName, cls: String(el.className).slice(0, 30), text, cr: +cr.toFixed(2)});
  }
  for (const el of document.querySelectorAll('svg text')) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    const fg = rgba(cs.fill), b = bg(el);
    if (!fg || !b) continue;
    const cr = contrast(fg, b);
    if (cr < 3.0) lowSvg.push({text: (el.textContent || '').trim().slice(0, 24), cr: +cr.toFixed(2), fill: cs.fill});
  }
  const links = Array.from(document.querySelectorAll('a[href]'))
    .map((a) => a.getAttribute('href'))
    .filter((h) => h && !h.startsWith('#') && !h.startsWith('mailto:') &&
                   !h.startsWith('http') && !h.startsWith('javascript:') && !h.startsWith('tel:'));
  const bodyBg = rgba(getComputedStyle(document.body).backgroundColor);
  return {
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    lowText, lowSvg, tiny, links, bodyBg,
  };
}"""


def test_hub_links_every_island():
    hub = (SITE / HUB).read_text(encoding="utf-8")
    for page in ISLANDS:
        assert page in hub, f"{HUB} missing link to {page}"


@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_islands_visual_audit(viewport):
    from playwright.sync_api import sync_playwright

    width, height = viewport
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name in PAGES:
            path = SITE / name
            assert path.is_file(), path
            page = browser.new_page(viewport={"width": width, "height": height}, color_scheme="dark")
            errors: list[str] = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(path.as_uri())
            page.wait_for_timeout(250)
            r = page.evaluate(AUDIT_JS)

            assert errors == [], f"{name} @ {width}: console/page errors {errors[:3]}"
            assert r["overflow"] <= 0, f"{name} @ {width}: horizontal overflow {r['overflow']}px"
            assert r["bodyBg"] and (r["bodyBg"]["r"] + r["bodyBg"]["g"] + r["bodyBg"]["b"]) < 150, \
                f"{name} @ {width}: body is not a dark surface {r['bodyBg']}"
            assert r["lowText"] == [], f"{name} @ {width}: low-contrast HTML text {r['lowText'][:3]}"
            assert r["lowSvg"] == [], f"{name} @ {width}: low-contrast SVG text {r['lowSvg'][:3]}"
            assert r["tiny"] == [], f"{name} @ {width}: text under 10px {r['tiny'][:3]}"

            missing = []
            for href in r["links"]:
                target = href.split("#")[0].split("?")[0]
                if target and not path.parent.joinpath(target).resolve().exists():
                    missing.append(href)
            assert missing == [], f"{name} @ {width}: broken internal links {missing[:3]}"
            page.close()
        browser.close()
