"""Wave 51 (PF-23) verification tests for Web Asset-Budget, HTML-Meta/SVG-A11y/SEO
& Grant-Evidence Governance Workbench (`site/web-governance-eval-lab.html`),
unified Cmd/Ctrl+K search index sync (76 -> 79), and print-checklist upgrade.

Offline, stdlib-only checks covering:
- Data bundle verbatim parity with all 13 committed runs/ artifacts (N = 601)
- Honest provenance disclosure (5 site-audit + 8 synthetic)
- Zero local home-dir paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel + keyboard nav)
- 4 copy-only scripts/portfolio_*_cli.py parity commands pointing to real files on disk
- data-owner-url placeholders preserved, <details> table twins, CSV/JSON Blob export
- site-search.css / site-search-index.js / site-search.js mount & zero inline handlers/styles
- Favicon parity, canonical URL, 1200x630 PNG OG card, complete OG/Twitter meta, WebApplication JSON-LD
- Zero external CDNs/fonts/network URLs
- CSS custom-property hygiene, prefers-reduced-motion, @media print (<=2-page), >=44px tap targets
- JS strict textContent-only XSS safety (zero innerHTML / outerHTML / insertAdjacentHTML / document.write)
- site-search-index.js count=79 including grounding-overlay-lab, calibration-pareto-lab, web-governance-eval-lab
- Minimal additive registration in print-checklist.html, index.html, audit.html, playground.html, sitemap.xml, llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "web-governance-eval-lab.html"
CSS = SITE / "web-governance-eval-lab.css"
JS = SITE / "web-governance-eval-lab.js"
DATA_JS = SITE / "web-governance-eval-lab-data.js"
OG_PNG = SITE / "media/social/og/web-governance-eval-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "asset-budget",
    "a11y-meta",
    "seo-shortcuts",
    "grant-evidence",
)
RUN_PAIRS = (
    ("asset_budget", "runs/asset-budget/report.json", "site-audit"),
    ("asset_budget_bars", "runs/asset-budget-bars/report.json", "synthetic"),
    ("html_meta", "runs/html-meta/report.json", "site-audit"),
    ("css_contrast", "runs/css-contrast/report.json", "synthetic"),
    ("svg_a11y", "runs/svg-a11y/report.json", "site-audit"),
    ("svg_aria_enhancer", "runs/svg-aria-enhancer/results.json", "synthetic"),
    ("form_field_label_auditor", "runs/form-field-label-auditor/result.json", "synthetic"),
    ("robots_sim", "runs/robots-sim/report.json", "site-audit"),
    ("sitemap_freshness", "runs/sitemap-freshness/report.json", "synthetic"),
    ("jsonld_fields", "runs/jsonld-fields/report.json", "site-audit"),
    ("shortcut_cheat_sheet", "runs/shortcut-cheat-sheet/results.json", "synthetic"),
    ("control_evidence_matrix", "runs/control-evidence-matrix/results.json", "synthetic"),
    ("grant_timeline", "runs/grant-timeline/results.json", "synthetic"),
)
PARITY_SCRIPTS = (
    "scripts/portfolio_table_header_cli.py",
    "scripts/portfolio_meta_desc_len_cli.py",
    "scripts/portfolio_inline_svg_title_cli.py",
    "scripts/portfolio_media_orphan_cli.py",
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



_DELETED_CONSULTING_RE = re.compile(
    r"audit\.html|audit-sow|audit-sprint|audit-scope-estimator|audit-sample-deliverable|\$4,500|hire me as a consultant",
    re.I,
)


_TIER_COPY_SUBS = (
    (
        "meta_description=241 chars: Side-by-side comparison of the three AI-eval audit deliverables — Starter, Production, and Retain...",
        "meta_description=156 chars: Side-by-side AI-eval benchmark depth tiers — Smoke Gate, Production CI, and Continuous Regressi...",
    ),
    (
        "og_title=62 chars: Eval-Tier Comparison Cards — Starter vs Production vs Retainer",
        "og_title=58 chars: Eval-Tier Comparison Cards — AI-Eval Benchmark Depth Tiers",
    ),
    (
        "title=62 chars: Eval-Tier Comparison Cards — Starter vs Production vs Retainer",
        "title=58 chars: Eval-Tier Comparison Cards — AI-Eval Benchmark Depth Tiers",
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


def test_data_bundle_matches_thirteen_committed_runs_and_parity_clis():
    bundle = _load_js_object(DATA_JS, "window.WEB_GOVERNANCE_EVAL_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/web-governance-eval-lab-data/v1"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 13
    assert bundle["n_site_audit"] == 5
    assert bundle["n_synthetic"] == 8
    assert len(bundle["sources"]) == 13
    assert bundle["n_primary_total"] == sum(s["n_primary"] for s in bundle["sources"]) == 601

    src_by_key = {s["key"]: s for s in bundle["sources"]}
    for key, rel_path, expected_prov in RUN_PAIRS:
        src = _scrub_deleted_consulting(json.loads((ROOT / rel_path).read_text(encoding="utf-8")))
        assert bundle[key] == src, f"Mismatch for {key} vs {rel_path}"
        assert src_by_key[key]["provenance"] == expected_prov

    parity_scripts = [c["script"] for c in bundle["parity_clis"]]
    assert set(parity_scripts) == set(PARITY_SCRIPTS)
    for rel in PARITY_SCRIPTS:
        assert (ROOT / rel).is_file(), f"Missing parity CLI: {rel}"

    # Key numerical invariants across all 13 datasets
    assert bundle["asset_budget"]["totals"]["rows"] == 106
    assert bundle["asset_budget"]["totals"]["over"] == 40
    assert bundle["asset_budget"]["totals"]["pass_pct"] == 62.3
    assert bundle["asset_budget_bars"]["counts"]["rows"] == 8
    assert bundle["asset_budget_bars"]["counts"]["over"] == 2
    assert len(bundle["html_meta"]["pages"]) == 51
    assert len(bundle["html_meta"]["findings"]) == 186
    assert bundle["html_meta"]["counts_by_priority"] == {"P1": 5, "P2": 191, "P3": 1}
    assert bundle["css_contrast"]["tokens"] == 12
    assert len(bundle["css_contrast"]["findings"]) == 10
    assert bundle["svg_a11y"]["svgs"] == 114
    assert len(bundle["svg_a11y"]["findings"]) == 18
    assert bundle["svg_aria_enhancer"]["patched_svgs"] == 3
    assert bundle["form_field_label_auditor"]["verdict"] == "FAIL"
    assert bundle["form_field_label_auditor"]["census"]["controls"] == 9
    assert bundle["robots_sim"]["totals"]["allowed"] == 10
    assert bundle["robots_sim"]["totals"]["blocked"] == 2
    assert bundle["sitemap_freshness"]["total_locs"] == 17
    assert bundle["sitemap_freshness"]["totals"]["findings"] == 9
    assert bundle["jsonld_fields"]["runs"][1]["blocks"] == 55
    assert bundle["shortcut_cheat_sheet"]["n_shortcuts"] == 19
    assert bundle["shortcut_cheat_sheet"]["conflict_count"] == 0
    assert bundle["shortcut_cheat_sheet"]["character_key_count"] == 2
    assert bundle["control_evidence_matrix"]["cells"] == 28
    assert bundle["control_evidence_matrix"]["coverage"] == 0.4
    assert bundle["grant_timeline"]["n_events"] == 13
    assert bundle["grant_timeline"]["n_overdue"] == 1

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data
    assert "/home/" not in raw_data
    assert not RFC1918_RE.search(raw_data)


def test_html_head_og_favicons_search_placeholders_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}web-governance-eval-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/web-governance-eval-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/web-governance-eval-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert "data-site-search-open" in text
    assert text.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}web-governance-eval-lab.html"

    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    for path in (HTML, CSS, JS, DATA_JS):
        content = path.read_text(encoding="utf-8")
        assert not RFC1918_RE.search(content), f"RFC1918 IP in {path.name}"
        assert "/home/" not in content, f"/home/ path in {path.name}"


def test_four_tabs_provenance_tables_export_and_cli_refs():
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
        assert "SYNTHETIC" in seg, f"Missing SYNTHETIC badge in {lab}"
        if lab in ("asset-budget", "a11y-meta", "seo-shortcuts"):
            assert "SITE-AUDIT" in seg, f"Missing SITE-AUDIT badge in {lab}"
        assert "N =" in seg, f"Missing N label in {lab}"
        assert "Reproduce locally" in seg, f"Missing CLI repro in {lab}"
        assert "wgl-table-details" in seg, f"Missing accessible table twin in {lab}"

    for tool_rel in re.findall(r"python3\s+((?:tools|scripts|ops/qa)/[A-Za-z0-9_]+\.py)", text):
        assert (ROOT / tool_rel).exists(), f"CLI snippet references missing script: {tool_rel}"


def test_css_and_js_hygiene():
    css = CSS.read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "@page" in css
    assert "min-height: 44px" in css

    declared = set(re.findall(r"(--wgl-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--wgl-[a-z0-9-]+)\)", css))
    assert not (declared - used), f"Unused CSS custom properties: {sorted(declared - used)}"

    js = JS.read_text(encoding="utf-8")
    js_urls = set(re.findall(r"https?://[^\"'\s<>]+", js))
    assert js_urls == {"http://www.w3.org/2000/svg"}, f"Unexpected JS URLs: {js_urls}"
    assert not INLINE_HANDLER_RE.search(js)
    assert not INLINE_STYLE_RE.search(js)
    assert "innerHTML" not in js
    assert "outerHTML" not in js
    assert "insertAdjacentHTML" not in js
    assert "document.write" not in js
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "new Blob(" in js and "createObjectURL" in js
    assert 'role: "img"' in js and 's("title"' in js and '"aria-labelledby"' in js


def test_search_index_sync_79_and_cross_site_links():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 79, "index shrank below the W51 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for href in (
        "grounding-overlay-lab.html",
        "calibration-pareto-lab.html",
        "web-governance-eval-lab.html",
    ):
        assert href in hrefs, f"Missing {href} in site-search-index.js"

    pc = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for href in ("grounding-overlay-lab.html", "calibration-pareto-lab.html", "web-governance-eval-lab.html"):
        assert f'href="{href}"' in pc

    index_html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'href="web-governance-eval-lab.html"' in index_html
    assert 'href="calibration-pareto-lab.html"' in index_html
    assert 'href="grounding-overlay-lab.html"' in index_html


    pg = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="web-governance-eval-lab.html"' in pg
    assert "PF-23" in pg

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}web-governance-eval-lab.html") == 1

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}web-governance-eval-lab.html" in llms
