"""Wave 31 (PF-13) verification tests for LLM-as-a-Judge Calibration,
Multi-Turn Drift & Jailbreak Decay Lab.

Offline, stdlib-only checks covering:
- Data bundle parity with all 8 committed runs/ synthetic fixture sets (10 JSON files)
- 4 accessible tabbed inline-SVG labs (tablist/tab/tabpanel + keyboard nav)
- Honest sample-size N + SYNTHETIC provenance badges on every tab
- Accessible <details> data-table twin + CSV/JSON Blob export + CLI reproducer on every tab
- site-search.css / site-search-index.js / site-search.js mount with zero inline event handlers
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
HTML = SITE / "judge-drift-lab.html"
CSS = SITE / "judge-drift-lab.css"
JS = SITE / "judge-drift-lab.js"
DATA_JS = SITE / "judge-drift-lab-data.js"
OG_PNG = SITE / "media/social/og/judge-drift-lab.png"
PLAYGROUND = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "judge-agreement",
    "confusion-drilldown",
    "drift-jailbreak",
    "prompt-defense",
)
RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)
INLINE_HANDLER_RE = re.compile(r"\bon[a-z]+\s*=", re.I)


def _png_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR", f"Not PNG: {path}"
    return struct.unpack(">II", b[16:24])


def _load_bundle() -> dict:
    raw = DATA_JS.read_text(encoding="utf-8")
    marker = "window.JUDGE_DRIFT_LAB_DATA = "
    idx = raw.index(marker) + len(marker)
    payload = raw[idx:].strip()
    if payload.endswith(";"):
        payload = payload[:-1]
    return json.loads(payload)


def test_data_bundle_matches_eight_committed_runs():
    bundle = _load_bundle()
    assert bundle["schema"] == "l3-portfolio/judge-drift-lab-data/v1"
    assert bundle["provenance"] == "synthetic"
    assert len(bundle["sources"]) == 8

    rh = json.loads((ROOT / "runs/judge-calibration-residual-hist/hist.json").read_text(encoding="utf-8"))
    assert bundle["residual_hist"]["total_rows"] == rh["total_rows"] == 13
    assert bundle["residual_hist"]["rendered_count"] == rh["rendered_count"] == 11
    assert bundle["residual_hist"]["verdict"] == rh["verdict"] == "BREACH"
    assert bundle["residual_hist"]["bias"] == rh["bias"]
    assert bundle["residual_hist"]["mae"] == rh["mae"]
    assert bundle["residual_hist"]["worst"] == rh["worst"]
    assert len(bundle["residual_hist"]["findings"]) == 3

    ira = json.loads((ROOT / "runs/inter-rater-agreement/results.json").read_text(encoding="utf-8"))
    assert bundle["inter_rater"]["n_items"] == ira["n_items"] == 12
    assert bundle["inter_rater"]["n_evaluators"] == ira["n_evaluators"] == 4
    assert len(bundle["inter_rater"]["pairs"]) == 6
    assert bundle["inter_rater"]["pairs"] == ira["pairs"]

    cmh = json.loads((ROOT / "runs/confusion-matrix-heatmap/results.json").read_text(encoding="utf-8"))
    assert bundle["confusion_heatmap"]["n"] == cmh["n"] == 150
    assert bundle["confusion_heatmap"]["trace"] == cmh["trace"] == 124
    assert bundle["confusion_heatmap"]["counts"] == cmh["counts"]
    assert bundle["confusion_heatmap"]["row_totals"][3] == 0

    cmd = json.loads((ROOT / "runs/confusion-drilldown-card/metrics.json").read_text(encoding="utf-8"))
    assert bundle["confusion_drilldown"]["total"] == cmd["total"] == 626
    assert bundle["confusion_drilldown"]["trace"] == cmd["trace"] == 557
    assert bundle["confusion_drilldown"]["weak_classes"] == cmd["weak_classes"]
    assert bundle["confusion_drilldown"]["counts"] == cmd["counts"]

    td = json.loads((ROOT / "runs/turn-degradation-sparkline/turn_degradation_summary.json").read_text(encoding="utf-8"))
    assert bundle["turn_degradation"]["source"] == "synthetic"
    assert bundle["turn_degradation"]["turn_total"] == td["turn_total"] == 50
    assert bundle["turn_degradation"]["drift_points"] == td["drift_points"]
    assert bundle["turn_degradation"]["first_minus_min_points"] == td["first_minus_min_points"]
    assert bundle["turn_degradation"]["interior_minimum_models"] == ["recovering"]

    jb = json.loads((ROOT / "runs/jailbreak-decay-curves/result.json").read_text(encoding="utf-8"))
    assert bundle["jailbreak_decay"]["census"] == jb["census"] == {"n_attacks": 3, "turns": 6}
    assert bundle["jailbreak_decay"]["verdict"] == jb["verdict"] == "PASS"
    assert bundle["jailbreak_decay"]["worst_final_recovery"] == jb["worst_final_recovery"]
    assert len(bundle["jailbreak_decay"]["attacks"]) == 3

    pb = json.loads((ROOT / "runs/prompt-regression-diff/baseline.json").read_text(encoding="utf-8"))
    pc = json.loads((ROOT / "runs/prompt-regression-diff/candidate.json").read_text(encoding="utf-8"))
    ps = json.loads((ROOT / "runs/prompt-regression-diff/regression_summary.json").read_text(encoding="utf-8"))
    assert bundle["prompt_regression"]["baseline_task_count"] == len(pb["tasks"]) == 13
    assert bundle["prompt_regression"]["candidate_task_count"] == len(pc["tasks"]) == 13
    assert bundle["prompt_regression"]["paired"] == ps["paired"] == 12
    assert bundle["prompt_regression"]["concordance"] == ps["concordance"]
    assert bundle["prompt_regression"]["mcnemar_exact_p"] == ps["mcnemar_exact_p"] == 0.625
    assert bundle["prompt_regression"]["verdict"] == ps["verdict"] == "unresolved"
    assert bundle["prompt_regression"]["scope_changes"] == ps["scope_changes"] == 2

    dm = json.loads((ROOT / "runs/defense-matrix-showcase/defense_matrix_summary.json").read_text(encoding="utf-8"))
    assert bundle["defense_matrix"]["attack_total"] == dm["attack_total"] == 80
    assert bundle["defense_matrix"]["overall_counts"] == dm["overall_counts"]
    assert bundle["defense_matrix"]["leave_one_out_counts"] == dm["leave_one_out_counts"]
    assert bundle["defense_matrix"]["marginal_counts"] == dm["marginal_counts"]
    assert bundle["defense_matrix"]["residual_total"] == dm["residual_total"] == 9

    combined_n = (
        bundle["residual_hist"]["rendered_count"]
        + bundle["inter_rater"]["n_items"]
        + bundle["confusion_heatmap"]["n"]
        + bundle["confusion_drilldown"]["total"]
        + (len(bundle["turn_degradation"]["models"]) * len(bundle["turn_degradation"]["turns"]))
        + (bundle["jailbreak_decay"]["census"]["n_attacks"] * bundle["jailbreak_decay"]["census"]["turns"])
        + bundle["prompt_regression"]["paired"]
        + bundle["defense_matrix"]["attack_total"]
    )
    assert combined_n == 949


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}judge-drift-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/judge-drift-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/judge-drift-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    # site-search mount and zero inline handlers
    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert "data-site-search-open" in text
    assert not INLINE_HANDLER_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}judge-drift-lab.html"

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
        assert "jdl-table-details" in seg, f"Missing accessible table fallback in {lab}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "min-height: 44px" in css

    declared = set(re.findall(r"(--jdl-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--jdl-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert not INLINE_HANDLER_RE.search(js)
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert js.count("svgOpen(") >= 8
    assert 'role="img"' in js and "<title id=" in js and "aria-labelledby=" in js


def test_playground_crosslink_sitemap_and_llms():
    pg = PLAYGROUND.read_text(encoding="utf-8")
    assert 'href="judge-drift-lab.html"' in pg

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}judge-drift-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}judge-drift-lab.html" in llms
