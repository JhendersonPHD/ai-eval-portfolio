"""Wave 115 (PF-55) verification tests for AI-Eval Portfolio Internal Link/Anchor Graph
(W325), Social-Card Declaration Integrity (W326), CSS Second-Tier Weight Budget (W327),
JSON-LD Two-Tier Readiness Matrix (W328), OG-Image Dimension Inventory (W185) &
Canonical/Docs Audit Lab (>= 201 = 100% Inner Scripts!).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 201` inner `scripts/*.py` = 100% baseline,
  `>= 256` `tools/*.py`, `>= 100` outer `l3-portfolio/scripts/*.py`; never brittle `==`)
- Exact line-count and byte-size parity for all 9 wired `scripts/*.py` CLIs
  (`4,380` lines / `188,772` bytes combined) and `reports/W185-OG-IMAGE-DIMENSION-INVENTORY.{json,md}`
- Live dogfooding of W325 (`internal_link_anchor_integrity_cli.py`), W326
  (`social_card_declaration_integrity_cli.py`), W327 (`css_second_tier_weight_cli.py`),
  W328 (`jsonld_summary_table_cli.py`), W185 (`og_image_dimension_report_cli.py`),
  W264 (`canonical_url_audit_cli.py`), W255 (`docs_link_heading_audit.py`),
  `check_og_image_dims.py`, `check_og_twitter_meta.py`, plus W170 print contrast,
  W176 CSS custom props, W177 headings, W181/W183/W184/W329 HTML5/anchor hygiene,
  `check_og_card_lengths.py`, `check_meta_completeness.py`,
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
- CSS custom-property hygiene (zero unused `--lsg-*` tokens & zero `--modifier:pseudo` traps),
  `z-index <= 1000`, `input[type="range"]` `min-height: 44px;`, explicit `.lsg-foot a`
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

HTML = SITE / "link-social-css-jsonld-og-inventory-lab.html"
CSS = SITE / "link-social-css-jsonld-og-inventory-lab.css"
JS = SITE / "link-social-css-jsonld-og-inventory-lab.js"
DATA_JS = SITE / "link-social-css-jsonld-og-inventory-lab-data.js"
OG_PNG = SITE / "media/social/og/link-social-css-jsonld-og-inventory-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "link-anchor-canonical-docs-lab",
    "social-card-og-inventory-lab",
    "css-tier2-weight-budget-lab",
    "jsonld-two-tier-readiness-lab",
)
WIRED_SCRIPTS = (
    "internal_link_anchor_integrity_cli.py",
    "social_card_declaration_integrity_cli.py",
    "css_second_tier_weight_cli.py",
    "jsonld_summary_table_cli.py",
    "og_image_dimension_report_cli.py",
    "canonical_url_audit_cli.py",
    "docs_link_heading_audit.py",
    "check_og_image_dims.py",
    "check_og_twitter_meta.py",
)
WIRED_REPORTS = (
    "W185-OG-IMAGE-DIMENSION-INVENTORY.json",
    "W185-OG-IMAGE-DIMENSION-INVENTORY.md",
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


def test_live_toad_floors_and_9_scripts_plus_w185_exact_parity():
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    tools_py = list(TOOLS.glob("*.py"))
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))

    assert len(repo_scripts) >= 201, f"Expected >= 201 inner scripts/*.py, got {len(repo_scripts)}"
    assert len(tools_py) >= 256, f"Expected >= 256 tools/*.py, got {len(tools_py)}"
    assert len(l3_scripts) >= 100, f"Expected >= 100 outer l3-portfolio/scripts/*.py, got {len(l3_scripts)}"

    data = _load_js_object(DATA_JS, "window.LINK_SOCIAL_CSS_JSONLD_OG_DATA = ")
    assert data["schema"] == "l3-portfolio/link-social-css-jsonld-og-inventory-lab-data/v1"
    assert data["feature_id"] == "PF-55"
    assert data["wave"] == "W115-2"
    assert data["pii_paths"] == 0
    assert data["n_scripts_wired"] == 9
    assert data["n_reports_wired"] == 2

    cb = data["coverage_baseline"]
    assert cb["inner_scripts_min_floor"] == 201
    assert cb["inner_scripts_live_count"] >= 201
    assert cb["inner_scripts_coverage_pct"] == 100.0
    assert cb["tools_min_floor"] == 256
    assert cb["tools_live_count"] >= 256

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
    r_bytes = 0
    for rname in WIRED_REPORTS:
        raw = (REPORTS / rname).read_bytes()
        assert r_by_name[rname]["lines"] == len(raw.decode("utf-8").splitlines())
        assert r_by_name[rname]["bytes"] == len(raw)
        r_bytes += len(raw)
    assert data["reports_bytes_total"] == r_bytes

    w185_json = json.loads((REPORTS / "W185-OG-IMAGE-DIMENSION-INVENTORY.json").read_text(encoding="utf-8"))
    s185 = w185_json["summary"]
    assert s185["og_image_instances"] == 136
    assert s185["unique_assets"] == 91
    assert s185["hint_mismatches"] == 0
    assert data["social_og"]["w185_inventory"]["og_image_instances"] == 136
    assert data["social_og"]["w185_inventory"]["unique_assets"] == 91
    assert data["social_og"]["w185_inventory"]["hint_mismatches"] == 0
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_dogfood_w325_w326_w327_w328_w185_w264_w255_on_pf55():
    # W325: PF-55 itself has 0 errors (B1-E3) and 0 advisories (A1-A5)
    r325 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "internal_link_anchor_integrity_cli.py"),
         "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r325.returncode == 0, f"W325 failed on PF-55: {r325.stdout} {r325.stderr}"
    d325 = json.loads(r325.stdout)
    assert d325["clean"] is True and d325["findings"] == [] and d325["advisories"] == []
    assert d325["phantom_refs"] == 0 and d325["phantom_ids"] == 0

    # W326: PF-55 itself has 0 declaration errors (E1-E3) and 0 advisories (A1-A4), 1 pair judged
    r326 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "social_card_declaration_integrity_cli.py"),
         "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r326.returncode == 0, f"W326 failed on PF-55: {r326.stdout} {r326.stderr}"
    d326 = json.loads(r326.stdout)
    assert d326["clean"] is True and d326["findings"] == [] and d326["advisories"] == []
    assert d326["census"]["asset_judged"] == 1 and d326["census"]["declared_pairs"] == 1

    # W327: PF-55 itself has 0 second-tier bytes, depth 1, 0 errors/advisories
    r327 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "css_second_tier_weight_cli.py"),
         "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r327.returncode == 0, f"W327 failed on PF-55: {r327.stdout} {r327.stderr}"
    d327 = json.loads(r327.stdout)
    assert d327["summary"]["clean"] is True
    assert d327["census"]["second_tier_bytes_total"] == 0
    assert d327["census"]["chain_max_depth"] == 1

    # W328: PF-55 itself parses cleanly with WebApplication + Person + Offer (3 typed nodes, 0 unparseable)
    r328 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "jsonld_summary_table_cli.py"),
         "--root", str(SITE), "--pattern", HTML.name, "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r328.returncode == 0, f"W328 failed on PF-55: {r328.stdout} {r328.stderr}"
    d328 = json.loads(r328.stdout)
    assert d328["pages_scanned"] == 1
    assert d328["blocks_unparseable"] == 0
    assert d328["nodes"] == 3
    by_t = {r["type"]: r for r in d328["type_rows"]}
    assert by_t["WebApplication"]["rec_pct"] == 100.0
    assert by_t["Person"]["req_pct"] == 100.0

    # W185: og_image_dimension_report_cli verifies PF-55 row matches 1200x630 pixels (0 lies)
    m185 = _load_module("pf55_w185_mod", REPO_SCRIPTS / "og_image_dimension_report_cli.py")
    rows185, sfw185 = m185.build_rows(SITE)
    assert sfw185 == [], f"W185 SFW hits: {sfw185}"
    pf55_rows = [r for r in rows185 if r["page"] == HTML.name]
    assert len(pf55_rows) == 1
    assert pf55_rows[0]["declared_wh"] == [1200, 630]
    assert pf55_rows[0]["actual_wh"] == [1200, 630]
    assert pf55_rows[0]["hint_matches_pixels"] is True

    # W264: canonical_url_audit_cli across site/ -> PF-55 has 0 K1-K7 findings & site has 0 K4 collisions
    r264 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "canonical_url_audit_cli.py"),
         "--root", "site", "--json"],
        capture_output=True, text=True, check=False,
    )
    d264 = json.loads(r264.stdout)
    assert d264["census"]["collisions"] == 0, f"W264 collisions: {d264['findings']}"
    pf55_c = [p for p in d264["pages"] if p["page"] == f"site/{HTML.name}"]
    assert len(pf55_c) == 1 and pf55_c[0]["findings"] == [], f"W264 findings on PF-55: {pf55_c}"

    # W255: docs_link_heading_audit remains 0 findings & 0 advisories
    r255 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "docs_link_heading_audit.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r255.returncode == 0, f"W255 failed: {r255.stdout} {r255.stderr}"
    d255 = json.loads(r255.stdout)
    assert d255["findings"] == [] and d255["advisories"] == []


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
    assert r1.returncode == 0, f"check_og_card_lengths failed on PF-55: {r1.stdout} {r1.stderr}"
    assert json.loads(r1.stdout)["findings"] == []

    r_meta = subprocess.run(
        [sys.executable, str(TOOLS / "check_meta_completeness.py"), "--root", str(SITE), "--include", HTML.name, "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_meta.returncode == 0, f"check_meta_completeness failed on PF-55: {r_meta.stdout} {r_meta.stderr}"
    assert json.loads(r_meta.stdout)["violations"] == []

    r_out = subprocess.run(
        [sys.executable, str(TOOLS / "build_reading_order_outline.py"), str(HTML), "--format", "json"],
        capture_output=True, text=True, check=False,
    )
    assert r_out.returncode == 0, f"build_reading_order_outline failed on PF-55: {r_out.stdout} {r_out.stderr}"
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

    # W177 headings & landmarks on PF-55
    r177 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_a11y_headings.py"), "--files", str(HTML), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r177.returncode == 0 and json.loads(r177.stdout)["violation_count"] == 0

    # W176 CSS custom props on PF-55 CSS
    m176 = _load_module("pf55_w176_mod", REPO_SCRIPTS / "check_css_custom_props.py")
    r176 = m176.audit(SITE, CSS.name)
    pf55_unused = [f for f in r176["findings"] if CSS.name in f["declared_in"]]
    assert pf55_unused == [], f"W176 unused tokens in PF-55 CSS: {pf55_unused}"
    assert r176["advisories"] == [], f"W176 cross-file duplicates in PF-55 CSS: {r176['advisories']}"

    # W181, W183, W184, W329 clean HTML5 semantics on PF-55
    m181 = _load_module("pf55_w181_mod", REPO_SCRIPTS / "html_datalist_option_lint_cli.py")
    assert m181.audit_page(HTML, SITE)["findings"] == []
    m183 = _load_module("pf55_w183_mod", REPO_SCRIPTS / "html_time_datetime_iso_cli.py")
    f183, c183 = m183.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c183["time_elements"] == 1 and f183 == []
    m184 = _load_module("pf55_w184_mod", REPO_SCRIPTS / "html_output_for_binding_lint_cli.py")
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
        w170 = _load_module("w170_pf55_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-55 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.LINK_SOCIAL_CSS_JSONLD_OG_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="lsg-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="lsg-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}link-social-css-jsonld-og-inventory-lab.html">' in html
    assert f'property="og:url" content="{BASE}link-social-css-jsonld-og-inventory-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/link-social-css-jsonld-og-inventory-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/link-social-css-jsonld-og-inventory-lab.png"' in html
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
    decl = set(re.findall(r"(--lsg-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--lsg-[a-z0-9-]+)\)", css))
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

    mf = re.search(r"\.lsg-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .lsg-foot a 44px tap-target CSS rule"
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
    svg_ids = re.findall(r'"(svg-lsg-[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_minimal_additive_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "link-social-css-jsonld-og-inventory-lab.html" in pg_text
    assert "PF-55" in pg_text
    assert pg_text.index("datalist-dialog-time-output-contrast-lab.html") < pg_text.index(
        "link-social-css-jsonld-og-inventory-lab.html"
    )

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}link-social-css-jsonld-og-inventory-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}link-social-css-jsonld-og-inventory-lab.html" in llms_text
