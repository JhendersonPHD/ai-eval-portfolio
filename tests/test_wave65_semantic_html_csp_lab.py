"""Wave 65 (PF-30) verification tests for Table A11y, Heading-Skip,
Color-Token Contrast, CSP Hardening & HTML Semantic-Attribute Lab
(`site/semantic-html-csp-lab.html`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 10 read-only reports/*.json audits
  (8 site-audit + 2 synthetic fixtures, N = 1,197, 185,358 bytes)
- Metadata, line-count, and byte-size parity for all 8 read-only
  l3-portfolio/scripts/*.py auditors (W144, W148-W302, 4,619 lines, 202,468 bytes)
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel)
- Accessible <details> table twins, formula-safe CSV & JSON Blob export, copy-only CLIs
- Zero inline event handlers or inline style= attributes
- Favicon parity, canonical URL, 1200x630 PNG OG card, OG/Twitter meta,
  WebApplication JSON-LD (named Offer), zero external CDNs
- CSS custom-property hygiene (zero unused --shc-* tokens),
  prefers-reduced-motion, @media print (<=2-page summary), >=44px tap targets
- JS strict textContent-only XSS safety (no innerHTML/outerHTML/
  insertAdjacentHTML/document.write/.style./setAttribute("style"))
- Minimal additive registration in playground.html, sitemap.xml, llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORTFOLIO_SCRIPTS = ROOT.parent / "scripts"
SITE = ROOT / "site"
HTML = SITE / "semantic-html-csp-lab.html"
CSS = SITE / "semantic-html-csp-lab.css"
JS = SITE / "semantic-html-csp-lab.js"
DATA_JS = SITE / "semantic-html-csp-lab-data.js"
OG_PNG = SITE / "media/social/og/semantic-html-csp-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "table-a11y",
    "integrity",
    "contrast-cls",
    "csp-runbook",
)
SOURCE_SPECS = (
    ("table_a11y", "reports/table-a11y-audit.json", "site-audit", "lab1", 614),
    ("heading_skip_links", "reports/heading-skip-links.json", "site-audit", "lab2", 53),
    ("accessibility_label", "reports/accessibility-label-audit.json", "site-audit", "lab2", 69),
    ("fragment_targets", "reports/fragment-targets-audit.json", "site-audit", "lab2", 54),
    ("word_budget_reading_time", "reports/word-budget-reading-time-audit.json", "site-audit", "lab2", 6),
    ("docs_link_heading", "reports/docs-link-heading-audit-2026-12-24.json", "site-audit", "lab2", 56),
    ("color_token_contrast", "reports/color-token-contrast-audit-2026-12-24.json", "site-audit", "lab3", 292),
    ("img_lazy_cls", "reports/img-lazy-cls-audit.json", "site-audit", "lab3", 39),
    ("font_subset_budget", "reports/font-subset-budget-audit.json", "synthetic", "lab3", 12),
    ("csp_hardening", "reports/csp-hardening-audit.json", "synthetic", "lab4", 2),
)
SCRIPT_NAMES = (
    "html_table_scope_audit_cli.py",
    "html_aria_label_empty_cli.py",
    "html_table_caption_audit_cli.py",
    "html_figure_caption_audit_cli.py",
    "html_heading_hierarchy_audit_cli.py",
    "html_form_label_for_audit_cli.py",
    "html_dl_term_pairing_cli.py",
    "html_abbr_title_audit_cli.py",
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


def test_data_bundle_matches_ten_reports_and_eight_scripts():
    bundle = _load_js_object(DATA_JS, "window.SEMANTIC_HTML_CSP_DATA = ")
    assert bundle["schema"] == "l3-portfolio/semantic-html-csp-lab-data/v1"
    assert bundle["wave"] == "W65-2"
    assert bundle["feature_id"] == "PF-30"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 10
    assert bundle["n_site_audit"] == 8
    assert bundle["n_synthetic"] == 2
    assert bundle["n_primary_total"] == sum(s[4] for s in SOURCE_SPECS) == 1197
    assert bundle["n_parity_scripts"] == 8

    src_by_key = {s["key"]: s for s in bundle["sources"]}
    total_bytes = 0
    for key, rel_path, prov, lab, expected_n in SOURCE_SPECS:
        raw_bytes = (ROOT / rel_path).read_bytes()
        total_bytes += len(raw_bytes)
        expected = _sanitize(json.loads(raw_bytes.decode("utf-8")))
        assert bundle[key] == expected, f"Mismatch for {key} vs {rel_path}"
        assert src_by_key[key]["provenance"] == prov
        assert src_by_key[key]["lab"] == lab
        assert src_by_key[key]["n_primary"] == expected_n
        assert src_by_key[key]["path"] == rel_path
        assert src_by_key[key]["bytes"] == len(raw_bytes)
    assert bundle["sources_total_bytes"] == total_bytes == 184482

    scripts = bundle["parity_scripts"]
    assert [s["name"] for s in scripts] == list(SCRIPT_NAMES)
    total_lines = 0
    total_sbytes = 0
    for sc in scripts:
        p = PORTFOLIO_SCRIPTS / sc["name"]
        raw = p.read_bytes()
        lines = len(raw.decode("utf-8").splitlines())
        total_lines += lines
        total_sbytes += len(raw)
        assert sc["lines"] == lines
        assert sc["bytes"] == len(raw)
        assert sc["cmd"].startswith("python3 ../scripts/")
    assert bundle["parity_scripts_lines_total"] == total_lines == 4619
    assert bundle["parity_scripts_bytes_total"] == total_sbytes == 202468

    # Key numerical invariants
    assert bundle["table_a11y"]["pages_scanned"] == 54
    assert bundle["table_a11y"]["tables_total"] == 136
    assert bundle["table_a11y"]["th_tags_total"] == 622
    assert bundle["table_a11y"]["counts"]["table_missing_label"] == 132
    assert bundle["table_a11y"]["counts"]["th_missing_scope"] == 482
    assert bundle["heading_skip_links"]["by_law"] == {"H2": 1, "S1": 9}
    assert bundle["accessibility_label"]["total_findings"] == 37
    assert bundle["fragment_targets"]["counts"]["duplicate_id"] == 10
    assert bundle["fragment_targets"]["counts"]["fragment_target_missing"] == 0
    assert bundle["word_budget_reading_time"]["law_counts"] == {"B2_over_word_budget": 1}
    assert len(bundle["docs_link_heading"]["findings"]) == 2
    assert bundle["color_token_contrast"]["pairs_measured"] == 292
    assert bundle["color_token_contrast"]["errors"] == 85
    assert bundle["color_token_contrast"]["drift_pairs"] == 0
    assert bundle["img_lazy_cls"]["imgs_seen"] == 39
    assert len(bundle["img_lazy_cls"]["findings"]) == 8
    assert bundle["font_subset_budget"]["census"]["pages"] == 3
    assert len(bundle["font_subset_budget"]["findings"]) == 19
    assert bundle["csp_hardening"]["score_summary"] == {"max": 100, "mean": 60.0, "min": 20}

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data
    assert "/home/" not in raw_data
    assert "/dev/shm/" not in raw_data
    assert "@gmail.com" not in raw_data
    assert not RFC1918_RE.search(raw_data)
    assert not CGNAT_RE.search(raw_data)


def test_html_head_og_favicons_search_jsonld_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}semantic-html-csp-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/semantic-html-csp-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/semantic-html-csp-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert 'src="semantic-html-csp-lab-data.js"' in text
    assert 'src="semantic-html-csp-lab.js"' in text
    assert "data-site-search-open" in text
    assert text.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}semantic-html-csp-lab.html"
    assert ld["offers"]["@type"] == "Offer"
    assert ld["offers"]["name"]
    assert ld["offers"]["price"] == "0"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert "/home/" not in content, f"/home/ path in {path.name}"
        assert "/dev/shm/" not in content, f"/dev/shm/ path in {path.name}"
        assert not RFC1918_RE.search(content), f"RFC1918 IP in {path.name}"
        assert not CGNAT_RE.search(content), f"CGNAT IP in {path.name}"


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
    assert 'id="shc-print-brief"' in text
    for _, rel_path, _, _, _ in SOURCE_SPECS:
        name = Path(rel_path).stem
        assert name in text, f"Missing report reference: {name}"


def test_css_custom_prop_hygiene_print_motion_and_js_xss_safety():
    css = CSS.read_text(encoding="utf-8")
    declared = set(re.findall(r"(--shc-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--shc-[a-z0-9-]+)\)", css))
    assert declared, "Expected --shc-* custom properties"
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css
    assert ".shc-print-brief" in css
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
    assert "/^[=+\\-@\\t\\r]/.test(s)" in js, "Missing formula-safe CSV guard"
    for url in re.findall(r"https?://[^\"'\s]+", js):
        assert url == "http://www.w3.org/2000/svg", f"Unexpected URL in JS: {url}"


def test_additive_registration_three_files():
    pg = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="semantic-html-csp-lab.html"' in pg
    assert "PF-30" in pg

    tree = ET.parse(SITEMAP)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {n.text for n in tree.findall(".//s:loc", ns)}
    assert f"{BASE}semantic-html-csp-lab.html" in locs

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}semantic-html-csp-lab.html" in llms
