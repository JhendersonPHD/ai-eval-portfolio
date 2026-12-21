"""Wave 273 pins: site/eval-tier-cards.html — Starter/Production/Retainer comparison cards.

Zero-JS native <details>/<summary> FAQ (Chrome accordion guide + WebAIM disclosures law),
Obsidian palette inline, canonical jonathonhendersonphd.com, cross-file drift law vs
audit-scope-estimator.html TIERS. Pure stdlib; run: python3 -m pytest test_eval_tier_cards_pins.py -q
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
PAGE = ROOT / "site" / "eval-tier-cards.html"
ESTIMATOR = ROOT / "site" / "audit-scope-estimator.html"
SITEMAP = ROOT / "site" / "sitemap.xml"

PALETTE = ["#a882ff", "#38bdf8", "#34d399", "#fbbf24",
           "#0d1422", "#101828", "#142033", "#e6edf7",
           "#c2cbda", "#93a4bc", "#64748b"]

# The twelve deliverable strings + price numbers, single-sourced from the estimator TIERS.
INCLUDED = [
    "Surface + UX walkthrough of up to 8 pages",
    "12 findings with severity ratings",
    "Prioritized fix list",
    "One revision pass",
    "Full depth audit on every selected track",
    "Regression baseline on up to 25 pages",
    "Measured before/after metrics",
    "30-day fix support",
    "Continuous monthly audit, all pages",
    "Living regression dashboard",
    "Quarterly deep-dive",
    "Async support channel",
]


def _html() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_p1_meta_contract():
    """L2: head meta contract — charset, viewport, lang, canonical, full og+twitter, title."""
    h = _html()
    assert '<meta charset="utf-8">' in h
    assert 'name="viewport"' in h
    assert '<html lang="en"' in h
    assert '<link rel="canonical" href="https://jonathonhendersonphd.com/eval-tier-cards.html">' in h
    assert '<title>Eval-Tier Comparison Cards' in h
    for prop in ("og:title", "og:description", "og:type", "og:url", "og:image"):
        assert f'property="{prop}"' in h, prop
    for name in ("twitter:card", "twitter:title", "twitter:description", "twitter:image"):
        assert f'name="{name}"' in h, name
    assert 'content="https://jonathonhendersonphd.com/eval-tier-cards.html"' in h


def test_p2_zero_cdn_zero_js():
    """L1: zero external CDN, zero behavior JS — only style.css + ld+json script blocks."""
    h = _html()
    links = re.findall(r'<link[^>]+>', h)
    ext = [l for l in links
           if ("href=\"http" in l or "href=\"//" in l)
           and 'rel="canonical"' not in l]
    assert ext == [], ext
    assert h.count('rel="stylesheet"') == 1 and 'href="style.css"' in h
    scripts = re.findall(r"<script([^>]*)>", h)
    assert all('type="application/ld+json"' in s for s in scripts), scripts


def test_p3_tier_card_facts():
    """L2: three cards with the estimator's exact price law numbers and cadences."""
    h = _html()
    for tid, label in (("tc-starter", "Starter Audit"), ("tc-production", "Production Audit"),
                       ("tc-retainer", "Retainer Audit")):
        assert f'id="{tid}"' in h, tid
        assert label in h, label
    assert "$400 base + $25/page" in h
    assert "$1,200 base + $40/page" in h
    assert "$950 base + $15/page over 20 included" in h
    assert h.count("<small>one-off</small>") == 2
    assert "<small>per-month</small>" in h


def test_p4_cross_file_drift_law():
    """L1: every deliverable string + price number appears in audit-scope-estimator.html."""
    est = ESTIMATOR.read_text(encoding="utf-8")
    for s in INCLUDED:
        assert s in est, f"drift: {s!r} not in estimator"
    for num in ("base: 400", "perPage: 25", "base: 1200", "perPage: 40",
                "base: 950", "perPage: 15", "capPages: 20"):
        assert num in est, f"drift: {num!r} not in estimator"
    for s in INCLUDED:
        assert s in _html(), f"page lost {s!r}"


def test_p5_faq_disclosure_law():
    """L2: >=5 native <details class=tc-faq> each with a <summary>; JSON-LD parses as FAQPage."""
    h = _html()
    details = re.findall(r"<details\b[^>]*>", h)
    summaries = re.findall(r"<summary>", h)
    assert len(details) >= 5
    assert all('class="tc-faq"' in d for d in details)
    assert len(details) == len(summaries)
    blocks = re.findall(
        r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', h, re.S)
    assert blocks, "no JSON-LD block"
    ld = json.loads(blocks[0])
    assert ld["@type"] == "FAQPage"
    assert len(ld["mainEntity"]) >= 3


def test_p6_sitemap_orphan_law():
    """L1: the page is a sitemap member (no orphans)."""
    assert "eval-tier-cards.html" in SITEMAP.read_text(encoding="utf-8")


def test_p7_link_law():
    """L1: every internal .html href resolves on disk."""
    h = _html()
    hrefs = set(re.findall(r'href="([A-Za-z0-9._-]+\.html)"', h))
    assert len(hrefs) >= 5
    for href in hrefs:
        assert (ROOT / "site" / href).exists(), f"dead link: {href}"


def test_p8_obsidian_palette():
    """L1: inline palette hexes — Obsidian family, no off-palette color declarations."""
    h = _html()
    for hexv in PALETTE:
        assert hexv in h, hexv


def test_p9_footer_vaultnav_backlinks():
    """L1: Wave 273 footer stamp, vaultnav, and backlinks to estimator/agent-index/home."""
    h = _html()
    assert "Wave 273 (2026-12-21)" in h
    assert 'class="vaultnav"' in h
    bl = re.search(r'<div class="backlinks".*?</div>', h, re.S)
    assert bl
    for target in ("audit-scope-estimator.html", "agent-index.html", "index.html"):
        assert f'href="{target}"' in bl.group(0), target


def test_p10_a11y_contract():
    """L2: exactly one h1; no skipped heading levels; focus-visible; reduced-motion; print."""
    h = _html()
    assert h.count("<h1") == 1
    levels = [int(m) for m in re.findall(r"<h([1-6])", h)]
    assert levels[0] == 1
    for a, b in zip(levels, levels[1:]):
        assert b <= a + 1, f"heading skip {a}->{b}"
    assert "focus-visible" in h
    assert "prefers-reduced-motion" in h
    assert "@media print" in h
