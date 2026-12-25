"""Wave 61 (PF-28) verification tests for A11y Landmark, Focus-Order, Motion,
SVG & Print-Parity Lab (`site/a11y-landmark-motion-lab.html`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 11 read-only reports/*.json audits
  (6 site-audit + 5 synthetic fixtures, N = 1,076 primary items, 244,401 bytes)
- Metadata, line-count, and byte-size parity for all 8 copy-only Dec 25
  l3-portfolio/scripts/*.py runbook cards (4,812 lines, 206,272 bytes)
- Zero local home/tmp/dev-shm paths (pii_paths=0) and zero RFC1918 LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel)
- Accessible <details> table twins, CSV/JSON Blob export, copy-only CLI blocks
- site-search.css / site-search-index.js / site-search.js mount
- Zero inline event handlers or inline style= attributes
- Favicon parity, canonical URL, 1200x630 PNG OG card, OG/Twitter meta,
  WebApplication JSON-LD, zero external CDNs
- CSS custom-property hygiene (zero unused --alm-* tokens),
  prefers-reduced-motion, @media print (<=2-page brief), >=44px tap targets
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
SCRIPTS_DIR = ROOT.parent / "scripts"
SITE = ROOT / "site"
HTML = SITE / "a11y-landmark-motion-lab.html"
CSS = SITE / "a11y-landmark-motion-lab.css"
JS = SITE / "a11y-landmark-motion-lab.js"
DATA_JS = SITE / "a11y-landmark-motion-lab-data.js"
OG_PNG = SITE / "media/social/og/a11y-landmark-motion-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "landmark-order",
    "focus-motion",
    "svg-heading",
    "contrast-print",
)
SOURCE_SPECS = (
    ("aria_landmark_audit", "reports/aria-landmark-audit-2026-12-24.json", "site-audit", "lab1", 89),
    ("landmark_skip_audit", "reports/landmark-skip-audit.json", "synthetic", "lab1", 4),
    ("html_lang_attr", "reports/html-lang-attr-2026-12-24.json", "site-audit", "lab1", 89),
    ("focus_order_audit", "reports/focus-order-audit.json", "synthetic", "lab2", 9),
    ("reduced_motion_audit", "reports/reduced-motion-audit.json", "synthetic", "lab2", 4),
    ("heading_hierarchy_audit", "reports/heading-hierarchy-audit.json", "synthetic", "lab3", 2),
    ("w128_svg_viewbox_aria", "reports/W128-SVG-VIEWBOX-ARIA-AUDIT.json", "site-audit", "lab3", 375),
    ("svg_aria_label_audit", "reports/svg-aria-label-audit-2026-12-24.json", "site-audit", "lab3", 153),
    ("inline_svg_title_audit", "reports/portfolio-inline-svg-title-audit-2026-12-25.json", "site-audit", "lab3", 149),
    ("w130_dark_contrast", "reports/W130-DARK-CONTRAST-TOKENS-AUDIT.json", "site-audit", "lab4", 201),
    ("css_dupes_audit", "reports/css-dupes-audit.json", "synthetic", "lab4", 1),
)
SCRIPT_NAMES = (
    "html_landmark_order_audit_cli.py",
    "css_media_print_audit_cli.py",
    "html_aria_hidden_focus_cli.py",
    "html_preload_link_contract_cli.py",
    "html_rel_noopener_audit_cli.py",
    "html_meta_viewport_lint_cli.py",
    "css_focus_visible_audit_cli.py",
    "html_svg_title_audit_cli.py",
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
        return s
    if isinstance(obj, list):
        return [_sanitize(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    return obj


def test_data_bundle_matches_eleven_reports_and_eight_scripts():
    bundle = _load_js_object(DATA_JS, "window.A11Y_LANDMARK_MOTION_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/a11y-landmark-motion-lab-data/v1"
    assert bundle["wave"] == "W61-2"
    assert bundle["feature_id"] == "PF-28"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 11
    assert bundle["n_site_audit"] == 6
    assert bundle["n_synthetic"] == 5
    assert bundle["n_primary_total"] == sum(s[4] for s in SOURCE_SPECS) == 1076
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
    assert bundle["sources_total_bytes"] == total_bytes == 244401

    scripts = bundle["parity_scripts"]
    assert [s["name"] for s in scripts] == list(SCRIPT_NAMES)
    total_lines = 0
    total_sbytes = 0
    for sc in scripts:
        p = SCRIPTS_DIR / sc["name"]
        raw = p.read_bytes()
        lines = len(raw.decode("utf-8").splitlines())
        total_lines += lines
        total_sbytes += len(raw)
        assert sc["lines"] == lines
        assert sc["bytes"] == len(raw)
        assert sc["cmd"].startswith("python3 ../scripts/")
    assert bundle["parity_scripts_lines_total"] == total_lines == 4812
    assert bundle["parity_scripts_bytes_total"] == total_sbytes == 206272

    # Key numerical invariants
    assert bundle["aria_landmark_audit"]["census"]["pages"] == 89
    assert bundle["aria_landmark_audit"]["census"]["pages_complete"] == 15
    assert bundle["aria_landmark_audit"]["census"]["findings"] == 145
    assert bundle["aria_landmark_audit"]["census"]["advisories"] == 412
    assert bundle["landmark_skip_audit"]["rc"] == 1
    assert bundle["html_lang_attr"]["pages_clean"] == 88
    assert bundle["html_lang_attr"]["rc"] == 0
    assert bundle["focus_order_audit"]["elements_seen"] == 9
    assert bundle["reduced_motion_audit"]["reduced_blocks"] == 1
    assert bundle["heading_hierarchy_audit"]["by_law"]["M1"] == 1
    assert bundle["w128_svg_viewbox_aria"]["census"]["svg_elements"] == 375
    assert bundle["svg_aria_label_audit"]["svgs"] == 153
    assert bundle["svg_aria_label_audit"]["violations"] == 8
    assert bundle["inline_svg_title_audit"]["counts"]["total"] == 149
    assert bundle["inline_svg_title_audit"]["counts"]["unnamed"] == 0
    assert bundle["w130_dark_contrast"]["census"]["pairs"] == 201
    assert bundle["w130_dark_contrast"]["census"]["errors"] == 13
    assert bundle["w130_dark_contrast"]["census"]["advisories"] == 11
    assert bundle["w130_dark_contrast"]["census"]["unresolved"] == 5
    assert bundle["css_dupes_audit"]["by_kind"]["custom_prop_unused"] == 1

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data
    assert "/home/" not in raw_data
    assert "/dev/shm/" not in raw_data
    assert not RFC1918_RE.search(raw_data)


def test_html_head_og_favicons_search_jsonld_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}a11y-landmark-motion-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/a11y-landmark-motion-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/a11y-landmark-motion-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert 'src="a11y-landmark-motion-lab-data.js"' in text
    assert 'src="a11y-landmark-motion-lab.js"' in text
    assert "data-site-search-open" in text
    assert text.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}a11y-landmark-motion-lab.html"
    assert ld["offers"]["price"] == "0"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert "/home/" not in content, f"/home/ path in {path.name}"
        assert "/dev/shm/" not in content, f"/dev/shm/ path in {path.name}"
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
    assert 'id="alm-print-brief"' in text
    for _, rel_path, _, _, _ in SOURCE_SPECS:
        assert rel_path in text, f"Missing provenance citation: {rel_path}"


def test_css_custom_prop_hygiene_print_motion_and_js_xss_safety():
    css = CSS.read_text(encoding="utf-8")
    declared = set(re.findall(r"(--alm-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--alm-[a-z0-9-]+)\)", css))
    assert declared, "Expected --alm-* custom properties"
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css
    assert ".alm-print-brief" in css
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
    assert 'href="a11y-landmark-motion-lab.html"' in pg
    assert "PF-28" in pg

    tree = ET.parse(SITEMAP)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {n.text for n in tree.findall(".//s:loc", ns)}
    assert f"{BASE}a11y-landmark-motion-lab.html" in locs

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}a11y-landmark-motion-lab.html" in llms
