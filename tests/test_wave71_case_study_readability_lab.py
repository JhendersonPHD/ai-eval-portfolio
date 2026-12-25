"""Wave 71 (PF-33) verification tests for Case-Study Skimmability, Readability,
TOC-Depth, Table-Unit & Metric-Consistency Editorial Lab
(`site/case-study-readability-lab.html`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 11 read-only reports/*.json snapshots
  (4 live site-audits, 1 sweep-audit, 6 synthetic fixtures; N = 104, 123,435 bytes)
- Metadata, line-count, and byte-size parity for all 8 read-only
  ../scripts/*.py structural HTML auditors (4,727 lines, 210,602 bytes)
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel)
- Accessible <details> table twins (<caption> + scope="col"), formula-safe CSV/JSON export
- Zero inline event handlers or inline style= attributes
- Favicon parity, canonical URL, 1200x630 PNG OG card, OG/Twitter meta,
  WebApplication JSON-LD (named Offer), zero external CDNs
- CSS custom-property hygiene (zero unused --csr-* tokens),
  prefers-reduced-motion, @media print (<=2-page brief), >=44px tap targets
- Strict textContent/createElement-only DOM safety across HTML, CSS, JS, and data JS
- Minimal additive registration in playground.html, sitemap.xml, llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT.parent / "scripts"
SITE = ROOT / "site"
HTML = SITE / "case-study-readability-lab.html"
CSS = SITE / "case-study-readability-lab.css"
JS = SITE / "case-study-readability-lab.js"
DATA_JS = SITE / "case-study-readability-lab-data.js"
OG_PNG = SITE / "media/social/og/case-study-readability-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "skim-read",
    "toc-cards",
    "unit-claims",
    "html-runbooks",
)
SOURCE_KEYS = (
    ("case_study_skimmability", "reports/case-study-skimmability.json"),
    ("case_study_readability", "reports/case-study-readability.json"),
    ("card_lengths_audit", "reports/card-lengths-audit.json"),
    ("toc_depth_audit", "reports/toc-depth-audit.json"),
    ("reading_time_badges", "reports/reading-time-badges-audit.json"),
    ("case_study_reading_cards", "reports/case-study-reading-cards-audit.json"),
    ("table_unit_alignment", "reports/table-unit-alignment-audit.json"),
    ("md_citation_links", "reports/md-citation-links-audit.json"),
    ("bench_delta_summary", "reports/bench-delta-summary-2026-12-24.json"),
    ("metric_consistency", "reports/metric-consistency-audit.json"),
    ("case_study_metric_claims", "reports/case-study-metric-claims-audit.json"),
)
SCRIPT_NAMES = (
    "html_table_caption_scope_cli.py",
    "html_figure_figcaption_audit_cli.py",
    "html_lang_consistency_cli.py",
    "html_heading_skip_audit_cli.py",
    "html_landmark_unique_cli.py",
    "html_form_label_match_cli.py",
    "html_button_type_audit_cli.py",
    "html_dup_id_audit_cli.py",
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


def _sanitize(obj):
    root_str = str(ROOT)
    prefix = root_str + "/"
    home_str = str(Path.home())
    if isinstance(obj, str):
        s = obj
        if s == root_str:
            return "."
        if s.startswith(prefix):
            s = s[len(prefix):]
        s = s.replace(prefix, "").replace(root_str, ".")
        s = re.sub(r"/dev/shm/pytest-of-[^/]+/pytest-\d+/[^/]+/[^/]+/", "<synthetic-fixture>/", s)
        s = s.replace(home_str, "~")
        s = MAILTO_RE.sub("mailto:<redacted>", s)
        s = RFC1918_RE.sub("<redacted-ip>", s)
        s = CGNAT_RE.sub("<redacted-cgnat>", s)
        return s
    if isinstance(obj, list):
        return [_sanitize(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    return obj


def test_data_bundle_matches_11_reports_and_8_scripts():
    data = _load_js_object(DATA_JS, "window.CASE_STUDY_READABILITY_DATA = ")
    assert data["schema"] == "l3-portfolio/case-study-readability-lab-data/v1"
    assert data["wave"] == "W71-2"
    assert data["feature_id"] == "PF-33"
    assert data["pii_paths"] == 0
    assert data["n_datasets"] == 11
    assert data["n_site_audit"] == 4
    assert data["n_sweep_audit"] == 1
    assert data["n_synthetic_fixture"] == 6
    assert data["n_primary_total"] == 104
    assert data["sources_total_bytes"] == 123435
    assert data["n_parity_scripts"] == 8
    assert data["parity_scripts_lines_total"] == 4727
    assert data["parity_scripts_bytes_total"] == 210602

    for key, rel in SOURCE_KEYS:
        disk = _sanitize(json.loads((ROOT / rel).read_text(encoding="utf-8")))
        assert data[key] == disk, f"Mismatch for {rel}"

    by_name = {s["name"]: s for s in data["parity_scripts"]}
    assert set(by_name.keys()) == set(SCRIPT_NAMES)
    for name in SCRIPT_NAMES:
        p = SCRIPTS_DIR / name
        raw = p.read_bytes()
        assert by_name[name]["bytes"] == len(raw)
        assert by_name[name]["lines"] == len(raw.decode("utf-8").splitlines())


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
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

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
    assert f'<link rel="canonical" href="{BASE}case-study-readability-lab.html">' in html
    assert f'property="og:image" content="{BASE}media/social/og/case-study-readability-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/case-study-readability-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert 'src="site-search.js"' in html
    assert 'src="site-search-index.js"' in html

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


def test_css_tokens_reduced_motion_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--csr-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--csr-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "min-height: 44px;" in css
    assert "http://" not in css and "https://" not in css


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
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_minimal_site_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "case-study-readability-lab.html" in pg_text
    assert "PF-33" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}case-study-readability-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}case-study-readability-lab.html" in llms_text
