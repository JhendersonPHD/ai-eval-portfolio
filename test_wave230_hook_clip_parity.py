#!/usr/bin/env python3
"""Wave 230 pins — 12s social-hook clip parity (audit tool + browser law).

The hook clips under site/media/hooks/ live OUTSIDE the VideoObject manifest,
so the W218/W325 manifest suites never covered them. tools/
hook_clip_parity_audit.py closes that gap (registry<->disk<->embed<->JSON-LD
<->sitemap-exclusion); these tests pin its verdict, its determinism, two
laws independently of the tool (sitemap exclusion, head-side VideoObject),
and the desktop+mobile browser contract for all 17 (page, hook) embed
surfaces. W241 re-pinned the census from 6 hooks-on-6-pages to every
surface after architecture-map.html gained its own head-side VideoObjects.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HOOKS_DIR = SITE / "media" / "hooks"
TOOL = REPO / "tools" / "hook_clip_parity_audit.py"
BASE = "https://jonathonhendersonphd.com/media/hooks/"

# (embedding page, hook mp4) — the full H3 census, measured, not assumed.
# A clip appears on several pages by design: its walkthrough, its
# case-study card and the OSS hub are distinct surfaces, so the W230
# site-wide single-embed pin (6 hooks on 6 pages) was wrong once wiring
# crossed pages. Pin every surface instead.
EMBEDS = {
    ("agent-zombie-trace-walkthrough.html", "agent-zombie-trace-hook-12s.mp4"),
    ("architecture-map.html", "agent-zombie-trace-hook-12s.mp4"),
    ("architecture-map.html", "h3-promo-w351-preview-12s.mp4"),
    ("architecture-map.html", "h3-video-eval-hook-12s.mp4"),
    ("architecture-map.html", "mcp-firewall-scan-hook-12s.mp4"),
    ("coordinate-ruler-perceptual-gate.html", "cua-ruler-bench-hook-12s.mp4"),
    ("cua-ruler-bench-walkthrough.html", "cua-ruler-bench-hook-12s.mp4"),
    ("h3-video-eval-walkthrough.html", "h3-video-eval-hook-12s.mp4"),
    ("jepa-occlusion-probe-walkthrough.html", "jepa-occlusion-probe-hook-12s.mp4"),
    ("judge-drift-check-walkthrough.html", "judge-drift-check-hook-12s.mp4"),
    ("judge-drift-kappa-demo.html", "judge-drift-check-hook-12s.mp4"),
    ("kv-slo-simulator.html", "kv-slo-bench-hook-12s.mp4"),
    ("mcp-firewall-scan-walkthrough.html", "mcp-firewall-scan-hook-12s.mp4"),
    ("oss-tools-hub.html", "mcp-firewall-scan-hook-12s.mp4"),
    ("otel-genai-trace-silent-zombie.html", "agent-zombie-trace-hook-12s.mp4"),
    ("rag-attack-matrix.html", "rag-injection-fuzz-hook-12s.mp4"),
    ("rag-injection-fuzz-walkthrough.html", "rag-injection-fuzz-hook-12s.mp4"),
}
# Every rendered hook is now wired, so the rendered-not-yet-wired census is
# empty. h3-promo-w351-preview-12s is sanctioned allowlist media (not a
# hooks.json entry) that architecture-map.html embeds, so it counts as
# embedded while staying out of the 8-entry registry.
RENDERED_ONLY: set[str] = set()


def _run_audit_json() -> dict:
    proc = subprocess.run([sys.executable, str(TOOL), "--json"],
                          capture_output=True, text=True, cwd=REPO)
    assert proc.returncode in (0, 2), proc.stderr
    return json.loads(proc.stdout)


def test_audit_tool_clean():
    payload = _run_audit_json()
    assert payload["findings"] == [], payload["findings"]


def test_audit_counts_match_census():
    payload = _run_audit_json()
    assert payload["hooks"] == 8
    assert payload["embedded"] == 9
    assert payload["embed_sites"] == len(EMBEDS) == 17
    assert set(payload["embed_site_list"]) == {f"{p}::{m}" for p, m in EMBEDS}
    assert set(payload["embedded_slugs"]) == {m for _, m in EMBEDS}
    assert set(payload["rendered_only"]) == RENDERED_ONLY


def test_audit_deterministic():
    a = subprocess.run([sys.executable, str(TOOL), "--json"],
                       capture_output=True, text=True, cwd=REPO).stdout
    b = subprocess.run([sys.executable, str(TOOL), "--json"],
                       capture_output=True, text=True, cwd=REPO).stdout
    assert a == b


def test_registry_contract_direct():
    entries = json.loads((HOOKS_DIR / "hooks.json").read_text(encoding="utf-8"))
    assert len(entries) == 8
    slugs = [e["slug"] for e in entries]
    assert slugs == sorted(slugs)
    for e in entries:
        assert float(e["duration_s"]) == 12.0
        assert (int(e["width"]), int(e["height"])) == (1280, 720)
        mp4 = HOOKS_DIR / e["mp4"]
        webp = HOOKS_DIR / e["poster"]
        assert mp4.exists() and webp.exists()
        assert mp4.stat().st_size == int(e["mp4_bytes"])
        assert webp.stat().st_size == int(e["poster_bytes"])


def test_sitemap_excludes_every_hook_direct():
    sm = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    for e in json.loads((HOOKS_DIR / "hooks.json").read_text(encoding="utf-8")):
        assert e["mp4"] not in sm
        assert e["poster"] not in sm
    assert "media/hooks/" not in sm


@pytest.mark.parametrize("page,mp4", sorted(EMBEDS))
def test_head_side_videoobject_direct(page, mp4):
    text = (SITE / page).read_text(encoding="utf-8")
    head_end = text.find("</head>")
    assert head_end != -1
    hits = 0
    for m in __import__("re").finditer(
            r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", text, 16):
        try:
            node = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        for n in (node.get("@graph", [node]) if isinstance(node, dict) else []):
            if isinstance(n, dict) and n.get("@type") == "VideoObject" \
                    and n.get("contentUrl") == BASE + mp4:
                hits += 1
                assert m.start() < head_end, f"VideoObject outside <head> on {page}"
                assert n.get("duration") == "PT12S"
                assert n.get("thumbnailUrl") == BASE + mp4.replace(".mp4", ".webp")
                # Google's required trio: name, thumbnailUrl, uploadDate.
                # Without name+uploadDate the node is ineligible for video
                # rich results however correct its URLs are.
                assert str(n.get("name", "")).strip(), f"{page}/{mp4}: no name"
                assert str(n.get("uploadDate", "")).strip(), f"{page}/{mp4}: no uploadDate"
    assert hits == 1, f"{mp4}: {hits} VideoObjects on {page}"


# W241 adds the two viewports the overhaul spec names for this audit
# (1280x720 desktop card, 375x812 phone) alongside the existing laptop/mobile
# pair; the overflow law is what caught the four missing hook12.css links.
@pytest.mark.parametrize("viewport",
                         [(1280, 800), (1280, 720), (390, 844), (375, 812)])
def test_playwright_hook_embeds_desktop_mobile(viewport):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        for page_name, mp4 in sorted(EMBEDS):
            page.goto((SITE / page_name).as_uri())
            hook_src = f"media/hooks/{mp4}"
            assert page.locator(f"video source[src='{hook_src}']").count() == 1
            # architecture-map.html is a click-to-play island: its players sit
            # under `#am-player video{display:none}` until the matching hook
            # node in the diagram is activated. Drive the real interaction
            # rather than relaxing the visibility law.
            if page_name == "architecture-map.html":
                page.click(f".am-hook[data-slug='{mp4[:-4]}']")
            box = page.evaluate("""(src) => {
                const vid = document.querySelector(`video source[src='${src}']`).closest('video');
                vid.scrollIntoView();
                const r = vid.getBoundingClientRect();
                return {w: r.width, h: r.height,
                        preload: vid.getAttribute('preload'),
                        poster: vid.getAttribute('poster')};
            }""", hook_src)
            assert box["w"] >= 300 and box["h"] > 0, f"{page_name}: {box}"
            assert box["preload"] == "none"
            assert box["poster"] == hook_src.replace(".mp4", ".webp")
            poster = page.evaluate("""(p) => new Promise(res => {
                const img = new Image();
                img.onload = () => res([img.naturalWidth, img.naturalHeight]);
                img.onerror = () => res(null);
                img.src = p;
            })""", box["poster"])
            assert poster == [1280, 720], f"{page_name}: poster {poster}"
            vo = page.evaluate("""(url) => {
                let mine = 0, head = 0;
                for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
                    try {
                        const d = JSON.parse(s.textContent);
                        for (const n of (d['@graph'] || [d])) {
                            if (n['@type'] === 'VideoObject' && n.contentUrl === url) {
                                mine++;
                                if (s.closest('head')) head++;
                            }
                        }
                    } catch (e) {}
                }
                return [mine, head];
            }""", BASE + mp4)
            assert vo == [1, 1], f"{page_name}: VideoObject count/head {vo}"
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert overflow <= 0, f"{page_name}: overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors: {errors}"
        browser.close()
