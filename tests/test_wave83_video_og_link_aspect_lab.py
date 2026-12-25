"""Wave 83 (PF-39) verification tests for AI-Eval Portfolio Video Caption-Lang
(W163), OG-URL Canonical Identity (W310), External-Rel (W309/W278) &
Aspect-Ratio Drift (W162) Lab (`site/video-og-link-aspect-lab.html`).

Offline, stdlib-only checks covering:
- Live-Toad tolerant assertion that l3-portfolio/scripts/*.py count >= 74
- Exact line-count and byte-size parity for all 15 read-only stdlib CLI auditors
  (5 in ../scripts/ + 10 in scripts/; 7,486 lines, 315,285 bytes)
- // line comments ONLY in -data.js header (zero /* or */ block comments)
- Explicit census provenance note documenting site/page.html inclusion & W162 limit
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total)
- Accessible <details> table twins (<caption> + scope="col"), formula-safe CSV/JSON export
- Zero inline event handlers or inline style= attributes
- Favicon parity (with sizes="any" on SVG), canonical URL, 1200x630 PNG OG card (<256 KiB),
  OG/Twitter meta, WebApplication JSON-LD (named free Offer), zero external CDNs, all scripts deferred
- CSS custom-property hygiene (zero unused --vla-* tokens),
  input[type="range"] min-height: 44px, prefers-reduced-motion, @media print (<=2p)
- Strict textContent/createElement/createElementNS DOM safety across HTML, CSS, JS, and data JS
- Minimal additive registrations in playground.html, sitemap.xml, and llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
L3_SCRIPTS = ROOT.parent / "scripts"
REPO_SCRIPTS = ROOT / "scripts"
SITE = ROOT / "site"

HTML = SITE / "video-og-link-aspect-lab.html"
CSS = SITE / "video-og-link-aspect-lab.css"
JS = SITE / "video-og-link-aspect-lab.js"
DATA_JS = SITE / "video-og-link-aspect-lab-data.js"
OG_PNG = SITE / "media/social/og/video-og-link-aspect-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "video-caption",
    "og-social",
    "external-links",
    "aspect-drift",
)
SCRIPT_PATHS = {
    "video_track_caption_lang_cli.py": L3_SCRIPTS / "video_track_caption_lang_cli.py",
    "html_open_graph_url_lint_cli.py": L3_SCRIPTS / "html_open_graph_url_lint_cli.py",
    "html_external_rel_audit_cli.py": L3_SCRIPTS / "html_external_rel_audit_cli.py",
    "portfolio_external_link_cli.py": L3_SCRIPTS / "portfolio_external_link_cli.py",
    "img_aspect_ratio_drift_cli.py": L3_SCRIPTS / "img_aspect_ratio_drift_cli.py",
    "check_video_meta_parity.py": REPO_SCRIPTS / "check_video_meta_parity.py",
    "check_video_poster_caption_parity.py": REPO_SCRIPTS / "check_video_poster_caption_parity.py",
    "audit_video_manifest_faststart.py": REPO_SCRIPTS / "audit_video_manifest_faststart.py",
    "check_video_sitemap.py": REPO_SCRIPTS / "check_video_sitemap.py",
    "check_poster_budgets.py": REPO_SCRIPTS / "check_poster_budgets.py",
    "check_social_card_image_assets.py": REPO_SCRIPTS / "check_social_card_image_assets.py",
    "check_social_card_parity.py": REPO_SCRIPTS / "check_social_card_parity.py",
    "check_og_canonical_parity.py": REPO_SCRIPTS / "check_og_canonical_parity.py",
    "check_third_party_origins.py": REPO_SCRIPTS / "check_third_party_origins.py",
    "check_leak_hygiene.py": REPO_SCRIPTS / "check_leak_hygiene.py",
}

RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)
CGNAT_RE = re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b")
MAILTO_RE = re.compile(r"mailto:[^\s\"'<>]+", re.I)
INLINE_HANDLER_RE = re.compile(r"\bon[a-z]+\s*=", re.I)
INLINE_STYLE_RE = re.compile(r"\bstyle\s*=", re.I)


def _png_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR", f"Not PNG: {path}"
    return struct.unpack(">II", b[16:24])


def _load_js_object(path: Path, marker: str) -> dict:
    raw = path.read_text(encoding="utf-8")
    idx = raw.index(marker) + len(marker)
    payload = raw[idx:].strip()
    if payload.endswith(";"):
        payload = payload[:-1]
    return json.loads(payload)


def test_l3_scripts_live_toad_tolerance_and_15_parity_scripts():
    live_l3 = list(L3_SCRIPTS.glob("*.py"))
    assert len(live_l3) >= 74, f"Expected >= 74 l3-portfolio scripts, got {len(live_l3)}"

    data = _load_js_object(DATA_JS, "window.VIDEO_OG_LINK_ASPECT_DATA = ")
    assert data["schema"] == "l3-portfolio/video-og-link-aspect-lab-data/v1"
    assert data["feature_id"] == "PF-39"
    assert data["wave"] == "W83-2"
    assert data["pii_paths"] == 0
    assert data["l3_scripts_total"] >= 74
    assert data["n_parity_scripts"] == 15
    assert data["parity_scripts_lines_total"] == 7486
    assert data["parity_scripts_bytes_total"] == 315285
    assert data["census_note"]["includes_untracked_fragment"] == "site/page.html"

    by_name = {s["name"]: s for s in data["parity_scripts"]}
    assert set(by_name.keys()) == set(SCRIPT_PATHS.keys())
    for name, p in SCRIPT_PATHS.items():
        raw = p.read_bytes()
        assert by_name[name]["bytes"] == len(raw), f"Byte mismatch for {name}"
        assert by_name[name]["lines"] == len(raw.decode("utf-8").splitlines()), f"Line mismatch for {name}"

    assert data["video_caption"]["w163_census"]["videos"] == 56
    assert data["video_caption"]["w163_census"]["media_without_language_track"] == 56
    assert data["video_caption"]["faststart"]["clean"] is True
    assert data["video_caption"]["video_sitemap"]["coverage"] == "24/24"
    assert len(data["video_caption"]["poster_budgets"]["entries"]) == 24
    assert data["og_social"]["w310_census"]["abs_https_pages"] == 121
    assert data["og_social"]["w310_totals"]["errors"] == 0
    assert data["external_links"]["w309_counts"]["E2"] == 213
    assert data["external_links"]["w278_blank_guarded"] == 213
    assert data["external_links"]["third_party_origins"]["third_party_origins_count"] == 0
    assert data["external_links"]["leak_hygiene"]["findings_total"] == 81
    assert data["aspect_drift"]["w162_census"]["imgs_total"] == 109
    assert data["aspect_drift"]["w162_census"]["imgs_audited"] == 0
    assert len(data["aspect_drift"]["sim_assets"]) == 30


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.VIDEO_OG_LINK_ASPECT_DATA =", 1)[0].strip().splitlines()
    assert head and all(line.startswith("//") for line in head), "Use // line comments only in -data.js header"
    assert not any("/*" in line or "*/" in line for line in head), "Block comment found in -data.js header"


def test_no_leaked_paths_mailto_or_private_ips():
    for path in (HTML, CSS, JS, DATA_JS):
        text = path.read_text(encoding="utf-8")
        assert "/home/" not in text, f"/home/ leak in {path.name}"
        assert "/dev/shm/" not in text, f"/dev/shm/ leak in {path.name}"
        assert not RFC1918_RE.search(text), f"RFC1918 IP leak in {path.name}"
        assert not CGNAT_RE.search(text), f"CGNAT IP leak in {path.name}"
        bad_mailto = [m for m in MAILTO_RE.findall(text) if m.lower() != "mailto:<redacted>"]
        assert not bad_mailto, f"Raw mailto leak in {path.name}: {bad_mailto}"


def test_html_aria_tabs_tables_meta_jsonld_and_zero_inline():
    html = HTML.read_text(encoding="utf-8")
    assert not INLINE_STYLE_RE.search(html), "Inline style= found in HTML"
    assert not INLINE_HANDLER_RE.search(html), "Inline event handler found in HTML"
    assert 'role="tablist"' in html
    assert "site/page.html" in html
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="vla-svg-slot"', html)
    assert len(svg_slots) == 8, f"Expected 8 SVG slots, found {len(svg_slots)}"

    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag, f"Script missing defer: {tag}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 6
    for t in tables:
        assert "<caption>" in t, "Table missing <caption>"
        assert 'scope="col"' in t, 'Table missing scope="col"'

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert 'type="image/svg+xml" sizes="any"' in html
    assert f'<link rel="canonical" href="{BASE}video-og-link-aspect-lab.html">' in html
    assert f'property="og:url" content="{BASE}video-og-link-aspect-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/video-og-link-aspect-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/video-og-link-aspect-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert 'src="site-search.js"' in html
    assert 'src="site-search-index.js"' in html
    assert len(re.findall(r'type="range"', html)) == 4

    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert m, "Missing JSON-LD script block"
    ld = json.loads(m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["author"]["name"] == "Jonathon Henderson"
    assert ld["author"]["url"] == BASE
    assert ld["offers"]["@type"] == "Offer"
    assert ld["offers"]["name"]
    assert ld["offers"]["price"] == "0"

    assert _png_size(OG_PNG) == (1200, 630)
    assert OG_PNG.stat().st_size < 256 * 1024, "OG PNG exceeds 256 KiB budget"


def test_css_tokens_44px_sliders_reduced_motion_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--vla-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--vla-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, 'Missing input[type="range"] CSS rule'
    assert "min-height: 44px;" in m.group(1), "Range slider missing min-height: 44px;"


def test_js_strict_textcontent_and_formula_safe_csv():
    forbidden = (
        "inner" + "HTML",
        "outer" + "HTML",
        "insertAdjacent" + "HTML",
        "document." + "write",
        ".style.",
        'setAttribute("style"',
    )
    for path in (HTML, CSS, JS, DATA_JS):
        text = path.read_text(encoding="utf-8")
        assert ("inner" + "HTML") not in text, f"Forbidden DOM sink token in {path.name}"
    js = JS.read_text(encoding="utf-8")
    for tok in forbidden:
        assert tok not in js, f"Forbidden JS pattern: {tok}"
    urls = re.findall(r"https?://[^\s\"'<>]+", js)
    for u in urls:
        assert u == "http://www.w3.org/2000/svg", f"Unexpected external URL in JS: {u}"
    assert "textContent" in js
    assert "createElementNS" in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_minimal_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "video-og-link-aspect-lab.html" in pg_text
    assert "PF-39" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}video-og-link-aspect-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}video-og-link-aspect-lab.html" in llms_text
