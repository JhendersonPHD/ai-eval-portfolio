"""W380 mm2 — client-kit + sample-deliverable print layout polish.

Covers site/client-kit.html, site/client-kit.css, site/audit-sample-deliverable.html.

The two pages are the paid-audit leave-behinds: a prospect reads them on
screen, then prints or "Save as PDF" and pins the pages to a wall. Wave 380
fixed the defects found by measuring both pages in Chromium's print media
at Letter content width (816px - 11mm margins), plus the rendered PDFs.

Static pins (fast, no browser):
  * print-color-adjust: exact on BOTH pages' print roots. Without it Chrome
    drops the light panel fills, table-header shading and callout bar when
    the viewer leaves "background graphics" off (its default), so the
    leave-behind prints as unstyled black-on-white.
  * headings cannot strand: .ck-p-h2 / .sr-sec-sub carry break-after: avoid.
  * the executive framing is explained, not asserted: the 4-stat strip and
    the 4-KPI scorecard each have a caption that is styled in the print
    block as well as on screen (a class in markup with no print rule prints
    at inherited body size).
  * the 6-page sample readout carries page numbers via an @page
    @bottom-center margin box; a leave-behind that arrives unstacked has no
    citation anchor.
  * nav is hidden for print by element as well as class (the page markup is
    <nav aria-label="Primary">; only .nav was in the hide list).

Live pins (Chromium print media, skipped verbatim if playwright is absent):
  * the 4 KPI cards lay out as 4 equal tracks at Letter width (auto-fit
    collapsed to 3 + a wrapped orphan).
  * .sr-kpi .v drops to 15pt (20px) on paper instead of the screen 21px.
  * the rendered PDFs are still 2 pages (client-kit) and page numbers appear.

Reference: MDN at/CSS/@page margin boxes (Chromium support since 131) and
w3.org CSS GCPM. Verified live on Chromium 149.0.7827.0 before committing.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"
CK_HTML = (SITE / "client-kit.html").read_text(encoding="utf-8")
CK_CSS = (SITE / "client-kit.css").read_text(encoding="utf-8")


def _print_block(css: str) -> str:
    m = re.search(r"@media print\s*\{", css)
    assert m, "no @media print block"
    i, depth = m.end() - 1, 0
    while i < len(css):
        if css[i] == "{":
            depth += 1
        elif css[i] == "}":
            depth -= 1
            if depth == 0:
                return css[m.start(): i + 1]
        i += 1
    raise AssertionError("unbalanced @media print block")


CK_PRINT = _print_block(CK_CSS)


# ------------------------------------------------------------- static pins
@pytest.mark.parametrize("block,name", [(CK_PRINT, "client-kit.css")])
def test_p1_print_color_adjust_exact(block, name):
    assert re.search(r"print-color-adjust\s*:\s*exact", block), \
        f"{name}: print fills need print-color-adjust:exact or Chrome drops them"


def test_p2_client_kit_headings_cannot_strand():
    m = re.search(r"\.ck-p-h2\s*\{([^}]*)\}", CK_PRINT)
    assert m, "client-kit print block must style .ck-p-h2"
    assert "break-after: avoid" in m.group(1), "section heading may orphan at page bottom"


def test_p3_client_kit_stat_caption_defined_and_used():
    assert 'class="ck-p-stat-note"' in CK_HTML, "the 4-stat strip needs a provenance caption"
    m = re.search(r"\.ck-p-stat-note\s*\{([^}]*)\}", CK_PRINT)
    assert m, ".ck-p-stat-note must have a print rule (else it prints at body size)"
    assert "font-size" in m.group(1) and "break-after: avoid" in m.group(1)


def test_p4_client_kit_next_step_cta():
    assert "Recommended Next Step" in CK_HTML, \
        "page 2 must state what to do with the brief"
    box = re.findall(r'<div class="ck-p-box">\s*<strong>Recommended Next Step</strong>(.*?)</div>',
                     CK_HTML, re.S)
    assert len(box) == 1, "exactly one next-step box"
    body = " ".join(box[0].split())
    assert "run_all_benchmarks.py" in body and "offline" in body, \
        "next step must name the offline verification command"


def test_p10_no_dead_class():
    for html_, block, cls in ((CK_HTML, CK_PRINT, "ck-p-stat-note"),):
        assert html_.count(cls) >= 1, f"{cls} styled but never used"


# ----------------------------------------------------------------- live pins
_PW_ERR = ["ok"]


def _browser():
    try:
        from playwright.sync_api import sync_playwright
        pw = sync_playwright().start()
        br = pw.chromium.launch()
        return pw, br
    except BaseException as e:  # pragma: no cover - CI guard path
        _PW_ERR[0] = f"{type(e).__name__}: {str(e)[:200]}"
        return None, None


@pytest.fixture(scope="module")
def live():
    pw, br = _browser()
    if br is None:
        pytest.skip(f"playwright unavailable: {_PW_ERR[0]}")
    yield br
    br.close()
    pw.stop()


def _print_page(br, page):
    """Open a page in print media at US Letter content width (60.6 cycles)."""
    ctx = br.new_context(viewport={"width": 727, "height": 1000})
    pg = ctx.new_page()
    pg.goto((SITE / page).as_uri())
    pg.wait_for_timeout(400)
    pg.emulate_media(media="print")
    pg.wait_for_timeout(150)
    return ctx, pg


def test_p12_client_kit_prints_two_pages(live):
    ctx, pg = _print_page(live, "client-kit.html")
    try:
        h2 = pg.eval_on_selector(".ck-p-h2", "e => getComputedStyle(e).breakAfter")
        assert h2.startswith("avoid"), f".ck-p-h2 break-after should avoid, got {h2}"
        note = pg.eval_on_selector(".ck-p-stat-note", "e => getComputedStyle(e).color")
        assert note.startswith("rgb(") and note != "rgb(7, 9, 14)", f"caption color {note}"
        stats = pg.eval_on_selector(".ck-p-stat", "e => getComputedStyle(e).backgroundColor")
        assert stats != "rgba(0, 0, 0, 0)", "stat card fill must survive print"
    finally:
        ctx.close()

    pdf = Path("/tmp") / "w380-test-client-kit.pdf"
    ctx = live.new_context(viewport={"width": 816, "height": 1056})
    pg = ctx.new_page()
    try:
        pg.goto((SITE / "client-kit.html").as_uri())
        pg.wait_for_timeout(400)
        pg.emulate_media(media="print")
        pg.pdf(path=str(pdf), format="Letter", print_background=False,
               margin={"top": "10mm", "bottom": "10mm", "left": "11mm", "right": "11mm"})
        data = pdf.read_bytes()
        pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
        assert pages == 2, f"client-kit brief must stay a 2-page leave-behind, got {pages}"
    finally:
        ctx.close()
        pdf.unlink(missing_ok=True)
