"""Wave 25 (PF-10) verification tests for CI Release-Readiness Gate Simulator.

Offline, stdlib-only checks covering:
- Data bundle parity with all 8 committed runs/ synthetic fixtures
- Policy controls, SHIP/HOLD/BLOCK badge logic hooks, YAML & CSV/JSON Blob export
- Four inline-SVG panels with accessible <title>/<desc> and <details> table twins
- Favicon parity, canonical URL, 1200x630 PNG OG card, OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs & zero raw RFC1918 private LAN IPs
- CSS custom-property hygiene, prefers-reduced-motion, >=44px tap targets
- audit.html cross-link, sitemap.xml & llms.txt registration
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "release-gate-sim.html"
CSS = SITE / "release-gate-sim.css"
JS = SITE / "release-gate-sim.js"
DATA_JS = SITE / "release-gate-sim-data.js"
OG_PNG = SITE / "media/social/og/release-gate-sim.png"
AUDIT = SITE / "audit.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)


def _png_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR", f"Not PNG: {path}"
    return struct.unpack(">II", b[16:24])


def _load_bundle() -> dict:
    raw = DATA_JS.read_text(encoding="utf-8")
    marker = "window.RELEASE_GATE_SIM_DATA = "
    idx = raw.index(marker) + len(marker)
    payload = raw[idx:].strip()
    if payload.endswith(";"):
        payload = payload[:-1]
    return json.loads(payload)


def test_data_bundle_matches_eight_committed_runs():
    bundle = _load_bundle()
    assert bundle["schema"] == "l3-portfolio/release-gate-sim-data/v1"
    assert bundle["provenance"] == "synthetic"
    assert len(bundle["sources"]) == 8

    rrg = json.loads((ROOT / "runs/release-readiness-gate/results.json").read_text(encoding="utf-8"))
    assert bundle["release_gate"]["counts"] == rrg["counts"]
    assert bundle["release_gate"]["verdict"] == rrg["verdict"] == "conditional-go"
    assert bundle["release_gate"]["release"] == rrg["release"]

    bdw = json.loads((ROOT / "runs/benchmark-delta-waterfall/results.json").read_text(encoding="utf-8"))
    assert bundle["benchmark_waterfall"]["n_tasks"] == bdw["n_tasks"] == 5
    assert bundle["benchmark_waterfall"]["baseline_total"] == bdw["baseline_total"] == 2.01
    assert bundle["benchmark_waterfall"]["candidate_total"] == bdw["candidate_total"] == 2.11
    assert bundle["benchmark_waterfall"]["net_delta"] == bdw["net_delta"] == 0.1
    assert bundle["benchmark_waterfall"]["trap"]["flagged"] is True

    svb = json.loads((ROOT / "runs/seed-variance-boxplot/results.json").read_text(encoding="utf-8"))
    assert bundle["seed_variance"]["n_models"] == svb["n_models"] == 4
    assert bundle["seed_variance"]["n_rows"] == svb["n_rows"] == 20
    assert sum(len(m["points"]) for m in bundle["seed_variance"]["models"]) == 20
    assert bundle["seed_variance"]["widest_spread_model"] == "gpt-fixture-c"

    rws = json.loads((ROOT / "runs/rubric-weight-sensitivity/results.json").read_text(encoding="utf-8"))
    assert bundle["rubric_sensitivity"]["n_models"] == rws["n_models"] == 5
    assert bundle["rubric_sensitivity"]["n_criteria"] == rws["n_criteria"] == 4
    assert bundle["rubric_sensitivity"]["max_abs_shift"] == rws["max_abs_shift"] == 4
    assert all(len(m["scores"]) == 4 for m in bundle["rubric_sensitivity"]["models"])

    tlw = json.loads((ROOT / "runs/trace-latency-waterfall/trace_latency_waterfall.json").read_text(encoding="utf-8"))
    assert bundle["trace_latency"]["summary"] == tlw["summary"]
    assert sum(t["n_spans"] for t in bundle["trace_latency"]["traces_detail"]) == 8

    cbs = json.loads((ROOT / "runs/cost-breakdown-stacked-bar/results.json").read_text(encoding="utf-8"))
    assert bundle["cost_breakdown"]["n_suites"] == cbs["n_suites"] == 4
    assert bundle["cost_breakdown"]["grand_total"] == cbs["grand_total"] == 76.1
    assert bundle["cost_breakdown"]["component_totals"] == cbs["component_totals"]

    sla = json.loads((ROOT / "runs/split-leakage-audit/audit.json").read_text(encoding="utf-8"))
    assert bundle["split_leakage"]["total_eval"] == sla["total_eval"] == 6
    assert bundle["split_leakage"]["counts"] == sla["counts"]
    assert len(bundle["split_leakage"]["leaked"]) == 4
    assert len(bundle["split_leakage"]["violations"]) == 3

    cls = json.loads((ROOT / "runs/contamination-leak-span-report/result.json").read_text(encoding="utf-8"))
    assert bundle["contamination_spans"]["gate"] == cls["gate"] == "PASS"
    assert bundle["contamination_spans"]["summary"] == cls["summary"]
    assert bundle["contamination_spans"]["max_contaminated"] == 2


def test_html_head_og_favicons_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}release-gate-sim.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/release-gate-sim.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/release-gate-sim.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}release-gate-sim.html"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"Raw RFC1918 IP found in {path.name}"


def test_panels_controls_tables_and_exports_present():
    text = HTML.read_text(encoding="utf-8")
    for section_id in ("sec-policy", "sec-waterfall", "sec-boxplot", "sec-slope", "sec-latcost", "sec-governance", "sec-yaml"):
        assert f'id="{section_id}"' in text

    for ctrl_id in (
        "pol-min-acc",
        "pol-max-lat",
        "pol-max-cost",
        "pol-max-spread",
        "pol-zero-leak",
        "pol-block-masked",
        "pol-allow-waived",
        "pol-sim-clean-split",
        "pol-sim-clean-release",
        "btn-export-json",
        "btn-export-csv",
        "btn-copy-yaml",
        "btn-download-yaml",
        "rgs-verdict-badge",
        "rgs-yaml-pre",
    ):
        assert f'id="{ctrl_id}"' in text

    for preset in ("block", "hold", "ship"):
        assert f'data-preset="{preset}"' in text

    assert text.count("rgs-table-details") >= 5
    assert "SYNTHETIC" in text
    assert "N =" in text


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css

    declared = set(re.findall(r"(--rgs-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--rgs-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert "new Blob(" in js and "createObjectURL" in js
    assert 'role="img"' in js and "<title id=" in js and "<desc id=" in js and "aria-labelledby=" in js
    for verdict in ('"SHIP"', '"HOLD"', '"BLOCK"'):
        assert verdict in js
    assert "--strict" not in js


def test_audit_crosslink_sitemap_and_llms():
    audit = AUDIT.read_text(encoding="utf-8")
    assert 'href="release-gate-sim.html"' in audit

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}release-gate-sim.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}release-gate-sim.html" in llms
