"""Wave 324 (2026-12-22) — video-to-deep-dive modal a11y: Escape closing,
focus return, and the 44px mobile tap floor on hidden drawer/dialog surfaces.

Spec: ``PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md`` (Directive B; mobile
gate 375x812; 0 console errors). Wave 144 fix: ``.drawer-close`` rendered
38px wide — the style.css touch-floor blanket (``min-height:46px!important``
below 768px) only forced HEIGHT, and ``check_mobile_390.py`` never tap-checked
controls inside ``hidden`` asides / closed ``<dialog>``s because they are
display:none at load. Both gaps are closed: the checker gained a
hidden-surface audit, and the close buttons now declare a 46x46 square
(site touch-floor convention; WCAG 2.5.5 44x44).

Laws
 1. Static cascade: every interactive control under a hidden modal surface
    (drawer aside / closed ``<dialog>``) declares >= 44px height AND width at
    the 390px viewport; ``check_mobile_390``'s hidden-surface audit checks
    >= 2 controls on ``site/index.html`` and reports zero violations.
 2. Playwright (real Chromium, 375x812): a bento tile opens ``#deep-drawer``
    with focus moved to ``#deep-close``; the close button and the in-drawer
    ``.d-actions .btn`` links render >= 44px tall; Escape closes the drawer
    and restores focus to the trigger tile. ``.vp-chart-btn`` opens
    ``#vp-lightbox`` with focus on ``#vp-lb-close``; Escape closes it and
    restores focus to the opener. The explainer-card ``.ex-cta`` deep-dive
    link renders >= 44x44. Zero console errors throughout.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"

MOBILE_VIEWPORT = {"width": 375, "height": 812}


def _load_check_mobile():
    spec = importlib.util.spec_from_file_location(
        "check_mobile_390_wave324",
        REPO / "scripts" / "check_mobile_390.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses resolve cls.__module__ here
    spec.loader.exec_module(mod)
    return mod


CM = _load_check_mobile()


def _index_report():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    return CM.audit_html(html, "index.html", SITE)


# ------------------------------------------- law 1: hidden modal surfaces ----

def test_hidden_modal_surface_controls_meet_tap_floor():
    rep = _index_report()
    hidden = rep["hidden_surface_tap_targets"]
    # #deep-close, #ask-close, #avatar-live-btn, 6x .ask-sug, #ask-input,
    # #vp-lb-close, #vp-lb-link all live under hidden surfaces.
    assert hidden["checked"] >= 2, hidden
    assert hidden["violations"] == [], hidden
    bad = [v for v in rep["violations"]
           if v["rule"].endswith("_hidden_surface")]
    assert bad == [], bad


def test_hidden_surface_audit_catches_a_sub44_width():
    # RED->GREEN guard: the audit must still FAIL a 38px-wide control, or it
    # would silently degrade into a no-op.
    html = (
        '<html><head><style>'
        '@media (max-width:768px){button{min-height:46px!important}}'
        '</style></head><body>'
        '<aside id="d" hidden><button id="c" style="width:38px">x</button></aside>'
        '</body></html>')
    rep = CM.audit_html(html, "p.html", REPO)
    hid = rep["hidden_surface_tap_targets"]
    assert hid["checked"] == 1, hid
    widths = [v for v in hid["violations"]
              if v["rule"] == "tap_target_width_hidden_surface"]
    assert len(widths) == 1 and "38.0px" in widths[0]["detail"], widths
    # self-hidden / aria-hidden / display:none stay excluded (wave 55 pin)
    assert rep["tap_targets"]["checked"] == 0, rep["tap_targets"]


# --------------------------------------- law 2: live Chromium modal probe ----

def _active_desc(pg):
    return pg.evaluate(
        "() => { const a = document.activeElement;"
        " if (!a || a === document.body) return 'body';"
        " return a.getAttribute('data-bento') || a.getAttribute('data-vp-src')"
        " || a.id || a.tagName; }")


def test_playwright_modal_escape_focus_and_tap_targets():
    from playwright.sync_api import sync_playwright

    url = (SITE / "index.html").as_uri()
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--allow-file-access-from-files"])
        pg = browser.new_page(viewport=MOBILE_VIEWPORT)
        pg.on("console",
              lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.goto(url)
        pg.wait_for_load_state("load")

        # --- deep-dive drawer: open, focus, tap floor, Escape, focus return
        tile = pg.locator(".bento[data-bento]").first
        tile.scroll_into_view_if_needed()
        tile_key = tile.get_attribute("data-bento")
        tile.click()
        pg.wait_for_selector("#deep-drawer:not([hidden])")
        assert pg.evaluate("document.activeElement.id") == "deep-close"
        close_box = pg.evaluate(
            "() => { const r = document.getElementById('deep-close')"
            ".getBoundingClientRect(); return [r.width, r.height]; }")
        assert close_box[0] >= 44 and close_box[1] >= 44, close_box
        action_boxes = pg.evaluate(
            "() => Array.from(document.querySelectorAll"
            "(' #deep-drawer .d-actions .btn'.trim()))"
            ".map(e => { const r = e.getBoundingClientRect();"
            " return [r.width, r.height]; })")
        assert action_boxes, "no .d-actions .btn rendered in drawer"
        assert all(h >= 44 for _, h in action_boxes), action_boxes
        pg.keyboard.press("Escape")
        pg.wait_for_function("document.getElementById('deep-drawer').hidden")
        assert _active_desc(pg) == tile_key, "focus did not return to trigger"

        # --- telemetry lightbox: open, focus, Escape, focus return
        opener = pg.locator(".vp-chart-btn[data-vp-src]").first
        opener.scroll_into_view_if_needed()
        opener_src = opener.get_attribute("data-vp-src")
        opener.click()
        pg.wait_for_selector("#vp-lightbox[open]")
        assert pg.evaluate("document.activeElement.id") == "vp-lb-close"
        pg.keyboard.press("Escape")
        pg.wait_for_function("!document.getElementById('vp-lightbox').open")
        assert _active_desc(pg) == opener_src, "lightbox focus stuck"

        # --- explainer embed-card deep-dive CTA tap floor
        cta_box = pg.evaluate(
            "() => { const r = document.querySelector('.explainer-card .ex-cta')"
            ".getBoundingClientRect(); return [r.width, r.height]; }")
        assert cta_box[0] >= 44 and cta_box[1] >= 44, cta_box

        browser.close()
    assert errors == [], errors