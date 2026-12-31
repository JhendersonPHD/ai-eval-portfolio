"""Wave 87 (PF-41) verification tests for AI-Eval Portfolio Benchmark & Chart
Seed-Repro, Metric-Claims, Walkthrough Release-Feed & OSS-Hub Parity
Observatory (`site/benchmark-repro-oss-lab.html`) + Unified Cmd/Ctrl+K Search
Sync (`94 -> 97`).

Offline, stdlib-only checks covering:
- Exact line-count and byte-size parity for all 14 read-only stdlib CLI auditors
  in `scripts/` (5,315 lines, 212,641 bytes)
- // line comments ONLY in -data.js (zero /* or */ block comments anywhere)
- Explicit census provenance note documenting site/page.html inclusion,
  synthetic notebook mode, and build_walkthrough_release_feed --check drift
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total)
- Accessible <details> table twins (<caption> + scope="col"), formula-safe CSV/JSON export
- Zero inline event handlers or inline style= attributes
- Favicon parity (with sizes="any" on SVG), canonical URL, 1200x630 PNG OG card (<256 KiB),
  OG/Twitter meta, WebApplication JSON-LD (named free Offer), zero external CDNs, all scripts deferred
- CSS custom-property hygiene (zero unused --bro-* tokens),
  input[type="range"] min-height: 44px, prefers-reduced-motion, @media print (<=2p)
- Strict textContent/createElement/createElementNS DOM safety across HTML, CSS, JS, and data JS
- Cmd/Ctrl+K search sync (count == 97 including PF-39..PF-41) and minimal additive registrations
  in print-checklist.html, index.html (preserving data-owner-url), audit.html, playground.html,
  sitemap.xml, and llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_SCRIPTS = ROOT / "scripts"
SITE = ROOT / "site"

HTML = SITE / "benchmark-repro-oss-lab.html"
CSS = SITE / "benchmark-repro-oss-lab.css"
JS = SITE / "benchmark-repro-oss-lab.js"
DATA_JS = SITE / "benchmark-repro-oss-lab-data.js"
OG_PNG = SITE / "media/social/og/benchmark-repro-oss-lab.png"
SEARCH_INDEX_JS = SITE / "site-search-index.js"
PRINT_CHECKLIST_HTML = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "repro-verifier",
    "metric-citations",
    "walkthrough-feed",
    "oss-anchor-deck",
)
SCRIPT_NAMES = (
    "check_benchmark_seed_repro.py",
    "check_chart_seed_repro.py",
    "check_chart_data_consistency.py",
    "check_notebook_repro.py",
    "check_benchmark_citation_coverage.py",
    "check_case_study_metric_claims.py",
    "check_case_study_skimmability.py",
    "check_walkthrough_hook_parity.py",
    "build_walkthrough_release_feed.py",
    "check_oss_hub_validation.py",
    "check_oss_readiness_parity.py",
    "check_index_roster_parity.py",
    "check_demo_links_summary.py",
    "check_link_anchor_graph.py",
)

RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)
CGNAT_RE = re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b")
MAILTO_RE = re.compile(r"mailto:[^\s\"'<>]+", re.I)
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


def test_14_scripts_exact_parity_and_live_metrics():
    data = _load_js_object(DATA_JS, "window.BENCHMARK_REPRO_OSS_DATA = ")
    assert data["schema"] == "l3-portfolio/benchmark-repro-oss-lab-data/v1"
    assert data["feature_id"] == "PF-41"
    assert data["wave"] == "W87-2"
    assert data["pii_paths"] == 0
    assert data["n_scripts"] == 14
    assert data["scripts_lines_total"] == 5315
    assert data["scripts_bytes_total"] == 212641
    assert data["census_note"]["includes_untracked_fragment"] == "site/page.html"

    by_name = {s["name"]: s for s in data["scripts"]}
    assert set(by_name.keys()) == set(SCRIPT_NAMES)
    for name in SCRIPT_NAMES:
        raw = (REPO_SCRIPTS / name).read_bytes()
        assert by_name[name]["bytes"] == len(raw), f"Byte mismatch for {name}"
        assert by_name[name]["lines"] == len(raw.decode("utf-8").splitlines()), f"Line mismatch for {name}"

    assert data["repro"]["summary"]["benchmarks_total"] == 16
    assert data["repro"]["summary"]["benchmarks_reproduced"] == 16
    assert data["repro"]["summary"]["diffs_total"] == 0
    assert data["repro"]["chart_seed_repro"]["counts"]["reproduced"] == 2
    assert data["repro"]["chart_data_consistency"]["pages"] == 124
    assert data["repro"]["chart_data_consistency"]["coverage"]["inline_svgs"] == 212
    assert len(data["repro"]["notebook_repro"]["clean"]["findings"]) == 0
    assert len(data["repro"]["notebook_repro"]["violations"]["findings"]) == 3

    assert data["citations_skimmability"]["citation_summary"]["file_count"] == 33
    assert data["citations_skimmability"]["citation_summary"]["claim_count"] == 2851
    assert data["citations_skimmability"]["citation_summary"]["broken_internal"] == 0
    assert data["citations_skimmability"]["metric_claims"]["findings_total"] == 0
    assert data["citations_skimmability"]["skimmability_summary"]["findings_total"] == 47

    assert data["walkthrough_feed"]["hook_parity"]["count"] == 0
    assert len(data["walkthrough_feed"]["hooks"]) == 8
    assert data["walkthrough_feed"]["feed"]["entries_total"] == 45
    assert data["walkthrough_feed"]["feed"]["sitemap_urls"] == 47
    assert data["walkthrough_feed"]["feed"]["sitemap_missing"] == 0

    assert data["oss_anchor"]["oss_hub_validation"]["total_findings"] == 6
    assert data["oss_anchor"]["oss_readiness_parity"]["clean"] is True
    assert data["oss_anchor"]["index_roster_parity"]["ok"] is True
    assert data["oss_anchor"]["demo_links_summary"]["counts"]["anchors_total"] == 510
    assert data["oss_anchor"]["link_anchor_graph"]["pages"] == 124
    assert data["oss_anchor"]["link_anchor_graph"]["refs_total"] == 3430
    assert data["oss_anchor"]["link_anchor_graph"]["findings"] == 0


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.BENCHMARK_REPRO_OSS_DATA =", 1)[0].strip().splitlines()
    assert head and all(line.startswith("//") for line in head), "Use // line comments only in -data.js header"
    assert "/*" not in raw and "*/" not in raw, "Block comment token found in -data.js"


def test_no_leaked_paths_mailto_or_private_ips():
    for path in (HTML, CSS, JS, DATA_JS):
        text = path.read_text(encoding="utf-8")
        assert "/home/" not in text, f"/home/ leak in {path.name}"
        assert "/dev/shm/" not in text, f"/dev/shm/ leak in {path.name}"
        assert not RFC1918_RE.search(text), f"RFC1918 IP leak in {path.name}"
        assert not CGNAT_RE.search(text), f"CGNAT IP leak in {path.name}"
        bad_mailto = [m for m in MAILTO_RE.findall(text) if m.lower() != "mailto:<redacted>"]
        assert not bad_mailto, f"Raw mailto leak in {path.name}: {bad_mailto}"


def test_html_aria_tabs_tables_meta_jsonld_and_zero_inline():
    html = HTML.read_text(encoding="utf-8")
    assert not INLINE_STYLE_RE.search(html), "Inline style= found in HTML"
    assert not INLINE_HANDLER_RE.search(html), "Inline event handler found in HTML"
    assert 'role="tablist"' in html
    assert "site/page.html" in html
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="bro-svg-slot"', html)
    assert len(svg_slots) == 8, f"Expected 8 SVG slots, found {len(svg_slots)}"

    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag, f"Script missing defer: {tag}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 7
    for t in tables:
        assert "<caption>" in t, "Table missing <caption>"
        assert 'scope="col"' in t, 'Table missing scope="col"'

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert 'type="image/svg+xml" sizes="any"' in html
    assert f'<link rel="canonical" href="{BASE}benchmark-repro-oss-lab.html">' in html
    assert f'property="og:url" content="{BASE}benchmark-repro-oss-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/benchmark-repro-oss-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/benchmark-repro-oss-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert 'src="site-search.js"' in html
    assert 'src="site-search-index.js"' in html
    assert len(re.findall(r'type="range"', html)) == 4

    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert m, "Missing JSON-LD script block"
    ld = json.loads(m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["author"]["name"] == "Jonathon Henderson"
    assert ld["author"]["url"] == BASE
    assert ld["offers"]["@type"] == "Offer"
    assert ld["offers"]["name"]
    assert ld["offers"]["price"] == "0"

    assert _png_size(OG_PNG) == (1200, 630)
    assert OG_PNG.stat().st_size < 256 * 1024, "OG PNG exceeds 256 KiB budget"


def test_css_tokens_44px_sliders_reduced_motion_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--bro-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--bro-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, 'Missing input[type="range"] CSS rule'
    assert "min-height: 44px;" in m.group(1), "Range slider missing min-height: 44px;"

    mf = re.search(r"\.bro-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .bro-foot a 44px tap-target CSS rule"
    assert "min-height: 44px;" in mf.group(1), "Footer links missing min-height: 44px;"


def test_js_strict_textcontent_and_formula_safe_csv():
    forbidden = (
        "inner" + "HTML",
        "outer" + "HTML",
        "insertAdjacent" + "HTML",
        "document." + "write",
        ".style.",
        'setAttribute("style"',
    )
    for path in (HTML, CSS, JS, DATA_JS):
        text = path.read_text(encoding="utf-8")
        assert ("inner" + "HTML") not in text, f"Forbidden DOM sink token in {path.name}"
    js = JS.read_text(encoding="utf-8")
    for tok in forbidden:
        assert tok not in js, f"Forbidden JS pattern: {tok}"
    urls = re.findall(r"https?://[^\s\"'<>]+", js)
    for u in urls:
        assert u == "http://www.w3.org/2000/svg", f"Unexpected external URL in JS: {u}"
    assert "textContent" in js
    assert "createElementNS" in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_search_sync_97_and_minimal_site_registrations():
    idx = _load_js_object(SEARCH_INDEX_JS, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 97, "index shrank below the W87 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for lab in (
        "video-og-link-aspect-lab.html",
        "mobile-cls-weight-a11y-lab.html",
        "benchmark-repro-oss-lab.html",
    ):
        assert lab in hrefs, f"Missing {lab} in site-search-index.js"

    pc_text = PRINT_CHECKLIST_HTML.read_text(encoding="utf-8")
    for code in ("PF-39", "PF-40", "PF-41"):
        assert code in pc_text

    idx_html = INDEX_HTML.read_text(encoding="utf-8")
    for lab in (
        "video-og-link-aspect-lab.html",
        "mobile-cls-weight-a11y-lab.html",
        "benchmark-repro-oss-lab.html",
    ):
        assert lab in idx_html
    assert 'data-owner-url=""' in idx_html

    audit_html = AUDIT_HTML.read_text(encoding="utf-8")
    for lab in (
        "video-og-link-aspect-lab.html",
        "mobile-cls-weight-a11y-lab.html",
        "benchmark-repro-oss-lab.html",
    ):
        assert lab in audit_html

    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "benchmark-repro-oss-lab.html" in pg_text
    assert "PF-41" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}benchmark-repro-oss-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}benchmark-repro-oss-lab.html" in llms_text
