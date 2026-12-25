"""Wave 59 (PF-27) verification tests for Video, VTT Chapter-Cue, Poster-Dims,
Srcset & Media-Orphan Studio (`site/media-video-qa-lab.html`).

Offline, stdlib-only checks covering:
- Verbatim sanitized parity with all 11 read-only reports/*.json audits
  (6 site-audit + 2 fixture-sweep + 3 synthetic, N = 685 primary items)
- Read-only live disk stat() snapshot parity for 34 unique poster files
- Metadata & line-count parity for all 8 copy-only scripts/*.py tools (2,637L)
- Zero local home/tmp paths (pii_paths=0) and zero raw RFC1918 private LAN IPs
- 4 accessible ARIA-tabbed inline-SVG workbenches (tablist/tab/tabpanel)
- Accessible <details> table twins, CSV/JSON Blob export, copy-only CLI blocks
- site-search.css / site-search-index.js / site-search.js mount
- Zero inline event handlers or inline style= attributes
- Favicon parity, canonical URL, 1200x630 PNG OG card, OG/Twitter meta,
  WebApplication JSON-LD, zero external CDNs
- CSS custom-property hygiene (zero unused --mvq-* tokens), prefers-reduced-motion,
  @media print (<=2-page brief), >=44px tap targets
- JS strict textContent-only XSS safety (no innerHTML/outerHTML/insertAdjacentHTML/
  document.write/.style./setAttribute("style")
- Minimal additive registration in playground.html, sitemap.xml, llms.txt
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HTML = SITE / "media-video-qa-lab.html"
CSS = SITE / "media-video-qa-lab.css"
JS = SITE / "media-video-qa-lab.js"
DATA_JS = SITE / "media-video-qa-lab-data.js"
OG_PNG = SITE / "media/social/og/media-video-qa-lab.png"
PLAYGROUND_HTML = SITE / "playground.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
LAB_IDS = (
    "vtt-timeline",
    "video-poster",
    "img-quality",
    "orphan-registry",
)
SOURCE_SPECS = (
    ("vtt_registry_parity", "reports/vtt-registry-parity-audit.json", "site-audit", "lab1", 49),
    ("chapter_cue_audit", "reports/chapter-cue-audit.json", "fixture-sweep", "lab1", 33),
    ("caption_cue_overlap", "reports/caption-cue-overlap-2026-12-24.json", "fixture-sweep", "lab1", 33),
    ("video_duration_meta", "reports/video-duration-meta-2026-12-24.json", "site-audit", "lab2", 52),
    ("video_poster_dims", "reports/video-poster-dims-audit-2026-12-24.json", "site-audit", "lab2", 55),
    ("video_poster_budget", "reports/video-poster-budget-audit.json", "synthetic", "lab2", 1),
    ("srcset_audit", "reports/srcset-audit.json", "synthetic", "lab3", 1),
    ("image_hints_audit", "reports/image-hints-audit.json", "synthetic", "lab3", 4),
    ("img_alt_context", "reports/W129-IMG-ALT-CONTEXT-AUDIT.json", "site-audit", "lab3", 152),
    ("w131_media_orphan", "reports/W131-MEDIA-ORPHAN-AUDIT.json", "site-audit", "lab4", 149),
    ("portfolio_asset_orphans", "reports/portfolio-asset-orphans-2026-12-24.json", "site-audit", "lab4", 156),
)
SCRIPT_PATHS = (
    "scripts/video_duration_meta_cli.py",
    "scripts/video_poster_dims_cli.py",
    "scripts/caption_cue_overlap_cli.py",
    "scripts/portfolio_asset_orphan_cli.py",
    "scripts/image_srcset_coverage_cli.py",
    "scripts/img_lazy_loading_audit_cli.py",
    "scripts/check_video_explainer_parity.py",
    "scripts/check_visual_asset_suite.py",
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
        return s
    if isinstance(obj, list):
        return [_sanitize(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    return obj


def test_data_bundle_matches_eleven_reports_and_eight_scripts():
    bundle = _load_js_object(DATA_JS, "window.MEDIA_VIDEO_QA_LAB_DATA = ")
    assert bundle["schema"] == "l3-portfolio/media-video-qa-lab-data/v1"
    assert bundle["wave"] == "W59-2"
    assert bundle["feature_id"] == "PF-27"
    assert bundle["pii_paths"] == 0
    assert bundle["n_datasets"] == 11
    assert bundle["n_site_audit"] == 6
    assert bundle["n_fixture_sweep"] == 2
    assert bundle["n_synthetic"] == 3
    assert bundle["n_primary_total"] == sum(s[4] for s in SOURCE_SPECS) == 685
    assert bundle["n_parity_scripts"] == 8

    src_by_key = {s["key"]: s for s in bundle["sources"]}
    total_bytes = 0
    for key, rel_path, prov, lab, expected_n in SOURCE_SPECS:
        raw_bytes = (ROOT / rel_path).read_bytes()
        total_bytes += len(raw_bytes)
        expected = _sanitize(json.loads(raw_bytes.decode("utf-8")))
        assert bundle[key] == expected, f"Mismatch for {key} vs {rel_path}"
        assert src_by_key[key]["provenance"] == prov
        assert src_by_key[key]["lab"] == lab
        assert src_by_key[key]["n_primary"] == expected_n
        assert src_by_key[key]["path"] == rel_path
        assert src_by_key[key]["bytes"] == len(raw_bytes)
    assert bundle["sources_total_bytes"] == total_bytes

    # Companion live disk stat snapshot for all unique posters
    poster_paths = {
        r["poster_path"]
        for p in bundle["video_poster_dims"]["pages"]
        for r in p.get("records", [])
        if r.get("poster_path")
    }
    assert set(bundle["measured_poster_bytes"].keys()) == poster_paths
    assert len(bundle["measured_poster_bytes"]) == 34
    for pp, sz in bundle["measured_poster_bytes"].items():
        assert (SITE / pp).stat().st_size == sz

    # Script parity cards
    scripts = bundle["parity_scripts"]
    assert [s["path"] for s in scripts] == list(SCRIPT_PATHS)
    total_lines = 0
    for sc in scripts:
        p = ROOT / sc["path"]
        txt = p.read_text(encoding="utf-8")
        lines = len(txt.splitlines())
        total_lines += lines
        assert sc["lines"] == lines
        assert sc["bytes"] == len(txt.encode("utf-8"))
        assert sc["cmd"].startswith("python3 scripts/")
    assert bundle["parity_scripts_lines_total"] == total_lines == 2637

    # Key numerical invariants
    assert bundle["vtt_registry_parity"]["counts"]["video_cards"] == 49
    assert bundle["vtt_registry_parity"]["law_counts"] == {f"V{i}": 0 for i in range(1, 8)}
    assert bundle["chapter_cue_audit"]["n_files"] == 8
    assert bundle["chapter_cue_audit"]["n_findings"] == 25
    assert bundle["caption_cue_overlap"]["findings"] == 9
    assert bundle["video_duration_meta"]["summary"]["videoobjects_checked"] == 52
    assert bundle["video_duration_meta"]["summary"]["advisories"] == 11
    assert bundle["video_poster_dims"]["summary"]["findings"] == 1
    assert bundle["video_poster_budget"]["entries_seen"] == 1
    assert bundle["srcset_audit"]["srcset_images"] == 1
    assert bundle["image_hints_audit"]["rc"] == 1
    assert bundle["img_alt_context"]["census"]["img_elements"] == 152
    assert bundle["w131_media_orphan"]["census"]["dead_references"] == 1
    assert bundle["portfolio_asset_orphans"]["census"]["orphan_count"] == 10

    raw_data = DATA_JS.read_text(encoding="utf-8")
    assert str(Path.home()) not in raw_data
    assert "/home/" not in raw_data
    assert "/dev/shm/" not in raw_data
    assert not RFC1918_RE.search(raw_data)


def test_html_head_og_favicons_search_jsonld_and_zero_cdn():
    text = HTML.read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in text
    assert len(re.findall(r"<h1\b", text)) == 1
    assert f'<link rel="canonical" href="{BASE}media-video-qa-lab.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/media-video-qa-lab.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/media-video-qa-lab.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert _png_size(OG_PNG) == (1200, 630)

    assert 'href="site-search.css"' in text
    assert 'src="site-search-index.js"' in text
    assert 'src="site-search.js"' in text
    assert 'src="media-video-qa-lab-data.js"' in text
    assert 'src="media-video-qa-lab.js"' in text
    assert "data-site-search-open" in text
    assert text.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in text
    assert not INLINE_HANDLER_RE.search(text)
    assert not INLINE_STYLE_RE.search(text)

    ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert ld_m
    ld = json.loads(ld_m.group(1))
    assert ld["@type"] == "WebApplication"
    assert ld["url"] == f"{BASE}media-video-qa-lab.html"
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
    assert 'id="mvq-print-brief"' in text
    for _, rel_path, _, _, _ in SOURCE_SPECS:
        assert rel_path in text, f"Missing provenance citation: {rel_path}"


def test_css_custom_prop_hygiene_print_motion_and_js_xss_safety():
    css = CSS.read_text(encoding="utf-8")
    declared = set(re.findall(r"(--mvq-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--mvq-[a-z0-9-]+)\)", css))
    assert declared, "Expected --mvq-* custom properties"
    unused = declared - used
    assert not unused, f"Unused CSS custom properties: {sorted(unused)}"
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "min-height: 44px" in css
    assert ".mvq-print-brief" in css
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


def test_additive_registration_in_playground_sitemap_and_llms():
    pg = PLAYGROUND_HTML.read_text(encoding="utf-8")
    assert 'href="media-video-qa-lab.html"' in pg
    assert "PF-27" in pg

    tree = ET.parse(SITEMAP)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {n.text for n in tree.findall(".//s:loc", ns)}
    assert f"{BASE}media-video-qa-lab.html" in locs

    llms = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}media-video-qa-lab.html" in llms
