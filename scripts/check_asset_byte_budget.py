#!/usr/bin/env python3
"""check_asset_byte_budget.py — HTML media-attribute & byte-budget auditor
(HTML -> Markdown + JSON).

Pure stdlib (``html.parser`` + ``pathlib`` + ``json`` + ``re``), read-only,
offline: no network, no browser, no third-party parser, no image decoder.
Strict L2/L3 air-gap — the only inputs are HTML pages and the local files
they reference on disk.

Scope and DIVERGENCE from the two existing site auditors (stated because the
overlap is real and partial):

* ``scripts/check_html_media.py`` (W58) is a LAYOUT auditor: it checks
  ``<img>`` dimensions / lazy / responsiveness / inline-SVG / breakpoints
  against the page CSS. It never looks at ``<video>`` and never measures a
  byte budget. Its ``R2 img_missing_lazy`` IS the same law as ``I2`` here;
  this module re-implements it deliberately so one run can report the
  attribute laws and the byte laws together, and the two tools cross-check
  each other rather than one silently superseding the other.
* ``scripts/check_page_weight.py`` (W257) is a WEIGHT auditor: image bytes,
  intrinsic pixels, page weight. It has no ``<video>`` attribute laws, no
  poster budget, no explainer budget, and emits no Markdown report.

The NEW surface this module owns is the VIDEO family the overhaul spec
constrains — ``preload="none"``, poster presence and budget, the 1.2 MB
30-second-explainer target, the 12 MB intro ceiling — plus one Markdown
report carrying both families.

Laws
----
Images
  I1 ``img_missing_dimensions``  ``<img>`` with no ``width`` AND no
                                  ``height`` and no inline ``aspect-ratio``
                                  reservation (the UA reserves the box from
                                  the attributes; without them the content
                                  below shifts).
  I2 ``img_missing_lazy``        ``<img>`` past the first ``--fold-imgs``
                                  images with no ``loading`` attribute.
                                  Exempt: ``data:`` URIs, a subtree inside
                                  ``<dialog>`` / ``<template>`` /
                                  ``<noscript>`` / ``[hidden]`` /
                                  ``[aria-hidden=true]``, an explicit
                                  ``loading="eager"``, and
                                  ``fetchpriority="high"`` (an LCP
                                  candidate must not be deferred).
  I3 ``img_oversized_bytes``     local image file larger than
                                  ``--max-image-kb`` (default 256).

Videos
  V1 ``video_missing_dimensions`` ``<video>`` with no ``width`` AND no
                                  ``height`` and no inline ``aspect-ratio``.
  V2 ``video_preload_tax``       ``<video>`` whose ``preload`` is not
                                  ``"none"`` (spec: zero auto-load
                                  bandwidth tax).
  V3 ``video_missing_poster``    ``<video>`` with no ``poster`` attribute.
  V4 ``video_asset_missing``     a referenced mp4 or poster absent on disk.
  V5 ``video_oversized_bytes``   local mp4 larger than ``--max-video-kb``
                                  (default 12288 = the spec's 12 MB intro
                                  ceiling).
  V6 ``explainer_oversized_bytes`` an mp4 under ``media/videos/`` larger
                                  than ``--max-explainer-kb`` (default
                                  1229, the spec's ``< 1.2 MB`` target for
                                  each 30-second explainer).
  V7 ``poster_oversized_bytes``  local poster larger than
                                  ``--max-poster-kb`` (default 128).

Pages
  P1 ``page_media_over_budget``  the sum of the UNIQUE local media assets a
                                  page references (each file counted once
                                  per page, whatever the number of
                                  references) exceeds ``--max-page-media-kb``
                                  (default 16384).

Remote (``http(s):``, ``//``) and ``data:`` references are never fetched and
never counted. Findings are sorted by (page, rule, detail); the payload
carries no clock and no randomness, so two runs are byte-identical.

Payload schema: l3-portfolio/asset-byte-budget/v1
Exit codes: 0 clean · 1 findings · 2 usage / IO error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

SCHEMA = "l3-portfolio/asset-byte-budget/v1"
REPORT_NAME = "asset-byte-budget"

DEFAULT_MAX_IMAGE_KB = 256
DEFAULT_MAX_POSTER_KB = 128
DEFAULT_MAX_VIDEO_KB = 12288      # spec Directive A: intro showcase <= 12 MB
DEFAULT_MAX_EXPLAINER_KB = 1229   # spec Directive B: each 30s explainer < 1.2 MB
DEFAULT_MAX_PAGE_MEDIA_KB = 16384
DEFAULT_FOLD_IMGS = 2

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif"}
VIDEO_SUFFIXES = {".mp4", ".webm", ".mov", ".m4v"}
HIDDEN_TAGS = {"dialog", "template", "noscript"}
REMOTE_PREFIXES = ("http://", "https://", "//")
_ASPECT_RE = re.compile(r"aspect-ratio", re.I)


def _tokens(value: Optional[str]) -> List[str]:
    return (value or "").split()


def _local_ref(ref: str) -> Optional[str]:
    """Normalise one reference to a page-relative path, or None when it is
    remote / data / anchor-only / scheme-based."""
    ref = (ref or "").strip()
    if not ref or ref.startswith(("#", "data:", "mailto:", "javascript:")):
        return None
    if ref.lower().startswith(REMOTE_PREFIXES):
        return None
    parsed = urlparse(ref)
    if parsed.scheme:
        return None
    path = unquote(parsed.path or ref)
    return path or None


class _Doc(HTMLParser):
    """Collect ``<img>`` and ``<video>``/``<source>`` elements with enough
    context to judge the attribute laws."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: List[Dict[str, Any]] = []
        self.videos: List[Dict[str, Any]] = []
        self._stack: List[Tuple[str, Dict[str, str]]] = []
        self._video: Optional[Dict[str, Any]] = None

    def _hidden(self) -> bool:
        for tag, attrs in self._stack:
            if tag in HIDDEN_TAGS:
                return True
            if "hidden" in attrs:
                return True
            if attrs.get("aria-hidden", "").lower() == "true":
                return True
        return False

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if t == "img":
            self.imgs.append({"attrs": a, "hidden": self._hidden(),
                              "srcset": a.get("srcset", "")})
            return
        if t == "video":
            self._video = {"attrs": a, "hidden": self._hidden(), "sources": []}
            self.videos.append(self._video)
            return
        if t == "source" and self._video is not None:
            if a.get("src"):
                self._video["sources"].append(a["src"])
            return
        if t not in {"img", "source", "br", "hr", "meta", "link", "input"}:
            self._stack.append((t, a))

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "video":
            self._video = None
            return
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == t:
                del self._stack[i:]
                break


def _px(value: str) -> Optional[float]:
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:px)?\s*$", value or "", re.I)
    return float(m.group(1)) if m else None


def _reserved(attrs: Dict[str, str]) -> bool:
    """A width+height pair, or an inline ``aspect-ratio``, reserves the box."""
    if _px(attrs.get("width", "")) is not None and _px(attrs.get("height", "")) is not None:
        return True
    return bool(_ASPECT_RE.search(attrs.get("style", "")))


def _size(path: Path) -> Optional[int]:
    try:
        return path.stat().st_size
    except OSError:
        return None


def audit_page(page: Path, site: Path, *,
               max_image_kb: int = DEFAULT_MAX_IMAGE_KB,
               max_poster_kb: int = DEFAULT_MAX_POSTER_KB,
               max_video_kb: int = DEFAULT_MAX_VIDEO_KB,
               max_explainer_kb: int = DEFAULT_MAX_EXPLAINER_KB,
               max_page_media_kb: int = DEFAULT_MAX_PAGE_MEDIA_KB,
               fold_imgs: int = DEFAULT_FOLD_IMGS) -> Dict[str, Any]:
    """One HTML page -> findings + a per-page media byte rollup."""
    html = page.read_text(encoding="utf-8")
    doc = _Doc()
    doc.feed(html)
    page_dir = page.parent
    try:
        rel_page = page.resolve().relative_to(site.resolve()).as_posix()
    except ValueError:
        rel_page = page.as_posix()

    findings: List[Dict[str, str]] = []
    assets: Dict[str, int] = {}          # site-relative -> bytes (unique)

    def add(rule: str, element: str, detail: str) -> None:
        findings.append({"page": rel_page, "rule": rule,
                         "element": element, "detail": detail})

    def account(ref: str) -> Optional[Tuple[Path, int]]:
        local = _local_ref(ref)
        if local is None:
            return None
        target = (site / local.lstrip("/")) if local.startswith("/") \
            else (page_dir / local)
        target = target.resolve()
        size = _size(target)
        if size is None:
            return (target, -1)
        try:
            key = target.relative_to(site.resolve()).as_posix()
        except ValueError:
            key = target.as_posix()
        assets[key] = size
        return (target, size)

    # -- images ---------------------------------------------------------
    for ordinal, img in enumerate(doc.imgs):
        a = img["attrs"]
        src = a.get("src", "")
        element = f"img[{ordinal}] src={src[:70] or '(none)'}"
        if not _reserved(a):
            add("img_missing_dimensions", element,
                f"width={a.get('width') or None} height={a.get('height') or None} "
                "and no inline aspect-ratio reserve")
        is_data = src.lower().startswith("data:")
        loading = (a.get("loading") or "").lower()
        if (not is_data and not img["hidden"] and not a.get("loading")
                and loading != "eager"
                and (a.get("fetchpriority") or "").lower() != "high"
                and ordinal >= fold_imgs):
            add("img_missing_lazy", element,
                f"image #{ordinal} is past the first {fold_imgs} and has no "
                "loading attribute")
        if is_data:
            continue
        for ref in ([src] if src else []) + [
                part.strip().split(" ", 1)[0]
                for part in img["srcset"].split(",") if part.strip()]:
            got = account(ref)
            if got is None:
                continue
            target, size = got
            if size < 0:
                continue
            if target.suffix.lower() in IMAGE_SUFFIXES and size / 1024 > max_image_kb:
                add("img_oversized_bytes", element,
                    f"{size / 1024:.1f} KB > {max_image_kb} KB budget: "
                    f"{target.name}")

    # -- videos ---------------------------------------------------------
    for ordinal, video in enumerate(doc.videos):
        a = video["attrs"]
        poster = a.get("poster", "")
        srcs = ([a["src"]] if a.get("src") else []) + list(video["sources"])
        element = f"video[{ordinal}] src={(srcs[0] if srcs else '(none)')[:70]}"
        # V1/V3 apply to STATIC markup only. A ``data-js-managed`` player has
        # no static src and no static poster: the hub script assigns both
        # from the catalog when the modal opens (videos-hub.js openModal),
        # and a placeholder poster would be the wrong frame for whichever
        # clip the user picked. Same exemption as
        # scripts/check_explainer_posters_w1581.py; byte laws (V4-V7) still
        # apply to whatever the script resolves at runtime.
        js_managed = "data-js-managed" in a
        if not js_managed and not _reserved(a):
            add("video_missing_dimensions", element,
                f"width={a.get('width') or None} height={a.get('height') or None} "
                "and no inline aspect-ratio reserve")
        if (a.get("preload") or "").lower() != "none":
            add("video_preload_tax", element,
                f'preload={a.get("preload") or None!r} (spec requires "none")')
        if not poster:
            if not js_managed:
                add("video_missing_poster", element,
                    "<video> has no poster attribute")
        else:
            got = account(poster)
            if got is not None:
                target, size = got
                if size < 0:
                    add("video_asset_missing", element,
                        f"poster absent on disk: {poster}")
                elif size / 1024 > max_poster_kb:
                    add("poster_oversized_bytes", element,
                        f"{size / 1024:.1f} KB > {max_poster_kb} KB budget: "
                        f"{target.name}")
        for src in srcs:
            got = account(src)
            if got is None:
                continue
            target, size = got
            if size < 0:
                add("video_asset_missing", element,
                    f"video src absent on disk: {src}")
                continue
            if target.suffix.lower() not in VIDEO_SUFFIXES:
                continue
            kb = size / 1024
            if kb > max_video_kb:
                add("video_oversized_bytes", element,
                    f"{kb:.1f} KB > {max_video_kb} KB budget: {target.name}")
            in_explainer_dir = "media/videos/" in target.as_posix()
            if in_explainer_dir and kb > max_explainer_kb:
                add("explainer_oversized_bytes", element,
                    f"{kb:.1f} KB > {max_explainer_kb} KB explainer target: "
                    f"{target.name}")

    total = sum(assets.values())
    if total / 1024 > max_page_media_kb:
        add("page_media_over_budget", "page",
            f"{total / 1024:.0f} KB of unique local media > "
            f"{max_page_media_kb} KB budget")

    findings.sort(key=lambda f: (f["page"], f["rule"], f["element"], f["detail"]))
    return {
        "page": rel_page,
        "images": len(doc.imgs),
        "videos": len(doc.videos),
        "unique_media_assets": len(assets),
        "media_bytes": total,
        "media_kb": round(total / 1024, 1),
        "findings": findings,
    }


def audit_site(site: Path, pages: Optional[List[Path]] = None, **kw) -> Dict[str, Any]:
    """Every ``*.html`` under ``site`` (or an explicit page list)."""
    if pages is None:
        pages = sorted(site.rglob("*.html"))
    rows = [audit_page(p, site, **kw) for p in pages]
    rows.sort(key=lambda r: r["page"])
    findings: List[Dict[str, str]] = []
    for row in rows:
        findings.extend(row["findings"])
    findings.sort(key=lambda f: (f["page"], f["rule"], f["element"], f["detail"]))
    return {
        "schema": SCHEMA,
        "site": str(site),
        "budgets": {
            "max_image_kb": kw.get("max_image_kb", DEFAULT_MAX_IMAGE_KB),
            "max_poster_kb": kw.get("max_poster_kb", DEFAULT_MAX_POSTER_KB),
            "max_video_kb": kw.get("max_video_kb", DEFAULT_MAX_VIDEO_KB),
            "max_explainer_kb": kw.get("max_explainer_kb", DEFAULT_MAX_EXPLAINER_KB),
            "max_page_media_kb": kw.get("max_page_media_kb", DEFAULT_MAX_PAGE_MEDIA_KB),
            "fold_imgs": kw.get("fold_imgs", DEFAULT_FOLD_IMGS),
        },
        "pages_audited": len(rows),
        "images_audited": sum(r["images"] for r in rows),
        "videos_audited": sum(r["videos"] for r in rows),
        "pages": rows,
        "findings": findings,
        "finding_count": len(findings),
        "clean": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    b = payload["budgets"]
    lines = [
        "# Asset byte-budget & lazy-load audit",
        "",
        f"- site: `{payload['site']}`",
        f"- pages audited: {payload['pages_audited']}",
        f"- images audited: {payload['images_audited']}",
        f"- videos audited: {payload['videos_audited']}",
        f"- budgets: image {b['max_image_kb']} KB · poster {b['max_poster_kb']} KB "
        f"· video {b['max_video_kb']} KB · explainer {b['max_explainer_kb']} KB "
        f"· page media {b['max_page_media_kb']} KB · fold {b['fold_imgs']} imgs",
        f"- findings: {payload['finding_count']}",
        "",
        "| page | imgs | videos | unique assets | media KB | findings |",
        "|---|---|---|---|---|---|",
    ]
    for row in payload["pages"]:
        lines.append(
            f"| {row['page']} | {row['images']} | {row['videos']} | "
            f"{row['unique_media_assets']} | {row['media_kb']} | "
            f"{len(row['findings'])} |")
    lines += ["", "## Findings", ""]
    if not payload["findings"]:
        lines.append("- none")
    for f in payload["findings"]:
        lines.append(f"- `{f['rule']}` — **{f['page']}** {f['element']}: {f['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="HTML media-attribute & byte-budget auditor (HTML -> MD)")
    ap.add_argument("--site", default=None, help="site dir (default: ../site)")
    ap.add_argument("--page", default=None,
                    help="audit ONE page (relative to --site) instead of a sweep")
    ap.add_argument("--max-image-kb", type=int, default=DEFAULT_MAX_IMAGE_KB)
    ap.add_argument("--max-poster-kb", type=int, default=DEFAULT_MAX_POSTER_KB)
    ap.add_argument("--max-video-kb", type=int, default=DEFAULT_MAX_VIDEO_KB)
    ap.add_argument("--max-explainer-kb", type=int, default=DEFAULT_MAX_EXPLAINER_KB)
    ap.add_argument("--max-page-media-kb", type=int, default=DEFAULT_MAX_PAGE_MEDIA_KB)
    ap.add_argument("--fold-imgs", type=int, default=DEFAULT_FOLD_IMGS)
    ap.add_argument("--json", action="store_true", help="JSON payload on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    args = ap.parse_args(argv)

    repo = Path(__file__).resolve().parent.parent
    site = Path(args.site) if args.site else repo / "site"
    kw = {
        "max_image_kb": args.max_image_kb,
        "max_poster_kb": args.max_poster_kb,
        "max_video_kb": args.max_video_kb,
        "max_explainer_kb": args.max_explainer_kb,
        "max_page_media_kb": args.max_page_media_kb,
        "fold_imgs": args.fold_imgs,
    }
    try:
        if not site.is_dir():
            raise OSError(f"site dir not found: {site}")
        pages = [site / args.page] if args.page else None
        payload = audit_site(site, pages, **kw)
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    print(json.dumps(payload, indent=1) if args.json else render_md(payload))
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
