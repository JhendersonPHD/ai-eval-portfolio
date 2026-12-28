"""Wave 39 (PF-17) verification tests for Eval Reliability, Prompt-Ablation &
Budget Scorecard Lab plus unified Wave 35-39 Cmd/Ctrl+K search sync.

Offline, stdlib-only checks covering:
- Data bundle parity with all 10 committed runs/ artifacts (N = 572 primary items)
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Interactive pass@k selector, ablation gate slider, radar toggles & monthly budget slider
- Honest sample-size N + SYNTHETIC provenance badges, <details> table twins, CSV/JSON Blob export, CLI reproducer
- site-search.css / site-search-index.js / site-search.js mount & zero inline event handlers
- site-search-index.js sync (73 entries incl. cua-grounding-lab, security-redaction-lab, eval-reliability-lab)
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs, zero raw RFC1918 private LAN IPs, zero local home paths
- CSS custom-property hygiene, prefers-reduced-motion, @media print, >=44px tap targets (incl. footer links)
- Additive registration in playground.html, index.html, audit.html, sitemap.xml & llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "eval-reliability-lab.html"
CSS = SITE / "eval-reliability-lab.css"
JS = SITE / "eval-reliability-lab.js"
DATA_JS = SITE / "eval-reliability-lab-data.js"
OG_PNG = SITE / "media/social/og/eval-reliability-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
SEARCH_INDEX_JS = SITE / "site-search-index.js"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "flakiness-coverage",
    "ablation-difficulty",
    "radar-changelog",
    "budget-pareto",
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


def test_data_bundle_matches_ten_committed_runs():
    bundle = _load_js_object(DATA_JS, "window.EVAL_RELIABILITY_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/eval-reliability-lab-data/v1"
    assert bundle["provenance"] == "synthetic"
    assert len(bundle["sources"]) == 10

    expected_pairs = (
        ("flakiness_variance", "runs/flakiness-variance/flakiness_summary.json"),
        ("eval_coverage_heatmap", "runs/eval-coverage-heatmap/results.json"),
        ("prompt_ablation_matrix", "runs/prompt-ablation-interactive-matrix/result.json"),
        ("eval_difficulty_stacked_bars", "runs/eval-difficulty-stacked-bars/results.json"),
        ("eval_radar", "runs/eval-radar/eval_radar.json"),
        ("regression_diff_matrix", "runs/regression-diff-matrix/results.json"),
        ("benchmark_regression_changelog", "runs/benchmark-regression-changelog/results.json"),
        ("eval_budget_widget", "runs/eval-budget-widget/results.json"),
        ("prompt_cost_accuracy_pareto", "runs/prompt-cost-accuracy-pareto/results.json"),
        ("eval_cost_table", "runs/eval-cost-table/results.json"),
    )
    for key, rel_path in expected_pairs:
        src = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        assert bundle[key] == src, f"Mismatch for {key} vs {rel_path}"

    assert bundle["flakiness_variance"]["suite"]["mean_pass_at_k"] == 0.845
    assert bundle["flakiness_variance"]["counts"]["unstable"] == 7
    assert bundle["flakiness_variance"]["counts"]["high_variance"] == 4
    assert bundle["eval_coverage_heatmap"]["grand_total"] == 270
    assert bundle["prompt_ablation_matrix"]["verdict"] == "PASS"
    assert bundle["prompt_ablation_matrix"]["best_variant"] == "v_cot"
    assert bundle["eval_difficulty_stacked_bars"]["total_items"] == 162
    assert len(bundle["eval_radar"]["axes"]) == 5
    assert len(bundle["eval_radar"]["runs"]) == 3
    assert bundle["regression_diff_matrix"]["n_regressed"] == 2
    assert bundle["benchmark_regression_changelog"]["gate_rc"] == 3
    assert bundle["eval_budget_widget"]["defaults"]["cadence"] == 4
    assert bundle["prompt_cost_accuracy_pareto"]["n_frontier"] == 5
    assert bundle["prompt_cost_accuracy_pareto"]["n_dominated"] == 7
    assert bundle["eval_cost_table"]["best_value"] == "mid-tier"
    assert bundle["n_primary_total"] == 572
    assert sum(src["n_primary"] for src in bundle["sources"]) == 572

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data, "Local home directory leaked into data bundle"


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}eval-reliability-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/eval-reliability-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/eval-reliability-lab.png">' in text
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
    assert ld["url"] == f"{BASE}eval-reliability-lab.html"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"Raw RFC1918 IP found in {path.name}"


def test_four_tabs_controls_provenance_export_cli_and_tables():
    text = HTML.read_text(encoding="utf-8")
    assert 'role="tablist"' in text
    assert len(re.findall(r'role="tab"', text)) == 4
    assert len(re.findall(r'role="tabpanel"', text)) == 4
    assert 'id="abl-threshold"' in text
    assert 'id="budget-cadence"' in text
    assert 'id="budget-size"' in text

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
        assert "erl-table-details" in seg, f"Missing accessible table fallback in {lab}"

    for tool_rel in re.findall(r"python3\s+(tools/[A-Za-z0-9_]+\.py)", text):
        assert (ROOT / tool_rel).exists(), f"CLI snippet references missing script: {tool_rel}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css
    assert ".erl-foot a" in css

    declared = set(re.findall(r"(--erl-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--erl-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert not INLINE_HANDLER_RE.search(js)
    assert "innerHTML" not in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert js.count("svgOpen(") >= 13
    assert 'role: "img"' in js and 's("title"' in js and '"aria-labelledby"' in js


def test_search_index_and_cross_site_registration():
    search_payload = _load_js_object(SEARCH_INDEX_JS, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert search_payload["count"] == len(search_payload["entries"])
    assert search_payload["count"] >= 73, "index shrank below the W39 baseline"
    hrefs = {e["href"] for e in search_payload["entries"]}
    for lab_href in ("cua-grounding-lab.html", "security-redaction-lab.html", "eval-reliability-lab.html"):
        assert lab_href in hrefs, f"Missing from site-search-index.js: {lab_href}"

    playground = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="eval-reliability-lab.html"' in playground

    index_html = INDEX_HTML.read_text(encoding="utf-8")
    for lab_href in ("cua-grounding-lab.html", "security-redaction-lab.html", "eval-reliability-lab.html"):
        assert f'href="{lab_href}"' in index_html, f"index.html missing link to {lab_href}"

    audit_html = AUDIT_HTML.read_text(encoding="utf-8")
    assert 'href="security-redaction-lab.html"' in audit_html
    assert 'href="eval-reliability-lab.html"' in audit_html

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}eval-reliability-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}eval-reliability-lab.html" in llms
