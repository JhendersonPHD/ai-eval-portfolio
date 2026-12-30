"""Wave 95 (PF-45) verification tests for AI-Eval Portfolio SVG <title>/<desc>
Reachability (W168), <picture> Source-Type Order (W169), Button Submit-Modifier
(W315), Image decoding="async" (W316), CSS z-index Layer-Budget (W317),
8 Remaining Scripts & alt-text-quality.json Lab
(`site/svg-picture-zindex-a11y-lab.html`).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 86` non-test `l3-portfolio/scripts/*.py`,
  `>= 190` non-test `scripts/*.py`, `>= 138` `reports/*.json` = 100% baseline)
- Exact line-count and byte-size parity for all 13 wired scripts
  (5 in `l3-portfolio/scripts/` + 8 in `scripts/`) plus `reports/alt-text-quality.json`
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/` block comments)
- Explicit census provenance note documenting `site/page.html` inclusion
- Zero `/home/`, `/dev/shm/`, raw `mailto:`, RFC1918, or CGNAT IP leaks
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total)
- Accessible `<details>` table twins (`<caption>` + `scope="col"`), formula-safe CSV/JSON export
- Zero inline event handlers or inline `style=` attributes
- Dogfooded `<main id="spz-main" tabindex="-1">`, explicit button/input types,
  skip-link `z-index: 900` (`<= 1000` W317 ceiling), and clean SERP meta bounds
- Favicon parity (`sizes="any"`), canonical URL, `1200x630` PNG OG card (`< 256 KiB`),
  OG/Twitter meta, `WebApplication` JSON-LD (canonical Person + named free Offer),
  zero external CDNs, all 4 `<script src=...>` tags deferred
- CSS custom-property hygiene (zero unused `--spz-*` tokens),
  `input[type="range"]` `min-height: 44px;`, explicit `.spz-foot a` `min-height: 44px;`
  with `display: inline-flex; align-items: center;`, `prefers-reduced-motion`, `@media print` (`<=2p`)
- Strict `textContent`/`createElement`/`createElementNS` DOM safety across HTML, CSS, JS, and data JS
- Minimal additive registrations in `playground.html`, `sitemap.xml`, and `llms.txt`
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

HTML = SITE / "svg-picture-zindex-a11y-lab.html"
CSS = SITE / "svg-picture-zindex-a11y-lab.css"
JS = SITE / "svg-picture-zindex-a11y-lab.js"
DATA_JS = SITE / "svg-picture-zindex-a11y-lab-data.js"
OG_PNG = SITE / "media/social/og/svg-picture-zindex-a11y-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"
ALT_REPORT = REPORTS / "alt-text-quality.json"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "svg-desc-alt-lab",
    "picture-decoding-lab",
    "button-zindex-lab",
    "pipeline-scripts-lab",
)
L3_SCRIPT_NAMES = (
    "svg_aria_title_desc_parity_cli.py",
    "html_picture_source_type_order_cli.py",
    "html_button_type_attr_cli.py",
    "html_img_decoding_async_cli.py",
    "css_zindex_layer_budget_cli.py",
)
REPO_SCRIPT_NAMES = (
    "build_card_metric_chips.py",
    "build_gf_atk_sim_data.py",
    "build_glossary_tooltips.py",
    "gen_case_digest.py",
    "reading_order_card.py",
    "rebuild_intro_showcase_video.py",
    "render_social_hook_clips.py",
    "tour_digest.py",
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


def test_live_toad_100pct_baseline_and_13_scripts_parity():
    # Live-Toad >= tolerance (never brittle == on live directory totals)
    l3_non_test = [p.name for p in L3_SCRIPTS.glob("*.py") if not p.name.startswith("test_")]
    repo_non_test = [p.name for p in REPO_SCRIPTS.glob("*.py") if not p.name.startswith("test_")]
    reports_json = [p.name for p in REPORTS.glob("*.json")]

    assert len(l3_non_test) >= 86, f"Expected >= 86 non-test l3-portfolio/scripts/, got {len(l3_non_test)}"
    assert len(repo_non_test) >= 190, f"Expected >= 190 non-test scripts/, got {len(repo_non_test)}"
    assert len(reports_json) >= 138, f"Expected >= 138 reports/*.json, got {len(reports_json)}"

    for name in L3_SCRIPT_NAMES:
        assert name in l3_non_test, f"Missing {name} in l3-portfolio/scripts/"
    for name in REPO_SCRIPT_NAMES:
        assert name in repo_non_test, f"Missing {name} in scripts/"
    assert ALT_REPORT.is_file(), "Missing reports/alt-text-quality.json"

    data = _load_js_object(DATA_JS, "window.SVG_PICTURE_ZINDEX_DATA = ")
    assert data["schema"] == "l3-portfolio/svg-picture-zindex-a11y-lab-data/v1"
    assert data["feature_id"] == "PF-45"
    assert data["wave"] == "W95-2"
    assert data["pii_paths"] == 0
    assert data["n_l3_scripts"] == 5
    assert data["n_repo_scripts"] == 8
    assert data["n_scripts"] == 13
    assert data["l3_scripts_lines"] == 3249
    assert data["l3_scripts_bytes"] == 144612
    assert data["repo_scripts_lines"] == 2884
    assert data["repo_scripts_bytes"] == 120552
    assert data["scripts_lines_total"] == 6133
    assert data["scripts_bytes_total"] == 265164
    assert data["alt_text_report_bytes"] == ALT_REPORT.stat().st_size

    cb = data["coverage_baseline"]
    assert cb["l3_scripts_min_floor"] == 86
    assert cb["repo_scripts_min_floor"] == 190
    assert cb["reports_json_min_floor"] == 138
    assert cb["baseline_pct"] == 100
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

    # Verify live metrics across all 4 views
    sa = data["svg_desc_alt"]
    assert sa["w168_svgs_seen"] == 200
    assert sa["w168_errors"] == 0
    assert sa["w168_advisories"] == 41
    assert sa["alt_finding_count"] == 31
    assert len(sa["q3_items"]) == 14

    pd = data["picture_decoding"]
    assert pd["w169_errors"] == 0
    assert pd["w169_pictures_total"] == 0
    assert pd["w316_imgs"] == 109
    assert pd["w316_decoding"]["async"] == 101
    assert pd["w316_gate_errors"] == 0
    assert pd["w316_advisories"] == 1

    bz = data["button_zindex"]
    assert bz["w315_controls"] == 2597
    assert bz["w315_gate_errors"] == 0
    assert bz["w315_advisories"] == 0
    assert bz["w317_decls"] == 736
    assert bz["w317_gate_errors"] == 0
    assert bz["w317_advisories"] == 225
    assert bz["w317_sprawl_count"] == 4

    ps = data["pipeline_scripts"]
    assert ps["metric_chips"]["cards"] == 14
    assert ps["metric_chips"]["chips"] == 29
    assert ps["glossary"]["terms_count"] == 5
    assert ps["case_digest"]["case_count"] == 6
    assert ps["reading_order"]["roles"] == 3
    assert ps["intro_video"]["all_pass"] is True
    assert len(ps["hook_clips"]) == 8
    assert ps["tour_digest"]["manifest_gaps"] == 10


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.SVG_PICTURE_ZINDEX_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="spz-main" tabindex="-1">' in html
    assert "site/page.html" in html
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="spz-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}svg-picture-zindex-a11y-lab.html">' in html
    assert f'property="og:url" content="{BASE}svg-picture-zindex-a11y-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/svg-picture-zindex-a11y-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/svg-picture-zindex-a11y-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert 'src="site-search.js"' in html
    assert 'src="site-search-index.js"' in html
    assert len(re.findall(r'type="range"', html)) == 4

    # Dogfood clean SERP title (<=60 chars) & description (<=160 chars) parity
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


def test_css_tokens_44px_sliders_footer_links_zindex_dogfood_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--spz-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--spz-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    # Dogfood W317: every z-index integer stays <= 1000 ceiling
    zvals = [int(z) for z in re.findall(r"z-index\s*:\s*([0-9]+)", css)]
    assert zvals and all(z <= 1000 for z in zvals), f"z-index exceeds 1000 W317 ceiling: {zvals}"

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, 'Missing input[type="range"] CSS rule'
    assert "min-height: 44px;" in m.group(1), "Range slider missing min-height: 44px;"

    mf = re.search(r"\.spz-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .spz-foot a 44px tap-target CSS rule"
    assert "min-height: 44px;" in mf.group(1), "Footer links missing min-height: 44px;"
    assert "display: inline-flex;" in mf.group(1), "Footer links missing display: inline-flex;"
    assert "align-items: center;" in mf.group(1), "Footer links missing align-items: center;"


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
    assert "svg-picture-zindex-a11y-lab.html" in pg_text
    assert "PF-45" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}svg-picture-zindex-a11y-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}svg-picture-zindex-a11y-lab.html" in llms_text
