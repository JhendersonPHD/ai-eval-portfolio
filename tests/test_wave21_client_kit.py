"""Wave 21 (PF-8) verification tests for Executive Client & Recruiter Conversion Kit.

Offline, stdlib-only checks covering:
- HTML structure, canonical URL, single H1, meta description length band (70-160)
- Complete OG/Twitter meta + 1200x630 PNG OG card + favicon.ico / favicon.svg parity
- Zero external CDNs/fonts/network URLs & zero raw RFC1918 private LAN IPs
- All curated case-study, playground, video poster, and handoff links exist on disk
- Non-clickable data-owner-url placeholders preserved (no fabricated LinkedIn/scheduling URLs)
- CSS custom-property hygiene, @media print 2-page brief, prefers-reduced-motion, >=44px taps
- JS hash routing (#role=...&risk=...), keyboard nav, 8-point diagnostic, print sync
- index.html cross-link (without modifying og:image / twitter:image), sitemap.xml & llms.txt registration
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "client-kit.html"
CSS = SITE / "client-kit.css"
JS = SITE / "client-kit.js"
OG_PNG = SITE / "media/social/og/client-kit.png"
INDEX = SITE / "index.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)


def _png_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR", f"Not PNG: {path}"
    return struct.unpack(">II", b[16:24])


def test_html_head_og_favicons_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1

    desc_m = re.search(r'<meta name="description" content="([^"]+)"', text)
    assert desc_m, "Missing meta description"
    assert 70 <= len(desc_m.group(1)) <= 160, f"Description length out of band: {len(desc_m.group(1))}"

    assert f'<link rel="canonical" href="{BASE}client-kit.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/client-kit.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/client-kit.png">' in text
    assert '<meta property="og:image:width" content="1200">' in text
    assert '<meta property="og:image:height" content="630">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}client-kit.html"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"Raw RFC1918 IP found in {path.name}"


def test_owner_url_placeholders_and_no_fabricated_urls():
    html = HTML.read_text(encoding="utf-8")
    assert 'data-owner-url=""' in html
    assert 'data-owner-label="LinkedIn"' in html
    assert 'data-owner-label="Book a 20-min call"' in html
    assert 'aria-disabled="true"' in html
    for forbidden in ("calendly.com", "cal.com", "linkedin.com/in/"):
        assert forbidden not in html.lower(), f"Unexpected external placeholder URL: {forbidden}"
        assert forbidden not in JS.read_text(encoding="utf-8").lower()


def test_playlist_diagnostic_and_local_targets_exist():
    html = HTML.read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8")

    # Roles & risks
    for role in ("hiring-manager", "vp-eng", "safety-lead", "startup"):
        assert f'data-role-id="{role}"' in html
        assert f'id: "{role}"' in js
    for risk in ("judge-drift", "injection-rag", "cua-grounding", "routing-latency", "reward-hacking"):
        assert f'data-risk-id="{risk}"' in html
        assert f'id: "{risk}"' in js

    # Every href and poster referenced in JS resolves to a real file in site/
    hrefs = set(re.findall(r'href:\s*"([^"#?]+)', js))
    assert len(hrefs) >= 20
    for rel in sorted(hrefs):
        assert (SITE / rel).is_file(), f"Missing target file referenced in JS: site/{rel}"

    posters = set(re.findall(r'poster:\s*"([^"]+)"', js))
    assert len(posters) == 5
    for rel in sorted(posters):
        assert (SITE / rel).is_file(), f"Missing video poster referenced in JS: site/{rel}"

    # Verify video slugs exist inside site/videos.html catalog JSON
    videos_html = (SITE / "videos.html").read_text(encoding="utf-8")
    slugs = set(re.findall(r'slug:\s*"([^"]+)"', js))
    assert len(slugs) == 5
    for slug in sorted(slugs):
        assert f'"slug":"{slug}"' in videos_html, f"Video slug missing from videos.html: {slug}"

    # Required handoff links and interactive controls
    assert 'id="ck-sow-handoff"' in html
    assert 'id="ck-est-handoff"' in html
    assert "eval-reproduction-guide.html?" in js
    assert "oss-tools-hub.html#" in js
    assert "window.print()" in js
    assert "buildShareHash" in js and "parseHash" in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "http://www.w3.org/2000/svg" in js
    assert "ck-meter-title" in js

    # Zero unexpected URLs in JS
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {BASE, "http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"


def test_css_tokens_reduced_motion_tap_targets_and_print():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "break-before: page" in css
    assert "table-layout: fixed" in css
    assert "min-height: 44px" in css

    # Palette parity with videos-hub.css / benchmark-playgrounds.css
    for token_val in ("#07090e", "#0e131c", "#eef2f8", "#3ee0a8", "#3ad6f2", "#f7b955"):
        assert token_val in css, f"Missing Obsidian palette token value: {token_val}"

    declared = set(re.findall(r"(--ck-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--ck-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"


def test_index_crosslink_sitemap_and_llms():
    idx = INDEX.read_text(encoding="utf-8")
    assert 'href="client-kit.html">Client &amp; Recruiter Kit</a>' in idx
    assert f'<meta property="og:image" content="{BASE}media/social/og/index.png">' in idx
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/index.png">' in idx

    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text for el in root.findall("sm:url/sm:loc", ns)}
    assert f"{BASE}client-kit.html" in locs

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}client-kit.html" in llms
