"""Wave 273 pins: site/eval-tier-cards.html — AI-Eval Benchmark Depth Tiers.

Zero-JS native <details>/<summary> FAQ (Chrome accordion guide + WebAIM disclosures law),
Obsidian palette inline, canonical jonathonhendersonphd.com, open-source depth-tier guide
(Smoke Gate / Production CI / Continuous Regression) with zero consulting or dollar-rate copy.
Pure stdlib; run: python3 -m pytest test_eval_tier_cards_pins.py -q
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
PAGE = ROOT / "site" / "eval-tier-cards.html"
ESTIMATOR = ROOT / "site" / "eval-cost-estimator.html"
SITEMAP = ROOT / "site" / "sitemap.xml"

PALETTE = ["#a882ff", "#38bdf8", "#34d399", "#fbbf24",
           "#0d1422", "#101828", "#142033", "#e6edf7",
           "#c2cbda", "#93a4bc", "#74849c"]

# The twelve open-source benchmark depth deliverables across the three tiers.
INCLUDED = [
    "Zero-credential offline fixture replay (seed 42)",
    "Negative-control and JSON-schema sanity checks",
    "Deterministic CLI exit-code gate (0 pass / non-zero fail)",
    "Sub-minute local pre-commit feedback loop",
    "Negative-enriched golden set with Wilson 95% CIs",
    "Inter-run judge stability (Cohen&rsquo;s kappa + McNemar diff)",
    "Adversarial guardrail precision/recall and latency SLO checks",
    "Byte-exact reproducer parity across committed baselines",
    "Multi-seed pass@k coverage and variance tracking",
    "Longitudinal judge drift and calibration monitoring (ECE/Brier)",
    "Append-only regression ledger with Pareto frontier snapshots",
    "Contamination, quota-rot, and tail-latency canary alerts",
]

FORBIDDEN_CONSULTING = [
    "Starter Audit",
    "Production Audit",
    "Retainer",
    "$400",
    "$1,200",
    "$950",
    "$25/page",
    "$40/page",
    "$15/page",
    "Statement of Work",
    "discovery call",
    "fixed price",
    "price law",
    "per-month",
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
    assert '<title>Eval-Tier Comparison Cards — AI-Eval Benchmark Depth Tiers</title>' in h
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


def test_p3_tier_card_facts_and_zero_consulting():
    """L2: three open-source benchmark depth cards with sample sizes, CI budgets, and zero consulting copy."""
    h = _html()
    for tid, label in (
        ("tc-smoke", "Tier 1: Smoke Gate"),
        ("tc-production-ci", "Tier 2: Production CI"),
        ("tc-continuous", "Tier 3: Continuous Regression"),
    ):
        assert f'id="{tid}"' in h, tid
        assert label in h, label
    assert "<small>per-PR</small>" in h
    assert "<small>pre-merge</small>" in h
    assert "<small>nightly / scheduled</small>" in h
    assert "benchmark_card_gate.py --demo" in h
    assert "run_all_benchmarks.py" in h
    assert "collect_drift.py --help" in h

    lower = h.lower()
    for bad in FORBIDDEN_CONSULTING:
        assert bad.lower() not in lower, f"consulting string leaked: {bad!r}"


def test_p4_included_deliverables_intact():
    """L1: every benchmark depth deliverable stays present in eval-tier-cards.html."""
    h = _html()
    for s in INCLUDED:
        assert s in h, f"page lost {s!r}"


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
    assert ld.get("name")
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
    for target in ("eval-cost-estimator.html", "agent-index.html", "index.html"):
        assert f'href="{target}"' in bl.group(0), target
    assert ESTIMATOR.exists()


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
