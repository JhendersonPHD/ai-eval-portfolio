"""Wave 99 (PF-47) verification tests for AI-Eval Portfolio Core Web Vitals,
CSP/Security-Headers, Print-Media, Contrast/Focus & VTT/SEO Hygiene Lab
(`site/cwv-csp-print-hygiene-lab.html`) + Cmd/Ctrl+K Search Sync (`100 -> 103`).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 256` non-test `tools/*.py`, never brittle `==`)
- Exact line-count and byte-size parity for all 18 wired `tools/*.py` files (8,674L / 358,322B)
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/` block comments)
- Honest provenance distinguishing live disk/site scans vs synthetic fixtures
- Zero `/home/`, `/dev/shm/`, raw `mailto:`, RFC1918, or CGNAT IP leaks
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total,
  all 8 wired with `<title>`/`<desc id>` via `aria-labelledby`/`aria-describedby`)
- Accessible `<details>` table twins (`<caption>` + `scope="col"`), formula-safe CSV/JSON export
- Zero inline event handlers or inline `style=` attributes
- Clean SERP title (<=60c) & description (<=160c) parity, favicon parity, canonical URL,
  `1200x630` PNG OG card (`< 256 KiB`), OG/Twitter meta, `WebApplication` JSON-LD,
  zero external CDNs, all 4 `<script src=...>` tags deferred
- CSS custom-property hygiene (zero unused `--ccp-*` tokens), `z-index <= 1000`,
  `input[type="range"]` `min-height: 44px;`, explicit `.ccp-foot a` `min-height: 44px;`
  with `display: inline-flex; align-items: center;`, `prefers-reduced-motion`, `@media print`
- Strict pure-DOM `textContent`/`createElement`/`createElementNS` safety
- Cmd/Ctrl+K `site-search-index.js` `100 -> 103` sync covering PF-45, PF-46, PF-47
- Minimal additive registrations in `print-checklist.html`, `index.html`, `audit.html`,
  `playground.html` (PF-47 after PF-46), `sitemap.xml`, `llms.txt`
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
SITE = ROOT / "site"

HTML = SITE / "cwv-csp-print-hygiene-lab.html"
CSS = SITE / "cwv-csp-print-hygiene-lab.css"
JS = SITE / "cwv-csp-print-hygiene-lab.js"
DATA_JS = SITE / "cwv-csp-print-hygiene-lab-data.js"
OG_PNG = SITE / "media/social/og/cwv-csp-print-hygiene-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "cwv-svg-font-lab",
    "csp-headers-robots-lab",
    "print-motion-contrast-focus-lab",
    "vtt-manifest-read-trend-lab",
)
WIRED_TOOLS = (
    "build_csp_policy.py",
    "check_security_headers.py",
    "cwv_budget_scorecard_html.py",
    "core_web_vitals_budget_md.py",
    "check_print_media_rules.py",
    "check_reduced_motion.py",
    "check_chart_palette_contrast.py",
    "check_color_contrast.py",
    "check_focus_order.py",
    "focus_outline_verifier.py",
    "check_inline_svg_budget.py",
    "check_preload_font_budget.py",
    "check_robots_crawl_traps.py",
    "check_vtt_syntax.py",
    "check_webmanifest_consistency.py",
    "check_reading_level_score.py",
    "latency_tail_regression_diff_card_html.py",
    "pass_rate_trend_sparkline_card_html.py",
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


def test_live_toad_tools_floor_and_18_tools_exact_parity():
    # Live-Toad >= tolerance (never brittle == on live directory totals)
    non_test_tools = [p.name for p in TOOLS.glob("*.py") if not p.name.startswith("test_")]
    assert len(non_test_tools) >= 256, f"Expected >= 256 non-test tools/*.py, got {len(non_test_tools)}"

    for name in WIRED_TOOLS:
        assert name in non_test_tools, f"Missing {name} in tools/"

    data = _load_js_object(DATA_JS, "window.CWV_CSP_PRINT_HYGIENE_DATA = ")
    assert data["schema"] == "l3-portfolio/cwv-csp-print-hygiene-lab-data/v1"
    assert data["feature_id"] == "PF-47"
    assert data["wave"] == "W99-2"
    assert data["pii_paths"] == 0
    assert data["n_tools_wired"] == 18
    assert data["coverage_baseline"]["tools_py_min_floor"] == 256
    assert data["coverage_baseline"]["tools_py_live_non_test"] >= 256
    assert data["coverage_baseline"]["wired_tools_count"] == 18
    assert data["coverage_baseline"]["cmd_k_entries_after"] == 103

    by_name = {t["name"]: t for t in data["tools"]}
    assert set(by_name.keys()) == set(WIRED_TOOLS)

    sum_lines = 0
    sum_bytes = 0
    for name in WIRED_TOOLS:
        raw = (TOOLS / name).read_bytes()
        nlines = len(raw.decode("utf-8").splitlines())
        nbytes = len(raw)
        sum_lines += nlines
        sum_bytes += nbytes
        assert by_name[name]["bytes"] == nbytes, f"Byte mismatch for {name}"
        assert by_name[name]["lines"] == nlines, f"Line mismatch for {name}"

    assert data["tools_lines_total"] == sum_lines
    assert data["tools_bytes_total"] == sum_bytes

    # Verify core view metrics & honest provenance
    assert "synthetic" in data["provenance"]["synthetic_fixtures"].lower()
    assert len(data["cwv_svg_font"]["snapshots"]) == 3
    assert len(data["cwv_svg_font"]["inline_svg_budget"]["findings_list"]) == 8
    assert data["cwv_svg_font"]["preload_font_live"]["pages_scanned"] == 130
    assert data["csp_headers_robots"]["csp_policy"]["directives_count"] == 12
    assert len(data["csp_headers_robots"]["security_headers"]["profiles"]) == 10
    assert len(data["csp_headers_robots"]["robots_crawl_traps"]["drafts"]) == 4
    assert len(data["print_motion_contrast_focus"]["contrast_pairs"]) == 11
    assert data["print_motion_contrast_focus"]["focus_outline"]["total_rules"] == 10
    assert len(data["vtt_manifest_read_trend"]["latency_tail"]["rows"]) == 6
    assert len(data["vtt_manifest_read_trend"]["pass_rate_trend"]["runs"]) == 8


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.CWV_CSP_PRINT_HYGIENE_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="ccp-main" tabindex="-1">' in html
    assert "synthetic reference fixture" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="ccp-svg-slot"', html)
    assert len(svg_slots) == 8, f"Expected 8 SVG slots, found {len(svg_slots)}"

    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag, f"Script missing defer: {tag}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 10
    for t in tables:
        assert "<caption>" in t, "Table missing <caption>"
        assert 'scope="col"' in t, 'Table missing scope="col"'

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert 'type="image/svg+xml" sizes="any"' in html
    assert f'<link rel="canonical" href="{BASE}cwv-csp-print-hygiene-lab.html">' in html
    assert f'property="og:url" content="{BASE}cwv-csp-print-hygiene-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/cwv-csp-print-hygiene-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/cwv-csp-print-hygiene-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert 'src="site-search.js"' in html
    assert 'src="site-search-index.js"' in html
    assert len(re.findall(r'type="range"', html)) == 4

    tm = re.search(r"<title>(.*?)</title>", html)
    assert tm, "Missing <title>"
    title_plain = tm.group(1).replace("&amp;", "&")
    assert 15 <= len(title_plain) <= 60, f"Title length out of SERP bounds: {len(title_plain)}"
    dm = re.search(r'<meta name="description" content="([^"]+)"', html)
    ogdm = re.search(r'<meta property="og:description" content="([^"]+)"', html)
    assert dm and ogdm
    desc_plain = dm.group(1).replace("&amp;", "&")
    assert 50 <= len(desc_plain) <= 160, f"Description length out of SERP bounds: {len(desc_plain)}"
    assert dm.group(1) == ogdm.group(1), "og:description must match meta description"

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


def test_css_tokens_44px_sliders_footer_links_zindex_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--ccp-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--ccp-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    zvals = [int(z) for z in re.findall(r"z-index\s*:\s*([0-9]+)", css)]
    assert zvals and all(z <= 1000 for z in zvals), f"z-index exceeds 1000 ceiling: {zvals}"

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, 'Missing input[type="range"] CSS rule'
    assert "min-height: 44px;" in m.group(1), "Range slider missing min-height: 44px;"

    mf = re.search(r"\.ccp-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .ccp-foot a 44px tap-target CSS rule"
    assert "min-height: 44px;" in mf.group(1), "Footer links missing min-height: 44px;"
    assert "display: inline-flex;" in mf.group(1), "Footer links missing display: inline-flex;"
    assert "align-items: center;" in mf.group(1), "Footer links missing align-items: center;"


def test_js_strict_textcontent_svg_a11y_and_formula_safe_csv():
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
    assert "aria-labelledby" in js and "aria-describedby" in js
    svg_ids = re.findall(r'"(svg-[a-z0-9-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_cmd_k_sync_103_and_all_7_additive_registrations():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 103, "index shrank below the W99 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for needed in (
        "svg-picture-zindex-a11y-lab.html",
        "calibration-pareto-safety-eval-lab.html",
        "cwv-csp-print-hygiene-lab.html",
    ):
        assert needed in hrefs, f"Missing {needed} in site-search-index.js"

    pc_text = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for tok in ("PF-45", "PF-46", "PF-47", "cwv-csp-print-hygiene-lab.html"):
        assert tok in pc_text, f"Missing {tok} in print-checklist.html"
    assert "min-height:44px" in pc_text.replace(" ", "")

    idx_html = INDEX_HTML.read_text(encoding="utf-8")
    for href in (
        "svg-picture-zindex-a11y-lab.html",
        "calibration-pareto-safety-eval-lab.html",
        "cwv-csp-print-hygiene-lab.html",
    ):
        assert f'href="{href}"' in idx_html, f"Missing {href} in index.html"
    assert idx_html.count('data-owner-url=""') >= 2

    aud_html = AUDIT_HTML.read_text(encoding="utf-8")
    for href in (
        "svg-picture-zindex-a11y-lab.html",
        "calibration-pareto-safety-eval-lab.html",
        "cwv-csp-print-hygiene-lab.html",
    ):
        assert f'href="{href}"' in aud_html, f"Missing {href} in audit.html"

    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "cwv-csp-print-hygiene-lab.html" in pg_text
    assert "PF-47" in pg_text
    assert pg_text.index("calibration-pareto-safety-eval-lab.html") < pg_text.index("cwv-csp-print-hygiene-lab.html")

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}cwv-csp-print-hygiene-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}cwv-csp-print-hygiene-lab.html" in llms_text
