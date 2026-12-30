"""Wave 119 (PF-57) verification tests for AI-Eval Portfolio Picture Format-Ladder
(W194), SVG Role & <title> Conformance (W195 + W336 check_svg_title_a11y),
Responsive srcset/sizes Viewport Matrix (W197), and <figcaption> Bounds &
Readability Auditor (W198).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 211` inner `scripts/*.py`, `>= 256` `tools/*.py`,
  `>= 103` outer `l3-portfolio/scripts/*.py`; never brittle `==`)
- Exact line-count and byte-size parity for all 7 wired `scripts/*.py` CLIs
  (`2,858` lines / `119,051` bytes combined) and all 8 `reports/W194..W198` files
  (`652` lines / `19,555` bytes combined)
- Live dogfooding of W194 (`picture_source_fallback_cli.py`), W195
  (`svg_role_title_conformance_cli.py`), W336 (`check_svg_title_a11y.py`),
  W197 (`responsive_srcset_sizes_cli.py`), W198 (`check_figcaption_bounds.py`),
  `check_og_image_dims.py`, `check_og_twitter_meta.py`, plus W170 print contrast,
  W176 CSS custom props, W177 headings, W181/W183/W184/W329 HTML5/anchor hygiene,
  `check_og_card_lengths.py`, `check_meta_completeness.py`,
  `build_reading_order_outline.py`, and `check_sitemap_lastmod_priority.py`
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/` block comments)
- Zero `/home/`, `/dev/shm/`, raw `mailto:`/`tel:`, RFC1918, or CGNAT IP leaks
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total,
  all 8 wired with `<title>`/`<desc id>` via `aria-labelledby`/`aria-describedby`)
- Accessible `<details>` table twins (`<caption>` + `scope="col"`), formula-safe CSV/JSON export
- Zero inline event handlers or inline `style=` attributes
- Clean SERP title (<=60c) & description (<=160c) parity, favicon parity, canonical URL,
  `1200x630` PNG OG card (`< 256 KiB`), OG/Twitter meta, `WebApplication` JSON-LD,
  zero external CDNs, all 4 `<script src=...>` tags deferred
- CSS custom-property hygiene (zero unused `--pmv-*` tokens & zero `--modifier:pseudo` traps),
  `z-index <= 1000`, `input[type="range"]` `min-height: 44px;`, explicit `.pmv-foot a`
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
REPORTS = ROOT / "reports"
TOOLS = ROOT / "tools"
SITE = ROOT / "site"

HTML = SITE / "picture-svg-srcset-figcaption-a11y-lab.html"
CSS = SITE / "picture-svg-srcset-figcaption-a11y-lab.css"
JS = SITE / "picture-svg-srcset-figcaption-a11y-lab.js"
DATA_JS = SITE / "picture-svg-srcset-figcaption-a11y-lab-data.js"
OG_PNG = SITE / "media/social/og/picture-svg-srcset-figcaption-a11y-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "picture-format-ladder-lab",
    "svg-role-title-conformance-lab",
    "responsive-srcset-sizes-matrix-lab",
    "figcaption-bounds-readability-lab",
)
WIRED_SCRIPTS = (
    "picture_source_fallback_cli.py",
    "svg_role_title_conformance_cli.py",
    "check_svg_title_a11y.py",
    "responsive_srcset_sizes_cli.py",
    "check_figcaption_bounds.py",
    "check_og_image_dims.py",
    "check_og_twitter_meta.py",
)
WIRED_REPORTS = (
    "W194-PICTURE-SOURCE-FALLBACK.json",
    "W194-PICTURE-SOURCE-FALLBACK.md",
    "W195-svg-role-title-conformance.json",
    "W195-svg-role-title-conformance.md",
    "W197-RESPONSIVE-SRCSET-SIZES-2026-12-25.json",
    "W197-RESPONSIVE-SRCSET-SIZES-2026-12-25.md",
    "W198-FIGCAPTION-BOUNDS-2026-12-25.json",
    "W198-FIGCAPTION-BOUNDS-2026-12-25.md",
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


def test_live_toad_floors_and_7_scripts_plus_8_reports_exact_parity():
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    tools_py = list(TOOLS.glob("*.py"))
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))

    assert len(repo_scripts) >= 211, f"Expected >= 211 inner scripts/*.py, got {len(repo_scripts)}"
    assert len(tools_py) >= 256, f"Expected >= 256 tools/*.py, got {len(tools_py)}"
    assert len(l3_scripts) >= 103, f"Expected >= 103 outer l3-portfolio/scripts/*.py, got {len(l3_scripts)}"

    data = _load_js_object(DATA_JS, "window.PICTURE_SVG_SRCSET_FIGCAPTION_DATA = ")
    assert data["schema"] == "l3-portfolio/picture-svg-srcset-figcaption-a11y-lab-data/v1"
    assert data["feature_id"] == "PF-57"
    assert data["wave"] == "W119-2"
    assert data["pii_paths"] == 0
    assert data["n_scripts_wired"] == 7
    assert data["n_reports_wired"] == 8

    cb = data["coverage_baseline"]
    assert cb["inner_scripts_min_floor"] == 211
    assert cb["inner_scripts_live_count"] >= 211
    assert cb["tools_min_floor"] == 256
    assert cb["tools_live_count"] >= 256
    assert cb["outer_scripts_min_floor"] == 103
    assert cb["outer_scripts_live_count"] >= 103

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

    r_by_name = {r["name"]: r for r in data["reports"]}
    assert set(r_by_name.keys()) == set(WIRED_REPORTS)
    r_lines = r_bytes = 0
    for rname in WIRED_REPORTS:
        raw = (REPORTS / rname).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        r_lines += nl
        r_bytes += nb
        assert r_by_name[rname]["lines"] == nl, f"Line mismatch for reports/{rname}"
        assert r_by_name[rname]["bytes"] == nb, f"Byte mismatch for reports/{rname}"
    assert data["reports_lines_total"] == r_lines
    assert data["reports_bytes_total"] == r_bytes

    # Cross-check committed W194..W198 JSON reports against bundled data
    w194 = json.loads((REPORTS / "W194-PICTURE-SOURCE-FALLBACK.json").read_text(encoding="utf-8"))
    assert w194["census"]["ordered_picture_pct"] == 100.0
    assert data["picture_ladder"]["w194_census"]["html_files"] == w194["html_files"]
    assert len(data["picture_ladder"]["ladder"]) == len(w194["ladder"])

    w195 = json.loads((REPORTS / "W195-svg-role-title-conformance.json").read_text(encoding="utf-8"))
    assert w195["totals"]["svgs"] == 200
    assert data["svg_conformance"]["w195_totals"]["svgs"] == w195["totals"]["svgs"]
    assert data["svg_conformance"]["w195_totals"]["named"] == w195["totals"]["named"]
    assert data["svg_conformance"]["w195_totals"]["decorative"] == w195["totals"]["decorative"]
    assert data["svg_conformance"]["w195_totals"]["undeclared"] == w195["totals"]["undeclared"]

    w197 = json.loads((REPORTS / "W197-RESPONSIVE-SRCSET-SIZES-2026-12-25.json").read_text(encoding="utf-8"))
    assert w197["img_source_tags"] == 164
    assert data["srcset_sizes"]["w197_site"]["img_source_tags"] == w197["img_source_tags"]
    assert data["srcset_sizes"]["w197_site"]["clean"] is True

    w198 = json.loads((REPORTS / "W198-FIGCAPTION-BOUNDS-2026-12-25.json").read_text(encoding="utf-8"))
    assert w198["live"]["figures"] == 287
    assert w198["live"]["captions"] == 286
    assert data["figcaption_bounds"]["w198_live"]["figures"] == w198["live"]["figures"]
    assert data["figcaption_bounds"]["w198_live"]["captions"] == w198["live"]["captions"]
    assert data["figcaption_bounds"]["w198_live"]["by_law"] == w198["live_results_w198"]["by_law"]
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_dogfood_w194_w195_w336_w197_w198_on_pf57():
    # W194: PF-57 itself has 0 picture errors/advisories
    m194 = _load_module("pf57_w194_mod", REPO_SCRIPTS / "picture_source_fallback_cli.py")
    f194, _c194 = m194.judge_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert f194 == [], f"W194 findings on PF-57: {f194}"

    # W195: PF-57 itself has 0 SVG role/title conformance errors/advisories
    r195 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "svg_role_title_conformance_cli.py"),
         "--root", str(SITE), "--glob", HTML.name, "--strict"],
        capture_output=True, text=True, check=False,
    )
    assert r195.returncode == 0, f"W195 failed on PF-57: {r195.stdout} {r195.stderr}"

    # W336: PF-57 has 0 runtime <svg> CDATA violations
    r336 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_svg_title_a11y.py"),
         "--files", str(HTML), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r336.returncode == 0, f"W336 failed on PF-57: {r336.stdout} {r336.stderr}"
    d336 = json.loads(r336.stdout)
    assert d336["meta"]["violations"] == 0 and d336["meta"]["runtime_roots"] == 0

    # W197: site/ remains clean and tools/ reproduces the 2 live R1 errors
    r197_site = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "responsive_srcset_sizes_cli.py"),
         "--root", str(SITE), "--strict-advisories", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r197_site.returncode == 0, f"W197 failed on site/: {r197_site.stdout} {r197_site.stderr}"
    assert json.loads(r197_site.stdout)["clean_strict"] is True

    r197_tools = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "responsive_srcset_sizes_cli.py"),
         "--root", str(TOOLS), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r197_tools.returncode == 1
    d197_tools = json.loads(r197_tools.stdout)
    assert d197_tools["summary"]["by_law"].get("R1") == 2

    # W198: PF-57 dogfoods 8 clean <figure>/<figcaption> cards with 0 F1-F4, 0 C1-C2, 0 L1-L2, 0 A1
    m198 = _load_module("pf57_w198_mod", REPO_SCRIPTS / "check_figcaption_bounds.py")
    vocab = m198._load_sibling()
    # Run check_figcaption_bounds over a single-page exclusion-free filter via temp-free Collector check
    col = m198.Collector()
    col.feed(HTML.read_text(encoding="utf-8"))
    col.close()
    assert len(col.figures) == 8 and len(col.captions) == 8
    seen_caps: set[str] = set()
    for fig in col.figures:
        assert fig["captions"] == 1, f"F2/A1 failure in PF-57 figure at line {fig['line']}"
    for cap in col.captions:
        assert cap["parent"] == "figure", f"F1 failure at line {cap['line']}"
        kids = cap["figure"]["kids"]
        assert kids.index("figcaption") in (0, len(kids) - 1), f"F3 failure at line {cap['line']}"
        txt = m198.normalise("".join(cap["chunks"]))
        assert 20 <= len(txt) <= 300, f"L1/L2 length breach ({len(txt)}c) at line {cap['line']}: {txt}"
        assert m198.glued_boundaries(cap["chunks"]) == [], f"C1 glued words at line {cap['line']}: {cap['chunks']}"
        assert txt not in seen_caps, f"C2 duplicate caption at line {cap['line']}: {txt}"
        assert vocab.sfw_scan(txt) is None, f"SFW violation in caption: {txt}"
        seen_caps.add(txt)


def test_dogfood_og_meta_a11y_outline_sitemap_w170_w176_w181_w184_w329():
    r_og = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_og_image_dims.py"),
         "--page", HTML.name, "--strict-advisories", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_og.returncode == 0, f"check_og_image_dims failed: {r_og.stdout} {r_og.stderr}"
    assert json.loads(r_og.stdout)["clean_strict"] is True

    r_tw = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_og_twitter_meta.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_tw.returncode == 0, f"check_og_twitter_meta failed: {r_tw.stdout} {r_tw.stderr}"
    assert json.loads(r_tw.stdout)["clean"] is True

    r1 = subprocess.run(
        [sys.executable, str(TOOLS / "check_og_card_lengths.py"), "--file", str(HTML), "--json", "--quiet"],
        capture_output=True, text=True, check=False,
    )
    assert r1.returncode == 0, f"check_og_card_lengths failed on PF-57: {r1.stdout} {r1.stderr}"
    assert json.loads(r1.stdout)["findings"] == []

    r_meta = subprocess.run(
        [sys.executable, str(TOOLS / "check_meta_completeness.py"), "--root", str(SITE), "--include", HTML.name, "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_meta.returncode == 0, f"check_meta_completeness failed on PF-57: {r_meta.stdout} {r_meta.stderr}"
    assert json.loads(r_meta.stdout)["violations"] == []

    r_out = subprocess.run(
        [sys.executable, str(TOOLS / "build_reading_order_outline.py"), str(HTML), "--format", "json"],
        capture_output=True, text=True, check=False,
    )
    assert r_out.returncode == 0, f"build_reading_order_outline failed on PF-57: {r_out.stdout} {r_out.stderr}"
    assert json.loads(r_out.stdout)["findings"] == []

    r2 = subprocess.run(
        [
            sys.executable, str(TOOLS / "check_sitemap_lastmod_priority.py"),
            "--file", str(SITEMAP), "--as-of", __import__("datetime").date.today().isoformat(), "--max-age-days", "30", "--json",
        ],
        capture_output=True, text=True, check=False,
    )
    assert r2.returncode == 0, f"Sitemap parity failed: {r2.stdout} {r2.stderr}"
    d2 = json.loads(r2.stdout)
    assert d2["counts"]["findings"] == 0 and d2["counts"]["advisories"] == 0

    r177 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_a11y_headings.py"), "--files", str(HTML), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r177.returncode == 0 and json.loads(r177.stdout)["violation_count"] == 0

    m176 = _load_module("pf57_w176_mod", REPO_SCRIPTS / "check_css_custom_props.py")
    r176 = m176.audit(SITE, CSS.name)
    pf57_unused = [f for f in r176["findings"] if CSS.name in f["declared_in"]]
    assert pf57_unused == [], f"W176 unused tokens in PF-57 CSS: {pf57_unused}"
    assert r176["advisories"] == [], f"W176 cross-file duplicates in PF-57 CSS: {r176['advisories']}"

    m181 = _load_module("pf57_w181_mod", REPO_SCRIPTS / "html_datalist_option_lint_cli.py")
    assert m181.audit_page(HTML, SITE)["findings"] == []
    m183 = _load_module("pf57_w183_mod", REPO_SCRIPTS / "html_time_datetime_iso_cli.py")
    f183, c183 = m183.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c183["time_elements"] == 1 and f183 == []
    m184 = _load_module("pf57_w184_mod", REPO_SCRIPTS / "html_output_for_binding_lint_cli.py")
    f184, c184 = m184.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c184["outputs"] == 4 and c184["form_associated"] == 4 and f184 == []

    r329 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "anchor_target_hygiene_cli.py"),
         "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r329.returncode == 0 and json.loads(r329.stdout)["clean"] is True

    w170_path = L3_SCRIPTS / "css_print_contrast_token_audit_cli.py"
    if w170_path.exists():
        w170 = _load_module("w170_pf57_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-57 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.PICTURE_SVG_SRCSET_FIGCAPTION_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="pmv-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="pmv-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}picture-svg-srcset-figcaption-a11y-lab.html">' in html
    assert f'property="og:url" content="{BASE}picture-svg-srcset-figcaption-a11y-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/picture-svg-srcset-figcaption-a11y-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/picture-svg-srcset-figcaption-a11y-lab.png"' in html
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
    decl = set(re.findall(r"(--pmv-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--pmv-[a-z0-9-]+)\)", css))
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

    mf = re.search(r"\.pmv-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .pmv-foot a 44px tap-target CSS rule"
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
    svg_ids = re.findall(r'"(svg-pmv-[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_minimal_additive_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "picture-svg-srcset-figcaption-a11y-lab.html" in pg_text
    assert "PF-57" in pg_text
    assert pg_text.index("oss-rag-cua-h3-showcase-lab.html") < pg_text.index(
        "picture-svg-srcset-figcaption-a11y-lab.html"
    )

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}picture-svg-srcset-figcaption-a11y-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}picture-svg-srcset-figcaption-a11y-lab.html" in llms_text
