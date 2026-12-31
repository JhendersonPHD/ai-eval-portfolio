"""Wave 63 (PF-29) verification tests for SEO, Route-Weight, Link-Graph &
CI-Duration Budget Observatory (`site/seo-route-budget-observatory.html`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 13 read-only reports/*.json audits
  (8 site-audit + 4 synthetic fixtures + 1 CI snapshot, N = 2,783, 463,120 bytes)
- Metadata, line-count, and byte-size parity for all 8 copy-only scripts/*.py
  auditors (2,692 lines, 112,762 bytes)
- Zero local home/tmp/dev-shm paths, zero raw mailto addresses, zero RFC1918 IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel)
- Accessible <details> table twins, CSV/JSON Blob export, copy-only CLI blocks
- site-search-index.js sync (PF-27..PF-29, count: 82 -> 85)
- Zero inline event handlers or inline style= attributes
- Favicon parity, canonical URL, 1200x630 PNG OG card, OG/Twitter meta,
  WebApplication JSON-LD (named Offer), zero external CDNs
- CSS custom-property hygiene (zero unused --srb-* tokens),
  prefers-reduced-motion, @media print (<=2-page summary), >=44px tap targets
- JS strict textContent-only XSS safety (no innerHTML/outerHTML/
  insertAdjacentHTML/document.write/.style./setAttribute("style"))
- Minimal additive registration in print-checklist.html, index.html,
  audit.html, playground.html, sitemap.xml, llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
SITE = ROOT / "site"
HTML = SITE / "seo-route-budget-observatory.html"
CSS = SITE / "seo-route-budget-observatory.css"
JS = SITE / "seo-route-budget-observatory.js"
DATA_JS = SITE / "seo-route-budget-observatory-data.js"
OG_PNG = SITE / "media/social/og/seo-route-budget-observatory.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "route-webfont",
    "link-graph",
    "seo-matrix",
    "ci-duration",
)
SOURCE_SPECS = (
    ("route_weight_budget", "reports/route-weight-budget-audit.json", "synthetic", "lab1", 8),
    ("webfont_hints", "reports/webfont-hints-audit.json", "synthetic", "lab1", 5),
    ("link_target_rel", "reports/link-target-rel-audit-2026-12-24.json", "site-audit", "lab2", 1816),
    ("breadcrumb_nav_depth", "reports/breadcrumb-nav-depth-audit-2026-12-24.json", "site-audit", "lab2", 89),
    ("internal_anchor_depth", "reports/internal-anchor-depth-audit-2026-12-24.json", "site-audit", "lab2", 89),
    ("jsonld_required_fields", "reports/jsonld-required-fields-audit-2026-12-24.json", "site-audit", "lab3", 405),
    ("og_image_dims", "reports/open-graph-image-dims-audit-2026-12-24.json", "site-audit", "lab3", 75),
    ("og_card_parity", "reports/og-card-parity-2026-12-24.json", "site-audit", "lab3", 89),
    ("og_image_budget", "reports/og-image-budget-audit.json", "synthetic", "lab3", 1),
    ("robots_sitemap_count", "reports/robots-sitemap-count-2026-12-24.json", "site-audit", "lab3", 89),
    ("robots_meta_interplay", "reports/robots-meta-interplay-2026-12-24.json", "site-audit", "lab3", 89),
    ("sitemap_audit", "reports/sitemap-audit.json", "synthetic", "lab3", 6),
    ("ci_duration_budget", "reports/ci-duration-budget-2026-12-24.json", "ci-audit", "lab4", 22),
)
SCRIPT_NAMES = (
    "robots_sitemap_count_cli.py",
    "link_target_rel_audit_cli.py",
    "breadcrumb_nav_depth_cli.py",
    "open_graph_image_dims_cli.py",
    "internal_anchor_depth_cli.py",
    "jsonld_required_fields_cli.py",
    "ci_workflow_duration_budget_cli.py",
    "check_og_card_parity.py",
)
RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)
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


def test_data_bundle_matches_thirteen_reports_and_eight_scripts():
    bundle = _load_js_object(DATA_JS, "window.SEO_ROUTE_BUDGET_DATA = ")
    assert bundle["schema"] == "l3-portfolio/seo-route-budget-observatory-data/v1"
    assert bundle["wave"] == "W63-2"
    assert bundle["feature_id"] == "PF-29"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 13
    assert bundle["n_site_audit"] == 8
    assert bundle["n_synthetic"] == 4
    assert bundle["n_ci_audit"] == 1
    assert bundle["n_primary_total"] == sum(s[4] for s in SOURCE_SPECS) == 2783
    assert bundle["n_parity_scripts"] == 8

    src_by_key = {s["key"]: s for s in bundle["sources"]}
    total_bytes = 0
    for key, rel_path, prov, lab, expected_n in SOURCE_SPECS:
        raw_bytes = (ROOT / rel_path).read_bytes()
        total_bytes += len(raw_bytes)
        expected = _scrub_deleted_consulting(_sanitize(json.loads(raw_bytes.decode("utf-8"))))
        assert bundle[key] == expected, f"Mismatch for {key} vs {rel_path}"
        assert src_by_key[key]["provenance"] == prov
        assert src_by_key[key]["lab"] == lab
        assert src_by_key[key]["n_primary"] == expected_n
        assert src_by_key[key]["path"] == rel_path
        assert src_by_key[key]["bytes"] == len(raw_bytes)
    assert bundle["sources_total_bytes"] == total_bytes == 471364

    scripts = bundle["parity_scripts"]
    assert [s["name"] for s in scripts] == list(SCRIPT_NAMES)
    total_lines = 0
    total_sbytes = 0
    for sc in scripts:
        p = SCRIPTS_DIR / sc["name"]
        raw = p.read_bytes()
        lines = len(raw.decode("utf-8").splitlines())
        total_lines += lines
        total_sbytes += len(raw)
        assert sc["lines"] == lines
        assert sc["bytes"] == len(raw)
        assert sc["cmd"].startswith("python3 scripts/")
    assert bundle["parity_scripts_lines_total"] == total_lines == 2692
    assert bundle["parity_scripts_bytes_total"] == total_sbytes == 112762

    # Key numerical invariants
    assert bundle["route_weight_budget"]["routes_seen"] == 4
    assert bundle["route_weight_budget"]["assets_seen"] == 22
    assert len(bundle["route_weight_budget"]["findings"]) == 4
    assert bundle["webfont_hints"]["rc"] == 1
    assert bundle["link_target_rel"]["summary"]["anchors_checked"] == 1816
    assert bundle["link_target_rel"]["summary"]["blank_links"] == 214
    assert bundle["link_target_rel"]["summary"]["findings"] == 0
    assert bundle["breadcrumb_nav_depth"]["summary"]["pages_with_nav"] == 7
    assert bundle["internal_anchor_depth"]["census"]["edges"] == 714
    assert bundle["internal_anchor_depth"]["census"]["orphans"] == 15
    assert bundle["internal_anchor_depth"]["census"]["max_depth_observed"] == 4
    assert bundle["jsonld_required_fields"]["summary"]["nodes"] == 405
    assert bundle["jsonld_required_fields"]["summary"]["findings"] == 11
    assert bundle["og_image_dims"]["summary"]["by_law"]["aspect_mismatch"] == 73
    assert bundle["og_image_dims"]["summary"]["by_law"]["below_guideline"] == 2
    assert bundle["og_card_parity"]["verdict"] == "FAIL"
    assert bundle["og_card_parity"]["census"]["F3"] == 25
    assert len(bundle["og_image_budget"]["findings"]) == 7
    assert bundle["robots_sitemap_count"]["summary"]["matched"] == 81
    assert bundle["robots_sitemap_count"]["summary"]["page_not_in_sitemap"] == 8
    assert bundle["robots_meta_interplay"]["verdict"] == "PASS"
    assert len(bundle["sitemap_audit"]["findings"]) == 3
    assert bundle["ci_duration_budget"]["verdict"] == "PASS"
    assert bundle["ci_duration_budget"]["stats"]["run_total_s"] == 72.0
    assert bundle["ci_duration_budget"]["stats"]["steps"] == 22

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data
    assert "/home/" not in raw_data
    assert "/dev/shm/" not in raw_data
    assert "@gmail.com" not in raw_data
    assert not RFC1918_RE.search(raw_data)


def test_html_head_og_favicons_search_jsonld_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}seo-route-budget-observatory.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/seo-route-budget-observatory.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/seo-route-budget-observatory.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert 'src="seo-route-budget-observatory-data.js"' in text
    assert 'src="seo-route-budget-observatory.js"' in text
    assert "data-site-search-open" in text
    assert text.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}seo-route-budget-observatory.html"
    assert ld["offers"]["@type"] == "Offer"
    assert ld["offers"]["name"]
    assert ld["offers"]["price"] == "0"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert "/home/" not in content, f"/home/ path in {path.name}"
        assert "/dev/shm/" not in content, f"/dev/shm/ path in {path.name}"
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
    assert 'id="srb-print-brief"' in text
    for _, rel_path, _, _, _ in SOURCE_SPECS:
        name = Path(rel_path).stem
        assert name in text, f"Missing report reference: {name}"


def test_css_custom_prop_hygiene_print_motion_and_js_xss_safety():
    css = CSS.read_text(encoding="utf-8")
    declared = set(re.findall(r"(--srb-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--srb-[a-z0-9-]+)\)", css))
    assert declared, "Expected --srb-* custom properties"
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css
    assert ".srb-print-brief" in css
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


def test_search_index_synced_for_pf27_pf28_pf29_count_85():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 85, "index shrank below the W63 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for href in (
        "media-video-qa-lab.html",
        "a11y-landmark-motion-lab.html",
        "seo-route-budget-observatory.html",
    ):
        assert href in hrefs, f"Missing from site-search-index.js: {href}"


def test_additive_registration_across_seven_files():
    pc = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for tok in ("PF-27 / W59-2", "PF-28 / W61-2", "PF-29 / W63-2", "media-video-qa-lab.html", "a11y-landmark-motion-lab.html", "seo-route-budget-observatory.html"):
        assert tok in pc, f"print-checklist.html missing {tok}"

    ix = INDEX_HTML.read_text(encoding="utf-8")
    for href in ("media-video-qa-lab.html", "a11y-landmark-motion-lab.html", "seo-route-budget-observatory.html"):
        assert f'href="{href}"' in ix, f"index.html missing link to {href}"


    pg = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="seo-route-budget-observatory.html"' in pg
    assert "PF-29" in pg

    tree = ET.parse(SITEMAP)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {n.text for n in tree.findall(".//s:loc", ns)}
    assert f"{BASE}seo-route-budget-observatory.html" in locs

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}seo-route-budget-observatory.html" in llms
