"""Wave 81 (PF-38) verification tests for AI-Eval Portfolio SVG ARIA-Label
Hygiene (W161), Unused CSS-Var (W306), Heading-Outline/Color-Contrast &
Print-Media Parity Studio (`site/svg-css-print-a11y-lab.html`) plus Unified
Cmd/Ctrl+K Search Sync (`91 -> 94`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 4 read-only reports/*.json snapshots
  (4 synthetic fixtures; 14 findings, 5 advisories, 7,902 bytes)
- Exact line-count and byte-size parity for all 11 read-only stdlib CLI auditors
  (8 in ../scripts/ + 3 in scripts/; 5,952 lines, 255,698 bytes)
- Explicit census provenance note documenting site/page.html fragment inclusion
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG views (tablist/tab/tabpanel, 2 SVG slots each = 8 total)
- Accessible <details> table twins (<caption> + scope="col"), formula-safe CSV/JSON export
- Zero inline event handlers or inline style= attributes
- Favicon parity (with sizes="any" on SVG), canonical URL, 1200x630 PNG OG card (<256 KiB),
  OG/Twitter meta, WebApplication JSON-LD (named free Offer), zero external CDNs, all scripts deferred
- CSS custom-property hygiene (zero unused --scp-* tokens),
  input[type="range"] min-height: 44px, prefers-reduced-motion, @media print (<=2p)
- Strict textContent/createElement-only DOM safety across HTML, CSS, JS, and data JS
- Minimal additive registrations in site-search-index.js (>=94, append-only),
  print-checklist.html,
  index.html, audit.html, playground.html, sitemap.xml, and llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
L3_SCRIPTS = ROOT.parent / "scripts"
REPO_SCRIPTS = ROOT / "scripts"
SITE = ROOT / "site"

HTML = SITE / "svg-css-print-a11y-lab.html"
CSS = SITE / "svg-css-print-a11y-lab.css"
JS = SITE / "svg-css-print-a11y-lab.js"
DATA_JS = SITE / "svg-css-print-a11y-lab-data.js"
OG_PNG = SITE / "media/social/og/svg-css-print-a11y-lab.png"
SEARCH_INDEX_JS = SITE / "site-search-index.js"
PRINT_CHECKLIST_HTML = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "svg-aria",
    "css-contrast",
    "outline-a11y",
    "print-rollup",
)
SOURCE_KEYS = (
    ("color_contrast_audit", "reports/color-contrast-audit.json"),
    ("heading_outline_audit", "reports/heading-outline-audit.json"),
    ("print_media_rules_audit", "reports/print-media-rules-audit.json"),
    ("dialog_focus_trap_clean", "reports/dialog-focus-trap-clean.json"),
)
SCRIPT_PATHS = {
    "svg_aria_label_hygiene_cli.py": L3_SCRIPTS / "svg_aria_label_hygiene_cli.py",
    "css_unused_var_audit_cli.py": L3_SCRIPTS / "css_unused_var_audit_cli.py",
    "html_iframe_sandbox_audit_cli.py": L3_SCRIPTS / "html_iframe_sandbox_audit_cli.py",
    "html_landmark_role_cli.py": L3_SCRIPTS / "html_landmark_role_cli.py",
    "html_landmark_count_cli.py": L3_SCRIPTS / "html_landmark_count_cli.py",
    "html_favicon_link_audit_cli.py": L3_SCRIPTS / "html_favicon_link_audit_cli.py",
    "portfolio_css_fontstack_cli.py": L3_SCRIPTS / "portfolio_css_fontstack_cli.py",
    "portfolio_dup_desc_cli.py": L3_SCRIPTS / "portfolio_dup_desc_cli.py",
    "check_color_token_contrast.py": REPO_SCRIPTS / "check_color_token_contrast.py",
    "check_svg_viewbox_budget.py": REPO_SCRIPTS / "check_svg_viewbox_budget.py",
    "check_site_audit_rollup.py": REPO_SCRIPTS / "check_site_audit_rollup.py",
}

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


def _sanitize(obj):
    root_str = str(ROOT)
    prefix = root_str + "/"
    home_str = str(Path.home())
    if isinstance(obj, str):
        s = obj
        if s == root_str:
            return "."
        if s.startswith(prefix):
            s = s[len(prefix):]
        s = s.replace(prefix, "").replace(root_str, ".")
        s = re.sub(r"/dev/shm/pytest-of-[^/]+/pytest-\d+/[^/]+/[^/]+/", "<synthetic-fixture>/", s)
        s = s.replace(home_str, "~")
        s = MAILTO_RE.sub("mailto:<redacted>", s)
        s = RFC1918_RE.sub("<redacted-ip>", s)
        s = CGNAT_RE.sub("<redacted-cgnat>", s)
        return s
    if isinstance(obj, list):
        return [_sanitize(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    return obj


def test_data_bundle_matches_4_reports_and_11_scripts():
    data = _load_js_object(DATA_JS, "window.SVG_CSS_PRINT_A11Y_DATA = ")
    assert data["schema"] == "l3-portfolio/svg-css-print-a11y-lab-data/v1"
    assert data["wave"] == "W81-2"
    assert data["feature_id"] == "PF-38"
    assert data["pii_paths"] == 0
    assert data["n_datasets"] == 4
    assert data["n_site_audit"] == 0
    assert data["n_synthetic_fixture"] == 4
    assert data["findings_total"] == 14
    assert data["advisories_total"] == 5
    assert data["sources_total_bytes"] == 7902
    assert data["n_parity_scripts"] == 11
    # W331 grew scripts/check_color_token_contrast.py (translucent-backdrop
    # soundness fix); the totals follow the per-script loop below, which is
    # the real check.
    assert data["parity_scripts_lines_total"] == 5966
    assert data["parity_scripts_bytes_total"] == 256621
    assert data["census_note"]["includes_untracked_fragment"] == "site/page.html"

    for key, rel in SOURCE_KEYS:
        disk = _sanitize(json.loads((ROOT / rel).read_text(encoding="utf-8")))
        assert data[key] == disk, f"Mismatch for {rel}"

    by_name = {s["name"]: s for s in data["parity_scripts"]}
    assert set(by_name.keys()) == set(SCRIPT_PATHS.keys())
    for name, p in SCRIPT_PATHS.items():
        raw = p.read_bytes()
        assert by_name[name]["bytes"] == len(raw)
        assert by_name[name]["lines"] == len(raw.decode("utf-8").splitlines())

    snaps = data["live_cli_snapshots"]
    assert snaps["svg_aria_w161"]["verdict"] == "CLEAN"
    assert snaps["svg_aria_w161"]["census"]["svg_live"] == 200
    assert snaps["svg_aria_w161"]["census"]["svg_live_unnamed"] == 0
    assert snaps["css_unused_var_w306"]["counts"]["dead"] == 7
    assert snaps["iframe_sandbox"]["iframes_total"] == 0
    assert snaps["landmark_role"]["gate_errors"] == 1
    assert snaps["favicon_link"]["counts"]["errors"] == 0
    assert snaps["site_audit_rollup"]["combined"]["failed"] == 42


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.SVG_CSS_PRINT_A11Y_DATA =", 1)[0].strip().splitlines()
    assert head and all(line.startswith("//") for line in head), "Use // comments in -data.js header"
    assert not any("/*" in line or "*/" in line for line in head)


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

    # Verify 2 SVG slots per panel = 8 total
    svg_slots = re.findall(r'class="scp-svg-slot"', html)
    assert len(svg_slots) == 8, f"Expected 8 SVG slots, found {len(svg_slots)}"

    # Verify all external scripts are deferred
    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag, f"Script missing defer: {tag}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 6
    for t in tables:
        assert "<caption>" in t, "Table missing <caption>"
        assert 'scope="col"' in t, 'Table missing scope="col"'

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert 'type="image/svg+xml" sizes="any"' in html
    assert f'<link rel="canonical" href="{BASE}svg-css-print-a11y-lab.html">' in html
    assert f'property="og:image" content="{BASE}media/social/og/svg-css-print-a11y-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/svg-css-print-a11y-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert 'src="site-search.js"' in html
    assert 'src="site-search-index.js"' in html
    assert len(re.findall(r'type="range"', html)) == 3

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
    decl = set(re.findall(r"(--scp-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--scp-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, 'Missing input[type="range"] CSS rule'
    assert "min-height: 44px;" in m.group(1), "Range slider missing min-height: 44px;"
    assert "min-height: 24px" not in css and "min-height: 28px" not in css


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


def test_search_sync_94_and_minimal_site_registrations():
    idx = _load_js_object(SEARCH_INDEX_JS, "window.SITE_SEARCH_INDEX = ")
    # The index is APPEND-ONLY: every lane that ships a page adds entries, so
    # pinning an exact count guarantees a red suite for unrelated work — it sat
    # broken at ==94 while the live index was 119. The durable contract is that
    # the declared count matches the entries actually present, no page is
    # registered twice, and the count never drops below what W81 added.
    assert idx["count"] >= 94, "search index shrank below the W81 baseline"
    assert idx["count"] == len(idx["entries"]), (
        f"declared count {idx['count']} != {len(idx['entries'])} entries"
    )
    _all_hrefs = [e["href"] for e in idx["entries"]]
    _dupes = sorted({h for h in _all_hrefs if _all_hrefs.count(h) > 1})
    assert not _dupes, f"duplicate search registrations: {_dupes}"
    hrefs = {e["href"] for e in idx["entries"]}
    for lab in (
        "crawl-canonical-jsonld-lab.html",
        "og-cue-sheet-js-budget-lab.html",
        "svg-css-print-a11y-lab.html",
    ):
        assert lab in hrefs, f"Missing {lab} in site-search-index.js"

    pc_text = PRINT_CHECKLIST_HTML.read_text(encoding="utf-8")
    for code in ("PF-36", "PF-37", "PF-38"):
        assert code in pc_text

    idx_html = INDEX_HTML.read_text(encoding="utf-8")
    assert "svg-css-print-a11y-lab.html" in idx_html
    assert 'data-owner-url=""' in idx_html

    audit_html = AUDIT_HTML.read_text(encoding="utf-8")
    for lab in (
        "crawl-canonical-jsonld-lab.html",
        "og-cue-sheet-js-budget-lab.html",
        "svg-css-print-a11y-lab.html",
    ):
        assert lab in audit_html

    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "svg-css-print-a11y-lab.html" in pg_text
    assert "PF-38" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}svg-css-print-a11y-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}svg-css-print-a11y-lab.html" in llms_text
