"""Wave 127 (PF-61) verification tests for AI-Eval Portfolio ARIA Landmark-Role
Uniqueness (W202), @font-face Preload Parity (W203), Per-Asset og:image
Declaration Parity (W204), Print-CSS Coverage Ledger (W340) & Heading
Anchor-Space Audit (W341) Site Governance Lab (>= 220 = 100% Inner Scripts!).

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 220` inner `scripts/*.py`, `>= 259` `tools/*.py`,
  `>= 103` outer `l3-portfolio/scripts/*.py`; never brittle `==`)
- Exact line-count and byte-size parity for all 5 core CLIs (2,854 lines /
  124,045 bytes), all 7 wired CLIs (3,621 lines / 154,570 bytes), and all 8
  committed W202-W204 & heading-anchor-audit reports (18,731 lines / 787,321 bytes)
- Live read-only execution / parity verification of W202, W203, W204, W340,
  W341, check_og_image_dims, and check_og_twitter_meta — including strict PF-61
  self-dogfooding (0 W202 E1/A1/A2, 0 W203 E1/E2/F1/F2/A1/A2, 0 W204 E1/E2/A1/A2,
  0 W340 P1/P2/A1/A2/A3, and 100.0% explicit heading IDs on W341 --strict!)
- Live dogfooding of OG card lengths, meta completeness, reading-order outline,
  sitemap lastmod/priority, headings, heading jumps, external-link rel, CSS
  custom props (21/21 `--lfp-*` tokens), W170 print contrast, W181/W183/W184/W198/
  W199/W200/W201/W329/W339
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/`)
- Zero `/home/`, `/dev/shm/`, `mailto:`, `tel:`, RFC1918, or CGNAT IP leaks
- Pure-DOM zero-`.innerHTML` JS, 5 ARIA tabs, 10 inline SVGs with `<title>`/`<desc id>`,
  accessible `<details>` table twins, formula-safe CSV/JSON export, `>= 44px`
  controls/sliders/footer `<a>` links, `@media print`, and `playground.html`,
  `sitemap.xml`, `llms.txt` registrations.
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
REPO_SCRIPTS = ROOT / "scripts"
TOOLS = ROOT / "tools"
REPORTS = ROOT / "reports"
SITE = ROOT / "site"

HTML = SITE / "landmark-font-og-print-anchor-governance-lab.html"
CSS = SITE / "landmark-font-og-print-anchor-governance-lab.css"
JS = SITE / "landmark-font-og-print-anchor-governance-lab.js"
DATA_JS = SITE / "landmark-font-og-print-anchor-governance-lab-data.js"
OG_PNG = SITE / "media/social/og/landmark-font-og-print-anchor-governance-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "landmark-roles-unique-lab",
    "font-preload-parity-lab",
    "og-asset-parity-lab",
    "print-css-coverage-lab",
    "heading-anchor-space-lab",
)
CORE_SCRIPTS = (
    "check_landmark_roles_unique.py",
    "check_font_preload_parity.py",
    "check_og_asset_declaration_parity.py",
    "check_print_css_coverage.py",
    "check_heading_id_anchors.py",
)
WIRED_SCRIPTS = CORE_SCRIPTS + (
    "check_og_image_dims.py",
    "check_og_twitter_meta.py",
)
WIRED_REPORTS = (
    "W202-LANDMARK-ROLES-UNIQUE-2026-12-26.json",
    "W202-LANDMARK-ROLES-UNIQUE-2026-12-26.md",
    "W203-FONT-PRELOAD-PARITY-2026-12-26.json",
    "W203-FONT-PRELOAD-PARITY-2026-12-26.md",
    "W204-OG-ASSET-PARITY-2026-12-26.json",
    "W204-OG-ASSET-PARITY-2026-12-26.md",
    "heading-anchor-audit.json",
    "heading-anchor-audit.md",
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


def test_live_toad_floors_and_7_clis_plus_8_reports_exact_parity():
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    tools_py = list(TOOLS.glob("*.py"))
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))

    assert len(repo_scripts) >= 220, f"Expected >= 220 inner scripts/*.py, got {len(repo_scripts)}"
    assert len(tools_py) >= 259, f"Expected >= 259 tools/*.py, got {len(tools_py)}"
    assert len(l3_scripts) >= 103, f"Expected >= 103 outer scripts/*.py, got {len(l3_scripts)}"

    data = _load_js_object(DATA_JS, "window.LANDMARK_FONT_OG_PRINT_ANCHOR_DATA = ")
    assert data["schema"] == "l3-portfolio/landmark-font-og-print-anchor-governance-lab-data/v1"
    assert data["feature_id"] == "PF-61"
    assert data["wave"] == "W127-2"
    assert data["pii_paths"] == 0
    assert data["n_core_scripts_wired"] == 5
    assert data["n_scripts_wired"] == 7
    assert data["n_reports_wired"] == 8

    cb = data["coverage_baseline"]
    assert cb["inner_scripts_min_floor"] == 220 and cb["inner_scripts_live_count"] >= 220
    assert cb["tools_min_floor"] == 259 and cb["tools_live_count"] >= 259
    assert cb["outer_scripts_min_floor"] == 103 and cb["outer_scripts_live_count"] >= 103

    by_script = {c["name"]: c for c in data["clis"]}
    assert set(by_script.keys()) == set(WIRED_SCRIPTS)
    sl = sb = cl = cb_bytes = 0
    for name in WIRED_SCRIPTS:
        raw = (REPO_SCRIPTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        sl += nl
        sb += nb
        if name in CORE_SCRIPTS:
            cl += nl
            cb_bytes += nb
        assert by_script[name]["lines"] == nl, f"Line mismatch for scripts/{name}"
        assert by_script[name]["bytes"] == nb, f"Byte mismatch for scripts/{name}"
    assert data["core_scripts_lines_total"] == cl == 2854
    assert data["core_scripts_bytes_total"] == cb_bytes == 124045
    assert data["scripts_lines_total"] == sl
    assert data["scripts_bytes_total"] == sb

    by_rep = {r["name"]: r for r in data["reports"]}
    assert set(by_rep.keys()) == set(WIRED_REPORTS)
    rl = rb = 0
    for name in WIRED_REPORTS:
        raw = (REPORTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        rl += nl
        rb += nb
        assert by_rep[name]["lines"] == nl, f"Line mismatch for reports/{name}"
        assert by_rep[name]["bytes"] == nb, f"Byte mismatch for reports/{name}"
    assert data["reports_lines_total"] == rl
    assert data["reports_bytes_total"] == rb

    r202 = json.loads((REPORTS / "W202-LANDMARK-ROLES-UNIQUE-2026-12-26.json").read_text(encoding="utf-8"))
    assert r202["census"]["files_scanned"] == data["w202"]["report_meta"]["files_scanned_report"] == 141
    assert r202["census"]["landmarks_total"] == 873 and r202["census"]["landmarks_judged"] == 678
    assert r202["census"]["pages_with_repeated_role"] == 40
    assert r202["errors"] == 0 and r202["advisories"] == 0 and r202["rc"] == 0

    r203 = json.loads((REPORTS / "W203-FONT-PRELOAD-PARITY-2026-12-26.json").read_text(encoding="utf-8"))
    assert r203["census"]["css_files_scanned"] == 78 and r203["census"]["html_files_scanned"] == 141
    assert r203["census"]["font_faces_total"] == 0 and r203["census"]["preload_font_tags"] == 0
    assert r203["errors"] == 0 and r203["advisories"] == 0 and r203["rc"] == 0

    r204 = json.loads((REPORTS / "W204-OG-ASSET-PARITY-2026-12-26.json").read_text(encoding="utf-8"))
    assert r204["census"]["pages_scanned"] == 142 and r204["census"]["og_image_instances"] == 142
    assert r204["assets"]["total_local"] == 97 and r204["assets"]["reused_ge2_pages"] == 9
    assert r204["assets"]["sniff_known"] == 70 and r204["rc"] == 0
    assert len(data["w204"]["reused_assets"]) == 9

    r341 = json.loads((REPORTS / "heading-anchor-audit.json").read_text(encoding="utf-8"))
    assert r341["pages"] == 141 and r341["headings"] == 1988 and r341["explicit_ids"] == 115
    assert r341["coverage_pct"] == 5.8
    assert r341["by_rule"] == {"A1": 1873, "A2": 6}
    assert len(data["w341"]["a2_collisions"]) == 6
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_live_readonly_execution_and_pf61_self_dogfooding():
    # Isolated directory with PF-61 HTML + CSS + OG PNG + site-search.css
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        (td / HTML.name).write_text(HTML.read_text(encoding="utf-8"), encoding="utf-8")
        (td / CSS.name).write_text(CSS.read_text(encoding="utf-8"), encoding="utf-8")
        shutil.copy2(SITE / "site-search.css", td / "site-search.css")
        og_dest = td / "media/social/og"
        og_dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(OG_PNG, og_dest / OG_PNG.name)

        # 1. W202 strict self-dogfooding (0 E1, 0 A1, 0 A2)
        r202 = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_landmark_roles_unique.py"),
             "--root", str(td), "--strict-advisories"],
            capture_output=True, text=True, check=False,
        )
        assert r202.returncode == 0, f"PF-61 failed strict W202: {r202.stdout} {r202.stderr}"

        # 2. W203 strict self-dogfooding (0 E1/E2/F1/F2/A1/A2)
        r203 = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_font_preload_parity.py"),
             "--root", str(td), "--strict-advisories"],
            capture_output=True, text=True, check=False,
        )
        assert r203.returncode == 0, f"PF-61 failed strict W203: {r203.stdout} {r203.stderr}"

        # 3. W204 strict self-dogfooding (0 E1/E2/A1/A2, magic PNG matches og:image:type=image/png)
        r204 = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_og_asset_declaration_parity.py"),
             "--root", str(td), "--strict-advisories"],
            capture_output=True, text=True, check=False,
        )
        assert r204.returncode == 0, f"PF-61 failed strict W204: {r204.stdout} {r204.stderr}"

        # 4. W340 print-CSS coverage self-dogfooding (0 P1, 0 P2, 0 A1/A2/A3)
        m340 = _load_module("pf61_w340_mod", REPO_SCRIPTS / "check_print_css_coverage.py")
        pay340_self = m340.summarize(td)
        assert pay340_self["summary"]["findings"] == 0 and pay340_self["summary"]["clean"] is True
        assert pay340_self["summary"]["pages_covered"] == 1
        assert pay340_self["summary"]["by_advisory"].get("A1_orphan_print_sheet", 0) == 0
        assert pay340_self["summary"]["by_advisory"].get("A2_dead_media_sheet", 0) == 0
        assert pay340_self["summary"]["by_advisory"].get("A3_missing_sheet_link", 0) == 0

        # 5. W341 strict self-dogfooding (100.0% explicit heading IDs, 0 E1/E2/A1/A2/A3!)
        r341 = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_heading_id_anchors.py"),
             "--root", str(td), "--strict", "--json"],
            capture_output=True, text=True, check=False,
        )
        assert r341.returncode == 0, f"PF-61 failed strict W341: {r341.stdout} {r341.stderr}"
        d341_self = json.loads(r341.stdout)
        assert d341_self["coverage_pct"] == 100.0
        assert d341_self["errors"] == [] and d341_self["advisories"] == []

        # Also dogfood PF-60 gates on PF-61 (W199/W339/W200/W201)
        for script_name, extra_args in (
            ("check_table_scroll_wrap.py", ["--min-cols", "4", "--strict-advisories"]),
            ("check_table_grid_semantics_cli.py", ["--strict-advisories"]),
            ("check_img_lazy_policy.py", ["--strict-advisories"]),
            ("check_button_type_attr.py", ["--strict-advisories"]),
        ):
            rr = subprocess.run(
                [sys.executable, str(REPO_SCRIPTS / script_name), "--root", str(td)] + extra_args,
                capture_output=True, text=True, check=False,
            )
            assert rr.returncode == 0, f"PF-61 failed strict {script_name}: {rr.stdout} {rr.stderr}"

    # Site-wide live read-only runs for W202, W203, W204, W340, W341
    r202_site = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_landmark_roles_unique.py"), "--root", str(SITE)],
        capture_output=True, text=True, check=False,
    )
    assert r202_site.returncode == 0, f"Site W202 failed: {r202_site.stdout} {r202_site.stderr}"

    r203_site = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_font_preload_parity.py"), "--root", str(SITE)],
        capture_output=True, text=True, check=False,
    )
    assert r203_site.returncode == 0, f"Site W203 failed: {r203_site.stdout} {r203_site.stderr}"

    r204_site = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_og_asset_declaration_parity.py"), "--root", str(SITE), "--quiet"],
        capture_output=True, text=True, check=False,
    )
    assert r204_site.returncode == 0, f"Site W204 failed: {r204_site.stdout} {r204_site.stderr}"

    m340 = _load_module("pf61_w340_site_mod", REPO_SCRIPTS / "check_print_css_coverage.py")
    pay340 = m340.summarize(SITE)
    assert pay340["summary"]["pages_covered"] >= 140
    assert pay340["summary"]["css_with_print_rules"] >= 79
    assert not any(f["page"] == HTML.name for f in pay340["findings"])

    r341_site = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_heading_id_anchors.py"), "--root", str(SITE), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r341_site.returncode == 0, f"Site W341 failed: {r341_site.stdout} {r341_site.stderr}"
    d341_site = json.loads(r341_site.stdout)
    assert d341_site["pages"] >= 141 and d341_site["headings"] >= 1988
    assert d341_site["errors"] == []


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

    m337 = _load_module("pf61_w337_mod", REPO_SCRIPTS / "check_ext_link_rel.py")
    assert m337.audit_page(HTML, SITE)["blank"] == 0
    assert m337.summarize(SITE)["summary"]["clean"] is True

    m176 = _load_module("pf61_w176_mod", REPO_SCRIPTS / "check_css_custom_props.py")
    r176 = m176.audit(SITE, CSS.name)
    assert [f for f in r176["findings"] if CSS.name in f["declared_in"]] == []
    assert r176["advisories"] == []

    m338 = _load_module("pf61_w338_mod", REPO_SCRIPTS / "check_css_var_usage.py")
    r338 = m338.summarize(SITE)
    assert r338["summary"]["clean"] is True
    row338 = [r for r in r338["files"] if r["file"] == CSS.name][0]
    assert row338["declared"] == 21 and row338["referenced"] == 21
    assert row338["cross_file"] == 0 and row338["outside_css"] == 0 and row338["dangling"] == 0

    m181 = _load_module("pf61_w181_mod", REPO_SCRIPTS / "html_datalist_option_lint_cli.py")
    assert m181.audit_page(HTML, SITE)["findings"] == []
    m183 = _load_module("pf61_w183_mod", REPO_SCRIPTS / "html_time_datetime_iso_cli.py")
    f183, c183 = m183.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c183["time_elements"] == 1 and f183 == []
    m184 = _load_module("pf61_w184_mod", REPO_SCRIPTS / "html_output_for_binding_lint_cli.py")
    f184, c184 = m184.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c184["outputs"] == 5 and c184["form_associated"] == 5 and f184 == []

    m198 = _load_module("pf61_w198_mod", REPO_SCRIPTS / "check_figcaption_bounds.py")
    col = m198.Collector()
    col.feed(HTML.read_text(encoding="utf-8"))
    col.close()
    assert len(col.figures) == 10 and len(col.captions) == 10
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
        w170 = _load_module("pf61_w170_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-61 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.LANDMARK_FONT_OG_PRINT_ANCHOR_DATA =", 1)[0].strip().splitlines()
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


def test_html_5_aria_tabs_tables_meta_jsonld_and_zero_inline():
    html = HTML.read_text(encoding="utf-8")
    assert not INLINE_STYLE_RE.search(html), "Inline style= found in HTML"
    assert not INLINE_HANDLER_RE.search(html), "Inline event handler found in HTML"
    assert 'role="tablist"' in html
    assert '<main id="lfp-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    assert len(re.findall(r'class="lfp-svg-slot"', html)) == 10
    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag, f"Script missing defer: {tag}"

    inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*application/ld\+json)[^>]*>", html, re.I)
    assert inline_scripts == [], f"Inline script found: {inline_scripts}"

    buttons = re.findall(r"<button\b[^>]*>", html, re.I)
    assert len(buttons) >= 35
    for btn in buttons:
        assert 'type="button"' in btn, f"Button missing explicit type=\"button\": {btn}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 7
    for t in tables:
        assert "<caption>" in t and 'scope="col"' in t

    assert len(re.findall(r"<details\b[^>]*>\s*<summary>", html)) == 5
    assert len(re.findall(r'class="lfp-table-wrap"\s+tabindex="0"', html)) == 7

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert f'<link rel="canonical" href="{BASE}landmark-font-og-print-anchor-governance-lab.html">' in html
    assert f'property="og:url" content="{BASE}landmark-font-og-print-anchor-governance-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/landmark-font-og-print-anchor-governance-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/landmark-font-og-print-anchor-governance-lab.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert len(re.findall(r'type="range"', html)) == 5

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
    decl = set(re.findall(r"(--lfp-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--lfp-[a-z0-9-]+)\)", css))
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

    mf = re.search(r"\.lfp-foot\s+a\s*\{([^}]+)\}", css)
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
    svg_ids = re.findall(r'"(svg-lfp-[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 10, f"Expected 10 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_playground_sitemap_and_llms_registrations():
    pg_html = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "landmark-font-og-print-anchor-governance-lab.html" in pg_html
    assert "PF-61" in pg_html

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}landmark-font-og-print-anchor-governance-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}landmark-font-og-print-anchor-governance-lab.html" in llms_text
