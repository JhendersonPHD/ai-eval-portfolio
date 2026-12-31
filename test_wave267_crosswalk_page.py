"""Wave 267 — phd-grant-eval-crosswalk.html pins (L1-L9).

Obsidian-styled standalone crosswalk page: shell/canonical law, zero-CDN
law, crosswalk structure law (10 mapped rows), internal-link resolution
law, Obsidian vocabulary law, asset-auditor compatibility law, inline
filter-script law, sitemap-registration law, landmark law (W3C APG).
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "phd-grant-eval-crosswalk.html"
HTML = PAGE.read_text(encoding="utf-8")


# L1 — shell law: doctype, lang, theme, canonical, meta block
def test_l1_shell_law():
    assert HTML.startswith("<!DOCTYPE html>")
    assert '<html lang="en" data-theme="dark">' in HTML
    assert '<link rel="canonical" href="https://jonathonhendersonphd.com/phd-grant-eval-crosswalk.html">' in HTML
    assert "<title>Grant Rigor → AI Eval Controls — An Obsidian-Style Crosswalk</title>" in HTML
    for prop in ("og:title", "og:description", "og:url", "og:image", "twitter:card"):
        assert f'meta property="{prop}"' in HTML or f'meta name="{prop}"' in HTML, prop
    assert '<meta name="description"' in HTML


# L2 — zero-CDN law: only relative or own-domain links, inline scripts only
def test_l2_zero_cdn_law():
    for href in re.findall(r'<link[^>]*href="([^"]+)"', HTML):
        if href.startswith("http"):
            assert href.startswith("https://jonathonhendersonphd.com/"), href
        else:
            assert not href.startswith("//"), href
            assert (SITE / href).is_file(), href
    assert re.findall(r'<script[^>]*src="([^"]*)"', HTML) == []
    for banned in ("fonts.googleapis", "cdn.", "unpkg", "jsdelivr", "@import"):
        assert banned not in HTML, banned


# L3 — crosswalk structure law: 10 mapped rows, 4 callouts, frontmatter
def test_l3_structure_law():
    rows = re.findall(r'<tr data-tags="[^"]+">', HTML)
    assert len(rows) == 10
    for cls in ("cw-grant", "cw-arrow", "cw-eval", "cw-note"):
        assert HTML.count(f'class="{cls}"') == 10, cls
    assert HTML.count('class="callout') >= 4
    assert 'class="frontmatter"' in HTML
    assert HTML.count('class="cw-tag"') >= 5


# L4 — internal-link law: every relative .html href exists on disk
def test_l4_internal_link_law():
    rels = re.findall(r'href="([^"h#][^"]*\.html)"', HTML)
    assert len(rels) >= 10, rels
    for name in rels:
        assert (SITE / name).is_file(), name


# L5 — Obsidian vocabulary law: frontmatter, callout kinds, wikilinks, tags
def test_l5_obsidian_vocabulary_law():
    for kind in ("callout info", "callout tip", "callout warning"):
        assert kind in HTML, kind
    assert HTML.count('class="wl"') >= 8
    for token in ("[!info]", "[!tip]", "[!warning]", "[!abstract]"):
        assert token in HTML, token
    for tr in re.findall(r'<tr data-tags="([^"]+)">', HTML):
        assert tr.strip(), tr


# L6 — asset-auditor compatibility law: check_asset_refs exits 0 with the page
def test_l6_asset_auditor_law():
    r = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_asset_refs.py")],
        capture_output=True, text=True, cwd=str(REPO),
    )
    assert r.returncode == 0, r.stdout[-400:] + r.stderr[-400:]


# L7 — inline filter-script law: search input + tag buttons wired, no external JS
def test_l7_filter_script_law():
    assert "<script>" in HTML
    for token in ("cw-filter", "cw-count", "cw-hidden", "aria-pressed", "addEventListener"):
        assert token in HTML, token
    assert HTML.count("<script>") == 1
    assert HTML.count("<script") == HTML.count("</script>")
    assert not re.search(r"<script[^>]*\bsrc=", HTML)


# L8 — sitemap law: page registered, header count coherent
def test_l8_sitemap_law():
    sm = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    assert "<loc>https://jonathonhendersonphd.com/phd-grant-eval-crosswalk.html</loc>" in sm
    assert sm.count("<loc>") >= 51


# L9 — landmark law: exactly one main + an aria-labelled nav (W3C APG)
def test_l9_landmark_law():
    assert '<main class="wrap">' in HTML
    assert HTML.count("<main") == HTML.count("</main>") == 1
    assert re.search(r'<nav[^>]*aria-label="[^"]+"[^>]*>', HTML)
    assert HTML.count("<nav") == HTML.count("</nav>") == 1
