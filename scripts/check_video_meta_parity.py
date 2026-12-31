#!/usr/bin/env python3
"""check_video_meta_parity.py — og:video / twitter / video-sitemap parity verifier.

Wave 141 (2026-12-22, mm4_ci_portfolio, PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md).

The parity chain pinned here, for every 30s explainer in
``site/media/videos/manifest.json``::

    manifest.json  ->  deep-dive page <head> og:video* + og:image/twitter:image
                   ->  sitemap.xml <video:video> block under the page's <url>
                   ->  robots.txt keeps /media/videos/ crawlable

Stdlib only, no network, deterministic. Check mode is READ-ONLY; ``--inject``
repairs idempotently: manifest ``description`` fields (sourced from the
index.html VideoObject JSON-LD), the og:video block after ``og:image`` on the
14 deep-dive pages + index.html (hero video), ``og:image``/``twitter:image``
swapped to the video poster, and the video namespace + ``<video:video>`` blocks
in sitemap.xml.

Laws (violation kinds)
----------------------
L1 og-video-manifest — every ``og:video`` / ``og:video:secure_url`` GROUP on any
   page matches a manifest mp4 URL exactly (pages hosting several videos —
   multi-video deep dives — declare one group each; Wave 231 indexes ALL
   occurrences, not just the first); the Nth group's ``og:video:type`` ==
   ``video/mp4`` and ``og:video:width``/``og:video:height`` == that entry's
   declared dimensions (ffprobe-pinned 1280x720 default); legacy ``og:video``
   must equal its ``og:video:secure_url``.
   kinds: og_video_orphan, og_video_secure_missing, og_video_legacy_mismatch,
          og_video_type_mismatch, og_video_dim_mismatch
L2 coverage — every manifest entry's mp4 URL appears among the
   ``og:video:secure_url`` groups on its ``deep_dive`` page.
   kind: coverage_missing
L3 image-parity — a page declaring og:video for V has
   ``og:image`` == ``twitter:image`` == SITE/media/videos/V.poster and
   ``twitter:card`` == ``summary_large_image``.
   kinds: og_image_mismatch, twitter_image_mismatch, twitter_card_missing
L4 embed-parity — a page embedding >=1 manifest video declares og:video for at
   least one embedded video.                   kind: embed_without_ogvideo
L5 manifest-desc — every manifest entry carries a non-empty ``description``
   (the sitemap ``video:description`` source).  kind: manifest_description_missing
L6 sitemap-video — sitemap.xml declares the video namespace
   (``http://www.google.com/schemas/sitemap-video/1.1``) and every manifest
   video has its OWN ``<video:video>`` block under its deep_dive ``<loc>``
   (matched by ``content_loc``, so several videos may share one ``<url>``),
   with thumbnail_loc/title/content_loc == manifest values, duration ==
   int(duration_s) and description == manifest description (Google Search
   Central video-sitemap reference: thumbnail_loc + title + description
   required, content_loc recommended, duration 1-28800 s).
   kinds: sitemap_namespace_missing, sitemap_video_missing,
          sitemap_field_mismatch, sitemap_description_empty
L7 robots — robots.txt declares the absolute sitemap URL and the ``*`` group
   does not disallow /media/videos/ (every referenced URL must be crawlable).
   kinds: robots_sitemap_missing, robots_media_disallowed
L8 manifest media keys (Wave 401) — every entry carries non-empty ``mp4`` /
   ``poster`` KEYS, each key is a bare basename (never a path), no key is
   shared by two entries, and ``mp4`` == ``slug`` + ``.mp4``. The stem law
   pins the join ``_embed_slugs`` already assumes when it matches an embedded
   ``media/videos/<stem>.mp4`` against ``manifest_slugs``. File existence and
   byte sizes stay owned by ``port_media_manifest_cli.py`` (E7/E9/E11) and
   ``media_poster_paths_cli.py`` (M2) — this script grades keys, not bytes.
   kinds: manifest_key_missing, manifest_key_not_basename,
          manifest_key_duplicate, manifest_key_stem_mismatch
L9 VideoObject JSON-LD parity (Wave 401) — ``index.html`` declares exactly
   one ``VideoObject`` per manifest entry, keyed by
   ``contentUrl == SITE_BASE/media/videos/<mp4>``, with ``thumbnailUrl``
   containing the entry's poster URL, ``name`` starting with the manifest
   ``title``, and ``duration`` an ISO 8601 duration within
   ``DURATION_TOLERANCE_S`` of ``duration_s`` (the tolerance
   ``check_videoobject_jsonld.py`` V11 already uses). Grounding:
   https://developers.google.com/search/docs/appearance/structured-data/video
   (name / thumbnailUrl / uploadDate required; description / duration /
   contentUrl recommended) and https://schema.org/VideoObject.
   kinds: videoobject_missing, videoobject_duplicate,
          videoobject_field_mismatch, videoobject_duration_mismatch

Advisories (reported, never blocking — exit code unchanged)
----------------------------------------------------------
``videoobject_description_drift``  index.html node ``description`` differs
   from the manifest description the sitemap publishes (L6). Description is a
   *recommended* property and L6 already grades it at the sitemap layer, so a
   drift is surfaced with both strings rather than failing the chain.
``videoobject_unmanifested``       index.html declares a VideoObject whose
   mp4 is absent from the manifest (e.g. the portfolio intro video).

``scan()`` also emits the read-only ``explainer_backlog`` census: every
``<article>`` card on index.html whose deep-dive target has no manifest entry
and no embedded mp4, plus manifest deep dives that no card links. It is data,
not a violation — the missing 30s explainers are production work, not drift.

Exit codes: ``0`` clean, ``2`` violations, ``1`` usage/IO error.
CLI: ``--root PATH`` (default ``site/``), ``--json``, ``--inject``,
``--explainers`` (print the explainer backlog).
Importable: ``extract_page_facts``, ``sitemap_facts``, ``robots_facts``,
``videoobject_descriptions``, ``videoobject_nodes``, ``iso8601_seconds``,
``index_cards``, ``scan``, ``inject``, ``main``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape, unescape

SCHEMA = "l3-portfolio/video-meta-parity/v1"
SITE_BASE = "https://jonathonhendersonphd.com"
VIDEO_NS = "http://www.google.com/schemas/sitemap-video/1.1"
VIDEO_TYPE = "video/mp4"
VIDEO_WIDTH = "1280"
VIDEO_HEIGHT = "720"
INDEX_VIDEO_SLUG = "hero-project-overview-30s"
VO_NAME_SUFFIX = " (30-Second Explainer)"
TWITTER_CARD_OK = "summary_large_image"
# Same tolerance check_videoobject_jsonld.py V11 uses when it grades a node's
# duration against manifest duration_s, so the two scripts never disagree.
DURATION_TOLERANCE_S = 0.5

REPO = Path(__file__).resolve().parents[1]
DEFAULT_SITE = REPO / "site"

REQUIRED_FILES = ("index.html", "sitemap.xml", "robots.txt",
                  "media/videos/manifest.json")

_LD_BLOCK_RE = re.compile(
    r'<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.S | re.I,
)
_EMBED_RE = re.compile(r'<(?:video|source)\b[^>]*\bsrc=["\']([^"\']+)["\']', re.I)
_OG_IMAGE_LINE_RE = re.compile(r'\bproperty=["\']og:image["\']', re.I)
_TW_IMAGE_LINE_RE = re.compile(r'\bname=["\']twitter:image["\']', re.I)
_SECURE_PRESENT_RE = re.compile(r'\bproperty=["\']og:video:secure_url["\']', re.I)


def _meta_patterns(key: str, value: str) -> Tuple[re.Pattern, re.Pattern]:
    """Both attribute orders: key-then-content and content-then-key."""
    v = re.escape(value)
    a = re.compile(r'<meta\b[^>]*\b' + key + r'=["\']' + v + r'["\'][^>]*'
                   r'\bcontent=["\']([^"\']*)["\']', re.I)
    b = re.compile(r'<meta\b[^>]*\bcontent=["\']([^"\']*)["\'][^>]*'
                   r'\b' + key + r'=["\']' + v + r'["\']', re.I)
    return a, b


_META_PATTERNS: Dict[Tuple[str, str], Tuple[re.Pattern, re.Pattern]] = {}
for _k, _v in (
    ("property", "og:video"),
    ("property", "og:video:secure_url"),
    ("property", "og:video:type"),
    ("property", "og:video:width"),
    ("property", "og:video:height"),
    ("property", "og:image"),
    ("name", "twitter:image"),
    ("name", "twitter:card"),
):
    _META_PATTERNS[(_k, _v)] = _meta_patterns(_k, _v)


def _find_meta(text: str, key: str, value: str) -> Tuple[Optional[str], int]:
    """Return (content, 1-based line) of the first match, or (None, 0)."""
    for pat in _META_PATTERNS[(key, value)]:
        m = pat.search(text)
        if m:
            return m.group(1), text.count("\n", 0, m.start()) + 1
    return None, 0


def _find_all_meta(text: str, key: str, value: str) -> List[Tuple[str, int]]:
    """Every occurrence of the meta tag in document order, both attribute
    orders. A multi-video deep-dive page declares og:video /
    og:video:secure_url once per manifest entry, so first-match-only indexing
    hides everything after the first group."""
    hits: List[Tuple[str, int]] = []
    seen = set()
    for pat in _META_PATTERNS[(key, value)]:
        for m in pat.finditer(text):
            hit = (m.group(1), text.count("\n", 0, m.start()) + 1)
            if hit not in seen:
                seen.add(hit)
                hits.append(hit)
    hits.sort(key=lambda h: h[1])
    return hits


def extract_page_facts(text: str) -> Dict[str, Any]:
    """Per-page social/embed facts. Keys are the meta tag values; values are
    ``(content, line)`` tuples (``(None, 0)`` when absent) plus an ``embeds``
    list of ``(src, line)`` for every ``<video>``/``<source>`` src."""
    facts: Dict[str, Any] = {}
    for key, value in (
        ("property", "og:video"),
        ("property", "og:video:secure_url"),
        ("property", "og:video:type"),
        ("property", "og:video:width"),
        ("property", "og:video:height"),
        ("property", "og:image"),
        ("name", "twitter:image"),
        ("name", "twitter:card"),
    ):
        facts[value] = _find_meta(text, key, value)
    # All occurrences, not just the first: multi-video deep-dive pages
    # repeat the og:video group once per manifest entry.
    facts["og:video_all"] = _find_all_meta(text, "property", "og:video")
    facts["og:video:secure_url_all"] = _find_all_meta(
        text, "property", "og:video:secure_url")
    facts["og:video:type_all"] = _find_all_meta(text, "property",
                                                "og:video:type")
    facts["og:video:width_all"] = _find_all_meta(text, "property",
                                                 "og:video:width")
    facts["og:video:height_all"] = _find_all_meta(text, "property",
                                                  "og:video:height")
    facts["embeds"] = [
        (m.group(1), text.count("\n", 0, m.start()) + 1)
        for m in _EMBED_RE.finditer(text)
    ]
    return facts


def load_manifest(site: Path) -> List[Dict[str, Any]]:
    return json.loads((site / "media" / "videos" / "manifest.json").read_text(
        encoding="utf-8"))


def _expected_dims(entry: Optional[Dict[str, Any]]) -> Tuple[str, str]:
    """Expected og:video dimensions for a manifest entry: the entry's declared
    width/height (h3_generation for H3 hook clips) when present, else the
    ffprobe-pinned 1280x720 default every explainer video uses."""
    if entry is not None:
        for src in (entry.get("h3_generation"), entry):
            if isinstance(src, dict):
                w, h = src.get("width"), src.get("height")
                if w and h:
                    return str(w), str(h)
    return VIDEO_WIDTH, VIDEO_HEIGHT


def videoobject_descriptions(index_html: str) -> Dict[str, str]:
    """name -> description map from every VideoObject in the page's JSON-LD."""
    out: Dict[str, str] = {}
    for m in _LD_BLOCK_RE.finditer(index_html):
        try:
            data = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        nodes: List[Any] = []
        if isinstance(data, dict):
            graph = data.get("@graph")
            if isinstance(graph, list):
                nodes = graph
            else:
                nodes = [data]
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") == "VideoObject":
                name = str(node.get("name", ""))
                if name:
                    out[name] = str(node.get("description", ""))
    return out


def videoobject_nodes(index_html: str) -> List[Dict[str, Any]]:
    """Every ``VideoObject`` node in the page's JSON-LD, in document order.

    Returns ``[{"line": int, "node": dict}, ...]``. ``videoobject_descriptions``
    keeps its name->description shape for ``inject()``; this one keeps the whole
    node so L9 can grade contentUrl / thumbnailUrl / duration / uploadDate.
    """
    out: List[Dict[str, Any]] = []
    for m in _LD_BLOCK_RE.finditer(index_html):
        try:
            data = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        nodes: List[Any] = []
        if isinstance(data, list):
            nodes = data
        elif isinstance(data, dict):
            graph = data.get("@graph")
            nodes = graph if isinstance(graph, list) else [data]
        block_line = index_html.count("\n", 0, m.start()) + 1
        block_text = m.group(1)
        for node in nodes:
            if not (isinstance(node, dict)
                    and node.get("@type") == "VideoObject"):
                continue
            line = block_line
            cu = node.get("contentUrl")
            if isinstance(cu, str) and cu:
                at = block_text.find(cu)
                if at >= 0:
                    line = block_line + block_text.count("\n", 0, at)
            out.append({"line": line, "node": node})
    return out


_ISO8601_RE = re.compile(
    r"^P(?:(?P<d>\d+)D)?(?:T(?:(?P<h>\d+)H)?(?:(?P<m>\d+)M)?"
    r"(?:(?P<s>\d+(?:\.\d+)?)S)?)?$")


def iso8601_seconds(value: str) -> Optional[float]:
    """Total seconds of an ISO 8601 duration (``PT30S``, ``PT1M30S``,
    ``PT12.25S``, ``P1DT2H``). ``None`` when the string is not a duration or
    carries no time component at all."""
    if not isinstance(value, str):
        return None
    m = _ISO8601_RE.match(value.strip())
    if not m:
        return None
    if not any(m.group(k) is not None for k in ("d", "h", "m", "s")):
        return None
    total = 0.0
    for key, mult in (("d", 86400.0), ("h", 3600.0), ("m", 60.0), ("s", 1.0)):
        raw = m.group(key)
        if raw is not None:
            total += float(raw) * mult
    return total


_CARD_RE = re.compile(r"<article\b[^>]*>(.*?)</article>", re.S | re.I)
_LOCAL_HTML_RE = re.compile(r"""href=["']?([^"'\s>]+)""", re.I)
_NUM_LABEL_RE = re.compile(
    r'class=["\']?[^"\'>]*\bnum\b[^"\'>]*["\']?[^>]*>([^<]*)<', re.I)


def index_cards(index_html: str) -> List[Dict[str, Any]]:
    """Every ``<article>`` card on index.html with its local ``.html`` targets.

    ``{"line", "targets", "embeds_video", "label", "flagship"}`` — the raw
    material for the explainer-backlog census. Cards that only link off-site or
    to an anchor carry no targets and are skipped by the census.
    """
    cards: List[Dict[str, Any]] = []
    for m in _CARD_RE.finditer(index_html):
        opening = index_html[m.start():m.start() + m.group(0).find(">") + 1]
        body = m.group(1)
        targets: List[str] = []
        for href in _LOCAL_HTML_RE.findall(body):
            if href.endswith(".html") and "://" not in href and "#" not in href:
                if href not in targets:
                    targets.append(href)
        label = _NUM_LABEL_RE.search(body)
        cards.append({
            "line": index_html.count("\n", 0, m.start()) + 1,
            "targets": targets,
            "embeds_video": ".mp4" in body and "media/videos/" in body,
            "label": label.group(1).strip() if label else "",
            "flagship": "data-flagship" in opening,
        })
    return cards


def sitemap_facts(text: str) -> Dict[str, Any]:
    """Line-based XML facts: namespace presence + every ``<video:video>`` block
    (``loc``, block line, field dict) and the ``<url>`` block spans."""
    lines = text.splitlines()
    facts: Dict[str, Any] = {
        "namespace": False, "ns_line": 0, "videos": [], "url_blocks": [],
    }
    url_start = 0
    cur_loc: Optional[str] = None
    cur_video: Optional[Dict[str, str]] = None
    video_line = 0
    for i, raw in enumerate(lines, 1):
        s = raw.strip()
        if "<urlset" in s:
            facts["namespace"] = VIDEO_NS in s
            facts["ns_line"] = i
            continue
        if s == "<url>":
            url_start = i
            cur_loc = None
            continue
        if s == "</url>":
            if cur_loc:
                facts["url_blocks"].append((url_start, i, cur_loc))
            cur_loc = None
            continue
        if cur_loc is None and url_start:
            m = re.match(r"<loc>(.*?)</loc>", s)
            if m:
                cur_loc = unescape(m.group(1))
            continue
        if s == "<video:video>":
            cur_video = {}
            video_line = i
            continue
        if s == "</video:video>" and cur_video is not None:
            facts["videos"].append(
                {"loc": cur_loc, "line": video_line, "fields": cur_video})
            cur_video = None
            continue
        if cur_video is not None:
            m = re.match(r"<video:(\w+)>(.*?)</video:\1>", s)
            if m:
                cur_video[m.group(1)] = unescape(m.group(2))
    return facts


def robots_facts(text: str) -> Dict[str, Any]:
    """Sitemap lines + Disallow values grouped by User-agent."""
    sitemaps: List[Tuple[str, int]] = []
    groups: Dict[str, List[Tuple[str, int]]] = {}
    cur: Optional[str] = None
    for i, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        low = s.lower()
        if low.startswith("sitemap:"):
            sitemaps.append((s.split(":", 1)[1].strip(), i))
        elif low.startswith("user-agent:"):
            cur = s.split(":", 1)[1].strip()
        elif low.startswith("disallow:") and cur is not None:
            groups.setdefault(cur, []).append(
                (s.split(":", 1)[1].strip(), i))
    return {"sitemaps": sitemaps, "groups": groups}


def _embed_slugs(embeds: List[Tuple[str, int]],
                 manifest_slugs: set) -> List[Tuple[str, int]]:
    out = []
    for src, line in embeds:
        if "media/videos/" not in src:
            continue
        fname = src.rsplit("media/videos/", 1)[-1]
        if fname.endswith(".mp4") and fname[:-4] in manifest_slugs:
            out.append((src, line))
    return out


def _dedicated_og_card(site: Path, rel: str) -> Optional[str]:
    """Return the canonical crawler-safe PNG OG card URL when a page ships its
    own on-disk social card at ``media/social/og/<stem>.png``."""
    rel_card = f"media/social/og/{Path(rel).stem}.png"
    if (site / rel_card).is_file():
        return SITE_BASE + "/" + rel_card
    return None


def scan(site: Path) -> Dict[str, Any]:
    site = Path(site)
    violations: List[Dict[str, Any]] = []

    def add(file: str, line: int, kind: str, detail: str) -> None:
        violations.append({"file": str(file), "line": int(line),
                           "kind": kind, "detail": detail})

    manifest = load_manifest(site)
    by_url = {SITE_BASE + "/media/videos/" + str(e["mp4"]): e for e in manifest}
    manifest_slugs = {str(e["slug"]) for e in manifest}
    pages_with_og = 0

    for page in sorted(site.rglob("*.html")):
        rel = str(page.relative_to(site))
        text = page.read_text(encoding="utf-8")
        facts = extract_page_facts(text)
        og_image, ogi_line = facts["og:image"]
        tw_image, twi_line = facts["twitter:image"]
        tw_card, twc_line = facts["twitter:card"]
        og_all = facts["og:video_all"]
        secure_all = facts["og:video:secure_url_all"]
        vtype_all = facts["og:video:type_all"]
        vwidth_all = facts["og:video:width_all"]
        vheight_all = facts["og:video:height_all"]
        # Pair the Nth og:video group with the Nth secure_url/type/dims
        # occurrence; multi-video pages declare one group per entry.
        n_groups = max(len(og_all), len(secure_all))
        if n_groups:
            pages_with_og += 1
        page_slugs: set = set()
        primary_entry: Optional[Dict[str, Any]] = None
        for gi in range(n_groups):
            og_video, ogv_line = (og_all[gi] if gi < len(og_all)
                                  else (None, 0))
            secure, sec_line = (secure_all[gi] if gi < len(secure_all)
                                else (None, 0))
            line_ref = ogv_line or sec_line
            entry = None
            for url, ln in ((og_video, ogv_line), (secure, sec_line)):
                if url is None:
                    continue
                if url not in by_url:
                    add(rel, ln, "og_video_orphan",
                        f"{url} matches no manifest mp4")
                else:
                    page_slugs.add(str(by_url[url]["slug"]))
                    if entry is None:
                        entry = by_url[url]
            if og_video is not None and secure is None:
                add(rel, ogv_line, "og_video_secure_missing",
                    "og:video declared without og:video:secure_url")
            if og_video is not None and secure is not None and og_video != secure:
                add(rel, ogv_line, "og_video_legacy_mismatch",
                    f"og:video {og_video!r} != og:video:secure_url {secure!r}")
            if secure is None:
                continue
            if primary_entry is None and entry is not None:
                primary_entry = entry
            vtype, vtype_line = (vtype_all[gi] if gi < len(vtype_all)
                                 else (None, 0))
            if vtype is None or vtype != VIDEO_TYPE:
                add(rel, vtype_line or line_ref, "og_video_type_mismatch",
                    f"og:video:type expected {VIDEO_TYPE!r}, got {vtype!r}")
            vwidth, vw_line = (vwidth_all[gi] if gi < len(vwidth_all)
                               else (None, 0))
            vheight, vh_line = (vheight_all[gi] if gi < len(vheight_all)
                                else (None, 0))
            exp_w, exp_h = _expected_dims(entry)
            if (vwidth is None or vwidth != exp_w
                    or vheight is None or vheight != exp_h):
                add(rel, vw_line or vh_line or line_ref,
                    "og_video_dim_mismatch",
                    f"og:video dimensions expected {exp_w}x{exp_h}"
                    f", got {vwidth!r}x{vheight!r}")
        # L3 image/card parity is a page-level law: og:image is one tag, so
        # it is checked once against the primary entry (first declared group
        # with a secure_url), not per group.
        if primary_entry is not None:
            poster = SITE_BASE + "/media/videos/" + str(
                primary_entry["poster"])
            social_card = _dedicated_og_card(site, rel)
            valid_images = {poster} | ({social_card} if social_card else set())
            if og_image not in valid_images:
                add(rel, ogi_line, "og_image_mismatch",
                    f"og:image {og_image!r} != video poster {poster}")
            expected_tw = og_image if og_image in valid_images else poster
            if tw_image != expected_tw:
                add(rel, twi_line, "twitter_image_mismatch",
                    f"twitter:image {tw_image!r} != video poster {poster}")
            if tw_card != TWITTER_CARD_OK:
                add(rel, twc_line, "twitter_card_missing",
                    f"twitter:card expected {TWITTER_CARD_OK!r}, "
                    f"got {tw_card!r}")
        embedded = _embed_slugs(facts["embeds"], manifest_slugs)
        if embedded:
            embedded_slugs = {src.rsplit("media/videos/", 1)[-1][:-4]
                              for src, _ in embedded}
            if not (embedded_slugs & page_slugs):
                add(rel, embedded[0][1], "embed_without_ogvideo",
                    f"page embeds {sorted(embedded_slugs)} but declares no "
                    "og:video for any of them")

    # L2 coverage — every manifest video declared on its own deep_dive page.
    for e in manifest:
        slug = str(e["slug"])
        dd = str(e.get("deep_dive", ""))
        url = SITE_BASE + "/media/videos/" + str(e["mp4"])
        page = site / dd if dd else None
        if page is None or not page.exists():
            add(dd or slug, 0, "coverage_missing",
                f"{slug}: deep_dive page {dd!r} missing")
            continue
        facts = extract_page_facts(page.read_text(encoding="utf-8"))
        secure_all = {u for u, _ in facts["og:video:secure_url_all"]}
        if url not in secure_all:
            first = sorted(secure_all)
            add(dd, 0, "coverage_missing",
                f"{slug}: deep_dive page declares og:video:secure_url "
                f"{first!r}, expected {url}")

    # L5 manifest descriptions.
    for e in manifest:
        if not str(e.get("description", "")).strip():
            add("media/videos/manifest.json", 0,
                "manifest_description_missing",
                f"{e['slug']}: no description (sitemap video:description "
                "source)")

    # L6 sitemap video entries.
    sm = sitemap_facts((site / "sitemap.xml").read_text(encoding="utf-8"))
    if not sm["namespace"]:
        add("sitemap.xml", sm["ns_line"], "sitemap_namespace_missing",
            f"urlset lacks xmlns:video={VIDEO_NS}")
    blocks_by_loc: Dict[str, List[Dict[str, Any]]] = {}
    for v in sm["videos"]:
        blocks_by_loc.setdefault(str(v["loc"]), []).append(v)
    remaining: Dict[str, List[Dict[str, Any]]] = {
        loc: list(blocks) for loc, blocks in blocks_by_loc.items()}
    for e in manifest:
        loc = SITE_BASE + "/" + str(e.get("deep_dive", ""))
        poster = SITE_BASE + "/media/videos/" + str(e["poster"])
        mp4 = SITE_BASE + "/media/videos/" + str(e["mp4"])
        blocks = remaining.get(loc, [])
        # Match the entry to its own block by content_loc; multi-video
        # deep dives have one <video:video> per manifest entry under the
        # same <loc>. Fall back to the next unconsumed block so a wrong
        # content_loc still surfaces as a field mismatch.
        v = next((b for b in blocks
                  if str(b["fields"].get("content_loc")) == mp4), None)
        if v is None:
            if not blocks:
                add("sitemap.xml", 0, "sitemap_video_missing",
                    f"{e['slug']}: no <video:video> under <loc>{loc}</loc>")
                continue
            v = blocks.pop(0)
        else:
            blocks.remove(v)
        f = v["fields"]
        expected = {
            "thumbnail_loc": poster,
            "title": str(e["title"]),
            "content_loc": mp4,
            "duration": str(int(float(e["duration_s"]))),
        }
        for field, want in expected.items():
            got = f.get(field)
            if got != want:
                add("sitemap.xml", v["line"], "sitemap_field_mismatch",
                    f"{e['slug']}: video:{field} expected {want!r}, "
                    f"got {got!r}")
        desc = str(e.get("description", "")).strip()
        if not desc:
            add("sitemap.xml", v["line"], "sitemap_description_empty",
                f"{e['slug']}: video:description empty")
        elif f.get("description") != desc:
            add("sitemap.xml", v["line"], "sitemap_field_mismatch",
                f"{e['slug']}: video:description expected {desc!r}, "
                f"got {f.get('description')!r}")

    # L7 robots.
    rf = robots_facts((site / "robots.txt").read_text(encoding="utf-8"))
    want_sitemap = SITE_BASE + "/sitemap.xml"
    if want_sitemap not in [v for v, _ in rf["sitemaps"]]:
        add("robots.txt", rf["sitemaps"][0][1] if rf["sitemaps"] else 0,
            "robots_sitemap_missing",
            f"no absolute Sitemap: {want_sitemap}")
    probe = ("/media/videos/" + str(manifest[0]["mp4"])) if manifest \
        else "/media/videos/"
    for d, dline in rf["groups"].get("*", []):
        if d and probe.startswith(d):
            add("robots.txt", dline, "robots_media_disallowed",
                f"User-agent: * Disallow: {d} blocks {probe}")

    # L8 manifest media keys — key shape only; bytes/existence stay owned by
    # port_media_manifest_cli.py (E7/E9/E11) and media_poster_paths_cli.py (M2).
    for e in manifest:
        slug = str(e.get("slug", ""))
        for key in ("mp4", "poster"):
            val = e.get(key)
            if not isinstance(val, str) or not val.strip():
                add("media/videos/manifest.json", 0, "manifest_key_missing",
                    f"{slug}: no {key} key")
            elif "/" in val or "\\" in val:
                add("media/videos/manifest.json", 0,
                    "manifest_key_not_basename",
                    f"{slug}: {key} {val!r} is a path, expected a bare "
                    "basename under media/videos/")
        mp4_key = e.get("mp4")
        if isinstance(mp4_key, str) and mp4_key.strip() and slug:
            if mp4_key != slug + ".mp4":
                add("media/videos/manifest.json", 0,
                    "manifest_key_stem_mismatch",
                    f"{slug}: mp4 {mp4_key!r} != slug + '.mp4' "
                    f"({slug}.mp4) — _embed_slugs joins on this stem")
    for key in ("mp4", "poster"):
        counts = Counter(str(e.get(key, "")) for e in manifest)
        for val, n in sorted(counts.items()):
            if val and n > 1:
                add("media/videos/manifest.json", 0, "manifest_key_duplicate",
                    f"{key} {val!r} claimed by {n} manifest entries")

    # L9 VideoObject JSON-LD parity (index.html is the only page carrying the
    # node set; deep dives declare og:video, graded by L2).
    advisories: List[Dict[str, Any]] = []
    index_path = site / "index.html"
    index_text = index_path.read_text(encoding="utf-8") \
        if index_path.exists() else ""
    vo_nodes = videoobject_nodes(index_text)
    by_content: Dict[str, List[Dict[str, Any]]] = {}
    for item in vo_nodes:
        cu = item["node"].get("contentUrl")
        if isinstance(cu, str) and cu:
            by_content.setdefault(cu, []).append(item)
    manifest_urls = {SITE_BASE + "/media/videos/" + str(e["mp4"]): e
                     for e in manifest}
    for e in manifest:
        slug = str(e["slug"])
        mp4_url = SITE_BASE + "/media/videos/" + str(e["mp4"])
        hits = by_content.get(mp4_url, [])
        if not hits:
            add("index.html", 0, "videoobject_missing",
                f"{slug}: no VideoObject with contentUrl {mp4_url}")
            continue
        if len(hits) > 1:
            add("index.html", hits[1]["line"], "videoobject_duplicate",
                f"{slug}: {len(hits)} VideoObject nodes share contentUrl "
                f"{mp4_url}")
        node = hits[0]["node"]
        line = hits[0]["line"]
        name = str(node.get("name", ""))
        if not name.startswith(str(e["title"])):
            add("index.html", line, "videoobject_field_mismatch",
                f"{slug}: name {name!r} does not start with manifest title "
                f"{str(e['title'])!r}")
        thumb = node.get("thumbnailUrl")
        thumb_s = " ".join(thumb) if isinstance(thumb, list) else str(thumb or "")
        if str(e["poster"]) not in thumb_s:
            add("index.html", line, "videoobject_field_mismatch",
                f"{slug}: thumbnailUrl {thumb_s!r} does not carry poster "
                f"{str(e['poster'])!r}")
        if not str(node.get("uploadDate", "")).strip():
            add("index.html", line, "videoobject_field_mismatch",
                f"{slug}: uploadDate absent (Google-required property)")
        raw_dur = node.get("duration")
        secs = iso8601_seconds(str(raw_dur)) if raw_dur else None
        want = float(e["duration_s"])
        if secs is None:
            add("index.html", line, "videoobject_duration_mismatch",
                f"{slug}: duration {raw_dur!r} is not an ISO 8601 duration")
        elif abs(secs - want) > DURATION_TOLERANCE_S:
            add("index.html", line, "videoobject_duration_mismatch",
                f"{slug}: duration {raw_dur!r} = {secs}s vs manifest "
                f"duration_s {want}s (tolerance {DURATION_TOLERANCE_S}s)")
        node_desc = str(node.get("description", "")).strip()
        man_desc = str(e.get("description", "")).strip()
        if man_desc and node_desc != man_desc:
            advisories.append({
                "file": "index.html", "line": line,
                "kind": "videoobject_description_drift",
                "detail": f"{slug}: index.html VideoObject description "
                          f"differs from the manifest description L6 "
                          f"publishes — node={node_desc[:80]!r} "
                          f"manifest={man_desc[:80]!r}",
            })
    for cu, items in sorted(by_content.items()):
        if cu not in manifest_urls:
            advisories.append({
                "file": "index.html", "line": items[0]["line"],
                "kind": "videoobject_unmanifested",
                "detail": f"VideoObject contentUrl {cu} has no manifest "
                          "entry (ungraded by L1/L2/L6)",
            })

    # Read-only census: cards on index.html with no 30s explainer, plus
    # manifest deep dives no card links. Data, never a violation.
    deep_dives = {str(e.get("deep_dive", "")) for e in manifest}
    cards = index_cards(index_text)
    carded: set = set()
    backlog: Dict[str, Dict[str, Any]] = {}
    for card in cards:
        for target in card["targets"]:
            carded.add(target)
            if target in deep_dives or card["embeds_video"]:
                continue
            row = backlog.setdefault(target, {
                "target": target, "line": card["line"], "labels": [],
                "case_study": False,
            })
            if card["label"] and card["label"] not in row["labels"]:
                row["labels"].append(card["label"])
            if re.match(r"^CS\s*\d+$", card["label"]):
                row["case_study"] = True
    explainer_backlog = {
        "cards_total": len(cards),
        "cards_embedding_video": sum(1 for c in cards if c["embeds_video"]),
        "card_targets": len(carded),
        "missing_explainer": [backlog[k] for k in sorted(backlog)],
        "missing_explainer_case_studies": sorted(
            k for k, r in backlog.items() if r["case_study"]),
        "uncarded_deep_dives": sorted(d for d in deep_dives
                                      if d and d not in carded),
        "flagship_cards": sorted(
            (c["label"] or "?") for c in cards if c["flagship"]),
    }

    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"], v["detail"]))
    by_kind = Counter(v["kind"] for v in violations)
    advisories.sort(key=lambda v: (v["file"], v["line"], v["kind"],
                                   v["detail"]))
    return {
        "schema": SCHEMA,
        "root": str(site),
        "files": len(list(site.rglob("*.html"))),
        "manifest_entries": len(manifest),
        "pages_with_og_video": pages_with_og,
        "sitemap_video_blocks": len(sm["videos"]),
        "index_videoobjects": len(vo_nodes),
        "violations": violations,
        "by_kind": dict(sorted(by_kind.items())),
        "advisories": advisories,
        "explainer_backlog": explainer_backlog,
    }


# --- --inject (idempotent one-shot repair) -----------------------------------

_OG_VIDEO_BLOCK = (
    '<meta property="og:video" content="{mp4}">',
    '<meta property="og:video:secure_url" content="{mp4}">',
    '<meta property="og:video:type" content="video/mp4">',
    '<meta property="og:video:width" content="1280">',
    '<meta property="og:video:height" content="720">',
)

_VIDEO_SITEMAP_BLOCK = (
    "    <video:video>",
    "      <video:thumbnail_loc>{poster}</video:thumbnail_loc>",
    "      <video:title>{title}</video:title>",
    "      <video:description>{description}</video:description>",
    "      <video:content_loc>{mp4}</video:content_loc>",
    "      <video:duration>{duration}</video:duration>",
    "    </video:video>",
)


def _set_meta_content(line: str, key: str, value: str,
                      new: str) -> Optional[str]:
    """Swap the content value of one meta tag line; None when absent."""
    v = re.escape(value)
    pats = (
        re.compile(r'\b' + key + r'=["\']' + v + r'["\'][^>]*\bcontent=["\']'
                   r'([^"\']*)["\']', re.I),
        re.compile(r'\bcontent=["\']([^"\']*)["\'][^>]*\b' + key + r'=["\']'
                   + v + r'["\']', re.I),
    )
    for pat in pats:
        m = pat.search(line)
        if m:
            return line[:m.start(1)] + new + line[m.end(1):]
    return None


def inject(site: Path) -> Dict[str, Any]:
    site = Path(site)
    report: Dict[str, Any] = {
        "schema": SCHEMA, "changed_files": [], "meta_injected": 0,
        "images_fixed": 0, "sitemap_blocks_added": 0,
        "sitemap_namespace_added": False, "manifest_descriptions_added": 0,
        "sitemap_descriptions_patched": 0, "unfixed": [],
    }
    changed: List[str] = []
    manifest = load_manifest(site)
    by_slug = {str(e["slug"]): e for e in manifest}
    index_path = site / "index.html"
    vo = (videoobject_descriptions(index_path.read_text(encoding="utf-8"))
          if index_path.exists() else {})

    # 1. manifest descriptions (source: index.html VideoObject JSON-LD).
    desc_added = 0
    entries: List[Dict[str, Any]] = []
    for e in manifest:
        e2 = dict(e)
        if not str(e2.get("description", "")).strip():
            title = str(e2.get("title", ""))
            want_name = title + VO_NAME_SUFFIX
            desc = vo.get(want_name, "")
            if desc:
                rebuilt: Dict[str, Any] = {}
                for k, v in e2.items():
                    if k == "description":
                        continue
                    rebuilt[k] = v
                    if k == "title":
                        rebuilt["description"] = desc
                if "description" not in rebuilt:
                    rebuilt["description"] = desc
                e2 = rebuilt
                desc_added += 1
            else:
                report["unfixed"].append(
                    f"manifest {e2.get('slug')}: no VideoObject description "
                    f"for {want_name!r}")
        entries.append(e2)
    if desc_added:
        (site / "media" / "videos" / "manifest.json").write_text(
            json.dumps(entries, indent=2) + "\n", encoding="utf-8")
        report["manifest_descriptions_added"] = desc_added
        changed.append("media/videos/manifest.json")

    # 2. page heads: og:video block + image parity.
    page_to_entries: Dict[str, List[Dict[str, Any]]] = {}
    for e in entries:
        page_to_entries.setdefault(str(e.get("deep_dive", "")), []).append(e)
    targets: List[Tuple[str, Dict[str, Any]]] = []
    idx_entry = by_slug.get(INDEX_VIDEO_SLUG)
    if idx_entry is not None:
        targets.append(("index.html", idx_entry))
    for rel, ens in sorted(page_to_entries.items()):
        if rel == "index.html":
            continue
        if len(ens) > 1:
            report["unfixed"].append(
                f"{rel}: {len(ens)} manifest entries claim this deep_dive")
        targets.append((rel, ens[0]))

    for rel, entry in targets:
        path = site / rel
        if not path.exists():
            report["unfixed"].append(f"{rel}: page missing")
            continue
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        mp4_url = SITE_BASE + "/media/videos/" + str(entry["mp4"])
        poster_url = SITE_BASE + "/media/videos/" + str(entry["poster"])
        social_card = _dedicated_og_card(site, rel)
        current_og_image = extract_page_facts(text)["og:image"][0]
        target_image = (
            social_card
            if social_card and current_og_image == social_card
            else poster_url
        )
        page_changed = False
        if not _SECURE_PRESENT_RE.search(text):
            anchor = next((i for i, l in enumerate(lines)
                           if _OG_IMAGE_LINE_RE.search(l)), None)
            if anchor is None:
                report["unfixed"].append(f"{rel}: no og:image anchor line")
            else:
                lines[anchor + 1:anchor + 1] = [
                    t.format(mp4=mp4_url) for t in _OG_VIDEO_BLOCK]
                report["meta_injected"] += 1
                page_changed = True
        for i, l in enumerate(lines):
            if _OG_IMAGE_LINE_RE.search(l):
                new = _set_meta_content(l, "property", "og:image", target_image)
                if new is not None and new != l:
                    lines[i] = new
                    report["images_fixed"] += 1
                    page_changed = True
                    l = lines[i]
            if _TW_IMAGE_LINE_RE.search(l):
                new = _set_meta_content(l, "name", "twitter:image", target_image)
                if new is not None and new != l:
                    lines[i] = new
                    report["images_fixed"] += 1
                    page_changed = True
        if page_changed:
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            changed.append(rel)

    # 3. sitemap: video namespace + <video:video> blocks.
    sm_path = site / "sitemap.xml"
    sm_lines = sm_path.read_text(encoding="utf-8").splitlines()
    ns_added = False
    for i, l in enumerate(sm_lines):
        if "<urlset" in l and VIDEO_NS not in l:
            sm_lines[i] = l.replace(">", f' xmlns:video="{VIDEO_NS}">', 1)
            ns_added = True
    by_loc: Dict[str, List[str]] = {}
    for e in entries:
        loc = SITE_BASE + "/" + str(e.get("deep_dive", ""))
        by_loc[loc] = [
            t.format(
                poster=escape(SITE_BASE + "/media/videos/" + str(e["poster"])),
                title=escape(str(e["title"])),
                description=escape(str(e.get("description", "")).strip()),
                mp4=escape(SITE_BASE + "/media/videos/" + str(e["mp4"])),
                duration=int(float(e["duration_s"])),
            ) for t in _VIDEO_SITEMAP_BLOCK
        ]
    loc_desc = {SITE_BASE + "/" + str(e.get("deep_dive", "")):
                str(e.get("description", "")).strip() for e in entries}
    patched = 0
    in_url = False
    cur_loc: Optional[str] = None
    in_video = False
    for i, l in enumerate(sm_lines):
        s = l.strip()
        if s == "<url>":
            in_url = True
            cur_loc = None
            in_video = False
        elif s == "</url>":
            in_url = False
            cur_loc = None
            in_video = False
        elif in_url:
            m = re.match(r"<loc>(.*?)</loc>", s)
            if m:
                cur_loc = unescape(m.group(1))
            elif s == "<video:video>":
                in_video = True
            elif s == "</video:video>":
                in_video = False
            elif in_video and loc_desc.get(cur_loc):
                m2 = re.match(
                    r"<video:description>(.*?)</video:description>", s)
                if m2 and not m2.group(1).strip():
                    sm_lines[i] = l.replace(
                        "<video:description>" + m2.group(1)
                        + "</video:description>",
                        "<video:description>" + escape(loc_desc[cur_loc])
                        + "</video:description>", 1)
                    patched += 1
    out: List[str] = []
    in_url = False
    cur_loc: Optional[str] = None
    block_has_video = False
    added = 0
    for l in sm_lines:
        s = l.strip()
        if s == "<url>":
            in_url = True
            cur_loc = None
            block_has_video = False
        elif s == "</url>":
            if in_url and cur_loc in by_loc and not block_has_video:
                out.extend(by_loc[cur_loc])
                added += 1
            in_url = False
            cur_loc = None
        elif in_url:
            m = re.match(r"<loc>(.*?)</loc>", s)
            if m:
                cur_loc = unescape(m.group(1))
            elif "<video:video>" in s:
                block_has_video = True
        out.append(l)
    if ns_added or added or patched:
        sm_path.write_text("\n".join(out) + "\n", encoding="utf-8")
        report["sitemap_blocks_added"] = added
        report["sitemap_namespace_added"] = ns_added
        report["sitemap_descriptions_patched"] = patched
        changed.append("sitemap.xml")

    report["changed_files"] = sorted(set(changed))
    report["idempotent"] = not report["changed_files"]
    return report


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="og:video / twitter / video-sitemap parity verifier "
                    "(wave 141).")
    ap.add_argument("--root", default=str(DEFAULT_SITE),
                    help="site root (default: <repo>/site)")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload / inject report")
    ap.add_argument("--inject", action="store_true",
                    help="one-shot idempotent repair (manifest descriptions, "
                         "og:video blocks, image parity, sitemap video "
                         "entries)")
    ap.add_argument("--explainers", action="store_true",
                    help="print the read-only index-card explainer backlog "
                         "census (never changes the exit code)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"check_video_meta_parity: --root not a directory: {root}",
              file=sys.stderr)
        return 1
    for rel in REQUIRED_FILES:
        if not (root / rel).exists():
            print(f"check_video_meta_parity: missing required file "
                  f"{root / rel}", file=sys.stderr)
            return 1
    if args.inject:
        report = inject(root)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"changed_files={len(report['changed_files'])} "
                  f"meta_injected={report['meta_injected']} "
                  f"images_fixed={report['images_fixed']} "
                  f"sitemap_blocks_added={report['sitemap_blocks_added']} "
                  f"sitemap_descriptions_patched="
                  f"{report['sitemap_descriptions_patched']} "
                  f"manifest_descriptions_added="
                  f"{report['manifest_descriptions_added']} "
                  f"unfixed={len(report['unfixed'])} "
                  f"idempotent={report['idempotent']}")
            for u in report["unfixed"]:
                print(f"  unfixed: {u}")
        return 0
    payload = scan(root)
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for v in payload["violations"]:
            print(f"{v['file']}:{v['line']} {v['kind']} — {v['detail']}")
        for a in payload["advisories"]:
            print(f"advisory {a['file']}:{a['line']} {a['kind']} — "
                  f"{a['detail']}")
        print(f"files={payload['files']} "
              f"manifest_entries={payload['manifest_entries']} "
              f"pages_with_og_video={payload['pages_with_og_video']} "
              f"sitemap_video_blocks={payload['sitemap_video_blocks']} "
              f"index_videoobjects={payload['index_videoobjects']} "
              f"violations={len(payload['violations'])} "
              f"advisories={len(payload['advisories'])} "
              f"by_kind={payload['by_kind']}")
        if args.explainers:
            eb = payload["explainer_backlog"]
            print(f"explainer_backlog: cards={eb['cards_total']} "
                  f"cards_embedding_video={eb['cards_embedding_video']} "
                  f"card_targets={eb['card_targets']} "
                  f"missing_explainer={len(eb['missing_explainer'])} "
                  f"case_studies={len(eb['missing_explainer_case_studies'])} "
                  f"uncarded_deep_dives={len(eb['uncarded_deep_dives'])}")
            for row in eb["missing_explainer"]:
                labels = ",".join(row["labels"]) or "-"
                print(f"  missing {row['target']} (index.html:"
                      f"{row['line']}) label={labels}")
            for rel in eb["uncarded_deep_dives"]:
                print(f"  uncarded deep_dive {rel}")
            for label in eb["flagship_cards"]:
                print(f"  flagship card {label}")
    return 2 if payload["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())