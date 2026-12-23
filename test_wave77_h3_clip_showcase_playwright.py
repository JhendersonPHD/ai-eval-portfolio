#!/usr/bin/env python3
"""Wave 77 (mm2, 2026-12-23) — 10–15s SFW H3 Clip Showcase & Storyboard
Player shelf: data parity + air-gap/zero-CDN wiring + Playwright visual QA at
1280x720 and 375x812.

Laws:
  L1  site/h3-clip-showcase-data.js is generated (--check green) from the
      local hooks/manifest/storyboard assets: exactly the 8 OSS eval tool ids,
      2x 12s H3 hooks, 5x 30s explainer MP4s, 1 storyboard-only slot, 4 beats
      each, every referenced mp4/poster exists and its byte size matches.
  L2  zero-CDN + strict L3 SFW: no http in page/css/js/data, no off-policy
      tokens (nsfw / l2 / glassthorn / adult / explicit); hub links shelf.
  L3  Playwright: 8 cards, badges 8/2/6, filter chips (2/4/1/all), search,
      judge card slot fallback, card storyboard open, beat click, play/pause
      advance, restart, forced poster error -> graceful fallback, tap targets
      >=44px, zero horizontal overflow, zero console/page errors, viewport-
      width PNG screenshots.
"""
from __future__ import annotations

import json
import re
import struct
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "h3-clip-showcase.html"
CSS = SITE / "h3-clip-showcase.css"
JS = SITE / "h3-clip-showcase.js"
DATA = SITE / "h3-clip-showcase-data.js"
BUILDER = REPO / "scripts" / "build_h3_clip_showcase_data.py"
HUB = SITE / "oss-tools-hub.html"
TOOLS = ["mcp-firewall-scan", "agent-zombie-trace", "rag-injection-fuzz", "kv-slo-bench",
         "cua-ruler-bench", "judge-drift-check", "jepa-occlusion-probe", "h3-video-eval",
         "h3-promo-w351"]


def _data() -> dict:
    text = DATA.read_text(encoding="utf-8")
    assert text.startswith("/* GENERATED")
    body = text.split("window.H3_SHOWCASE_DATA = ", 1)[1].rsplit(";", 1)[0]
    return json.loads(body)


def test_builder_data_assets_and_airgap():
    r = subprocess.run(["python3", str(BUILDER), "--check"], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    d = _data()
    assert d["schema"] == "l3-portfolio/h3-clip-showcase-data/v1"
    assert [c["tool_id"] for c in d["clips"]] == TOOLS
    # wave 93: counts are pinned as an invariant against the clip list, not as
    # frozen literals — render waves (W837 judge-drift-check h3-12s) legitimately
    # move these numbers, and a stale literal silently falsifies the law.
    KIND_KEY = {"h3_12s": "h3-12s", "explainer_30s": "explainer-30s",
                "storyboard_only": "storyboard-only", "promo_preview": "promo-preview"}
    kinds: dict[str, int] = {}
    for c in d["clips"]:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    assert d["counts"]["tools"] == len(d["clips"]) == len(TOOLS)
    assert d["counts"]["storyboard_shots"] == sum(len(c["storyboard"]["shots"]) for c in d["clips"])
    for key, kind in KIND_KEY.items():
        assert d["counts"][key] == kinds.get(kind, 0), (key, kinds)
    for c in d["clips"]:
        assert len(c["storyboard"]["shots"]) == 4, c["tool_id"]
        for rel, size in ((c["mp4"], c["mp4_bytes"]), (c["poster"], c["poster_bytes"])):
            if rel:
                p = SITE / rel
                assert p.is_file(), p
                assert p.stat().st_size == size, (c["tool_id"], rel)
        if c["kind"] == "storyboard-only":
            assert c["mp4"] is None and c["poster"] is None
        else:
            assert c["mp4"].startswith("media/") and c["poster"].startswith("media/")
    h3 = [c for c in d["clips"] if c["kind"] == "h3-12s"]
    assert h3 and all(c["tool_id"] in TOOLS for c in h3)
    assert all(c["duration_s"] == 12.0 and c["backend"] == "minimax_h3_ref2v_turbo_4step" for c in h3)


def test_zero_cdn_airgap_and_wiring():
    src = PAGE.read_text(encoding="utf-8")
    body = src.split("</head>", 1)[1]
    assert "http" not in body
    for f in (CSS, JS):
        assert "http" not in f.read_text(encoding="utf-8"), f.name
    # strict L3 SFW air-gap: no off-policy tokens in shipped showcase files/data
    forbidden = re.compile(r"\b(nsfw|l2|glassthorn|adult|explicit)\b", re.I)
    for f in (PAGE, CSS, JS, DATA):
        assert not forbidden.search(f.read_text(encoding="utf-8")), f.name
    for needle in [
        '<link rel="stylesheet" href="h3-clip-showcase.css">',
        '<script src="h3-clip-showcase-data.js"></script>',
        '<script src="h3-clip-showcase.js"></script>',
        'id="hs-search"', 'id="hs-grid"', 'id="hs-count"', 'id="hs-player"',
        'id="hs-beats"', 'id="hs-play"', 'id="hs-restart"', 'id="hs-progress"',
        'id="hs-beat-detail"', 'id="hs-source"',
    ]:
        assert needle in src, needle
    assert 'href="h3-clip-showcase.html"' in HUB.read_text(encoding="utf-8")


def _png_dims(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_h3_showcase(viewport, tmp_path):
    from playwright.sync_api import sync_playwright
    d = _data()
    by_tool = {c["tool_id"]: c for c in d["clips"]}
    n_mp4 = sum(1 for c in d["clips"] if c["mp4"])
    slot_tools = sorted(t for t, c in by_tool.items() if not c["mp4"])
    kind_tools: dict[str, list[str]] = {}
    for c in d["clips"]:
        kind_tools.setdefault(c["kind"], []).append(c["tool_id"])
    n_all = len(d["clips"])

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(PAGE.as_uri())
        page.wait_for_selector("#hs-grid .hs-card")
        page.wait_for_selector("#hs-player:not([hidden])")

        def txt(sel):
            return page.locator(sel).inner_text().strip()

        # L3a — shelf renders all 9 cards + badges
        # wave 93: badges derived from the generated data (W837 moved
        # judge-drift-check to h3-12s; frozen literals silently falsified)
        assert page.locator("#hs-grid .hs-card").count() == n_all
        assert txt("#hs-count") == f"Showing {n_all} of {n_all} tools"
        assert txt("#hs-count-tools") == str(d["counts"]["tools"])
        assert txt("#hs-count-h3") == str(d["counts"]["h3_12s"])
        assert txt("#hs-count-mp4") == str(n_mp4)
        assert txt("#hs-count-promo") == str(d["counts"]["promo_preview"])
        mcp = page.locator('.hs-card[data-tool="mcp-firewall-scan"]')
        assert mcp.locator("video source").get_attribute("src") == "media/hooks/mcp-firewall-scan-hook-12s.mp4"
        assert mcp.locator("video").get_attribute("poster") == "media/hooks/mcp-firewall-scan-hook-12s.webp"
        assert mcp.locator(".hs-fallback").is_hidden()
        # wave 79 — the two 12s social hooks from 723cdd1 + the promo preview are
        # embedded with poster frames and a click-to-play control.
        zombie = page.locator('.hs-card[data-tool="agent-zombie-trace"]')
        assert zombie.locator("video source").get_attribute("src") == "media/hooks/agent-zombie-trace-hook-12s.mp4"
        assert zombie.locator("video").get_attribute("poster") == "media/hooks/agent-zombie-trace-hook-12s.webp"
        promo = page.locator('.hs-card[data-tool="h3-promo-w351"]')
        assert promo.locator("video source").get_attribute("src") == "media/hooks/h3-promo-w351-preview-12s.mp4"
        assert promo.locator("video").get_attribute("poster") == "media/hooks/h3-promo-w351-preview-12s.webp"
        for card in (mcp, zombie, promo):
            v = card.locator("video")
            assert v.get_attribute("controls") is not None
            assert v.get_attribute("preload") == "none"
            assert v.get_attribute("playsinline") is not None
            assert card.locator("[data-play]").count() == 1
            assert card.locator("[data-play]").get_attribute("aria-pressed") == "false"
        assert page.locator("#hs-grid [data-play]").count() == n_mp4
        # poster frames actually decode at the declared 1280x720 (not just attributes)
        posters = page.evaluate("""async () => {
          const out = {};
          for (const t of ['mcp-firewall-scan','agent-zombie-trace','h3-promo-w351']) {
            const v = document.querySelector('.hs-card[data-tool="' + t + '"] video');
            const img = new Image();
            img.src = v.getAttribute('poster');
            try { await img.decode(); out[t] = [img.naturalWidth, img.naturalHeight]; }
            catch (e) { out[t] = String(e); }
          }
          return out;
        }""")
        assert posters == {"mcp-firewall-scan": [1280, 720],
                           "agent-zombie-trace": [1280, 720],
                           "h3-promo-w351": [1280, 720]}, posters
        if slot_tools:
            judge = page.locator(f'.hs-card[data-tool="{slot_tools[0]}"]')
            assert judge.get_attribute("data-fallback") == "slot"
            assert judge.locator(".hs-fallback").is_visible()
            assert "MP4 slot pending" in judge.locator(".hs-fallback").inner_text()
            assert judge.locator("video").is_hidden()
            assert judge.locator("[data-play]").count() == 0
        else:
            jd = page.locator('.hs-card[data-tool="judge-drift-check"]')
            assert jd.locator("[data-play]").count() == 1
            assert jd.locator("video").count() == 1

        # L3b — kind filter chips (wave 93: expected sets derived from data)
        for kind in ("h3-12s", "promo-preview", "explainer-30s", "storyboard-only"):
            page.locator(f'.hs-chip[data-filter="{kind}"]').click()
            want = sorted(kind_tools.get(kind, []))
            got = sorted(str(c.get_attribute("data-tool"))
                         for c in page.locator("#hs-grid .hs-card").all())
            assert got == want, kind
            assert txt("#hs-count") == f"Showing {len(want)} of {n_all} tools", kind
        page.locator('.hs-chip[data-filter="all"]').click()
        assert page.locator("#hs-grid .hs-card").count() == n_all

        # L3c — search filter
        page.locator("#hs-search").fill("judge")
        assert page.locator("#hs-grid .hs-card").count() == 1
        assert txt("#hs-count") == "Showing 1 of 9 tools"
        page.locator("#hs-search").fill("no-such-tool-xyz")
        assert page.locator("#hs-grid .hs-card").count() == 0
        assert "No tool matches" in txt("#hs-grid")
        page.locator("#hs-search").fill("")
        assert page.locator("#hs-grid .hs-card").count() == 9

        # L3d — default storyboard player (mcp) + beat click
        assert "MCP Firewall Scan" in txt("#hs-player-title")
        assert page.locator("#hs-beats .hs-beat").count() == 4
        assert page.locator("#hs-beats .hs-beat.is-active").get_attribute("data-beat") == "0"
        page.locator('#hs-beats .hs-beat[data-beat="2"]').click()
        assert page.locator("#hs-beats .hs-beat.is-active").get_attribute("data-beat") == "2"
        assert "Beat 3 / 4" in txt("#hs-beat-detail")
        assert page.locator("#hs-progress").evaluate("el => el.style.width") == "75%"

        # L3e — open another card's storyboard, play advances, pause, restart
        page.locator('[data-sb="rag-injection-fuzz"]').scroll_into_view_if_needed()
        page.locator('[data-sb="rag-injection-fuzz"]').click()
        assert "RAG Injection Fuzz" in txt("#hs-player-title")
        assert "storyboard player · 30s explainer mp4" in txt("#hs-player-kind").lower()
        assert page.locator("#hs-beats .hs-beat").count() == 4
        assert "on screen" in txt("#hs-beat-detail").lower()
        page.locator("#hs-play").click()
        assert page.locator("#hs-play").get_attribute("aria-pressed") == "true"
        page.wait_for_timeout(1600)
        assert page.evaluate("() => window.H3_SHOWCASE.state.beat") >= 1
        assert page.evaluate("() => window.H3_SHOWCASE.state.playing") is True
        page.locator("#hs-play").click()
        assert page.locator("#hs-play").get_attribute("aria-pressed") == "false"
        page.locator("#hs-restart").click()
        assert page.evaluate("() => window.H3_SHOWCASE.state.beat") == 0
        assert page.evaluate("() => window.H3_SHOWCASE.state.playing") is False

        # L3f0 — click-to-play control toggles playback state (wave 79)
        pbtn = promo.locator("[data-play]")
        pbtn.scroll_into_view_if_needed()
        assert pbtn.get_attribute("aria-label") == "Play H3 Promo Preview (w351) clip"
        pbtn.click()
        page.wait_for_function(
            "() => document.querySelector('.hs-card[data-tool=\"h3-promo-w351\"] video').paused === false")
        assert pbtn.get_attribute("aria-pressed") == "true"
        assert pbtn.get_attribute("aria-label") == "Pause H3 Promo Preview (w351) clip"
        pbtn.click()
        page.wait_for_function(
            "() => document.querySelector('.hs-card[data-tool=\"h3-promo-w351\"] video').paused === true")
        assert pbtn.get_attribute("aria-pressed") == "false"

        # L3f — forced poster failure -> graceful inline fallback
        page.evaluate("""() => {
          const c = document.querySelector('.hs-card[data-tool="mcp-firewall-scan"]');
          if (c) { c.setAttribute('data-poster', 'media/definitely-missing-poster.webp');
                   window.H3_SHOWCASE.probeCard(c); }
        }""")
        page.wait_for_selector('.hs-card[data-tool="mcp-firewall-scan"][data-poster-failed]')
        mcp_fb = page.locator('.hs-card[data-tool="mcp-firewall-scan"] .hs-fallback')
        assert mcp_fb.is_visible()
        assert "Poster failed to load" in mcp_fb.inner_text()
        assert page.locator('.hs-card[data-tool="mcp-firewall-scan"] video').is_hidden()
        # restore for clean screenshot
        page.evaluate("() => window.H3_SHOWCASE.render()")
        assert page.locator('.hs-card[data-tool="mcp-firewall-scan"] .hs-fallback').is_hidden()

        # L3g — tap targets >=44px
        small = page.evaluate("""() => Array.from(document.querySelectorAll('a:not(.hs-skip), button, input.hs-search, .hs-beat'))
          .map(el => { const r = el.getBoundingClientRect();
                       return {t:(el.textContent||el.getAttribute('aria-label')||'').trim().slice(0,28), w:r.width, h:r.height}; })
          .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))""")
        assert small == [], small

        # L3h — zero horizontal overflow, zero console/page errors
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"horizontal overflow {overflow}px at {viewport}"
        # the intentional missing-poster probe logs exactly one ERR_FILE_NOT_FOUND
        unexpected = [e for e in errors if "ERR_FILE_NOT_FOUND" not in e]
        assert unexpected == [], f"console/page errors at {viewport}: {unexpected}"
        assert len(errors) <= 1, errors

        # L3i — full-page screenshot at viewport width
        shot = tmp_path / f"h3-clip-showcase-{viewport[0]}x{viewport[1]}.png"
        page.screenshot(path=str(shot), full_page=True)
        assert shot.exists() and shot.stat().st_size > 8000, shot.stat().st_size
        w, h = _png_dims(shot)
        assert w == viewport[0], (w, viewport[0])
        assert h >= viewport[1], (h, viewport[1])
        browser.close()
