"""Wave 19 (PF-7) verification tests for AI-Eval Portfolio Benchmark Playgrounds.

Offline, stdlib-only checks covering:
- Data bundle parity with committed runs/ & tools/ synthetic fixtures
- 4 accessible tabbed inline-SVG labs (tablist/tab/tabpanel + keyboard nav)
- Honest sample-size N + SYNTHETIC provenance badges on every tab
- Accessible table fallback + CSV/JSON Blob export + copyable CLI reproducer on every tab
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta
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
HTML = SITE / "benchmark-playgrounds.html"
CSS = SITE / "benchmark-playgrounds.css"
JS = SITE / "benchmark-playgrounds.js"
DATA_JS = SITE / "benchmark-playgrounds-data.js"
OG_PNG = SITE / "media/social/og/benchmark-playgrounds.png"
PLAYGROUND = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = ("pass-at-k", "pareto", "calibration", "rag-failure")
RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)


def _png_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR", f"Not PNG: {path}"
    return struct.unpack(">II", b[16:24])


def _load_bundle() -> dict:
    raw = DATA_JS.read_text(encoding="utf-8")
    marker = "window.BENCHMARK_PLAYGROUNDS_DATA = "
    idx = raw.index(marker) + len(marker)
    payload = raw[idx:].strip()
    if payload.endswith(";"):
        payload = payload[:-1]
    return json.loads(payload)


def test_data_bundle_matches_committed_fixtures():
    bundle = _load_bundle()
    assert bundle["schema"] == "l3-portfolio/benchmark-playgrounds-data/v1"

    pk_src = json.loads((ROOT / "runs/pass-at-k-curve/pass_at_k_curve.json").read_text(encoding="utf-8"))
    assert bundle["pass_at_k"]["provenance"] == "synthetic"
    assert bundle["pass_at_k"]["summary"] == pk_src["summary"]
    assert len(bundle["pass_at_k"]["problems"]) == 3
    assert bundle["pass_at_k"]["summary"]["total_trials"] == 12

    pa_src = json.loads((ROOT / "runs/agent-eval-pareto-frontier/result.json").read_text(encoding="utf-8"))
    assert bundle["pareto"]["provenance"] == "synthetic"
    assert bundle["pareto"]["census"] == {"n_configs": 8, "n_dominated": 2, "n_frontier": 6}
    assert bundle["pareto"]["configs"] == pa_src["configs"]
    frontier_ids = {f["id"] for f in bundle["pareto"]["frontier"]}
    assert {"agent-pro", "agent-twin"}.issubset(frontier_ids)

    cal = bundle["calibration"]
    assert cal["provenance"] == "synthetic"
    assert cal["n_items"] == 240
    assert sum(lv["n"] for lv in cal["levels"]) == 240
    assert sum(lv["correct"] for lv in cal["levels"]) == 120
    giou = next(s for s in cal["systems"] if s["id"] == "grounding_iou")
    assert giou["n"] == 48
    assert sum(b["n"] for b in giou["bins"]) == 48
    assert sum(b["correct"] for b in giou["bins"]) == 36

    ft_src = json.loads((ROOT / "runs/failure-taxonomy-treemap/failure_taxonomy_treemap.json").read_text(encoding="utf-8"))
    rf = bundle["rag_failure"]
    assert rf["provenance"] == "synthetic"
    assert rf["rag"]["n_configs"] == 12
    assert len(rf["rag"]["configs"]) == 12
    assert rf["failures"]["total"] == int(ft_src["summary"]["total"]) == 88
    assert len(rf["failures"]["categories"]) == 6


def test_html_head_og_favicons_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}benchmark-playgrounds.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/benchmark-playgrounds.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/benchmark-playgrounds.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}benchmark-playgrounds.html"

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

    # Slice each panel and check provenance, N badge, CLI repro, and table twin
    for idx, lab in enumerate(LAB_IDS):
        start = text.index(f'id="panel-{lab}"')
        end = text.index(f'id="panel-{LAB_IDS[idx + 1]}"') if idx + 1 < len(LAB_IDS) else text.index("</main>")
        seg = text[start:end]
        assert "SYNTHETIC" in seg, f"Missing SYNTHETIC provenance badge in {lab}"
        assert "N =" in seg, f"Missing sample-size N in {lab}"
        assert "Reproduce locally" in seg, f"Missing CLI repro block in {lab}"
        assert "bp-table-details" in seg, f"Missing accessible table fallback in {lab}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "min-height: 44px" in css

    declared = set(re.findall(r"(--bp-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--bp-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected URLs in JS: {js_urls}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert js.count("'<svg xmlns=\"http://www.w3.org/2000/svg\"") == 6
    assert js.count("<title id=") == 6


def test_playground_crosslink_sitemap_and_llms():
    pg = PLAYGROUND.read_text(encoding="utf-8")
    assert 'href="benchmark-playgrounds.html"' in pg

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}benchmark-playgrounds.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}benchmark-playgrounds.html" in llms
