"""Wave 45 (PF-20) verification tests for Hallucination Severity, Refusal &
Latency-Accuracy CI Frontier Lab (`site/hallucination-frontier-lab.html`) and
unified Cmd/Ctrl+K search index sync (`PF-18..PF-20`, 73 -> 76 entries).

Offline, stdlib-only checks covering:
- Data bundle verbatim parity with all 12 committed runs/ synthetic artifacts (N = 88 primary items)
- Honest synthetic provenance disclosure across all 12 sources and all 4 labs
- Zero local home-dir paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Interactive SLA latency cutoff slider, filters, toggles, <details> table twins, CSV/JSON Blob export
- Copyable CLI reproducers pointing to real tools/*.py and ops/evals/*.py files
- site-search.css / site-search-index.js / site-search.js mount & zero inline event handlers
- site-search-index.js count 76 covering visual-qa-viewport-lab.html, agent-trajectory-lab.html, hallucination-frontier-lab.html
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs
- CSS custom-property hygiene, prefers-reduced-motion, @media print (<=2-page brief), >=44px tap targets
- JS strict textContent-only XSS safety (zero innerHTML / outerHTML / insertAdjacentHTML / document.write)
- Additive registration in index.html (data-owner-url preserved), audit.html, playground.html, sitemap.xml & llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "hallucination-frontier-lab.html"
CSS = SITE / "hallucination-frontier-lab.css"
JS = SITE / "hallucination-frontier-lab.js"
DATA_JS = SITE / "hallucination-frontier-lab-data.js"
OG_PNG = SITE / "media/social/og/hallucination-frontier-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "hallucination-citation",
    "refusal-composition",
    "latency-frontier",
    "cache-passk-occlusion",
)
RUN_PAIRS = (
    ("citation_grounding_report", "runs/citation-grounding-report/grounding_report.json"),
    ("rag_citation_pr_curve", "runs/rag-citation-pr-curve/result.json"),
    ("prompt_cache_savings_card", "runs/prompt-cache-savings-card/result.json"),
    ("eval_hallucination_severity_matrix", "runs/eval-hallucination-severity-matrix/result.json"),
    ("occlusion_impact_table", "runs/occlusion-impact-table/result.json"),
    ("latency_accuracy_ci_frontier", "runs/latency-accuracy-ci-frontier/payload.json"),
    ("grounding_confusion_gallery", "runs/grounding-confusion-gallery/results.json"),
    ("pass_rate_ci_table", "runs/pass-rate-ci-table/result.json"),
    ("refusal_composition_stacked_bars", "runs/refusal-composition-stacked-bars/result.json"),
    ("refusal_overrefusal_grouped_bars", "runs/refusal-overrefusal-grouped-bars/result.json"),
    ("latency_percentile_distribution", "runs/latency-percentile-distribution/result.json"),
    ("pass_at_k_threshold_card", "runs/pass-at-k-threshold-card/results.json"),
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


def test_data_bundle_matches_twelve_committed_runs_and_strips_pii_paths():
    bundle = _load_js_object(DATA_JS, "window.HALLUCINATION_FRONTIER_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/hallucination-frontier-lab-data/v1"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 12
    assert len(bundle["sources"]) == 12
    assert bundle["n_primary_total"] == sum(s["n_primary"] for s in bundle["sources"]) == 88
    assert all(s["provenance"] == "synthetic" for s in bundle["sources"])

    for key, rel_path in RUN_PAIRS:
        src = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        assert bundle[key] == src, f"Mismatch for {key} vs {rel_path}"

    # Key numerical invariants across the 12 datasets
    assert bundle["citation_grounding_report"]["summary"]["corpus_coverage_pct"] == 97.93
    assert bundle["rag_citation_pr_curve"]["census"]["n_claims"] == 15
    assert bundle["rag_citation_pr_curve"]["verdict"] == "PASS"
    assert bundle["prompt_cache_savings_card"]["pooled"]["total_daily_saved_s"] == 10050.0
    assert bundle["eval_hallucination_severity_matrix"]["accuracy"] == 0.625
    assert bundle["occlusion_impact_table"]["readings"] == 12
    assert bundle["latency_accuracy_ci_frontier"]["n_models"] == 5
    assert bundle["latency_accuracy_ci_frontier"]["undecided"] == ["huge-slow"]
    assert bundle["grounding_confusion_gallery"]["counts"] == {"fn": 1, "fp": 1, "tp": 2}
    assert bundle["pass_rate_ci_table"]["pooled"]["trials"] == 311
    assert bundle["refusal_composition_stacked_bars"]["worst_false"]["id"] == "strict-sentinel"
    assert bundle["refusal_overrefusal_grouped_bars"]["thresholds"]["max_false"] == 0.35
    assert bundle["latency_percentile_distribution"]["fastest_run"]["p50"] == 120.0
    assert bundle["pass_at_k_threshold_card"]["elbow_k"] == 4

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data, "Local home directory leaked into data bundle"
    assert "/home/" not in raw_data, "/home/ prefix leaked into data bundle"
    assert not RFC1918_RE.search(raw_data), "Raw RFC1918 IP found in data bundle"


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}hallucination-frontier-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/hallucination-frontier-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/hallucination-frontier-lab.png">' in text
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
    assert ld["url"] == f"{BASE}hallucination-frontier-lab.html"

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
    assert 'id="sla-cutoff"' in text and 'id="sla-reset"' in text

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
        assert "N =" in seg, f"Missing sample-size N in {lab}"
        assert "Reproduce locally" in seg, f"Missing CLI repro block in {lab}"
        assert "hfl-table-details" in seg, f"Missing accessible table fallback in {lab}"

    for tool_rel in re.findall(r"python3\s+((?:tools|scripts|ops/evals)/[A-Za-z0-9_]+\.py)", text):
        assert (ROOT / tool_rel).exists(), f"CLI snippet references missing script: {tool_rel}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "@page" in css
    assert "min-height: 44px" in css
    assert ".hfl-foot a" in css

    declared = set(re.findall(r"(--hfl-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--hfl-[a-z0-9-]+)\)", css))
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


def test_search_index_sync_and_cross_site_registration():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 76, "index shrank below the W45 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for lab_href in (
        "visual-qa-viewport-lab.html",
        "agent-trajectory-lab.html",
        "hallucination-frontier-lab.html",
    ):
        assert lab_href in hrefs, f"Missing {lab_href} in site-search-index.js"

    index_html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'href="visual-qa-viewport-lab.html"' in index_html
    assert 'href="agent-trajectory-lab.html"' in index_html
    assert 'href="hallucination-frontier-lab.html"' in index_html
    assert index_html.count('data-owner-url=""') >= 2

    audit_html = AUDIT_HTML.read_text(encoding="utf-8")
    assert 'href="agent-trajectory-lab.html"' in audit_html
    assert 'href="hallucination-frontier-lab.html"' in audit_html

    playground = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="hallucination-frontier-lab.html"' in playground

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}hallucination-frontier-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}hallucination-frontier-lab.html" in llms
