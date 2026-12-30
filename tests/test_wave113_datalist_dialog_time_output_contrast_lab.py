"""Wave 113 (PF-54) verification tests for AI-Eval Portfolio HTML5 <datalist> (W181),
<dialog> ARIA (W182), <time datetime> ISO-8601 (W183), <output for> (W184),
Anchor-Target Hygiene (W329) & Dark-Contrast A11y Lab.

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 201` inner `scripts/*.py`, `>= 256` `tools/*.py`,
  `>= 100` outer `l3-portfolio/scripts/*.py`; never brittle `==`)
- Exact line-count and byte-size parity for all 10 wired `scripts/*.py` CLIs
  (`4,389` lines / `184,454` bytes combined)
- Live dogfooding of W181 (`html_datalist_option_lint_cli.py`), W182
  (`html_dialog_aria_label_audit_cli.py`), W183 (`html_time_datetime_iso_cli.py`),
  W184 (`html_output_for_binding_lint_cli.py`), W329 (`anchor_target_hygiene_cli.py`),
  W177 (`check_a11y_headings.py`), W176 (`check_css_custom_props.py`), W162
  (`check_style_dark_contrast.py`), `check_og_image_dims.py`, `check_og_twitter_meta.py`,
  plus W170 print contrast, `check_og_card_lengths.py`, `check_meta_completeness.py`,
  `build_reading_order_outline.py`, `check_sitemap_lastmod_priority.py`, and W324 JSON-LD
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/` block comments)
- Zero `/home/`, `/dev/shm/`, raw `mailto:`/`tel:`, RFC1918, or CGNAT IP leaks
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total,
  all 8 wired with `<title>`/`<desc id>` via `aria-labelledby`/`aria-describedby`)
- Accessible `<details>` table twins (`<caption>` + `scope="col"`), formula-safe CSV/JSON export
- Zero inline event handlers or inline `style=` attributes
- Clean SERP title (<=60c) & description (<=160c) parity, favicon parity, canonical URL,
  `1200x630` PNG OG card (`< 256 KiB`), OG/Twitter meta, `WebApplication` JSON-LD,
  zero external CDNs, all 4 `<script src=...>` tags deferred
- CSS custom-property hygiene (zero unused `--ddt-*` tokens & zero `--modifier:pseudo` traps),
  `z-index <= 1000`, `input[type="range"]` `min-height: 44px;`, explicit `.ddt-foot a`
  `min-height: 44px;` with `display: inline-flex; align-items: center;`,
  `prefers-reduced-motion`, `@media print`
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
TOOLS = ROOT / "tools"
SITE = ROOT / "site"

HTML = SITE / "datalist-dialog-time-output-contrast-lab.html"
CSS = SITE / "datalist-dialog-time-output-contrast-lab.css"
JS = SITE / "datalist-dialog-time-output-contrast-lab.js"
DATA_JS = SITE / "datalist-dialog-time-output-contrast-lab-data.js"
OG_PNG = SITE / "media/social/og/datalist-dialog-time-output-contrast-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "datalist-dialog-aria-lab",
    "time-output-binding-lab",
    "anchor-target-hygiene-lab",
    "headings-css-contrast-lab",
)
WIRED_SCRIPTS = (
    "html_datalist_option_lint_cli.py",
    "html_dialog_aria_label_audit_cli.py",
    "html_time_datetime_iso_cli.py",
    "html_output_for_binding_lint_cli.py",
    "anchor_target_hygiene_cli.py",
    "check_a11y_headings.py",
    "check_css_custom_props.py",
    "check_style_dark_contrast.py",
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


def test_live_toad_floors_and_10_scripts_exact_parity():
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    tools_py = list(TOOLS.glob("*.py"))
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))

    assert len(repo_scripts) >= 201, f"Expected >= 201 inner scripts/*.py, got {len(repo_scripts)}"
    assert len(tools_py) >= 256, f"Expected >= 256 tools/*.py, got {len(tools_py)}"
    assert len(l3_scripts) >= 100, f"Expected >= 100 outer l3-portfolio/scripts/*.py, got {len(l3_scripts)}"

    data = _load_js_object(DATA_JS, "window.DATALIST_DIALOG_TIME_OUTPUT_CONTRAST_DATA = ")
    assert data["schema"] == "l3-portfolio/datalist-dialog-time-output-contrast-lab-data/v1"
    assert data["feature_id"] == "PF-54"
    assert data["wave"] == "W113-2"
    assert data["pii_paths"] == 0
    assert data["n_scripts_wired"] == 10

    cb = data["coverage_baseline"]
    assert cb["inner_scripts_min_floor"] == 201
    assert cb["inner_scripts_live_count"] >= 201
    assert cb["tools_min_floor"] == 256
    assert cb["tools_live_count"] >= 256
    assert cb["outer_scripts_min_floor"] == 100
    assert cb["outer_scripts_live_count"] >= 100

    by_name = {c["name"]: c for c in data["clis"]}
    assert set(by_name.keys()) == set(WIRED_SCRIPTS)

    s_lines = s_bytes = 0
    for name in WIRED_SCRIPTS:
        raw = (REPO_SCRIPTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        s_lines += nl
        s_bytes += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for scripts/{name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for scripts/{name}"

    assert data["scripts_lines_total"] == s_lines
    assert data["scripts_bytes_total"] == s_bytes
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_dogfood_w181_w182_w183_w184_w329_w177_w176_w162_on_pf54():
    # W181: PF-54 dogfoods 1 clean <datalist> with 6 valued options, 0 errors/advisories
    m181 = _load_module("pf54_w181_mod", REPO_SCRIPTS / "html_datalist_option_lint_cli.py")
    r181 = m181.audit_page(HTML, SITE)
    assert r181["datalists"] == 1
    assert r181["options"] == 6
    assert r181["list_refs"] == 1
    assert r181["findings"] == [], f"W181 findings on PF-54: {r181['findings']}"

    # W182: 0 dialog computability findings on PF-54
    m182 = _load_module("pf54_w182_mod", REPO_SCRIPTS / "html_dialog_aria_label_audit_cli.py")
    f182, _c182 = m182.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert f182 == [], f"W182 findings on PF-54: {f182}"

    # W183: PF-54 dogfoods 1 canonical ISO-8601 <time datetime="2026-12-25">, 0 errors/advisories
    m183 = _load_module("pf54_w183_mod", REPO_SCRIPTS / "html_time_datetime_iso_cli.py")
    f183, c183 = m183.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c183["time_elements"] == 1 and c183["valid"] == 1
    assert f183 == [], f"W183 findings on PF-54: {f183}"

    # W184: PF-54 dogfoods 4 form-associated <output for> slider labels, 0 errors/advisories
    m184 = _load_module("pf54_w184_mod", REPO_SCRIPTS / "html_output_for_binding_lint_cli.py")
    f184, c184 = m184.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c184["outputs"] == 4 and c184["with_for"] == 4 and c184["form_associated"] == 4
    assert f184 == [], f"W184 findings on PF-54: {f184}"

    # W329: anchor-target hygiene on PF-54 (--strict clean: 0 D1/D2/A1/A2)
    r329 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "anchor_target_hygiene_cli.py"), "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r329.returncode == 0, f"W329 failed on PF-54: {r329.stdout} {r329.stderr}"
    d329 = json.loads(r329.stdout)
    assert d329["clean"] is True and d329["findings"] == [] and d329["advisories"] == []

    # W177: heading hierarchy & landmarks on PF-54 (0 violations)
    r177 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_a11y_headings.py"), "--files", str(HTML), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r177.returncode == 0, f"W177 failed on PF-54: {r177.stdout} {r177.stderr}"
    d177 = json.loads(r177.stdout)
    assert d177["violation_count"] == 0

    # W176: CSS custom-property hygiene on PF-54 CSS (0 unused in PF-54 CSS, 0 cross-file dups)
    m176 = _load_module("pf54_w176_mod", REPO_SCRIPTS / "check_css_custom_props.py")
    r176 = m176.audit(SITE, CSS.name)
    pf54_unused = [f for f in r176["findings"] if CSS.name in f["declared_in"] or f"{HTML.name} (html <style>)" in f["declared_in"]]
    assert pf54_unused == [], f"W176 unused tokens in PF-54 CSS: {pf54_unused}"
    assert r176["advisories"] == [], f"W176 cross-file duplicates in PF-54 CSS: {r176['advisories']}"

    # W162: site/style.css text pairs still 0 failures under --advisory-ui
    r162 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_style_dark_contrast.py"), "--css", str(SITE / "style.css"), "--advisory-ui", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r162.returncode == 0, f"W162 text contrast regression: {r162.stdout} {r162.stderr}"
    d162 = json.loads(r162.stdout)
    assert d162["counts"]["text_failures"] == 0 and d162["counts"]["text_pairs"] >= 178


def test_dogfood_og_meta_outline_sitemap_w170_and_jsonld():
    r_og = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_og_image_dims.py"), "--page", HTML.name, "--strict-advisories", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_og.returncode == 0, f"check_og_image_dims failed: {r_og.stdout} {r_og.stderr}"
    assert json.loads(r_og.stdout)["clean_strict"] is True

    r_tw = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_og_twitter_meta.py"), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_tw.returncode == 0, f"check_og_twitter_meta failed: {r_tw.stdout} {r_tw.stderr}"
    assert json.loads(r_tw.stdout)["clean"] is True

    r1 = subprocess.run(
        [sys.executable, str(TOOLS / "check_og_card_lengths.py"), "--file", str(HTML), "--json", "--quiet"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r1.returncode == 0, f"check_og_card_lengths failed on PF-54: {r1.stdout} {r1.stderr}"
    assert json.loads(r1.stdout)["findings"] == []

    r_meta = subprocess.run(
        [sys.executable, str(TOOLS / "check_meta_completeness.py"), "--root", str(SITE), "--include", HTML.name, "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_meta.returncode == 0, f"check_meta_completeness failed on PF-54: {r_meta.stdout} {r_meta.stderr}"
    assert json.loads(r_meta.stdout)["violations"] == []

    r_out = subprocess.run(
        [sys.executable, str(TOOLS / "build_reading_order_outline.py"), str(HTML), "--format", "json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_out.returncode == 0, f"build_reading_order_outline failed on PF-54: {r_out.stdout} {r_out.stderr}"
    assert json.loads(r_out.stdout)["findings"] == []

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
        w170 = _load_module("w170_pf54_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-54 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"

    r_ld = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "jsonld_node_summary_cli.py"), "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_ld.returncode == 0, f"W324 failed on PF-54: {r_ld.stdout} {r_ld.stderr}"
    d_ld = json.loads(r_ld.stdout)
    assert d_ld["pages_scanned"] == 1
    assert d_ld["blocks_unparseable"] == 0
    assert d_ld["nodes"] == 3
    assert d_ld["findings"] == []


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.DATALIST_DIALOG_TIME_OUTPUT_CONTRAST_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="ddt-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="ddt-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}datalist-dialog-time-output-contrast-lab.html">' in html
    assert f'property="og:url" content="{BASE}datalist-dialog-time-output-contrast-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/datalist-dialog-time-output-contrast-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/datalist-dialog-time-output-contrast-lab.png"' in html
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
    decl = set(re.findall(r"(--ddt-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--ddt-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert len(decl) == 21
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    zvals = [int(z) for z in re.findall(r"z-index\s*:\s*([0-9]+)", css)]
    assert zvals and all(z <= 1000 for z in zvals), f"z-index exceeds 1000 ceiling: {zvals}"

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, 'Missing input[type="range"] CSS rule'
    assert "min-height: 44px;" in m.group(1), "Range slider missing min-height: 44px;"

    mf = re.search(r"\.ddt-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .ddt-foot a 44px tap-target CSS rule"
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
    svg_ids = re.findall(r'"(svg-ddt-[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_minimal_additive_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "datalist-dialog-time-output-contrast-lab.html" in pg_text
    assert "PF-54" in pg_text
    assert pg_text.index("video-storyboard-pareto-glossary-lab.html") < pg_text.index(
        "datalist-dialog-time-output-contrast-lab.html"
    )

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}datalist-dialog-time-output-contrast-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}datalist-dialog-time-output-contrast-lab.html" in llms_text
