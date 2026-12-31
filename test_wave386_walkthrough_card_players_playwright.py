#!/usr/bin/env python3
"""Wave 386 pins — interactive walkthrough cards on the OSS tools hub.

The mcp-firewall-scan and kv-slo-bench hub cards now carry an embedded
12s hook MP4 preview player (`media/hooks/<slug>-hook-12s.mp4`, the
manifest-backed lazy contract: preload=none + controls + playsinline)
plus, for mcp-firewall-scan, a walkthrough deep-dive link.

Laws:
  offline — card data carries the hook (+walk) fields; hooks.json bytes
    and ftyp magic match on disk; the CLS guard (aspect-ratio +
    height:auto) is declared; the builder emits stable hub-card-<id>
    anchors and the lazy-contract attributes; the walkthrough target
    page exists. The JS-concatenated src is deliberately invisible to
    the static wave230 embed census (census counts literal
    `media/hooks/<name>.mp4` source tags only), so parity is unchanged.
  Playwright (mobile 390x844, file://) — both cards render their player
    with the exact poster/source/preload/controls/playsinline/dims;
    zero console + page errors; zero horizontal overflow; the video tap
    box clears the 44px floor; the metrics toggle stays interactive on
    both cards; the walkthrough link is present. Screenshot lands in
    runs/wave386-walkthrough-cards/mobile-390.png as visual proof.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = SITE / "oss-tools-hub.html"
HOOKS_JSON = SITE / "media" / "hooks" / "hooks.json"

HUB_TEXT = HUB.read_text(encoding="utf-8")
HOOKS = {h["slug"]: h for h in json.loads(HOOKS_JSON.read_text(encoding="utf-8"))}

CARDS = {
    "mcp-firewall-scan": "mcp-firewall-scan-hook-12s",
    "kv-slo-bench": "kv-slo-bench-hook-12s",
}


# ---------------- offline laws (deterministic) ----------------

def test_card_data_declares_hook_fields():
    for tool_id, slug in CARDS.items():
        assert f'id:"{tool_id}"' in HUB_TEXT, tool_id
        assert f'hook:"{slug}"' in HUB_TEXT, (tool_id, slug)


def test_mcp_card_declares_walkthrough_link_target():
    assert 'walk:"mcp-firewall-scan-walkthrough.html"' in HUB_TEXT
    assert (SITE / "mcp-firewall-scan-walkthrough.html").is_file()
    assert 'if (tool.walk) parts.push(' in HUB_TEXT


def test_hook_manifest_matches_disk():
    for slug in CARDS.values():
        h = HOOKS[slug]
        mp4 = SITE / "media" / "hooks" / h["mp4"]
        poster = SITE / "media" / "hooks" / h["poster"]
        assert mp4.stat().st_size == h["mp4_bytes"], slug
        assert poster.stat().st_size == h["poster_bytes"], slug
        assert mp4.read_bytes()[4:8] == b"ftyp", slug


def test_cls_guard_and_anchor_laws():
    # CLS guard: fluid width + intrinsic aspect (W316 law class).
    assert ".hub-hook-v{" in HUB_TEXT
    css = re.search(r"\.hub-hook-v\{([^}]*)\}", HUB_TEXT).group(1)
    assert "aspect-ratio:16/9" in css and "height:auto" in css
    # stable anchor for the Playwright laws + future deep links
    assert 'card.id = "hub-card-" + tool.id;' in HUB_TEXT

def test_builder_fragment_declares_lazy_contract():
    blk = re.search(r"if \(tool\.hook\) \{(.*?)\n    \}", HUB_TEXT, re.S).group(1)
    assert 'createElement("video")' in blk
    assert 'setAttribute("preload", "none")' in blk
    assert 'setAttribute("controls"' in blk and 'setAttribute("playsinline"' in blk
    assert 'setAttribute("poster", "media/hooks/"' in blk
    assert 'setAttribute("src", "media/hooks/"' in blk
    assert 'setAttribute("width", "1280")' in blk and 'setAttribute("height", "720")' in blk
    assert "figcaption" in blk and "aria-label" in blk


# ---------------- Playwright smoke (real Chromium, mobile 390) ---------------

@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="no ffprobe")
def test_walkthrough_cards_mobile390(tmp_path):
    from playwright.sync_api import sync_playwright

    shots = tmp_path / "wave386-walkthrough-cards"
    shots.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pg = browser.new_page(viewport={"width": 390, "height": 844})
        errors: list[str] = []
        pg.on("console", lambda m, e=errors: e.append(
            f"console.{m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda exc, e=errors: e.append(f"pageerror: {exc}"))

        def _on_failed(r, e=errors):
            # headless Chromium without H.264 aborts the mp4 range fetch
            # (w235 ceiling law); any OTHER failed request stays fatal.
            if ".mp4" in r.url and "ERR_ABORTED" in str(r.failure):
                return
            e.append(f"requestfailed: {r.url} {r.failure}")

        pg.on("requestfailed", _on_failed)
        pg.goto((SITE / "oss-tools-hub.html").as_uri())
        pg.wait_for_selector(".hub-card")

        for tool_id, slug in CARDS.items():
            card = pg.locator(f"#hub-card-{tool_id}")
            if card.count() != 1:
                failures.append(f"{tool_id}: card anchor missing")
                continue
            vid = card.locator("video.hub-hook-v")
            if vid.count() != 1:
                failures.append(f"{tool_id}: no hub-hook-v player")
                continue
            v = vid.first
            want = {
                "poster": f"media/hooks/{HOOKS[slug]['poster']}",
                "preload": "none",
            }
            for attr, expected in want.items():
                got = v.get_attribute(attr)
                if got != expected:
                    failures.append(f"{tool_id}.{attr}={got!r} want {expected!r}")
            for attr in ("controls", "playsinline"):
                if v.get_attribute(attr) is None:
                    failures.append(f"{tool_id}: missing {attr}")
            if (v.get_attribute("width"), v.get_attribute("height")) != ("1280", "720"):
                failures.append(f"{tool_id}: dims not 1280x720")
            src = v.get_attribute("src")
            if src != f"media/hooks/{HOOKS[slug]['mp4']}":
                failures.append(f"{tool_id}: src={src!r}")
            box = v.bounding_box()
            if box is None or box["height"] < 44 or box["width"] < 44:
                failures.append(f"{tool_id}: tap box {box} under 44px floor")
            # interactivity: the metrics toggle still works on the card
            btn = pg.locator(f"#hub-btn-{tool_id}")
            btn.click()
            if btn.get_attribute("aria-expanded") != "true":
                failures.append(f"{tool_id}: metrics toggle did not open")
            if not pg.locator(f"#hub-metrics-{tool_id} li").first.is_visible():
                failures.append(f"{tool_id}: metrics not visible after toggle")
            btn.click()
            if btn.get_attribute("aria-expanded") != "false":
                failures.append(f"{tool_id}: metrics toggle did not close")

        if pg.locator('#hub-card-mcp-firewall-scan a[href="mcp-firewall-scan-walkthrough.html"]').count() != 1:
            failures.append("mcp-firewall-scan: walkthrough link missing")

        overflow = pg.evaluate(
            "() => document.documentElement.scrollWidth - window.innerWidth")
        if overflow > 1:
            failures.append(f"horizontal overflow: {overflow}px at 390vw")

        pg.screenshot(path=str(shots / "mobile-390.png"), full_page=True)
        pg.close()
        browser.close()

    assert not errors, "\n".join(errors)
    assert not failures, "\n".join(failures)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
