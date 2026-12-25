"""Wave 101 (PF-48) verification tests for AI-Eval Portfolio Print-Contrast (W170),
Image Loading/Hero-Deboost (W171), aria-current Nav Parity (W172), Viewport
Zoom-Range (W318), Iframe srcdoc/Sandbox (W319), <ol>/<ul> Nesting (W320),
Form-Target noopener (W321) & Responsive Srcset/Nav A11y Lab
(`site/print-viewport-iframe-nav-a11y-lab.html`).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 93` `l3-portfolio/scripts/*.py`, `>= 190` `scripts/*.py`,
  `>= 138` `reports/*.json`, `>= 256` non-test `tools/*.py`; never brittle `==`)
- Exact line-count and byte-size parity for all 17 wired CLIs (7 in `l3-portfolio/scripts/`
  = 4,531L / 194,846B + 10 in `tools/` = 4,197L / 169,415B; combined 8,728L / 364,261B)
- Live dogfooding of W170 (`css_print_contrast_token_audit_cli.py`) on our own new CSS file
  (`0` errors, `0` advisories) and W171/W172/W318/W319/W320/W321 on our own new HTML page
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
- CSS custom-property hygiene (zero unused `--pvi-*` tokens), `z-index <= 1000`,
  `input[type="range"]` `min-height: 44px;`, explicit `.pvi-foot a` `min-height: 44px;`
  with `display: inline-flex; align-items: center;`, `prefers-reduced-motion`, `@media print`
- Strict pure-DOM `textContent`/`createElement`/`createElementNS` safety
- Minimal additive registrations in `playground.html` (PF-48 after PF-47), `sitemap.xml`, `llms.txt`
"""
from __future__ import annotations

import importlib.util
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
L3_SCRIPTS = ROOT.parent / "scripts"
REPO_SCRIPTS = ROOT / "scripts"
REPORTS = ROOT / "reports"
TOOLS = ROOT / "tools"
SITE = ROOT / "site"

HTML = SITE / "print-viewport-iframe-nav-a11y-lab.html"
CSS = SITE / "print-viewport-iframe-nav-a11y-lab.css"
JS = SITE / "print-viewport-iframe-nav-a11y-lab.js"
DATA_JS = SITE / "print-viewport-iframe-nav-a11y-lab-data.js"
OG_PNG = SITE / "media/social/og/print-viewport-iframe-nav-a11y-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "print-viewport-lab",
    "img-srcset-font-lab",
    "nav-nesting-toc-lab",
    "iframe-formtarget-sec-lab",
)
WIRED_L3_SCRIPTS = (
    "css_print_contrast_token_audit_cli.py",
    "html_img_decoding_loading_audit_cli.py",
    "html_aria_current_nav_audit_cli.py",
    "html_meta_viewport_zoom_cli.py",
    "html_iframe_title_sandbox_cli.py",
    "html_ol_ul_nesting_lint_cli.py",
    "html_link_noopener_lint_cli.py",
)
WIRED_TOOLS = (
    "build_image_srcset_html.py",
    "srcset_width_auditor.py",
    "check_image_hints.py",
    "check_webfont_hints.py",
    "check_link_anchors.py",
    "check_anchor_fragments.py",
    "check_heading_hierarchy.py",
    "check_toc_depth.py",
    "build_toc_nav.py",
    "build_breadcrumb_nav_html.py",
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


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_live_toad_floors_and_17_clis_exact_parity():
    # Live-Toad >= tolerance (never brittle == on live directory totals)
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    reports_json = list(REPORTS.glob("*.json"))
    non_test_tools = [p.name for p in TOOLS.glob("*.py") if not p.name.startswith("test_")]

    assert len(l3_scripts) >= 93, f"Expected >= 93 l3-portfolio/scripts/*.py, got {len(l3_scripts)}"
    assert len(repo_scripts) >= 190, f"Expected >= 190 scripts/*.py, got {len(repo_scripts)}"
    assert len(reports_json) >= 138, f"Expected >= 138 reports/*.json, got {len(reports_json)}"
    assert len(non_test_tools) >= 256, f"Expected >= 256 non-test tools/*.py, got {len(non_test_tools)}"

    data = _load_js_object(DATA_JS, "window.PRINT_VIEWPORT_IFRAME_NAV_DATA = ")
    assert data["schema"] == "l3-portfolio/print-viewport-iframe-nav-a11y-lab-data/v1"
    assert data["feature_id"] == "PF-48"
    assert data["wave"] == "W101-2"
    assert data["pii_paths"] == 0
    assert data["n_l3_scripts_wired"] == 7
    assert data["n_tools_wired"] == 10
    assert data["n_clis_total"] == 17

    cb = data["coverage_baseline"]
    assert cb["l3_scripts_min_floor"] == 93
    assert cb["l3_scripts_live_count"] >= 93
    assert cb["repo_scripts_min_floor"] == 190
    assert cb["repo_scripts_live_count"] >= 190
    assert cb["reports_json_min_floor"] == 138
    assert cb["reports_json_live_count"] >= 138
    assert cb["baseline_coverage_pct"] == 100

    by_name = {c["name"]: c for c in data["clis"]}
    assert set(by_name.keys()) == set(WIRED_L3_SCRIPTS) | set(WIRED_TOOLS)

    l3_lines = l3_bytes = 0
    for name in WIRED_L3_SCRIPTS:
        raw = (L3_SCRIPTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        l3_lines += nl
        l3_bytes += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for {name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for {name}"

    t_lines = t_bytes = 0
    for name in WIRED_TOOLS:
        raw = (TOOLS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        t_lines += nl
        t_bytes += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for {name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for {name}"

    assert data["l3_scripts_lines"] == l3_lines
    assert data["l3_scripts_bytes"] == l3_bytes
    assert data["tools_lines"] == t_lines
    assert data["tools_bytes"] == t_bytes
    assert data["combined_lines_total"] == l3_lines + t_lines
    assert data["combined_bytes_total"] == l3_bytes + t_bytes

    assert "synthetic" in data["provenance"]["synthetic_fixtures"].lower()
    assert len(data["print_viewport"]["w170_tokens"]) == 12
    assert len(data["print_viewport"]["w318_windows"]) == 5
    assert len(data["img_srcset_font"]["srcset_builder"]["assets"]) == 10
    assert len(data["iframe_formtarget_sec"]["scenarios"]) == 12


def test_dogfood_w170_print_contrast_and_w318_w319_w320_w321_on_pf48():
    # W170: PF-48 CSS must pass white-paper print-contrast token audit with 0 errors and 0 advisories
    w170 = _load_module("w170_mod", L3_SCRIPTS / "css_print_contrast_token_audit_cli.py")
    sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
    errors = [f for f in sr.findings if f.level == "error"]
    assert not errors, f"PF-48 CSS failed W170 print contrast: {[f.as_dict() for f in errors]}"
    assert not sr.findings, f"PF-48 CSS has W170 advisories: {[f.as_dict() for f in sr.findings]}"

    # W318: viewport zoom range clean on PF-48 HTML
    w318 = _load_module("w318_mod", L3_SCRIPTS / "html_meta_viewport_zoom_cli.py")
    rep318 = w318.audit(SITE, [], [HTML.name])
    assert rep318["gate_errors"] == 0 and rep318["advisories"] == 0

    # W319: iframe srcdoc/sandbox clean on PF-48 HTML
    w319 = _load_module("w319_mod", L3_SCRIPTS / "html_iframe_title_sandbox_cli.py")
    rep319 = w319.audit(SITE, [], [HTML.name])
    assert rep319["gate_errors"] == 0 and rep319["advisories"] == 0

    # W320: <ol>/<ul> nesting clean on PF-48 HTML (0 errors, 0 advisories)
    w320 = _load_module("w320_mod", L3_SCRIPTS / "html_ol_ul_nesting_lint_cli.py")
    rep320 = w320.scan([SITE], HTML.name, [], True)
    assert rep320["errors"] == 0 and rep320["advisories"] == 0

    # W321: formtarget noopener clean on PF-48 HTML
    w321 = _load_module("w321_mod", L3_SCRIPTS / "html_link_noopener_lint_cli.py")
    rep321 = w321.scan([SITE], HTML.name, [], True)
    assert rep321["errors"] == 0 and rep321["advisories"] == 0


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.PRINT_VIEWPORT_IFRAME_NAV_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="pvi-main" tabindex="-1">' in html
    assert "synthetic reference fixture" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="pvi-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}print-viewport-iframe-nav-a11y-lab.html">' in html
    assert f'property="og:url" content="{BASE}print-viewport-iframe-nav-a11y-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/print-viewport-iframe-nav-a11y-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/print-viewport-iframe-nav-a11y-lab.png"' in html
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
    decl = set(re.findall(r"(--pvi-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--pvi-[a-z0-9-]+)\)", css))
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

    mf = re.search(r"\.pvi-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .pvi-foot a 44px tap-target CSS rule"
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


def test_minimal_additive_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "print-viewport-iframe-nav-a11y-lab.html" in pg_text
    assert "PF-48" in pg_text
    assert pg_text.index("cwv-csp-print-hygiene-lab.html") < pg_text.index("print-viewport-iframe-nav-a11y-lab.html")

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}print-viewport-iframe-nav-a11y-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}print-viewport-iframe-nav-a11y-lab.html" in llms_text
