"""Wave 224 (2026-12-23) — h3-video-eval threshold explorer card pins.

`site/oss-tools-hub.html` carries an interactive threshold explorer for the
h3-video-eval detectors: `sigma` (flicker + mouth-seam outlier cut),
`freeze_eps` (frame-freeze run test) and `max_lag` (lip-sync search window).
Every verdict on the card is recomputed in the page from the real
`analyze()` per-frame series, so the card cannot drift from the package.

Pinned laws:

  1. DATA PARITY: `scripts/build_h3t_data.py --check` is rc 0 — `site/h3t-data.js`
     is byte-identical to a fresh re-derivation, and that re-derivation
     asserts (fail-closed, rc 2) that the client mirrors reproduce the
     package's own flicker / seam / freeze / lag verdicts at the defaults.
  2. ZERO-CDN / AIR-GAP: `site/h3t.js` + `site/h3t.css` reference no
     `http://`/`https://`/`//` URL and build DOM without `innerHTML` /
     `insertAdjacentHTML` / `outerHTML` / `document.write` (comments stripped
     before the scan, so the header may name the banned sinks).
  3. THRESHOLD BEHAVIOUR (Playwright, parametrized 1280x720 + 375x812): at
     package defaults every detector reports `same`; raising sigma to 6
     removes the flicker-burst clip's flicker spikes; raising freeze_eps to
     0.1 freezes the whole clip as one run; max_lag 0 forces lag 0 and marks
     lip_sync_lag as differing; clip buttons track `aria-pressed`; Reset
     restores the defaults exactly.
  4. ZERO ERRORS + ZERO OVERFLOW: 0 console errors, 0 page errors, 0 failed
     requests, 0px horizontal overflow before and after every interaction.
  5. TAP TARGETS: every clip button, reset button and slider is >= 44px on
     its short side.
"""
from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = SITE / "oss-tools-hub.html"
HUB_URL = HUB.as_uri()
BUILDER = REPO / "scripts" / "build_h3t_data.py"
DATA = SITE / "h3t-data.js"
ISLAND = SITE / "h3t.js"
CSS = SITE / "h3t.css"

VIEWPORTS = {"desktop": (1280, 720), "mobile": (375, 812)}


def _data() -> dict:
    text = DATA.read_text(encoding="utf-8")
    return json.loads(
        text.split("window.__H3T__ = ", 1)[1].rsplit(";", 1)[0]
    )


def _strip_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", src)


# --------------------------------------------------------------------------
# 1. data parity
# --------------------------------------------------------------------------
def test_data_file_matches_builder() -> None:
    proc = subprocess.run(
        [sys.executable, str(BUILDER), "--check"],
        cwd=REPO, capture_output=True, text=True, timeout=180,
    )
    assert proc.returncode == 0, proc.stderr


def test_data_carries_series_and_package_defaults() -> None:
    d = _data()
    assert d["schema"] == "l3-portfolio/h3-threshold-explorer/1"
    assert d["defaults"] == {"sigma": 3.0, "freeze_eps": 0.0, "max_lag": 12}
    ids = [c["id"] for c in d["clips"]]
    assert ids == ["canonical-demo", "lag-zero", "freeze-stall",
                   "flicker-burst", "seam-jump"]
    for c in d["clips"]:
        assert c["n_frames"] == 24 and c["fps"] == 8.0
        for key in ("energy", "motion", "diffs", "mouth"):
            assert len(c[key]) == c["n_frames"], (c["id"], key)
        assert c["diffs"][0] == 0.0 and c["mouth"][0] == 0.0
        pkg = c["package_defaults"]
        assert set(pkg) == {"flicker", "seam", "freeze", "lag_frames",
                            "lag_seconds", "score"}
    by = {c["id"]: c for c in d["clips"]}
    # The clip that actually exercises the thresholds.
    assert by["flicker-burst"]["package_defaults"]["flicker"] == [18, 19]
    assert by["seam-jump"]["package_defaults"]["seam"] == [20, 21]
    assert by["flicker-burst"]["package_defaults"]["lag_frames"] == 8


# --------------------------------------------------------------------------
# 2. zero-CDN / injection safety
# --------------------------------------------------------------------------
def test_island_is_zero_cdn_and_injection_safe() -> None:
    js = _strip_comments(ISLAND.read_text(encoding="utf-8"))
    css = _strip_comments(CSS.read_text(encoding="utf-8"))
    for src, name in ((js, "h3t.js"), (css, "h3t.css")):
        assert not re.search(r"https?://|src\s*=\s*[\"']//", src), name
        assert "http://" not in src and "https://" not in src, name
    for sink in ("innerHTML", "insertAdjacentHTML", "outerHTML",
                 "document.write", "eval(", "new Function"):
        assert sink not in js, f"DOM sink {sink} in h3t.js"
    assert "createElement" in js and "textContent" in js
    # CSS consumes theme tokens only — no literal colours.
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", css)
    assert "var(--" in css


def test_hub_wires_the_island() -> None:
    hub = HUB.read_text(encoding="utf-8")
    assert 'href="h3t.css"' in hub
    assert '<script src="h3t-data.js"></script>' in hub
    assert '<script src="h3t.js"></script>' in hub
    assert 'id="h3t-root"' in hub
    assert hub.index('id="h3t-root"') > hub.index('id="hglt-root"')


# --------------------------------------------------------------------------
# 3-5. browser behaviour
# --------------------------------------------------------------------------
def _probe(viewport: tuple[int, int]) -> dict:
    async def run() -> dict:
        from playwright.async_api import async_playwright

        errors: list[str] = []
        failed: list[str] = []
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page(
                viewport={"width": viewport[0], "height": viewport[1]}
            )
            page.on("console",
                    lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror:{e}"))
            page.on("requestfailed", lambda r: failed.append(r.url))
            await page.goto(HUB_URL, wait_until="networkidle")
            await page.wait_for_selector(".h3t-table tbody tr")

            async def overflow() -> int:
                return await page.evaluate(
                    "document.documentElement.scrollWidth"
                    " - document.documentElement.clientWidth")

            async def rows() -> list[list[str]]:
                return await page.eval_on_selector_all(
                    ".h3t-table tbody tr",
                    "els => els.map(r => Array.from(r.children)"
                    ".map(c => c.textContent))")

            async def stats() -> list[str]:
                return await page.eval_on_selector_all(
                    ".h3t-stats li", "els => els.map(e => e.textContent)")

            async def set_range(idx: int, value: str) -> None:
                await page.eval_on_selector_all(
                    ".h3t-slider input[type=range]",
                    "(els, a) => { const el = els[a[0]]; el.value = a[1];"
                    " el.dispatchEvent(new Event('input', {bubbles:true})); }",
                    [idx, value])

            async def pressed() -> list[str]:
                return await page.eval_on_selector_all(
                    ".h3t-seg button",
                    "els => els.map(e => e.getAttribute('aria-pressed'))")

            out: dict = {
                "errors": list(errors),
                "failed": list(failed),
                "overflow_initial": await overflow(),
                "clip_ids": await page.eval_on_selector_all(
                    ".h3t-seg button", "els => els.map(e => e.textContent)"),
                "pressed_initial": await pressed(),
                "rows_default": await rows(),
                "stats_default": await stats(),
                "frames_default": await page.locator(".h3t-strip li").count(),
            }

            # flicker-burst: sigma 6 removes both spikes.
            await page.click(".h3t-seg button:nth-child(4)")
            out["pressed_flicker"] = await pressed()
            out["stats_flicker_default"] = await stats()
            out["rows_flicker_default"] = await rows()
            await set_range(0, "6")
            out["rows_flicker_sigma6"] = await rows()
            out["stats_flicker_sigma6"] = await stats()
            out["flicker_marks_sigma6"] = await page.locator(
                ".h3t-strip li.h3t-f-flicker").count()

            # freeze_eps 0.1 freezes the whole clip as one run.
            await set_range(1, "0.1")
            out["rows_flicker_eps"] = await rows()
            out["freeze_marks_eps"] = await page.locator(
                ".h3t-strip li.h3t-f-freeze").count()

            # max_lag 0 forces lag 0.
            await set_range(2, "0")
            out["rows_flicker_lag0"] = await rows()

            # Reset restores package defaults exactly.
            await page.click(".h3t-reset")
            out["rows_after_reset"] = await rows()
            out["stats_after_reset"] = await stats()
            out["overflow_final"] = await overflow()
            out["tap_min"] = await page.eval_on_selector_all(
                ".h3t-seg button, .h3t-reset, .h3t-slider input[type=range]",
                "els => Math.min(...els.map(e => Math.min("
                "e.getBoundingClientRect().width,"
                "e.getBoundingClientRect().height)))")
            out["errors_final"] = list(errors)
            await browser.close()
            return out

    return asyncio.run(run())


@pytest.fixture(scope="module")
def probe() -> dict:
    return {name: _probe(vp) for name, vp in VIEWPORTS.items()}


@pytest.mark.parametrize("viewport", sorted(VIEWPORTS))
def test_threshold_behaviour(probe: dict, viewport: str) -> None:
    s = probe[viewport]
    assert s["clip_ids"] == ["canonical-demo", "lag-zero", "freeze-stall",
                             "flicker-burst", "seam-jump"]
    assert s["pressed_initial"] == ["true", "false", "false", "false", "false"]
    assert s["pressed_flicker"] == ["false", "false", "false", "true", "false"]
    assert s["frames_default"] == 24

    # At package defaults every detector agrees with the package.
    for row in s["rows_default"]:
        assert row[3] == "same", row
    assert s["rows_default"][0][1] == "none"          # canonical flicker
    assert s["rows_default"][3][1] == "2 f @ 0.6100"  # canonical lag

    # flicker-burst at defaults: spikes 18,19 and lag 8.
    assert s["rows_flicker_default"][0][1] == "18, 19"
    assert s["rows_flicker_default"][0][3] == "same"
    assert s["rows_flicker_default"][3][1].startswith("8 f @")

    # sigma 6 removes the spikes -> detector differs from the default.
    assert s["rows_flicker_sigma6"][0][1] == "none"
    assert s["rows_flicker_sigma6"][0][3] == "DIFFERS"
    assert s["flicker_marks_sigma6"] == 0
    assert "flicker 0" in " | ".join(s["stats_flicker_sigma6"])

    # freeze_eps 0.1 -> every frame under the cut freezes; the inverted
    # flicker frame's whole-frame change (~0.667) stays above it, so the clip
    # is two runs split at frame 18, not one.
    assert s["rows_flicker_eps"][2][1] == "0-17, 19-23"
    assert s["rows_flicker_eps"][2][3] == "DIFFERS"
    assert s["freeze_marks_eps"] == 23

    # max_lag 0 -> lag 0, flagged as differing.
    assert s["rows_flicker_lag0"][3][1].startswith("0 f @")
    assert s["rows_flicker_lag0"][3][3] == "DIFFERS"

    # Reset is exact.
    assert s["rows_after_reset"] == s["rows_flicker_default"]
    assert s["stats_after_reset"] == s["stats_flicker_default"]


@pytest.mark.parametrize("viewport", sorted(VIEWPORTS))
def test_zero_errors_zero_overflow_and_tap_targets(probe: dict,
                                                   viewport: str) -> None:
    s = probe[viewport]
    assert s["errors"] == [], s["errors"]
    assert s["errors_final"] == [], s["errors_final"]
    assert s["failed"] == [], s["failed"]
    assert s["overflow_initial"] <= 0, s["overflow_initial"]
    assert s["overflow_final"] <= 0, s["overflow_final"]
    assert s["tap_min"] >= 44, f"tap target {s['tap_min']}px at {viewport}"
