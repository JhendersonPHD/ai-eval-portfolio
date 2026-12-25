"""Wave 53 (PF-24) verification tests for CLI Flag-Parity, Mobile-390 Playwright
Telemetry, Runtime-Accuracy Frontier & VTT Chapter Lab
(`site/cli-mobile-telemetry-lab.html`).

Offline, stdlib-only checks covering:
- Data bundle verbatim parity with all 8 committed runs/ artifacts (6 site-audit + 2 synthetic,
  with only the local absolute path prefix stripped from leaderboard_badge_strip.input)
- Scatter points cross-verified against runs/runtime-accuracy-scatter/chart.svg
- Zero local home-dir paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Accessible <details> table twins, CSV/JSON Blob export, copyable local repro commands
- site-search.css / site-search-index.js / site-search.js mount & zero inline handlers/styles
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs
- CSS custom-property hygiene (zero unused --cmt-* tokens), prefers-reduced-motion, @media print, >=44px taps
- JS strict textContent-only XSS safety (zero DOM markup-injection APIs or inline style writes)
- Minimal additive registration in playground.html, sitemap.xml, llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "cli-mobile-telemetry-lab.html"
CSS = SITE / "cli-mobile-telemetry-lab.css"
JS = SITE / "cli-mobile-telemetry-lab.js"
DATA_JS = SITE / "cli-mobile-telemetry-lab-data.js"
OG_PNG = SITE / "media/social/og/cli-mobile-telemetry-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "cli-parity",
    "mobile-390",
    "frontier-badges",
    "vtt-chapters",
)
RUN_PAIRS = (
    ("cli_flag_parity_spec", "runs/cli-flag-parity/spec_live.json", "site-audit"),
    ("cli_flag_parity_report", "runs/cli-flag-parity/report.json", "site-audit"),
    ("mobile_390_pw_w242", "runs/mobile-390-playwright-w242/results.json", "site-audit"),
    ("mobile_390_pw_baseline", "runs/mobile-390-playwright/results.json", "site-audit"),
    ("mobile_390_audit", "runs/mobile-390-audit/results.json", "site-audit"),
    ("runtime_accuracy_scatter", "runs/runtime-accuracy-scatter/results.json", "synthetic"),
    ("vtt_chapters", "runs/vtt-chapters/intro-chapters.json", "site-audit"),
    ("leaderboard_badge_strip", "runs/leaderboard-badge-strip/results.json", "synthetic"),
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


def test_data_bundle_matches_eight_committed_runs_and_sanitizes_paths():
    bundle = _load_js_object(DATA_JS, "window.CLI_MOBILE_TELEMETRY_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/cli-mobile-telemetry-lab-data/v1"
    assert bundle["wave"] == "W53-2"
    assert bundle["id"] == "PF-24"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 8
    assert bundle["n_site_audit"] == 6
    assert bundle["n_synthetic"] == 2
    assert len(bundle["sources"]) == 8
    assert bundle["n_primary_total"] == sum(s["n_primary"] for s in bundle["sources"]) == 2035

    prefix = "/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/"
    src_by_key = {s["key"]: s for s in bundle["sources"]}
    for key, rel_path, expected_prov in RUN_PAIRS:
        src = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        if key == "leaderboard_badge_strip" and isinstance(src.get("input"), str):
            src["input"] = src["input"].removeprefix(prefix)
        assert bundle[key] == src, f"Mismatch for {key} vs {rel_path}"
        assert src_by_key[key]["provenance"] == expected_prov

    # Verify scatter_points match chart.svg and results.json frontier/dominated sets
    pts = bundle["scatter_points"]
    assert len(pts) == 6
    frontier = [p["model"] for p in pts if p["frontier"]]
    dominated = [p["model"] for p in pts if not p["frontier"]]
    assert set(frontier) == set(bundle["runtime_accuracy_scatter"]["frontier"])
    assert set(dominated) == set(bundle["runtime_accuracy_scatter"]["dominated"])

    chart_svg = (ROOT / "runs/runtime-accuracy-scatter/chart.svg").read_text(encoding="utf-8")
    for p in pts:
        expected_title = f"{p['model']}: {p['latency_ms']} ms, {p['pass_rate_pct']}% pass"
        assert expected_title in chart_svg

    # Key numerical invariants
    assert bundle["cli_flag_parity_report"]["live_run"]["help_flags"] == 5
    assert bundle["cli_flag_parity_report"]["live_run"]["readme_flags"] == 11
    assert sum(bundle["cli_flag_parity_report"]["live_run"]["counts_by_kind"].values()) == 15
    assert bundle["mobile_390_pw_baseline"]["summary"]["tap_targets_checked"] == 967
    assert bundle["mobile_390_pw_baseline"]["summary"]["tap_targets_passed"] == 967
    assert bundle["mobile_390_pw_w242"]["summary"]["tap_targets_checked"] == 665
    assert bundle["mobile_390_pw_w242"]["summary"]["tap_targets_passed"] == 665
    assert bundle["mobile_390_audit"]["summary"]["tap_targets_checked"] == 355
    assert bundle["mobile_390_audit"]["summary"]["tap_targets_passed"] == 355
    assert bundle["vtt_chapters"]["cue_count"] == 5
    assert bundle["vtt_chapters"]["clean"] is True
    assert len(bundle["leaderboard_badge_strip"]["badges"]) == 6
    assert bundle["leaderboard_badge_strip"]["findings"] == ["unranked_badge"]

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data
    assert "/home/" not in raw_data
    assert not RFC1918_RE.search(raw_data)


def test_html_head_og_favicons_search_jsonld_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}cli-mobile-telemetry-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/cli-mobile-telemetry-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/cli-mobile-telemetry-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert 'src="cli-mobile-telemetry-lab-data.js"' in text
    assert 'src="cli-mobile-telemetry-lab.js"' in text
    assert "data-site-search-open" in text
    assert text.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}cli-mobile-telemetry-lab.html"
    assert ld["offers"]["price"] == "0"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"RFC1918 IP in {path.name}"


def test_four_aria_tabs_tables_exports_and_repro_blocks():
    text = HTML.read_text(encoding="utf-8")
    assert 'role="tablist"' in text
    assert len(re.findall(r'role="tab"', text)) == 4
    assert len(re.findall(r'role="tabpanel"', text)) == 4
    for lab_id in LAB_IDS:
        assert f'id="tab-{lab_id}"' in text
        assert f'aria-controls="panel-{lab_id}"' in text
        assert f'id="panel-{lab_id}"' in text
        assert f'aria-labelledby="tab-{lab_id}"' in text
        assert f'data-export="csv" data-lab="{lab_id}"' in text
        assert f'data-export="json" data-lab="{lab_id}"' in text

    assert text.count("<details ") >= 4
    assert text.count("data-copy-target=") >= 4
    assert "runs/cli-flag-parity/spec_live.json" in text
    assert "runs/mobile-390-playwright-w242/results.json" in text
    assert "runs/mobile-390-playwright/results.json" in text
    assert "runs/mobile-390-audit/results.json" in text
    assert "runs/runtime-accuracy-scatter/results.json" in text
    assert "runs/vtt-chapters/intro-chapters.json" in text
    assert "runs/leaderboard-badge-strip/results.json" in text


def test_css_custom_prop_hygiene_print_motion_and_js_xss_safety():
    css = CSS.read_text(encoding="utf-8")
    declared = set(re.findall(r"(--cmt-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--cmt-[a-z0-9-]+)\)", css))
    assert declared, "Expected --cmt-* custom properties"
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css
    for url in re.findall(r"https?://[^\"'\s)]+", css):
        raise AssertionError(f"External URL in CSS: {url}")

    js = JS.read_text(encoding="utf-8")
    assert "innerHTML" not in js
    assert "outerHTML" not in js
    assert "insertAdjacentHTML" not in js
    assert "document.write" not in js
    assert ".style." not in js
    assert 'setAttribute("style"' not in js
    assert "textContent" in js
    assert "new Blob(" in js
    assert "URL.createObjectURL" in js
    for url in re.findall(r"https?://[^\"'\s]+", js):
        assert url == "http://www.w3.org/2000/svg", f"Unexpected URL in JS: {url}"


def test_additive_registration_in_playground_sitemap_and_llms():
    pg = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="cli-mobile-telemetry-lab.html"' in pg
    assert "PF-24" in pg

    tree = ET.parse(SITEMAP)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {n.text for n in tree.findall(".//s:loc", ns)}
    assert f"{BASE}cli-mobile-telemetry-lab.html" in locs

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}cli-mobile-telemetry-lab.html" in llms
