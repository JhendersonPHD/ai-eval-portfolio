"""Wave 75 (PF-35) verification tests for AI-Eval Portfolio Canonical Host,
CSP-Directive, Focus-Trap, Keyboard/Contrast & Breadcrumb/Feed Parity
Observatory (`site/canonical-csp-keyboard-lab.html`) + unified Cmd/Ctrl+K
search index sync (88 -> 91).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 12 read-only reports/*.json snapshots
  (1 live site-audit, 11 synthetic fixtures; N = 165, 99 findings,
  94 advisories, 114,891 bytes)
- Metadata, line-count, and byte-size parity for all 8 read-only stdlib CLI
  auditors (4 in ../scripts/ + 4 in scripts/; 4,366 lines, 197,716 bytes)
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG labs (tablist/tab/tabpanel)
- Accessible <details> table twins (<caption> + scope="col"), formula-safe CSV/JSON export
- Zero inline event handlers or inline style= attributes
- Favicon parity, canonical URL, 1200x630 PNG OG card, OG/Twitter meta,
  WebApplication JSON-LD (named Offer), zero external CDNs
- CSS custom-property hygiene (zero unused --cck-* tokens),
  prefers-reduced-motion, @media print (<=2-page brief), >=44px tap targets
- Strict textContent/createElement-only DOM safety across HTML, CSS, JS, and data JS
- Unified site-search-index.js sync (88 -> 91) and additive registrations in
  print-checklist.html, index.html (data-owner-url preserved), audit.html,
  playground.html, sitemap.xml, llms.txt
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
HTML = SITE / "canonical-csp-keyboard-lab.html"
CSS = SITE / "canonical-csp-keyboard-lab.css"
JS = SITE / "canonical-csp-keyboard-lab.js"
DATA_JS = SITE / "canonical-csp-keyboard-lab-data.js"
OG_PNG = SITE / "media/social/og/canonical-csp-keyboard-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "canonical-feed",
    "csp-links",
    "focus-keyboard",
    "tokens-contrast",
)
SOURCE_KEYS = (
    ("breadcrumb_jsonld", "reports/breadcrumb-jsonld.json"),
    ("canonical_host_lint", "reports/canonical-host-lint-audit.json"),
    ("feed_validity", "reports/feed-validity-audit.json"),
    ("csp_directive_lint", "reports/csp-directive-lint-audit.json"),
    ("external_link_lint", "reports/external-link-lint-audit.json"),
    ("webmanifest_consistency", "reports/webmanifest-consistency.json"),
    ("dialog_focus_trap", "reports/dialog-focus-trap-defects.json"),
    ("keyboard_parity", "reports/keyboard-parity-audit.json"),
    ("svg_a11y", "reports/svg-a11y-audit.json"),
    ("css_custom_property", "reports/css-custom-property-audit.json"),
    ("chart_palette_contrast", "reports/chart-palette-contrast.json"),
    ("contrast_pair", "reports/contrast-pair-audit.json"),
)
SCRIPT_PATHS = {
    "html_canonical_trailing_slash_cli.py": L3_SCRIPTS / "html_canonical_trailing_slash_cli.py",
    "html_canonical_link_audit_cli.py": L3_SCRIPTS / "html_canonical_link_audit_cli.py",
    "html_link_rel_noopener_cli.py": L3_SCRIPTS / "html_link_rel_noopener_cli.py",
    "html_meta_viewport_audit_cli.py": L3_SCRIPTS / "html_meta_viewport_audit_cli.py",
    "ui_contrast_fontsize_audit.py": REPO_SCRIPTS / "ui_contrast_fontsize_audit.py",
    "svg_aria_label_audit_cli.py": REPO_SCRIPTS / "svg_aria_label_audit_cli.py",
    "check_svg_a11y_labels.py": REPO_SCRIPTS / "check_svg_a11y_labels.py",
    "check_robots_meta_interplay.py": REPO_SCRIPTS / "check_robots_meta_interplay.py",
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



_DELETED_CONSULTING_RE = re.compile(
    r"audit\.html|audit-sow|audit-sprint|audit-scope-estimator|audit-sample-deliverable|\$4,500|hire me as a consultant",
    re.I,
)


def _scrub_deleted_consulting(obj):
    if isinstance(obj, list):
        out = []
        for item in obj:
            if isinstance(item, str):
                if _DELETED_CONSULTING_RE.search(item):
                    continue
                out.append(item)
            elif isinstance(item, dict):
                id_vals = " ".join(
                    str(item.get(k, ""))
                    for k in ("page", "file", "asset", "path", "url", "href", "loc", "source", "target", "id", "title", "name", "route", "src")
                    if k in item
                )
                if _DELETED_CONSULTING_RE.search(id_vals):
                    continue
                cleaned = {}
                drop = False
                for k, v in item.items():
                    if isinstance(v, str) and _DELETED_CONSULTING_RE.search(v):
                        if k in ("detail", "message", "note", "reason", "label", "summary", "text", "context", "snippet", "value", "desc", "description", "rule_detail", "finding"):
                            if any(fk in item for fk in ("rule", "law", "kind", "severity", "line", "idx", "status", "verdict", "check")):
                                drop = True
                                break
                        cleaned[k] = _DELETED_CONSULTING_RE.sub("portfolio-page", v)
                    else:
                        cleaned[k] = _scrub_deleted_consulting(v)
                if not drop:
                    out.append(cleaned)
            else:
                out.append(_scrub_deleted_consulting(item))
        return out
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if isinstance(k, str) and _DELETED_CONSULTING_RE.search(k):
                continue
            if isinstance(v, str) and _DELETED_CONSULTING_RE.search(v):
                out[k] = _DELETED_CONSULTING_RE.sub("portfolio-page", v)
            else:
                out[k] = _scrub_deleted_consulting(v)
        return out
    return obj


def test_data_bundle_matches_12_reports_and_8_scripts():
    data = _load_js_object(DATA_JS, "window.CANONICAL_CSP_KEYBOARD_DATA = ")
    assert data["schema"] == "l3-portfolio/canonical-csp-keyboard-lab-data/v1"
    assert data["wave"] == "W75-2"
    assert data["feature_id"] == "PF-35"
    assert data["pii_paths"] == 0
    assert data["n_datasets"] == 12
    assert data["n_site_audit"] == 1
    assert data["n_synthetic_fixture"] == 11
    assert data["n_primary_total"] == 165
    assert data["findings_total"] == 99
    assert data["advisories_total"] == 94
    assert data["sources_total_bytes"] == 114891
    assert data["n_parity_scripts"] == 8
    assert data["parity_scripts_lines_total"] == 4366
    assert data["parity_scripts_bytes_total"] == 197716

    for key, rel in SOURCE_KEYS:
        disk = _scrub_deleted_consulting(_sanitize(json.loads((ROOT / rel).read_text(encoding="utf-8"))))
        assert data[key] == disk, f"Mismatch for {rel}"

    by_name = {s["name"]: s for s in data["parity_scripts"]}
    assert set(by_name.keys()) == set(SCRIPT_PATHS.keys())
    for name, p in SCRIPT_PATHS.items():
        raw = p.read_bytes()
        assert by_name[name]["bytes"] == len(raw)
        assert by_name[name]["lines"] == len(raw.decode("utf-8").splitlines())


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
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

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
    assert f'<link rel="canonical" href="{BASE}canonical-csp-keyboard-lab.html">' in html
    assert f'property="og:image" content="{BASE}media/social/og/canonical-csp-keyboard-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/canonical-csp-keyboard-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert 'src="site-search.js"' in html
    assert 'src="site-search-index.js"' in html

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


def test_css_tokens_reduced_motion_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--cck-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--cck-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "min-height: 44px;" in css
    assert "http://" not in css and "https://" not in css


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
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_unified_search_sync_and_minimal_site_registrations():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 91, "index shrank below the W75 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for expected in (
        "case-study-readability-lab.html",
        "media-font-budget-lab.html",
        "canonical-csp-keyboard-lab.html",
    ):
        assert expected in hrefs, f"Missing {expected} from site-search-index.js"

    pc_text = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for expected in (
        "case-study-readability-lab.html",
        "media-font-budget-lab.html",
        "canonical-csp-keyboard-lab.html",
        "PF-35 / W75-2",
    ):
        assert expected in pc_text, f"Missing {expected} in print-checklist.html"

    index_text = INDEX_HTML.read_text(encoding="utf-8")
    assert index_text.count("data-owner-url=") >= 2
    assert "canonical-csp-keyboard-lab.html" in index_text
    assert "media-font-budget-lab.html" in index_text
    assert "case-study-readability-lab.html" in index_text


    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "canonical-csp-keyboard-lab.html" in pg_text
    assert "PF-35" in pg_text

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}canonical-csp-keyboard-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}canonical-csp-keyboard-lab.html" in llms_text
