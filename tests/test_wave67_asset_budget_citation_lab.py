"""Wave 67 (PF-31) verification tests for Asset Byte-Budget, Srcset Width,
Icon/VideoObject Manifest & Benchmark Citation Lab
(`site/asset-budget-citation-lab.html`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 11 read-only reports/*.json audits
  (10 site-audit + 1 unpaired snapshot, N = 1,010, 130,368 bytes)
- Metadata, line-count, and byte-size parity for all 8 read-only
  l3-portfolio/scripts/*.py auditors (W139, W146, W151, W156-W157, W288-W294,
  4,310 lines, 196,689 bytes)
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel)
- Accessible <details> table twins, formula-safe CSV & JSON Blob export, copy-only CLIs
- Zero inline event handlers or inline style= attributes
- Favicon parity, canonical URL, 1200x630 PNG OG card, OG/Twitter meta,
  WebApplication JSON-LD (named Offer), zero external CDNs
- CSS custom-property hygiene (zero unused --abc-* tokens),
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
HTML = SITE / "asset-budget-citation-lab.html"
CSS = SITE / "asset-budget-citation-lab.css"
JS = SITE / "asset-budget-citation-lab.js"
DATA_JS = SITE / "asset-budget-citation-lab-data.js"
OG_PNG = SITE / "media/social/og/asset-budget-citation-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "byte-budget",
    "srcset-og",
    "manifest-load",
    "explainer-cite",
)
SOURCE_SPECS = (
    ("asset_budget_linter", "reports/asset-budget-linter-2026-12-24.json", "site-audit", "lab1", 85),
    ("asset_budget_baseline", "reports/asset-budget-baseline.json", "site-audit", "lab1", 152),
    ("asset_byte_budget", "reports/asset-byte-budget.json", "site-audit", "lab1", 60),
    ("srcset_width", "reports/srcset-width-audit-2026-12-24.json", "site-audit", "lab2", 116),
    ("og_image_dims", "reports/og-image-dims-2026-12-24.json", "site-audit", "lab2", 89),
    ("visual_asset_suite", "reports/visual-asset-suite-2026-12-24.json", "site-audit", "lab2", 282),
    ("icon_manifest_parity", "reports/icon-manifest-parity-2026-12-24.json", "site-audit", "lab3", 89),
    ("videoobject_manifest_parity", "reports/videoobject-manifest-parity-audit.json", "site-audit", "lab3", 74),
    ("flagship_explainer", "reports/flagship-explainer-coverage.json", "site-audit", "lab4", 12),
    ("bench_delta_summary", "reports/bench-delta-summary-audit.json", "unpaired-snapshot", "lab4", 18),
    ("benchmark_citation", "reports/benchmark-citation-coverage.json", "site-audit", "lab4", 33),
)
SCRIPT_NAMES = (
    "svg_viewbox_aspect_ratio_cli.py",
    "html_favicon_manifest_link_cli.py",
    "html_preload_link_audit_cli.py",
    "html_script_defer_order_cli.py",
    "html_img_alt_length_audit_cli.py",
    "html_img_decoding_audit_cli.py",
    "html_picture_source_audit_cli.py",
    "html_iframe_title_audit_cli.py",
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


def test_data_bundle_matches_eleven_reports_and_eight_scripts():
    bundle = _load_js_object(DATA_JS, "window.ASSET_BUDGET_CITATION_DATA = ")
    assert bundle["schema"] == "l3-portfolio/asset-budget-citation-lab-data/v1"
    assert bundle["wave"] == "W67-2"
    assert bundle["feature_id"] == "PF-31"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 11
    assert bundle["n_site_audit"] == 10
    assert bundle["n_unpaired_snapshot"] == 1
    assert bundle["n_primary_total"] == sum(s[4] for s in SOURCE_SPECS) == 1010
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
    assert bundle["sources_total_bytes"] == total_bytes == 130095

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
    assert bundle["parity_scripts_lines_total"] == total_lines == 4310
    assert bundle["parity_scripts_bytes_total"] == total_sbytes == 196689

    # Key numerical invariants
    assert bundle["asset_budget_linter"]["assets"] == 85
    assert bundle["asset_budget_linter"]["bytes_total"] == 3904391
    assert bundle["asset_budget_linter"]["law_counts"] == {"D1_oversized_asset": 1, "D4_alt_missing": 32}
    assert bundle["asset_budget_baseline"]["counts"]["html_pages"] == 88
    assert bundle["asset_budget_baseline"]["counts"]["js_css_files"] == 64
    assert bundle["asset_budget_baseline"]["totals"]["js_css_transfer_kb"] == 346.6
    assert bundle["asset_byte_budget"]["pages_audited"] == 60
    assert bundle["asset_byte_budget"]["finding_count"] == 4
    assert bundle["srcset_width"]["image_tags"] == 116
    assert bundle["srcset_width"]["srcset_tags"] == 0
    assert bundle["srcset_width"]["summary"]["advisories"] == 43
    assert bundle["og_image_dims"]["pages"] == 89
    assert bundle["og_image_dims"]["unique_assets"] == 28
    assert bundle["og_image_dims"]["summary"]["errors"] == 14
    assert bundle["visual_asset_suite"]["combined"]["advisories"] == 282
    assert bundle["visual_asset_suite"]["combined"]["errors"] == 0
    assert bundle["icon_manifest_parity"]["pages"] == 89
    assert bundle["icon_manifest_parity"]["advisories"] == 25
    assert bundle["videoobject_manifest_parity"]["passed"] is True
    assert bundle["videoobject_manifest_parity"]["video_objects"] == 25
    assert bundle["flagship_explainer"]["targets_audited"] == 12
    assert bundle["flagship_explainer"]["targets_with_explainer_section"] == 6
    assert bundle["bench_delta_summary"]["counts"]["R2"] == 18
    assert bundle["bench_delta_summary"]["counts"]["metrics_baseline"] == 0
    assert bundle["benchmark_citation"]["summary"]["file_count"] == 33
    assert bundle["benchmark_citation"]["summary"]["claim_count"] == 2851
    assert bundle["benchmark_citation"]["summary"]["covered_claims"] == 78

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data
    assert "/home/" not in raw_data
    assert "/dev/shm/" not in raw_data
    assert "@gmail.com" not in raw_data
    assert not MAILTO_RE.search(raw_data)
    assert not RFC1918_RE.search(raw_data)
    assert not CGNAT_RE.search(raw_data)


def test_html_head_og_favicons_search_jsonld_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}asset-budget-citation-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/asset-budget-citation-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/asset-budget-citation-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert 'src="asset-budget-citation-lab-data.js"' in text
    assert 'src="asset-budget-citation-lab.js"' in text
    assert "data-site-search-open" in text
    assert text.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}asset-budget-citation-lab.html"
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
    assert 'id="abc-print-brief"' in text
    for _, rel_path, _, _, _ in SOURCE_SPECS:
        name = Path(rel_path).stem
        assert name in text, f"Missing report reference: {name}"


def test_css_custom_prop_hygiene_print_motion_and_js_xss_safety():
    css = CSS.read_text(encoding="utf-8")
    declared = set(re.findall(r"(--abc-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--abc-[a-z0-9-]+)\)", css))
    assert declared, "Expected --abc-* custom properties"
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css
    assert ".abc-print-brief" in css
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
    assert 'href="asset-budget-citation-lab.html"' in pg
    assert "PF-31" in pg

    tree = ET.parse(SITEMAP)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {n.text for n in tree.findall(".//s:loc", ns)}
    assert f"{BASE}asset-budget-citation-lab.html" in locs

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}asset-budget-citation-lab.html" in llms
