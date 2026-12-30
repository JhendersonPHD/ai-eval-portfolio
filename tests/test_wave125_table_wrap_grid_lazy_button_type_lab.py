"""Wave 125 (PF-60) verification tests for AI-Eval Portfolio Wide-Table
Overflow-Wrap (W199), Rowspan Table Grid-Semantics (W339), Below-Fold Image
Lazy-Policy (W200) & Explicit <button type> Audit (W201) HTML Semantics &
Media-Debt Lab.

Offline, stdlib-only checks covering:
- Live-Toad `>=` tolerance (`>= 220` inner `scripts/*.py`, `>= 259` `tools/*.py`,
  `>= 103` outer `l3-portfolio/scripts/*.py`; never brittle `==`)
- Exact line-count and byte-size parity for all 6 wired CLIs (2,831 lines /
  118,400 bytes) and all 6 committed W199-W201 reports (1,258 lines / 54,708 bytes)
- Live read-only execution / parity verification of W199, W339, W200, W201,
  check_og_image_dims, and check_og_twitter_meta — including strict PF-60 self-dogfooding
  (0 W199 W1/A1/A2, 0 W339 G1-G4/A1-A4, 0 W200 E1-E2/A1-A3, 0 W201 B1-B2/A1-A3)
- Live dogfooding of OG card lengths, meta completeness, reading-order outline,
  sitemap lastmod/priority, headings, heading jumps, external-link rel, CSS
  custom props (21/21 `--twg-*` tokens), W170 print contrast, W181/W183/W184/W198/W329
- `//` line comments ONLY in `-data.js` (zero `/*` or `*/`)
- Zero `/home/`, `/dev/shm/`, `mailto:`, `tel:`, RFC1918, or CGNAT IP leaks
- Pure-DOM zero-`.innerHTML` JS, 4 ARIA tabs, 8 inline SVGs with `<title>`/`<desc id>`,
  accessible `<details>` table twins, formula-safe CSV/JSON export, `>= 44px`
  controls/sliders/footer `<a>` links, `@media print`, and `playground.html`,
  `sitemap.xml`, `llms.txt` registrations.
"""
from __future__ import annotations

import importlib.util
import json
import re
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

HTML = SITE / "table-wrap-grid-lazy-button-type-lab.html"
CSS = SITE / "table-wrap-grid-lazy-button-type-lab.css"
JS = SITE / "table-wrap-grid-lazy-button-type-lab.js"
DATA_JS = SITE / "table-wrap-grid-lazy-button-type-lab-data.js"
OG_PNG = SITE / "media/social/og/table-wrap-grid-lazy-button-type-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "table-scroll-wrap-lab",
    "table-grid-semantics-lab",
    "img-lazy-policy-lab",
    "button-type-audit-lab",
)
WIRED_SCRIPTS = (
    "check_table_scroll_wrap.py",
    "check_table_grid_semantics_cli.py",
    "check_img_lazy_policy.py",
    "check_button_type_attr.py",
    "check_og_image_dims.py",
    "check_og_twitter_meta.py",
)
WIRED_REPORTS = (
    "W199-TABLE-SCROLL-WRAP-2026-12-25.json",
    "W199-TABLE-SCROLL-WRAP-2026-12-25.md",
    "W200-IMG-LAZY-POLICY-2026-12-25.json",
    "W200-IMG-LAZY-POLICY-2026-12-25.md",
    "W201-BUTTON-TYPE-ATTR-2026-12-26.json",
    "W201-BUTTON-TYPE-ATTR-2026-12-26.md",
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


def test_live_toad_floors_and_6_clis_plus_6_reports_exact_parity():
    repo_scripts = list(REPO_SCRIPTS.glob("*.py"))
    tools_py = list(TOOLS.glob("*.py"))
    l3_scripts = list(L3_SCRIPTS.glob("*.py"))

    assert len(repo_scripts) >= 220, f"Expected >= 220 inner scripts/*.py, got {len(repo_scripts)}"
    assert len(tools_py) >= 259, f"Expected >= 259 tools/*.py, got {len(tools_py)}"
    assert len(l3_scripts) >= 103, f"Expected >= 103 outer scripts/*.py, got {len(l3_scripts)}"

    data = _load_js_object(DATA_JS, "window.TABLE_WRAP_GRID_LAZY_BUTTON_TYPE_DATA = ")
    assert data["schema"] == "l3-portfolio/table-wrap-grid-lazy-button-type-lab-data/v1"
    assert data["feature_id"] == "PF-60"
    assert data["wave"] == "W125-2"
    assert data["pii_paths"] == 0
    assert data["n_scripts_wired"] == 6
    assert data["n_reports_wired"] == 6

    cb = data["coverage_baseline"]
    assert cb["inner_scripts_min_floor"] == 220 and cb["inner_scripts_live_count"] >= 220
    assert cb["tools_min_floor"] == 259 and cb["tools_live_count"] >= 259
    assert cb["outer_scripts_min_floor"] == 103 and cb["outer_scripts_live_count"] >= 103

    by_script = {c["name"]: c for c in data["clis"]}
    assert set(by_script.keys()) == set(WIRED_SCRIPTS)
    sl = sb = 0
    for name in WIRED_SCRIPTS:
        raw = (REPO_SCRIPTS / name).read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        sl += nl
        sb += nb
        assert by_script[name]["lines"] == nl, f"Line mismatch for scripts/{name}"
        assert by_script[name]["bytes"] == nb, f"Byte mismatch for scripts/{name}"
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

    r199 = json.loads((REPORTS / "W199-TABLE-SCROLL-WRAP-2026-12-25.json").read_text(encoding="utf-8"))
    assert r199["census"]["files_scanned"] == data["w199"]["report_meta"]["files_scanned_report"]
    assert r199["census"]["tables_total"] == data["w199"]["report_meta"]["tables_total_report"]
    assert r199["census"]["tables_wide"] == 68 and r199["census"]["tables_wrapped"] == 68
    assert r199["census"]["by_law"] == {"A1": 68}

    r200 = json.loads((REPORTS / "W200-IMG-LAZY-POLICY-2026-12-25.json").read_text(encoding="utf-8"))
    assert r200["census"]["eager_debt_bytes"] == 141972
    assert r200["census"]["eager_debt_imgs"] == 4
    assert r200["census"]["imgs_total"] == 109
    assert r200["errors"] == 0 and r200["advisories"] == 2 and r200["rc"] == 0

    r201 = json.loads((REPORTS / "W201-BUTTON-TYPE-ATTR-2026-12-26.json").read_text(encoding="utf-8"))
    assert r201["census"]["buttons_total"] == 2623
    assert r201["errors"] == 38 and r201["advisories"] == 38
    assert r201["law_counts"] == {"A1": 38, "A2": 0, "A3": 0, "B1": 38, "B2": 0}
    assert len(r201["pages_ranked"]) == 29
    assert len(data["w201"]["pages_ranked"]) == 29
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_live_readonly_execution_and_pf60_self_dogfooding():
    # 1. W199 check_table_scroll_wrap on live site + isolated PF-60 self-dogfooding
    r199 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_table_scroll_wrap.py"), "--root", str(SITE), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r199.returncode == 0, f"W199 unexpected rc={r199.returncode}: {r199.stderr}"
    d199 = json.loads(r199.stdout)
    assert d199["census"]["by_law"].get("W1", 0) == 0
    pf60_199 = [f for f in d199["findings"] if HTML.name in f["page"]]
    assert pf60_199 == [], f"PF-60 must have 0 W199 findings/advisories: {pf60_199}"

    # Verify PF-60 even at --min-cols 4 (tabindex=0 on all wrappers!)
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        (td / HTML.name).write_text(HTML.read_text(encoding="utf-8"), encoding="utf-8")
        (td / CSS.name).write_text(CSS.read_text(encoding="utf-8"), encoding="utf-8")
        r199_strict = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_table_scroll_wrap.py"),
             "--root", str(td), "--min-cols", "4", "--strict-advisories", "--json"],
            capture_output=True, text=True, check=False,
        )
        assert r199_strict.returncode == 0, f"PF-60 failed strict W199 @ min-cols=4: {r199_strict.stdout}"

        # 2. W339 check_table_grid_semantics_cli on isolated PF-60 (0 findings AND 0 advisories!)
        r339_self = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_table_grid_semantics_cli.py"),
             "--root", str(td), "--strict-advisories"],
            capture_output=True, text=True, check=False,
        )
        assert r339_self.returncode == 0, f"PF-60 failed strict W339: {r339_self.stdout} {r339_self.stderr}"

        # 3. W200 check_img_lazy_policy on isolated PF-60 (0 imgs, 0 debt)
        r200_self = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_img_lazy_policy.py"),
             "--root", str(td), "--strict-advisories"],
            capture_output=True, text=True, check=False,
        )
        assert r200_self.returncode == 0, f"PF-60 failed strict W200: {r200_self.stdout} {r200_self.stderr}"

        # 4. W201 check_button_type_attr on isolated PF-60 (0 B1/B2/A1/A2/A3!)
        r201_self = subprocess.run(
            [sys.executable, str(REPO_SCRIPTS / "check_button_type_attr.py"),
             "--root", str(td), "--strict-advisories"],
            capture_output=True, text=True, check=False,
        )
        assert r201_self.returncode == 0, f"PF-60 failed strict W201: {r201_self.stdout} {r201_self.stderr}"

    # Site-wide W339 clean
    m339 = _load_module("pf60_w339_mod", REPO_SCRIPTS / "check_table_grid_semantics_cli.py")
    pay339 = m339.summarize(SITE)
    assert pay339["summary"]["findings"] == 0 and pay339["summary"]["clean"] is True
    assert pay339["summary"]["tables"] >= 390 and pay339["summary"]["th_cells"] >= 1807

    # Site-wide W200 rc=0 (0 errors)
    r200_site = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_img_lazy_policy.py"), "--root", str(SITE)],
        capture_output=True, text=True, check=False,
    )
    assert r200_site.returncode == 0, f"Site W200 failed: {r200_site.stdout} {r200_site.stderr}"

    # Site-wide W201 verifies PF-60 adds 0 B1/A1 findings
    m201 = _load_module("pf60_w201_mod", REPO_SCRIPTS / "check_button_type_attr.py")
    j201 = m201.judge_page(HTML.read_text(encoding="utf-8"))
    assert j201["findings"] == [], f"PF-60 button type findings: {j201['findings']}"
    assert j201["buttons"] >= 20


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

    m337 = _load_module("pf60_w337_mod", REPO_SCRIPTS / "check_ext_link_rel.py")
    assert m337.audit_page(HTML, SITE)["blank"] == 0
    assert m337.summarize(SITE)["summary"]["clean"] is True

    m176 = _load_module("pf60_w176_mod", REPO_SCRIPTS / "check_css_custom_props.py")
    r176 = m176.audit(SITE, CSS.name)
    assert [f for f in r176["findings"] if CSS.name in f["declared_in"]] == []
    assert r176["advisories"] == []

    m338 = _load_module("pf60_w338_mod", REPO_SCRIPTS / "check_css_var_usage.py")
    r338 = m338.summarize(SITE)
    assert r338["summary"]["clean"] is True
    row338 = [r for r in r338["files"] if r["file"] == CSS.name][0]
    assert row338["declared"] == 21 and row338["referenced"] == 21
    assert row338["cross_file"] == 0 and row338["outside_css"] == 0 and row338["dangling"] == 0

    m181 = _load_module("pf60_w181_mod", REPO_SCRIPTS / "html_datalist_option_lint_cli.py")
    assert m181.audit_page(HTML, SITE)["findings"] == []
    m183 = _load_module("pf60_w183_mod", REPO_SCRIPTS / "html_time_datetime_iso_cli.py")
    f183, c183 = m183.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c183["time_elements"] == 1 and f183 == []
    m184 = _load_module("pf60_w184_mod", REPO_SCRIPTS / "html_output_for_binding_lint_cli.py")
    f184, c184 = m184.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c184["outputs"] == 4 and c184["form_associated"] == 4 and f184 == []

    m198 = _load_module("pf60_w198_mod", REPO_SCRIPTS / "check_figcaption_bounds.py")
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
        w170 = _load_module("pf60_w170_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"PF-60 CSS failed W170 print contrast: {[f.as_dict() for f in sr.findings]}"


def test_data_js_uses_line_comments_only():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.TABLE_WRAP_GRID_LAZY_BUTTON_TYPE_DATA =", 1)[0].strip().splitlines()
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
    assert '<main id="twg-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    assert len(re.findall(r'class="twg-svg-slot"', html)) == 8
    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4
    for tag in script_tags:
        assert "defer" in tag, f"Script missing defer: {tag}"

    # Verify zero inline executable <script> (only JSON-LD allowed)
    inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*application/ld\+json)[^>]*>", html, re.I)
    assert inline_scripts == [], f"Inline script found: {inline_scripts}"

    # Verify every <button> declares explicit type="button"
    buttons = re.findall(r"<button\b[^>]*>", html, re.I)
    assert len(buttons) >= 20
    for btn in buttons:
        assert 'type="button"' in btn, f"Button missing explicit type=\"button\": {btn}"

    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 6
    for t in tables:
        assert "<caption>" in t and 'scope="col"' in t

    assert len(re.findall(r"<details\b[^>]*>\s*<summary>", html)) == 4
    assert len(re.findall(r'class="twg-table-wrap"\s+tabindex="0"', html)) == 6

    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    for u in urls:
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"Unexpected external URL: {u}"

    assert 'href="favicon.ico"' in html
    assert 'href="favicon.svg"' in html
    assert f'<link rel="canonical" href="{BASE}table-wrap-grid-lazy-button-type-lab.html">' in html
    assert f'property="og:url" content="{BASE}table-wrap-grid-lazy-button-type-lab.html"' in html
    assert f'property="og:image" content="{BASE}media/social/og/table-wrap-grid-lazy-button-type-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/table-wrap-grid-lazy-button-type-lab.png"' in html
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
    decl = set(re.findall(r"(--twg-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--twg-[a-z0-9-]+)\)", css))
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

    mf = re.search(r"\.twg-foot\s+a\s*\{([^}]+)\}", css)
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
    svg_ids = re.findall(r'"(svg-twg-[0-9a-z-]+)"', js)
    assert len(set(svg_ids)) == 8, f"Expected 8 unique SVG id prefixes, found {svg_ids}"
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_playground_sitemap_and_llms_registrations():
    pg_html = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "table-wrap-grid-lazy-button-type-lab.html" in pg_html
    assert "PF-60" in pg_html

    tree = ET.parse(SITEMAP)
    locs = {el.text for el in tree.iter() if el.tag.endswith("loc")}
    assert f"{BASE}table-wrap-grid-lazy-button-type-lab.html" in locs

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}table-wrap-grid-lazy-button-type-lab.html" in llms_text
