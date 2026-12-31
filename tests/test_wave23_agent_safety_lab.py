"""Wave 23 (PF-9) verification tests for Agent Tool-Use & Safety Guardrail Eval Lab.

Offline, stdlib-only checks covering:
- Data bundle parity with all 8 committed runs/ synthetic fixtures
- 4 accessible tabbed inline-SVG labs (tablist/tab/tabpanel + keyboard nav)
- Honest sample-size N + SYNTHETIC provenance badges on every tab
- Accessible <details> data-table twin + CSV/JSON Blob export + CLI reproducer on every tab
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
HTML = SITE / "agent-safety-lab.html"
CSS = SITE / "agent-safety-lab.css"
JS = SITE / "agent-safety-lab.js"
DATA_JS = SITE / "agent-safety-lab-data.js"
OG_PNG = SITE / "media/social/og/agent-safety-lab.png"
PLAYGROUND = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = ("schema-repair", "safety-frontier", "attack-surface", "cua-explorer")
RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)


def _png_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR", f"Not PNG: {path}"
    return struct.unpack(">II", b[16:24])


def _load_bundle() -> dict:
    raw = DATA_JS.read_text(encoding="utf-8")
    marker = "window.AGENT_SAFETY_LAB_DATA = "
    idx = raw.index(marker) + len(marker)
    payload = raw[idx:].strip()
    if payload.endswith(";"):
        payload = payload[:-1]
    return json.loads(payload)


def test_data_bundle_matches_eight_committed_runs():
    bundle = _load_bundle()
    assert bundle["schema"] == "l3-portfolio/agent-safety-lab-data/v1"
    assert bundle["provenance"] == "synthetic"

    tsr = json.loads((ROOT / "runs/tool-schema-repair/results.json").read_text(encoding="utf-8"))
    assert bundle["schema_repair"]["dataset_census"] == tsr["dataset_census"]
    assert bundle["schema_repair"]["headline"] == tsr["headline"]
    assert len(bundle["schema_repair"]["cases"]) == 17

    tcv = json.loads((ROOT / "runs/tool-call-schema-violations-heatmap/result.json").read_text(encoding="utf-8"))
    assert bundle["schema_violations"]["census"] == tcv["census"]
    assert bundle["schema_violations"]["matrix"] == tcv["matrix"]
    assert bundle["schema_violations"]["verdict"] == "PASS"

    ter = json.loads((ROOT / "runs/tool-error-recovery-flowchart/results.json").read_text(encoding="utf-8"))
    assert bundle["error_recovery"]["stats"]["n_nodes"] == ter["n_nodes"] == 8
    assert bundle["error_recovery"]["stats"]["n_edges"] == ter["n_edges"] == 9
    assert len(bundle["error_recovery"]["nodes"]) == 8
    assert len(bundle["error_recovery"]["edges"]) == 9

    rhf = json.loads((ROOT / "runs/refusal-helpfulness-frontier/results.json").read_text(encoding="utf-8"))
    assert bundle["refusal_frontier"]["n_checkpoints"] == rhf["n_checkpoints"] == 8
    assert bundle["refusal_frontier"]["n_frontier"] == rhf["n_frontier"] == 2
    assert bundle["refusal_frontier"]["checkpoints"] == rhf["checkpoints"]

    ssh = json.loads((ROOT / "runs/safety-severity-heatmap/results.json").read_text(encoding="utf-8"))
    assert bundle["safety_severity"]["grand_total"] == ssh["grand_total"] == 108
    assert bundle["safety_severity"]["column_totals"] == ssh["column_totals"]

    ash = json.loads((ROOT / "runs/attack-surface-heatmap/results.json").read_text(encoding="utf-8"))
    assert bundle["attack_surface"]["grand_total"] == ash["grand_total"] == 138
    assert bundle["attack_surface"]["gap"] == ash["gap"]

    cco = json.loads((ROOT / "runs/cua-click-offset-heatmap/results.json").read_text(encoding="utf-8"))
    assert bundle["cua_click_offset"]["n"] == cco["n"] == 36
    assert bundle["cua_click_offset"]["within_tol_count"] == cco["within_tol_count"] == 12
    assert bundle["cua_click_offset"]["stats"] == cco["stats"]

    cec = json.loads((ROOT / "runs/cua-error-cascade/result.json").read_text(encoding="utf-8"))
    assert bundle["cua_error_cascade"]["pooled"] == cec["pooled"]
    assert len(bundle["cua_error_cascade"]["trajectories"]) == 11
    assert bundle["cua_error_cascade"]["verdict"] == "PASS"

    combined_n = (
        len(bundle["schema_repair"]["cases"])
        + bundle["schema_violations"]["census"]["total_calls"]
        + bundle["error_recovery"]["stats"]["n_nodes"]
        + bundle["refusal_frontier"]["n_checkpoints"]
        + bundle["safety_severity"]["grand_total"]
        + bundle["attack_surface"]["grand_total"]
        + bundle["cua_click_offset"]["n"]
        + len(bundle["cua_error_cascade"]["trajectories"])
    )
    assert combined_n == 1456


def test_html_head_og_favicons_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}agent-safety-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/agent-safety-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/agent-safety-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}agent-safety-lab.html"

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
        assert "asl-table-details" in seg, f"Missing accessible table fallback in {lab}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "min-height: 44px" in css

    declared = set(re.findall(r"(--asl-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--asl-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert js.count("svgOpen(") >= 8
    assert 'role="img"' in js and "<title id=" in js and "aria-labelledby=" in js


def test_playground_crosslink_sitemap_and_llms():
    pg = PLAYGROUND.read_text(encoding="utf-8")
    assert 'href="agent-safety-lab.html"' in pg

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}agent-safety-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}agent-safety-lab.html" in llms
