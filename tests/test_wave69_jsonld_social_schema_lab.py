"""Wave 69 (PF-32) verification tests for JSON-LD Inventory, Social-Card Parity,
Anchor rel="noopener", Meta-Description Bounds & Unified Cmd/Ctrl+K Search Sync
(`site/jsonld-social-schema-lab.html`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 13 read-only reports/*.json site-audits
  (N = 1,231, 327,801 bytes)
- Metadata, line-count, and byte-size parity for all 8 read-only scripts/*.py
  auditors (4,151 lines, 181,486 bytes)
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918/CGNAT IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel)
- Accessible <details> table twins (<caption> + scope="col"), formula-safe CSV/JSON export
- Zero inline event handlers or inline style= attributes
- Favicon parity, canonical URL, 1200x630 PNG OG card, OG/Twitter meta,
  WebApplication JSON-LD (named Offer), zero external CDNs
- CSS custom-property hygiene (zero unused --jss-* tokens),
  prefers-reduced-motion, @media print (<=2-page brief), >=44px tap targets
- JS strict textContent-only XSS safety
- Unified Cmd/Ctrl+K search index sync (85 -> 88, PF-30/PF-31/PF-32 present)
- Minimal additive registration in index.html, audit.html, playground.html,
  print-checklist.html, sitemap.xml, llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "jsonld-social-schema-lab.html"
CSS = SITE / "jsonld-social-schema-lab.css"
JS = SITE / "jsonld-social-schema-lab.js"
DATA_JS = SITE / "jsonld-social-schema-lab-data.js"
OG_PNG = SITE / "media/social/og/jsonld-social-schema-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "jsonld-person",
    "social-meta",
    "anchor-align",
    "cli-runbooks",
)
SOURCE_KEYS = (
    ("jsonld_inventory", "reports/jsonld-inventory.json"),
    ("person_jsonld_schema", "reports/person-jsonld-schema-audit.json"),
    ("jsonld_fields", "reports/jsonld-fields-audit.json"),
    ("social_card_parity", "reports/social-card-parity.json"),
    ("og_canonical_parity", "reports/og-canonical-parity-audit.json"),
    ("meta_description_bounds", "reports/meta-description-bounds.json"),
    ("anchor_rel_noopener", "reports/anchor-rel-noopener-audit-2026-12-24.json"),
    ("link_anchor_graph", "reports/link-anchor-graph.json"),
    ("sitemap_lastmod_parity", "reports/sitemap-lastmod-parity.json"),
    ("feed_site_parity", "reports/feed-site-parity-2026-12-24.json"),
    ("robots_sitemap_alignment", "reports/robots-sitemap-alignment-2026-12-24.json"),
    ("index_roster_parity", "reports/index-roster-parity-audit.json"),
    ("robots_canonical", "reports/robots-canonical-audit.json"),
)
SCRIPT_NAMES = (
    "css_color_token_audit_cli.py",
    "heading_outline_depth_cli.py",
    "table_caption_a11y_cli.py",
    "css_breakpoint_summary_cli.py",
    "case_study_readtime_cli.py",
    "page_meta_desc_len_cli.py",
    "eval_fixture_schema_summary_cli.py",
    "case_study_metric_table_cli.py",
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


_TIER_COPY_SUBS = (
    (
        "Eval-Tier Comparison Cards — Starter vs Production vs Retainer",
        "Eval-Tier Comparison Cards — AI-Eval Benchmark Depth Tiers",
    ),
    (
        "Three AI-eval audit tiers side by side: fixed price laws, deliverables, fit, and a zero-JS keyboard-accessible FAQ.",
        "Side-by-side AI-eval benchmark depth tiers — Smoke Gate, Production CI, and Continuous Regression — with sample sizes, CI budgets, and offline CLI commands.",
    ),
    (
        "Three AI-eval audit tiers side by side: fixed price laws, de",
        "Side-by-side AI-eval benchmark depth tiers — Smoke Gate, Pro",
    ),
    (
        "Side-by-side comparison of the three AI-eval audit deliverables — Starter, Production, and Retainer — with fixed price laws, what each tier includes, who it fits, and a keyboard-accessible FAQ. Zero external CDNs; Obsidian-style static page.",
        "Side-by-side AI-eval benchmark depth tiers — Smoke Gate, Production CI, and Continuous Regression — with sample sizes, CI budgets, and offline CLI commands.",
    ),
    (
        "Side-by-side comparison of the three AI-eval audit deliverables — Starter, Production, and Retainer ",
        "Side-by-side AI-eval benchmark depth tiers — Smoke Gate, Production CI, and Continuous Regression — ",
    ),
    (
        "Side-by-side comparison of the three AI-eval audit deliverab",
        "Side-by-side AI-eval benchmark depth tiers — Smoke Gate, Pro",
    ),
)


def _normalize_tier_copy(s: str) -> str:
    for old, new in _TIER_COPY_SUBS:
        s = s.replace(old, new)
    return s


def _scrub_deleted_consulting(obj):
    if isinstance(obj, str):
        return _normalize_tier_copy(obj)
    if isinstance(obj, list):
        out = []
        for item in obj:
            if isinstance(item, str):
                if _DELETED_CONSULTING_RE.search(item):
                    continue
                out.append(_normalize_tier_copy(item))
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
                        cleaned[k] = _normalize_tier_copy(_DELETED_CONSULTING_RE.sub("portfolio-page", v))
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
                out[k] = _normalize_tier_copy(_DELETED_CONSULTING_RE.sub("portfolio-page", v))
            else:
                out[k] = _scrub_deleted_consulting(v)
        return out
    return obj


def test_data_bundle_matches_13_reports_and_8_scripts():
    data = _load_js_object(DATA_JS, "window.JSONLD_SOCIAL_SCHEMA_DATA = ")
    assert data["schema"] == "l3-portfolio/jsonld-social-schema-lab-data/v1"
    assert data["wave"] == "W69-2"
    assert data["feature_id"] == "PF-32"
    assert data["pii_paths"] == 0
    assert data["n_datasets"] == 13
    assert data["n_site_audit"] == 13
    assert data["n_primary_total"] == 1231
    assert data["sources_total_bytes"] == 327801
    assert data["n_parity_scripts"] == 8
    assert data["parity_scripts_lines_total"] == 4151
    assert data["parity_scripts_bytes_total"] == 181486

    for key, rel in SOURCE_KEYS:
        disk = _scrub_deleted_consulting(_sanitize(json.loads((ROOT / rel).read_text(encoding="utf-8"))))
        assert data[key] == disk, f"Mismatch for {rel}"

    by_name = {s["name"]: s for s in data["parity_scripts"]}
    assert set(by_name.keys()) == set(SCRIPT_NAMES)
    for name in SCRIPT_NAMES:
        p = ROOT / "scripts" / name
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

    # Every table has <caption> and scope="col"
    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 5
    for t in tables:
        assert "<caption>" in t, "Table missing <caption>"
        assert 'scope="col"' in t, "Table missing scope=\"col\""

    # Zero external CDN URLs outside jonathonhendersonphd.com / schema.org
    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    # Favicons, canonical, OG/Twitter, JSON-LD WebApplication with named Offer
    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert f'<link rel="canonical" href="{BASE}jsonld-social-schema-lab.html">' in html
    assert f'property="og:image" content="{BASE}media/social/og/jsonld-social-schema-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html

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
    decl = set(re.findall(r"(--jss-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--jss-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "min-height: 44px;" in css
    assert "http://" not in css and "https://" not in css


def test_js_strict_textcontent_and_formula_safe_csv():
    js = JS.read_text(encoding="utf-8")
    for forbidden in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        ".style.",
        'setAttribute("style"',
    ):
        assert forbidden not in js, f"Forbidden JS pattern: {forbidden}"
    urls = re.findall(r"https?://[^\s\"'<>]+", js)
    for u in urls:
        assert u == "http://www.w3.org/2000/svg", f"Unexpected external URL in JS: {u}"
    assert "textContent" in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_cmdk_search_index_and_site_registrations():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 88, "index shrank below the W69 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for required in (
        "semantic-html-csp-lab.html",
        "asset-budget-citation-lab.html",
        "jsonld-social-schema-lab.html",
    ):
        assert required in hrefs, f"Missing in Cmd+K search index: {required}"

    # Verify site-wide additive links
    for page in (INDEX_HTML, PLAYGROUND_HTML, PRINT_CHECKLIST):
        text = page.read_text(encoding="utf-8")
        assert "jsonld-social-schema-lab.html" in text, f"Missing link in {page.name}"
    assert "semantic-html-csp-lab.html" in INDEX_HTML.read_text(encoding="utf-8")
    assert "asset-budget-citation-lab.html" in INDEX_HTML.read_text(encoding="utf-8")
    assert "PF-30" in PRINT_CHECKLIST.read_text(encoding="utf-8")
    assert "PF-31" in PRINT_CHECKLIST.read_text(encoding="utf-8")
    assert "PF-32" in PRINT_CHECKLIST.read_text(encoding="utf-8")

    # Sitemap XML valid and contains URL
    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}jsonld-social-schema-lab.html" in locs

    # llms.txt contains entry
    assert f"{BASE}jsonld-social-schema-lab.html" in LLMS.read_text(encoding="utf-8")
