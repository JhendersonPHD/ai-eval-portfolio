"""Wave 49 (PF-22) verification tests for Pareto Cost-Accuracy Frontier,
ECE Reliability Calibration, Rubric Diff, Safety-Weighted & Prompt-Complexity Lab
(`site/calibration-pareto-lab.html`).

Offline, stdlib-only checks covering:
- Data bundle verbatim parity with all 13 committed runs/ artifacts (N = 1,103 primary items)
- Honest provenance disclosure (12 synthetic + 1 deterministic site-audit `visual-qa-rag-chunk-curve`)
- Safety-rubric weighted math parity (72 findings, 270.5 weighted total, committed budget 120)
- Zero local home-dir paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Interactive cost-budget slider, p50 SLA slider, gap-alert & T-scale sliders, ablation threshold,
  safety budget slider, rubric/drift/modality filter chips, <details> table twins, CSV/JSON/MD Blob export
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
HTML = SITE / "calibration-pareto-lab.html"
CSS = SITE / "calibration-pareto-lab.css"
JS = SITE / "calibration-pareto-lab.js"
DATA_JS = SITE / "calibration-pareto-lab-data.js"
OG_PNG = SITE / "media/social/og/calibration-pareto-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "pareto-latency",
    "calibration-rag",
    "prompt-lab",
    "rubric-drift",
)
RUN_PAIRS = (
    ("action_cost_pareto_card", "runs/action-cost-pareto-card/result.json", "synthetic"),
    ("csv_pareto_scatter_cost", "runs/csv-pareto-scatter-cost/summary.json", "synthetic"),
    ("csv_pareto_scatter", "runs/csv-pareto-scatter/summary.json", "synthetic"),
    ("latency_percentile_boxplot", "runs/latency-percentile-boxplot/result.json", "synthetic"),
    ("csv_reliability_curve", "runs/csv-reliability-curve/results.json", "synthetic"),
    ("visual_qa_rag_chunk_curve", "runs/visual-qa-rag-chunk-curve/results.json", "site-audit"),
    ("prompt_ablation_matrix", "runs/prompt-ablation-matrix/result.json", "synthetic"),
    ("prompt_complexity_buckets", "runs/prompt-complexity-buckets/results.json", "synthetic"),
    ("prompt_pack_exporter", "runs/prompt-pack-exporter/results.json", "synthetic"),
    ("rubric_diff_html", "runs/rubric-diff-html/summary.json", "synthetic"),
    ("safety_rubric_weighted_stacked", "runs/safety-rubric-weighted-stacked/input.json", "synthetic"),
    ("tool_schema_drift", "runs/tool-schema-drift/results.json", "synthetic"),
    ("bench_changelog_diff_card", "runs/bench-changelog-diff-card/results.json", "synthetic"),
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


def test_data_bundle_matches_thirteen_committed_runs_and_strips_pii_paths():
    bundle = _load_js_object(DATA_JS, "window.CALIBRATION_PARETO_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/calibration-pareto-lab-data/v1"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 13
    assert len(bundle["sources"]) == 13
    assert bundle["n_primary_total"] == sum(s["n_primary"] for s in bundle["sources"]) == 1103

    src_by_key = {s["key"]: s for s in bundle["sources"]}
    for key, rel_path, expected_prov in RUN_PAIRS:
        src = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        assert bundle[key] == src, f"Mismatch for {key} vs {rel_path}"
        assert src_by_key[key]["provenance"] == expected_prov

    # Key numerical invariants across all 13 datasets
    assert bundle["action_cost_pareto_card"]["verdict"] == "FAIL"
    assert bundle["action_cost_pareto_card"]["census"]["tasks"] == 24
    assert bundle["csv_pareto_scatter_cost"]["n_frontier"] == 4
    assert bundle["csv_pareto_scatter"]["n_frontier"] == 3
    assert bundle["latency_percentile_boxplot"]["verdict"] == "PASS"
    assert bundle["latency_percentile_boxplot"]["fastest_run"]["p50"] == 120.0
    assert bundle["csv_reliability_curve"]["n_samples"] == 925
    assert bundle["csv_reliability_curve"]["ece"] == 0.116595
    assert bundle["csv_reliability_curve"]["mce"] == 0.18
    assert bundle["visual_qa_rag_chunk_curve"]["summary"]["clean"] is True
    assert bundle["visual_qa_rag_chunk_curve"]["summary"]["totals"]["console_errors"] == 0
    assert bundle["visual_qa_rag_chunk_curve"]["summary"]["per_page"]["mobile:index.html"]["scrollable_info"] == 6
    assert bundle["prompt_ablation_matrix"]["best_variant"] == "v_cot"
    assert bundle["prompt_ablation_matrix"]["grand_mean"] == 0.7056
    assert bundle["prompt_complexity_buckets"]["coverage_pct"] == 100.0
    assert bundle["prompt_complexity_buckets"]["n"] == 40
    assert bundle["prompt_pack_exporter"]["n_cards"] == 4
    assert len(bundle["prompt_pack_cards"]) == 4
    assert bundle["rubric_diff_html"]["counts"] == {"changed": 2, "added": 1, "removed": 1, "unchanged": 1}
    assert bundle["safety_weighted_summary"]["n_findings"] == 72
    assert bundle["safety_weighted_summary"]["total_weighted"] == 270.5
    assert bundle["safety_weighted_summary"]["committed_threshold"] == 120
    assert bundle["tool_schema_drift"]["n_params"] == 5
    assert bundle["tool_schema_drift"]["counts"]["removed"] == 1
    assert bundle["tool_schema_drift"]["counts"]["type_changed"] == 1
    assert bundle["tool_schema_drift"]["counts"]["added_required"] == 1
    assert bundle["bench_changelog_diff_card"]["totals"]["improved_pairs"] == 1

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data, "Local home directory leaked into data bundle"
    assert "/home/" not in raw_data, "/home/ prefix leaked into data bundle"
    assert not RFC1918_RE.search(raw_data), "Raw RFC1918 IP found in data bundle"


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}calibration-pareto-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/calibration-pareto-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/calibration-pareto-lab.png">' in text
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
    assert ld["url"] == f"{BASE}calibration-pareto-lab.html"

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

    for cid in (
        "cost-budget",
        "cost-budget-reset",
        "p50-budget",
        "p50-budget-reset",
        "gap-alert",
        "gap-alert-reset",
        "temp-scale",
        "temp-reset",
        "ablation-thresh",
        "ablation-reset",
        "safety-budget",
        "safety-budget-reset",
        "export-pack-md",
    ):
        assert f'id="{cid}"' in text, f"Missing control id={cid}"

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
        if lab == "calibration-rag":
            assert "SITE-AUDIT" in seg, "Missing SITE-AUDIT provenance disclosure for visual-qa-rag-chunk-curve"
        assert "N =" in seg, f"Missing sample-size N in {lab}"
        assert "Reproduce locally" in seg, f"Missing CLI repro block in {lab}"
        assert "cpl-table-details" in seg, f"Missing accessible table fallback in {lab}"

    for tool_rel in re.findall(r"python3\s+((?:tools|scripts|ops/evals)/[A-Za-z0-9_]+\.py)", text):
        assert (ROOT / tool_rel).exists(), f"CLI snippet references missing script: {tool_rel}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "@page" in css
    assert "min-height: 44px" in css
    assert ".cpl-foot a" in css

    declared = set(re.findall(r"(--cpl-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--cpl-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert not INLINE_HANDLER_RE.search(js)
    assert not INLINE_STYLE_RE.search(js)
    assert "innerHTML" not in js
    assert "outerHTML" not in js
    assert "insertAdjacentHTML" not in js
    assert "document.write" not in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert 'role: "img"' in js and 's("title"' in js and '"aria-labelledby"' in js


def test_cross_site_registration_in_playground_sitemap_and_llms():
    playground = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="calibration-pareto-lab.html"' in playground
    assert "PF-22" in playground

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}calibration-pareto-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}calibration-pareto-lab.html" in llms
