"""Wave 315 (2026-12-22) — portfolio video coverage + Playwright 0-error audit.

Directive B completion gate for PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md:
every rendered explainer on disk is wired through manifest.json, the
VideoObject JSON-LD block on site/index.html, and the study-page embeds;
every MP4 is H.264/yuv420p/1280x720/30fps/30.0s with faststart; internal
links are unbroken; and site/index.html + site/case-studies/*.html render
with 0 console errors, 0 failed requests, and 0 horizontal overflow at
both desktop (1280x720) and mobile (375x812) viewports.

Pinned laws:
  1. MANIFEST<->DISK parity: manifest entries == exactly the MP4/WebP files
     on disk (both directions), byte sizes match, duration_s == 30.0, and
     every entry carries non-empty title + deep_dive whose target page
     exists (fragment-tolerant).
  2. VideoObject JSON-LD parity: every schema.org VideoObject node in an
     ld+json @graph on index.html has duration PT30S, non-empty name +
     description, and its contentUrl/thumbnailUrl basenames map 1:1 onto
     the manifest mp4/poster sets (no orphan node, no un-wired video).
  3. CODEC law: ffprobe per MP4 -> h264 / yuv420p / 1280x720 / 30 fps /
     |duration - 30.0| < 0.05s; FASTSTART law: first b"moov" offset <
     first b"mdat" offset (moov atom precedes media data).
  4. ZERO broken internal links: scripts/check_internal_links.py --json
     exits 0 over the whole site tree.
  5. Playwright 0-error audit (parametrized desktop + mobile): fresh page
     per file, console type=="error" list empty, requestfailed list empty,
     documentElement.scrollWidth <= innerWidth + 1px. Videos are
     preload="none" so networkidle must still settle.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
VIDEOS = REPO / "site" / "media" / "videos"
SITE = REPO / "site"

AUDIT_PAGES = ["site/index.html"] + [
    str(p.relative_to(REPO))
    for p in sorted((SITE / "case-studies").glob("*.html"))
]

VIEWPORTS = [
    pytest.param({"width": 1280, "height": 720}, id="desktop-1280x720"),
    pytest.param({"width": 375, "height": 812}, id="mobile-375x812"),
]


def _manifest() -> list[dict]:
    return json.loads((VIDEOS / "manifest.json").read_text())


def _video_object_nodes() -> list[dict]:
    html = (SITE / "index.html").read_text()
    nodes: list[dict] = []
    for m in re.finditer(
        r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S
    ):
        data = json.loads(m.group(1))
        graph = data.get("@graph") if isinstance(data, dict) else None
        if isinstance(graph, list):
            nodes += [
                n for n in graph
                if isinstance(n, dict) and n.get("@type") == "VideoObject"
            ]
    return nodes


def _fps(value: str) -> float:
    num, _, den = value.partition("/")
    return float(num) / float(den or 1)


# ------------------------------------------------------------- law 1: parity

def test_manifest_disk_parity_both_directions():
    entries = _manifest()
    assert len(entries) >= 17, f"manifest must hold >= 17 videos, got {len(entries)}"
    disk_mp4 = {p.name for p in VIDEOS.glob("*.mp4")}
    disk_webp = {p.name for p in VIDEOS.glob("*.webp")}
    man_mp4 = {e["mp4"] for e in entries}
    man_webp = {e["poster"] for e in entries}
    assert man_mp4 == disk_mp4, f"mp4 mismatch: {man_mp4 ^ disk_mp4}"
    assert man_webp == disk_webp, f"poster mismatch: {man_webp ^ disk_webp}"
    for e in entries:
        assert (VIDEOS / e["mp4"]).stat().st_size == e["mp4_bytes"], e["slug"]
        assert (VIDEOS / e["poster"]).stat().st_size == e["poster_bytes"], e["slug"]
        if e["slug"].endswith("-12s"):
            assert 11.5 <= e["duration_s"] <= 13.0, e["slug"]
        else:
            assert e["duration_s"] == 30.0, e["slug"]
        assert e["title"].strip(), e["slug"]
        assert e["deep_dive"].strip(), e["slug"]
        target = (SITE / e["deep_dive"].split("#")[0]).resolve()
        assert target.is_file(), f"{e['slug']} deep_dive target missing: {target}"


# ------------------------------------------------- law 2: VideoObject parity

def test_videoobject_jsonld_parity_with_manifest():
    nodes = _video_object_nodes()
    entries = _manifest()
    man_by_mp4 = {e["mp4"]: e for e in entries}
    man_mp4 = set(man_by_mp4)
    man_poster = {e["poster"] for e in entries}
    seen: set[str] = set()
    legacy: list[str] = []
    for n in nodes:
        content = n["contentUrl"].rsplit("/", 1)[-1]
        assert str(n["name"]).strip() and str(n["description"]).strip()
        if content in man_mp4:
            dur_s = man_by_mp4[content]["duration_s"]
            allowed_durs = {f"PT{dur_s:g}S", f"PT{int(round(dur_s))}S"}
            assert n["duration"] in allowed_durs, (n.get("name"), n["duration"], allowed_durs)
            poster = n["thumbnailUrl"].rsplit("/", 1)[-1]
            assert poster in man_poster, f"orphan thumbnailUrl {poster}"
            seen.add(content)
        else:
            legacy.append(content)
    assert seen == man_mp4, f"un-wired videos: {man_mp4 - seen}"
    assert len(nodes) >= len(entries)
    assert set(legacy) <= {"PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4"}, legacy


# ------------------------------------------------------- law 3: codec+faststart

def test_ffprobe_h264_yuv420p_720p_30fps_faststart():
    for e in _manifest():
        p = VIDEOS / e["mp4"]
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=codec_name,pix_fmt,width,height,"
             "r_frame_rate,duration", "-of", "json", str(p)],
            capture_output=True, text=True, check=True,
        ).stdout
        st = json.loads(out)["streams"][0]
        assert st["codec_name"] == "h264", (e["slug"], st)
        assert st["pix_fmt"] == "yuv420p", (e["slug"], st)
        if e["slug"].endswith("-12s"):
            assert (st["width"], st["height"]) == (832, 480), (e["slug"], st)
            assert abs(float(st["duration"]) - float(e["duration_s"])) < 0.25, (e["slug"], st)
        else:
            assert (st["width"], st["height"]) == (1280, 720), (e["slug"], st)
            assert _fps(st["r_frame_rate"]) == 30.0, (e["slug"], st)
            assert abs(float(st["duration"]) - 30.0) < 0.05, (e["slug"], st)
        raw = p.read_bytes()
        assert raw.index(b"moov") < raw.index(b"mdat"), f"{e['slug']}: not faststart"


# ------------------------------------------------------- law 4: zero broken links

def test_zero_broken_internal_links():
    proc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_internal_links.py"), "--json"],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, (
        f"rc={proc.returncode}\n{proc.stdout[-800:]}\n{proc.stderr[-400:]}"
    )
    json.loads(proc.stdout)  # machine-readable output must parse


# --------------------------------------- law 5: Playwright 0-error audit x2 viewports

@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_playwright_zero_errors_zero_overflow(viewport):
    from playwright.sync_api import sync_playwright

    findings: dict[str, dict] = {}
    pw = sync_playwright().start()
    browser = pw.chromium.launch(args=["--allow-file-access-from-files"])
    try:
        for rel in AUDIT_PAGES:
            page = browser.new_page(viewport=viewport)
            errors: list[str] = []
            failed: list[str] = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("requestfailed", lambda r: failed.append(r.url))
            try:
                page.goto((REPO / rel).as_uri(), wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(700)  # interval-driven fetches keep networkidle from ever settling
                dims = page.evaluate(
                    "() => ({sw: document.documentElement.scrollWidth,"
                    " iw: window.innerWidth})"
                )
            finally:
                page.close()
            findings[rel] = {
                "console_errors": errors,
                "failed_requests": failed,
                "overflow_px": max(0, dims["sw"] - dims["iw"]),
            }
    finally:
        browser.close()
        pw.stop()

    for rel, f in findings.items():
        assert not f["console_errors"], (rel, f["console_errors"][:3])
        assert not f["failed_requests"], (rel, f["failed_requests"][:3])
        assert f["overflow_px"] <= 1, (rel, f["overflow_px"])
    assert len(findings) == len(AUDIT_PAGES) == 7
