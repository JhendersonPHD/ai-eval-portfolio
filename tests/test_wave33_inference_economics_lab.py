"""Wave 33 (PF-14) verification tests for Inference Economics, KV-Cache SLO &
Failure-Cluster Lab plus Unified Cmd+K Search Index Sync (PF-12..PF-14).

Offline, stdlib-only checks covering:
- Data bundle parity with all 8 committed runs/ artifacts
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Honest sample-size N + provenance badges, <details> table twins, CSV/JSON Blob export, CLI reproducer
- Interactive monthly request-volume slider in KV-cache simulator
- site-search.css / site-search-index.js / site-search.js mount & zero inline event handlers
- Unified Cmd+K search index covers rag-grounding-lab.html, judge-drift-lab.html, inference-economics-lab.html
- index.html discovery cross-links + preserved data-owner-url placeholders
- audit.html Economics Lab link card
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs & zero raw RFC1918 private LAN IPs
- CSS custom-property hygiene, prefers-reduced-motion, @media print, >=44px tap targets
- sitemap.xml & llms.txt registration
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "inference-economics-lab.html"
CSS = SITE / "inference-economics-lab.css"
JS = SITE / "inference-economics-lab.js"
DATA_JS = SITE / "inference-economics-lab-data.js"
OG_PNG = SITE / "media/social/og/inference-economics-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "pareto-sla",
    "cache-savings",
    "oss-diff",
    "failure-clusters",
)
WAVE_29_33_LABS = (
    "rag-grounding-lab.html",
    "judge-drift-lab.html",
    "inference-economics-lab.html",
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


def test_data_bundle_matches_eight_committed_runs():
    bundle = _load_js_object(DATA_JS, "window.INFERENCE_ECONOMICS_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/inference-economics-lab-data/v1"
    assert len(bundle["sources"]) == 8

    lcs = json.loads((ROOT / "runs/latency-cost-scatter/results.json").read_text(encoding="utf-8"))
    assert bundle["latency_cost_scatter"]["anchors"] == lcs["anchors"]
    assert bundle["latency_cost_scatter"]["models"] == lcs["models"]
    assert len(bundle["latency_cost_scatter"]["frontier"]) == 13

    ltf = json.loads((ROOT / "runs/latency-throughput-frontier-card/results.json").read_text(encoding="utf-8"))
    assert bundle["latency_throughput_frontier"]["n_runs"] == ltf["n_runs"] == 15
    assert bundle["latency_throughput_frontier"]["champion"] == ltf["champion"] == "mid-moe"
    assert bundle["latency_throughput_frontier"]["slo_ms"] == ltf["slo_ms"] == 250.0

    sla = json.loads((ROOT / "runs/latency-sla-percentile-card/card.json").read_text(encoding="utf-8"))
    assert bundle["latency_sla"]["rendered_count"] == sla["rendered_count"] == 9
    assert bundle["latency_sla"]["total_rows"] == sla["total_rows"] == 10
    assert bundle["latency_sla"]["breach_count"] == sla["breach_count"] == 2
    assert bundle["latency_sla"]["rows"] == sla["rows"]

    cce = json.loads((ROOT / "runs/context-cache-explorer/results.json").read_text(encoding="utf-8"))
    assert bundle["context_cache"]["anchors"] == cce["anchors"]
    assert len(bundle["context_cache"]["curve"]) == len(cce["curve"]) == 20

    ecs = json.loads((ROOT / "runs/eval-cost-savings-card/results.json").read_text(encoding="utf-8"))
    assert bundle["cost_savings"]["best_strategy"] == ecs["best_strategy"] == "cache-then-route"
    assert bundle["cost_savings"]["cards"] == ecs["cards"]

    obd = json.loads((ROOT / "runs/oss-benchmark-diff/diff-table.json").read_text(encoding="utf-8"))
    assert bundle["oss_diff"]["rows"] == obd["rows"]
    assert len(bundle["oss_diff"]["rows"]) == 16

    fcb = json.loads((ROOT / "runs/eval-failure-cluster-browser/results.json").read_text(encoding="utf-8"))
    assert bundle["failure_clusters"]["n_records"] == fcb["n_records"] == 9
    assert bundle["failure_clusters"]["clusters"] == fcb["clusters"]
    assert bundle["failure_clusters"]["severity_census"] == fcb["severity_census"]

    fte_lines = [ln.strip() for ln in (ROOT / "runs/eval-failure-trend-explorer/results.json").read_text(encoding="utf-8").splitlines() if ln.strip()]
    fte = json.loads(next(ln for ln in fte_lines if ln.startswith("{")))
    assert bundle["failure_trends"]["n_records"] == fte["n_records"] == 12
    assert bundle["failure_trends"]["deltas"] == fte["deltas"]
    assert bundle["failure_trends"]["matrix"] == fte["matrix"]

    combined_n = sum(src["n_primary"] for src in bundle["sources"])
    assert combined_n == 106


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}inference-economics-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/inference-economics-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/inference-economics-lab.png">' in text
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
    assert ld["url"] == f"{BASE}inference-economics-lab.html"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"Raw RFC1918 IP found in {path.name}"


def test_four_tabs_slider_provenance_export_cli_and_tables():
    text = HTML.read_text(encoding="utf-8")
    assert 'role="tablist"' in text
    assert len(re.findall(r'role="tab"', text)) == 4
    assert len(re.findall(r'role="tabpanel"', text)) == 4
    assert 'id="cs-volume"' in text

    for lab in LAB_IDS:
        assert f'id="tab-{lab}"' in text
        assert f'id="panel-{lab}"' in text
        assert f'data-export="csv" data-lab="{lab}"' in text
        assert f'data-export="json" data-lab="{lab}"' in text

    for idx, lab in enumerate(LAB_IDS):
        start = text.index(f'id="panel-{lab}"')
        end = text.index(f'id="panel-{LAB_IDS[idx + 1]}"') if idx + 1 < len(LAB_IDS) else text.index("</main>")
        seg = text[start:end]
        assert "SYNTHETIC" in seg, f"Missing SYNTHETIC provenance disclosure in {lab}"
        assert "N =" in seg, f"Missing sample-size N in {lab}"
        assert "Reproduce locally" in seg, f"Missing CLI repro block in {lab}"
        assert "iel-table-details" in seg, f"Missing accessible table fallback in {lab}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css

    declared = set(re.findall(r"(--iel-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--iel-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert not INLINE_HANDLER_RE.search(js)
    assert "innerHTML" not in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert js.count("svgOpen(") >= 8
    assert 'role: "img"' in js and 's("title"' in js and '"aria-labelledby"' in js


def test_search_index_sync_crosslinks_sitemap_and_llms():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 70, "index shrank below the W33 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for lab_href in WAVE_29_33_LABS:
        assert lab_href in hrefs, f"Missing {lab_href} in site-search-index.js"

    home = INDEX_HTML.read_text(encoding="utf-8")
    for lab_href in WAVE_29_33_LABS:
        assert f'href="{lab_href}"' in home, f"index.html missing link to {lab_href}"
    assert home.count('data-owner-url=""') >= 2

    audit = AUDIT_HTML.read_text(encoding="utf-8")
    assert 'href="inference-economics-lab.html"' in audit

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}inference-economics-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}inference-economics-lab.html" in llms
