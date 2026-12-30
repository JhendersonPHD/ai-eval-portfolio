"""Wave 129 (PF-62) verification tests for AI-Eval Portfolio Benchmark
Seed-Fields Provenance Gate (W342), Eval Delta GFM Regression Summary (W343),
JSON-LD @type Slice Summary (W344 schema v2 / 5a040e3), SFW H3 Caption-CPS
(W813), Audio Peak/LRA Dynamics-Band (W814), Safe-Title & Transition-Pacing
Lab + Cmd/Ctrl+K 115 -> 118 Sync.

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 255` `tools/*.py`, `>= 220` inner
  `scripts/*.py`, `>= 70` `h3-clips/*.py`, explicit membership of
  `check_benchmark_seed_fields.py`, `build_eval_delta_summary_md.py`, and
  `scripts/jsonld_node_summary_cli.py`)
- Exact line-count and byte-size parity for all 7 wired CLIs (3,862 lines /
  177,295 bytes) and all 6 committed audit reports (6,756 lines / 236,655 bytes)
- Live read-only execution & parity of W342, W343, W344 schema v2 (including
  `--types` allow-list, explicit page args, and `filters` key on PF-62 itself),
  and all 4 SFW H3 CLIs (W813, W814, safe-title, transition-pacing)
- Strict PF-62 self-dogfooding against W199/W200/W201/W202/W203/W204/W339/W340/
  W341 (100% explicit heading IDs), OG dims/twitter/lengths, meta completeness,
  reading-order outline, sitemap lastmod/priority, headings, heading jumps,
  ext-link rel, CSS custom props (21/21 `--bsd-*` tokens), W170 print contrast,
  and W181/W183/W184/W198/W329 HTML5/figcaption/anchor hygiene
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/`)
- Zero `/home/`, `/dev/shm/`, `mailto:`, `tel:`, RFC1918, or CGNAT IP leaks
- Pure-DOM zero-`.innerHTML` JS, 4 ARIA tabs, 8 unique inline SVGs
  (`<title>`/`<desc id>`), accessible `<details>` table twins, formula-safe
  CSV/JSON export, `>= 44px` controls/sliders AND every footer `<a>` link,
  `@media print`, `1200x630` PNG OG card
- `Cmd/Ctrl+K` `site-search-index.js` `115 -> 118` sync covering `PF-60..PF-62`,
  `print-checklist.html` Wave 125-129 rows, `index.html` lab links + preserved
  `data-owner-url` placeholders, `audit.html` `PF-60..PF-62` links,
  `playground.html` card, `sitemap.xml`, and `llms.txt`.
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
L3 = ROOT.parent
L3_SCRIPTS = L3 / "scripts"
H3_DIR = L3 / "h3-clips"
REPO_SCRIPTS = ROOT / "scripts"
TOOLS = ROOT / "tools"
REPORTS = ROOT / "reports"
SITE = ROOT / "site"

HTML = SITE / "benchmark-seed-delta-h3-lra-pacing-lab.html"
CSS = SITE / "benchmark-seed-delta-h3-lra-pacing-lab.css"
JS = SITE / "benchmark-seed-delta-h3-lra-pacing-lab.js"
DATA_JS = SITE / "benchmark-seed-delta-h3-lra-pacing-lab-data.js"
OG_PNG = SITE / "media/social/og/benchmark-seed-delta-h3-lra-pacing-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "benchmark-seed-fields-lab",
    "eval-delta-summary-lab",
    "jsonld-slice-v2-lab",
    "h3-cps-lra-safe-pacing-lab",
)
WIRED_TOOLS = (
    "check_benchmark_seed_fields.py",
    "build_eval_delta_summary_md.py",
)
WIRED_SCRIPTS = (
    "jsonld_node_summary_cli.py",
)
WIRED_H3 = (
    "clip_caption_cps_budget_cli.py",
    "clip_audio_peak_margin_cli.py",
    "clip_aspect_safe_title_cli.py",
    "clip_transition_pacing_cli.py",
)
WIRED_REPORTS = (
    "benchmark-seed-fields-audit.json",
    "benchmark-seed-fields-audit.md",
    "eval-delta-summary-audit.json",
    "eval-delta-summary-audit.md",
    "jsonld-inventory.json",
    "jsonld-inventory.md",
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


def test_live_toad_floors_and_7_clis_plus_6_reports_exact_parity():
    tools_py = list(TOOLS.glob("*.py"))
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    h3_py = list(H3_DIR.glob("*.py"))

    assert len(tools_py) >= 255, f"Expected >= 255 tools/*.py, got {len(tools_py)}"
    assert len(repo_scripts) >= 220, f"Expected >= 220 inner scripts/*.py, got {len(repo_scripts)}"
    assert len(h3_py) >= 70, f"Expected >= 70 h3-clips/*.py, got {len(h3_py)}"

    # Explicit membership of the 3 core portfolio modules (honoring W344 dedup in 5a040e3)
    assert (TOOLS / "check_benchmark_seed_fields.py").is_file()
    assert (TOOLS / "build_eval_delta_summary_md.py").is_file()
    assert (REPO_SCRIPTS / "jsonld_node_summary_cli.py").is_file()
    assert not (TOOLS / "list_jsonld_types_md.py").exists(), "Reverted fork list_jsonld_types_md.py should not exist"

    data = _load_js_object(DATA_JS, "window.BENCHMARK_SEED_DELTA_H3_DATA = ")
    assert data["schema"] == "l3-portfolio/benchmark-seed-delta-h3-lra-pacing-lab-data/v1"
    assert data["feature_id"] == "PF-62"
    assert data["wave"] == "W129-2"
    assert data["pii_paths"] == 0
    assert data["n_clis_wired"] == 7
    assert data["n_tools_wired"] == 2
    assert data["n_scripts_wired"] == 1
    assert data["n_h3_wired"] == 4
    assert data["n_reports_wired"] == 6

    cb = data["coverage_baseline"]
    assert cb["tools_min_floor"] == 255 and cb["tools_live_count"] >= 255
    assert cb["inner_scripts_min_floor"] == 220 and cb["inner_scripts_live_count"] >= 220
    assert cb["h3_clips_min_floor"] == 70 and cb["h3_clips_live_count"] >= 70

    by_cli = {c["name"]: c for c in data["clis"]}
    assert set(by_cli.keys()) == set(WIRED_TOOLS) | set(WIRED_SCRIPTS) | set(WIRED_H3)

    tl = tb = sl = sb = hl = hb = 0
    for name in WIRED_TOOLS:
        raw = (TOOLS / name).read_bytes()
        nl, nb = len(raw.decode("utf-8").splitlines()), len(raw)
        tl += nl
        tb += nb
        assert by_cli[name]["lines"] == nl and by_cli[name]["bytes"] == nb
    for name in WIRED_SCRIPTS:
        raw = (REPO_SCRIPTS / name).read_bytes()
        nl, nb = len(raw.decode("utf-8").splitlines()), len(raw)
        sl += nl
        sb += nb
        assert by_cli[name]["lines"] == nl and by_cli[name]["bytes"] == nb
    for name in WIRED_H3:
        raw = (H3_DIR / name).read_bytes()
        nl, nb = len(raw.decode("utf-8").splitlines()), len(raw)
        hl += nl
        hb += nb
        assert by_cli[name]["lines"] == nl and by_cli[name]["bytes"] == nb

    assert data["tools_lines_total"] == tl and data["tools_bytes_total"] == tb
    assert data["scripts_lines_total"] == sl and data["scripts_bytes_total"] == sb
    assert data["h3_lines_total"] == hl and data["h3_bytes_total"] == hb
    assert data["all_clis_lines_total"] == tl + sl + hl
    assert data["all_clis_bytes_total"] == tb + sb + hb

    by_rep = {r["name"]: r for r in data["reports"]}
    assert set(by_rep.keys()) == set(WIRED_REPORTS)
    rl = rb = 0
    for name in WIRED_REPORTS:
        raw = (REPORTS / name).read_bytes()
        nl, nb = len(raw.decode("utf-8").splitlines()), len(raw)
        rl += nl
        rb += nb
        assert by_rep[name]["lines"] == nl and by_rep[name]["bytes"] == nb
    assert data["reports_lines_total"] == rl and data["reports_bytes_total"] == rb

    # Report payload parity
    r342 = json.loads((REPORTS / "benchmark-seed-fields-audit.json").read_text(encoding="utf-8"))
    assert r342["files_scanned"] == data["w342"]["report_meta"]["files_scanned"] == 231
    assert r342["manifests"] == data["w342"]["report_meta"]["manifests"] == 213
    assert r342["unparseable"] == data["w342"]["report_meta"]["unparseable"] == 2
    assert len(r342["findings"]) == data["w342"]["report_meta"]["findings_total"] == 564

    r343 = json.loads((REPORTS / "eval-delta-summary-audit.json").read_text(encoding="utf-8"))
    assert r343["counts"] == data["w343"]["report_meta"]["counts"]
    assert r343["counts"]["paired"] == 46 and r343["counts"]["regressions"] == 6 and r343["counts"]["improvements"] == 31
    assert len(data["w343"]["rows"]) == 46

    r344_v1 = json.loads((REPORTS / "jsonld-inventory.json").read_text(encoding="utf-8"))
    assert r344_v1["pages_scanned"] == data["w344"]["v1_inventory_meta"]["pages_scanned"] == 88
    assert r344_v1["nodes"] == data["w344"]["v1_inventory_meta"]["nodes"] == 132
    assert "5a040e3" in data["provenance"]["w344_dedup_note"]
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_live_readonly_execution_of_w342_w343_w344_v2_and_4_h3_clis():
    data = _load_js_object(DATA_JS, "window.BENCHMARK_SEED_DELTA_H3_DATA = ")

    # 1. W342 live execution
    r342 = subprocess.run(
        [sys.executable, str(TOOLS / "check_benchmark_seed_fields.py"), "--root", str(ROOT / "runs"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r342.returncode in (0, 1), f"W342 failed: {r342.stderr}"
    d342 = json.loads(r342.stdout)
    assert d342["schema"] == "l3-portfolio/benchmark-seed-fields/v1"
    assert d342["files_scanned"] >= 231 and d342["manifests"] >= 213

    # 2. W343 live execution
    r343 = subprocess.run(
        [
            sys.executable, str(TOOLS / "build_eval_delta_summary_md.py"),
            "--baseline", str(ROOT / "runs/text-judge-consistency/results_hosted_loose.json"),
            "--candidate", str(ROOT / "runs/text-judge-consistency/results_hosted_strict.json"),
            "--title", "hosted judge: loose vs strict",
            "--json",
        ],
        capture_output=True, text=True, check=False,
    )
    assert r343.returncode == 1, f"W343 expected rc=1 on 6 G1 regressions, got {r343.returncode}: {r343.stderr}"
    d343 = json.loads(r343.stdout)
    assert d343["schema"] == "l3-portfolio/eval-delta-summary-md/v1"
    assert d343["counts"] == data["w343"]["report_meta"]["counts"]

    # 3. W344 schema v2 live execution (full site + --types allow-list + explicit PF-62 page arg)
    r344_all = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "jsonld_node_summary_cli.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r344_all.returncode == 0, f"W344 site failed: {r344_all.stderr}"
    d344_all = json.loads(r344_all.stdout)
    assert d344_all["schema"] == "ai-eval-portfolio/jsonld-node-summary/v2"
    assert d344_all["blocks_unparseable"] == 0
    assert d344_all["pages_scanned"] >= 145
    assert d344_all["nodes"] >= 669
    assert len(d344_all["type_rollup"]) >= 26
    assert "filters" in d344_all

    r344_slice = subprocess.run(
        [
            sys.executable, str(REPO_SCRIPTS / "jsonld_node_summary_cli.py"),
            "--types", "WebApplication", "--json", HTML.name,
        ],
        capture_output=True, text=True, check=False,
    )
    assert r344_slice.returncode == 0, f"W344 slice failed: {r344_slice.stdout} {r344_slice.stderr}"
    d344_slice = json.loads(r344_slice.stdout)
    assert d344_slice["schema"] == "ai-eval-portfolio/jsonld-node-summary/v2"
    assert d344_slice["filters"]["types"] == ["WebApplication"]
    assert d344_slice["pages_scanned"] == 1
    assert d344_slice["nodes"] == 1 and d344_slice["declared"] == 1
    assert d344_slice["blocks_unparseable"] == 0

    # 4-7. SFW H3 CLIs live execution
    r_cap = subprocess.run(
        [sys.executable, str(H3_DIR / "clip_caption_cps_budget_cli.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_cap.returncode in (0, 1)
    d_cap = json.loads(r_cap.stdout)
    assert d_cap["schema"] == "l3-clip-caption-cps-budget/v1"
    assert d_cap["totals"] == data["h3"]["caption_cps"]["totals"]

    r_aud = subprocess.run(
        [sys.executable, str(H3_DIR / "clip_audio_peak_margin_cli.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_aud.returncode in (0, 1)
    d_aud = json.loads(r_aud.stdout)
    assert d_aud["schema"] == "l3-clip-audio-peak-margin/v1"
    assert d_aud["totals"] == data["h3"]["audio_lra"]["totals"]
    assert d_aud["lra"]["n_out_of_band"] == data["h3"]["audio_lra"]["lra"]["n_out_of_band"] == 4

    r_st = subprocess.run(
        [sys.executable, str(H3_DIR / "clip_aspect_safe_title_cli.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_st.returncode in (0, 1)
    d_st = json.loads(r_st.stdout)
    assert d_st["schema"] == "l3-clip-aspect-safe-title/v1"
    assert d_st["totals"] == data["h3"]["safe_title"]["totals"]

    r_tp = subprocess.run(
        [sys.executable, str(H3_DIR / "clip_transition_pacing_cli.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_tp.returncode == 0
    d_tp = json.loads(r_tp.stdout)
    assert d_tp["schema"] == "l3-clip-transition-pacing/v1"
    assert d_tp["totals"] == data["h3"]["transition_pacing"]["totals"]
    assert d_tp["seams"]["n_contiguous"] == d_tp["seams"]["n_pairs"] == 11


def test_pf62_self_dogfooding_and_site_gates():
    # Isolated directory with PF-62 HTML + CSS + OG PNG + site-search.css
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        (td / HTML.name).write_text(HTML.read_text(encoding="utf-8"), encoding="utf-8")
        (td / CSS.name).write_text(CSS.read_text(encoding="utf-8"), encoding="utf-8")
        shutil.copy2(SITE / "site-search.css", td / "site-search.css")
        og_dest = td / "media/social/og"
        og_dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(OG_PNG, og_dest / OG_PNG.name)

        for script_name, extra_args in (
            ("check_landmark_roles_unique.py", ["--strict-advisories"]),
            ("check_font_preload_parity.py", ["--strict-advisories"]),
            ("check_og_asset_declaration_parity.py", ["--strict-advisories"]),
            ("check_table_scroll_wrap.py", ["--min-cols", "4", "--strict-advisories"]),
            ("check_table_grid_semantics_cli.py", ["--strict-advisories"]),
            ("check_img_lazy_policy.py", ["--strict-advisories"]),
            ("check_button_type_attr.py", ["--strict-advisories"]),
        ):
            rr = subprocess.run(
                [sys.executable, str(REPO_SCRIPTS / script_name), "--root", str(td)] + extra_args,
                capture_output=True, text=True, check=False,
            )
            assert rr.returncode == 0, f"PF-62 failed strict {script_name}: {rr.stdout} {rr.stderr}"

        r341 = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_heading_id_anchors.py"), "--root", str(td), "--strict", "--json"],
            capture_output=True, text=True, check=False,
        )
        assert r341.returncode == 0, f"PF-62 failed strict W341: {r341.stdout} {r341.stderr}"
        d341 = json.loads(r341.stdout)
        assert d341["coverage_pct"] == 100.0 and d341["errors"] == [] and d341["advisories"] == []

        m340 = _load_module("pf62_w340_mod", REPO_SCRIPTS / "check_print_css_coverage.py")
        pay340 = m340.summarize(td)
        assert pay340["summary"]["findings"] == 0 and pay340["summary"]["clean"] is True
        assert pay340["summary"]["pages_covered"] == 1

    # OG dims, OG twitter meta, OG card lengths, meta completeness, reading order, sitemap, headings, CSS, HTML5
    r_og = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_og_image_dims.py"), "--page", HTML.name, "--strict-advisories", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_og.returncode == 0 and json.loads(r_og.stdout)["clean_strict"] is True

    r_tw = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_og_twitter_meta.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_tw.returncode == 0 and json.loads(r_tw.stdout)["clean"] is True

    r_len = subprocess.run(
        [sys.executable, str(TOOLS / "check_og_card_lengths.py"), "--file", str(HTML), "--json", "--quiet"],
        capture_output=True, text=True, check=False,
    )
    assert r_len.returncode == 0 and json.loads(r_len.stdout)["findings"] == []

    r_meta = subprocess.run(
        [sys.executable, str(TOOLS / "check_meta_completeness.py"), "--root", str(SITE), "--include", HTML.name, "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_meta.returncode == 0 and json.loads(r_meta.stdout)["violations"] == []

    r_out = subprocess.run(
        [sys.executable, str(TOOLS / "build_reading_order_outline.py"), str(HTML), "--format", "json"],
        capture_output=True, text=True, check=False,
    )
    assert r_out.returncode == 0 and json.loads(r_out.stdout)["findings"] == []

    r_sm = subprocess.run(
        [sys.executable, str(TOOLS / "check_sitemap_lastmod_priority.py"), "--file", str(SITEMAP), "--as-of", __import__("datetime").date.today().isoformat(), "--max-age-days", "30", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_sm.returncode == 0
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

    m337 = _load_module("pf62_w337_mod", REPO_SCRIPTS / "check_ext_link_rel.py")
    assert m337.audit_page(HTML, SITE)["blank"] == 0
    assert m337.summarize(SITE)["summary"]["clean"] is True

    m176 = _load_module("pf62_w176_mod", REPO_SCRIPTS / "check_css_custom_props.py")
    r176 = m176.audit(SITE, CSS.name)
    assert [f for f in r176["findings"] if CSS.name in f["declared_in"]] == []
    assert r176["advisories"] == []

    m338 = _load_module("pf62_w338_mod", REPO_SCRIPTS / "check_css_var_usage.py")
    r338 = m338.summarize(SITE)
    assert r338["summary"]["clean"] is True
    row338 = [r for r in r338["files"] if r["file"] == CSS.name][0]
    assert row338["declared"] == 21 and row338["referenced"] == 21
    assert row338["cross_file"] == 0 and row338["outside_css"] == 0 and row338["dangling"] == 0

    m181 = _load_module("pf62_w181_mod", REPO_SCRIPTS / "html_datalist_option_lint_cli.py")
    assert m181.audit_page(HTML, SITE)["findings"] == []
    m183 = _load_module("pf62_w183_mod", REPO_SCRIPTS / "html_time_datetime_iso_cli.py")
    f183, c183 = m183.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c183["time_elements"] == 1 and f183 == []
    m184 = _load_module("pf62_w184_mod", REPO_SCRIPTS / "html_output_for_binding_lint_cli.py")
    f184, c184 = m184.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c184["outputs"] == 4 and c184["form_associated"] == 4 and f184 == []

    m198 = _load_module("pf62_w198_mod", REPO_SCRIPTS / "check_figcaption_bounds.py")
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
        [sys.executable, str(REPO_SCRIPTS / "anchor_target_hygiene_cli.py"), "--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r329.returncode == 0 and json.loads(r329.stdout)["clean"] is True

    w170_path = L3_SCRIPTS / "css_print_contrast_token_audit_cli.py"
    if w170_path.exists():
        w170 = _load_module("pf62_w170_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-62 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"


def test_data_js_line_comments_and_no_leaks():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.BENCHMARK_SEED_DELTA_H3_DATA =", 1)[0].strip().splitlines()
    assert head and all(line.startswith("//") for line in head)
    assert "/*" not in raw and "*/" not in raw

    for path in (HTML, CSS, JS, DATA_JS):
        text = path.read_text(encoding="utf-8")
        assert "/home/" not in text, f"/home/ leak in {path.name}"
        assert "/dev/shm/" not in text, f"/dev/shm/ leak in {path.name}"
        assert not RFC1918_RE.search(text), f"RFC1918 IP leak in {path.name}"
        assert not CGNAT_RE.search(text), f"CGNAT IP leak in {path.name}"
        assert not MAILTO_TEL_RE.search(text), f"mailto:/tel: leak in {path.name}"


def test_html_4_aria_tabs_tables_meta_jsonld_and_css_js_contracts():
    html = HTML.read_text(encoding="utf-8")
    assert not INLINE_STYLE_RE.search(html), "Inline style= found in HTML"
    assert not INLINE_HANDLER_RE.search(html), "Inline event handler found in HTML"
    assert 'role="tablist"' in html
    assert '<main id="bsd-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    assert len(re.findall(r'class="bsd-svg-slot"', html)) == 8
    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag

    inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*application/ld\+json)[^>]*>", html, re.I)
    assert inline_scripts == []

    buttons = re.findall(r"<button\b[^>]*>", html, re.I)
    assert len(buttons) >= 30
    for btn in buttons:
        assert 'type="button"' in btn, f"Button missing type=\"button\": {btn}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) == 6
    for t in tables:
        assert "<caption>" in t and 'scope="col"' in t
    assert len(re.findall(r"<details\b[^>]*>\s*<summary>", html)) == 4
    assert len(re.findall(r'class="bsd-table-wrap"\s+tabindex="0"', html)) == 6
    assert len(re.findall(r'type="range"', html)) == 4

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert m
    ld = json.loads(m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["author"]["name"] == "Jonathon Henderson"
    assert ld["author"]["url"] == BASE
    assert ld["offers"]["price"] == "0"

    assert _png_size(OG_PNG) == (1200, 630)
    assert OG_PNG.stat().st_size < 256 * 1024

    # CSS tokens & >=44px sliders/footer links
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--bsd-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--bsd-[a-z0-9-]+)\)", css))
    assert decl == used and len(decl) == 21
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css and "size: letter;" in css
    assert "http://" not in css and "https://" not in css
    zvals = [int(z) for z in re.findall(r"z-index\s*:\s*([0-9]+)", css)]
    assert zvals and all(z <= 1000 for z in zvals)
    mr = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert mr and "min-height: 44px;" in mr.group(1)
    mf = re.search(r"\.bsd-foot\s+a\s*\{([^}]+)\}", css)
    assert mf and "min-height: 44px;" in mf.group(1) and "display: inline-flex;" in mf.group(1)

    # Pure-DOM zero-innerHTML JS contract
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
    js_urls = re.findall(r"https?://[^\s\"'<>]+", js)
    for u in js_urls:
        assert u == "http://www.w3.org/2000/svg"
    assert "textContent" in js and "createElementNS" in js
    assert "aria-labelledby" in js and "aria-describedby" in js
    svg_ids = re.findall(r'"(svg-bsd-[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_cmd_k_118_sync_print_checklist_and_hub_registrations():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    assert idx["count"] == len(idx["entries"]) >= 118
    hrefs = {e["href"] for e in idx["entries"]}
    for lab in (
        "table-wrap-grid-lazy-button-type-lab.html",
        "landmark-font-og-print-anchor-governance-lab.html",
        "benchmark-seed-delta-h3-lra-pacing-lab.html",
    ):
        assert lab in hrefs, f"Missing {lab} in site-search-index.js"

    pc = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for tok in (
        "PF-60 / W125-2", "table-wrap-grid-lazy-button-type-lab.html",
        "PF-61 / W127-2", "landmark-font-og-print-anchor-governance-lab.html",
        "PF-62 / W129-2", "benchmark-seed-delta-h3-lra-pacing-lab.html",
    ):
        assert tok in pc, f"Missing {tok} in print-checklist.html"

    idx_html = INDEX_HTML.read_text(encoding="utf-8")
    assert "data-owner-url" in idx_html, "Owner placeholder data-owner-url must be preserved in index.html"
    for lab in (
        "table-wrap-grid-lazy-button-type-lab.html",
        "landmark-font-og-print-anchor-governance-lab.html",
        "benchmark-seed-delta-h3-lra-pacing-lab.html",
    ):
        assert lab in idx_html, f"Missing {lab} link in index.html"

    audit_html = AUDIT_HTML.read_text(encoding="utf-8")
    for lab in (
        "table-wrap-grid-lazy-button-type-lab.html",
        "landmark-font-og-print-anchor-governance-lab.html",
        "benchmark-seed-delta-h3-lra-pacing-lab.html",
    ):
        assert lab in audit_html, f"Missing {lab} link in audit.html"

    pg_html = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "benchmark-seed-delta-h3-lra-pacing-lab.html" in pg_html and "PF-62" in pg_html

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}benchmark-seed-delta-h3-lra-pacing-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}benchmark-seed-delta-h3-lra-pacing-lab.html" in llms_text
