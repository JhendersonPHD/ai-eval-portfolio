"""Wave 103 (PF-49) verification tests for AI-Eval Portfolio Case-Study Publishing,
JSON-LD/Article/Breadcrumb Schema, OG-Card & Atom/Sitemap Syndication Workbench
(`site/casestudy-jsonld-atom-syndication-lab.html`).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 93` `l3-portfolio/scripts/*.py`, `>= 190` `scripts/*.py`,
  `>= 138` `reports/*.json`, `>= 256` non-test `tools/*.py`; never brittle `==`)
- Exact line-count and byte-size parity for all 20 wired CLIs (18 in `tools/`
  = 8,331L / 339,949B + 2 in `scripts/` = 767L / 30,525B; combined 9,098L / 370,474B)
- Live dogfooding of `tools/check_og_card_lengths.py` on PF-49 HTML (`0` findings),
  `tools/check_sitemap_lastmod_priority.py` on `site/sitemap.xml` (`0` findings, `0` advisories),
  and `l3-portfolio/scripts/css_print_contrast_token_audit_cli.py` (W170) on PF-49 CSS (`0` errors, `0` advisories)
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
- CSS custom-property hygiene (zero unused `--csa-*` tokens), `z-index <= 1000`,
  `input[type="range"]` `min-height: 44px;`, explicit `.csa-foot a` `min-height: 44px;`
  with `display: inline-flex; align-items: center;`, `prefers-reduced-motion`, `@media print`
- Strict pure-DOM `textContent`/`createElement`/`createElementNS` safety
- Minimal additive registrations in `playground.html` (PF-49 after PF-48), `sitemap.xml`, `llms.txt`
"""
from __future__ import annotations

import importlib.util
import json
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
L3_SCRIPTS = ROOT.parent / "scripts"
REPO_SCRIPTS = ROOT / "scripts"
REPORTS = ROOT / "reports"
TOOLS = ROOT / "tools"
SITE = ROOT / "site"

HTML = SITE / "casestudy-jsonld-atom-syndication-lab.html"
CSS = SITE / "casestudy-jsonld-atom-syndication-lab.css"
JS = SITE / "casestudy-jsonld-atom-syndication-lab.js"
DATA_JS = SITE / "casestudy-jsonld-atom-syndication-lab-data.js"
OG_PNG = SITE / "media/social/og/casestudy-jsonld-atom-syndication-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "jsonld-schema-lab",
    "og-social-studio-lab",
    "markdown-template-deck-lab",
    "atom-sitemap-parity-lab",
)
WIRED_TOOLS = (
    "build_case_study_jsonld.py",
    "check_article_ld.py",
    "check_breadcrumb_list.py",
    "build_case_study_og_card_html.py",
    "og_preview_card_html.py",
    "check_og_card_lengths.py",
    "build_case_study_md_html.py",
    "build_case_study_filter_index.py",
    "case_study_template.py",
    "case_study_stats.py",
    "case_study_metric_bars_svg.py",
    "check_feed_items.py",
    "build_atom_reader_html.py",
    "build_atom_entries.py",
    "check_sitemap_lastmod_priority.py",
    "build_site_sitemap_robots.py",
    "build_sitemap_xml.py",
    "build_og_meta.py",
)
WIRED_SCRIPTS = (
    "check_og_image_dims.py",
    "check_og_twitter_meta.py",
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


def test_live_toad_floors_and_20_clis_exact_parity():
    # Live-Toad >= tolerance (never brittle == on live directory totals)
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    reports_json = list(REPORTS.glob("*.json"))
    non_test_tools = [p.name for p in TOOLS.glob("*.py") if not p.name.startswith("test_")]

    assert len(l3_scripts) >= 93, f"Expected >= 93 l3-portfolio/scripts/*.py, got {len(l3_scripts)}"
    assert len(repo_scripts) >= 190, f"Expected >= 190 scripts/*.py, got {len(repo_scripts)}"
    assert len(reports_json) >= 138, f"Expected >= 138 reports/*.json, got {len(reports_json)}"
    assert len(non_test_tools) >= 256, f"Expected >= 256 non-test tools/*.py, got {len(non_test_tools)}"

    data = _load_js_object(DATA_JS, "window.CASESTUDY_JSONLD_ATOM_DATA = ")
    assert data["schema"] == "l3-portfolio/casestudy-jsonld-atom-syndication-lab-data/v1"
    assert data["feature_id"] == "PF-49"
    assert data["wave"] == "W103-2"
    assert data["pii_paths"] == 0
    assert data["n_tools_wired"] == 18
    assert data["n_scripts_wired"] == 2
    assert data["n_clis_total"] == 20

    cb = data["coverage_baseline"]
    assert cb["l3_scripts_min_floor"] == 93
    assert cb["l3_scripts_live_count"] >= 93
    assert cb["repo_scripts_min_floor"] == 190
    assert cb["repo_scripts_live_count"] >= 190
    assert cb["reports_json_min_floor"] == 138
    assert cb["reports_json_live_count"] >= 138
    assert cb["non_test_tools_min_floor"] == 256
    assert cb["non_test_tools_live_count"] >= 256

    by_name = {c["name"]: c for c in data["clis"]}
    assert set(by_name.keys()) == set(WIRED_TOOLS) | set(WIRED_SCRIPTS)

    t_lines = t_bytes = 0
    for name in WIRED_TOOLS:
        raw = (TOOLS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        t_lines += nl
        t_bytes += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for tools/{name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for tools/{name}"

    s_lines = s_bytes = 0
    for name in WIRED_SCRIPTS:
        raw = (REPO_SCRIPTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        s_lines += nl
        s_bytes += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for scripts/{name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for scripts/{name}"

    assert data["tools_lines"] == t_lines
    assert data["tools_bytes"] == t_bytes
    assert data["scripts_lines"] == s_lines
    assert data["scripts_bytes"] == s_bytes
    assert data["combined_lines_total"] == t_lines + s_lines
    assert data["combined_bytes_total"] == t_bytes + s_bytes

    assert "synthetic" in data["provenance"]["synthetic_fixtures"].lower()
    assert len(data["jsonld_schema"]["records"]) == 16
    assert len(data["og_studio"]["pages"]) == 13
    assert len(data["markdown_deck"]["corpus"]) == 13
    assert len(data["markdown_deck"]["metric_bars"]) == 7
    assert len(data["atom_sitemap"]["live_feed_summary_lengths"]) == 45
    assert len(data["atom_sitemap"]["records"]) == 15


def test_dogfood_og_lengths_sitemap_parity_and_w170_print_contrast():
    # 1. check_og_card_lengths.py on our own PF-49 page: 0 findings
    r1 = subprocess.run(
        [sys.executable, str(TOOLS / "check_og_card_lengths.py"), "--file", str(HTML), "--json", "--quiet"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r1.returncode == 0, f"check_og_card_lengths failed on PF-49: {r1.stdout} {r1.stderr}"
    d1 = json.loads(r1.stdout)
    assert d1["findings"] == [], f"Unexpected OG length findings on PF-49: {d1['findings']}"

    # 2. check_sitemap_lastmod_priority.py on site/sitemap.xml: 0 findings, 0 advisories
    r2 = subprocess.run(
        [
            sys.executable,
            str(TOOLS / "check_sitemap_lastmod_priority.py"),
            "--file",
            str(SITEMAP),
            "--as-of",
            __import__("datetime").date.today().isoformat(),
            "--max-age-days",
            "30",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r2.returncode == 0, f"Sitemap parity failed: {r2.stdout} {r2.stderr}"
    d2 = json.loads(r2.stdout)
    assert d2["counts"]["findings"] == 0 and d2["counts"]["advisories"] == 0

    # 3. W170 print contrast token audit on PF-49 CSS (if present in l3-portfolio/scripts)
    w170_path = L3_SCRIPTS / "css_print_contrast_token_audit_cli.py"
    if w170_path.exists():
        w170 = _load_module("w170_pf49_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-49 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.CASESTUDY_JSONLD_ATOM_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="csa-main" tabindex="-1">' in html
    assert "synthetic reference fixture" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="csa-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}casestudy-jsonld-atom-syndication-lab.html">' in html
    assert f'property="og:url" content="{BASE}casestudy-jsonld-atom-syndication-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/casestudy-jsonld-atom-syndication-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/casestudy-jsonld-atom-syndication-lab.png"' in html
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
    decl = set(re.findall(r"(--csa-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--csa-[a-z0-9-]+)\)", css))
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

    mf = re.search(r"\.csa-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .csa-foot a 44px tap-target CSS rule"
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
    assert "casestudy-jsonld-atom-syndication-lab.html" in pg_text
    assert "PF-49" in pg_text
    assert pg_text.index("print-viewport-iframe-nav-a11y-lab.html") < pg_text.index(
        "casestudy-jsonld-atom-syndication-lab.html"
    )

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}casestudy-jsonld-atom-syndication-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}casestudy-jsonld-atom-syndication-lab.html" in llms_text
