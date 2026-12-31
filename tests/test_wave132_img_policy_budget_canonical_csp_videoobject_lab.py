"""Wave 132 (PF-63) verification tests for AI-Eval Portfolio Img Asset Policy
Drift (W207), Asset Budget Header/Alt Linter (W253), Benchmark Delta Table
(W254), JSON-LD Template Validator (W263), Canonical-Host Redirect Linter
(W194), Canonical/Hreflang Symmetry Checker (W368), CSP Directive Conflict
Linter (W206) & VideoObject Manifest Parity (W218) Lab + Cmd/Ctrl+K 118 -> 119.

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerances (`>= 221` inner `scripts/*.py`, `>= 255` `tools/*.py`,
  `>= 119` `site-search-index.js` entries, `>= 147` `site/**/*.html`)
- Exact line-count and byte-size parity for all 8 wired read-only stdlib CLIs
  (4 `scripts/*.py` + 4 `tools/*.py` = 3,980 lines / 172,439 bytes)
- Live read-only execution & parity of all 8 CLIs without writing `reports/`
- Strict PF-63 self-dogfooding against W199/W200/W201/W202/W203/W204/W207/W263/
  W339/W340/W341 (100% explicit heading IDs), OG dims/twitter/lengths, meta
  completeness, reading-order outline, sitemap lastmod/priority, headings,
  heading jumps, ext-link rel, CSS custom props (21/21 `--ipb-*` tokens), W170
  print contrast, and W181/W183/W184/W198/W329 HTML5/figcaption/anchor hygiene
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/`)
- Zero `/home/`, `/dev/shm/`, `mailto:`, `tel:`, RFC1918, or CGNAT IP leaks
- Pure-DOM zero-`.innerHTML` JS, 4 ARIA tabs, 8 unique inline SVGs
  (`<title>`/`<desc id>`), accessible `<details>` table twins, formula-safe
  (`.csv`/`.json`/`.md`, `=,+,-,@,\t,\r`-neutralized) exports, `>= 44px`
  controls/sliders AND every footer `<a>` link, `@media print`, `1200x630` PNG OG
  card under 150 KiB
- `Cmd/Ctrl+K` `site-search-index.js` `>= 119` sync adding `PF-63`,
  `print-checklist.html` Wave 132 row, `index.html` lab link + preserved
  `data-owner-url` placeholders, `audit.html`, `playground.html`, `sitemap.xml`,
  and `llms.txt`.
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
SITE = ROOT / "site"

HTML = SITE / "img-policy-budget-canonical-csp-videoobject-lab.html"
CSS = SITE / "img-policy-budget-canonical-csp-videoobject-lab.css"
JS = SITE / "img-policy-budget-canonical-csp-videoobject-lab.js"
DATA_JS = SITE / "img-policy-budget-canonical-csp-videoobject-lab-data.js"
OG_PNG = SITE / "media/social/og/img-policy-budget-canonical-csp-videoobject-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "img-policy-asset-budget-lab",
    "bench-delta-jsonld-template-lab",
    "canonical-host-hreflang-lab",
    "csp-directives-videoobject-parity-lab",
)
WIRED_SCRIPTS = (
    "img_asset_policy_drift_cli.py",
    "asset_budget_linter.py",
    "bench_delta_summary.py",
    "check_jsonld.py",
)
WIRED_TOOLS = (
    "canonical_host_lint.py",
    "csp_directive_lint.py",
    "check_canonical_hreflang.py",
    "videoobject_manifest_parity.py",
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


def test_live_toad_floors_and_8_clis_exact_parity():
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    tools_py = list(TOOLS.glob("*.py"))

    assert len(repo_scripts) >= 221, f"Expected >= 221 inner scripts/*.py, got {len(repo_scripts)}"
    assert len(tools_py) >= 255, f"Expected >= 255 tools/*.py, got {len(tools_py)}"

    for name in WIRED_SCRIPTS:
        assert (REPO_SCRIPTS / name).is_file(), f"Missing inner script: {name}"
    for name in WIRED_TOOLS:
        assert (TOOLS / name).is_file(), f"Missing tool CLI: {name}"

    data = _load_js_object(DATA_JS, "window.IMG_POLICY_CANONICAL_CSP_DATA = ")
    assert data["schema"] == "l3-portfolio/img-policy-budget-canonical-csp-videoobject-lab-data/v1"
    assert data["feature_id"] == "PF-63"
    assert data["wave"] == "W132-2"
    assert data["pii_paths"] == 0
    assert data["n_clis_wired"] == 8
    assert data["n_scripts_wired"] == 4
    assert data["n_tools_wired"] == 4

    cb = data["coverage_baseline"]
    assert cb["inner_scripts_min_floor"] == 221 and cb["inner_scripts_live_count"] >= 221
    assert cb["tools_min_floor"] == 255 and cb["tools_live_count"] >= 255
    assert cb["restored_inner_scripts_pct"] == 100.0

    by_cli = {c["name"]: c for c in data["clis"]}
    assert set(by_cli.keys()) == set(WIRED_SCRIPTS) | set(WIRED_TOOLS)

    sl = sb = tl = tb = 0
    for name in WIRED_SCRIPTS:
        raw = (REPO_SCRIPTS / name).read_bytes()
        nl, nb = len(raw.decode("utf-8").splitlines()), len(raw)
        sl += nl
        sb += nb
        assert by_cli[name]["lines"] == nl and by_cli[name]["bytes"] == nb
    for name in WIRED_TOOLS:
        raw = (TOOLS / name).read_bytes()
        nl, nb = len(raw.decode("utf-8").splitlines()), len(raw)
        tl += nl
        tb += nb
        assert by_cli[name]["lines"] == nl and by_cli[name]["bytes"] == nb

    assert data["scripts_lines_total"] == sl and data["scripts_bytes_total"] == sb
    assert data["tools_lines_total"] == tl and data["tools_bytes_total"] == tb
    assert data["all_clis_lines_total"] == sl + tl
    assert data["all_clis_bytes_total"] == sb + tb
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_live_readonly_execution_of_all_8_clis():
    data = _load_js_object(DATA_JS, "window.IMG_POLICY_CANONICAL_CSP_DATA = ")

    # 1. W207 img_asset_policy_drift_cli.py
    r1 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "img_asset_policy_drift_cli.py"), "--root", str(SITE), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r1.returncode in (0, 1), f"W207 failed: {r1.stderr}"
    d1 = json.loads(r1.stdout)
    assert d1["schema"] == "l3-portfolio/img-asset-policy-drift/v1"
    assert d1["summary"]["pages"] >= 147
    assert d1["summary"]["keyed_assets"] >= 82
    assert d1["summary"]["findings"] >= 2

    # 2. W253 asset_budget_linter.py
    r2 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "asset_budget_linter.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r2.returncode in (0, 2), f"W253 failed: {r2.stderr}"
    d2 = json.loads(r2.stdout)
    assert d2["schema"] == "l3-portfolio/asset-budget-linter/v1"
    assert d2["assets"] >= 159
    assert d2["law_counts"].get("D2_header_unreadable", 0) == 0
    assert d2["law_counts"].get("D3_declared_bytes_drift", 0) == 0
    assert d2["law_counts"].get("D5_dimension_mismatch", 0) == 0
    assert d2["law_counts"].get("D1_oversized_asset", 0) == data["w253"]["law_counts"]["D1_oversized_asset"]

    # 3. W254 bench_delta_summary.py (direct read-only module call)
    m3 = _load_module("pf63_w254_mod", REPO_SCRIPTS / "bench_delta_summary.py")
    base = m3.load(ROOT / "runs/text-judge-consistency/results_hosted_loose.json")
    cand = m3.load(ROOT / "runs/text-judge-consistency/results_hosted_strict.json")
    d3 = m3.compare(base, cand, threshold_pct=5.0, noise_pct=1.0, improve_pct=5.0, abs_flag=0.0, higher=set(), lower=set())
    assert d3["schema"] == "l3-portfolio/bench-delta-summary/v1"
    assert d3["counts"] == data["w254"]["counts"]
    assert d3["counts"]["rows"] == 46 and d3["counts"]["R1"] == 6 and d3["counts"]["A1"] == 31

    # 4. W263 check_jsonld.py (live scope + PF-63 explicit check)
    r4 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_jsonld.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r4.returncode in (0, 1), f"W263 failed: {r4.stderr}"
    d4 = json.loads(r4.stdout)
    assert d4["schema"] == "l3-portfolio/jsonld-template-validators/v1"
    assert d4["pages_audited"] >= 7 and d4["nodes_checked"] >= 42

    r4_pf63 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_jsonld.py"), "--files", str(HTML), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r4_pf63.returncode == 0 and json.loads(r4_pf63.stdout)["violation_count"] == 0

    # 5. W194 canonical_host_lint.py
    r5 = subprocess.run(
        [sys.executable, str(TOOLS / "canonical_host_lint.py"), "--trace", str(TOOLS / "canonical_host_lint_example.jsonl"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r5.returncode == 2
    d5 = json.loads(r5.stdout)
    assert d5["schema"] == "l3-portfolio/canonical-host-lint/v1"
    assert d5["lines_seen"] == data["w194"]["lines_seen"] == 22
    assert len(d5["findings"]) == data["w194"]["findings_total"] == 17
    assert len(d5["advisories"]) == data["w194"]["advisories_total"] == 8

    # 6. W368 check_canonical_hreflang.py (examples + PF-63 clean)
    ex_files = sorted(str(p) for p in (TOOLS / "check_canonical_hreflang_examples").glob("*.html"))
    r6 = subprocess.run(
        [sys.executable, str(TOOLS / "check_canonical_hreflang.py"), "--json"] + ex_files,
        capture_output=True, text=True, check=False,
    )
    assert r6.returncode == 1
    d6 = json.loads(r6.stdout)
    assert d6["schema"] == "l3-portfolio/canonical-hreflang/v1"
    assert d6["census"] == data["w368"]["examples_census"]

    r6_pf63 = subprocess.run(
        [sys.executable, str(TOOLS / "check_canonical_hreflang.py"), "--json", str(HTML)],
        capture_output=True, text=True, check=False,
    )
    assert r6_pf63.returncode == 0
    d6_pf63 = json.loads(r6_pf63.stdout)
    assert d6_pf63["census"]["canonical_https"] == 1 and d6_pf63["census"]["findings"] == 0

    # 7. W206 csp_directive_lint.py
    r7 = subprocess.run(
        [sys.executable, str(TOOLS / "csp_directive_lint.py"), "--headers", str(TOOLS / "csp_directive_lint_example.txt"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r7.returncode == 2
    d7 = json.loads(r7.stdout)
    assert d7["schema"] == "l3-portfolio/csp-directive-lint/v1"
    assert d7["counts"] == data["w206"]["counts"] == {"findings": 14, "advisories": 7}
    assert d7["policies_seen"] == 7 and d7["unreadable_lines"] == 1

    # 8. W218 videoobject_manifest_parity.py (strictly READ-ONLY helper verification; never writes reports/)
    m8 = _load_module("pf63_w218_mod", TOOLS / "videoobject_manifest_parity.py")
    manifest = json.loads(m8.MANIFEST.read_text(encoding="utf-8"))
    by_slug = {e["slug"]: e for e in manifest}
    vos = m8.video_objects(sorted(SITE.rglob("*.html")))
    vo_slugs = {}
    for pg, node in vos:
        cu = node.get("contentUrl", "")
        slug = cu.rsplit("/", 1)[-1]
        slug = slug[:-4] if slug.endswith(".mp4") else slug
        vo_slugs.setdefault(slug, []).append((pg, node))
    assert len(manifest) >= 24
    assert [s for s in by_slug if s not in vo_slugs] == []
    embedded = m8.embed_slugs() & set(by_slug)
    assert len(embedded) == len(by_slug)


def test_pf63_self_dogfooding_and_site_gates():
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
            ("img_asset_policy_drift_cli.py", ["--strict-advisories"]),
        ):
            rr = subprocess.run(
                [sys.executable, str(REPO_SCRIPTS / script_name), "--root", str(td)] + extra_args,
                capture_output=True, text=True, check=False,
            )
            assert rr.returncode == 0, f"PF-63 failed strict {script_name}: {rr.stdout} {rr.stderr}"

        r341 = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_heading_id_anchors.py"), "--root", str(td), "--strict", "--json"],
            capture_output=True, text=True, check=False,
        )
        assert r341.returncode == 0, f"PF-63 failed strict W341: {r341.stdout} {r341.stderr}"
        d341 = json.loads(r341.stdout)
        assert d341["coverage_pct"] == 100.0 and d341["errors"] == [] and d341["advisories"] == []

        m340 = _load_module("pf63_w340_mod", REPO_SCRIPTS / "check_print_css_coverage.py")
        pay340 = m340.summarize(td)
        assert pay340["summary"]["findings"] == 0 and pay340["summary"]["clean"] is True
        assert pay340["summary"]["pages_covered"] == 1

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

    m337 = _load_module("pf63_w337_mod", REPO_SCRIPTS / "check_ext_link_rel.py")
    assert m337.audit_page(HTML, SITE)["blank"] == 0
    assert m337.summarize(SITE)["summary"]["clean"] is True

    m176 = _load_module("pf63_w176_mod", REPO_SCRIPTS / "check_css_custom_props.py")
    r176 = m176.audit(SITE, CSS.name)
    assert [f for f in r176["findings"] if CSS.name in f["declared_in"]] == []
    assert r176["advisories"] == []

    m338 = _load_module("pf63_w338_mod", REPO_SCRIPTS / "check_css_var_usage.py")
    r338 = m338.summarize(SITE)
    assert r338["summary"]["clean"] is True
    row338 = [r for r in r338["files"] if r["file"] == CSS.name][0]
    assert row338["declared"] == 21 and row338["referenced"] == 21
    assert row338["cross_file"] == 0 and row338["outside_css"] == 0 and row338["dangling"] == 0

    m181 = _load_module("pf63_w181_mod", REPO_SCRIPTS / "html_datalist_option_lint_cli.py")
    assert m181.audit_page(HTML, SITE)["findings"] == []
    m183 = _load_module("pf63_w183_mod", REPO_SCRIPTS / "html_time_datetime_iso_cli.py")
    f183, c183 = m183.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c183["time_elements"] == 1 and f183 == []
    m184 = _load_module("pf63_w184_mod", REPO_SCRIPTS / "html_output_for_binding_lint_cli.py")
    f184, c184 = m184.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c184["outputs"] == 4 and c184["form_associated"] == 4 and f184 == []

    m198 = _load_module("pf63_w198_mod", REPO_SCRIPTS / "check_figcaption_bounds.py")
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
        w170 = _load_module("pf63_w170_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-63 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"


def test_data_js_line_comments_and_no_leaks():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.IMG_POLICY_CANONICAL_CSP_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="ipb-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    assert len(re.findall(r'class="ipb-svg-slot"', html)) == 8
    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag

    inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*application/ld\+json)[^>]*>", html, re.I)
    assert inline_scripts == []

    buttons = re.findall(r"<button\b[^>]*>", html, re.I)
    assert len(buttons) >= 34
    for btn in buttons:
        assert 'type="button"' in btn, f'Button missing type="button": {btn}'

    # Formula-safe CSV + JSON + MD export buttons across all 4 tabs
    assert len(re.findall(r'data-export="csv"', html)) == 4
    assert len(re.findall(r'data-export="json"', html)) == 4
    assert len(re.findall(r'data-export="md"', html)) == 4

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) == 6
    for t in tables:
        assert "<caption>" in t and 'scope="col"' in t
    assert len(re.findall(r"<details\b[^>]*>\s*<summary>", html)) == 4
    assert len(re.findall(r'class="ipb-table-wrap"\s+tabindex="0"', html)) == 6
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
    assert OG_PNG.stat().st_size < 150 * 1024, "PF-63 OG PNG should also respect W253 150 KiB budget"

    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--ipb-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--ipb-[a-z0-9-]+)\)", css))
    assert decl == used and len(decl) == 21
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css and "size: letter;" in css
    assert "http://" not in css and "https://" not in css
    zvals = [int(z) for z in re.findall(r"z-index\s*:\s*([0-9]+)", css)]
    assert zvals and all(z <= 1000 for z in zvals)
    mr = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert mr and "min-height: 44px;" in mr.group(1)
    mf = re.search(r"\.ipb-foot\s+a\s*\{([^}]+)\}", css)
    assert mf and "min-height: 44px;" in mf.group(1) and "display: inline-flex;" in mf.group(1)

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
    svg_ids = re.findall(r'"(svg-ipb-[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js
    assert "text/markdown;charset=utf-8" in js


def test_cmd_k_119_sync_print_checklist_and_hub_registrations():
    idx = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    assert idx["count"] == len(idx["entries"]) >= 119
    hrefs = {e["href"] for e in idx["entries"]}
    assert "img-policy-budget-canonical-csp-videoobject-lab.html" in hrefs

    pc = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for tok in ("PF-63 / W132-2", "img-policy-budget-canonical-csp-videoobject-lab.html"):
        assert tok in pc, f"Missing {tok} in print-checklist.html"

    idx_html = INDEX_HTML.read_text(encoding="utf-8")
    assert "data-owner-url" in idx_html, "Owner placeholder data-owner-url must be preserved in index.html"
    assert "img-policy-budget-canonical-csp-videoobject-lab.html" in idx_html

    audit_html = AUDIT_HTML.read_text(encoding="utf-8")
    assert "img-policy-budget-canonical-csp-videoobject-lab.html" in audit_html

    pg_html = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "img-policy-budget-canonical-csp-videoobject-lab.html" in pg_html and "PF-63" in pg_html

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}img-policy-budget-canonical-csp-videoobject-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}img-policy-budget-canonical-csp-videoobject-lab.html" in llms_text
