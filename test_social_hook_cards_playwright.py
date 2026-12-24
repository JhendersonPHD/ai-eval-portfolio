#!/usr/bin/env python3
"""test_social_hook_cards_playwright.py — wave-235 smoke check: every 12s
social-hook MP4 card renders cleanly with zero console errors.

Surface is DERIVED, never typed: ``site/media/hooks/hooks.json`` is the
manifest of the eight 12s hooks; each hook's render sites are found by
scanning ``site/*.html`` for its MP4 path. A hook with zero render sites is
an orphan and must be listed in ``ORPHAN_HOOKS`` — the pin is exact in both
directions (a new orphan fails; a fixed hook whose row was not pruned fails),
so the ledger doubles as the progress bar for the video-overhaul waves.

"Render cleanly" is asserted with what a headless Chromium can prove
without proprietary codecs (the bundled build reports
``canPlayType('video/mp4; codecs="avc1.42E01E"') == ''``, so in-browser H.264
decode is NOT available and asserting ``readyState >= 1`` would fail for a
browser reason, not a site reason): the card exists in the DOM, its poster
actually decodes (``naturalWidth > 0``), its box is visible, ``video.error``
is null, ``preload="none"`` keeps it off the critical path, and the page
emits no console error / uncaught exception / failed subresource request.
The MP4 bytes themselves are verified out-of-browser (magic, manifest size,
ffprobe codec/geometry/duration) so a corrupt or re-encoded file cannot pass.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HOOKS_JSON = SITE / "media" / "hooks" / "hooks.json"

HOOKS = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
SLUGS = [h["slug"] for h in HOOKS]

# Hooks that exist on disk + in the manifest but render on NO page today.
# Empty as of W242: jepa-occlusion-probe-hook-12s is now embedded on
# site/jepa-occlusion-probe-walkthrough.html + site/oss-tools-hub.html (measured
# via _pages_with_hook), so its stale W235 orphan row is pruned. The pin is
# exact in both directions, so re-introducing an orphan fails again.
ORPHAN_HOOKS: set[str] = set()

_VIDEO_RE = re.compile(r"<video\b[^>]*>.*?</video>", re.S | re.I)


def _pages_with_hook(mp4: str) -> list[Path]:
    return sorted(p for p in SITE.glob("*.html") if mp4 in p.read_text(
        encoding="utf-8", errors="replace"))


def _cards(page: Path) -> dict[str, str]:
    """hook slug -> raw <video> markup, for every media/hooks card."""
    out = {}
    text = page.read_text(encoding="utf-8", errors="replace")
    for block in _VIDEO_RE.findall(text):
        m = re.search(r'src="media/hooks/([^"]+\.mp4)"', block)
        if m:
            out[m.group(1)[:-4]] = block
    return out


CARD_PAGES = {slug: _pages_with_hook(f"{slug}.mp4") for slug in SLUGS}
LIVE_PAGES = sorted({p for ps in CARD_PAGES.values() for p in ps})


# ---------------- manifest + ledger laws (offline, deterministic) ----------

def test_manifest_has_eight_hooks():
    assert len(HOOKS) == 8 and len(set(SLUGS)) == 8


def test_orphan_ledger_is_exact():
    orphans = {s for s, ps in CARD_PAGES.items() if not ps}
    assert orphans == ORPHAN_HOOKS, (
        f"orphans={sorted(orphans)} ledger={sorted(ORPHAN_HOOKS)}")


def test_every_hook_file_matches_manifest_bytes():
    for h in HOOKS:
        mp4 = SITE / "media" / "hooks" / h["mp4"]
        poster = SITE / "media" / "hooks" / h["poster"]
        assert mp4.stat().st_size == h["mp4_bytes"], h["slug"]
        assert poster.stat().st_size == h["poster_bytes"], h["slug"]
        with mp4.open("rb") as fh:
            assert fh.read(12)[4:8] == b"ftyp", h["slug"]


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="no ffprobe")
def test_every_hook_is_h264_720p_12s():
    for h in HOOKS:
        mp4 = SITE / "media" / "hooks" / h["mp4"]
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries",
             "stream=codec_name,pix_fmt,width,height,duration",
             "-of", "json", str(mp4)],
            capture_output=True, text=True, check=True).stdout
        s = json.loads(out)["streams"][0]
        assert s["codec_name"] == "h264" and s["pix_fmt"] == "yuv420p", h
        assert (s["width"], s["height"]) == (1280, 720), h
        assert abs(float(s["duration"]) - 12.0) < 0.1, h
        assert all(h["gates"].values()), h


def test_cards_declare_lazy_contract():
    """Every rendered hook card: preload=none + controls + playsinline."""
    for page in LIVE_PAGES:
        for slug, block in _cards(page).items():
            assert 'preload="none"' in block, (page.name, slug)
            assert "controls" in block and "playsinline" in block, (
                page.name, slug)
            assert "media/hooks/" in block, (page.name, slug)


# ---------------- Playwright smoke (real Chromium, file://) ---------------

@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="no ffprobe")
def test_hook_cards_render_with_zero_console_errors():
    from playwright.sync_api import sync_playwright

    assert LIVE_PAGES, "no page renders a hook card"
    failures = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for page_path in LIVE_PAGES:
            pg = browser.new_page(viewport={"width": 1280, "height": 900})
            errors: list[str] = []
            pg.on("console", lambda m, e=errors: e.append(
                f"console.{m.type}: {m.text}") if m.type == "error" else None)
            pg.on("pageerror", lambda exc, e=errors: e.append(
                f"pageerror: {exc}"))
            # A headless Chromium without H.264 aborts the media fetch after
            # the range request opens (net::ERR_ABORTED on the .mp4 itself).
            # That is this browser's codec ceiling, not a site fault; the
            # bytes are proven separately by ftyp/manifest/ffprobe laws. Any
            # OTHER failed request stays fatal.
            def _on_failed(r, e=errors):
                if ".mp4" in r.url and "ERR_ABORTED" in str(r.failure):
                    return
                e.append(f"requestfailed: {r.url} {r.failure}")
            pg.on("requestfailed", _on_failed)
            pg.goto(page_path.as_uri())
            pg.wait_for_load_state("load")
            pg.wait_for_timeout(400)
            for slug in _cards(page_path):
                # Deferred players (architecture-map #am-player) keep every
                # clip display:none until its node is activated; exercise the
                # page's own trigger instead of asserting on hidden DOM.
                trigger = pg.locator(f'[data-slug="{slug}"]')
                if trigger.count():
                    trigger.first.click(force=True)
                    pg.wait_for_timeout(200)
                state = pg.evaluate(
                    """(slug) => {
                        const v = Array.from(document.querySelectorAll('video'))
                          .find(x => Array.from(x.querySelectorAll('source'))
                            .some(s => s.src.endsWith(slug + '.mp4')));
                        if (!v) return {missing: true};
                        const r = v.getBoundingClientRect();
                        const src = v.querySelector('source');
                        return {missing: false, err: v.error ? v.error.code : null,
                                net: v.networkState, w: r.width, h: r.height,
                                poster: v.poster,
                                preload: v.getAttribute('preload'),
                                src: src ? src.src : null,
                                type: src ? src.type : null};
                    }""", slug)
                poster_ok = pg.evaluate(
                    """(url) => new Promise(res => {
                        const i = new Image();
                        i.onload = () => res(i.naturalWidth);
                        i.onerror = () => res(0);
                        i.src = url;
                    })""", state.get("poster", ""))
                if state["missing"]:
                    failures.append(f"{page_path.name}:{slug} card absent")
                    continue
                if state["err"] is not None:
                    failures.append(f"{page_path.name}:{slug} error "
                                    f"{state['err']}")
                if state["w"] <= 0 or state["h"] <= 0:
                    failures.append(f"{page_path.name}:{slug} zero box")
                if not state["src"] or not state["src"].endswith(
                        f"{slug}.mp4"):
                    failures.append(f"{page_path.name}:{slug} src "
                                    f"{state['src']}")
                if state["type"] != "video/mp4":
                    failures.append(f"{page_path.name}:{slug} type "
                                    f"{state['type']}")
                if state["preload"] != "none":
                    failures.append(f"{page_path.name}:{slug} preload "
                                    f"{state['preload']}")
                if poster_ok <= 0:
                    failures.append(f"{page_path.name}:{slug} poster "
                                    f"failed to decode")
            for err in errors:
                failures.append(f"{page_path.name}: {err}")
            pg.close()
        browser.close()
    assert not failures, "\n".join(failures)
