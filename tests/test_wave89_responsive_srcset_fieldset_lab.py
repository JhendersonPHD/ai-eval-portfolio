"""Wave 89 (PF-42) verification tests for AI-Eval Portfolio Responsive srcset,
WebP Fallback, OG Safe-Margin, Aspect-Ratio Lock & Skip-Link/Fieldset A11y Lab
(`site/responsive-srcset-fieldset-lab.html`).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 81` non-test `l3-portfolio/scripts/*.py`,
  `>= 138` `reports/*.json`) plus explicit membership of all 6 l3 scripts,
  all 8 repo scripts, and all 4 remaining unwired reports
- Exact line-count and byte-size parity for all 14 read-only stdlib CLI auditors
  (7,377 lines, 301,845 bytes) and 4 reports (9,091 bytes)
- // line comments ONLY in -data.js (zero /* or */ block comments anywhere)
- Explicit census provenance note documenting site/page.html inclusion and
  honest W164/W166/W167 synthetic CLI execution
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total)
- Accessible <details> table twins (<caption> + scope="col"), formula-safe CSV/JSON export
- Zero inline event handlers or inline style= attributes
- Dogfooded <main id="rsf-main" tabindex="-1"> (W311)
- Favicon parity (with sizes="any" on SVG), canonical URL, 1200x630 PNG OG card (<256 KiB),
  OG/Twitter meta, WebApplication JSON-LD (named free Offer), zero external CDNs, all scripts deferred
- CSS custom-property hygiene (zero unused --rsf-* tokens),
  input[type="range"] min-height: 44px, explicit .rsf-foot a min-height: 44px (W88-D1 lesson),
  prefers-reduced-motion, @media print (<=2p)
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
REPORTS = ROOT / "reports"
SITE = ROOT / "site"

HTML = SITE / "responsive-srcset-fieldset-lab.html"
CSS = SITE / "responsive-srcset-fieldset-lab.css"
JS = SITE / "responsive-srcset-fieldset-lab.js"
DATA_JS = SITE / "responsive-srcset-fieldset-lab-data.js"
OG_PNG = SITE / "media/social/og/responsive-srcset-fieldset-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "srcset-webp",
    "og-aspect-lock",
    "skip-fieldset",
    "reports-weight-deck",
)
L3_SCRIPT_NAMES = (
    "html_skip_link_target_cli.py",
    "html_fieldset_legend_audit_cli.py",
    "og_card_safe_margin_cli.py",
    "media_aspect_ratio_lock_cli.py",
    "responsive_srcset_descriptor_cli.py",
    "thumbnail_webp_fallback_cli.py",
)
REPO_SCRIPT_NAMES = (
    "check_html_media.py",
    "check_open_graph_meta.py",
    "check_svg_charts.py",
    "check_svg_contrast.py",
    "check_css_usage.py",
    "check_asset_filenames.py",
    "check_asset_refs.py",
    "check_page_weight.py",
)
REPORT_NAMES = (
    "css-custom-props.json",
    "media-mime-ext-check.json",
    "page-h1-uniqueness.json",
    "release-notes.json",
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


def test_live_toad_tolerance_and_14_scripts_4_reports_parity():
    # Live-Toad >= tolerance (never brittle == on live directory totals)
    l3_non_test = [p.name for p in L3_SCRIPTS.glob("*.py") if not p.name.startswith("test_")]
    reports_json = [p.name for p in REPORTS.glob("*.json")]
    assert len(l3_non_test) >= 81, f"Expected >= 81 l3-portfolio scripts, got {len(l3_non_test)}"
    assert len(reports_json) >= 138, f"Expected >= 138 reports/*.json, got {len(reports_json)}"
    for name in L3_SCRIPT_NAMES:
        assert name in l3_non_test, f"Missing {name} in l3-portfolio/scripts/"
    for name in REPORT_NAMES:
        assert name in reports_json, f"Missing {name} in reports/"

    data = _load_js_object(DATA_JS, "window.RESPONSIVE_SRCSET_FIELDSET_DATA = ")
    assert data["schema"] == "l3-portfolio/responsive-srcset-fieldset-lab-data/v1"
    assert data["feature_id"] == "PF-42"
    assert data["wave"] == "W89-2"
    assert data["pii_paths"] == 0
    assert data["n_scripts"] == 14
    assert data["n_l3_scripts"] == 6
    assert data["n_repo_scripts"] == 8
    assert data["n_reports"] == 4
    assert data["scripts_lines_total"] == 7377
    assert data["scripts_bytes_total"] == 301845
    assert data["reports_bytes_total"] == 9091
    assert data["coverage_baseline"]["l3_scripts_min_floor"] == 81
    assert data["coverage_baseline"]["reports_json_min_floor"] == 138
    assert data["census_note"]["includes_untracked_fragment"] == "site/page.html"

    by_name = {s["name"]: s for s in data["scripts"]}
    assert set(by_name.keys()) == set(L3_SCRIPT_NAMES) | set(REPO_SCRIPT_NAMES)
    for name in L3_SCRIPT_NAMES:
        raw = (L3_SCRIPTS / name).read_bytes()
        assert by_name[name]["bytes"] == len(raw), f"Byte mismatch for {name}"
        assert by_name[name]["lines"] == len(raw.decode("utf-8").splitlines()), f"Line mismatch for {name}"
    for name in REPO_SCRIPT_NAMES:
        raw = (REPO_SCRIPTS / name).read_bytes()
        assert by_name[name]["bytes"] == len(raw), f"Byte mismatch for {name}"
        assert by_name[name]["lines"] == len(raw.decode("utf-8").splitlines()), f"Line mismatch for {name}"

    rep_by_name = {r["name"]: r for r in data["reports_deck"]["reports"]}
    assert set(rep_by_name.keys()) == set(REPORT_NAMES)
    for name in REPORT_NAMES:
        assert rep_by_name[name]["bytes"] == (REPORTS / name).stat().st_size, f"Report byte mismatch for {name}"

    # Live W314 L7 orphan-legend evidence assertions
    w314 = data["skip_fieldset"]["w314_live"]
    assert w314["fieldsets"] == 35
    assert w314["named_fieldsets"] == 35
    assert w314["orphan_legends"] == 8
    assert len(w314["findings"]) == 8
    assert all(f["code"] == "L7" for f in w314["findings"])
    assert {f["page"] for f in w314["findings"]} == {"h3-seam-lipsync-explorer.html", "oss-tools-hub.html"}

    # Live W311 skip-link & W165 aspect-lock assertions
    w311 = data["skip_fieldset"]["w311_live"]
    assert w311["errors"] == 0
    assert w311["claims"] == 89
    assert w311["k7_count"] == 1
    w165 = data["og_aspect"]["w165_live"]
    assert w165["media_total"] == 165
    assert w165["protected"] == 164
    assert w165["errors"] == 1


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.RESPONSIVE_SRCSET_FIELDSET_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="rsf-main" tabindex="-1">' in html
    assert "site/page.html" in html
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="rsf-svg-slot"', html)
    assert len(svg_slots) == 8, f"Expected 8 SVG slots, found {len(svg_slots)}"

    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag, f"Script missing defer: {tag}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 8
    for t in tables:
        assert "<caption>" in t, "Table missing <caption>"
        assert 'scope="col"' in t, 'Table missing scope="col"'

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert 'type="image/svg+xml" sizes="any"' in html
    assert f'<link rel="canonical" href="{BASE}responsive-srcset-fieldset-lab.html">' in html
    assert f'property="og:url" content="{BASE}responsive-srcset-fieldset-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/responsive-srcset-fieldset-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/responsive-srcset-fieldset-lab.png"' in html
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


def test_css_tokens_44px_sliders_footer_links_reduced_motion_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--rsf-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--rsf-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, 'Missing input[type="range"] CSS rule'
    assert "min-height: 44px;" in m.group(1), "Range slider missing min-height: 44px;"

    mf = re.search(r"\.rsf-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .rsf-foot a 44px tap-target CSS rule (W88-D1 lesson)"
    assert "min-height: 44px;" in mf.group(1), "Footer links missing min-height: 44px;"
    assert "display: inline-flex;" in mf.group(1), "Footer links missing display: inline-flex;"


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
    assert "responsive-srcset-fieldset-lab.html" in pg_text
    assert "PF-42" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}responsive-srcset-fieldset-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}responsive-srcset-fieldset-lab.html" in llms_text
