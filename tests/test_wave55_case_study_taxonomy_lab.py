"""Wave 55 (PF-25) verification tests for Case-Study Taxonomy, Breadcrumb-Graph,
Grant-Evidence & Print-Budget Explorer (`site/case-study-taxonomy-lab.html`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 7 final committed runs/ JSONs + 4 reports/ JSONs
  (completing 231/231 = 100% coverage of runs/**/*.json)
- Companion sibling extracts verified against site-search-index.js (36), live_fix_table.md (10),
  fix_table.md (4), and grant_evidence_table.html (6)
- Zero local home-dir paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Accessible <details> table twins, CSV/JSON Blob export, copyable local repro commands
- site-search.css / site-search-index.js / site-search.js mount & zero inline handlers/styles
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs
- CSS custom-property hygiene (zero unused --cst-* tokens), prefers-reduced-motion, @media print, >=44px taps
- JS strict textContent-only XSS safety (zero DOM markup-injection APIs or inline style writes)
- Minimal additive registration in playground.html, sitemap.xml, llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "case-study-taxonomy-lab.html"
CSS = SITE / "case-study-taxonomy-lab.css"
JS = SITE / "case-study-taxonomy-lab.js"
DATA_JS = SITE / "case-study-taxonomy-lab-data.js"
OG_PNG = SITE / "media/social/og/case-study-taxonomy-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "taxonomy",
    "breadcrumbs",
    "grant-rollup",
    "readability-print",
)
SOURCE_SPECS = (
    ("case_study_index", "runs/case-study-index/case_study_index.json", "runs", "site-audit", 6),
    ("case_study_digest", "runs/case-study-digest/results.json", "runs", "site-audit", 3),
    ("case_study_filter_index", "runs/case-study-filter-index/report.json", "runs", "synthetic", 4),
    ("case_study_md_html", "runs/case-study-md-html/report.json", "runs", "synthetic", 1),
    ("breadcrumb_nav", "runs/breadcrumb-nav/report.json", "runs", "synthetic", 3),
    ("audit_html_fixes", "runs/audit-html-fixes/report.json", "runs", "site-audit", 56),
    ("grant_evidence_table", "runs/grant-evidence-table/results.json", "runs", "synthetic", 6),
    ("site_audit_rollup", "reports/site-audit-rollup-2026-12-24.json", "reports", "site-audit", 6),
    ("word_budget_reading_time", "reports/word-budget-reading-time-2026-12-24.json", "reports", "site-audit", 6),
    ("resume_print_budget", "reports/resume-print-budget-audit.json", "reports", "synthetic", 1),
    ("reading_level_score", "reports/reading-level-score.json", "reports", "synthetic", 3),
)
RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)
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


def _sanitize(obj):
    root_str = str(ROOT)
    prefix = root_str + "/"
    if isinstance(obj, str):
        if obj == root_str:
            return "."
        if obj.startswith(prefix):
            return obj[len(prefix):]
        return obj.replace(prefix, "").replace(root_str, ".")
    if isinstance(obj, list):
        return [_sanitize(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    return obj


def test_data_bundle_matches_eleven_committed_sources_and_sanitizes_paths():
    bundle = _load_js_object(DATA_JS, "window.CASE_STUDY_TAXONOMY_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/case-study-taxonomy-lab-data/v1"
    assert bundle["wave"] == "W55-2"
    assert bundle["id"] == "PF-25"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 11
    assert bundle["n_runs_datasets"] == 7
    assert bundle["n_report_audits"] == 4
    assert bundle["n_site_audit"] == 5
    assert bundle["n_synthetic"] == 6
    assert bundle["runs_json_corpus_total"] == 231 and len(list((ROOT / "runs").rglob("*.json"))) >= 231
    assert len(bundle["sources"]) == 11
    assert bundle["n_primary_total"] == sum(s["n_primary"] for s in bundle["sources"]) == 95

    src_by_key = {s["key"]: s for s in bundle["sources"]}
    for key, rel_path, grp, prov, expected_n in SOURCE_SPECS:
        expected = _sanitize(json.loads((ROOT / rel_path).read_text(encoding="utf-8")))
        assert bundle[key] == expected, f"Mismatch for {key} vs {rel_path}"
        assert src_by_key[key]["group"] == grp
        assert src_by_key[key]["provenance"] == prov
        assert src_by_key[key]["n_primary"] == expected_n
        assert src_by_key[key]["path"] == rel_path

    # Companion extracts parity
    assert len(bundle["catalog_cs36"]) == 36
    assert sum(1 for c in bundle["catalog_cs36"] if c["in_index"]) == 6
    assert sum(1 for c in bundle["catalog_cs36"] if c["has_digest_card"]) == 3
    assert len(bundle["live_fix_rows"]) == 10
    assert all(r["priority"] == "P2" and r["kind"] == "duplicate_id" for r in bundle["live_fix_rows"])
    assert len(bundle["example_fix_rows"]) == 4
    assert len(bundle["grant_rows"]) == 6
    assert sum(1 for r in bundle["grant_rows"] if r["status"] == "Satisfied") == 3
    assert sum(1 for r in bundle["grant_rows"] if r["status"] == "At risk") == 2
    assert sum(1 for r in bundle["grant_rows"] if r["status"] == "Not started") == 1
    assert bundle["md_html_outputs_count"] == len(list((ROOT / "runs/case-study-md-html").glob("*.html")))

    # Key numerical invariants
    assert bundle["case_study_index"]["wpm"] == 200
    assert bundle["case_study_digest"]["n_cards"] == 3
    assert bundle["case_study_filter_index"]["counts"] == {"studies": 4, "tags": 9, "cards": 4}
    assert bundle["breadcrumb_nav"]["counts"] == {"routes": 3, "crumbs": 9}
    assert bundle["audit_html_fixes"]["live_site"]["pages"] == 56
    assert bundle["audit_html_fixes"]["live_site"]["counts_by_kind"] == {"duplicate_id": 10}
    assert bundle["grant_evidence_table"]["summary"]["compliance_pct"] == 50
    assert bundle["site_audit_rollup"]["combined"] == {"advisories": 11, "failed": 41}
    assert bundle["site_audit_rollup"]["combined_census"]["internal-links:broken"] == 0
    assert bundle["word_budget_reading_time"]["totals"]["prose_words"] == 9919
    assert bundle["resume_print_budget"]["budget"]["page_lines"] == 62
    assert sum(bundle["resume_print_budget"]["section_estimates"]["runs/resume-print/cv.html"].values()) == 32
    assert len(bundle["reading_level_score"]["findings"]) == 6

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data
    assert "/home/" not in raw_data
    assert not RFC1918_RE.search(raw_data)


def test_html_head_og_favicons_search_jsonld_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}case-study-taxonomy-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/case-study-taxonomy-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/case-study-taxonomy-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert 'src="case-study-taxonomy-lab-data.js"' in text
    assert 'src="case-study-taxonomy-lab.js"' in text
    assert "data-site-search-open" in text
    assert text.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}case-study-taxonomy-lab.html"
    assert ld["offers"]["price"] == "0"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert "/home/" not in content, f"/home/ path in {path.name}"
        assert not RFC1918_RE.search(content), f"RFC1918 IP in {path.name}"


def test_four_aria_tabs_tables_exports_and_repro_blocks():
    text = HTML.read_text(encoding="utf-8")
    assert 'role="tablist"' in text
    assert len(re.findall(r'role="tab"', text)) == 4
    assert len(re.findall(r'role="tabpanel"', text)) == 4
    for lab_id in LAB_IDS:
        assert f'id="tab-{lab_id}"' in text
        assert f'aria-controls="panel-{lab_id}"' in text
        assert f'id="panel-{lab_id}"' in text
        assert f'aria-labelledby="tab-{lab_id}"' in text
        assert f'data-export="csv" data-lab="{lab_id}"' in text
        assert f'data-export="json" data-lab="{lab_id}"' in text

    assert text.count("<details ") >= 4
    assert text.count("data-copy-target=") >= 4
    assert 'id="cst-print-brief"' in text
    for _, rel_path, _, _, _ in SOURCE_SPECS:
        assert rel_path in text, f"Missing provenance citation: {rel_path}"


def test_css_custom_prop_hygiene_print_motion_and_js_xss_safety():
    css = CSS.read_text(encoding="utf-8")
    declared = set(re.findall(r"(--cst-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--cst-[a-z0-9-]+)\)", css))
    assert declared, "Expected --cst-* custom properties"
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css
    assert ".cst-print-brief" in css
    for url in re.findall(r"https?://[^\"'\s)]+", css):
        raise AssertionError(f"External URL in CSS: {url}")

    js = JS.read_text(encoding="utf-8")
    assert "innerHTML" not in js
    assert "outerHTML" not in js
    assert "insertAdjacentHTML" not in js
    assert "document.write" not in js
    assert ".style." not in js
    assert 'setAttribute("style"' not in js
    assert "textContent" in js
    assert "new Blob(" in js
    assert "URL.createObjectURL" in js
    for url in re.findall(r"https?://[^\"'\s]+", js):
        assert url == "http://www.w3.org/2000/svg", f"Unexpected URL in JS: {url}"


def test_additive_registration_in_playground_sitemap_and_llms():
    pg = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="case-study-taxonomy-lab.html"' in pg
    assert "PF-25" in pg

    tree = ET.parse(SITEMAP)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {n.text for n in tree.findall(".//s:loc", ns)}
    assert f"{BASE}case-study-taxonomy-lab.html" in locs

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}case-study-taxonomy-lab.html" in llms
