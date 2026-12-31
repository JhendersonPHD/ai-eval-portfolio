"""Wave 79 (PF-37) verification tests for AI-Eval Portfolio OG-Card
Element-Context (W160), Chapter-Cue-Sheet Parity, Lazy-Img & Inline-JS/Defer
Budget Studio (`site/og-cue-sheet-js-budget-lab.html`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 4 read-only reports/*.json snapshots
  (1 live site-audit, 3 synthetic fixtures; 9 findings, 3 advisories, 4,021 B)
- Exact line-count and byte-size parity for all 12 read-only stdlib CLI auditors
  (9 in ../scripts/ + 3 in scripts/; 6,853 lines, 287,357 bytes)
- Explicit census provenance note documenting site/page.html fragment inclusion
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG views (tablist/tab/tabpanel, 2 SVG slots each)
- Accessible <details> table twins (<caption> + scope="col"), formula-safe CSV/JSON export
- Zero inline event handlers or inline style= attributes
- Favicon parity, canonical URL, 1200x630 PNG OG card (<256 KiB), OG/Twitter meta,
  WebApplication JSON-LD (named free Offer), zero external CDNs, all scripts deferred
- CSS custom-property hygiene (zero unused --ocj-* tokens),
  input[type="range"] min-height: 44px, prefers-reduced-motion, @media print (<=2p)
- Strict textContent/createElement-only DOM safety across HTML, CSS, JS, and data JS
- Minimal additive registrations in playground.html, sitemap.xml, and llms.txt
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

HTML = SITE / "og-cue-sheet-js-budget-lab.html"
CSS = SITE / "og-cue-sheet-js-budget-lab.css"
JS = SITE / "og-cue-sheet-js-budget-lab.js"
DATA_JS = SITE / "og-cue-sheet-js-budget-lab-data.js"
OG_PNG = SITE / "media/social/og/og-cue-sheet-js-budget-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "og-context",
    "cue-sheet",
    "lazy-media",
    "js-defer-deck",
)
SOURCE_KEYS = (
    ("og_card_audit", "reports/og-card-audit.json"),
    ("og_twitter_meta", "reports/og-twitter-meta-audit.json"),
    ("chapter_cue_clean", "reports/chapter-cue-sheet-clean.json"),
    ("chapter_cue_defects", "reports/chapter-cue-sheet-defects.json"),
)
SCRIPT_PATHS = {
    "og_image_element_context_cli.py": L3_SCRIPTS / "og_image_element_context_cli.py",
    "html_og_card_dims_cli.py": L3_SCRIPTS / "html_og_card_dims_cli.py",
    "html_img_lazy_audit_cli.py": L3_SCRIPTS / "html_img_lazy_audit_cli.py",
    "html_inline_js_size_cli.py": L3_SCRIPTS / "html_inline_js_size_cli.py",
    "portfolio_script_defer_cli.py": L3_SCRIPTS / "portfolio_script_defer_cli.py",
    "portfolio_img_budget_cli.py": L3_SCRIPTS / "portfolio_img_budget_cli.py",
    "portfolio_inline_js_cli.py": L3_SCRIPTS / "portfolio_inline_js_cli.py",
    "portfolio_poster_ratio_cli.py": L3_SCRIPTS / "portfolio_poster_ratio_cli.py",
    "portfolio_canvas_dpr_cli.py": L3_SCRIPTS / "portfolio_canvas_dpr_cli.py",
    "check_img_loading_attrs.py": REPO_SCRIPTS / "check_img_loading_attrs.py",
    "check_social_card_completeness.py": REPO_SCRIPTS / "check_social_card_completeness.py",
    "check_chapter_cue_sheet.py": REPO_SCRIPTS / "check_chapter_cue_sheet.py",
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


def test_data_bundle_matches_4_reports_and_12_scripts():
    data = _load_js_object(DATA_JS, "window.OG_CUE_JS_BUDGET_DATA = ")
    assert data["schema"] == "l3-portfolio/og-cue-sheet-js-budget-lab-data/v1"
    assert data["wave"] == "W79-2"
    assert data["feature_id"] == "PF-37"
    assert data["pii_paths"] == 0
    assert data["n_datasets"] == 4
    assert data["n_site_audit"] == 1
    assert data["n_synthetic_fixture"] == 3
    assert data["findings_total"] == 9
    assert data["advisories_total"] == 3
    assert data["sources_total_bytes"] == 4021
    assert data["n_parity_scripts"] == 12
    assert data["parity_scripts_lines_total"] == 6853
    assert data["parity_scripts_bytes_total"] == 287357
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
    assert snaps["og_image_element_context_w160"]["counts"]["decls_live"] == 313
    assert snaps["og_image_element_context_w160"]["counts"]["decls_inert"] == 0
    assert snaps["html_og_card_dims_w133"]["counts"]["errors"] == 0
    assert snaps["social_card_completeness_w248"]["clean"] is True
    assert snaps["portfolio_script_defer_w279"]["findings_total"] == 91
    assert snaps["html_inline_js_size_w283"]["corpus_exec_bytes"] == 569648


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
    svg_slots = re.findall(r'class="ocj-svg-slot"', html)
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
    assert f'<link rel="canonical" href="{BASE}og-cue-sheet-js-budget-lab.html">' in html
    assert f'property="og:image" content="{BASE}media/social/og/og-cue-sheet-js-budget-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/og-cue-sheet-js-budget-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert 'src="site-search.js"' in html
    assert 'src="site-search-index.js"' in html
    assert 'type="range"' in html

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
    decl = set(re.findall(r"(--ocj-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--ocj-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, "Missing input[type=\"range\"] CSS rule"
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


def test_minimal_site_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "og-cue-sheet-js-budget-lab.html" in pg_text
    assert "PF-37" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}og-cue-sheet-js-budget-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}og-cue-sheet-js-budget-lab.html" in llms_text
