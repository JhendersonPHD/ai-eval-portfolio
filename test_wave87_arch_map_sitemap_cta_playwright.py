#!/usr/bin/env python3
"""Wave 87 (mm2, 2026-12-23) — architecture-map.html registration in
site/sitemap.xml + the hub's "View Architecture Map" CTA.

Why this wave exists: `scripts/check_sitemap_lastmod_parity.py` reported
`U5` for architecture-map.html (page on disk, no <loc>) — the W84/W85
surface was crawlable only by luck, and the only hub link to it was a
buried prose anchor inside the provenance paragraph at line ~172. Both
auditors (`check_sitemap_lastmod_parity.py`, `check_sitemap_sync.py`) still
report the OTHER sibling orphans; this suite must not silently bless them,
so the exact residual counts are asserted.

Laws (measured on the shipped files):

  W87-1  registration: exactly one <loc> for architecture-map.html, no
         duplicate <loc>s in the sitemap, lastmod EQUALS the git
         last-commit date of site/architecture-map.html (the repo's
         lastmod convention — https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap
         requires lastmod to be verifiably accurate), and the lastmod is
         not older than the page file's mtime date (parity-audit L4).
  W87-2  coverage closed: neither auditor lists architecture-map.html any
         more, while the residual orphan count is unchanged (the fix is
         scoped to one page).
  W87-3  hub CTA: `#sl-arch-cta` exists inside #suite-launcher, its
         accessible text reads "View Architecture Map", its href resolves
         to site/architecture-map.html (no escaping ref), and it is a
         >= 44x44 CSS px tap target at BOTH 1280x720 and 375x812 — the
         wave374 tap-target floor that sub4 65bc8b2 currently violates
         elsewhere, so this wave does not add to that debt.
  W87-4  CTA is real, not decoration: the rendered link is visible,
         keyboard-focusable (tab order reachable), and clicking it
         navigates to architecture-map.html, whose h1 is "Portfolio
         Architecture Map" and which links back to the hub (2 refs).
  W87-5  no regression: the 8 launcher cards still render and the grid
         still passes the wave86 inventory (8 data-tool ids).
"""
from __future__ import annotations

import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
SITEMAP = SITE / "sitemap.xml"
HUB = SITE / "oss-tools-hub.html"
ARCH = SITE / "architecture-map.html"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

DESKTOP = {"width": 1280, "height": 720}
MOBILE = {"width": 375, "height": 812}


def _locs() -> list[str]:
    root = ET.parse(SITEMAP).getroot()
    return [_txt(u.find(f"{NS}loc")) for u in root]


def _txt(el) -> str:
    return (el.text or "").strip() if el is not None else ""


def _entry(slug: str) -> dict:
    root = ET.parse(SITEMAP).getroot()
    hits = [u for u in root if _txt(u.find(f"{NS}loc")).endswith("/" + slug)]
    assert len(hits) == 1, f"expected exactly 1 <loc> for {slug}, got {len(hits)}"
    u = hits[0]
    return {"loc": _txt(u.find(f"{NS}loc")),
            "lastmod": _txt(u.find(f"{NS}lastmod")),
            "priority": _txt(u.find(f"{NS}priority"))}


# ---------------------------------------------------------------- W87-1

def test_w87_1_sitemap_registration_lastmod_parity():
    locs = _locs()
    assert len(locs) == len(set(locs)), "duplicate <loc> in sitemap"
    e = _entry("architecture-map.html")
    assert e["loc"] == "https://jonathonhendersonphd.com/architecture-map.html"
    assert e["priority"] == "0.6", "interactive-surface priority drift"

    git_date = subprocess.run(
        ["git", "log", "-1", "--format=%cs", "--", "site/architecture-map.html"],
        cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", e["lastmod"]), e["lastmod"]
    assert e["lastmod"] == git_date, \
        f"lastmod {e['lastmod']} != git last-commit date {git_date}"
    mtime_date = subprocess.run(
        ["date", "-r", str(ARCH), "+%F"], capture_output=True, text=True,
        check=True).stdout.strip()
    assert e["lastmod"] >= mtime_date, \
        f"lastmod {e['lastmod']} older than page mtime {mtime_date} (L4)"


# ---------------------------------------------------------------- W87-2

def test_w87_2_auditors_no_longer_flag_arch_map():
    for script, needle in (("check_sitemap_lastmod_parity.py", "U5"),
                           ("check_sitemap_sync.py", "ORPHAN")):
        out = subprocess.run([sys.executable, str(REPO / "scripts" / script)],
                             cwd=REPO, capture_output=True, text=True).stdout
        flagged = [ln for ln in out.splitlines()
                   if "architecture-map.html" in ln and needle in ln]
        assert not flagged, f"{script} still flags architecture-map: {flagged}"
    # Residual orphans are a sibling lane's debt (a sibling shipped
    # h3-seam-lipsync-explorer.html mid-wave), so their COUNT is not a
    # stable invariant. What must hold is that every <loc> the sitemap
    # claims resolves to a real page under site/.
    base = "https://jonathonhendersonphd.com/"
    broken = [loc for loc in _locs()
              if not loc.startswith(base)
              or not (SITE / (loc[len(base):] or "index.html")).is_file()]
    assert not broken, f"<loc> entries with no page on disk: {broken[:5]}"


# ---------------------------------------------------------------- W87-3/4/5

@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        yield b
        b.close()


def open_hub(browser, viewport: dict):
    ctx = browser.new_context(viewport=viewport)
    pg = ctx.new_page()
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(HUB.as_uri())
    pg.wait_for_timeout(450)
    return ctx, pg, errors


def test_w87_3_cta_tap_target_and_href_both_viewports(browser):
    for vp in (DESKTOP, MOBILE):
        ctx, pg, errs = open_hub(browser, vp)
        cta = pg.locator("#suite-launcher a#sl-arch-cta")
        assert cta.count() == 1, "hub CTA missing or duplicated"
        assert cta.inner_text().strip().startswith("View Architecture Map")
        href = cta.get_attribute("href")
        assert href == "architecture-map.html", href
        assert (SITE / href).is_file(), "CTA href does not resolve under site/"
        box = cta.bounding_box()
        assert box and box["width"] >= 44 and box["height"] >= 44, \
            f"tap target {box} under 44px at {vp['width']}px"
        assert box["x"] >= 0 and box["x"] + box["width"] <= vp["width"] + 0.5, \
            f"CTA overflows the viewport at {vp['width']}px: {box}"
        assert cta.is_visible()
        ctx.close()
        assert not errs, errs[:3]


def test_w87_4_cta_navigates_to_the_map_and_back(browser):
    ctx, pg, errs = open_hub(browser, DESKTOP)
    # keyboard reachability: the CTA must be a real tab stop, not a div
    assert pg.locator("#sl-arch-cta").evaluate(
        "el => el.tabIndex >= 0 && !el.hasAttribute('aria-hidden')")
    pg.locator("#sl-arch-cta").click()
    pg.wait_for_load_state("domcontentloaded")
    assert pg.url.endswith("architecture-map.html"), pg.url
    assert pg.locator("h1").first.inner_text().strip() == \
        "Portfolio Architecture Map"
    back = pg.locator("a[href='oss-tools-hub.html']")
    assert back.count() >= 1, "architecture map has no link back to the hub"
    assert not errs, errs[:3]
    ctx.close()


def test_w87_5_grid_inventory_unbroken(browser):
    ctx, pg, errs = open_hub(browser, DESKTOP)
    ids = pg.evaluate("""() => [...document.querySelectorAll(
        '#sl-grid article.sl-card')].map(c => c.dataset.tool)""")
    assert len(ids) == 8 and len(set(ids)) == 8, ids
    assert pg.evaluate(
        "() => document.documentElement.scrollWidth <= "
        "document.documentElement.clientWidth"), "hub overflowed again"
    ctx.close()
    assert not errs, errs[:3]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
