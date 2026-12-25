"""Wave 37 (PF-16) verification tests for Security, Contamination &
Trace Redaction Lab.

Offline, stdlib-only checks covering:
- Data bundle parity with all 10 committed runs/ artifacts (N = 1,980 primary)
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Interactive Jaccard threshold slider & ROC operating-point slider
- Honest sample-size N + SYNTHETIC provenance badges, <details> table twins, CSV/JSON Blob export, CLI reproducer
- site-search.css / site-search-index.js / site-search.js mount & zero inline event handlers
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs & zero raw RFC1918 private LAN IPs
- CSS custom-property hygiene, prefers-reduced-motion, @media print, >=44px tap targets
- Additive registration in playground.html, sitemap.xml & llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "security-redaction-lab.html"
CSS = SITE / "security-redaction-lab.css"
JS = SITE / "security-redaction-lab.js"
DATA_JS = SITE / "security-redaction-lab-data.js"
OG_PNG = SITE / "media/social/og/security-redaction-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "contamination-leakage",
    "mcp-redaction",
    "injection-refusal",
    "schema-timeout",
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
    bundle = _load_js_object(DATA_JS, "window.SECURITY_REDACTION_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/security-redaction-lab-data/v1"
    assert bundle["provenance"] == "synthetic"
    assert len(bundle["sources"]) == 10

    expected_pairs = (
        ("dataset_contamination_matrix", "runs/dataset-contamination-matrix/result.json"),
        ("dataset_leakage_clusterer", "runs/dataset-leakage-clusterer/report.json"),
        ("mcp_exfil_boundary", "runs/mcp-exfil-boundary-bench/result.json"),
        ("eval_trace_redaction", "runs/eval-trace-redaction-verifier/results.json"),
        ("prompt_injection_roc", "runs/prompt-injection-roc/result.json"),
        ("prompt_injection_scorecard", "runs/prompt-injection-defense-scorecard/results.json"),
        ("refusal_seed_flip", "runs/refusal-seed-flip-dotplot/result.json"),
        ("schema_repair_table", "runs/schema-repair-table/schema_repair_table.json"),
        ("json_repair_scorecard", "runs/json-repair-scorecard/json_repair_scorecard.json"),
        ("tool_timeout_recovery", "runs/tool-timeout-recovery-table/result.json"),
    )
    for key, rel_path in expected_pairs:
        src = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        # Public site/ bundle strips the local workstation home-dir prefix from input path
        if key == "prompt_injection_scorecard" and isinstance(src.get("input"), str):
            src["input"] = src["input"].replace(str(ROOT) + "/", "")
        assert bundle[key] == src, f"Mismatch for {key} vs {rel_path}"

    assert bundle["dataset_contamination_matrix"]["verdict"] == "FAIL"
    assert bundle["dataset_contamination_matrix"]["counts"]["contaminated"] == 3
    assert bundle["dataset_leakage_clusterer"]["verdict"] == "PASS"
    assert bundle["dataset_leakage_clusterer"]["n_pairs"] == 10
    assert bundle["mcp_exfil_boundary"]["verdict"] == "PASS"
    assert bundle["mcp_exfil_boundary"]["census"]["calls"] == 12
    assert bundle["eval_trace_redaction"]["census"]["leaked"] == 5
    assert bundle["prompt_injection_roc"]["auroc"] == 0.6389
    assert bundle["prompt_injection_scorecard"]["verdict"] == "DEGRADED"
    assert bundle["refusal_seed_flip"]["pooled"]["flip_rate"] == 0.5
    assert bundle["schema_repair_table"]["census"]["samples"] == 822
    assert bundle["json_repair_scorecard"]["census"]["samples"] == 940
    assert bundle["tool_timeout_recovery"]["verdict"] == "FAIL"
    assert bundle["n_primary_total"] == 1980
    assert sum(src["n_primary"] for src in bundle["sources"]) == 1980


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}security-redaction-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/security-redaction-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/security-redaction-lab.png">' in text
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
    assert ld["url"] == f"{BASE}security-redaction-lab.html"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"Raw RFC1918 IP found in {path.name}"


def test_four_tabs_sliders_provenance_export_cli_and_tables():
    text = HTML.read_text(encoding="utf-8")
    assert 'role="tablist"' in text
    assert len(re.findall(r'role="tab"', text)) == 4
    assert len(re.findall(r'role="tabpanel"', text)) == 4
    assert 'id="leak-jaccard"' in text
    assert 'id="roc-index"' in text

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
        assert "srl-table-details" in seg, f"Missing accessible table fallback in {lab}"

    for tool_rel in re.findall(r"python3\s+(tools/[A-Za-z0-9_]+\.py)", text):
        assert (ROOT / tool_rel).exists(), f"CLI snippet references missing script: {tool_rel}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css

    declared = set(re.findall(r"(--srl-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--srl-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert not INLINE_HANDLER_RE.search(js)
    assert "innerHTML" not in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert js.count("svgOpen(") >= 12
    assert 'role: "img"' in js and 's("title"' in js and '"aria-labelledby"' in js


def test_playground_sitemap_and_llms_registration():
    playground = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="security-redaction-lab.html"' in playground

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}security-redaction-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}security-redaction-lab.html" in llms
