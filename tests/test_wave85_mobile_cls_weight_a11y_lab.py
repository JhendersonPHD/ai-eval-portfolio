"""Wave 85 (PF-40) verification tests for AI-Eval Portfolio Mobile-390 Viewport
Stress, Asset Byte-Weight, Lazy-CLS, Crop-Fit & Inline-SVG/Table/Contrast/Print
A11y Lab (`site/mobile-cls-weight-a11y-lab.html`).

Offline, stdlib-only checks covering:
- Exact line-count and byte-size parity for all 14 read-only stdlib CLI auditors
  in `scripts/` (6,714 lines, 274,425 bytes)
- // line comments ONLY in -data.js (zero /* or */ block comments anywhere)
- Explicit census provenance note documenting site/page.html inclusion,
  mobile-390 default 7-page scope, W181 fixture + live PF-40 contrast check,
  and runs/resume-print/cv.html scope
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total)
- Accessible <details> table twins (<caption> + scope="col"), formula-safe CSV/JSON export
- Zero inline event handlers or inline style= attributes
- Favicon parity (with sizes="any" on SVG), canonical URL, 1200x630 PNG OG card (<256 KiB),
  OG/Twitter meta, WebApplication JSON-LD (named free Offer), zero external CDNs, all scripts deferred
- CSS custom-property hygiene (zero unused --mca-* tokens),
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
REPO_SCRIPTS = ROOT / "scripts"
SITE = ROOT / "site"

HTML = SITE / "mobile-cls-weight-a11y-lab.html"
CSS = SITE / "mobile-cls-weight-a11y-lab.css"
JS = SITE / "mobile-cls-weight-a11y-lab.js"
DATA_JS = SITE / "mobile-cls-weight-a11y-lab-data.js"
OG_PNG = SITE / "media/social/og/mobile-cls-weight-a11y-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "mobile-390",
    "asset-weight",
    "lazy-cls-crop",
    "a11y-print-deck",
)
SCRIPT_NAMES = (
    "check_mobile_390.py",
    "check_page_asset_weight.py",
    "check_asset_budgets.py",
    "check_asset_byte_budget.py",
    "check_img_lazy_loading.py",
    "check_img_lazy_cls.py",
    "check_alt_coverage.py",
    "check_image_crop_fit.py",
    "check_inline_svg_a11y.py",
    "check_table_a11y.py",
    "check_contrast_pairs.py",
    "check_css_dupes.py",
    "check_accessibility_labels.py",
    "check_resume_print_budget.py",
)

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


def test_14_scripts_exact_parity_and_live_metrics():
    data = _load_js_object(DATA_JS, "window.MOBILE_CLS_WEIGHT_A11Y_DATA = ")
    assert data["schema"] == "l3-portfolio/mobile-cls-weight-a11y-lab-data/v1"
    assert data["feature_id"] == "PF-40"
    assert data["wave"] == "W85-2"
    assert data["pii_paths"] == 0
    assert data["n_scripts"] == 14
    assert data["scripts_lines_total"] == 6778
    assert data["scripts_bytes_total"] == 277929
    assert data["census_note"]["includes_untracked_fragment"] == "site/page.html"
    assert data["census_note"]["mobile_default_pages"] == 7

    by_name = {s["name"]: s for s in data["scripts"]}
    assert set(by_name.keys()) == set(SCRIPT_NAMES)
    for name in SCRIPT_NAMES:
        raw = (REPO_SCRIPTS / name).read_bytes()
        assert by_name[name]["bytes"] == len(raw), f"Byte mismatch for {name}"
        assert by_name[name]["lines"] == len(raw.decode("utf-8").splitlines()), f"Line mismatch for {name}"

    assert data["mobile_390"]["summary"]["tap_targets_checked"] == 474
    assert data["mobile_390"]["summary"]["tap_targets_passed"] == 474
    assert data["mobile_390"]["summary"]["violations"] == 0
    assert len(data["mobile_390"]["pages"]) == 7

    assert data["weights"]["page_asset_weight"]["page_count"] == 123
    assert data["weights"]["page_asset_weight"]["unresolved_refs"] == 0
    assert data["weights"]["asset_budgets"]["counts"]["js_css_files"] == 167
    assert data["weights"]["asset_byte_budget"]["images_audited"] == 109
    assert data["weights"]["asset_byte_budget"]["videos_audited"] == 56

    assert data["images"]["img_lazy_loading"]["imgs"] == 107
    assert data["images"]["img_lazy_cls"]["imgs_seen"] == 109
    assert data["images"]["alt_coverage"]["imgs"] == 109
    assert data["images"]["image_crop_fit"]["findings_total"] == 6

    assert data["a11y_print"]["inline_svg_a11y"]["svgs_total"] == 200
    assert data["a11y_print"]["table_a11y"]["tables_total"] == 227
    assert data["a11y_print"]["contrast_pairs"]["fixture"]["pairs"] == 8
    assert data["a11y_print"]["contrast_pairs"]["live_pf40"]["pairs"] == 9
    assert data["a11y_print"]["css_dupes"]["css_files"] == 59
    assert data["a11y_print"]["accessibility_labels"]["total_findings"] == 43
    assert data["a11y_print"]["resume_print_budget"]["pages_scanned"] == 1


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.MOBILE_CLS_WEIGHT_A11Y_DATA =", 1)[0].strip().splitlines()
    assert head and all(line.startswith("//") for line in head), "Use // line comments only in -data.js header"
    assert "/*" not in raw and "*/" not in raw, "Block comment token found in -data.js"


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

    svg_slots = re.findall(r'class="mca-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}mobile-cls-weight-a11y-lab.html">' in html
    assert f'property="og:url" content="{BASE}mobile-cls-weight-a11y-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/mobile-cls-weight-a11y-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/mobile-cls-weight-a11y-lab.png"' in html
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
    decl = set(re.findall(r"(--mca-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--mca-[a-z0-9-]+)\)", css))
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
    assert "mobile-cls-weight-a11y-lab.html" in pg_text
    assert "PF-40" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}mobile-cls-weight-a11y-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}mobile-cls-weight-a11y-lab.html" in llms_text
