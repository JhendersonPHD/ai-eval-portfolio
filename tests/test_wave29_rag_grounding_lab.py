"""Wave 29 (PF-12) verification tests for RAG Grounding, Citation Entailment
& Hallucination Abstention Lab.

Offline, stdlib-only checks covering:
- Data bundle parity with all 7 committed runs/ synthetic fixtures
- 4 accessible tabbed inline-SVG labs (tablist/tab/tabpanel + keyboard nav)
- Honest sample-size N + SYNTHETIC provenance badges on every tab
- Accessible <details> data-table twin + CSV/JSON Blob export + CLI reproducer on every tab
- site-search.css / site-search-index.js / site-search.js mount with zero inline onclick=
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs & zero raw RFC1918 private LAN IPs
- CSS custom-property hygiene, prefers-reduced-motion, >=44px tap targets
- playground.html cross-link, sitemap.xml & llms.txt registration
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "rag-grounding-lab.html"
CSS = SITE / "rag-grounding-lab.css"
JS = SITE / "rag-grounding-lab.js"
DATA_JS = SITE / "rag-grounding-lab-data.js"
OG_PNG = SITE / "media/social/og/rag-grounding-lab.png"
PLAYGROUND = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = ("abstention-sweeper", "chunk-curve", "citation-severity", "ocr-grounding")
RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)


def _png_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR", f"Not PNG: {path}"
    return struct.unpack(">II", b[16:24])


def _load_bundle() -> dict:
    raw = DATA_JS.read_text(encoding="utf-8")
    marker = "window.RAG_GROUNDING_LAB_DATA = "
    idx = raw.index(marker) + len(marker)
    payload = raw[idx:].strip()
    if payload.endswith(";"):
        payload = payload[:-1]
    return json.loads(payload)


def test_data_bundle_matches_seven_committed_runs():
    bundle = _load_bundle()
    assert bundle["schema"] == "l3-portfolio/rag-grounding-lab-data/v1"
    assert bundle["provenance"] == "synthetic"
    assert len(bundle["sources"]) == 7

    ra = json.loads((ROOT / "runs/rag-abstention/results.json").read_text(encoding="utf-8"))
    assert bundle["rag_abstention"]["dataset_census"] == ra["dataset_census"]
    assert bundle["rag_abstention"]["headline"] == ra["headline"]
    assert bundle["rag_abstention"]["config_sha256"] == ra["config_sha256"]
    assert len(bundle["rag_abstention"]["operating_points"]) == 21
    assert len(bundle["rag_abstention"]["questions"]) == 15

    rc = json.loads((ROOT / "runs/rag-chunk-curve/results.json").read_text(encoding="utf-8"))
    assert bundle["rag_chunk_curve"]["synthetic"] is True
    assert bundle["rag_chunk_curve"]["anchors"] == rc["anchors"]
    assert len(bundle["rag_chunk_curve"]["records"]) == 24
    assert len(bundle["rag_chunk_curve"]["anchor_table"]) == 5

    cg = json.loads((ROOT / "runs/citation-grounding-matrix/citation_grounding_summary.json").read_text(encoding="utf-8"))
    assert bundle["citation_grounding"]["source"] == "synthetic"
    assert bundle["citation_grounding"]["census"] == cg["census"]
    assert bundle["citation_grounding"]["pooled"] == cg["pooled"]
    assert bundle["citation_grounding"]["fabricated_claims"] == 1

    hs = json.loads((ROOT / "runs/hallucination-severity-stacked/results.json").read_text(encoding="utf-8"))
    assert bundle["hallucination_severity"]["grand_total"] == hs["grand_total"] == 85
    assert bundle["hallucination_severity"]["worst_critical"] == hs["worst_critical"]

    et = json.loads((ROOT / "runs/error-taxonomy-treemap/results.json").read_text(encoding="utf-8"))
    assert bundle["error_taxonomy"]["n_total"] == et["n_total"] == 1200
    assert bundle["error_taxonomy"]["n_categories"] == et["n_categories"] == 8
    assert bundle["error_taxonomy"]["n_leaves"] == et["n_leaves"] == 15
    assert bundle["error_taxonomy"]["worst_overlap_px2"] == 0.0

    odm = json.loads((ROOT / "runs/ocr-dom-mismatch-matrix/envelope.json").read_text(encoding="utf-8"))
    assert bundle["ocr_dom_mismatch"]["census"] == odm["census"]
    assert bundle["ocr_dom_mismatch"]["verdict"] == "FAIL"
    assert len(bundle["ocr_dom_mismatch"]["findings"]) == 11

    gft_meta = json.loads((ROOT / "runs/grounding-filter-table/results.json").read_text(encoding="utf-8").splitlines()[-1])
    assert bundle["grounding_filter"]["mode"] == "synthetic"
    assert bundle["grounding_filter"]["n"] == gft_meta["n"] == 24
    assert bundle["grounding_filter"]["mean_iou"] == gft_meta["mean_iou"]
    assert len(bundle["grounding_filter"]["tasks"]) == 24

    combined_n = (
        bundle["rag_abstention"]["dataset_census"]["questions"]
        + bundle["rag_chunk_curve"]["anchors"]["n_points"]
        + bundle["citation_grounding"]["census"]["claims"]
        + bundle["hallucination_severity"]["grand_total"]
        + bundle["error_taxonomy"]["n_total"]
        + bundle["ocr_dom_mismatch"]["census"]["pairs"]
        + bundle["grounding_filter"]["n"]
    )
    assert combined_n == 1379


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}rag-grounding-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/rag-grounding-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/rag-grounding-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    # site-search mount without inline onclick=
    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert "data-site-search-open" in text
    assert "onclick=" not in text.lower()

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}rag-grounding-lab.html"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"Raw RFC1918 IP found in {path.name}"


def test_four_tabs_provenance_export_cli_and_tables():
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
        end = text.index(f'id="panel-{LAB_IDS[idx + 1]}"') if idx + 1 < len(LAB_IDS) else text.index("</main>")
        seg = text[start:end]
        assert "SYNTHETIC" in seg, f"Missing SYNTHETIC provenance badge in {lab}"
        assert "N =" in seg, f"Missing sample-size N in {lab}"
        assert "Reproduce locally" in seg, f"Missing CLI repro block in {lab}"
        assert "rgl-table-details" in seg, f"Missing accessible table fallback in {lab}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "min-height: 44px" in css

    declared = set(re.findall(r"(--rgl-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--rgl-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert "onclick=" not in js.lower()
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert js.count("svgOpen(") >= 8
    assert 'role="img"' in js and "<title id=" in js and "aria-labelledby=" in js


def test_playground_crosslink_sitemap_and_llms():
    pg = PLAYGROUND.read_text(encoding="utf-8")
    assert 'href="rag-grounding-lab.html"' in pg

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}rag-grounding-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}rag-grounding-lab.html" in llms
