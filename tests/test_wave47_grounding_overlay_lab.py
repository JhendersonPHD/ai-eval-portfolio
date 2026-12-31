"""Wave 47 (PF-21) verification tests for CUA Grounding Balance, Drag-Dropzone
Accuracy, BBox Overlay Compare, IoU Histogram & Retry-Funnel Lab
(`site/grounding-overlay-lab.html`).

Offline, stdlib-only checks covering:
- Data bundle verbatim parity with all 12 committed runs/ artifacts (N = 805 primary items)
- Honest provenance disclosure (11 synthetic + 1 deterministic site-audit `visual-qa-w377`)
- Sibling geometry extraction parity (bbox-overlay-compare/preview HTML, screenshot-diff card, dropzone report)
- Zero local home-dir paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Interactive IoU cutoff slider, GT/Pred overlay toggles, dropzone/diff sliders, <details> table twins, CSV/JSON Blob export
- Copyable CLI reproducers pointing to real tools/*.py and ops/evals/*.py files
- site-search.css / site-search-index.js / site-search.js mount & zero inline event handlers / inline style=
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs
- CSS custom-property hygiene, prefers-reduced-motion, @media print (<=2-page brief), >=44px tap targets
- JS strict textContent-only XSS safety (zero innerHTML / outerHTML / insertAdjacentHTML / document.write)
- Minimal additive registration in playground.html, sitemap.xml & llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "grounding-overlay-lab.html"
CSS = SITE / "grounding-overlay-lab.css"
JS = SITE / "grounding-overlay-lab.js"
DATA_JS = SITE / "grounding-overlay-lab-data.js"
OG_PNG = SITE / "media/social/og/grounding-overlay-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "bbox-iou",
    "dropzone-retry",
    "balance-taxonomy",
    "visual-latency",
)
RUN_PAIRS = (
    ("drag_dropzone_accuracy", "runs/drag-dropzone-accuracy/envelope.json", "synthetic"),
    ("cua_iou_calibration_card", "runs/cua-iou-calibration-card/card.json", "synthetic"),
    ("cua_retry_funnel", "runs/cua-retry-funnel/results.json", "synthetic"),
    ("bbox_overlay_compare", "runs/bbox-overlay-compare/results.json", "synthetic"),
    ("bbox_overlay_preview", "runs/bbox-overlay-preview/results.json", "synthetic"),
    ("iou_error_histogram", "runs/iou-error-histogram/results.json", "synthetic"),
    ("grounding_balance_card", "runs/grounding-balance-card/result.json", "synthetic"),
    ("grounding_error_bucket_digest", "runs/grounding-error-bucket-digest/result.json", "synthetic"),
    ("error_taxonomy_matrix", "runs/error-taxonomy-matrix/result.json", "synthetic"),
    ("visual_qa_w377", "runs/visual-qa-w377/results.json", "site-audit"),
    ("screenshot_diff_region_card", "runs/screenshot-diff-region-card/result.json", "synthetic"),
    ("step_latency_svg", "runs/step-latency-svg/result.json", "synthetic"),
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


def test_data_bundle_matches_twelve_committed_runs_and_strips_pii_paths():
    bundle = _load_js_object(DATA_JS, "window.GROUNDING_OVERLAY_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/grounding-overlay-lab-data/v1"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 12
    assert len(bundle["sources"]) == 12
    assert bundle["n_primary_total"] == sum(s["n_primary"] for s in bundle["sources"]) == 805

    src_by_key = {s["key"]: s for s in bundle["sources"]}
    for key, rel_path, expected_prov in RUN_PAIRS:
        src = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        assert bundle[key] == src, f"Mismatch for {key} vs {rel_path}"
        assert src_by_key[key]["provenance"] == expected_prov

    # Key numerical invariants across the 12 datasets
    assert bundle["drag_dropzone_accuracy"]["verdict"] == "FAIL"
    assert bundle["drag_dropzone_accuracy"]["overall"]["drags"] == 10
    assert bundle["cua_iou_calibration_card"]["verdict"] == "FAIL"
    assert bundle["cua_iou_calibration_card"]["census"]["misses"] == 5
    assert bundle["cua_retry_funnel"]["n"] == 24
    assert bundle["cua_retry_funnel"]["counts"] == {"try_1": 12, "try_2": 6, "try_3": 4, "fail": 2}
    assert bundle["bbox_overlay_compare"]["totals"]["verdict"] == "improved"
    assert bundle["bbox_overlay_preview"]["totals"]["mean_iou"] == 0.6224
    assert bundle["iou_error_histogram"]["n"] == 120
    assert bundle["iou_error_histogram"]["pct_ge_0_50"] == 70.8
    assert bundle["grounding_balance_card"]["totals"]["samples"] == 577
    assert bundle["grounding_balance_card"]["overall_imbalance"] == 2.5
    assert bundle["grounding_error_bucket_digest"]["census"]["total_retries"] == 23
    assert bundle["error_taxonomy_matrix"]["summary"]["overall_recovery_pct"] == 57.1
    assert bundle["visual_qa_w377"]["summary"]["totals"]["media"] == 7
    assert bundle["visual_qa_w377"]["summary"]["totals"]["console_errors"] == 0
    assert bundle["screenshot_diff_region_card"]["verdict"] == "FAIL"
    assert bundle["screenshot_diff_region_card"]["census"]["total_changed_pixels"] == 21309
    assert bundle["step_latency_svg"]["grand_total_ms"] == 3140
    assert bundle["step_latency_svg"]["max_step"]["step_id"] == "s4"

    # Sibling geometry parity checks
    assert len(bundle["overlay_compare_geometry"]["frames"]) == 3
    assert len(bundle["overlay_preview_geometry"]["frames"]) == 3
    assert sum(r["changed_px"] for r in bundle["screenshot_diff_regions"]["regions"]) == 21309
    assert len(bundle["dropzone_records"]["records"]) == 4

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data, "Local home directory leaked into data bundle"
    assert "/home/" not in raw_data, "/home/ prefix leaked into data bundle"
    assert not RFC1918_RE.search(raw_data), "Raw RFC1918 IP found in data bundle"


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}grounding-overlay-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/grounding-overlay-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/grounding-overlay-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert "data-site-search-open" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}grounding-overlay-lab.html"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"Raw RFC1918 IP found in {path.name}"
        assert "/home/" not in content, f"/home/ path found in {path.name}"


def test_four_tabs_controls_provenance_export_cli_and_tables():
    text = HTML.read_text(encoding="utf-8")
    assert 'role="tablist"' in text
    assert len(re.findall(r'role="tab"', text)) == 4
    assert len(re.findall(r'role="tabpanel"', text)) == 4
    assert 'id="iou-cutoff"' in text and 'id="iou-reset"' in text
    assert 'data-bbox-layer="gt"' in text
    assert 'data-bbox-layer="predA"' in text
    assert 'data-bbox-layer="predB"' in text
    assert 'id="snap-gate"' in text and 'id="offset-budget"' in text
    assert 'id="diff-thresh"' in text and 'id="diff-reset"' in text

    for lab in LAB_IDS:
        assert f'id="tab-{lab}"' in text
        assert f'id="panel-{lab}"' in text
        assert f'data-export="csv" data-lab="{lab}"' in text
        assert f'data-export="json" data-lab="{lab}"' in text

    for idx, lab in enumerate(LAB_IDS):
        start = text.index(f'id="panel-{lab}"')
        end = text.index(f'id="panel-{LAB_IDS[idx + 1]}"') if idx + 1 < len(LAB_IDS) else text.index("</main>")
        seg = text[start:end]
        assert "SYNTHETIC" in seg, f"Missing SYNTHETIC provenance in {lab}"
        if lab == "visual-latency":
            assert "SITE-AUDIT" in seg, "Missing SITE-AUDIT provenance disclosure for visual-qa-w377"
        assert "N =" in seg, f"Missing sample-size N in {lab}"
        assert "Reproduce locally" in seg, f"Missing CLI repro block in {lab}"
        assert "gol-table-details" in seg, f"Missing accessible table fallback in {lab}"

    for tool_rel in re.findall(r"python3\s+((?:tools|scripts|ops/evals)/[A-Za-z0-9_]+\.py)", text):
        assert (ROOT / tool_rel).exists(), f"CLI snippet references missing script: {tool_rel}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "@page" in css
    assert "min-height: 44px" in css
    assert ".gol-foot a" in css

    declared = set(re.findall(r"(--gol-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--gol-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert not INLINE_HANDLER_RE.search(js)
    assert "innerHTML" not in js
    assert "outerHTML" not in js
    assert "insertAdjacentHTML" not in js
    assert "document.write" not in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert 'role: "img"' in js and 's("title"' in js and '"aria-labelledby"' in js


def test_cross_site_registration_in_playground_sitemap_and_llms():
    playground = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="grounding-overlay-lab.html"' in playground
    assert "PF-21" in playground

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}grounding-overlay-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}grounding-overlay-lab.html" in llms
