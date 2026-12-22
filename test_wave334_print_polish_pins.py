#!/usr/bin/env python3
"""test_wave334_print_polish_pins.py — W334 recruiter-PDF print polish on the
six case-study pages (Wave 154, 2026-12-22).

Every law below is a **live print-emulation measurement** of the six shipped
`site/case-studies/*.html` pages, not a reading of the stylesheet. A print
stylesheet looks correct in source and still prints a black rectangle; only
`emulate_media(media="print")` plus a composited-colour walk tells the truth.

Measured defects this wave fixed:

* **ink** — the 30s explainer shell printed a 622,521px^2 solid near-black
  block (the `<video>`'s `#05070b` backdrop) plus three translucent dark
  scrims. A recruiter PDF is a handout, not a screenshot.
* **contrast** — four captions authored for a dark frame printed near
  invisible on white paper: the runtime badge `0:30` at 1.18:1, the keyboard
  hint at 1.48:1, `.ve-kicker` at 1.74:1 and `.ve-cta` at 1.69:1, against the
  4.5:1 SC 1.4.3 floor for text at those sizes.
* **page breaks** — `section{break-inside:avoid}` was unsafe: the main study
  section measures 8,034px and two more exceed a ~1,050px A4 text column, so
  an `avoid` that cannot be honoured is a no-op at best. The guard moves down
  to the units that actually fit on a page.
* **unguarded units** — `.arch-box`, `.pb-card`, `.proof-strip`, `.ps-card`
  and the per-study `*-kpi` / `*-kpis` grids all computed `break-inside:auto`.

One deliberate exception is asserted rather than "fixed": the two selected-tab
markers (`[aria-selected="true"]`, white on `#1d4ed8`, 6.70:1) are page-authored
on purpose so the printed page still shows which tab was open. The ink sweep
exempts exactly that pair and nothing else — otherwise the exemption would be
a hole wide enough to hide the next regression.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
CS = SITE / "case-studies"
STYLE = SITE / "style.css"
CSS_MARKER = "W334 (Wave 154)"

MIN_CONTRAST = 4.5  # SC 1.4.3 Contrast (Minimum, AA) for body-size text.
PAGES = 6

# Units that must never split across a page boundary.
GUARDED = ("arch-box", "pb-card", "pb-strip", "proof-strip", "ps-card",
           "cs24-kpi", "cs24-kpis", "kv-kpi", "kv-kpis", "av-kpi", "av-kpis")

# The page-authored selected-tab markers, exempt from the ink sweep.
INTENTIONAL_INK = (".cs24-tab[aria-selected='true']", ".av-tab[aria-selected='true']")

BANNED = ("glassthorn", "uncensored", "nsfw", "porn", "adult", "hentai",
          "onlyfans", "patreon", "lingerie", "nude")

# Shared probe: walks the *rendered print* tree. `ink` collects dark opaque
# blocks; `bad` collects text under its SC 1.4.3 floor against the nearest
# opaque ancestor; `guards` records the computed break-inside of each guarded
# unit. Colours are alpha-composited, because a translucent scrim over a dark
# element reads as a dark block only after compositing.
_PROBE = r"""
(cfg) => {
  const parse = s => { const m = s.match(/[\d.]+/g) || [0,0,0,1];
                       return [m[0], m[1], m[2], m.length > 3 ? m[3] : 1]; };
  const L = c => { const f = v => { v /= 255;
                      return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); };
                   return 0.2126*f(c[0]) + 0.7152*f(c[1]) + 0.0722*f(c[2]); };
  const ratio = (a, b) => (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);
  const bad = {}, ink = {}, guards = {};
  document.querySelectorAll('*').forEach(e => {
    const cs = getComputedStyle(e);
    const x = e.getBoundingClientRect();
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const cls = (e.className || '').toString().split(' ')[0] || e.tagName;
    const key = e.tagName + '.' + cls;
    const area = x.width * x.height;
    const m = cs.backgroundColor.match(/[\d.]+/g);
    if (m && area >= 2500) {
      const a = m.length > 3 ? parseFloat(m[3]) : 1;
      const lum = (0.2126*m[0] + 0.7152*m[1] + 0.0722*m[2]) / 255;
      if (a >= 0.5 && lum <= 0.55) {
        const exempt = cfg.intentional.some(s => e.matches(s));
        if (!exempt) ink[key] = Math.max(ink[key] || 0, Math.round(area));
      }
    }
    if (cfg.guarded.includes(cls.toLowerCase())) guards[cls] = cs.breakInside;
    if (!e.textContent.trim() || x.height === 0) return;
    if (!['P','LI','TD','TH','SPAN','DD','DT','FIGCAPTION','H1','H2','H3','H4','A']
          .includes(e.tagName)) return;
    let n = e, bg = null;
    while (n && n !== document.documentElement) {
      const c = getComputedStyle(n).backgroundColor;
      const mm = c.match(/[\d.]+/g);
      if (mm && (mm.length < 4 || parseFloat(mm[3]) > 0.99)) { bg = c; break; }
      n = n.parentElement;
    }
    if (!bg) bg = 'rgb(255, 255, 255)';
    const fs = parseFloat(cs.fontSize), fw = parseInt(cs.fontWeight) || 400;
    const r = ratio(L(parse(cs.color)), L(parse(bg)));
    const need = (fs >= 24 || (fs >= 18.66 && fw >= 700)) ? 3 : 4.5;
    if (r < need) {
      const k = key + '|' + cs.color + '|' + cs.fontSize;
      if (!bad[k] || r < bad[k].ratio)
        bad[k] = {ratio: +r.toFixed(2), fg: cs.color, bg: bg, fs: cs.fontSize,
                  txt: e.textContent.trim().slice(0, 30)};
    }
  });
  return {
    bad: Object.values(bad), ink: Object.entries(ink).sort((a,b) => b[1]-a[1]),
    guards,
    sections: [...new Set([...document.querySelectorAll('section')]
                 .map(s => getComputedStyle(s).breakInside))],
    overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
    videoDisplay: (() => { const v = document.querySelector('.video-shell > video');
                           return v ? getComputedStyle(v).display : null; })(),
    chromeHidden: ['.play-overlay', '.po-disc', '.vs-kbd-hint', '.duration-badge']
      .map(s => { const el = document.querySelector(s);
                  return [s, el ? getComputedStyle(el).display : 'absent']; }),
  };
}
"""


def _pages() -> list[Path]:
    pages = sorted(CS.glob("*.html"))
    assert len(pages) == PAGES, len(pages)
    return pages


def _probe(page: Path, browser) -> dict:
    pg = browser.new_context(viewport={"width": 794, "height": 1123}).new_page()
    pg.goto(page.as_uri())
    pg.wait_for_load_state("load")
    pg.wait_for_timeout(600)
    pg.emulate_media(media="print")
    pg.wait_for_timeout(250)
    out = pg.evaluate(_PROBE, {"guarded": list(GUARDED),
                               "intentional": list(INTENTIONAL_INK)})
    pg.context.close()
    return out


# ------------------------------------------------------ law 1: SC 1.4.3 in print
def test_no_printed_text_falls_under_its_contrast_floor():
    """Pre-fix: 0:30 at 1.18:1, kicker 1.74:1, CTA 1.69:1 on white paper."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for page in _pages():
            r = _probe(page, browser)
            assert r["bad"] == [], (
                f"{page.name}: printed text under its SC 1.4.3 floor: {r['bad']}")
        browser.close()


def test_the_four_dark_frame_captions_are_gone_or_reinked():
    """The specific regressions, named — a generic sweep could pass by luck."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for page in _pages():
            r = _probe(page, browser)
            hidden = dict(r["chromeHidden"])
            for sel in (".play-overlay", ".po-disc", ".vs-kbd-hint", ".duration-badge"):
                assert hidden[sel] in ("none", "absent"), (
                    f"{page.name}: {sel} still prints ({hidden[sel]})")
            assert r["videoDisplay"] == "block", (
                f"{page.name}: the poster must survive print, got "
                f"{r['videoDisplay']}")
        browser.close()


# ------------------------------------------------------------- law 2: ink
def test_no_dark_ink_blocks_other_than_the_two_selected_tab_markers():
    """Pre-fix: a 622,521px^2 near-black video backdrop printed on every page."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for page in _pages():
            r = _probe(page, browser)
            assert r["ink"] == [], (
                f"{page.name}: dark opaque blocks still print: {r['ink']}")
        browser.close()


def test_selected_tab_marker_still_prints_and_still_passes_contrast():
    """The exemption is a deliberate marker, not a swept-under bug."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        found = 0
        for page in _pages():
            pg = browser.new_context(viewport={"width": 794, "height": 1123}).new_page()
            pg.goto(page.as_uri())
            pg.wait_for_load_state("load")
            pg.wait_for_timeout(500)
            pg.emulate_media(media="print")
            pg.wait_for_timeout(200)
            rows = pg.evaluate(
                """(sels) => sels.flatMap(s =>
                     [...document.querySelectorAll(s)].map(e => {
                       const cs = getComputedStyle(e);
                       return {sel: s, bg: cs.backgroundColor, fg: cs.color,
                               txt: e.textContent.trim().slice(0, 20)};
                     }))""",
                list(INTENTIONAL_INK))
            pg.context.close()
            for row in rows:
                found += 1
                assert row["bg"] == "rgb(29, 78, 216)", row
                assert row["fg"] == "rgb(255, 255, 255)", row
        browser.close()
    assert found >= 2, f"the selected-tab marker disappeared ({found} found)"


# ------------------------------------------------------- law 3: page breaks
def test_every_break_critical_unit_is_guarded():
    """Pre-fix: only .pb-strip was guarded; 7 classes computed break-inside:auto."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        seen: set[str] = set()
        for page in _pages():
            r = _probe(page, browser)
            unguarded = {k: v for k, v in r["guards"].items() if v != "avoid"}
            assert unguarded == {}, f"{page.name}: unguarded in print: {unguarded}"
            seen.update(r["guards"])
        browser.close()
    assert len(seen) >= 5, f"probe matched too few guarded units: {sorted(seen)}"


def test_sections_break_freely_but_page_sized_units_do_not():
    """An 8,034px section cannot honour avoid; the guard belongs one level down."""
    css = STYLE.read_text(encoding="utf-8")
    block = css[css.index(CSS_MARKER):]
    assert re.search(r"^\s*section\{break-inside:auto\}", block, re.M), (
        "section{break-inside:auto} missing from the W334 block")
    assert "break-inside:avoid" in block and "page-break-inside:avoid" in block

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for page in _pages():
            r = _probe(page, browser)
            assert "auto" in r["sections"], (
                f"{page.name}: no section breaks freely: {r['sections']}")
        browser.close()


# ------------------------------------------------- law 4: link URL formatting
def test_printed_urls_wrap_and_internal_targets_are_not_repeated():
    css = STYLE.read_text(encoding="utf-8")
    block = css[css.index(CSS_MARKER):]
    assert "overflow-wrap:anywhere" in block, "long printed URLs cannot wrap"
    assert re.search(r'a\[href\^="#"\]::after[^{]*\{content:none', block), (
        "in-page anchors still repeat their target in print")
    assert re.search(r'a\[href\^="mailto:"\]::after[^{]*\{content:none', block)

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for page in _pages():
            pg = browser.new_context(viewport={"width": 794, "height": 1123}).new_page()
            pg.goto(page.as_uri())
            pg.wait_for_load_state("load")
            pg.wait_for_timeout(500)
            pg.emulate_media(media="print")
            pg.wait_for_timeout(200)
            r = pg.evaluate(
                """() => {
                  const anchors = [...document.querySelectorAll('a[href^="#"]')];
                  const ext = [...document.querySelectorAll('a[href^="http"]')];
                  const overflowing = [...document.querySelectorAll('p,li,td,dd')]
                    .filter(p => p.scrollWidth > p.clientWidth + 1).length;
                  return {
                    anchors: anchors.length,
                    anchorAfter: [...new Set(anchors.map(a =>
                      getComputedStyle(a, '::after').content))],
                    extAfter: [...new Set(ext.map(a =>
                      getComputedStyle(a, '::after').content))].slice(0, 3),
                    extCount: ext.length, overflowing,
                    docOverflow: document.documentElement.scrollWidth >
                                 document.documentElement.clientWidth,
                  };
                }""")
            pg.context.close()
            assert r["anchorAfter"] in (["none"], []), (
                f"{page.name}: anchors still print their target: {r['anchorAfter']}")
            assert r["overflowing"] == 0, (
                f"{page.name}: {r['overflowing']} blocks overflow with the "
                f"::after URL appended")
            assert not r["docOverflow"], f"{page.name}: horizontal overflow in print"
        browser.close()


# ------------------------------------------------------------ law 5: CSS + air-gap
# The W334 block deliberately sits BEFORE the W330 marker: W330's own law scans
# from its marker to EOF and allows only var(--*) tokens, so appending a block
# with literal print colours after it breaks a green test. That placement is
# load-bearing, so the block extent is derived from the markers rather than
# assumed to run to EOF.
NEXT_MARKER = "W330 case-study breadcrumb + prev/next pager (Wave 150)"


def _block() -> str:
    css = STYLE.read_text(encoding="utf-8")
    at = css.index(CSS_MARKER)
    assert NEXT_MARKER in css[at:], (
        "the W334 block must precede the W330 marker, or W330's token-only law "
        "scans it and fails")
    # The marker text lives INSIDE the block's opening comment, so start at the
    # comment opener — otherwise the rationale is read as live declarations.
    start = css.rindex("/*", 0, at)
    return css[start:css.index(NEXT_MARKER, at)]


def test_block_is_scoped_to_print_and_leaves_screen_alone():
    block = _block()
    assert block.count("@media print{") == 1, "the W334 block must be one print scope"
    # A print-only block must not leak a bare (screen-affecting) rule. Comments
    # are stripped first: the rationale above names declarations in prose, and
    # a comment cannot affect layout.
    head = block[:block.index("@media print{")]
    head = re.sub(r"/\*.*?\*/", "", head, flags=re.S)
    assert not re.search(r"\{[^{}]*:[^{}]*\}", head), (
        "declarations outside the print scope would change the screen layout")


def test_new_surface_air_gapped():
    low = _block().lower()
    for word in BANNED:
        assert word not in low, f"style.css W334 block: banned term {word!r}"


def test_w262_auditor_still_reports_the_same_scope():
    """The W262 checker was INLINE-<style>-only until W336 (Wave 156), which
    extended it to PARSE linked print-relevant stylesheets, so the shared
    sheet is now IN scope. The scope law is unchanged (case-studies, six
    pages); the merge law is new: every page links ../style.css, whose
    @media print blocks must now count for every page."""
    import json
    import subprocess
    import sys

    r = subprocess.run([sys.executable, str(REPO / "scripts" / "check_print_css.py"),
                        "--json"], capture_output=True, text=True)
    assert r.returncode in (0, 1), r.stderr
    rep = json.loads(r.stdout)
    assert rep["scope"] == "case-studies"
    assert rep["pages_audited"] == PAGES
    assert rep["external_sheet_pages"] == PAGES, (
        "all six pages load ../style.css; if this drops, the shared print "
        "block stopped applying")
    assert rep["pages_with_print_block"] == PAGES, (
        "W336 merge law: style.css carries @media print blocks and every "
        "page links it, so every page must report a print block now")
    assert rep["pages_with_sheets_parsed"] == PAGES
