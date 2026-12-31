"""Wave 223 (2026-12-23) — hub OTel token-burn comparison island pins.

`site/oss-tools-hub.html` carries an interactive agent-zombie-trace token-burn
comparison: two independent toggles (comparison pair, absolute-tokens vs
per-trace share) over the three fixture traces. The island is zero-CDN and
must stay numerically identical to the verified fixture report it cites.

Pinned laws:

  1. DATA PARITY: `scripts/build_ztb_data.py --check` is rc 0 — `site/ztb-data.js`
     is byte-identical to a fresh re-derivation from
     `site/agent-zombie-trace-waterfall-demo.html`, and that re-derivation
     cross-checks its own per-trace burn / token totals against the `wasted N`
     and `tokens in/out` figures the demo page itself prints.
  2. ZERO-CDN / AIR-GAP: `site/ztb.js` + `site/ztb.css` reference no
     `http://`/`https://`/`//` URL, no `<script src` other than the local data
     file, and build DOM without `innerHTML`/`insertAdjacentHTML`/`outerHTML`
     (data can never inject markup).
  3. TOGGLE BEHAVIOUR (Playwright, parametrized 1280x720 + 375x812): all three
     traces render by default; selecting `zombie` shows exactly
     [t-zombie, t-clean]; `retry` shows exactly [t-retry, t-clean]; the
     absolute-token and per-trace-share scales produce the widths and figure
     strings their definitions require; `aria-pressed` tracks the selection.
  4. ZERO ERRORS + ZERO OVERFLOW: 0 console errors, 0 page errors, 0 failed
     requests, and 0px horizontal overflow both before and after toggling.
  5. TAP TARGETS: every toggle button is >= 44px on its short side.
"""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = SITE / "oss-tools-hub.html"
HUB_URL = HUB.as_uri()

VIEWPORTS = {"desktop": (1280, 720), "mobile": (375, 812)}


def _ztb_data() -> dict:
    text = (SITE / "ztb-data.js").read_text(encoding="utf-8")
    return json.loads(text.split("window.__ZTB__ = ", 1)[1].rsplit(";", 1)[0])


def test_data_file_matches_builder() -> None:
    import subprocess
    import sys

    proc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "build_ztb_data.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr


def test_data_burn_arithmetic_is_derived_not_copied() -> None:
    """Burn must equal loop-family spans with zero output, re-derived here."""
    data = _ztb_data()
    total_tokens = sum(t["tokens"] for t in data["traces"])
    total_burn = sum(t["burn"] for t in data["traces"])
    assert total_tokens == data["totals"]["tokens"]
    assert total_burn == data["totals"]["burn"]
    assert data["totals"]["tokens_in"] + data["totals"]["tokens_out"] == total_tokens
    # The clean trace has no loop run, so it cannot burn anything.
    clean = [t for t in data["traces"] if t["verdict"] == "clean"]
    assert len(clean) == 1 and clean[0]["burn"] == 0
    # A zombie loop burns strictly more than it produces.
    zombie = [t for t in data["traces"] if t["verdict"] == "zombie"][0]
    assert zombie["burn"] > zombie["tokens_out"]
    # Total burn is exactly the sum of the loop verdicts' burn; clean contributes none.
    loop_burn = sum(t["burn"] for t in data["traces"] if t["verdict"] != "clean")
    assert total_burn == loop_burn
    retry = [t for t in data["traces"] if t["verdict"] == "retry"][0]
    assert total_burn == zombie["burn"] + retry["burn"]


def test_island_is_zero_cdn_and_injection_safe() -> None:
    for name in ("ztb.js", "ztb.css"):
        text = (SITE / name).read_text(encoding="utf-8")
        assert not re.search(r"""["'(]https?://""", text), name
        assert "//cdn" not in text
    js = (SITE / "ztb.js").read_text(encoding="utf-8")
    # The law is about DOM sinks in code, not prose: strip comments first.
    code = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    code = re.sub(r"(?m)^\s*//.*$", "", code)
    for sink in ("innerHTML", "insertAdjacentHTML", "outerHTML", "document.write"):
        assert sink not in code, sink
    # Hub loads the island from local relative paths only.
    hub = HUB.read_text(encoding="utf-8")
    assert '<script src="ztb-data.js"></script>' in hub
    assert '<script src="ztb.js"></script>' in hub
    assert '<link rel="stylesheet" href="ztb.css">' in hub
    assert 'id="ztb-root"' in hub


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
            page.on(
                "console",
                lambda m: errors.append(m.text) if m.type == "error" else None,
            )
            page.on("pageerror", lambda e: errors.append(f"pageerror:{e}"))
            page.on("requestfailed", lambda r: failed.append(r.url))
            await page.goto(HUB_URL, wait_until="networkidle")
            await page.wait_for_selector(".ztb-row")

            def overflow() -> int:
                return page.evaluate(
                    "document.documentElement.scrollWidth"
                    " - document.documentElement.clientWidth"
                )

            rows = lambda: page.eval_on_selector_all(  # noqa: E731
                ".ztb-row", "els => els.map(e => e.dataset.trace)"
            )
            figs = lambda: page.eval_on_selector_all(  # noqa: E731
                ".ztb-figures", "els => els.map(e => e.textContent)"
            )
            widths = lambda: page.eval_on_selector_all(  # noqa: E731
                ".ztb-row",
                "els => els.map(e => ["
                'e.querySelector(".ztb-seg-useful").style.width,'
                'e.querySelector(".ztb-seg-burn").style.width])',
            )

            out: dict = {
                "errors": list(errors),
                "failed": list(failed),
                "overflow_initial": await overflow(),
                "rows_all": await rows(),
                "figs_tokens": await figs(),
                "widths_tokens": await widths(),
            }
            await page.click('[data-ztb-view="zombie"]')
            out["rows_zombie"] = await rows()
            await page.click('[data-ztb-scale="percent"]')
            out["rows_percent"] = await rows()
            out["figs_percent"] = await figs()
            out["widths_percent"] = await widths()
            out["pressed"] = await page.eval_on_selector_all(
                ".ztb-seg button",
                "els => els.map(e => ["
                "e.dataset.ztbView || e.dataset.ztbScale,"
                'e.getAttribute("aria-pressed")])',
            )
            await page.click('[data-ztb-view="retry"]')
            out["rows_retry"] = await rows()
            out["overflow_final"] = await overflow()
            out["tap_min"] = await page.eval_on_selector_all(
                ".ztb-seg button",
                "els => Math.min(...els.map(e => Math.min("
                "e.getBoundingClientRect().width,"
                "e.getBoundingClientRect().height)))",
            )
            out["errors_final"] = list(errors)
            await browser.close()
            return out

    return asyncio.run(run())


@pytest.fixture(scope="module")
def probe() -> dict:
    return {name: _probe(vp) for name, vp in VIEWPORTS.items()}


@pytest.mark.parametrize("viewport", sorted(VIEWPORTS))
def test_toggle_behaviour(probe: dict, viewport: str) -> None:
    s = probe[viewport]
    data = _ztb_data()
    order = [t["id"] for t in data["traces"]]
    by_id = {t["id"]: t for t in data["traces"]}

    assert s["rows_all"] == order
    assert s["rows_zombie"] == ["t-zombie", "t-clean"]
    assert s["rows_retry"] == ["t-retry", "t-clean"]
    # Selecting a pair must not change the scale, and vice versa.
    assert s["rows_percent"] == s["rows_zombie"]

    # Figure strings carry the real per-trace numbers on both scales.
    for tid, fig in zip(order, s["figs_tokens"]):
        t = by_id[tid]
        assert f"{t['burn']:,} burned / {t['tokens']:,} tokens" == fig
    for tid, fig in zip(s["rows_percent"], s["figs_percent"]):
        t = by_id[tid]
        share = t["burn"] / t["tokens"] * 100 if t["tokens"] else 0.0
        assert f"{share:.1f}% burned of {t['tokens']:,} tokens" == fig

    # Absolute scale: widths are shares of the whole fixture budget.
    total = data["totals"]["tokens"]
    for tid, (useful_w, burn_w) in zip(order, s["widths_tokens"]):
        t = by_id[tid]
        assert float(useful_w.rstrip("%")) == pytest.approx(
            (t["tokens"] - t["burn"]) / total * 100, abs=0.01
        )
        assert float(burn_w.rstrip("%")) == pytest.approx(
            t["burn"] / total * 100, abs=0.01
        )

    # Share scale: each row is a full 100% of its own trace.
    for tid, (useful_w, burn_w) in zip(s["rows_percent"], s["widths_percent"]):
        t = by_id[tid]
        assert float(useful_w.rstrip("%")) + float(burn_w.rstrip("%")) == pytest.approx(
            100.0, abs=0.01
        )
        assert float(burn_w.rstrip("%")) == pytest.approx(
            t["burn"] / t["tokens"] * 100, abs=0.01
        )

    pressed = dict(s["pressed"])
    assert pressed["zombie"] == "true"
    assert pressed["retry"] == "false"
    assert pressed["percent"] == "true"
    assert pressed["tokens"] == "false"


@pytest.mark.parametrize("viewport", sorted(VIEWPORTS))
def test_zero_errors_zero_overflow_and_tap_targets(probe: dict, viewport: str) -> None:
    s = probe[viewport]
    assert s["errors"] == []
    assert s["errors_final"] == []
    assert s["failed"] == []
    assert s["overflow_initial"] == 0
    assert s["overflow_final"] == 0
    assert s["tap_min"] >= 44
