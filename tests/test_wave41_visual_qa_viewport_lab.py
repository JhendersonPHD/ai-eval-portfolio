"""Wave 41 (PF-18) verification tests for Visual QA, Viewport Density, Contrast
Matrix & Screenshot-Diff Lab plus rag-attack-matrix.html mobile 44px rule.

Offline, stdlib-only checks covering:
- Data bundle parity with all 10 committed runs/ artifacts (N = 366 primary items)
- Honest mixed provenance disclosure (5 site-audit/palette + 5 synthetic)
- Zero local home-dir paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Interactive filters, WCAG live repair simulator, taxonomy switcher, CWV metric toggle, pixel-diff threshold slider
- <details> table twins, CSV/JSON Blob export, copyable CLI reproducers pointing to real tools/*.py
- site-search.css / site-search-index.js / site-search.js mount & zero inline event handlers
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs
- CSS custom-property hygiene, prefers-reduced-motion, @media print, >=44px tap targets
- JS strict textContent-only XSS safety (zero innerHTML)
- Additive registration in playground.html, sitemap.xml & llms.txt
- Mobile >=44px media rule present in oss-tools/rag-injection-fuzz/rag-attack-matrix.html
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "visual-qa-viewport-lab.html"
CSS = SITE / "visual-qa-viewport-lab.css"
JS = SITE / "visual-qa-viewport-lab.js"
DATA_JS = SITE / "visual-qa-viewport-lab-data.js"
OG_PNG = SITE / "media/social/og/visual-qa-viewport-lab.png"
RAG_MATRIX = SITE / "oss-tools/rag-injection-fuzz/rag-attack-matrix.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "mobile-viewport",
    "contrast-repair",
    "taxonomy-cls",
    "crop-diff-sweep",
)
RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)
INLINE_HANDLER_RE = re.compile(r"\bon[a-z]+\s*=", re.I)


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


def test_data_bundle_matches_ten_committed_runs_and_strips_pii_paths():
    bundle = _load_js_object(DATA_JS, "window.VISUAL_QA_VIEWPORT_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/visual-qa-viewport-lab-data/v1"
    assert len(bundle["sources"]) == 10
    assert bundle["n_primary_total"] == sum(s["n_primary"] for s in bundle["sources"]) == 366

    # Direct verbatim parity for the 7 compact fixtures
    verbatim_pairs = (
        ("viewport_density_heatmap", "runs/viewport-density-heatmap/envelope.json"),
        ("theme_contrast_matrix", "runs/theme-contrast-matrix/results.json"),
        ("palette_contrast_repair", "runs/palette-contrast-repair/results.json"),
        ("multi_viewport_cls_scorecard", "runs/multi-viewport-cls-scorecard/results.json"),
        ("screenshot_crop_coverage", "runs/screenshot-crop-coverage/results.json"),
        ("screenshot_diff_region_digest", "runs/screenshot-diff-region-digest/result.json"),
        ("pixel_diff_threshold_sweep", "runs/pixel-diff-threshold-sweep/result.json"),
    )
    for key, rel_path in verbatim_pairs:
        src = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        assert bundle[key] == src, f"Mismatch for {key} vs {rel_path}"

    # Summarized parity for the 3 large Playwright JSONs
    m_src = json.loads((ROOT / "runs/mobile-390-full-w242/results.json").read_text(encoding="utf-8"))
    assert bundle["mobile_390_audit"]["summary"] == m_src["summary"]
    assert len(bundle["mobile_390_audit"]["pages"]) == len(m_src["pages"]) == 88
    assert bundle["mobile_390_audit"]["pages_clean"] == 68
    assert bundle["mobile_390_audit"]["pages_with_issues"] == 20

    vqa_src = json.loads((ROOT / "runs/visual-qa-playwright/results.json").read_text(encoding="utf-8"))
    assert bundle["visual_qa_playwright"]["totals"] == vqa_src["summary"]["totals"]
    assert bundle["visual_qa_playwright"]["n_pages"] == 16
    assert bundle["visual_qa_playwright"]["n_sweeps"] == 32
    assert bundle["visual_qa_playwright"]["clean"] is True

    tax_src = json.loads((ROOT / "runs/visual-qa-error-taxonomy-treemap/results.json").read_text(encoding="utf-8"))
    assert bundle["visual_qa_error_taxonomy"]["totals"] == tax_src["summary"]["totals"]
    assert sum(x["count"] for x in bundle["visual_qa_error_taxonomy"]["mobile_scrollable_nodes"]) == 12

    # Key numeric invariants
    assert bundle["viewport_density_heatmap"]["census"]["clicks_total"] == 990
    assert bundle["viewport_density_heatmap"]["census"]["misses_total"] == 173
    assert bundle["palette_contrast_repair"]["counts"]["repaired"] == 2
    assert bundle["palette_contrast_repair"]["counts"]["unreachable"] == 0
    assert bundle["theme_contrast_matrix"]["badge_counts"]["AAA"] == 18
    assert bundle["multi_viewport_cls_scorecard"]["census"]["row_verdicts"]["poor"] == 2
    assert bundle["screenshot_crop_coverage"]["overall_mean_coverage_pct"] == 63.6
    assert bundle["screenshot_diff_region_digest"]["findings"][0]["iou"] == 0.898
    assert bundle["pixel_diff_threshold_sweep"]["best_tradeoff"]["threshold"] == 0.05

    # Honest provenance split: 5 real site-audit/palette + 5 synthetic
    real_sources = [s for s in bundle["sources"] if s["provenance"].startswith("site-")]
    syn_sources = [s for s in bundle["sources"] if s["provenance"] == "synthetic"]
    assert len(real_sources) == 5
    assert len(syn_sources) == 5

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data, "Local home directory leaked into data bundle"
    assert "/home/" not in raw_data, "/home/ prefix leaked into data bundle"
    assert not RFC1918_RE.search(raw_data), "Raw RFC1918 IP found in data bundle"


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}visual-qa-viewport-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/visual-qa-viewport-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/visual-qa-viewport-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert "data-site-search-open" in text
    assert not INLINE_HANDLER_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}visual-qa-viewport-lab.html"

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
    assert 'id="mob-search"' in text
    assert 'id="sim-fg"' in text and 'id="sim-bg"' in text and 'id="sim-lift"' in text
    assert 'id="px-threshold"' in text

    for lab in LAB_IDS:
        assert f'id="tab-{lab}"' in text
        assert f'id="panel-{lab}"' in text
        assert f'data-export="csv" data-lab="{lab}"' in text
        assert f'data-export="json" data-lab="{lab}"' in text

    for idx, lab in enumerate(LAB_IDS):
        start = text.index(f'id="panel-{lab}"')
        end = text.index(f'id="panel-{LAB_IDS[idx + 1]}"') if idx + 1 < len(LAB_IDS) else text.index("</main>")
        seg = text[start:end]
        assert ("SYNTHETIC" in seg or "SITE-AUDIT" in seg or "SITE-PALETTE" in seg), f"Missing provenance in {lab}"
        assert "N =" in seg, f"Missing sample-size N in {lab}"
        assert "Reproduce locally" in seg, f"Missing CLI repro block in {lab}"
        assert "vql-table-details" in seg, f"Missing accessible table fallback in {lab}"

    for tool_rel in re.findall(r"python3\s+(tools/[A-Za-z0-9_]+\.py)", text):
        assert (ROOT / tool_rel).exists(), f"CLI snippet references missing script: {tool_rel}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css
    assert ".vql-foot a" in css

    declared = set(re.findall(r"(--vql-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--vql-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert not INLINE_HANDLER_RE.search(js)
    assert "innerHTML" not in js
    assert "outerHTML" not in js
    assert "insertAdjacentHTML" not in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert 'role: "img"' in js and 's("title"' in js and '"aria-labelledby"' in js


def test_cross_site_registration_and_rag_matrix_mobile_rule():
    playground = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="visual-qa-viewport-lab.html"' in playground

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}visual-qa-viewport-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}visual-qa-viewport-lab.html" in llms

    rag_html = RAG_MATRIX.read_text(encoding="utf-8")
    assert "@media (max-width:720px)" in rag_html or "@media (max-width: 720px)" in rag_html
    assert "min-height:44px" in rag_html or "min-height: 44px" in rag_html
    assert "min-width:44px" in rag_html or "min-width: 44px" in rag_html
