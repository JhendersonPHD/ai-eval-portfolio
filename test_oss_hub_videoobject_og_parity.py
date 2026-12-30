#!/usr/bin/env python3
"""test_oss_hub_videoobject_og_parity.py — VideoObject JSON-LD <-> OG-tag
parity across the OSS hub page surface (wave 233, mm4_ci_portfolio).

Surface derivation is NOT a hand-typed list: the pages come from the
launcher island ``site/oss-suite-data.js`` via
``scripts/check_oss_hub_validation.surface_from_island`` (hub + every
explorer href target, fragment-only hrefs resolving to the hub). The W230
hook tool (``tools/hook_clip_parity_audit.py``, H4) pins the hook-side
VO<-><video>-embed chain site-wide; this module is the OG-side parity pin
for the same page family: an Open Graph video group (og:video /
og:video:secure_url / og:image poster) must agree with the schema.org
VideoObject JSON-LD on the same page, per Google's required properties
(name, contentUrl, thumbnailUrl — thumbnailUrl an absolute URL) and ogp.me
group semantics (og:video:secure_url is a group alias of og:video).

Laws (kinds emitted by ``_audit``):
  V1 ogv_without_videoobject — an og:video URL with no page VideoObject
     whose contentUrl equals it.
  V2 videoobject_without_ogv — a page VideoObject whose contentUrl is in
     neither the og:video nor the og:video:secure_url set.
  V3 ogv_thumb_image_mismatch — a VideoObject thumbnailUrl (absolute)
     matching none of the page's og:image URLs.
  V4 vo_missing_thumb — a VideoObject without a non-empty thumbnailUrl
     (Google required property).
  V5 vo_thumb_relative — a VideoObject thumbnailUrl that is not absolute
     (Google recommends absolute; relative breaks social crawlers).
  V6 vo_media_missing_on_disk — a VideoObject contentUrl/thumbnailUrl
     under SITE_BASE whose file is absent from the site tree.

Behavioral invariants, not frozen state: the 30s-explainer wiring waves
(mission PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22) are landing per page;
until a page's VideoObject/OG pair is aligned it sits in KNOWN_DRIFT
below. A NEW drift, a deleted ledger row, or a fixed-but-unpruned row all
fail the ledger test — the ledger is the debt register the video-overhaul
waves decrement. ``run_live_audit`` is also usable standalone to print the
current drift.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
SITE_BASE = "https://jonathonhendersonphd.com"

_spec = importlib.util.spec_from_file_location(
    "oss_hub_validation_mod", REPO / "scripts" / "check_oss_hub_validation.py")
MOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MOD)

_OGV = re.compile(
    r'<meta\b[^>]*\bproperty=["\']og:video["\']'
    r'[^>]*\bcontent=["\']([^"\']*)["\']', re.I)
_OGV_SECURE = re.compile(
    r'<meta\b[^>]*\bproperty=["\']og:video:secure_url["\']'
    r'[^>]*\bcontent=["\']([^"\']*)["\']', re.I)
_OGI = re.compile(
    r'<meta\b[^>]*\bproperty=["\']og:image["\']'
    r'[^>]*\bcontent=["\']([^"\']*)["\']', re.I)
_LD = re.compile(
    r'<script\b[^>]*\btype=["\']application/ld\+json["\']'
    r'[^>]*>(.*?)</script>', re.S | re.I)


def surface() -> list[str]:
    """Hub-surface page files (relative to site/), derived from the island."""
    return MOD.surface_from_island(MOD.load_island(SITE))["targets"]


def videoobject_nodes(text: str) -> list[dict[str, Any]]:
    """Every VideoObject node in any JSON-LD block (dict, list, @graph)."""
    nodes: list[dict[str, Any]] = []
    for raw in _LD.findall(text):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        stack: list[Any] = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                if node.get("@type") == "VideoObject":
                    nodes.append(node)
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
    return nodes


def _abs(value: str) -> str:
    return value if value.startswith("http") else SITE_BASE + value


def _audit(text: str, site_root: Path | None = None) -> list[tuple[str, str]]:
    """Pure VideoObject<->OG parity audit of one page.

    Returns (kind, asset) pairs; asset is the offending URL's tail (path
    under SITE_BASE for absolute URLs, raw value otherwise). ``site_root``
    enables the V6 on-disk law.
    """
    ogv = [m.group(1) for m in _OGV.finditer(text)]
    ogv_set = set(ogv) | {m.group(1) for m in _OGV_SECURE.finditer(text)}
    images = {m.group(1) for m in _OGI.finditer(text)}
    vos = videoobject_nodes(text)
    cu = {str(n.get("contentUrl")) for n in vos if n.get("contentUrl")}
    findings: list[tuple[str, str]] = []
    for url in sorted(ogv):
        if url not in cu:
            findings.append(("ogv_without_videoobject", _tail(url)))
    for node in vos:
        content = str(node.get("contentUrl") or "")
        if content not in ogv_set:
            findings.append(("videoobject_without_ogv", _tail(content)))
        thumb = node.get("thumbnailUrl")
        if not thumb:
            findings.append(("vo_missing_thumb", _tail(content)))
        elif not str(thumb).startswith("http"):
            findings.append(("vo_thumb_relative", str(thumb)))
        elif images and all(_abs(i) != _abs(str(thumb)) for i in images):
            findings.append(("ogv_thumb_image_mismatch", _tail(str(thumb))))
        if site_root is not None:
            for url in (content, str(thumb or "")):
                if url.startswith(SITE_BASE + "/media/"):
                    rel = url[len(SITE_BASE) + 1:].split("?")[0].split("#")[0]
                    if not (site_root / rel).is_file():
                        findings.append(("vo_media_missing_on_disk", _tail(url)))
    return findings


def _tail(url: str) -> str:
    return url[len(SITE_BASE):] if url.startswith(SITE_BASE) else url


def run_live_audit() -> list[tuple[str, str, str]]:
    """Full current drift over the hub surface: (page, kind, asset) rows."""
    rows: list[tuple[str, str, str]] = []
    for page in surface():
        text = (SITE / page).read_text(encoding="utf-8", errors="replace")
        for kind, asset in _audit(text, site_root=SITE):
            rows.append((page, kind, asset))
    return sorted(rows)


# Debt register for the video-overhaul wiring waves (2026-12-23 census,
# wave 233). Rows are REMOVED (never added to) as each page's VideoObject
# and OG tags are aligned; see module docstring.
KNOWN_DRIFT: list[tuple[str, str, str]] = [
    ("adversarial-guardrail-rag-eval.html", "ogv_without_videoobject",
     "/media/videos/adversarial-guardrail-rag-eval-30s.mp4"),
    ("coordinate-ruler-perceptual-gate.html", "ogv_thumb_image_mismatch",
     "/media/hooks/cua-ruler-bench-hook-12s.webp"),
    ("coordinate-ruler-perceptual-gate.html", "ogv_without_videoobject",
     "/media/videos/cs16-cua-grounding-30s.mp4"),
    ("coordinate-ruler-perceptual-gate.html", "videoobject_without_ogv",
     "/media/hooks/cua-ruler-bench-hook-12s.mp4"),
    ("jepa-occlusion-probe-walkthrough.html", "ogv_thumb_image_mismatch",
     "/media/hooks/jepa-occlusion-probe-hook-12s.webp"),
    ("jepa-occlusion-probe-walkthrough.html", "videoobject_without_ogv",
     "/media/hooks/jepa-occlusion-probe-hook-12s.mp4"),
    ("judge-drift-check-walkthrough.html", "ogv_thumb_image_mismatch",
     "/media/hooks/judge-drift-check-hook-12s.webp"),
    ("judge-drift-check-walkthrough.html", "videoobject_without_ogv",
     "/media/hooks/judge-drift-check-hook-12s.mp4"),
    ("mcp-firewall-scan-walkthrough.html", "ogv_thumb_image_mismatch",
     "/media/hooks/mcp-firewall-scan-hook-12s.webp"),
    ("mcp-firewall-scan-walkthrough.html", "ogv_without_videoobject",
     "/media/videos/mcp-firewall-scan-h3-hook-12s.mp4"),
    ("mcp-firewall-scan-walkthrough.html", "videoobject_without_ogv",
     "/media/hooks/mcp-firewall-scan-hook-12s.mp4"),
    ("meta-mcp-tool-discovery-firewall.html", "ogv_without_videoobject",
     "/media/videos/meta-mcp-tool-discovery-firewall-30s.mp4"),
    ("oss-tools-hub.html", "ogv_thumb_image_mismatch",
     "/media/hooks/mcp-firewall-scan-hook-12s.webp"),
    ("oss-tools-hub.html", "videoobject_without_ogv",
     "/media/hooks/mcp-firewall-scan-hook-12s.mp4"),
    ("otel-genai-trace-silent-zombie.html", "ogv_thumb_image_mismatch",
     "/media/hooks/agent-zombie-trace-hook-12s.webp"),
    ("otel-genai-trace-silent-zombie.html", "ogv_without_videoobject",
     "/media/videos/otel-genai-trace-silent-zombie-30s.mp4"),
    ("otel-genai-trace-silent-zombie.html", "videoobject_without_ogv",
     "/media/hooks/agent-zombie-trace-hook-12s.mp4"),
    ("rag-attack-matrix.html", "ogv_thumb_image_mismatch",
     "/media/hooks/rag-injection-fuzz-hook-12s.webp"),
    ("rag-attack-matrix.html", "videoobject_without_ogv",
     "/media/hooks/rag-injection-fuzz-hook-12s.mp4"),
]


# ---------------------------------------------------------------- fixtures

_HEAD = """<!doctype html>
<html><head>
<meta charset="utf-8">
<title>{title}</title>
{extra}
</head><body><span id="sim"></span></body></html>
"""


def _vo(**kw: Any) -> str:
    node: dict[str, Any] = {
        "@context": "https://schema.org", "@type": "VideoObject",
        "name": kw.get("name", "Fixture video"),
        "contentUrl": kw.get("content", SITE_BASE + "/media/videos/a.mp4"),
        "duration": kw.get("duration", "PT30S")}
    if "thumb" in kw:
        if kw["thumb"] is not None:
            node["thumbnailUrl"] = kw["thumb"]
    else:
        node["thumbnailUrl"] = SITE_BASE + "/media/videos/a.webp"
    return ('<script type="application/ld+json">'
            + json.dumps(node) + "</script>")


def _ogvideo(url: str, *, poster: str | None = None,
             secure: str | None = None) -> str:
    lines = [f'<meta property="og:video" content="{url}">']
    if secure is not None:
        lines.append(f'<meta property="og:video:secure_url" content="{secure}">')
    if poster is not None:
        lines.append(f'<meta property="og:image" content="{poster}">')
    lines.append('<meta property="og:video:width" content="1280">')
    lines.append('<meta property="og:video:type" content="video/mp4">')
    return "\n".join(lines)


def _write_page(tmp_path: Path, rel: str, extra: str) -> Path:
    site = tmp_path / "site"
    for asset in ("media/videos/a.mp4", "media/videos/a.webp"):
        (site / asset).parent.mkdir(parents=True, exist_ok=True)
        (site / asset).write_bytes(b"")
    page = site / rel
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(_HEAD.format(title="Fixture", extra=extra),
                    encoding="utf-8")
    return page


def _kinds(findings: list[tuple[str, str]]) -> list[str]:
    return [k for k, _ in findings]


# ------------------------------------------------------------------- tests

def test_clean_pair_emits_no_findings(tmp_path):
    v = SITE_BASE + "/media/videos/a.mp4"
    t = SITE_BASE + "/media/videos/a.webp"
    page = _write_page(tmp_path, "p.html",
                       "\n".join([_ogvideo(v, poster=t), _vo()]))
    assert _audit(page.read_text(), site_root=tmp_path / "site") == []


def test_v1_og_video_without_videoobject(tmp_path):
    v = SITE_BASE + "/media/videos/a.mp4"
    page = _write_page(tmp_path, "p.html", _ogvideo(v, poster=v + ".webp"))
    assert _kinds(_audit(page.read_text())) == ["ogv_without_videoobject"]


def test_v2_videoobject_outside_og_group(tmp_path):
    other = SITE_BASE + "/media/videos/z.mp4"
    page = _write_page(tmp_path, "p.html", "\n".join([
        _ogvideo(SITE_BASE + "/media/videos/a.mp4",
                 poster=SITE_BASE + "/media/videos/a.webp"),
        _vo(content=other)]))
    kinds = _kinds(_audit(page.read_text()))
    assert "videoobject_without_ogv" in kinds
    assert "ogv_without_videoobject" in kinds  # a.mp4 now unbacked


def test_v2_secure_url_counts_as_group(tmp_path):
    v = SITE_BASE + "/media/videos/a.mp4"
    page = _write_page(tmp_path, "p.html", "\n".join([
        _ogvideo(v, secure=v, poster=SITE_BASE + "/media/videos/a.webp"),
        _vo()]))
    assert "videoobject_without_ogv" not in _kinds(_audit(page.read_text()))


def test_v3_poster_mismatch_and_multi_image(tmp_path):
    v = SITE_BASE + "/media/videos/a.mp4"
    page = _write_page(tmp_path, "p.html", "\n".join([
        _ogvideo(v, poster=SITE_BASE + "/media/videos/other.webp"),
        _vo()]))
    assert "ogv_thumb_image_mismatch" in _kinds(_audit(page.read_text()))
    # second og:image matching the thumbnail clears the law
    page = _write_page(tmp_path, "q.html", "\n".join([
        _ogvideo(v, poster=SITE_BASE + "/media/videos/other.webp"),
        f'<meta property="og:image" content="{SITE_BASE}/media/videos/a.webp">',
        _vo()]))
    assert "ogv_thumb_image_mismatch" not in _kinds(_audit(page.read_text()))


def test_v4_missing_thumb_and_v5_relative_thumb(tmp_path):
    v = SITE_BASE + "/media/videos/a.mp4"
    page = _write_page(tmp_path, "p.html", "\n".join([
        _ogvideo(v, poster=SITE_BASE + "/media/videos/a.webp"),
        _vo(thumb=None)]))
    assert _kinds(_audit(page.read_text())) == ["vo_missing_thumb"]
    page = _write_page(tmp_path, "q.html", "\n".join([
        _ogvideo(v, poster=SITE_BASE + "/media/videos/a.webp"),
        _vo(thumb="/media/videos/a.webp")]))
    assert _kinds(_audit(page.read_text())) == ["vo_thumb_relative"]


def test_v6_media_must_exist_on_disk(tmp_path):
    v = SITE_BASE + "/media/videos/gone.mp4"
    t = SITE_BASE + "/media/videos/gone.webp"
    page = _write_page(tmp_path, "p.html", "\n".join([
        _ogvideo(v, poster=t), _vo(content=v, thumb=t)]))
    kinds = _kinds(_audit(page.read_text(), site_root=tmp_path / "site"))
    assert kinds == ["vo_media_missing_on_disk", "vo_media_missing_on_disk"]


def test_videoobject_found_in_graph_and_list_wrappers(tmp_path):
    v = SITE_BASE + "/media/videos/a.mp4"
    node = {"@context": "https://schema.org", "@type": "VideoObject",
            "name": "n", "contentUrl": v,
            "thumbnailUrl": SITE_BASE + "/media/videos/a.webp"}
    for wrapper in (json.dumps([node]),
                    json.dumps({"@graph": [node]})):
        block = '<script type="application/ld+json">' + wrapper + "</script>"
        page = _write_page(tmp_path, "p.html",
                           "\n".join([_ogvideo(
                               v, poster=SITE_BASE + "/media/videos/a.webp"),
                               block]))
        assert _audit(page.read_text(), site_root=tmp_path / "site") == []


def test_live_surface_derives_from_island():
    targets = surface()
    assert targets == sorted(set(targets))
    assert "oss-tools-hub.html" in targets
    assert len(targets) >= 9
    for page in targets:
        assert (SITE / page).is_file()


def test_live_drift_matches_ledger_exactly():
    """New drift fails; a fixed page whose ledger row was not pruned also
    fails (deliberate — the ledger is the overhaul waves' progress bar)."""
    assert run_live_audit() == sorted(KNOWN_DRIFT)


def test_live_referenced_media_all_on_disk():
    """V6 holds on the live tree: every hub-surface VideoObject asset file
    exists (never a ledger-able drift — a missing file is a broken link)."""
    missing = [row for row in run_live_audit()
               if row[1] == "vo_media_missing_on_disk"]
    assert missing == []


def test_ledger_rows_are_consistent_with_kinds():
    assert KNOWN_DRIFT == sorted(KNOWN_DRIFT)
    assert len(KNOWN_DRIFT) == len(set(KNOWN_DRIFT))
    valid = {"ogv_without_videoobject", "videoobject_without_ogv",
             "ogv_thumb_image_mismatch", "vo_missing_thumb",
             "vo_thumb_relative", "vo_media_missing_on_disk"}
    pages = set(surface())
    for page, kind, asset in KNOWN_DRIFT:
        assert kind in valid, (page, kind)
        assert page in pages, page
        assert asset.startswith("/") or asset == ""
