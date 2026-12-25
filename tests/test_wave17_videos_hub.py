"""Wave 17 (PF-6) + W14-3 P1/P2 verification tests for the unified Video Hub.

Offline, stdlib-only checks covering:
- All 47 local MP4 files unified in site/videos.html (manifest 24 + hooks 8 + extras + social captioned)
- Both previously unreferenced social captioned MP4s surfaced & filterable
- Valid ItemList + VideoObject JSON-LD (47 entries, valid fields)
- Local WebP posters and valid deep-dive case-study links (zero 404s)
- Zero external CDNs/fonts/tracking URLs
- Favicon parity, canonical URL, 1200x630 PNG OG cards (videos, index, mcp-firewall-scan-walkthrough)
- W14-3 P1 & P2 fixes + sitemap.xml & llms.txt & index.html registration
- prefers-reduced-motion and 44px tap targets
"""
from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
VIDEOS_HTML = SITE / "videos.html"
VIDEOS_CSS = SITE / "videos-hub.css"
VIDEOS_JS = SITE / "videos-hub.js"
OG_VIDEOS = SITE / "media/social/og/videos.png"
INDEX_HTML = SITE / "index.html"
MCP_HTML = SITE / "mcp-firewall-scan-walkthrough.html"
RAG_MATRIX_HTML = SITE / "oss-tools/rag-injection-fuzz/rag-attack-matrix.html"
SITEMAP = SITE / "sitemap.xml"
LLMS = SITE / "llms.txt"

BASE = "https://jonathonhendersonphd.com/"
UNREFERENCED_BEFORE = {
    "media/social/judge_drift_scale_swap_hook_captions.mp4",
    "media/social/rag_injection_fuzz_amber_chunk_hook_captions.mp4",
}


def _png_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR", f"Not PNG: {path}"
    w, h = struct.unpack(">II", b[16:24])
    return w, h


def _extract_catalog(text: str) -> list[dict]:
    m = re.search(
        r'<script type="application/json" id="videos-catalog">(.*?)</script>',
        text,
        re.S,
    )
    assert m, "Missing #videos-catalog JSON block"
    return json.loads(m.group(1))


def _extract_jsonld(text: str) -> dict:
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    assert m, "Missing JSON-LD block"
    return json.loads(m.group(1))


def test_all_47_mp4s_and_previously_unreferenced_clips_present():
    disk_mp4s = {p.relative_to(SITE).as_posix() for p in SITE.glob("media/**/*.mp4")}
    assert len(disk_mp4s) == 47, f"Expected 47 MP4s on disk, got {len(disk_mp4s)}"

    catalog = _extract_catalog(VIDEOS_HTML.read_text(encoding="utf-8"))
    catalog_mp4s = [item["mp4"] for item in catalog]
    assert len(catalog_mp4s) == 47
    assert len(set(catalog_mp4s)) == 47
    assert set(catalog_mp4s) == disk_mp4s

    for rel in UNREFERENCED_BEFORE:
        entry = next(x for x in catalog if x["mp4"] == rel)
        assert "social-captioned" in entry["categories"], rel


def test_manifest_and_hooks_entries_all_unified():
    catalog = _extract_catalog(VIDEOS_HTML.read_text(encoding="utf-8"))
    catalog_mp4s = {item["mp4"] for item in catalog}

    manifest = json.loads((SITE / "media/videos/manifest.json").read_text(encoding="utf-8"))
    assert len(manifest) == 24
    for e in manifest:
        assert f"media/videos/{e['mp4']}" in catalog_mp4s, e["slug"]

    hooks = json.loads((SITE / "media/hooks/hooks.json").read_text(encoding="utf-8"))
    assert len(hooks) == 8
    for e in hooks:
        assert f"media/hooks/{e['mp4']}" in catalog_mp4s, e["slug"]


def test_posters_and_deep_dive_links_exist_on_disk():
    catalog = _extract_catalog(VIDEOS_HTML.read_text(encoding="utf-8"))
    for item in catalog:
        assert (SITE / item["mp4"]).is_file(), item["mp4"]
        assert item["poster"].endswith(".webp"), item["poster"]
        assert (SITE / item["poster"]).is_file(), item["poster"]
        assert item["deep_dives"], f"Missing deep_dives for {item['slug']}"
        for dd in item["deep_dives"]:
            assert (SITE / dd["href"]).is_file(), f"Broken link {dd['href']} in {item['slug']}"


def test_jsonld_itemlist_and_videoobject_valid():
    data = _extract_jsonld(VIDEOS_HTML.read_text(encoding="utf-8"))
    assert data["@context"] == "https://schema.org"
    graph = data["@graph"]
    col = next(n for n in graph if n.get("@type") == "CollectionPage")
    il = col["mainEntity"]
    assert il["@type"] == "ItemList"
    assert il["numberOfItems"] == 47
    elems = il["itemListElement"]
    assert len(elems) == 47

    required = ("name", "description", "thumbnailUrl", "contentUrl", "uploadDate", "duration")
    for idx, el in enumerate(elems, 1):
        assert el["@type"] == "ListItem"
        assert el["position"] == idx
        vo = el["item"]
        assert vo["@type"] == "VideoObject"
        for k in required:
            assert vo.get(k), f"Missing {k} on VideoObject #{idx}"
        assert vo["contentUrl"].startswith(BASE)
        assert vo["thumbnailUrl"].startswith(BASE)
        assert vo["duration"].startswith("PT") and vo["duration"].endswith("S")


def test_head_meta_og_card_favicons_and_zero_cdn():
    text = VIDEOS_HTML.read_text(encoding="utf-8")
    assert f'<link rel="canonical" href="{BASE}videos.html">' in text
    assert f'<meta property="og:image" content="{BASE}media/social/og/videos.png">' in text
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/videos.png">' in text
    assert '<link rel="icon" href="favicon.ico" sizes="any">' in text
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in text
    assert 'preload="none"' in text
    assert _png_size(OG_VIDEOS) == (1200, 630)

    # Zero external hosts (only canonical site origin and schema.org)
    for url in re.findall(r"https?://[^\"'\s<>]+", text):
        assert url.startswith(BASE) or url.startswith("https://schema.org"), f"External URL: {url}"

    css_text = VIDEOS_CSS.read_text(encoding="utf-8")
    assert "http://" not in css_text and "https://" not in css_text
    assert "@media (prefers-reduced-motion: reduce)" in css_text
    assert "min-height: 44px" in css_text

    js_text = VIDEOS_JS.read_text(encoding="utf-8")
    assert "http://" not in js_text and "https://" not in js_text


def test_w14_3_og_restores_and_mobile_tap_targets():
    idx = INDEX_HTML.read_text(encoding="utf-8")
    assert f'<meta property="og:image" content="{BASE}media/social/og/index.png">' in idx
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/index.png">' in idx
    assert 'href="videos.html"' in idx
    assert _png_size(SITE / "media/social/og/index.png") == (1200, 630)

    mcp = MCP_HTML.read_text(encoding="utf-8")
    assert f'<meta property="og:image" content="{BASE}media/social/og/mcp-firewall-scan-walkthrough.png">' in mcp
    assert f'<meta name="twitter:image" content="{BASE}media/social/og/mcp-firewall-scan-walkthrough.png">' in mcp
    assert _png_size(SITE / "media/social/og/mcp-firewall-scan-walkthrough.png") == (1200, 630)

    rag = RAG_MATRIX_HTML.read_text(encoding="utf-8")
    assert "@media (max-width:720px)" in rag
    assert "min-height:44px" in rag


def test_sitemap_and_llms_register_videos_html():
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(SITEMAP.read_text(encoding="utf-8"))
    locs = [el.find("s:loc", ns).text for el in root.findall("s:url", ns)]
    assert locs.count(f"{BASE}videos.html") == 1

    llms_text = LLMS.read_text(encoding="utf-8")
    assert f"{BASE}videos.html" in llms_text


def test_filter_chips_present():
    text = VIDEOS_HTML.read_text(encoding="utf-8")
    for label in ("All", "30s Explainers", "12s Hooks", "Social Captioned", "Flagship Systems"):
        assert label in text, f"Missing filter chip: {label}"
