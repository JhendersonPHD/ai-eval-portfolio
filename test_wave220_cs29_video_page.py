"""Wave 220 (2026-12-23) — CS 29 jepa-vs-llm-eval-translation-matrix 30s explainer.

DOM-level pins for the last unvideoed flagship-study slug (manifest gap
closed 2026-12-23): the study-page embed loads real video metadata at
1280x720 / 30.0s with zero console errors, desktop + mobile 390 show no
horizontal overflow, the generated video-chapters.js carries the slug, and
sitemap.xml + index.html JSON-LD both advertise the new video.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
VIDEOS = SITE / "media" / "videos"
SLUG = "jepa-vs-llm-eval-translation-matrix-30s"
PAGE = SITE / "jepa-vs-llm-eval-translation-matrix.html"


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    b = pw.chromium.launch()
    yield b
    b.close()
    pw.stop()


def _goto(page):
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(PAGE.as_uri())
    return errors


def _ffprobe_meta(mp4: Path) -> dict:
    import subprocess

    out = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=codec_name,width,height,nb_frames",
            "-show_entries", "format=duration",
            "-of", "json", str(mp4),
        ],
        capture_output=True, text=True, check=True,
    ).stdout
    d = json.loads(out)
    return {
        "codec": d["streams"][0]["codec_name"],
        "w": int(d["streams"][0]["width"]),
        "h": int(d["streams"][0]["height"]),
        "frames": int(d["streams"][0]["nb_frames"]),
        "dur": float(d["format"]["duration"]),
    }


def test_cs29_embed_loads_real_metadata(browser):
    b = browser.new_page()
    errors = _goto(b)
    assert b.locator(f'video source[src*="{SLUG}.mp4"]').count() == 1
    assert b.locator(f'video[poster*="{SLUG}.webp"]').count() == 1
    assert (VIDEOS / f"{SLUG}.webp").stat().st_size > 0
    meta = _ffprobe_meta(VIDEOS / f"{SLUG}.mp4")
    assert meta["codec"] == "h264", meta
    assert meta["w"] == 1280 and meta["h"] == 720, meta
    assert meta["frames"] == 900 and abs(meta["dur"] - 30.0) < 0.05, meta
    assert errors == [], f"console errors: {errors}"
    b.close()

def test_desktop_no_horizontal_overflow(browser):
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    over = page.evaluate(
        "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    assert over <= 1, over
    page.close()


def test_mobile_390_no_horizontal_overflow(browser):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    _goto(page)
    over = page.evaluate(
        "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    assert over <= 1, over
    page.close()


def test_generated_chapters_carry_slug():
    js = (SITE / "video-chapters.js").read_text()
    assert SLUG in js


def test_sitemap_and_index_advertise_video():
    sm = (SITE / "sitemap.xml").read_text()
    block = sm.split("jepa-vs-llm-eval-translation-matrix.html</loc>", 1)[1].split(
        "</url>", 1
    )[0]
    assert f"{SLUG}.mp4" in block and "<video:duration>30</video:duration>" in block
    idx = (SITE / "index.html").read_text()
    assert f'"contentUrl":"https://jonathonhendersonphd.com/media/videos/{SLUG}.mp4"' in idx
    man = json.loads((VIDEOS / "manifest.json").read_text())
    assert [e["slug"] for e in man].count(SLUG) == 1
    assert (VIDEOS / f"{SLUG}.mp4").stat().st_size <= 1_200_000