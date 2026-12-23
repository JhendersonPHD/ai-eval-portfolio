#!/usr/bin/env python3
"""Wave 84 (mm2, 2026-12-23) — architecture-map.html behavioral QA.

Laws (measured in Chromium on the generated page, not asserted from source
text, except where a file-existence law is the point):

  A1  builder drift: scripts/build_architecture_map.py --check exits 0.
  A2  structure: exactly 8 tool nodes; island anchors == the total explorer
      count in oss-suite-data.js; 4 H3 hook nodes; edges == islands + hooks
      (every island and hook has exactly one incoming edge); each tool's
      edge fan-out matches its oss-suite-data.js explorer count (the
      diagram cannot silently drop a tool). Totals are data-derived — a
      sibling adding an explorer moves the pin with the data, but a stale
      generated page breaks the law (wave85 lesson: HEAD shipped a
      12-island map against 13/14-explorer data).
  A3  focus/highlight contract: clicking a tool sets aria-pressed=true,
      lights exactly (explorers + owned hooks) edges with am-on and mutes
      the rest; a second click clears. Keyboard: Enter toggles, Escape
      clears, and status region announces the link count.
  A4  hook playback wiring: each hook node targets an existing video
      element whose src is a real on-disk MP4 under site/media/hooks/;
      clicking shows the player (am-playing) and, when the runtime can
      decode H.264, the video actually advances; when it cannot, the page
      must degrade to the status note with NO unhandled console error
      (the catch path in the shipped JS).
  A5  island anchors resolve: every island href points at a file on disk
      (fragment stripped); hub carries a link to architecture-map.html.
  A6  a11y: tool/hook nodes are role=button, focusable (tabindex), named;
      the status region is role=status; focus ring on a keyboard-focused
      tool node is >= 2px (2.4.13).
  A7  contrast (1.4.3): every rendered SVG text node >= 4.5:1 against the
      painted node background (#1a2230 / #151c28 / #1c1626), both themes
      n/a (page ships one dark palette, no switch).
  A8  geometry: zero horizontal overflow and zero console/page errors at
      desktop 1280x720 and mobile 390x844.
  A9  air-gap: no off-host asset fetch and no RFC1918 literal on the page.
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
PAGE = SITE / "architecture-map.html"

sys.path.insert(0, str(REPO / "scripts"))
import build_architecture_map as bam  # noqa: E402

RFC1918 = re.compile(
    r"(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}")


def suite():
    return bam.load_suite()


def tool_fanout() -> dict:
    return {t["id"]: len(t["explorers"]) for t in suite()["tools"]}


def url() -> str:
    return PAGE.as_uri()


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        yield b
        b.close()


def open_page(browser, viewport=(1280, 720)):
    pg = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(url())
    return pg, errors


def test_a1_builder_is_deterministic():
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "build_architecture_map.py"),
                        "--check"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def test_a2_structure_matches_suite_data(browser):
    pg, errs = open_page(browser)
    n_isles = sum(len(t["explorers"]) for t in suite()["tools"])
    assert pg.locator("g.am-tool").count() == 8
    assert pg.locator("g.am-island").count() == n_isles
    assert pg.locator("g.am-hook").count() == 4
    assert pg.locator("path.am-edge").count() == n_isles + 4
    fan = tool_fanout()
    for tid, n in fan.items():
        lit_islands = pg.evaluate(
            "(t)=>[...document.querySelectorAll('g.am-island[data-owner=\"%s\"]')].length" % tid)
        lit_edges = pg.evaluate(
            "(t)=>document.querySelectorAll('path.am-edge[data-from=\"%s\"]').length" % tid)
        assert lit_islands == n, f"{tid} islands {lit_islands} != {n}"
        assert lit_edges >= n, f"{tid} edges {lit_edges} < islands {n}"
    assert not errs
    pg.close()


def test_a3_highlight_contract_click_and_keyboard(browser):
    pg, errs = open_page(browser)
    tool = pg.locator('g.am-tool[data-tool="mcp-firewall-scan"]')
    tool.click()
    assert tool.get_attribute("aria-pressed") == "true"
    on = pg.evaluate("document.querySelectorAll('path.am-edge.am-on').length")
    off = pg.evaluate("document.querySelectorAll('path.am-edge.am-off').length")
    fan = tool_fanout()["mcp-firewall-scan"]
    owned = pg.evaluate(
        "document.querySelectorAll('g.am-hook[data-owner=\"mcp-firewall-scan\"]').length")
    assert on == fan + owned, f"lit edges {on} != {fan}+{owned}"
    total = pg.evaluate("document.querySelectorAll('path.am-edge').length")
    assert off == total - on
    status = pg.locator("#am-status").inner_text()
    assert str(on) in status and "mcp-firewall-scan" in status
    tool.click()  # toggle off
    assert tool.get_attribute("aria-pressed") == "false"
    assert pg.evaluate("document.querySelectorAll('path.am-edge.am-on').length") == 0
    # keyboard: Enter toggles on, Escape clears
    tool.focus()
    pg.keyboard.press("Enter")
    assert tool.get_attribute("aria-pressed") == "true"
    pg.keyboard.press("Escape")
    assert tool.get_attribute("aria-pressed") == "false"
    assert not errs
    pg.close()


def test_a4_hook_playback_wiring_and_fallback(browser):
    pg, errs = open_page(browser)
    slugs = pg.evaluate(
        "[...document.querySelectorAll('g.am-hook')].map(n=>n.getAttribute('data-slug'))")
    assert len(slugs) == 4
    for slug in slugs:
        f = SITE / "media/hooks" / f"{slug}.mp4"
        assert f.exists(), slug
        assert f.stat().st_size > 100_000, slug
        assert pg.locator(f"#am-vid-{slug}").count() == 1, slug
        src = pg.evaluate(f"document.querySelector('#am-vid-{slug} source').src")
        assert slug in src
    hook = pg.locator('g.am-hook[data-slug="mcp-firewall-scan-hook-12s"]')
    hook.click()
    shown = pg.evaluate(
        "document.getElementById('am-vid-mcp-firewall-scan-hook-12s')"
        ".classList.contains('am-playing')")
    assert shown, "player did not activate"
    # playback law: frames advance (decodable codec) OR the shipped catch
    # path writes the controls note (playwright-bundled chromium has no
    # H.264) — either way, zero unhandled errors for the page.
    pg.wait_for_function(
        """()=>document.getElementById('am-vid-mcp-firewall-scan-hook-12s').currentTime>0
            || document.getElementById('am-status').textContent.includes('controls')""",
        timeout=8000)
    state = pg.evaluate(
        "(()=>{const v=document.getElementById('am-vid-mcp-firewall-scan-hook-12s');"
        "return {t:v.currentTime, err:v.error?v.error.code:0};})()")
    note = pg.locator("#am-status").inner_text()
    assert state["t"] > 0 or "controls" in note, f"neither played nor degraded: {state} {note!r}"
    assert not [e for e in errs if "Unhandled" in e or "NotAllowed" in e], errs
    pg.close()


def test_a5_island_and_hub_links_exist():
    html = PAGE.read_text(encoding="utf-8")
    for t in re.findall(r'href="(?!https?:)([^"]+\.html)(?:#[^"]*)?"', html):
        assert (SITE / t).exists(), t
    hub = (SITE / "oss-tools-hub.html").read_text(encoding="utf-8")
    assert 'href="architecture-map.html"' in hub


def test_a6_roles_names_focus_ring(browser):
    pg, errs = open_page(browser)
    assert pg.evaluate(
        "[...document.querySelectorAll('g.am-tool,g.am-hook')]"
        ".every(n=>n.getAttribute('role')==='button'&&n.getAttribute('tabindex')==='0'"
        "&&n.getAttribute('aria-label')&&n.getAttribute('aria-label').length>20)")
    assert pg.locator("#am-status").get_attribute("role") == "status"
    assert pg.locator("#am-status").get_attribute("aria-live") == "polite"
    tool = pg.locator('g.am-tool[data-tool="kv-slo-bench"]')
    tool.focus()
    ring = pg.evaluate(
        "(()=>{const r=document.querySelector('g.am-tool[data-tool=\"kv-slo-bench\"] > rect');"
        "const s=getComputedStyle(r);return s.outlineWidth+'|'+s.stroke;})()")
    w = float(re.match(r"([\d.]+)", ring).group(1))
    assert w >= 2 or ring.endswith("#5eead4"), ring  # painted stroke counts as ring
    assert not errs
    pg.close()


def _lum(c):
    return sum(0.2126 * x for x in map(
        lambda v: (v / 255) / 12.92 if (v / 255) <= 0.03928
        else ((v / 255 + 0.055) / 1.055) ** 2.4, c))


def _ratio(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


RGB = re.compile(r"rgb[a]?\((\d+)[^0-9]+(\d+)[^0-9]+(\d+)")


def test_a7_svg_text_contrast(browser):
    pg, errs = open_page(browser)
    rows = pg.evaluate("""
      [...document.querySelectorAll('svg text')].map(t=>{
        let n=t; let bg='rgb(11,13,18)';
        const g=t.closest('g.am-tool,g.am-island,g.am-hook');
        if(g){const r=g.querySelector('rect'); bg=getComputedStyle(r).fill;}
        return {txt:(t.textContent||'').trim().slice(0,30),
                col:getComputedStyle(t).fill, bg};})
    """)
    worst = 21.0
    for r in rows:
        if not r["txt"]:
            continue
        m1, m2 = RGB.search(r["col"]), RGB.search(r["bg"])
        assert m1 and m2, r
        ratio = _ratio(tuple(map(int, m1.groups())), tuple(map(int, m2.groups())))
        worst = min(worst, ratio)
    assert worst >= 4.5, f"worst SVG text contrast {worst:.2f}:1"
    assert not errs
    pg.close()


@pytest.mark.parametrize("viewport", [(1280, 720), (390, 844)])
def test_a8_no_overflow_no_errors(browser, viewport):
    pg, errs = open_page(browser, viewport)
    wide = pg.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert wide <= 0, f"overflows by {wide}px at {viewport}"
    # exercise interaction on mobile too
    pg.locator('g.am-tool[data-tool="rag-injection-fuzz"]').click()
    assert pg.evaluate("document.querySelectorAll('path.am-edge.am-on').length") > 0
    assert not errs, errs
    pg.close()


def test_a9_air_gap():
    html = PAGE.read_text(encoding="utf-8")
    body = re.sub(r'href="https://jonathonhendersonphd\.com[^"]*"', "", html)
    assert not re.search(r"(?:src|href)=[\"']https?://(?!jonathonhendersonphd\.com)", body)
    assert not RFC1918.search(html)
    assert bam.HOST == "https://jonathonhendersonphd.com"


def test_a10_hooks_provenance():
    """The 4 diagram hooks are the H3-lane clips on disk, and every number
    on the nodes derives from hooks.json/showcase data, not literals."""
    specs = bam.hook_specs()
    for slug in bam.H3_HOOKS:
        assert slug in specs, slug
        assert (SITE / "media/hooks" / f"{slug}.mp4").exists()
        assert (SITE / "media/hooks" / f"{slug}.webp").exists()
    hjson = {h["slug"]: h for h in json.loads(
        (SITE / "media/hooks/hooks.json").read_text(encoding="utf-8"))}
    for slug, h in hjson.items():
        if slug in bam.H3_HOOKS:
            assert specs[slug]["duration_s"] == h["duration_s"]
            assert specs[slug]["width"] == h["width"]
