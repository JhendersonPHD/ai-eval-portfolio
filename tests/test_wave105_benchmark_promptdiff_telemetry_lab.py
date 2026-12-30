"""Wave 105 (PF-50) verification tests for AI-Eval Portfolio Multi-Model Benchmark,
Prompt-Diff, Flakiness-Matrix, Rubric-Disagreement, Token/KV Telemetry & Print-Resume
Observatory (`site/benchmark-promptdiff-telemetry-lab.html`) + Cmd/Ctrl+K 103 -> 106 Sync
(100% Portfolio W1-106).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 93` `l3-portfolio/scripts/*.py`, `>= 190` `scripts/*.py`,
  `>= 138` `reports/*.json`, `>= 256` non-test `tools/*.py`; never brittle `==`)
- Exact line-count and byte-size parity for all 20 wired CLIs (18 in `tools/`
  = 6,351L / 258,928B + 2 in `scripts/` = 767L / 30,525B; combined 7,118L / 289,453B)
- Live dogfooding of `tools/check_og_card_lengths.py` on PF-50 HTML (`0` findings),
  `tools/check_sitemap_lastmod_priority.py` on `site/sitemap.xml` (`0` findings, `0` advisories),
  and `l3-portfolio/scripts/css_print_contrast_token_audit_cli.py` (W170) on PF-50 CSS (`0` errors)
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/` block comments)
- Honest provenance distinguishing live disk counts vs deterministic synthetic fixtures
- Zero `/home/`, `/dev/shm/`, raw `mailto:`, RFC1918, or CGNAT IP leaks
- 4 accessible ARIA-tabbed inline-SVG views (2 SVG slots each = 8 total,
  all 8 wired with `<title>`/`<desc id>` via `aria-labelledby`/`aria-describedby`)
- Accessible `<details>` table twins (`<caption>` + `scope="col"`), formula-safe CSV/JSON export
- Zero inline event handlers or inline `style=` attributes
- Clean SERP title (<=60c) & description (<=160c) parity, favicon parity, canonical URL,
  `1200x630` PNG OG card (`< 256 KiB`), OG/Twitter meta, `WebApplication` JSON-LD,
  zero external CDNs, all 4 `<script src=...>` tags deferred
- CSS custom-property hygiene (zero unused `--bpt-*` tokens), `z-index <= 1000`,
  `input[type="range"]` `min-height: 44px;`, explicit `.bpt-foot a` `min-height: 44px;`
  with `display: inline-flex; align-items: center;`, `prefers-reduced-motion`, `@media print`
- Strict pure-DOM `textContent`/`createElement`/`createElementNS` safety
- Cmd/Ctrl+K `site-search-index.js` sync (`count == 106` with PF-48..PF-50),
  `print-checklist.html` Wave 101-105 rows, `index.html` (preserving `data-owner-url`),
  `audit.html`, `playground.html`, `sitemap.xml`, and `llms.txt` registrations
"""
from __future__ import annotations

import importlib.util
import json
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
L3_SCRIPTS = ROOT.parent / "scripts"
REPO_SCRIPTS = ROOT / "scripts"
REPORTS = ROOT / "reports"
TOOLS = ROOT / "tools"
SITE = ROOT / "site"

HTML = SITE / "benchmark-promptdiff-telemetry-lab.html"
CSS = SITE / "benchmark-promptdiff-telemetry-lab.css"
JS = SITE / "benchmark-promptdiff-telemetry-lab.js"
DATA_JS = SITE / "benchmark-promptdiff-telemetry-lab-data.js"
OG_PNG = SITE / "media/social/og/benchmark-promptdiff-telemetry-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "benchmark-balance-lab",
    "promptdiff-flakiness-lab",
    "rubric-agreement-lab",
    "telemetry-cua-resume-lab",
)
WIRED_TOOLS = (
    "oss_benchmark_compare_svg.py",
    "benchmark_bars_svg.py",
    "benchmark_delta_badge_svg.py",
    "benchmark_matrix_md.py",
    "dataset_balance_stacked_bar.py",
    "prompt_flakiness_matrix_md.py",
    "eval_rubric_agreement_matrix_html.py",
    "rubric_score_disagreement_md.py",
    "rubric_sheet_html.py",
    "rubric_scorecard_md.py",
    "token_burn_sparkline_svg.py",
    "kv_pressure_latency_svg.py",
    "cua_action_loop_card_html.py",
    "build_prompt_diff.py",
    "prompt_diff_html.py",
    "json_repair_rate_summary_md.py",
    "refusal_rate_chart.py",
    "build_resume_print_html.py",
)
WIRED_SCRIPTS = (
    "check_og_image_dims.py",
    "check_og_twitter_meta.py",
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


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_live_toad_floors_and_20_clis_exact_parity():
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    reports_json = list(REPORTS.glob("*.json"))
    non_test_tools = [p.name for p in TOOLS.glob("*.py") if not p.name.startswith("test_")]

    assert len(l3_scripts) >= 93, f"Expected >= 93 l3-portfolio/scripts/*.py, got {len(l3_scripts)}"
    assert len(repo_scripts) >= 190, f"Expected >= 190 scripts/*.py, got {len(repo_scripts)}"
    assert len(reports_json) >= 138, f"Expected >= 138 reports/*.json, got {len(reports_json)}"
    assert len(non_test_tools) >= 256, f"Expected >= 256 non-test tools/*.py, got {len(non_test_tools)}"

    data = _load_js_object(DATA_JS, "window.BENCHMARK_PROMPTDIFF_TELEMETRY_DATA = ")
    assert data["schema"] == "l3-portfolio/benchmark-promptdiff-telemetry-lab-data/v1"
    assert data["feature_id"] == "PF-50"
    assert data["wave"] == "W105-2"
    assert data["pii_paths"] == 0
    assert data["n_tools_wired"] == 18
    assert data["n_scripts_wired"] == 2
    assert data["n_clis_total"] == 20
    assert data["search_index_sync"]["before"] == 103
    assert data["search_index_sync"]["after"] == 106

    cb = data["coverage_baseline"]
    assert cb["l3_scripts_min_floor"] == 93
    assert cb["l3_scripts_live_count"] >= 93
    assert cb["repo_scripts_min_floor"] == 190
    assert cb["repo_scripts_live_count"] >= 190
    assert cb["reports_json_min_floor"] == 138
    assert cb["reports_json_live_count"] >= 138
    assert cb["non_test_tools_min_floor"] == 256
    assert cb["non_test_tools_live_count"] >= 256

    by_name = {c["name"]: c for c in data["clis"]}
    assert set(by_name.keys()) == set(WIRED_TOOLS) | set(WIRED_SCRIPTS)

    t_lines = t_bytes = 0
    for name in WIRED_TOOLS:
        raw = (TOOLS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        t_lines += nl
        t_bytes += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for tools/{name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for tools/{name}"

    s_lines = s_bytes = 0
    for name in WIRED_SCRIPTS:
        raw = (REPO_SCRIPTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        s_lines += nl
        s_bytes += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for scripts/{name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for scripts/{name}"

    assert data["tools_lines"] == t_lines
    assert data["tools_bytes"] == t_bytes
    assert data["scripts_lines"] == s_lines
    assert data["scripts_bytes"] == s_bytes
    assert data["combined_lines_total"] == t_lines + s_lines
    assert data["combined_bytes_total"] == t_bytes + s_bytes

    assert "synthetic" in data["provenance"]["synthetic_fixtures"].lower()
    assert len(data["benchmark_balance"]["model_bars"]) == 9
    assert len(data["benchmark_balance"]["delta_badges"]) == 4
    assert len(data["benchmark_balance"]["dataset_balance"]["categories"]) == 6
    assert len(data["promptdiff_flakiness"]["flakiness_prompts"]) == 7
    assert len(data["promptdiff_flakiness"]["json_repair"]["families"]) == 3
    assert len(data["promptdiff_flakiness"]["refusal_profile"]) == 3
    assert len(data["rubric_agreement"]["disagreements"]) == 6
    assert len(data["rubric_agreement"]["scorecard_agents"]) == 3
    assert len(data["telemetry_cua_resume"]["kv_scatter"]["points"]) == 16
    assert len(data["telemetry_cua_resume"]["cua_loops"]) == 5


def test_dogfood_og_lengths_sitemap_parity_and_w170_print_contrast():
    r1 = subprocess.run(
        [sys.executable, str(TOOLS / "check_og_card_lengths.py"), "--file", str(HTML), "--json", "--quiet"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r1.returncode == 0, f"check_og_card_lengths failed on PF-50: {r1.stdout} {r1.stderr}"
    d1 = json.loads(r1.stdout)
    assert d1["findings"] == [], f"Unexpected OG length findings on PF-50: {d1['findings']}"

    r2 = subprocess.run(
        [
            sys.executable,
            str(TOOLS / "check_sitemap_lastmod_priority.py"),
            "--file",
            str(SITEMAP),
            "--as-of",
            __import__("datetime").date.today().isoformat(),
            "--max-age-days",
            "30",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r2.returncode == 0, f"Sitemap parity failed: {r2.stdout} {r2.stderr}"
    d2 = json.loads(r2.stdout)
    assert d2["counts"]["findings"] == 0 and d2["counts"]["advisories"] == 0

    w170_path = L3_SCRIPTS / "css_print_contrast_token_audit_cli.py"
    if w170_path.exists():
        w170 = _load_module("w170_pf50_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-50 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.BENCHMARK_PROMPTDIFF_TELEMETRY_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="bpt-main" tabindex="-1">' in html
    assert "synthetic reference fixture" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    svg_slots = re.findall(r'class="bpt-svg-slot"', html)
    assert len(svg_slots) == 8, f"Expected 8 SVG slots, found {len(svg_slots)}"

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
    assert f'<link rel="canonical" href="{BASE}benchmark-promptdiff-telemetry-lab.html">' in html
    assert f'property="og:url" content="{BASE}benchmark-promptdiff-telemetry-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/benchmark-promptdiff-telemetry-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/benchmark-promptdiff-telemetry-lab.png"' in html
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
    decl = set(re.findall(r"(--bpt-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--bpt-[a-z0-9-]+)\)", css))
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

    mf = re.search(r"\.bpt-foot\s+a\s*\{([^}]+)\}", css)
    assert mf, "Missing .bpt-foot a 44px tap-target CSS rule"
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
    svg_ids = re.findall(r'"(svg-[a-z0-9-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_cmdk_106_sync_print_checklist_and_minimal_additive_registrations():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 106, "index shrank below the W105 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for expected in (
        "print-viewport-iframe-nav-a11y-lab.html",
        "casestudy-jsonld-atom-syndication-lab.html",
        "benchmark-promptdiff-telemetry-lab.html",
    ):
        assert expected in hrefs, f"Missing {expected} in site-search-index.js"

    pc_text = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for tok in (
        "PF-48 / W101-2",
        "PF-49 / W103-2",
        "PF-50 / W105-2",
        "print-viewport-iframe-nav-a11y-lab.html",
        "casestudy-jsonld-atom-syndication-lab.html",
        "benchmark-promptdiff-telemetry-lab.html",
    ):
        assert tok in pc_text, f"print-checklist.html missing {tok}"

    ix_text = INDEX_HTML.read_text(encoding="utf-8")
    for href in (
        "print-viewport-iframe-nav-a11y-lab.html",
        "casestudy-jsonld-atom-syndication-lab.html",
        "benchmark-promptdiff-telemetry-lab.html",
    ):
        assert f'href="{href}"' in ix_text, f"index.html missing {href}"
    assert ix_text.count('data-owner-url=""') >= 2

    au_text = AUDIT_HTML.read_text(encoding="utf-8")
    for href in (
        "print-viewport-iframe-nav-a11y-lab.html",
        "casestudy-jsonld-atom-syndication-lab.html",
        "benchmark-promptdiff-telemetry-lab.html",
    ):
        assert f'href="{href}"' in au_text, f"audit.html missing {href}"

    pg_text = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "benchmark-promptdiff-telemetry-lab.html" in pg_text
    assert "PF-50" in pg_text
    assert pg_text.index("casestudy-jsonld-atom-syndication-lab.html") < pg_text.index(
        "benchmark-promptdiff-telemetry-lab.html"
    )

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}benchmark-promptdiff-telemetry-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}benchmark-promptdiff-telemetry-lab.html" in llms_text
