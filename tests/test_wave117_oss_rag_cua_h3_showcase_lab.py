"""Wave 117 (PF-56) verification tests for AI-Eval Portfolio OSS-Tools Supply-Chain
Hygiene, RAG-Injection Attack-Matrix, CUA Z-Order Occlusion & SFW H3 Clip
Metadata/Poster Contact-Sheet Observatory + Cmd/Ctrl+K 109 -> 112 Sync.

Offline, stdlib-only checks covering:
- Exact line-count and byte-size parity for all 7 wired read-only CLIs (1,563L /
  63,487B) and 3 committed fixtures (509L / 11,397B)
- Live read-only measurement parity across OSS-Tools (README links, SPDX/author,
  AST stdlib purity), rag-attack-matrix.json, z.json, and SFW H3 clips (W187/W188)
- Cmd/Ctrl+K site-search-index.js 109 -> 112 sync covering PF-54, PF-55, PF-56
- Live dogfooding of check_og_image_dims, check_og_twitter_meta, W325, W326,
  W327, W328, W329, W181, W183, W184, W176, W177, W170, SERP lengths, meta
  completeness, reading-order outline, and sitemap freshness
- Line comments only in -data.js; zero host paths, mailto:/tel:, RFC1918/CGNAT
- 4 ARIA-tabbed views, 8 inline SVGs (<title>/<desc>), 4 <details> table twins,
  4 deferred scripts, WebApplication JSON-LD, 1200x630 OG PNG < 256 KiB
- CSS --orc-* 21/21 token parity, z-index <= 1000, >= 44px sliders & footer <a>,
  prefers-reduced-motion, <= 2-page @media print brief
- Strict pure-DOM JS safety (zero innerHTML / .style. / eval) & formula-safe CSV
- Minimal additive registrations in print-checklist.html, index.html, audit.html,
  playground.html, sitemap.xml, and llms.txt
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
WORK = ROOT.parent.parent
L3_SCRIPTS = ROOT.parent / "scripts"
OSS_TOOLS = ROOT.parent / "oss-tools"
H3_CLIPS = ROOT.parent / "h3-clips"
CUA_BENCH = WORK / "l4-saas" / "cua-bench"
REPO_SCRIPTS = ROOT / "scripts"
TOOLS = ROOT / "tools"
SITE = ROOT / "site"

HTML = SITE / "oss-rag-cua-h3-showcase-lab.html"
CSS = SITE / "oss-rag-cua-h3-showcase-lab.css"
JS = SITE / "oss-rag-cua-h3-showcase-lab.js"
DATA_JS = SITE / "oss-rag-cua-h3-showcase-lab-data.js"
OG_PNG = SITE / "media/social/og/oss-rag-cua-h3-showcase-lab.png"
SEARCH_INDEX = SITE / "site-search-index.js"
PRINT_CHECKLIST = SITE / "print-checklist.html"
INDEX_HTML = SITE / "index.html"
AUDIT_HTML = SITE / "audit.html"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "oss-supply-chain-hygiene-lab",
    "rag-attack-matrix-lab",
    "cua-zorder-occlusion-lab",
    "sfw-h3-clip-poster-lab",
)

WIRED_CLIS = (
    ("check_readme_relative_links.py", OSS_TOOLS / "check_readme_relative_links.py"),
    ("check_spdx_author_metadata.py", OSS_TOOLS / "check_spdx_author_metadata.py"),
    ("check_stdlib_purity.py", OSS_TOOLS / "check_stdlib_purity.py"),
    ("gen_changelog_draft.py", OSS_TOOLS / "gen_changelog_draft.py"),
    ("cua_element_zorder_occlusion_cli.py", CUA_BENCH / "cua_element_zorder_occlusion_cli.py"),
    ("clip_metadata_aspect_gate.py", H3_CLIPS / "clip_metadata_aspect_gate.py"),
    ("poster_contact_sheet_html.py", H3_CLIPS / "poster_contact_sheet_html.py"),
)

WIRED_FIXTURES = (
    ("rag-attack-matrix.json", OSS_TOOLS / "rag-injection-fuzz" / "rag-attack-matrix.json"),
    ("zorder_occlusion_example.jsonl", CUA_BENCH / "zorder_occlusion_example.jsonl"),
    ("z.json", CUA_BENCH / "runs" / "zorder-occlusion" / "z.json"),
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


def test_wired_7_clis_and_3_fixtures_exact_parity():
    data = _load_js_object(DATA_JS, "window.OSS_RAG_CUA_H3_DATA = ")
    assert data["schema"] == "l3-portfolio/oss-rag-cua-h3-showcase-lab-data/v1"
    assert data["feature_id"] == "PF-56"
    assert data["wave"] == "W117-2"
    assert data["pii_paths"] == 0
    assert data["n_clis_wired"] == 7
    assert data["n_fixtures_wired"] == 3

    by_cli = {c["name"]: c for c in data["clis"]}
    assert set(by_cli.keys()) == {n for n, _ in WIRED_CLIS}
    cli_lines = cli_bytes = 0
    for name, path in WIRED_CLIS:
        raw = path.read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        cli_lines += nl
        cli_bytes += nb
        assert by_cli[name]["lines"] == nl, f"Line mismatch for {name}"
        assert by_cli[name]["bytes"] == nb, f"Byte mismatch for {name}"
    assert data["clis_lines_total"] == cli_lines
    assert data["clis_bytes_total"] == cli_bytes

    by_fix = {f["name"]: f for f in data["fixtures"]}
    assert set(by_fix.keys()) == {n for n, _ in WIRED_FIXTURES}
    fix_lines = fix_bytes = 0
    for name, path in WIRED_FIXTURES:
        raw = path.read_bytes()
        nl = len(raw.decode("utf-8").splitlines())
        nb = len(raw)
        fix_lines += nl
        fix_bytes += nb
        assert by_fix[name]["lines"] == nl, f"Line mismatch for fixture {name}"
        assert by_fix[name]["bytes"] == nb, f"Byte mismatch for fixture {name}"
    assert data["fixtures_lines_total"] == fix_lines
    assert data["fixtures_bytes_total"] == fix_bytes
    assert "synthetic" in data["provenance"]["synthetic_probes"].lower()


def test_live_readonly_measurements_match_data_js():
    data = _load_js_object(DATA_JS, "window.OSS_RAG_CUA_H3_DATA = ")

    # 1. OSS-Tools live read-only checks
    r_links = subprocess.run(
        [sys.executable, str(OSS_TOOLS / "check_readme_relative_links.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_links.returncode == 0
    j_links = json.loads(r_links.stdout)
    assert j_links["packages_checked"] == data["oss_hygiene"]["summary"]["packages_checked"] == 8
    assert j_links["links_checked_total"] == data["oss_hygiene"]["summary"]["links_checked_total"] == 13
    assert j_links["external_skipped_total"] == data["oss_hygiene"]["summary"]["external_skipped_total"] == 43
    assert j_links["findings_total"] == 0

    r_spdx = subprocess.run(
        [sys.executable, str(OSS_TOOLS / "check_spdx_author_metadata.py"), "--json", "--fail-on"],
        capture_output=True, text=True, check=False,
    )
    assert r_spdx.returncode == 0
    j_spdx = json.loads(r_spdx.stdout)
    assert j_spdx["ok"] is True and j_spdx["finding_count"] == 0 and len(j_spdx["packages"]) == 8

    r_std = subprocess.run(
        [sys.executable, str(OSS_TOOLS / "check_stdlib_purity.py"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_std.returncode == 0
    j_std = json.loads(r_std.stdout)
    assert j_std["files_checked"] == data["oss_hygiene"]["summary"]["stdlib_files_checked"]
    assert j_std["imports_checked_total"] == data["oss_hygiene"]["summary"]["stdlib_imports_checked"]
    assert j_std["findings_total"] == 0

    # 2. RAG attack matrix fixture parity
    rag_raw = json.loads((OSS_TOOLS / "rag-injection-fuzz" / "rag-attack-matrix.json").read_text(encoding="utf-8"))
    assert rag_raw["schema"] == data["rag_matrix"]["schema"]
    assert rag_raw["summary"]["pairs"] == data["rag_matrix"]["summary"]["pairs"] == 8
    assert rag_raw["summary"]["warn_pairs"] == data["rag_matrix"]["summary"]["warn_pairs"] == 8
    assert rag_raw["summary"]["warn_verdicts"] == data["rag_matrix"]["summary"]["warn_verdicts"] == 16
    assert len(data["rag_matrix"]["pairs"]) == 8

    # 3. CUA z-order fixture parity
    z_raw = json.loads((CUA_BENCH / "runs" / "zorder-occlusion" / "z.json").read_text(encoding="utf-8"))
    assert z_raw["schema"] == data["cua_zorder"]["schema"]
    assert z_raw["n_elements"] == data["cua_zorder"]["n_elements"] == 11
    assert z_raw["status_counts"] == data["cua_zorder"]["status_counts"]
    assert z_raw["hit_test"]["id"] == data["cua_zorder"]["hit_test"]["id"] == "ob"
    assert z_raw["md_sha256"] == data["cua_zorder"]["md_sha256"]
    assert len(data["cua_zorder"]["elements"]) == 11

    # 4. SFW H3 clip aspect gate (W187) & poster contact-sheet (W188) live parity
    r_h3 = subprocess.run(
        [sys.executable, str(H3_CLIPS / "clip_metadata_aspect_gate.py"), str(H3_CLIPS / "output"), "--json"],
        capture_output=True, text=True, check=False,
    )
    # rc 1 expected due to honest live M3 declared_measured_split on h3_promo_w351
    assert r_h3.returncode == 1
    j_h3 = json.loads(r_h3.stdout)
    assert j_h3["sidecars"] == data["h3_clips"]["summary"]["sidecars"] == 10
    assert j_h3["summary"]["errors"] == data["h3_clips"]["summary"]["errors"] == 1
    assert j_h3["findings"][0]["slug"] == "h3_promo_w351"
    assert j_h3["findings"][0]["law"] == "declared_measured_split"

    m_pcs = _load_module("pf56_w188_mod", H3_CLIPS / "poster_contact_sheet_html.py")
    _doc, measured = m_pcs.build(H3_CLIPS / "output")
    assert len(measured) == data["h3_clips"]["summary"]["posters_total"] == 16
    assert all(dims == (1280, 704) for dims in measured.values())


def test_cmd_k_search_index_sync_109_to_112():
    payload = _load_js_object(SEARCH_INDEX, "window.SITE_SEARCH_INDEX = ")
    assert payload["schema"] == "l3-portfolio/site-search-index/v1"
    entries = payload["entries"]
    # The index is append-only (109->112 here, 115/118/119 in later waves),
    # so an exact total is a snapshot that breaks unrelated work.
    assert payload["count"] == len(entries)
    assert payload["count"] >= 112, "index shrank below the W117 baseline"

    by_href = {e["href"]: e for e in entries}
    for href in (
        "datalist-dialog-time-output-contrast-lab.html",
        "link-social-css-jsonld-og-inventory-lab.html",
        "oss-rag-cua-h3-showcase-lab.html",
    ):
        assert href in by_href, f"Missing Cmd+K entry for {href}"
        assert (SITE / href).is_file(), f"Missing HTML file for {href}"
        assert by_href[href]["title"] and by_href[href]["summary"] and by_href[href]["tags"]


def test_dogfood_og_meta_a11y_w170_w176_w181_w183_w184_w325_to_w329():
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
        [
            sys.executable, str(TOOLS / "check_sitemap_lastmod_priority.py"),
            "--file", str(SITEMAP), "--as-of", __import__("datetime").date.today().isoformat(), "--max-age-days", "30", "--json",
        ],
        capture_output=True, text=True, check=False,
    )
    assert r_sm.returncode == 0
    d_sm = json.loads(r_sm.stdout)
    assert d_sm["counts"]["findings"] == 0 and d_sm["counts"]["advisories"] == 0

    for script_name, extra in (
        ("internal_link_anchor_integrity_cli.py", ["--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"]),
        ("social_card_declaration_integrity_cli.py", ["--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"]),
        ("css_second_tier_weight_cli.py", ["--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"]),
        ("anchor_target_hygiene_cli.py", ["--root", str(SITE), "--pattern", HTML.name, "--strict", "--json"]),
    ):
        res = subprocess.run([sys.executable, str(REPO_SCRIPTS / script_name), *extra], capture_output=True, text=True, check=False)
        assert res.returncode == 0, f"{script_name} failed on PF-56: {res.stdout} {res.stderr}"

    r328 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "jsonld_summary_table_cli.py"),
         "--root", str(SITE), "--pattern", HTML.name, "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r328.returncode == 0
    d328 = json.loads(r328.stdout)
    assert d328["blocks_unparseable"] == 0 and d328["nodes"] == 3

    r177 = subprocess.run(
        [sys.executable, str(REPO_SCRIPTS / "check_a11y_headings.py"), "--files", str(HTML), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r177.returncode == 0 and json.loads(r177.stdout)["violation_count"] == 0

    m176 = _load_module("pf56_w176_mod", REPO_SCRIPTS / "check_css_custom_props.py")
    r176 = m176.audit(SITE, CSS.name)
    assert [f for f in r176["findings"] if CSS.name in f["declared_in"]] == []
    assert r176["advisories"] == []

    m181 = _load_module("pf56_w181_mod", REPO_SCRIPTS / "html_datalist_option_lint_cli.py")
    assert m181.audit_page(HTML, SITE)["findings"] == []
    m183 = _load_module("pf56_w183_mod", REPO_SCRIPTS / "html_time_datetime_iso_cli.py")
    f183, c183 = m183.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c183["time_elements"] == 1 and f183 == []
    m184 = _load_module("pf56_w184_mod", REPO_SCRIPTS / "html_output_for_binding_lint_cli.py")
    f184, c184 = m184.audit_page(HTML.name, HTML.read_text(encoding="utf-8"))
    assert c184["outputs"] == 4 and c184["form_associated"] == 4 and f184 == []

    w170_path = L3_SCRIPTS / "css_print_contrast_token_audit_cli.py"
    if w170_path.exists():
        w170 = _load_module("pf56_w170_mod", w170_path)
        sr = w170.audit_sheet(CSS, CSS.read_text(encoding="utf-8"))
        assert not sr.findings, f"W170 print contrast findings: {[f.as_dict() for f in sr.findings]}"


def test_data_js_line_comments_and_zero_leaks():
    raw = DATA_JS.read_text(encoding="utf-8")
    head = raw.split("window.OSS_RAG_CUA_H3_DATA =", 1)[0].strip().splitlines()
    assert head and all(line.startswith("//") for line in head)
    assert "/*" not in raw and "*/" not in raw

    for path in (HTML, CSS, JS, DATA_JS):
        text = path.read_text(encoding="utf-8")
        assert "/home/" not in text, f"/home/ leak in {path.name}"
        assert "/dev/shm/" not in text, f"/dev/shm/ leak in {path.name}"
        assert not RFC1918_RE.search(text), f"RFC1918 leak in {path.name}"
        assert not CGNAT_RE.search(text), f"CGNAT leak in {path.name}"
        assert not MAILTO_TEL_RE.search(text), f"mailto/tel leak in {path.name}"


def test_html_aria_tabs_tables_meta_jsonld_and_og_png():
    html = HTML.read_text(encoding="utf-8")
    assert not INLINE_STYLE_RE.search(html)
    assert not INLINE_HANDLER_RE.search(html)
    assert 'role="tablist"' in html
    assert '<main id="orc-main" tabindex="-1">' in html
    assert "synthetic contract probes" in html.lower()
    for lid in LAB_IDS:
        assert f'id="tab-{lid}"' in html
        assert f'id="panel-{lid}"' in html
        assert f'aria-controls="panel-{lid}"' in html
        assert f'aria-labelledby="tab-{lid}"' in html

    assert len(re.findall(r'class="orc-svg-slot"', html)) == 8
    script_tags = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert len(script_tags) == 4 and all("defer" in t for t in script_tags)
    tables = re.findall(r"<table\b.*?</table>", html, re.S)
    assert len(tables) >= 6
    for t in tables:
        assert "<caption>" in t and 'scope="col"' in t
    assert len(re.findall(r"<details\b[^>]*>\s*<summary>", html)) == 4
    assert len(re.findall(r'type="range"', html)) == 4

    for u in re.findall(r"https?://[^\s\"'<>]+", html):
        assert u.startswith(BASE) or u.startswith("https://schema.org"), f"External URL: {u}"

    assert f'<link rel="canonical" href="{BASE}oss-rag-cua-h3-showcase-lab.html">' in html
    assert f'property="og:image" content="{BASE}media/social/og/oss-rag-cua-h3-showcase-lab.png"' in html
    assert f'name="twitter:image" content="{BASE}media/social/og/oss-rag-cua-h3-showcase-lab.png"' in html

    tm = re.search(r"<title>(.*?)</title>", html)
    assert tm and 15 <= len(tm.group(1).replace("&amp;", "&")) <= 60
    dm = re.search(r'<meta name="description" content="([^"]+)"', html)
    ogdm = re.search(r'<meta property="og:description" content="([^"]+)"', html)
    assert dm and ogdm and dm.group(1) == ogdm.group(1)
    assert 50 <= len(dm.group(1).replace("&amp;", "&")) <= 160

    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["author"]["name"] == "Jonathon Henderson"
    assert ld["offers"]["price"] == "0"

    assert _png_size(OG_PNG) == (1200, 630)
    assert OG_PNG.stat().st_size < 256 * 1024


def test_css_and_js_hygiene_safety_and_44px_rules():
    css = CSS.read_text(encoding="utf-8")
    decl = set(re.findall(r"(--orc-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--orc-[a-z0-9-]+)\)", css))
    assert decl == used and len(decl) == 21
    assert "prefers-reduced-motion: reduce" in css
    assert "@media print" in css and "size: letter;" in css
    assert "http://" not in css and "https://" not in css
    zvals = [int(z) for z in re.findall(r"z-index\s*:\s*([0-9]+)", css)]
    assert zvals and all(z <= 1000 for z in zvals)
    m_range = re.search(r'input\[type="range"\]\s*\{([^}]+)\}', css)
    assert m_range and "min-height: 44px;" in m_range.group(1)
    m_foot = re.search(r"\.orc-foot\s+a\s*\{([^}]+)\}", css)
    assert m_foot and "min-height: 44px;" in m_foot.group(1) and "display: inline-flex;" in m_foot.group(1)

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
    js = JS.read_text(encoding="utf-8")
    for path in (HTML, CSS, JS, DATA_JS):
        assert ("inner" + "HTML") not in path.read_text(encoding="utf-8")
    for tok in forbidden:
        assert tok not in js, f"Forbidden JS pattern: {tok}"
    for u in re.findall(r"https?://[^\s\"'<>]+", js):
        assert u == "http://www.w3.org/2000/svg"
    assert len(set(re.findall(r'"(svg-orc-[0-9a-z-]+)"', js))) == 8
    assert "ArrowRight" in js and "ArrowLeft" in js and "Home" in js and "End" in js
    assert "/^[=+\\-@\\t\\r]/" in js


def test_minimal_additive_registrations():
    pc = PRINT_CHECKLIST.read_text(encoding="utf-8")
    for href in (
        "datalist-dialog-time-output-contrast-lab.html",
        "link-social-css-jsonld-og-inventory-lab.html",
        "oss-rag-cua-h3-showcase-lab.html",
    ):
        assert href in pc, f"print-checklist.html missing {href}"

    idx_html = INDEX_HTML.read_text(encoding="utf-8")
    for href in (
        "datalist-dialog-time-output-contrast-lab.html",
        "link-social-css-jsonld-og-inventory-lab.html",
        "oss-rag-cua-h3-showcase-lab.html",
    ):
        assert f'href="{href}"' in idx_html, f"index.html missing {href}"
    assert idx_html.count('data-owner-url=""') >= 2

    aud_html = AUDIT_HTML.read_text(encoding="utf-8")
    for href in (
        "datalist-dialog-time-output-contrast-lab.html",
        "link-social-css-jsonld-og-inventory-lab.html",
        "oss-rag-cua-h3-showcase-lab.html",
    ):
        assert f'href="{href}"' in aud_html, f"audit.html missing {href}"

    pg = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert "oss-rag-cua-h3-showcase-lab.html" in pg and "PF-56" in pg
    assert pg.index("link-social-css-jsonld-og-inventory-lab.html") < pg.index("oss-rag-cua-h3-showcase-lab.html")

    locs = {el.text for el in ET.parse(SITEMAP).iter() if el.tag.endswith("loc")}
    assert f"{BASE}oss-rag-cua-h3-showcase-lab.html" in locs
    assert f"{BASE}oss-rag-cua-h3-showcase-lab.html" in LLMS.read_text(encoding="utf-8")
