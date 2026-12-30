#!/usr/bin/env python3
"""test_wave335_modal_focus_trap_pins.py — W335 keyboard Tab cycling and focus
restoration inside the Deep Dive modal, verified on desktop AND mobile
(Wave 155, 2026-12-22).

W324 (`test_wave324_modal_a11y_playwright.py`) already pinned that opening the
drawer moves focus to `#deep-close` and that Escape returns focus to the
trigger. It did **not** pin what happens between those two moments, which is
where the defect lived.

**The defect.** `#deep-drawer` and `#ask-drawer` are
`<aside role="dialog" aria-modal="true">` elements, *not* native `<dialog>`.
They therefore get no UA focus trap from `showModal()`. Measured on the shipped
tree before this wave: pressing Tab nine times inside the open deep-dive drawer
escaped it **six times** — to skip-link, brand, theme-toggle, ask-trigger,
nav-burger — while the element still announced itself `aria-modal="true"`. The
ARIA contract and the keyboard reality disagreed, so a screen-reader user was
told the background was inert while the keyboard walked straight through it.
The ask drawer leaked identically (6 of 8).

`#vp-lightbox` is the control: a real `<dialog>` opened with `showModal()`,
measuring **0 of 8** escapes. It is the reference behaviour the two `<aside>`
drawers now match, hand-rolled, because converting them to `<dialog>` would
change the scrim and stacking context.

**RED→GREEN guard.** `test_removing_the_trap_reopens_the_leak` rebuilds the page
in a `tmp_path` with the two `trapFocus(...)` calls stripped and asserts it
escapes again. Without it, a future refactor that silently deleted the trap
would leave a vacuously-passing suite: the measured laws below would still hold
against whatever CSS/ARIA happened to be left.

Both directions are pinned. A forward-only trap is still escapable — Shift+Tab
off the first focusable walked out of the drawer on the shipped tree.

**The standard being met**, checked rather than recalled — WAI-ARIA APG 1.2,
Modal (Dialog) Pattern: "Like non-modal dialogs, modal dialogs contain their
tab sequence. That is, `Tab` and `Shift` + `Tab` do not move focus outside the
dialog"
<https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal>. The shipped tree met
none of the four requirements the APG lists for a modal dialog — move focus in
on open, keep Tab/Shift+Tab inside, close on Escape, return focus to the opener.
Two of those four (focus-in, Escape) W324 already pinned; the other two are what
this wave adds.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
INDEX = SITE / "index.html"
LANDING = SITE / "landing.js"

VIEWPORTS = (("desktop", {"width": 1280, "height": 720}),
             ("mobile", {"width": 375, "height": 812}))
TAPS = 14  # well past the 3 (deep) and 9 (ask) focusables, so the cycle wraps.

DRAWERS = (
    ("deep-drawer", ".bento[data-bento]", "#deep-drawer"),
    ("ask-drawer", "#ask-trigger", "#ask-drawer"),
)

BANNED = ("glassthorn", "uncensored", "nsfw", "porn", "adult", "hentai",
          "onlyfans", "patreon", "lingerie", "nude")

# Reports where the active element sits: 'IN'/'OUT' plus a stable identity.
_DESC = """(sel) => {
  const a = document.activeElement;
  if (!a || a === document.body) return 'body';
  const d = document.querySelector(sel);
  const id = a.getAttribute('data-bento') || a.id
             || (a.className || '').split(' ')[0] || a.tagName;
  return (d && d.contains(a) ? 'IN ' : 'OUT ') + id;
}"""


def _escapes(pg, sel: str, times: int = TAPS, shift: bool = False) -> list[str]:
    out = []
    for _ in range(times):
        pg.keyboard.press("Shift+Tab" if shift else "Tab")
        out.append(pg.evaluate(_DESC, sel))
    return out


def _open(pg, opener: str, sel: str) -> None:
    loc = pg.locator(opener).first
    loc.scroll_into_view_if_needed()
    loc.click()
    pg.wait_for_timeout(350)
    assert not pg.evaluate("(s) => document.querySelector(s).hidden", sel)


# --------------------------------------------- law 1: the contract that requires it

def test_both_drawers_declare_themselves_modal_so_a_trap_is_mandatory():
    """The leak is only a defect *because* of aria-modal. Pin the pairing: if a
    drawer ever stops claiming to be modal, the trap becomes optional and this
    file's premise is stale rather than merely green."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--allow-file-access-from-files"])
        pg = browser.new_page(viewport=VIEWPORTS[1][1])
        pg.goto(INDEX.as_uri())
        pg.wait_for_load_state("load")
        for name, _opener, sel in DRAWERS:
            role = pg.evaluate("(s) => document.querySelector(s).getAttribute('role')", sel)
            modal = pg.evaluate("(s) => document.querySelector(s).getAttribute('aria-modal')", sel)
            labelled = pg.evaluate(
                "(s) => document.querySelector(s).getAttribute('aria-labelledby')", sel)
            assert role == "dialog", f"{name}: role={role}"
            assert modal == "true", f"{name}: aria-modal={modal}"
            assert labelled, f"{name}: no aria-labelledby"
        # The reference surface really is a native dialog; if it ever stops
        # being one, its 0-escape measurement is no longer a UA guarantee.
        assert pg.evaluate(
            "() => document.getElementById('vp-lightbox').tagName") == "DIALOG"
        browser.close()


def test_landing_js_wires_the_trap_to_both_drawers():
    src = LANDING.read_text(encoding="utf-8")
    assert re.search(r"trapFocus\(drawer\)", src), "deep-drawer is not trapped"
    assert re.search(r"trapFocus\(askDrawer\)", src), "ask-drawer is not trapped"
    assert re.search(r"function trapFocus\(container\)", src)


def test_the_trap_wraps_in_both_directions():
    """A forward-only trap is still escapable: Shift+Tab off the first
    focusable walked out of the drawer before this wave."""
    src = LANDING.read_text(encoding="utf-8")
    body = src[src.index("function trapFocus(container)"):]
    body = body[:body.index("\n  }\n")]
    assert "ev.shiftKey" in body, "no reverse wrap"
    assert re.search(r"last\.focus\(\)", body), "no backward wrap target"
    assert re.search(r"first\.focus\(\)", body), "no forward wrap target"


# ---------------------------------------- law 2: the trap actually holds, live

@pytest.mark.parametrize("label, viewport", VIEWPORTS)
def test_tab_cycles_inside_every_drawer_on_every_viewport(label, viewport):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--allow-file-access-from-files"])
        pg = browser.new_page(viewport=viewport)
        errors = []
        pg.on("console",
              lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.goto(INDEX.as_uri())
        pg.wait_for_load_state("load")
        for name, opener, sel in DRAWERS:
            _open(pg, opener, sel)
            fwd = _escapes(pg, sel)
            back = _escapes(pg, sel, shift=True)
            assert not [d for d in fwd if d.startswith("OUT")], (
                f"{label}/{name}: Tab escaped after open: {fwd}")
            assert not [d for d in back if d.startswith("OUT")], (
                f"{label}/{name}: Shift+Tab escaped: {back}")
            # And the cycle is a real cycle: it must revisit, not just sit put.
            assert len({d for d in fwd}) > 1, (
                f"{label}/{name}: focus never moved through the drawer")
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(250)
        browser.close()
        assert errors == [], errors


@pytest.mark.parametrize("label, viewport", VIEWPORTS)
def test_escape_restores_focus_to_the_opener(label, viewport):
    """W324 pinned this on mobile only; both viewports now."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--allow-file-access-from-files"])
        pg = browser.new_page(viewport=viewport)
        pg.goto(INDEX.as_uri())
        pg.wait_for_load_state("load")
        for name, opener, _sel in DRAWERS:
            loc = pg.locator(opener).first
            loc.scroll_into_view_if_needed()
            key = loc.get_attribute("data-bento") or loc.get_attribute("id")
            assert key, f"{label}/{name}: opener has no identity to restore to"
            loc.click()
            pg.wait_for_timeout(350)
            assert pg.evaluate("() => document.activeElement.id") in ("deep-close", "ask-input"), (
                f"{label}/{name}: opening did not move focus into the drawer")
            # Cycle through and back out again, so restoration is proved after
            # real Tab churn rather than on a pristine focus stack.
            _escapes(pg, "#deep-drawer" if name == "deep-drawer" else "#ask-drawer")
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(250)
            active = pg.evaluate(
                "() => document.activeElement.getAttribute('data-bento')"
                " || document.activeElement.id || document.activeElement.tagName")
            assert active == key, (
                f"{label}/{name}: focus did not return to {key!r}, got {active!r}")
        browser.close()


# -------------------------------------------- law 3: the native dialog control

def test_native_lightbox_trap_is_untouched():
    """The control: showModal() already traps. If this regresses, the reference
    behaviour the hand-rolled trap imitates has changed."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--allow-file-access-from-files"])
        pg = browser.new_page(viewport=VIEWPORTS[0][1])
        pg.goto(INDEX.as_uri())
        pg.wait_for_load_state("load")
        opener = pg.locator(".vp-chart-btn[data-vp-src]").first
        opener.scroll_into_view_if_needed()
        opener.click()
        pg.wait_for_selector("#vp-lightbox[open]")
        assert pg.evaluate("() => document.activeElement.id") == "vp-lb-close"
        assert not [d for d in _escapes(pg, "#vp-lightbox") if d.startswith("OUT")]
        pg.keyboard.press("Escape")
        pg.wait_for_function("!document.getElementById('vp-lightbox').open")
        browser.close()


# ------------------------------------------------- law 4: RED->GREEN anti-vacuum

def test_removing_the_trap_reopens_the_leak(tmp_path: Path):
    """Strip both trapFocus calls into a tmp copy; the leak must come back.
    Without this, a deleted trap would leave laws 2 green against nothing."""
    from playwright.sync_api import sync_playwright

    stripped = LANDING.read_text(encoding="utf-8")
    stripped = re.sub(r"\n\s*trapFocus\((?:drawer|askDrawer)\);", "", stripped)
    assert "trapFocus(drawer)" not in stripped and "trapFocus(askDrawer)" not in stripped
    (tmp_path / "landing.js").write_text(stripped, encoding="utf-8")
    html = INDEX.read_text(encoding="utf-8")
    # Every asset re-points at the real site/ dir EXCEPT landing.js, which
    # resolves to the stripped tmp copy sitting beside this HTML. Getting that
    # one wrong yields a page whose scripts 404 — a leak that looks like a
    # vacuous pass rather than a real absence of the trap.
    html = re.sub(r'(src|href)="(?!https?:|//|#|mailto:|landing\.js")([^"]+)"',
                  r'\1="../site/\2"', html)
    assert 'src="landing.js"' in html, "landing.js no longer resolves locally"
    (tmp_path / "index.html").write_text(html, encoding="utf-8")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--allow-file-access-from-files"])
        pg = browser.new_page(viewport=VIEWPORTS[1][1])
        pg.goto((tmp_path / "index.html").as_uri())
        pg.wait_for_load_state("load")
        _open(pg, ".bento[data-bento]", "#deep-drawer")
        fwd = _escapes(pg, "#deep-drawer", times=9)
        browser.close()
    assert [d for d in fwd if d.startswith("OUT")], (
        f"no leak without the trap — the suite would pass vacuously: {fwd}")


# ------------------------------------------------------------- law 5: air-gap

def test_landing_js_new_surface_air_gapped():
    src = LANDING.read_text(encoding="utf-8")
    low = src.lower()
    for word in BANNED:
        assert word not in low, f"landing.js: banned term {word!r}"


def test_landing_js_stays_offline():
    src = LANDING.read_text(encoding="utf-8")
    # Check each non-comment line after stripping quoted strings so demo prose ("... via fetch()") is ignored
    code_lines = []
    for line in src.splitlines():
        s = re.sub(r"//.*$", "", line)
        s = re.sub(r"'[^'\\]*(?:\\.[^'\\]*)*'|\"[^\"\\]*(?:\\.[^\"\\]*)*\"", "''", s)
        code_lines.append(s)
    code_only = "\n".join(code_lines)
    assert not re.search(r"\bfetch\s*\(", code_only), "landing.js became a network surface"
    assert not re.search(r"https?://(?!www\.w3\.org)[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z]{2,}", src), (
        "landing.js references an external origin")
