"""Wave 123 (PF-59) verification tests for AI-Eval Portfolio Eval Cost-Pareto,
Leaderboard CI-Tiebreak, Prompt-Placeholder Audit (>= 103 = 100% Outer Scripts)
& SFW H3 Clip Bitrate/FPS/Keyframe/Poster-Alt/Slug Telemetry Lab + Cmd/Ctrl+K
112 -> 115 Sync.

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 103` outer `l3-portfolio/scripts/*.py`,
  `>= 211` inner `scripts/*.py`, `>= 256` `tools/*.py`, `>= 70` `h3-clips/*.py`;
  never brittle `==`)
- Exact line-count and byte-size parity for all 8 wired CLIs (3 outer scripts +
  5 SFW H3 clip scripts = 2,784 lines / 123,400 bytes) and committed H3 report
  `H3-CLIP-BITRATE-KEYFRAME-2026-12-25.{json,md}`
- Live read-only execution / parity verification of all 8 CLIs against the
  local `runs/` and `h3-clips/output/` trees
- Live dogfooding of `check_og_image_dims.py`, `check_og_twitter_meta.py`,
  `check_og_card_lengths.py`, `check_meta_completeness.py`,
  `build_reading_order_outline.py`, `check_sitemap_lastmod_priority.py`,
  `check_a11y_headings.py`, `check_heading_jump_report.py`,
  `check_ext_link_rel.py`, `check_css_custom_props.py`, `check_css_var_usage.py`,
  W170 print contrast, W181/W183/W184/W198/W329 HTML5/figcaption/anchor hygiene
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/`)
- Zero `/home/`, `/dev/shm/`, `mailto:`, `tel:`, RFC1918, or CGNAT IP leaks
- 4 ARIA-tabbed inline-SVG views (8 wired SVGs with `<title>`/`<desc id>`),
  accessible `<details>` table twins, formula-safe CSV/JSON export, `>= 44px`
  controls/sliders/footer `<a>` links, `21/21` `--ept-*` tokens, `@media print`
- `Cmd/Ctrl+K` `site-search-index.js` `112 -> 115` sync covering PF-57..PF-59,
  `print-checklist.html` Wave 119-123 rows, `index.html` links + preserved
  `data-owner-url` placeholders, `audit.html`, `playground.html`, `sitemap.xml`,
  and `llms.txt`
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
L3 = ROOT.parent
L3_SCRIPTS = L3 / "scripts"
H3_DIR = L3 / "h3-clips"
H3_REPORTS = H3_DIR / "reports"
REPO_SCRIPTS = ROOT / "scripts"
TOOLS = ROOT / "tools"
SITE = ROOT / "site"

HTML = SITE / "eval-pareto-ci-tiebreak-h3-telemetry-lab.html"
CSS = SITE / "eval-pareto-ci-tiebreak-h3-telemetry-lab.css"
JS = SITE / "eval-pareto-ci-tiebreak-h3-telemetry-lab.js"
DATA_JS = SITE / "eval-pareto-ci-tiebreak-h3-telemetry-lab-data.js"
OG_PNG = SITE / "media/social/og/eval-pareto-ci-tiebreak-h3-telemetry-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "eval-cost-pareto-lab",
    "leaderboard-ci-tiebreak-lab",
    "prompt-placeholder-audit-lab",
    "h3-clip-telemetry-lab",
)
OUTER_SCRIPTS = (
    "eval_cost_pareto_cli.py",
    "eval_leaderboard_ci_tiebreak_cli.py",
    "eval_prompt_placeholder_audit_cli.py",
)
H3_SCRIPTS = (
    "h3_clip_bitrate_keyframe_cli.py",
    "clip_bitrate_variance_cli.py",
    "clip_fps_consistency_summary_cli.py",
    "clip_poster_alt_text_cli.py",
    "clip_asset_slug_hygiene_cli.py",
)

RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)
CGNAT_RE = re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b")
MAILTO_TEL_RE = re.compile(r"(?:mailto:|tel:)[^\s\"'<>]+", re.I)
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


def test_live_toad_floors_and_8_wired_clis_exact_parity():
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    tools_py = list(TOOLS.glob("*.py"))
    h3_py = list(H3_DIR.glob("*.py"))

    assert len(l3_scripts) >= 103, f"Expected >= 103 outer scripts/*.py, got {len(l3_scripts)}"
    assert len(repo_scripts) >= 211, f"Expected >= 211 inner scripts/*.py, got {len(repo_scripts)}"
    assert len(tools_py) >= 256, f"Expected >= 256 tools/*.py, got {len(tools_py)}"
    assert len(h3_py) >= 70, f"Expected >= 70 h3-clips/*.py, got {len(h3_py)}"

    data = _load_js_object(DATA_JS, "window.EVAL_PARETO_CI_TIEBREAK_H3_DATA = ")
    assert data["schema"] == "l3-portfolio/eval-pareto-ci-tiebreak-h3-telemetry-lab-data/v1"
    assert data["feature_id"] == "PF-59"
    assert data["wave"] == "W123-2"
    assert data["pii_paths"] == 0
    assert data["n_scripts_wired"] == 8
    assert data["outer_scripts_wired"] == 3
    assert data["h3_scripts_wired"] == 5

    cb = data["coverage_baseline"]
    assert cb["outer_scripts_min_floor"] == 103
    assert cb["outer_scripts_live_count"] >= 103
    assert cb["inner_scripts_min_floor"] == 211
    assert cb["inner_scripts_live_count"] >= 211
    assert cb["tools_min_floor"] == 256
    assert cb["tools_live_count"] >= 256

    by_name = {c["name"]: c for c in data["clis"]}
    assert set(by_name.keys()) == set(OUTER_SCRIPTS) | set(H3_SCRIPTS)

    outer_l = outer_b = h3_l = h3_b = 0
    for name in OUTER_SCRIPTS:
        raw = (L3_SCRIPTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        outer_l += nl
        outer_b += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for l3-portfolio/scripts/{name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for l3-portfolio/scripts/{name}"

    for name in H3_SCRIPTS:
        raw = (H3_DIR / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        h3_l += nl
        h3_b += nb
        assert by_name[name]["lines"] == nl, f"Line mismatch for h3-clips/{name}"
        assert by_name[name]["bytes"] == nb, f"Byte mismatch for h3-clips/{name}"

    assert data["outer_lines_total"] == outer_l
    assert data["outer_bytes_total"] == outer_b
    assert data["h3_lines_total"] == h3_l
    assert data["h3_bytes_total"] == h3_b
    assert data["scripts_lines_total"] == outer_l + h3_l
    assert data["scripts_bytes_total"] == outer_b + h3_b

    rep_json = H3_REPORTS / "H3-CLIP-BITRATE-KEYFRAME-2026-12-25.json"
    rep_md = H3_REPORTS / "H3-CLIP-BITRATE-KEYFRAME-2026-12-25.md"
    assert rep_json.is_file() and rep_md.is_file()
    rj = json.loads(rep_json.read_text(encoding="utf-8"))
    assert rj["summary"] == {"sidecars": 10, "errors": 19, "warnings": 10, "clean": 0}
    kr = data["h3"]["keyframe_report"]
    assert kr["sidecars"] == 10 and kr["errors"] == 19 and kr["warnings"] == 10 and kr["clean"] == 0
    assert len(kr["rows"]) == 10
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_live_readonly_execution_of_outer_and_h3_clis():
    data = _load_js_object(DATA_JS, "window.EVAL_PARETO_CI_TIEBREAK_H3_DATA = ")

    # 1. W333 eval_cost_pareto_cli
    m_par = _load_module("pf59_w333_mod", L3_SCRIPTS / "eval_cost_pareto_cli.py")
    jsonl_files = sorted(p for p in (ROOT / "runs").rglob("*.jsonl") if p.is_file())
    pay_par = m_par.build_payload(jsonl_files, None, None, None, 4)
    assert pay_par["meta"]["basis"] == "tokens"
    assert pay_par["frontier"] == ["production_oneline"]
    assert len(pay_par["dominated"]) == 4

    # 2. W332 eval_leaderboard_ci_tiebreak_cli
    m_lb = _load_module("pf59_w332_mod", L3_SCRIPTS / "eval_leaderboard_ci_tiebreak_cli.py")
    pay_lb = m_lb.build_payload(L3, [], ROOT / "runs", None, m_lb.Z95, 4)
    assert pay_lb["meta"]["rows_usable"] >= 18
    assert len(pay_lb["metrics"]) >= 8

    # 3. W334 eval_prompt_placeholder_audit_cli
    r_ph = subprocess.run(
        [sys.executable, str(L3_SCRIPTS / "eval_prompt_placeholder_audit_cli.py"), "--scan", str(ROOT / "runs")],
        capture_output=True, text=True, check=False,
    )
    assert r_ph.returncode in (0, 1), f"W334 unexpected rc={r_ph.returncode}: {r_ph.stderr}"
    assert "l3-portfolio/eval-prompt-placeholder-audit/v1" in r_ph.stdout

    # 4-8. SFW H3 CLIs
    r_fps = subprocess.run(
        [sys.executable, str(H3_DIR / "clip_fps_consistency_summary_cli.py"), "--dir", str(H3_DIR / "output"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_fps.returncode == 0, f"H3 FPS consistency failed: {r_fps.stdout} {r_fps.stderr}"
    d_fps = json.loads(r_fps.stdout)
    assert d_fps["counts"]["families"] == data["h3"]["fps_summary"]["families"]
    assert d_fps["counts"]["mixed_rate_reels"] == 0

    r_bv = subprocess.run(
        [sys.executable, str(H3_DIR / "clip_bitrate_variance_cli.py"), "--dir", str(H3_DIR / "output"), "--all-reports", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_bv.returncode in (0, 2)
    d_bv = json.loads(r_bv.stdout)
    assert d_bv["counts"]["reports"] == 16
    assert d_bv["counts"]["over_target"] == 7 and d_bv["counts"]["under_target"] == 3

    r_alt = subprocess.run(
        [sys.executable, str(H3_DIR / "clip_poster_alt_text_cli.py"), "--manifest", str(H3_DIR / "output/mfqa_gallery.json"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_alt.returncode in (0, 2)
    d_alt = json.loads(r_alt.stdout)
    assert d_alt["counts"]["items"] == 16

    r_slug = subprocess.run(
        [sys.executable, str(H3_DIR / "clip_asset_slug_hygiene_cli.py"), "--listing", str(H3_DIR / "output/mfqa_gallery.json"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_slug.returncode in (0, 1)
    d_slug = json.loads(r_slug.stdout)
    assert d_slug["counts"]["names"] == 16 and d_slug["counts"]["violation"] == 0

    r_kf = subprocess.run(
        [sys.executable, str(H3_DIR / "h3_clip_bitrate_keyframe_cli.py"), "--dir", str(H3_DIR / "output"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_kf.returncode in (0, 1)
    d_kf = json.loads(r_kf.stdout)
    assert d_kf["summary"]["sidecars"] == 10 and d_kf["summary"]["errors"] == 19


def test_dogfood_og_meta_a11y_outline_sitemap_css_and_html5_gates():
    r_og = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_og_image_dims.py"),
         "--page", HTML.name, "--strict-advisories", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_og.returncode == 0, f"check_og_image_dims failed: {r_og.stdout} {r_og.stderr}"
    assert json.loads(r_og.stdout)["clean_strict"] is True

    r_tw = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_og_twitter_meta.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_tw.returncode == 0, f"check_og_twitter_meta failed: {r_tw.stdout} {r_tw.stderr}"
    assert json.loads(r_tw.stdout)["clean"] is True

    r_len = subprocess.run(
        [sys.executable, str(TOOLS / "check_og_card_lengths.py"), "--file", str(HTML), "--json", "--quiet"],
        capture_output=True, text=True, check=False,
    )
    assert r_len.returncode == 0, f"check_og_card_lengths failed: {r_len.stdout} {r_len.stderr}"
    assert json.loads(r_len.stdout)["findings"] == []

    r_meta = subprocess.run(
        [sys.executable, str(TOOLS / "check_meta_completeness.py"), "--root", str(SITE), "--include", HTML.name, "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_meta.returncode == 0, f"check_meta_completeness failed: {r_meta.stdout} {r_meta.stderr}"
    assert json.loads(r_meta.stdout)["violations"] == []

    r_out = subprocess.run(
        [sys.executable, str(TOOLS / "build_reading_order_outline.py"), str(HTML), "--format", "json"],
        capture_output=True, text=True, check=False,
    )
    assert r_out.returncode == 0, f"build_reading_order_outline failed: {r_out.stdout} {r_out.stderr}"
    assert json.loads(r_out.stdout)["findings"] == []

    r_sm = subprocess.run(
        [
            sys.executable, str(TOOLS / "check_sitemap_lastmod_priority.py"),
            "--file", str(SITEMAP), "--as-of", __import__("datetime").date.today().isoformat(), "--max-age-days", "30", "--json",
        ],
        capture_output=True, text=True, check=False,
    )
    assert r_sm.returncode == 0, f"Sitemap parity failed: {r_sm.stdout} {r_sm.stderr}"
    d_sm = json.loads(r_sm.stdout)
    assert d_sm["counts"]["findings"] == 0 and d_sm["counts"]["advisories"] == 0

    r_h = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_a11y_headings.py"), "--files", str(HTML), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_h.returncode == 0 and json.loads(r_h.stdout)["violation_count"] == 0

    r335 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_heading_jump_report.py"), "--files", str(HTML), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r335.returncode == 0
    d335 = json.loads(r335.stdout)
    assert d335["meta"]["jumps"] == 0 and d335["meta"]["no_h1_files"] == 0

    m337 = _load_module("pf59_w337_mod", REPO_SCRIPTS / "check_ext_link_rel.py")
    assert m337.audit_page(HTML, SITE)["blank"] == 0
    assert m337.summarize(SITE)["summary"]["clean"] is True

    m176 = _load_module("pf59_w176_mod", REPO_SCRIPTS / "check_css_custom_props.py")
    r176 = m176.audit(SITE, CSS.name)
    assert [f for f in r176["findings"] if CSS.name in f["declared_in"]] == []
    assert r176["advisories"] == []

    m338 = _load_module("pf59_w338_mod", REPO_SCRIPTS / "check_css_var_usage.py")
    r338 = m338.summarize(SITE)
    assert r338["summary"]["clean"] is True
    row338 = [r for r in r338["files"] if r["file"] == CSS.name][0]
    assert row338["declared"] == 21 and row338["referenced"] == 21
    assert row338["cross_file"] == 0 and row338["outside_css"] == 0 and row338["dangling"] == 0

    m181 = _load_module("pf59_w181_mod", REPO_SCRIPTS / "html_datalist_option_lint_cli.py")
    assert m181.audit_page(HTML, SITE)["findings"] == []
    m183 = _load_module("pf59_w183_mod", REPO_SCRIPTS / "html_time_datetime_iso_cli.py")
    f183, c183 = m183.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c183["time_elements"] == 1 and f183 == []
    m184 = _load_module("pf59_w184_mod", REPO_SCRIPTS / "html_output_for_binding_lint_cli.py")
    f184, c184 = m184.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c184["outputs"] == 4 and c184["form_associated"] == 4 and f184 == []

    m198 = _load_module("pf59_w198_mod", REPO_SCRIPTS / "check_figcaption_bounds.py")
    col = m198.Collector()
    col.feed(HTML.read_text(encoding="utf-8"))
    col.close()
    assert len(col.figures) == 8 and len(col.captions) == 8
    seen_caps: set[str] = set()
    for cap in col.captions:
        txt = m198.normalise("".join(cap["chunks"]))
        assert 20 <= len(txt) <= 300, f"Figcaption length out of bounds ({len(txt)}c): {txt}"
        assert m198.glued_boundaries(cap["chunks"]) == [], f"C1 glued words: {cap['chunks']}"
        assert txt not in seen_caps, f"Duplicate caption: {txt}"
        seen_caps.add(txt)

    r329 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "anchor_target_hygiene_cli.py"),
         "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r329.returncode == 0 and json.loads(r329.stdout)["clean"] is True

    w170_path = L3_SCRIPTS / "css_print_contrast_token_audit_cli.py"
    if w170_path.exists():
        w170 = _load_module("pf59_w170_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-59 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.EVAL_PARETO_CI_TIEBREAK_H3_DATA =", 1)[0].strip().splitlines()
    assert head and all(line.startswith("//") for line in head)
    assert "/*" not in raw and "*/" not in raw


def test_no_leaked_paths_mailto_tel_or_private_ips():
    for path in (HTML, CSS, JS, DATA_JS):
        text = path.read_text(encoding="utf-8")
        assert "/home/" not in text, f"/home/ leak in {path.name}"
        assert "/dev/shm/" not in text, f"/dev/shm/ leak in {path.name}"
        assert not RFC1918_RE.search(text), f"RFC1918 IP leak in {path.name}"
        assert not CGNAT_RE.search(text), f"CGNAT IP leak in {path.name}"
        assert not MAILTO_TEL_RE.search(text), f"mailto:/tel: leak in {path.name}"


def test_html_aria_tabs_tables_meta_jsonld_and_zero_inline():
    html = HTML.read_text(encoding="utf-8")
    assert not INLINE_STYLE_RE.search(html), "Inline style= found in HTML"
    assert not INLINE_HANDLER_RE.search(html), "Inline event handler found in HTML"
    assert 'role="tablist"' in html
    assert '<main id="ept-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    assert len(re.findall(r'class="ept-svg-slot"', html)) == 8
    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag, f"Script missing defer: {tag}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 6
    for t in tables:
        assert "<caption>" in t and 'scope="col"' in t

    assert len(re.findall(r"<details\b[^>]*>\s*<summary>", html)) == 4

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert f'<link rel="canonical" href="{BASE}eval-pareto-ci-tiebreak-h3-telemetry-lab.html">' in html
    assert f'property="og:url" content="{BASE}eval-pareto-ci-tiebreak-h3-telemetry-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/eval-pareto-ci-tiebreak-h3-telemetry-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/eval-pareto-ci-tiebreak-h3-telemetry-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert len(re.findall(r'type="range"', html)) == 4

    tm = re.search(r"<title>(.*?)</title>", html)
    assert tm
    title_plain = tm.group(1).replace("&amp;", "&")
    assert 15 <= len(title_plain) <= 60, f"Title length out of bounds: {len(title_plain)}"
    dm = re.search(r'<meta name="description" content="([^"]+)"', html)
    ogdm = re.search(r'<meta property="og:description" content="([^"]+)"', html)
    assert dm and ogdm and dm.group(1) == ogdm.group(1)
    desc_plain = dm.group(1).replace("&amp;", "&").replace("&gt;", ">")
    assert 50 <= len(desc_plain) <= 160, f"Description length out of bounds: {len(desc_plain)}"

    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert m
    ld = json.loads(m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["author"]["name"] == "Jonathon Henderson"
    assert ld["author"]["url"] == BASE
    assert ld["offers"]["price"] == "0"

    assert _png_size(OG_PNG) == (1200, 630)
    assert OG_PNG.stat().st_size < 256 * 1024


def test_css_tokens_44px_sliders_footer_links_zindex_and_print_brief():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--ept-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--ept-[a-z0-9-]+)\)", css))
    assert decl == used, f"Unused={sorted(decl - used)} Undeclared={sorted(used - decl)}"
    assert len(decl) == 21
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css
    assert "size: letter;" in css
    assert "http://" not in css and "https://" not in css

    zvals = [int(z) for z in re.findall(r"z-index\s*:\s*([0-9]+)", css)]
    assert zvals and all(z <= 1000 for z in zvals)

    m = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m and "min-height: 44px;" in m.group(1)

    mf = re.search(r"\.ept-foot\s+a\s*\{([^}]+)\}", css)
    assert mf
    assert "min-height: 44px;" in mf.group(1)
    assert "display: inline-flex;" in mf.group(1)
    assert "align-items: center;" in mf.group(1)


def test_js_strict_textcontent_svg_a11y_and_formula_safe_csv():
    forbidden = (
        "inner" + "HTML",
        "outer" + "HTML",
        "insertAdjacent" + "HTML",
        "document." + "write",
        "ev" + "al(",
        "new " + "Function",
        ".style.",
        'setAttribute("style"',
    )
    for path in (HTML, CSS, JS, DATA_JS):
        assert ("inner" + "HTML") not in path.read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8")
    for tok in forbidden:
        assert tok not in js, f"Forbidden JS pattern: {tok}"
    urls = re.findall(r"https?://[^\s\"'<>]+", js)
    for u in urls:
        assert u == "http://www.w3.org/2000/svg", f"Unexpected external URL in JS: {u}"
    assert "textContent" in js and "createElementNS" in js
    assert "aria-labelledby" in js and "aria-describedby" in js
    svg_ids = re.findall(r'"(svg-ept-[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_cmd_k_115_sync_print_checklist_and_hub_registrations():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    # The index is append-only; later waves add entries, so an exact total
    # here is a snapshot that breaks unrelated work. Floor + self-consistency.
    assert idx["count"] == len(idx["entries"])
    assert idx["count"] >= 115, "index shrank below the W123 baseline"
    hrefs = {e["href"] for e in idx["entries"]}
    for expected in (
        "picture-svg-srcset-figcaption-a11y-lab.html",
        "og-jsonld-webvitals-rel-heading-css-lab.html",
        "eval-pareto-ci-tiebreak-h3-telemetry-lab.html",
    ):
        assert expected in hrefs, f"Missing {expected} from site-search-index.js"

    pc = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for lab in (
        "PF-57 / W119-2",
        "PF-58 / W121-2",
        "PF-59 / W123-2",
        "picture-svg-srcset-figcaption-a11y-lab.html",
        "og-jsonld-webvitals-rel-heading-css-lab.html",
        "eval-pareto-ci-tiebreak-h3-telemetry-lab.html",
    ):
        assert lab in pc, f"Missing {lab} in print-checklist.html"

    idx_html = INDEX_HTML.read_text(encoding="utf-8")
    assert idx_html.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in idx_html
    for href in (
        "picture-svg-srcset-figcaption-a11y-lab.html",
        "og-jsonld-webvitals-rel-heading-css-lab.html",
        "eval-pareto-ci-tiebreak-h3-telemetry-lab.html",
    ):
        assert f'href="{href}"' in idx_html

    au_html = AUDIT_HTML.read_text(encoding="utf-8")
    for href in (
        "picture-svg-srcset-figcaption-a11y-lab.html",
        "og-jsonld-webvitals-rel-heading-css-lab.html",
        "eval-pareto-ci-tiebreak-h3-telemetry-lab.html",
    ):
        assert f'href="{href}"' in au_html

    pg_html = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "eval-pareto-ci-tiebreak-h3-telemetry-lab.html" in pg_html
    assert "PF-59" in pg_html

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}eval-pareto-ci-tiebreak-h3-telemetry-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}eval-pareto-ci-tiebreak-h3-telemetry-lab.html" in llms_text
