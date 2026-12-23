"""mm2 wave 90 — hub tap-target floor for NON-button/a interactive controls.

sub4 w260 fixed the button/a chips (15-31px provenance links, jepa session
buttons) via #w260-tap44-css. The residual debt was the judge-drift rubric
matrix: 18 span.jdt-cell[role=button][tabindex=0] cells rendered 102x32 at
1280x800 and 32x46 at 390x844 — invisible to the wave374/w260 laws because
those query only 'button, a'. Custom role=button controls get NO UA minimum:
the author must size them (WCAG 2.5.5, fetched live
w3.org/WAI/WCAG21/Understanding/target-size.html — "Make custom targets at least 44 by 44 pixels").

Fix: #w90-tap44-css, placed after HSL-ISLAND:END like #w260-tap44-css, so
island byte-parity pins (test_judge_drift_rubric_tiebreak_card_pins.py,
test_w260) hold — no markup/JS change, no new resources (zero-CDN law).
On narrow viewports the 9-column x 44px matrix (499px content) can't fit in
390/375: .jdt-heat takes width:max-content and .jdt-wrap becomes the scroll
container, keeping documentElement.scrollWidth - clientWidth <= 0 (the
wave374 overflow law) while every cell stays >= 44x44.
"""
from __future__ import annotations

from pathlib import Path

SITE = Path(__file__).resolve().parent / "site"
HUB = SITE / "oss-tools-hub.html"

VIEWPORTS = ((1280, 800), (390, 844), (375, 812))

# Every interactive CONTROL on the hub, not just button/a. SVG primitives that
# only carry tabindex for arrow-key traversal (role="img" data points, e.g. the
# sibling-owned kvsl scatter circles) are excluded: a 9px scatter dot with a
# 44px CSS box would destroy the chart, and APG chart pattern uses composite
# focus with the point as decoration, not a target. Their tap-target debt is
# logged as a lane defect for the owning sibling.
ALL_INTERACTIVE = (
    "() => Array.from(document.querySelectorAll("
    "'button, a, [role=button], [tabindex=\"0\"], summary'))"
    ".filter(el => el.getClientRects().length && el.getAttribute('role') !== 'img')"
    ".map(el => { const r = el.getBoundingClientRect();"
    " const cn = (typeof el.className === 'object' && el.className"
    " && el.className.baseVal !== undefined) ? el.className.baseVal"
    " : (el.className || '');"
    " return {t: el.tagName.toLowerCase() + '.' + (cn.split(' ')[0] || '-'),"
    " w: Math.round(r.width), h: Math.round(r.height)}; })"
    ".filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"
)


def _hub_source() -> str:
    return HUB.read_text(encoding="utf-8")


def test_w90_block_present_outside_islands():
    """The floor lives after every island marker; island parity stays intact."""
    src = _hub_source()
    assert '<style id="w90-tap44-css">' in src
    assert ".jdt-cell{min-height:44px;min-width:44px}" in src
    assert ".jdt-wrap{overflow-x:auto}" in src
    assert src.index("<!-- JDT-ISLAND:END -->") < src.index('<style id="w90-tap44-css">')
    assert src.index("<!-- HSL-ISLAND:END -->") < src.index('<style id="w90-tap44-css">')
    for marker in ("<!-- JCC-ISLAND:BEGIN -->", "<!-- JDT-ISLAND:BEGIN -->",
                   "<!-- HSL-ISLAND:BEGIN -->", "<!-- RIF-MT-ISLAND:BEGIN -->"):
        assert src.count(marker) == 1, f"island marker drift: {marker}"
        assert src.index(marker) < src.index('<style id="w90-tap44-css">')


def test_w90_no_new_resources_airgap():
    """Zero-CDN law: the block adds only CSS rules, no urls/imports/fetches."""
    src = _hub_source()
    block = src[src.index('<style id="w90-tap44-css">'):src.index(
        "</style>", src.index('<style id="w90-tap44-css">'))]
    for banned in ("url(", "@import", "http://", "https://", "fetch(", "src="):
        assert banned not in block, f"air-gap violation in w90 block: {banned}"


def test_jdt_island_bytes_untouched():
    """Parity: the JDT island region must be byte-identical to the shipped
    builder output — wave 90 must not have reached inside the markers."""
    src = _hub_source()
    seg = src[src.index("<!-- JDT-ISLAND:BEGIN -->"):src.index("<!-- JDT-ISLAND:END -->")]
    assert ".jdt-cell{cursor:pointer;display:block;min-height:32px;min-width:32px}" in seg
    assert "w90-tap44-css" not in seg
    assert ".jdt-heat{border-collapse:collapse;width:100%" in seg


def test_playwright_role_button_floor_all_viewports():
    """Core law: EVERY visible interactive control — including custom
    role=button spans the old button/a selectors missed — is >= 44x44."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for viewport in VIEWPORTS:
            page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
            page.goto(HUB.as_uri())
            page.wait_for_selector("#hub-grid .hub-btn")
            page.wait_for_timeout(200)
            small = page.evaluate(ALL_INTERACTIVE)
            assert small == [], f"role/keyboard targets under 44px at {viewport}: {small}"
            page.close()
        browser.close()


def test_playwright_doc_overflow_held_by_wrap_scroller():
    """At phone widths the widened matrix must scroll INSIDE .jdt-wrap, never
    inflate the document (wave374 overflow law + w86 card law)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for viewport in VIEWPORTS:
            page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
            page.goto(HUB.as_uri())
            page.wait_for_selector("#hub-grid .hub-btn")
            page.wait_for_timeout(200)
            ovf = page.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert ovf <= 0, f"document overflow {ovf}px at {viewport}"
            wrap = page.evaluate("""() => { const w = document.querySelector('.jdt-wrap');
                return {ox: getComputedStyle(w).overflowX, over: w.scrollWidth > w.clientWidth}; }""")
            assert wrap["ox"] == "auto", f"wrap not scrollable at {viewport}: {wrap}"
            if viewport[0] < 500:
                # matrix is wider than the phone: wrap must own the scroll
                assert wrap["over"], f"expected wrap scroller at {viewport}, got {wrap}"
            page.close()
        browser.close()


def test_playwright_cell_selection_behaviour_survives_resize():
    """The floor is CSS-only: clicking a matrix cell must still drive the
    detail readout, and keyboard Enter must still fire the cell."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(HUB.as_uri())
        page.wait_for_selector("#hub-grid .hub-btn")
        cells = page.locator(".jdt-cell")
        n = cells.count()
        assert n >= 18, f"matrix lost cells after the floor: {n}"
        target = cells.nth(3)
        key = target.get_attribute("data-jdt-cell") or ""
        target.click()
        detail = page.locator('[data-jdt="detail"]').inner_text()
        assert detail.strip(), "detail readout empty after click"
        assert key and key in page.content(), "cell data-jdt-cell roundtrip lost"
        # keyboard parity: Enter on a focused cell selects too
        cells.nth(7).press("Enter")
        assert page.locator('[data-jdt="detail"]').inner_text().strip()
        page.close()
        browser.close()


def test_playwright_floor_with_raters_toggled():
    """Drop all raters except one, then all-but-none: the matrix re-renders at
    the 44px floor in every rendered state (dynamic rows included)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(HUB.as_uri())
        page.wait_for_selector("#hub-grid .hub-btn")
        page.locator('[data-jdt-rater="1"]').click()
        page.locator('[data-jdt-rater="2"]').click()
        page.wait_for_timeout(150)
        small = page.evaluate(ALL_INTERACTIVE)
        assert small == [], f"under-44 after rater toggle: {small}"
        rows = page.evaluate("() => document.querySelectorAll('.jdt-heat tbody tr,"
                             " .jdt-heat tr').length")
        assert rows >= 2, "matrix collapsed after toggling raters"
        page.locator('[data-jdt-rater="1"]').click()  # restore
        page.wait_for_timeout(150)
        assert page.evaluate(ALL_INTERACTIVE) == []
        browser.close()
