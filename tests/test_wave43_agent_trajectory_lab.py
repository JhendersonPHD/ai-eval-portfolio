"""Wave 43 (PF-19) verification tests for Agent Trajectory, Tool-Call Funnel &
Focus-Trap Lab (`site/agent-trajectory-lab.html`).

Offline, stdlib-only checks covering:
- Data bundle verbatim parity with all 12 committed runs/ synthetic artifacts (N = 81 primary items)
- Honest synthetic provenance disclosure across all 12 sources and all 4 labs
- Zero local home-dir paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- Interactive max-step cap slider, filters, toggles, <details> table twins, CSV/JSON Blob export
- Copyable CLI reproducers pointing to real tools/*.py and scripts/*.py files
- site-search.css / site-search-index.js / site-search.js mount & zero inline event handlers
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs
- CSS custom-property hygiene, prefers-reduced-motion, @media print (<=2-page brief), >=44px tap targets
- JS strict textContent-only XSS safety (zero innerHTML / outerHTML / insertAdjacentHTML / document.write)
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
HTML = SITE / "agent-trajectory-lab.html"
CSS = SITE / "agent-trajectory-lab.css"
JS = SITE / "agent-trajectory-lab.js"
DATA_JS = SITE / "agent-trajectory-lab-data.js"
OG_PNG = SITE / "media/social/og/agent-trajectory-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "traj-timeline",
    "funnel-drift",
    "focus-iframe",
    "edge-recovery",
)
RUN_PAIRS = (
    ("traj_step_budget", "runs/traj-step-budget/envelope.json"),
    ("agent_trajectory_timeline", "runs/agent-trajectory-timeline/results.json"),
    ("tool_call_funnel", "runs/tool-call-funnel/results.json"),
    ("tool_call_violation_drift", "runs/tool-call-violation-drift/envelope.json"),
    ("modal_dismissal_focus_trap", "runs/modal-dismissal-focus-trap/envelope.json"),
    ("keyboard_focus_order", "runs/keyboard-focus-order/envelope.json"),
    ("iframe_boundary_audit", "runs/iframe-boundary-audit/envelope.json"),
    ("scroll_visibility_budget", "runs/scroll-visibility-budget/envelope.json"),
    ("virtual_scroll_miss", "runs/virtual-scroll-miss/envelope.json"),
    ("transient_target_race", "runs/transient-target-race/envelope.json"),
    ("paste_normalization_drift", "runs/paste-normalization-drift/envelope.json"),
    ("recovery_action_taxonomy", "runs/recovery-action-taxonomy/envelope.json"),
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
    bundle = _load_js_object(DATA_JS, "window.AGENT_TRAJECTORY_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/agent-trajectory-lab-data/v1"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 12
    assert len(bundle["sources"]) == 12
    assert bundle["n_primary_total"] == sum(s["n_primary"] for s in bundle["sources"]) == 81
    assert all(s["provenance"] == "synthetic" for s in bundle["sources"])

    for key, rel_path in RUN_PAIRS:
        src = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        assert bundle[key] == src, f"Mismatch for {key} vs {rel_path}"

    # Key invariants across the 12 datasets
    assert bundle["traj_step_budget"]["census"]["runs"] == 8
    assert bundle["traj_step_budget"]["census"]["steps_total"] == 51
    assert bundle["traj_step_budget"]["census"]["exhausted"] == 3
    assert bundle["agent_trajectory_timeline"]["total_duration_ms"] == 2880
    assert bundle["tool_call_funnel"]["head"] == 1000
    assert bundle["tool_call_funnel"]["tail"] == 119
    assert bundle["tool_call_violation_drift"]["overall"]["violations"] == 9
    assert bundle["tool_call_violation_drift"]["worst_family"] == "beacon"
    assert bundle["modal_dismissal_focus_trap"]["overall"]["trap_rate"] == 0.333
    assert bundle["keyboard_focus_order"]["overall"]["skips"] == 3
    assert bundle["iframe_boundary_audit"]["overall"]["missed_rate"] == 0.417
    assert bundle["scroll_visibility_budget"]["per_size"]["mobile"]["mean_overshoot_px"] == 125.0
    assert bundle["virtual_scroll_miss"]["overall"]["unconverged"] == 1
    assert bundle["transient_target_race"]["overall"]["hard_losses"] == 2
    assert bundle["paste_normalization_drift"]["overall"]["clean"] == 8
    assert bundle["recovery_action_taxonomy"]["worst_kind"] == "retry"

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data, "Local home directory leaked into data bundle"
    assert "/home/" not in raw_data, "/home/ prefix leaked into data bundle"
    assert not RFC1918_RE.search(raw_data), "Raw RFC1918 IP found in data bundle"


def test_html_head_og_favicons_search_mount_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}agent-trajectory-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/agent-trajectory-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/agent-trajectory-lab.png">' in text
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
    assert ld["url"] == f"{BASE}agent-trajectory-lab.html"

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
    assert 'id="tsb-cap"' in text and 'id="tsb-reset"' in text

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
        assert "atl-table-details" in seg, f"Missing accessible table fallback in {lab}"

    for tool_rel in re.findall(r"python3\s+((?:tools|scripts)/[A-Za-z0-9_]+\.py)", text):
        assert (ROOT / tool_rel).exists(), f"CLI snippet references missing script: {tool_rel}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "@page" in css
    assert "min-height: 44px" in css
    assert ".atl-foot a" in css

    declared = set(re.findall(r"(--atl-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--atl-[a-z0-9-]+)\)", css))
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


def test_cross_site_registration():
    playground = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="agent-trajectory-lab.html"' in playground

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}agent-trajectory-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}agent-trajectory-lab.html" in llms
