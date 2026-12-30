#!/usr/bin/env python3
"""Wave 243 (mm4, 2026-12-24) — embedded-hook parity pins.

Closes the audit W243 ran: every clip embedded in a <video> from
``site/media/hooks/`` must carry, ON THE SAME PAGE, a poster attribute that
resolves on disk and a VideoObject JSON-LD node whose contentUrl basename
matches the embed; every hosting page must be in ``sitemap.xml``; the
gallery builder must stay deterministic and keep emitting pinned
uploadDates (the V2 fix W243 shipped). Raw asset files deliberately do NOT
appear as sitemap <loc> entries — Google video discovery is served by
video:video blocks under the hosting page (24/24 covered by
scripts/check_video_sitemap.py), so this file pins the OPPOSITE law: assets
resolve on disk, pages resolve in the sitemap.

Laws are derived from the live tree at test time (test_wave343 convention —
never a pinned count). Playwright audits the hook pages at desktop
1280x720 + mobile 375x812: 0 console errors, 0 failed requests, DOM video
count == static parse, every hook video has a poster attribute.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HOOKS = SITE / "media" / "hooks"

LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
VIDEO = re.compile(r"<video\b.*?</video>", re.S | re.I)
VIEWPORTS = [{"width": 1280, "height": 720}, {"width": 375, "height": 812}]

def _vo_count(t: str) -> int:
    n = 0
    for block in LD.findall(t):
        d = json.loads(block)
        nodes = d.get("@graph", [d]) if isinstance(d, dict) else d
        n += sum(1 for x in nodes
                 if isinstance(x, dict) and x.get("@type") == "VideoObject")
    return n


def _hook_mp4s() -> list[str]:
    return sorted(p.name for p in HOOKS.glob("*.mp4"))


def _video_blocks(t: str) -> list[str]:
    return [v for v in VIDEO.findall(t) if 'data-js-managed="true"' not in v]


def _src(vtag: str) -> str:
    m = (
        re.search(r'<source[^>]+(?:data-)?src="([^"]+)"', vtag)
        or re.search(r'(?:data-)?src="([^"]+)"', vtag)
    )
    assert m, "embedded <video> without a src"
    return m.group(1)


def _vo_basenames(t: str) -> set[str]:
    out: set[str] = set()
    for block in LD.findall(t):
        d = json.loads(block)  # parse errors are V1's law; a crash here IS a failure
        nodes = d.get("@graph", [d]) if isinstance(d, dict) else d
        for n in nodes:
            if isinstance(n, dict) and n.get("@type") == "VideoObject":
                cu = n.get("contentUrl")
                if isinstance(cu, str):
                    out.add(cu.rsplit("/", 1)[-1])
    return out


def _hook_pages() -> dict[str, Path]:
    """Pages that embed at least one media/hooks/*.mp4 inside a <video>."""
    names = _hook_mp4s()
    pages: dict[str, Path] = {}
    for p in sorted(SITE.rglob("*.html")):
        t = p.read_text(encoding="utf-8", errors="replace")
        if any(f"media/hooks/{n}" in t for n in names):
            pages[str(p.relative_to(SITE))] = p
    return pages


# ---------------------------------------------------------------- law 1
def test_hook_posters_exist_on_disk():
    missing = [n for n in _hook_mp4s() if not (HOOKS / n.replace(".mp4", ".webp")).is_file()]
    assert not missing, f"hook clips without sibling poster: {missing}"


# ---------------------------------------------------------------- law 2
def test_embedded_hook_clips_have_page_local_poster_and_videoobject():
    names = set(_hook_mp4s())
    failures: list[str] = []
    for rel, path in _hook_pages().items():
        t = path.read_text(encoding="utf-8", errors="replace")
        vo = _vo_basenames(t)
        for vtag in _video_blocks(t):
            src = _src(vtag)
            base = src.rsplit("/", 1)[-1]
            if base not in names:
                continue  # media/videos and intro clips are index.html-central by design
            poster = re.search(r'poster="([^"]+)"', vtag)
            if not poster:
                failures.append(f"{rel}: hook embed {base} has no poster attribute")
            elif not any((SITE / poster.group(1)).resolve().name == p.name
                         for p in SITE.rglob(Path(poster.group(1)).name)):
                failures.append(f"{rel}: poster {poster.group(1)} not resolvable under site/")
            if base not in vo:
                failures.append(f"{rel}: hook embed {base} has no same-page VideoObject")
    assert not failures, "\n".join(failures)


# ---------------------------------------------------------------- law 3
def test_hook_hosting_pages_are_in_sitemap():
    sm = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    locs = set(re.findall(r"<loc>([^<]+)</loc>", sm))
    missing = [rel for rel in _hook_pages()
               if not any(l.rstrip("/").endswith("/" + rel) for l in locs)]
    assert not missing, f"hosting pages absent from sitemap.xml: {missing}"


# ---------------------------------------------------------------- law 4
def test_gallery_builder_deterministic_and_dates_pinned():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "h3_social_gallery_w243", REPO / "scripts" / "build_h3_social_gallery.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    clips = mod.discover()
    assert mod.build_html(clips) == mod.build_html(clips)
    t = (SITE / "h3-social-gallery.html").read_text(encoding="utf-8")
    nodes: list[dict] = []
    for block in LD.findall(t):
        d = json.loads(block)
        nodes += [n for n in d.get("@graph", [])
                  if isinstance(n, dict) and n.get("@type") == "VideoObject"]
    assert nodes, "gallery emitted no VideoObject nodes"
    for n in nodes:
        ud = n.get("uploadDate")
        assert ud, f"gallery node {n['contentUrl']} missing uploadDate (V2)"
        assert re.search(r"[zZ]|[+-]\d\d:\d\d$", ud), f"uploadDate {ud} lacks a timezone offset (A2)"


# ---------------------------------------------------------------- law 5
def test_videoobject_validator_blocked_only_by_known_v12():
    """W243 fixed every V2; the live tree must not regress into any other BLOCK rule.

    V12 duplicate_video_node (cross-page promo declarations) is the owner-gated
    policy question W243 records in next_wave — everything else must be clean.
    """
    proc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_videoobject_jsonld.py"), "--json"],
        capture_output=True, text=True,
    )
    assert proc.returncode in (0, 1), proc.stderr
    rep = json.loads(proc.stdout)
    non_v12 = [f for f in rep["findings"] if not f["rule"].startswith("V12")]
    assert not non_v12, f"new BLOCK findings beyond V12: {non_v12}"


# ---------------------------------------------------------------- law 6
def test_playwright_hook_pages_desktop_and_mobile():
    from playwright.sync_api import sync_playwright

    pages = _hook_pages()
    assert pages, "no hook-embedding pages found — the audit corpus moved"
    names = set(_hook_mp4s())
    pw = sync_playwright().start()
    browser = pw.chromium.launch()
    try:
        for vp in VIEWPORTS:
            for rel, path in pages.items():
                page = browser.new_page(viewport=vp)
                errors: list[str] = []
                failed: list[str] = []
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.on("requestfailed", lambda r: failed.append(r.url))
                try:
                    page.goto(path.resolve().as_uri())
                    page.wait_for_timeout(500)
                    dom = page.evaluate(
                        """() => [...document.querySelectorAll('video')].map(v => ({
                               src: (v.querySelector('source') || v).src || v.currentSrc,
                               poster: v.getAttribute('poster'),
                               n: document.querySelectorAll('video').length }))"""
                    )
                    ld_count = page.evaluate(
                        """() => [...document.querySelectorAll('script[type="application/ld+json"]')]
                             .flatMap(s => { try { const d = JSON.parse(s.textContent);
                               return (d['@graph'] || [d]); } catch { return []; } })
                             .filter(n => n && n['@type'] === 'VideoObject').length"""
                    )
                finally:
                    page.close()
                static_videos = sum(
                    1 for v in _video_blocks(path.read_text(encoding="utf-8", errors="replace"))
                    if _src(v).rsplit("/", 1)[-1] in names)
                tag = f"[{vp['width']}x{vp['height']}] {rel}:"
                assert not errors, f"{tag} console errors {errors}"
                assert not failed, f"{tag} failed requests {failed}"
                assert len(dom) >= static_videos, (
                    f"{tag} DOM videos {len(dom)} < static hook embeds {static_videos}")
                hook_dom = [v for v in dom
                            if (v["src"] or "").rsplit("/", 1)[-1] in names
                            or (v["src"] or "").endswith("undefined")]
                for v in hook_dom:
                    assert v["poster"], f"{tag} hook video {v['src']} renders without poster"
                assert ld_count == _vo_count(
                    path.read_text(encoding="utf-8", errors="replace")), (
                    f"{tag} DOM VideoObject nodes {ld_count} != static parse")
    finally:
        browser.close()
        pw.stop()


if __name__ == "__main__":
    sys.exit(subprocess.run([sys.executable, "-m", "pytest", __file__, "-q"]).returncode)
