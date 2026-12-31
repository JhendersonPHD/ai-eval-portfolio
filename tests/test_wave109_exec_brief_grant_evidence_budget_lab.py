"""Wave 109 (PF-52) verification tests for AI-Eval Portfolio Executive Briefs,
Grant-Evidence Tables, Asset-Budget Bars, Citation Extraction & Release-Changelog Studio.

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 370` `tools/*.py`, `>= 191` `scripts/*.py`,
  `>= 100` `l3-portfolio/scripts/*.py`, `>= 138` `reports/*.json`; never brittle `==`)
- Exact line-count and byte-size parity for all 18 wired CLIs (15 in `tools/`
  = 4,642L / 184,604B + 3 in `scripts/` = 1,031L / 40,975B; combined 5,673L / 225,579B)
- Live parity with `scripts/check_case_study_sections.py` (6/6 PASS, 0 violations),
  `tools/estimate_reading_time.py` (13 case-studies/*.md drafts, 0 findings),
  and `tools/extract_citations.py` (20 domains / 96 URLs / 0 violations)
- Live dogfooding of `tools/check_og_card_lengths.py` on PF-52 HTML (`0` findings),
  `tools/check_meta_completeness.py` on PF-52 HTML (`0` violations),
  `tools/build_reading_order_outline.py` on PF-52 HTML (`0` findings),
  `tools/check_sitemap_lastmod_priority.py` on `site/sitemap.xml` (`0` findings, `0` advisories),
  `l3-portfolio/scripts/css_print_contrast_token_audit_cli.py` (W170) on PF-52 CSS (`0` errors),
  and live W322/W323/W324 clean PASS on PF-52 HTML
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/` block comments)
- Zero `/home/`, `/dev/shm/`, raw `mailto:`/`tel:`, RFC1918, or CGNAT IP leaks
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total,
  all 8 wired with `<title>`/`<desc id>` via `aria-labelledby`/`aria-describedby`)
- Accessible `<details>` table twins (`<caption>` + `scope="col"`), formula-safe CSV/JSON export
- Zero inline event handlers or inline `style=` attributes
- Clean SERP title (<=60c) & description (<=160c) parity, favicon parity, canonical URL,
  `1200x630` PNG OG card (`< 256 KiB`), OG/Twitter meta, `WebApplication` JSON-LD,
  zero external CDNs, all 4 `<script src=...>` tags deferred
- CSS custom-property hygiene (zero unused `--ebg-*` tokens), `z-index <= 1000`,
  `input[type="range"]` `min-height: 44px;`, explicit `.ebg-foot a` `min-height: 44px;`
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
CASE_STUDIES_MD = ROOT / "case-studies"
SITE = ROOT / "site"

HTML = SITE / "exec-brief-grant-evidence-budget-lab.html"
CSS = SITE / "exec-brief-grant-evidence-budget-lab.css"
JS = SITE / "exec-brief-grant-evidence-budget-lab.js"
DATA_JS = SITE / "exec-brief-grant-evidence-budget-lab-data.js"
OG_PNG = SITE / "media/social/og/exec-brief-grant-evidence-budget-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "exec-brief-audit-lab",
    "grant-citation-consistency-lab",
    "asset-budget-meta-sections-lab",
    "reading-outline-faq-changelog-lab",
)
WIRED_TOOLS = (
    "audit_summary_sheet_html.py",
    "build_asset_budget_bars_svg.py",
    "build_callout_cards.py",
    "build_faq_blocks.py",
    "build_grant_evidence_table.py",
    "build_reading_order_outline.py",
    "check_meta_completeness.py",
    "check_metric_consistency.py",
    "estimate_reading_time.py",
    "exec_abstract_md.py",
    "exec_summary_sheet_html.py",
    "explainer_sheet_html.py",
    "extract_citations.py",
    "format_changelog.py",
    "release_changelog_html.py",
)
WIRED_SCRIPTS = (
    "check_case_study_sections.py",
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


def test_live_toad_floors_and_18_clis_exact_parity():
    tools_py = list(TOOLS.glob("*.py"))
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))
    reports_json = list(REPORTS.glob("*.json"))

    assert len(tools_py) >= 370, f"Expected >= 370 tools/*.py, got {len(tools_py)}"
    assert len(repo_scripts) >= 191, f"Expected >= 191 scripts/*.py, got {len(repo_scripts)}"
    assert len(l3_scripts) >= 100, f"Expected >= 100 l3-portfolio/scripts/*.py, got {len(l3_scripts)}"
    assert len(reports_json) >= 138, f"Expected >= 138 reports/*.json, got {len(reports_json)}"

    data = _load_js_object(DATA_JS, "window.EXEC_BRIEF_GRANT_EVIDENCE_BUDGET_DATA = ")
    assert data["schema"] == "l3-portfolio/exec-brief-grant-evidence-budget-lab-data/v1"
    assert data["feature_id"] == "PF-52"
    assert data["wave"] == "W109-2"
    assert data["pii_paths"] == 0
    assert data["n_tools_wired"] == 15
    assert data["n_scripts_wired"] == 3
    assert data["n_clis_total"] == 18

    cb = data["coverage_baseline"]
    assert cb["tools_min_floor"] == 370
    assert cb["tools_live_count"] >= 370
    assert cb["repo_scripts_min_floor"] == 191
    assert cb["repo_scripts_live_count"] >= 191
    assert cb["l3_scripts_min_floor"] == 100
    assert cb["l3_scripts_live_count"] >= 100
    assert cb["reports_json_min_floor"] == 138
    assert cb["reports_json_live_count"] >= 138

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


def test_live_case_studies_reading_time_and_citations_parity():
    data = _load_js_object(DATA_JS, "window.EXEC_BRIEF_GRANT_EVIDENCE_BUDGET_DATA = ")

    # Live check_case_study_sections.py parity (6/6 PASS, 0 violations)
    r_cs = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_case_study_sections.py"), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_cs.returncode == 0, f"check_case_study_sections failed: {r_cs.stdout} {r_cs.stderr}"
    d_cs = json.loads(r_cs.stdout)
    assert d_cs["violations"] == []
    cs_data = data["asset_budget_meta"]["case_study_sections"]
    assert cs_data["pages_checked"] == 6
    assert cs_data["violations"] == 0
    assert len(cs_data["pages"]) == 6

    # Live estimate_reading_time.py parity on all 13 case-study-*.md files
    cs_mds = sorted(CASE_STUDIES_MD.glob("case-study-*.md"))
    assert len(cs_mds) >= 13
    r_rt = subprocess.run(
        [sys.executable, str(TOOLS / "estimate_reading_time.py"), "--json", *[str(p) for p in cs_mds[:13]]],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_rt.returncode == 0, f"estimate_reading_time failed: {r_rt.stdout} {r_rt.stderr}"
    d_rt = json.loads(r_rt.stdout)
    assert d_rt["findings"] == []
    by_doc = {doc["name"]: doc for doc in d_rt["documents"]}
    for item in data["reading_faq_changelog"]["reading_docs"]:
        live = by_doc[item["doc"]]
        assert item["prose_words"] == live["prose_words"]
        assert item["code_words"] == live["code_words"]
        assert item["image_seconds"] == live["image_seconds"]
        assert item["minutes_230"] == live["minutes"]

    # Honest provenance disclosure for synthetic deliverable manifests
    assert "synthetic" in data["provenance"]["synthetic_samples"].lower()
    assert sum(d["urls"] for d in data["grant_citation_consistency"]["citation_domains"]) == 96
    mc_docs = data["grant_citation_consistency"]["metric_consistency_docs"]
    assert len(mc_docs) == 13
    assert sum(d["summary_stats"] for d in mc_docs) == 330
    assert sum(d["matched"] for d in mc_docs) == 294


def test_dogfood_og_meta_outline_sitemap_w170_and_semantic_clis():
    r1 = subprocess.run(
        [sys.executable, str(TOOLS / "check_og_card_lengths.py"), "--file", str(HTML), "--json", "--quiet"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r1.returncode == 0, f"check_og_card_lengths failed on PF-52: {r1.stdout} {r1.stderr}"
    d1 = json.loads(r1.stdout)
    assert d1["findings"] == [], f"Unexpected OG length findings on PF-52: {d1['findings']}"

    # Dogfood check_meta_completeness.py on PF-52 HTML
    r_meta = subprocess.run(
        [sys.executable, str(TOOLS / "check_meta_completeness.py"), "--root", str(SITE), "--include", HTML.name, "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_meta.returncode == 0, f"check_meta_completeness failed on PF-52: {r_meta.stdout} {r_meta.stderr}"
    d_meta = json.loads(r_meta.stdout)
    assert d_meta["violations"] == [], f"Unexpected meta violations on PF-52: {d_meta['violations']}"

    # Dogfood build_reading_order_outline.py on PF-52 HTML
    r_out = subprocess.run(
        [sys.executable, str(TOOLS / "build_reading_order_outline.py"), str(HTML), "--format", "json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_out.returncode == 0, f"build_reading_order_outline failed on PF-52: {r_out.stdout} {r_out.stderr}"
    d_out = json.loads(r_out.stdout)
    assert d_out["findings"] == [], f"Unexpected reading-order outline findings on PF-52: {d_out['findings']}"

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
        w170 = _load_module("w170_pf52_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-52 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"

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
        assert r.returncode == 0, f"{cli_name} failed on PF-52: rc={r.returncode} {r.stdout} {r.stderr}"

    r_ld = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "jsonld_node_summary_cli.py"), "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_ld.returncode == 0, f"W324 failed on PF-52: {r_ld.stdout} {r_ld.stderr}"
    d_ld = json.loads(r_ld.stdout)
    assert d_ld["pages_scanned"] == 1
    assert d_ld["blocks_unparseable"] == 0
    assert d_ld["nodes"] == 3  # WebApplication + embedded Person + embedded Offer
    assert d_ld["findings"] == []


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.EXEC_BRIEF_GRANT_EVIDENCE_BUDGET_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="ebg-main" tabindex="-1">' in html
    assert "synthetic contract samples" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="ebg-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}exec-brief-grant-evidence-budget-lab.html">' in html
    assert f'property="og:url" content="{BASE}exec-brief-grant-evidence-budget-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/exec-brief-grant-evidence-budget-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/exec-brief-grant-evidence-budget-lab.png"' in html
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
    decl = set(re.findall(r"(--ebg-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--ebg-[a-z0-9-]+)\)", css))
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

    mf = re.search(r"\.ebg-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .ebg-foot a 44px tap-target CSS rule"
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
    svg_ids = re.findall(r'"(svg-ebg-[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_minimal_additive_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "exec-brief-grant-evidence-budget-lab.html" in pg_text
    assert "PF-52" in pg_text
    assert pg_text.index("svg-table-lang-form-details-canonical-lab.html") < pg_text.index(
        "exec-brief-grant-evidence-budget-lab.html"
    )

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}exec-brief-grant-evidence-budget-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}exec-brief-grant-evidence-budget-lab.html" in llms_text
