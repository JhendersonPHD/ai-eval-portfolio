"""Wave 57 (PF-26) verification tests for Static Site Dark-Contrast, CSS Custom-Prop,
Font-Preload, SVG-ViewBox & Security-Headers Observatory (`site/static-site-observatory.html`),
unified Cmd/Ctrl+K search index sync (79 -> 82), and print-checklist sync.

Offline, stdlib-only checks covering:
- Data bundle parity with all 10 committed reports/*.json audits (9 site-audit + 1 synthetic fixture)
- All 10 scripts/*.py copy-only parity cards exist on disk and match total line count (7,088L)
- Zero local home-dir paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- data-owner-url placeholders preserved, <details> table twins, CSV/JSON Blob export
- site-search.css / site-search-index.js / site-search.js mount & zero inline handlers/styles
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs
- CSS custom-property hygiene, prefers-reduced-motion, @media print (<=2-page), >=44px tap targets
- JS strict textContent-only XSS safety (zero innerHTML / outerHTML / insertAdjacentHTML / document.write)
- site-search-index.js count=82 including cli-mobile-telemetry-lab, case-study-taxonomy-lab, static-site-observatory
- Minimal additive registration in print-checklist.html, index.html, audit.html, playground.html, sitemap.xml, llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "static-site-observatory.html"
CSS = SITE / "static-site-observatory.css"
JS = SITE / "static-site-observatory.js"
DATA_JS = SITE / "static-site-observatory-data.js"
OG_PNG = SITE / "media/social/og/static-site-observatory.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "contrast-css",
    "fonts-media-favicon",
    "svg-tables",
    "security-origins",
)
REPORT_PAIRS = (
    ("dark_token_parity", "reports/dark-token-parity-audit.json", "site-audit"),
    ("css_unused_custom_prop", "reports/css-unused-custom-prop-2026-12-24.json", "site-audit"),
    ("font_preload_coverage", "reports/font-preload-coverage-audit-2026-12-24.json", "site-audit"),
    ("img_lazy_audit", "reports/img-lazy-audit-2026-12-24.json", "site-audit"),
    ("favicon_link_parity", "reports/favicon-link-parity-2026-12-24.json", "site-audit"),
    ("inline_svg_a11y", "reports/inline-svg-a11y.json", "site-audit"),
    ("svg_viewbox_budget", "reports/svg-viewbox-budget-2026-12-24.json", "site-audit"),
    ("table_caption_a11y", "reports/table-caption-a11y-audit-2026-12-24.json", "site-audit"),
    ("security_headers", "reports/security-headers-audit.json", "synthetic"),
    ("third_party_origins", "reports/third-party-origins.json", "site-audit"),
)
PARITY_SCRIPTS = (
    "scripts/portfolio_dark_contrast_tokens_cli.py",
    "scripts/portfolio_img_alt_quality_cli.py",
    "scripts/portfolio_svg_viewbox_audit_cli.py",
    "scripts/html_lang_attr_audit_cli.py",
    "scripts/favicon_link_parity_cli.py",
    "scripts/page_h1_uniqueness_cli.py",
    "scripts/css_unused_custom_prop_cli.py",
    "scripts/media_mime_ext_check_cli.py",
    "scripts/aria_landmark_audit_cli.py",
    "scripts/font_preload_coverage_cli.py",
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


def test_data_bundle_matches_ten_reports_and_ten_parity_clis():
    bundle = _load_js_object(DATA_JS, "window.STATIC_SITE_OBSERVATORY_DATA = ")
    assert bundle["schema"] == "l3-portfolio/static-site-observatory-data/v1"
    assert bundle["wave"] == "W57-2"
    assert bundle["feature_id"] == "PF-26"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 10
    assert bundle["n_site_audit"] == 9
    assert bundle["n_synthetic"] == 1
    assert bundle["n_parity_clis"] == 10
    assert len(bundle["sources"]) == 10
    assert bundle["n_primary_total"] == sum(s["n_primary"] for s in bundle["sources"]) == 1218

    src_by_key = {s["key"]: s for s in bundle["sources"]}
    for key, rel_path, expected_prov in REPORT_PAIRS:
        assert (ROOT / rel_path).is_file(), f"Missing report: {rel_path}"
        assert src_by_key[key]["path"] == rel_path
        assert src_by_key[key]["provenance"] == expected_prov

    # Exact verbatim checks for compact/verbatim report slices
    dt_src = json.loads((ROOT / "reports/dark-token-parity-audit.json").read_text(encoding="utf-8"))
    assert bundle["dark_token_parity"] == dt_src
    sh_src = json.loads((ROOT / "reports/security-headers-audit.json").read_text(encoding="utf-8"))
    assert bundle["security_headers"] == sh_src
    vb_src = json.loads((ROOT / "reports/svg-viewbox-budget-2026-12-24.json").read_text(encoding="utf-8"))
    assert bundle["svg_viewbox_budget"] == vb_src
    cu_src = json.loads((ROOT / "reports/css-unused-custom-prop-2026-12-24.json").read_text(encoding="utf-8"))
    assert bundle["css_unused_custom_prop"]["census"] == cu_src["census"]
    assert bundle["css_unused_custom_prop"]["rule_counts"] == cu_src["rule_counts"]
    fv_src = json.loads((ROOT / "reports/favicon-link-parity-2026-12-24.json").read_text(encoding="utf-8"))
    assert bundle["favicon_link_parity"]["errors"] == fv_src["errors"] == 23
    assert bundle["favicon_link_parity"]["root"] == "site"
    tc_src = json.loads((ROOT / "reports/table-caption-a11y-audit-2026-12-24.json").read_text(encoding="utf-8"))
    assert bundle["table_caption_a11y"]["census"] == tc_src["census"]
    assert bundle["third_party_origins"]["scanned"] == 53
    assert bundle["third_party_origins"]["origins"] == {}
    assert bundle["third_party_origins"]["findings"] == []

    # Verify all 10 scripts exist on disk and match total line count
    cli_scripts = [c["script"] for c in bundle["parity_clis"]]
    assert set(cli_scripts) == set(PARITY_SCRIPTS)
    disk_lines = sum(len((ROOT / rel).read_text(encoding="utf-8").splitlines()) for rel in PARITY_SCRIPTS)
    assert bundle["parity_cli_lines_total"] == disk_lines

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert "/home/" not in raw_data
    assert str(Path.home()) not in raw_data
    assert not RFC1918_RE.search(raw_data)


def test_html_head_og_favicons_search_placeholders_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}static-site-observatory.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/static-site-observatory.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/static-site-observatory.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert "data-site-search-open" in text
    assert text.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}static-site-observatory.html"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"RFC1918 IP in {path.name}"
        assert "/home/" not in content, f"/home/ path in {path.name}"


def test_four_tabs_provenance_tables_export_and_cli_refs():
    text = HTML.read_text(encoding="utf-8")
    assert 'role="tablist"' in text
    assert len(re.findall(r'role="tab"', text)) == 4
    assert len(re.findall(r'role="tabpanel"', text)) == 4

    for lab in LAB_IDS:
        assert f'id="tab-{lab}"' in text
        assert f'id="panel-{lab}"' in text
        assert f'data-export="csv" data-lab="{lab}"' in text
        assert f'data-export="json" data-lab="{lab}"' in text

    for idx, lab in enumerate(LAB_IDS):
        start = text.index(f'id="panel-{lab}"')
        end = text.index(f'id="panel-{LAB_IDS[idx + 1]}"') if idx + 1 < len(LAB_IDS) else text.index('id="sso-print-brief"')
        seg = text[start:end]
        assert "SITE-AUDIT" in seg, f"Missing SITE-AUDIT badge in {lab}"
        if lab == "security-origins":
            assert "SYNTHETIC" in seg, "Missing SYNTHETIC badge for security-headers fixtures"
        assert "N =" in seg, f"Missing N label in {lab}"
        assert "Reproduce locally" in seg, f"Missing CLI repro in {lab}"
        assert "sso-table-details" in seg, f"Missing accessible table twin in {lab}"

    for tool_rel in re.findall(r"python3\s+(scripts/[A-Za-z0-9_]+\.py)", text):
        assert (ROOT / tool_rel).exists(), f"CLI snippet references missing script: {tool_rel}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "@page" in css
    assert "min-height: 44px" in css

    declared = set(re.findall(r"(--sso-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--sso-[a-z0-9-]+)\)", css))
    assert not (declared - used), f"Unused CSS custom properties: {sorted(declared - used)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected JS URLs: {js_urls}"
    assert not INLINE_HANDLER_RE.search(js)
    assert not INLINE_STYLE_RE.search(js)
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert forbidden not in js, f"Forbidden DOM sink {forbidden} in JS"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert 'role: "img"' in js and 's("title"' in js and '"aria-labelledby"' in js


def test_search_index_sync_82_and_cross_site_links():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 82, "index shrank below the W57 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for href in (
        "cli-mobile-telemetry-lab.html",
        "case-study-taxonomy-lab.html",
        "static-site-observatory.html",
    ):
        assert href in hrefs, f"Missing {href} in site-search-index.js"

    pc = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for href in ("cli-mobile-telemetry-lab.html", "case-study-taxonomy-lab.html", "static-site-observatory.html"):
        assert f'href="{href}"' in pc

    index_html = INDEX_HTML.read_text(encoding="utf-8")
    for href in ("cli-mobile-telemetry-lab.html", "case-study-taxonomy-lab.html", "static-site-observatory.html"):
        assert f'href="{href}"' in index_html

    audit_html = AUDIT_HTML.read_text(encoding="utf-8")
    assert 'href="case-study-taxonomy-lab.html"' in audit_html
    assert 'href="static-site-observatory.html"' in audit_html

    pg = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="static-site-observatory.html"' in pg
    assert "PF-26" in pg

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}static-site-observatory.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}static-site-observatory.html" in llms
