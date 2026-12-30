"""Wave 271 pins — publication & impact timeline page (site/publication-impact-timeline.html).

Recruiter-ready standalone accessible timeline linking Ph.D. research, NSF-funded
faculty years, federal/state grant compliance under statutory audit (2017-2025),
and audit-grade AI eval systems (2026). Zero external CDN, canonical
jonathonhendersonphd.com, sitemap orphan law, every proof chip resolves on disk.

Pure-stdlib string/disk checks — the page is static HTML/CSS with no script core.
Run: python3 -m pytest test_publication_timeline_pins.py -q   (from portfolio root)
"""
from __future__ import annotations

import re
from pathlib import Path

SITE = Path(__file__).parent / "site"
PAGE = SITE / "publication-impact-timeline.html"
SITEMAP = SITE / "sitemap.xml"
CANONICAL = "https://jonathonhendersonphd.com/publication-impact-timeline.html"


def html() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_p1_head_meta_contract():
    """P1: canonical, title, description, og + twitter meta all present and correct."""
    h = html()
    assert f'<link rel="canonical" href="{CANONICAL}">' in h
    assert "<title>Publication &amp; Impact Timeline" in h
    assert '<meta name="description" content="Recruiter-ready publication &amp; impact timeline' in h or \
           '<meta name="description" content="Recruiter-ready' in h
    assert f'<meta property="og:url" content="{CANONICAL}">' in h
    assert '<meta property="og:title"' in h and '<meta property="og:image"' in h
    assert '<meta name="twitter:card" content="summary_large_image">' in h


def test_p2_zero_external_cdn():
    """P2: no external scripts/stylesheets/images — only local style.css, inline <style>, and inline filter logic."""
    h = html()
    non_ld_scripts = re.findall(r'<script(?![^>]*type="application/ld\+json")\b[^>]*>', h)
    # Inline filter core (<script id="pit-core"> + inline wiring <script>) is zero-CDN
    assert all("src=" not in s for s in non_ld_scripts), f"unexpected external <script>: {non_ld_scripts}"
    ext_scripts = re.findall(r'<script[^>]+src=', h)
    assert ext_scripts == []
    ext_links = re.findall(r'<link[^>]+href="(https?://[^"]+)"', h)
    # canonical is a <link> too — allow exactly the canonical URL, nothing else external
    assert all(u == CANONICAL for u in ext_links), f"unexpected external <link>: {ext_links}"
    assert 'href="style.css"' in h
    ext_imgs = re.findall(r'<img[^>]+src="(https?://[^"]+)"', h)
    assert ext_imgs == []


def test_p3_sitemap_orphan_law():
    """P3: the new page is listed in site/sitemap.xml (orphan law)."""
    assert CANONICAL in SITEMAP.read_text(encoding="utf-8")


def test_p4_timeline_is_an_ordered_list():
    """P4: <ol> with >= 5 <li> era items; every item carries a tl-when badge + h3 heading."""
    h = html()
    assert '<ol class="tl"' in h and 'aria-label' in h
    items = re.findall(r'<li class="tl-item[^"]*"[^>]*>(.*?)</li>', h, re.S)
    assert len(items) >= 5, f"expected >= 5 era items, found {len(items)}"
    for it in items:
        assert '<span class="tl-when">' in it
        assert "<h3>" in it and "</h3>" in it


def test_p5_fact_anchors():
    """P5: the site-sourced facts are all present (no invented years)."""
    h = html()
    for anchor in (
        "University of Oregon",
        "Central Washington University",
        "2017&ndash;2025",
        "8 years",
        "NSF",
        "IRB",
        "Cohen&rsquo;s &kappa;",
        "statutory audit",
        "1,772",
        "1,272",
    ):
        assert anchor in h, f"missing fact anchor: {anchor}"
    # no fabricated graduation years for the Ph.D. era (site never states them)
    assert "Ph.D. (20" not in h and "PhD (20" not in h


def test_p6_every_proof_chip_resolves_on_disk():
    """P6: all relative .html links in the page exist as real files (link law)."""
    h = html()
    hrefs = set(re.findall(r'href="([a-z0-9\-]+\.html)"', h))
    assert len(hrefs) >= 8, f"expected >= 8 sibling links, found {len(hrefs)}"
    for href in sorted(hrefs):
        assert (SITE / href).is_file(), f"broken proof chip target: {href}"


def test_p7_obsidian_palette_and_local_style():
    """P7: inline <style> carries the Obsidian palette; style.css is linked (css-usage law)."""
    h = html()
    assert "<style>" in h
    for hexv in ("#a882ff", "#38bdf8", "#34d399", "#fbbf24", "#070b13"):
        assert hexv in h, f"palette hex missing: {hexv}"


def test_p8_footer_wave_stamp():
    """P8: footer carries the wave stamp (vault law)."""
    assert "Wave 271 (2026-12-21)" in html()


def test_p9_vaultnav_and_backlinks():
    """P9: vaultnav breadcrumb to agent-index + backlinks footer block."""
    h = html()
    assert 'class="vaultnav"' in h and 'href="agent-index.html"' in h
    assert 'class="backlinks"' in h


def test_p10_accessibility_contract():
    """P10: exactly one h1, heading order h1<h2<h3, reduced-motion + print styles, focus-visible."""
    h = html()
    assert h.count("<h1") == 1, f"expected exactly 1 h1, found {h.count('<h1')}"
    assert h.index("<h1") < h.index("<h2") < h.index("<h3")
    assert "prefers-reduced-motion" in h
    assert "@media print" in h
    assert "focus-visible" in h
    assert '<html lang="en"' in h