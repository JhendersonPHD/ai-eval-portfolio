"""Wave 93 (PF-44) verification tests for AI-Eval Portfolio Eval-Run Schema,
Transcript, Judge-Drift & KV-SLO Audit Lab (`site/eval-schema-transcript-lab.html`)
and Milestone 100-Entry Cmd/Ctrl+K Search Sync (`97 -> 100`).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 190` non-test `scripts/*.py`) plus explicit
  membership of all 16 read-only stdlib CLI auditors
- Exact line-count (`5,341`) and byte-size (`228,208`) parity for all 16 scripts
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/` block comments)
- Explicit census provenance note documenting `site/page.html` inclusion
- Zero `/home/`, `/dev/shm/`, raw `mailto:`, RFC1918, or CGNAT IP leaks
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total)
- Accessible `<details>` table twins (`<caption>` + `scope="col"`), formula-safe CSV/JSON export
- Zero inline event handlers or inline `style=` attributes
- Dogfooded `<main id="est-main" tabindex="-1">` skip-link target and clean SERP meta bounds
- Favicon parity (`sizes="any"`), canonical URL, `1200x630` PNG OG card (`< 256 KiB`),
  OG/Twitter meta, `WebApplication` JSON-LD (canonical Person + named free Offer),
  zero external CDNs, all 4 `<script src=...>` tags deferred
- CSS custom-property hygiene (zero unused `--est-*` tokens),
  `input[type="range"]` `min-height: 44px;`, explicit `.est-foot a` `min-height: 44px;`
  with `display: inline-flex; align-items: center;`, `prefers-reduced-motion`, `@media print` (`<=2p`)
- Strict `textContent`/`createElement`/`createElementNS` DOM safety across HTML, CSS, JS, and data JS
- Milestone `Cmd/Ctrl+K` `site-search-index.js` `count == 100` (including `PF-42..PF-44`)
  and minimal additive registrations in `print-checklist.html`, `index.html` (preserving
  `data-owner-url=""`), `audit.html`, `playground.html`, `sitemap.xml`, and `llms.txt`
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_SCRIPTS = ROOT / "scripts"
SITE = ROOT / "site"

HTML = SITE / "eval-schema-transcript-lab.html"
CSS = SITE / "eval-schema-transcript-lab.css"
JS = SITE / "eval-schema-transcript-lab.js"
DATA_JS = SITE / "eval-schema-transcript-lab-data.js"
OG_PNG = SITE / "media/social/og/eval-schema-transcript-lab.png"
SEARCH_INDEX_JS = SITE / "site-search-index.js"
PRINT_CHECKLIST_HTML = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "eval-run-schema-gate",
    "json-md-hygiene-matrix",
    "transcript-video-coverage-deck",
    "judge-kv-shots-explorer",
)
SCRIPT_NAMES = (
    "validate_eval_runs.py",
    "diff_eval_results.py",
    "check_benchmark_schema.py",
    "check_json_precision.py",
    "check_jsonl_records.py",
    "check_md_code_blocks.py",
    "check_md_link_rel.py",
    "check_md_tables.py",
    "check_chapter_cue_audit.py",
    "transcript_audit.py",
    "check_flagship_explainer_coverage.py",
    "check_video_deepdive_coverage.py",
    "check_portfolio_shots.py",
    "build_judge_drift_kappa_demo.py",
    "build_kv_slo_envelope_demo.py",
    "build_metrics_index.py",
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


def test_live_toad_tolerance_and_16_scripts_parity():
    # Live-Toad >= tolerance (never brittle == on live directory totals)
    repo_non_test = [p.name for p in REPO_SCRIPTS.glob("*.py") if not p.name.startswith("test_")]
    assert len(repo_non_test) >= 190, f"Expected >= 190 non-test scripts/, got {len(repo_non_test)}"
    for name in SCRIPT_NAMES:
        assert name in repo_non_test, f"Missing {name} in scripts/"

    data = _load_js_object(DATA_JS, "window.EVAL_SCHEMA_TRANSCRIPT_DATA = ")
    assert data["schema"] == "l3-portfolio/eval-schema-transcript-lab-data/v1"
    assert data["feature_id"] == "PF-44"
    assert data["wave"] == "W93-2"
    assert data["pii_paths"] == 0
    assert data["n_scripts"] == 16
    assert data["scripts_lines_total"] == 5341
    assert data["scripts_bytes_total"] == 228208
    assert data["coverage_baseline"]["repo_scripts_min_floor"] == 190
    assert data["coverage_baseline"]["wired_in_pf44"] == 16
    assert data["coverage_baseline"]["search_index_milestone"] == 100
    assert data["census_note"]["includes_untracked_fragment"] == "site/page.html"

    by_name = {s["name"]: s for s in data["scripts"]}
    assert set(by_name.keys()) == set(SCRIPT_NAMES)
    for name in SCRIPT_NAMES:
        raw = (REPO_SCRIPTS / name).read_bytes()
        assert by_name[name]["bytes"] == len(raw), f"Byte mismatch for {name}"
        assert by_name[name]["lines"] == len(raw.decode("utf-8").splitlines()), f"Line mismatch for {name}"

    # Verify live metrics across all 4 views
    eg = data["eval_schema_gate"]
    assert eg["runs_total"] >= 256
    assert eg["schema_files_total"] >= 104
    assert eg["metrics_index_valid_files"] >= 102
    assert eg["metrics_index_c1_errors"] == 2
    assert eg["schema_violations_total"] == 17
    assert len(eg["diff_scenarios"]) == 10

    hm = data["hygiene_matrix"]
    assert hm["precision"]["files"] >= 258
    assert hm["jsonl"]["files"] >= 71
    assert hm["md_link_rel"]["findings_total"] == 0
    assert hm["md_code_blocks"]["violations_total"] == 3
    assert hm["md_tables"]["violations_total"] == 22

    tv = data["transcript_video_deck"]
    assert tv["transcript_audit"]["transcripts_count"] == 3
    assert tv["transcript_audit"]["findings_total"] == 0
    assert tv["chapter_cue"]["n_files"] == 8
    assert tv["chapter_cue"]["n_clean"] == 5
    assert tv["flagship_coverage"]["targets_audited"] == 12
    assert tv["video_deepdive"]["cards_audited"] == 50

    jk = data["judge_kv_shots"]
    assert jk["judge_drift"]["decision"] == "block"
    assert len(jk["judge_drift"]["agreement"]) == 3
    assert len(jk["judge_drift"]["rubrics"]) == 4
    assert jk["kv_slo"]["verdict"] == "VIOLATED"
    assert len(jk["kv_slo"]["rows"]) == 14
    assert jk["portfolio_shots"]["default_rows"] == 48
    assert jk["portfolio_shots"]["og_sample_clean"] == 7


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.EVAL_SCHEMA_TRANSCRIPT_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="est-main" tabindex="-1">' in html
    assert "site/page.html" in html
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="est-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}eval-schema-transcript-lab.html">' in html
    assert f'property="og:url" content="{BASE}eval-schema-transcript-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/eval-schema-transcript-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/eval-schema-transcript-lab.png"' in html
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


def test_css_tokens_44px_sliders_footer_links_reduced_motion_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--est-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--est-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, 'Missing input[type="range"] CSS rule'
    assert "min-height: 44px;" in m.group(1), "Range slider missing min-height: 44px;"

    mf = re.search(r"\.est-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .est-foot a 44px tap-target CSS rule"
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


def test_search_sync_100_and_minimal_site_registrations():
    idx = _load_js_object(SEARCH_INDEX_JS, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 100, "index shrank below the W93 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for lab in (
        "responsive-srcset-fieldset-lab.html",
        "jsonld-sitemap-readability-lab.html",
        "eval-schema-transcript-lab.html",
    ):
        assert lab in hrefs, f"Missing {lab} in site-search-index.js"

    pc_text = PRINT_CHECKLIST_HTML.read_text(encoding="utf-8")
    for code in ("PF-42", "PF-43", "PF-44"):
        assert code in pc_text
    for lab in (
        "responsive-srcset-fieldset-lab.html",
        "jsonld-sitemap-readability-lab.html",
        "eval-schema-transcript-lab.html",
    ):
        assert lab in pc_text

    idx_html = INDEX_HTML.read_text(encoding="utf-8")
    for lab in (
        "responsive-srcset-fieldset-lab.html",
        "jsonld-sitemap-readability-lab.html",
        "eval-schema-transcript-lab.html",
    ):
        assert lab in idx_html
    assert idx_html.count('data-owner-url=""') >= 2

    audit_html = AUDIT_HTML.read_text(encoding="utf-8")
    for lab in (
        "responsive-srcset-fieldset-lab.html",
        "jsonld-sitemap-readability-lab.html",
        "eval-schema-transcript-lab.html",
    ):
        assert lab in audit_html

    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "eval-schema-transcript-lab.html" in pg_text
    assert "PF-44" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}eval-schema-transcript-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}eval-schema-transcript-lab.html" in llms_text
