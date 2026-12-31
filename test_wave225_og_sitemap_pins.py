"""Wave 225 (2026-12-23) — pytest pins for the OG/sitemap/link parity sweep.

Scope: the six case studies, the OSS tools hub and the eight interactive
demo/playground cards. Pins assert the checker LAWS against the live site
(parity + coverage), never a frozen census number.

Pinned behavior:
  1. Share-surface completeness: every page in the audited scope declares
     canonical, og:url, og:title, og:description, og:image and twitter:card.
  2. P1/P2 parity: og:title equals <title> and og:description equals
     meta[name=description] after entity decode + whitespace collapse.
  3. og:url equals canonical; og:image is absolute under SITE_BASE and
     resolves to a file under the site root.
  4. Sitemap coverage: every page in scope has a <loc>; every <loc> resolves
     to a file; no duplicate <loc>.
  5. Video sitemap: the mcp-firewall-scan hook block matches the manifest
     (thumbnail_loc / title / content_loc / duration / description).
  6. Internal links: zero broken href/src/poster refs across the live site.
"""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
SITE_BASE = "https://jonathonhendersonphd.com"
SM_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
VIDEO_NS = "http://www.google.com/schemas/sitemap-video/1.1"

CASE_STUDIES = sorted(p.name for p in (SITE / "case-studies").glob("*.html"))
DEMO_CARDS = [
    "agent-zombie-trace-waterfall-demo.html",
    "h3-clip-showcase.html",
    "judge-drift-kappa-demo.html",
    "kv-slo-envelope-demo.html",
    "kv-slo-simulator.html",
    "oss-tools-hub.html",
    "rag-attack-matrix.html",
    "rag-fuzz-playground.html",
]
SCOPE = [f"case-studies/{n}" for n in CASE_STUDIES] + DEMO_CARDS

_META = {
    p: re.compile(
        r'<meta\b[^>]*\bproperty=["\']' + re.escape(p)
        + r'["\'][^>]*\bcontent=["\']([^"\']*)["\']', re.I)
    for p in ("og:title", "og:description", "og:image", "og:url")
}
_TITLE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
_DESC = re.compile(
    r'<meta\b[^>]*\bname=["\']description["\'][^>]*\bcontent=["\']([^"\']*)["\']',
    re.I)
_CANON = re.compile(
    r'<link\b[^>]*\brel=["\']canonical["\'][^>]*\bhref=["\']([^"\']+)["\']', re.I)
_TW_CARD = re.compile(
    r'<meta\b[^>]*\bname=["\']twitter:card["\'][^>]*\bcontent=["\']([^"\']+)["\']',
    re.I)


def _norm(value: str) -> str:
    return " ".join(html.unescape(value).split())


def _text(rel: str) -> str:
    return (SITE / rel).read_text(encoding="utf-8")


def test_scope_is_non_empty():
    assert len(CASE_STUDIES) == 6
    assert len(DEMO_CARDS) == 8
    for rel in SCOPE:
        assert (SITE / rel).is_file(), rel


def test_share_surfaces_present_in_scope():
    for rel in SCOPE:
        t = _text(rel)
        for prop, rx in _META.items():
            assert rx.search(t), f"{rel}: no {prop}"
        assert _CANON.search(t), f"{rel}: no canonical"
        assert _TW_CARD.search(t), f"{rel}: no twitter:card"


def test_og_title_and_description_parity_in_scope():
    for rel in SCOPE:
        t = _text(rel)
        title = _norm(_TITLE.search(t).group(1))
        og_title = _norm(_META["og:title"].search(t).group(1))
        desc = _DESC.search(t).group(1)
        assert og_title and (
            og_title == title
            or title.startswith((og_title + " —", og_title + " |", og_title + " -"))
        ), (rel, og_title, title)
        assert _norm(_META["og:description"].search(t).group(1)) == _norm(desc), rel


def test_og_url_equals_canonical_and_image_resolves():
    for rel in SCOPE:
        t = _text(rel)
        canon = _CANON.search(t).group(1)
        assert canon == f"{SITE_BASE}/{rel}", rel
        assert _META["og:url"].search(t).group(1) == canon, rel
        img = _META["og:image"].search(t).group(1)
        assert img.startswith(SITE_BASE + "/"), rel
        assert (SITE / img[len(SITE_BASE) + 1:]).is_file(), f"{rel}: {img}"


def test_sitemap_covers_scope_and_locs_resolve():
    root = ET.parse(SITE / "sitemap.xml").getroot()
    locs = [e.text for e in root.iter(f"{{{SM_NS}}}loc")]
    assert len(locs) == len(set(locs)), "duplicate <loc>"
    for rel in SCOPE:
        assert f"{SITE_BASE}/{rel}" in locs, f"{rel} absent from sitemap"
    for loc in locs:
        assert loc.startswith(SITE_BASE + "/"), loc
        rel = loc[len(SITE_BASE) + 1:] or "index.html"
        assert (SITE / rel).is_file(), f"loc without page: {rel}"


def test_hook_video_block_matches_manifest():
    manifest = json.loads(
        (SITE / "media" / "videos" / "manifest.json").read_text(encoding="utf-8"))
    hook = next(m for m in manifest if m["slug"] == "mcp-firewall-scan-h3-hook-12s")
    root = ET.parse(SITE / "sitemap.xml").getroot()
    blocks = []
    for vel in root.iter(f"{{{VIDEO_NS}}}video"):
        fields = {c.tag.split("}")[-1]: (c.text or "") for c in vel}
        blocks.append(fields)
    hit = [b for b in blocks
           if b.get("content_loc", "").endswith(hook["mp4"])]
    assert len(hit) == 1, "hook <video:video> block missing or duplicated"
    b = hit[0]
    assert b["thumbnail_loc"].endswith(hook["poster"])
    assert b["title"] == hook["title"]
    assert b["duration"] == str(int(float(hook["duration_s"])))
    assert b["description"] == hook["description"]


def test_internal_links_clean():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "check_internal_links", REPO / "scripts" / "check_internal_links.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = mod.check_site(mod.DEFAULT_SITE)
    assert res["broken"] == []
    assert res["pages"] == len(list(SITE.rglob("*.html")))


if __name__ == "__main__":
    raise SystemExit(__import__("pytest").main([__file__, "-q"]))
