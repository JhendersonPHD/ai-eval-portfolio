"""Wave 218 (2026-12-23) — DOM-level VideoObject JSON-LD parity + embed wiring.

Companion to tools/videoobject_manifest_parity.py (which audits the files on
disk). This test re-derives the same laws from the RENDERED DOM:

  1. index.html DOM ld+json: exactly one schema.org VideoObject per
     manifest.json entry, with contentUrl / thumbnailUrl / duration /
     uploadDate equal to the manifest-derived values (uploadDate = git
     add-date of the mp4).
  2. safety-eval-pipeline.html (site root) DOM: the <video> embed resolves
     to a manifest slug and its poster WebP exists on disk (offline media).
  3. index.html renders with 0 console errors (regression guard for the
     new ld+json block).

Stdlib + playwright.sync_api only; page.goto uses file:// URIs (no server).
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
VIDEOS = SITE / "media" / "videos"
BASE = "https://jonathonhendersonphd.com/media/videos/"

DOM_LD_JSON = """() => Array.from(
    document.querySelectorAll('script[type="application/ld+json"]'),
    s => s.textContent)"""


def _manifest() -> list[dict]:
    return json.loads((VIDEOS / "manifest.json").read_text())


def _iso_duration(duration_s: float) -> str:
    return f"PT{int(duration_s)}S" if float(duration_s).is_integer() else f"PT{duration_s}S"


def _git_add_date(mp4: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(REPO), "log", "--diff-filter=A", "--format=%ad",
         "--date=short", "--", f"site/media/videos/{mp4}"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return out.splitlines()[-1]


def _dom_video_objects(page) -> list[dict]:
    nodes: list[dict] = []
    for raw in page.evaluate(DOM_LD_JSON):
        data = json.loads(raw)
        graph = data.get("@graph") if isinstance(data, dict) else data
        if isinstance(graph, dict):
            graph = [graph]
        nodes += [n for n in graph or []
                  if isinstance(n, dict) and n.get("@type") == "VideoObject"]
    return nodes


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    b = pw.chromium.launch(args=["--allow-file-access-from-files"])
    yield b
    b.close()
    pw.stop()


def test_dom_videoobject_matches_manifest_1to1(browser):
    page = browser.new_page()
    page.goto((SITE / "index.html").as_uri())
    try:
        vos = _dom_video_objects(page)
    finally:
        page.close()

    by_slug: dict[str, list[dict]] = {}
    for node in vos:
        cu = node.get("contentUrl", "")
        slug = cu.rsplit("/", 1)[-1]
        by_slug.setdefault(slug[:-4] if slug.endswith(".mp4") else slug, []).append(node)

    for entry in _manifest():
        slug = entry["slug"]
        nodes = by_slug.get(slug, [])
        assert len(nodes) == 1, f"{slug}: expected 1 VideoObject in DOM, got {len(nodes)}"
        node = nodes[0]
        assert node["contentUrl"] == BASE + entry["mp4"]
        assert node["thumbnailUrl"] == BASE + entry["poster"]
        assert node["duration"] == _iso_duration(entry["duration_s"])
        assert node["uploadDate"] == _git_add_date(entry["mp4"])
        assert node.get("name") and node.get("description")


def test_study_page_embed_resolves_to_manifest_slug(browser):
    page = browser.new_page()
    page.goto((SITE / "safety-eval-pipeline.html").as_uri())
    try:
        srcs = page.evaluate(
            """() => Array.from(document.querySelectorAll("video source, video"),
                    el => el.getAttribute("src") || el.currentSrc || "")"""
        )
    finally:
        page.close()
    mp4s = [s.rsplit("/", 1)[-1] for s in srcs if s.endswith(".mp4")]
    assert "safety-eval-pipeline-30s.mp4" in mp4s, f"embed missing: {mp4s}"
    poster = VIDEOS / "safety-eval-pipeline-30s.webp"
    assert poster.exists() and poster.stat().st_size > 0


def test_index_renders_with_zero_console_errors(browser):
    page = browser.new_page()
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto((SITE / "index.html").as_uri())
    page.wait_for_timeout(500)
    page.close()
    assert errors == [], f"console errors: {errors}"