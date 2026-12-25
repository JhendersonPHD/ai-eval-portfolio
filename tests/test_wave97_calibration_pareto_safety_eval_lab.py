"""Wave 97 (PF-46) verification tests for AI-Eval Portfolio Calibration,
Judge-Agreement, Cost-Quality Pareto, Hallucination & Prompt-Injection Defense
Evaluation Workbench (`site/calibration-pareto-safety-eval-lab.html`).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 256` non-test `tools/*.py`, never brittle `==`)
- Exact line-count and byte-size parity for all 18 wired `tools/*.py` files
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/` block comments)
- Honest provenance distinguishing live disk metrics vs synthetic fixtures
- Zero `/home/`, `/dev/shm/`, raw `mailto:`, RFC1918, or CGNAT IP leaks
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total,
  all 8 wired with `<title>`/`<desc id>` via `aria-labelledby`/`aria-describedby`)
- Accessible `<details>` table twins (`<caption>` + `scope="col"`), formula-safe CSV/JSON export
- Zero inline event handlers or inline `style=` attributes
- Clean SERP title (<=60c) & description (<=160c) parity, favicon parity, canonical URL,
  `1200x630` PNG OG card (`< 256 KiB`), OG/Twitter meta, `WebApplication` JSON-LD,
  zero external CDNs, all 4 `<script src=...>` tags deferred
- CSS custom-property hygiene (zero unused `--cps-*` tokens), `z-index <= 1000`,
  `input[type="range"]` `min-height: 44px;`, explicit `.cps-foot a` `min-height: 44px;`
  with `display: inline-flex; align-items: center;`, `prefers-reduced-motion`, `@media print`
- Strict pure-DOM `textContent`/`createElement`/`createElementNS` safety
- Minimal additive registrations in `playground.html` (PF-46 after PF-45), `sitemap.xml`, `llms.txt`
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
SITE = ROOT / "site"

HTML = SITE / "calibration-pareto-safety-eval-lab.html"
CSS = SITE / "calibration-pareto-safety-eval-lab.css"
JS = SITE / "calibration-pareto-safety-eval-lab.js"
DATA_JS = SITE / "calibration-pareto-safety-eval-lab-data.js"
OG_PNG = SITE / "media/social/og/calibration-pareto-safety-eval-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "cal-ci-confusion-lab",
    "judge-kappa-contam-lab",
    "pareto-retry-lab",
    "safety-halluc-firewall-lab",
)
WIRED_TOOLS = (
    "ece_calibration_curve_html.py",
    "reliability_diagram_svg.py",
    "judge_agreement_matrix_html.py",
    "judge_calibration_svg.py",
    "cohen_kappa_md.py",
    "confusion_matrix_svg.py",
    "eval_cost_pareto_frontier_html.py",
    "model_cost_quality_frontier_card_html.py",
    "pareto_frontier_svg.py",
    "hallucination_matrix_html.py",
    "prompt_injection_coverage_matrix_html.py",
    "prompt_leakage_report_html.py",
    "firewall_coverage_heatmap_svg.py",
    "refusal_compliance_grouped_bars.py",
    "refusal_fp_breakdown_card_html.py",
    "contamination_ngram_overlap.py",
    "wilson_bootstrap_ci.py",
    "retry_backoff_stability_report.py",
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


def test_live_toad_tools_floor_and_18_tools_exact_parity():
    # Live-Toad >= tolerance (never brittle == on live directory totals)
    non_test_tools = [p.name for p in TOOLS.glob("*.py") if not p.name.startswith("test_")]
    assert len(non_test_tools) >= 256, f"Expected >= 256 non-test tools/*.py, got {len(non_test_tools)}"

    for name in WIRED_TOOLS:
        assert name in non_test_tools, f"Missing {name} in tools/"

    data = _load_js_object(DATA_JS, "window.CALIBRATION_PARETO_SAFETY_DATA = ")
    assert data["schema"] == "l3-portfolio/calibration-pareto-safety-eval-lab-data/v1"
    assert data["feature_id"] == "PF-46"
    assert data["wave"] == "W97-2"
    assert data["pii_paths"] == 0
    assert data["n_tools_wired"] == 18
    assert data["coverage_baseline"]["tools_py_min_floor"] == 256
    assert data["coverage_baseline"]["tools_py_live_non_test"] >= 256
    assert data["coverage_baseline"]["wired_tools_count"] == 18

    by_name = {t["name"]: t for t in data["tools"]}
    assert set(by_name.keys()) == set(WIRED_TOOLS)

    sum_lines = 0
    sum_bytes = 0
    for name in WIRED_TOOLS:
        raw = (TOOLS / name).read_bytes()
        nlines = len(raw.decode("utf-8").splitlines())
        nbytes = len(raw)
        sum_lines += nlines
        sum_bytes += nbytes
        assert by_name[name]["bytes"] == nbytes, f"Byte mismatch for {name}"
        assert by_name[name]["lines"] == nlines, f"Line mismatch for {name}"

    assert data["tools_lines_total"] == sum_lines
    assert data["tools_bytes_total"] == sum_bytes

    # Verify core view metrics & honest provenance
    assert "synthetic" in data["provenance"]["reference_curves"].lower()
    assert data["calibration_ci"]["rel_n"] == 204
    assert len(data["calibration_ci"]["rel_bins"]) == 7
    assert len(data["calibration_ci"]["wilson_cohorts"]) == 6
    assert data["calibration_ci"]["confusion"]["total"] == 737
    assert data["judge_contam"]["h3_matrix"]["total"] == 32
    assert data["judge_contam"]["dual_rater"]["total"] == 12
    assert len(data["judge_contam"]["contamination"]["records"]) == 3
    assert len(data["judge_contam"]["prompt_leakage"]["rows"]) == 4
    assert len(data["pareto_retry"]["cost_models"]) == 6
    assert len(data["pareto_retry"]["latency_models"]) == 12
    assert len(data["pareto_retry"]["eval_runs"]) == 8
    assert len(data["pareto_retry"]["retry_bursts"]) == 8
    assert data["safety_eval"]["injection_pooled"]["attempted"] == 674
    assert data["safety_eval"]["injection_pooled"]["untested_cells"] == 3
    assert len(data["safety_eval"]["hallucination_tasks"]) == 5
    assert len(data["safety_eval"]["firewall_classes"]) == 3
    assert len(data["safety_eval"]["refusal_fp_categories"]) == 6
    assert len(data["safety_eval"]["refusal_compliance_models"]) == 4


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.CALIBRATION_PARETO_SAFETY_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="cps-main" tabindex="-1">' in html
    assert "synthetic reference fixture" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="cps-svg-slot"', html)
    assert len(svg_slots) == 8, f"Expected 8 SVG slots, found {len(svg_slots)}"

    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag, f"Script missing defer: {tag}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 10
    for t in tables:
        assert "<caption>" in t, "Table missing <caption>"
        assert 'scope="col"' in t, 'Table missing scope="col"'

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert 'type="image/svg+xml" sizes="any"' in html
    assert f'<link rel="canonical" href="{BASE}calibration-pareto-safety-eval-lab.html">' in html
    assert f'property="og:url" content="{BASE}calibration-pareto-safety-eval-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/calibration-pareto-safety-eval-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/calibration-pareto-safety-eval-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert 'src="site-search.js"' in html
    assert 'src="site-search-index.js"' in html
    assert len(re.findall(r'type="range"', html)) == 4

    tm = re.search(r"<title>(.*?)</title>", html)
    assert tm, "Missing <title>"
    title_plain = tm.group(1).replace("&amp;", "&")
    assert 15 <= len(title_plain) <= 60, f"Title length out of SERP bounds: {len(title_plain)}"
    dm = re.search(r'<meta name="description" content="([^"]+)"', html)
    ogdm = re.search(r'<meta property="og:description" content="([^"]+)"', html)
    assert dm and ogdm
    desc_plain = dm.group(1).replace("&amp;", "&")
    assert 50 <= len(desc_plain) <= 160, f"Description length out of SERP bounds: {len(desc_plain)}"
    assert dm.group(1) == ogdm.group(1), "og:description must match meta description"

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


def test_css_tokens_44px_sliders_footer_links_zindex_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--cps-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--cps-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    zvals = [int(z) for z in re.findall(r"z-index\s*:\s*([0-9]+)", css)]
    assert zvals and all(z <= 1000 for z in zvals), f"z-index exceeds 1000 ceiling: {zvals}"

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m, 'Missing input[type="range"] CSS rule'
    assert "min-height: 44px;" in m.group(1), "Range slider missing min-height: 44px;"

    mf = re.search(r"\.cps-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .cps-foot a 44px tap-target CSS rule"
    assert "min-height: 44px;" in mf.group(1), "Footer links missing min-height: 44px;"
    assert "display: inline-flex;" in mf.group(1), "Footer links missing display: inline-flex;"
    assert "align-items: center;" in mf.group(1), "Footer links missing align-items: center;"


def test_js_strict_textcontent_svg_a11y_and_formula_safe_csv():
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
    assert "aria-labelledby" in js and "aria-describedby" in js
    # Ensure all 8 inline SVGs pass explicit unique idPrefix
    svg_ids = re.findall(r'"(svg-[a-z0-9-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_minimal_registrations():
    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "calibration-pareto-safety-eval-lab.html" in pg_text
    assert "PF-46" in pg_text
    assert pg_text.index("svg-picture-zindex-a11y-lab.html") < pg_text.index("calibration-pareto-safety-eval-lab.html")

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}calibration-pareto-safety-eval-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}calibration-pareto-safety-eval-lab.html" in llms_text
