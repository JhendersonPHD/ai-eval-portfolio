"""Wave 219 (2026-12-23) — OSS comparison-matrix widget: DOM pins, both viewports.

The #oss-compare section on site/index.html is a zero-CDN interactive
comparison matrix over five shipped OSS eval tools (mcp-firewall-scan,
cua-ruler-bench, judge-drift-check, jepa-occlusion-probe, h3-video-eval)
with two pill rows (capability, launch verdict) that combine with AND.

Pinned laws:
  1. Default state: all 5 rows visible, count reads "Showing 5 of 5 tools".
  2. Capability pill: Security -> exactly the mcp-firewall-scan row;
     aria-pressed moves within its own group only (verdict group untouched).
  3. Verdict pill (with capability reset): blocked_hygiene -> exactly
     jepa-occlusion-probe + h3-video-eval.
  4. AND combination: video + launch_ready -> 0 rows, count "Showing 0 of 5".
  5. Reset to All capabilities / Any verdict -> 5 rows again.
  6. Zero console errors and no page-level horizontal overflow at
     desktop 1280x720 AND mobile 375x812 (the table scrolls inside
     .oc-wrap, not the page).
"""
from __future__ import annotations

from pathlib import Path

import pytest
sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

REPO = Path(__file__).resolve().parent
INDEX = REPO / "site" / "index.html"

VIEWPORTS = [
    pytest.param({"width": 1280, "height": 720}, id="desktop-1280x720"),
    pytest.param({"width": 375, "height": 812}, id="mobile-375x812"),
]


def _visible_rows(page) -> list[str]:
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('#oss-compare #oc-body tr'))
                .filter(r => !r.hidden)
                .map(r => r.querySelector('th').childNodes[0].textContent.trim())"""
    )


def _count_text(page) -> str:
    return page.inner_text("#oc-count")


def _pressed(page) -> list[str]:
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('#oss-compare .oc-pill'))
                .filter(p => p.getAttribute('aria-pressed') === 'true')
                .map(p => p.getAttribute('data-group') + ':' + p.getAttribute('data-value'))"""
    )


def _click(page, group: str, value: str) -> None:
    page.click(f'#oss-compare .oc-pill[data-group="{group}"][data-value="{value}"]')


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_matrix_filter_pills_and_zero_error_render(viewport):
    pw = sync_playwright().start()
    browser = pw.chromium.launch(args=["--allow-file-access-from-files"])
    errors: list[str] = []
    try:
        page = browser.new_page(viewport=viewport)
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(INDEX.as_uri())
        page.wait_for_timeout(400)

        # law 1: default state
        assert _visible_rows(page) == [
            "mcp-firewall-scan", "cua-ruler-bench", "judge-drift-check",
            "jepa-occlusion-probe", "h3-video-eval",
        ]
        assert _count_text(page) == "Showing 5 of 5 tools"

        # law 2: capability filter + aria-pressed locality
        _click(page, "cat", "security")
        assert _visible_rows(page) == ["mcp-firewall-scan"]
        assert _count_text(page) == "Showing 1 of 5 tools"
        assert sorted(_pressed(page)) == ["cat:security", "verdict:all"]

        # law 3: verdict filter with capability reset (all 5 tools are launch_ready)
        _click(page, "cat", "all")
        _click(page, "verdict", "blocked_hygiene")
        assert _visible_rows(page) == []
        assert _count_text(page) == "Showing 0 of 5 tools"

        # law 4: AND combination — video+launch_ready keeps h3; adding
        # blocked_hygiene empties the set.
        _click(page, "cat", "video")
        _click(page, "verdict", "launch_ready")
        assert _visible_rows(page) == ["h3-video-eval"]
        assert _count_text(page) == "Showing 1 of 5 tools"
        _click(page, "verdict", "blocked_hygiene")
        assert _visible_rows(page) == []
        assert _count_text(page) == "Showing 0 of 5 tools"

        # law 5: reset
        _click(page, "cat", "all")
        _click(page, "verdict", "all")
        assert len(_visible_rows(page)) == 5

        # law 6: zero console errors + no page overflow
        dims = page.evaluate(
            "() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})"
        )
        page.close()
        assert errors == [], f"console errors: {errors}"
        assert dims["sw"] <= dims["iw"] + 1, f"horizontal overflow: {dims}"
    finally:
        browser.close()
        pw.stop()