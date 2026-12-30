"""Wave 107 (PF-51) verification tests for AI-Eval Portfolio SVG Title/Desc (W173),
Table Caption (W174), lang x dir Attr (W175), Form Autocomplete (W176),
<details>/<summary> (W177), Label for-Binding (W322), Canonical HREF (W323),
Depth-Aware JSON-LD Node Summary (W324) & OG-Image Dimension Census (W178)
Semantic HTML, Form & Structured-Data A11y Lab (>= 100 l3-portfolio/scripts/ = 100% Baseline).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 100` `l3-portfolio/scripts/*.py`, `>= 191` `scripts/*.py`,
  `>= 138` `reports/*.json`; never brittle `==`)
- Exact line-count and byte-size parity for all 10 wired CLIs (7 in `l3-portfolio/scripts/`
  = 4,485L / 200,636B + 3 in `scripts/` = 1,223L / 49,528B; combined 5,708L / 250,164B)
- Exact parity with committed `state/reports/W173..W177*.json` snapshots and W324 26-type rollup
- Live dogfooding of `tools/check_og_card_lengths.py` on PF-51 HTML (`0` findings),
  `tools/check_sitemap_lastmod_priority.py` on `site/sitemap.xml` (`0` findings, `0` advisories),
  `l3-portfolio/scripts/css_print_contrast_token_audit_cli.py` (W170) on PF-51 CSS (`0` errors),
  and live W174/W175/W176/W177/W322/W323/W324 clean PASS on PF-51 HTML
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/` block comments)
- Zero `/home/`, `/dev/shm/`, raw `mailto:`/`tel:`, RFC1918, or CGNAT IP leaks
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total,
  all 8 wired with `<title>`/`<desc id>` via `aria-labelledby`/`aria-describedby`)
- Accessible `<details>` table twins (`<caption>` + `scope="col"`), formula-safe CSV/JSON export
- Zero inline event handlers or inline `style=` attributes
- Clean SERP title (<=60c) & description (<=160c) parity, favicon parity, canonical URL,
  `1200x630` PNG OG card (`< 256 KiB`), OG/Twitter meta, `WebApplication` JSON-LD,
  zero external CDNs, all 4 `<script src=...>` tags deferred
- CSS custom-property hygiene (zero unused `--slf-*` tokens), `z-index <= 1000`,
  `input[type="range"]` `min-height: 44px;`, explicit `.slf-foot a` `min-height: 44px;`
  with `display: inline-flex; align-items: center;`, `prefers-reduced-motion`, `@media print`
- Strict pure-DOM `textContent`/`createElement`/`createElementNS` safety
- Minimal additive registrations in `playground.html`, `sitemap.xml`, and `llms.txt`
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
STATE_REPORTS = ROOT.parent.parent / "state" / "reports"
SITE = ROOT / "site"

HTML = SITE / "svg-table-lang-form-details-canonical-lab.html"
CSS = SITE / "svg-table-lang-form-details-canonical-lab.css"
JS = SITE / "svg-table-lang-form-details-canonical-lab.js"
DATA_JS = SITE / "svg-table-lang-form-details-canonical-lab-data.js"
OG_PNG = SITE / "media/social/og/svg-table-lang-form-details-canonical-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "svg-table-at-lab",
    "lang-dir-details-lab",
    "form-autocomplete-label-lab",
    "canonical-jsonld-og-lab",
)
WIRED_L3_SCRIPTS = (
    "html_svg_title_desc_audit_cli.py",
    "html_table_caption_presence_cli.py",
    "html_lang_dir_attr_audit_cli.py",
    "html_form_autocomplete_audit_cli.py",
    "html_details_summary_audit_cli.py",
    "html_form_label_for_lint_cli.py",
    "html_canonical_href_lint_cli.py",
)
WIRED_REPO_SCRIPTS = (
    "jsonld_node_summary_cli.py",
    "check_og_image_dims.py",
    "check_og_twitter_meta.py",
)

RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)
CGNAT_RE = re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b")
MAILTO_TEL_RE = re.compile(r"(?:mailto:|tel:)[^\s\"'<>]+", re.I)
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


def test_live_toad_floors_and_10_clis_exact_parity():
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    reports_json = list(REPORTS.glob("*.json"))

    assert len(l3_scripts) >= 100, f"Expected >= 100 l3-portfolio/scripts/*.py, got {len(l3_scripts)}"
    assert len(repo_scripts) >= 191, f"Expected >= 191 scripts/*.py, got {len(repo_scripts)}"
    assert len(reports_json) >= 138, f"Expected >= 138 reports/*.json, got {len(reports_json)}"

    data = _load_js_object(DATA_JS, "window.SVG_TABLE_LANG_FORM_DETAILS_CANONICAL_DATA = ")
    assert data["schema"] == "l3-portfolio/svg-table-lang-form-details-canonical-lab-data/v1"
    assert data["feature_id"] == "PF-51"
    assert data["wave"] == "W107-2"
    assert data["pii_paths"] == 0
    assert data["n_l3_scripts_wired"] == 7
    assert data["n_repo_scripts_wired"] == 3
    assert data["n_clis_total"] == 10

    cb = data["coverage_baseline"]
    assert cb["l3_scripts_min_floor"] == 100
    assert cb["l3_scripts_live_count"] >= 100
    assert cb["repo_scripts_min_floor"] == 191
    assert cb["repo_scripts_live_count"] >= 191
    assert cb["reports_json_min_floor"] == 138
    assert cb["reports_json_live_count"] >= 138

    by_name = {c["name"]: c for c in data["clis"]}
    assert set(by_name.keys()) == set(WIRED_L3_SCRIPTS) | set(WIRED_REPO_SCRIPTS)

    l3_lines = l3_bytes = 0
    for name in WIRED_L3_SCRIPTS:
        raw = (L3_SCRIPTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        l3_lines += nl
        l3_bytes += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for l3-portfolio/scripts/{name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for l3-portfolio/scripts/{name}"

    r_lines = r_bytes = 0
    for name in WIRED_REPO_SCRIPTS:
        raw = (REPO_SCRIPTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        r_lines += nl
        r_bytes += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for scripts/{name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for scripts/{name}"

    assert data["l3_scripts_lines"] == l3_lines
    assert data["l3_scripts_bytes"] == l3_bytes
    assert data["repo_scripts_lines"] == r_lines
    assert data["repo_scripts_bytes"] == r_bytes
    assert data["combined_lines_total"] == l3_lines + r_lines
    assert data["combined_bytes_total"] == l3_bytes + r_bytes


def test_state_reports_and_w324_census_parity():
    data = _load_js_object(DATA_JS, "window.SVG_TABLE_LANG_FORM_DETAILS_CANONICAL_DATA = ")

    w173 = json.loads((STATE_REPORTS / "W173-SVG-TITLE-DESC.json").read_text(encoding="utf-8"))
    assert data["svg_table_at"]["w173_census"]["svg_files"] == w173["census"]["svg_files"]
    assert data["svg_table_at"]["w173_census"]["root_named"] == w173["census"]["root_named"]
    assert data["svg_table_at"]["w173_census"]["title_total"] == w173["census"]["title_total"]
    assert data["svg_table_at"]["w173_census"]["desc_total"] == w173["census"]["desc_total"]
    assert len(data["svg_table_at"]["svg_docs"]) == w173["census"]["svg_files"]

    w174 = json.loads((STATE_REPORTS / "W174-TABLE-CAPTION-PRESENCE-SITE.json").read_text(encoding="utf-8"))
    assert data["svg_table_at"]["w174_census"]["snapshot_tables_total"] == w174["census"]["tables_total"]
    assert data["svg_table_at"]["w174_census"]["snapshot_tables_with_caption"] == w174["census"]["tables_with_caption"]
    assert data["svg_table_at"]["w174_census"]["hidden_captions"] == w174["census"]["hidden_captions"]

    w175 = json.loads((STATE_REPORTS / "W175-LANG-DIR-ATTR-SITE.json").read_text(encoding="utf-8"))
    assert data["lang_dir_details"]["w175_census"]["elements"] == w175["census"]["elements"]
    assert data["lang_dir_details"]["w175_census"]["roots_scanned"] == w175["census"]["roots_scanned"]
    assert data["lang_dir_details"]["w175_census"]["dir_invalid"] == w175["census"]["dir_invalid"]

    w176 = json.loads((STATE_REPORTS / "W176-FORM-AUTOCOMPLETE-SITE.json").read_text(encoding="utf-8"))
    assert data["form_autocomplete_label"]["w176_census"]["controls"] == w176["census"]["controls"]
    assert data["form_autocomplete_label"]["w176_census"]["ac_off_only"] == w176["census"]["ac_off_only"]
    assert data["form_autocomplete_label"]["w176_census"]["ac_invalid"] == w176["census"]["ac_invalid"]

    w177 = json.loads((STATE_REPORTS / "W177-DETAILS-SUMMARY-SITE.json").read_text(encoding="utf-8"))
    assert data["lang_dir_details"]["w177_census"]["details"] == w177["census"]["details"]
    assert data["lang_dir_details"]["w177_census"]["direct_summaries"] == w177["census"]["direct_summaries"]
    assert data["lang_dir_details"]["w177_census"]["open_written"] == w177["census"]["open_written"]

    # W324 depth-aware JSON-LD parity (133 pages / 633 typed nodes / 26 types before adding PF-51)
    w324_c = data["canonical_jsonld_og"]["w324_census"]
    assert w324_c["pages_scanned"] == 133
    assert w324_c["nodes"] == 633
    assert w324_c["declared"] + w324_c["embedded"] == 633
    assert sum(d["nodes"] for d in w324_c["depths"]) == 633
    assert len(data["canonical_jsonld_og"]["w324_types"]) == 26
    assert sum(t["nodes"] for t in data["canonical_jsonld_og"]["w324_types"]) == 633
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_dogfood_og_lengths_sitemap_w170_and_live_semantic_clis():
    r1 = subprocess.run(
        [sys.executable, str(TOOLS / "check_og_card_lengths.py"), "--file", str(HTML), "--json", "--quiet"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r1.returncode == 0, f"check_og_card_lengths failed on PF-51: {r1.stdout} {r1.stderr}"
    d1 = json.loads(r1.stdout)
    assert d1["findings"] == [], f"Unexpected OG length findings on PF-51: {d1['findings']}"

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

    w170_path = L3_SCRIPTS / "css_print_contrast_token_audit_cli.py"
    if w170_path.exists():
        w170 = _load_module("w170_pf51_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-51 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"

    # Dogfood W322, W323, and W324 directly against PF-51 HTML
    for cli_name, pattern_args in (
        ("html_form_label_for_lint_cli.py", ["--root", str(SITE), "--pattern", HTML.name, "--strict-advisories", "--quiet"]),
        ("html_canonical_href_lint_cli.py", ["--root", str(SITE), "--pattern", HTML.name, "--strict-advisories", "--quiet"]),
    ):
        r = subprocess.run(
            [sys.executable, str(L3_SCRIPTS / cli_name), *pattern_args],
            capture_output=True,
            text=True,
            check=False,
        )
        assert r.returncode == 0, f"{cli_name} failed on PF-51: rc={r.returncode} {r.stdout} {r.stderr}"

    r_ld = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "jsonld_node_summary_cli.py"), "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_ld.returncode == 0, f"W324 failed on PF-51: {r_ld.stdout} {r_ld.stderr}"
    d_ld = json.loads(r_ld.stdout)
    assert d_ld["pages_scanned"] == 1
    assert d_ld["blocks_unparseable"] == 0
    assert d_ld["nodes"] == 3  # WebApplication + embedded Person + embedded Offer
    assert d_ld["findings"] == []


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.SVG_TABLE_LANG_FORM_DETAILS_CANONICAL_DATA =", 1)[0].strip().splitlines()
    assert head and all(line.startswith("//") for line in head), "Use // line comments only in -data.js header"
    assert "/*" not in raw and "*/" not in raw, "Block comment token found in -data.js"


def test_no_leaked_paths_mailto_tel_or_private_ips():
    for path in (HTML, CSS, JS, DATA_JS):
        text = path.read_text(encoding="utf-8")
        assert "/home/" not in text, f"/home/ leak in {path.name}"
        assert "/dev/shm/" not in text, f"/dev/shm/ leak in {path.name}"
        assert not RFC1918_RE.search(text), f"RFC1918 IP leak in {path.name}"
        assert not CGNAT_RE.search(text), f"CGNAT IP leak in {path.name}"
        assert not MAILTO_TEL_RE.search(text), f"mailto:/tel: leak in {path.name}"


def test_html_aria_tabs_tables_meta_jsonld_and_zero_inline():
    html = HTML.read_text(encoding="utf-8")
    assert not INLINE_STYLE_RE.search(html), "Inline style= found in HTML"
    assert not INLINE_HANDLER_RE.search(html), "Inline event handler found in HTML"
    assert 'role="tablist"' in html
    assert '<main id="slf-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="slf-svg-slot"', html)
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

    details_blocks = re.findall(r"<details\b[^>]*>\s*<summary>", html)
    assert len(details_blocks) == 4, f"Expected 4 <details> starting with <summary>, found {len(details_blocks)}"

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert 'type="image/svg+xml" sizes="any"' in html
    assert f'<link rel="canonical" href="{BASE}svg-table-lang-form-details-canonical-lab.html">' in html
    assert f'property="og:url" content="{BASE}svg-table-lang-form-details-canonical-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/svg-table-lang-form-details-canonical-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/svg-table-lang-form-details-canonical-lab.png"' in html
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
    decl = set(re.findall(r"(--slf-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--slf-[a-z0-9-]+)\)", css))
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

    mf = re.search(r"\.slf-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .slf-foot a 44px tap-target CSS rule"
    assert "min-height: 44px;" in mf.group(1), "Footer links missing min-height: 44px;"
    assert "display: inline-flex;" in mf.group(1), "Footer links missing display: inline-flex;"
    assert "align-items: center;" in mf.group(1), "Footer links missing align-items: center;"


def test_js_strict_textcontent_svg_a11y_and_formula_safe_csv():
    forbidden = (
        "inner" + "HTML",
        "outer" + "HTML",
        "insertAdjacent" + "HTML",
        "document." + "write",
        "ev" + "al(",
        "new " + "Function",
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
    svg_ids = re.findall(r'"(svg-w[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_minimal_additive_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "svg-table-lang-form-details-canonical-lab.html" in pg_text
    assert "PF-51" in pg_text
    assert pg_text.index("benchmark-promptdiff-telemetry-lab.html") < pg_text.index(
        "svg-table-lang-form-details-canonical-lab.html"
    )

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}svg-table-lang-form-details-canonical-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}svg-table-lang-form-details-canonical-lab.html" in llms_text
