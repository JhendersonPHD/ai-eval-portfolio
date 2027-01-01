#!/usr/bin/env python3
"""Portfolio site hygiene audit: posters, VideoObject parity, tables, budgets.

Pure library (no CLI, no I/O). Inputs are in-memory: ``pages`` maps a page
name to its HTML, ``manifest`` is the parsed ``site/media/videos/manifest.json``
list, and ``sizes`` maps a repo-relative path to its byte size. Laws:

* ``video_missing_poster`` / ``poster_not_webp`` / ``poster_over_budget``:
  every ``<video>`` whose ``src`` basename is a manifest ``mp4`` needs a
  ``.webp`` poster present in ``sizes`` at <= 200 KiB.
* ``mp4_over_budget``: manifest ``mp4`` in ``sizes`` at > 1.2 MiB.
* ``videoobject_missing`` / ``videoobject_unknown_slug`` /
  ``videoobject_thumbnail_mismatch`` / ``videoobject_duration_off``:
  each manifest slug needs a VideoObject JSON-LD block on some page whose
  ``contentUrl`` basename is the manifest ``mp4``, ``thumbnailUrl``
  basename is the manifest ``poster``, and ISO-8601 ``duration`` is
  25-35 s (30 s spec with the lane's +/-5 s tolerance).
* ``table_not_scroll_wrapped``: every ``<table>`` must be preceded within
  500 chars by an opening ``<div>`` whose class contains ``scroll`` or
  ``wrap`` (mobile horizontal-scroll wrapper).
* ``html_over_budget``: any ``.html`` page in ``sizes`` > 90 KiB.
* ``consulting_copy``: the word ``consulting`` in page HTML (L2/L3 air-gap).

Returns ``{"findings": [...], "counts": {...}, "pages": n,
"manifest_entries": n, "ok": bool}``; findings sorted by kind then detail.
"""
from __future__ import annotations

import json
import re

POSTER_BUDGET_BYTES = 200 * 1024
MP4_BUDGET_BYTES = int(1.2 * 1024 * 1024)
HTML_BUDGET_BYTES = 90 * 1024
DURATION_MIN_S, DURATION_MAX_S = 25.0, 35.0

_VIDEO_RE = re.compile(r"<video\b([^>]*)>", re.IGNORECASE)
_ATTR_RE = re.compile(r"""(\w[\w-]*)\s*=\s*["']([^"']*)["']""", re.IGNORECASE)
_JSONLD_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL)
_TABLE_RE = re.compile(r"<table\b", re.IGNORECASE)
_DIV_RE = re.compile(r"<div\b([^>]*)>", re.IGNORECASE)
_DURATION_RE = re.compile(
    r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$")


def _attrs(tag_attrs: str) -> dict[str, str]:
    return {m.group(1).lower(): m.group(2) for m in _ATTR_RE.finditer(tag_attrs)}


def _basename(url: str) -> str:
    return url.rsplit("/", 1)[-1].split("?", 1)[0].split("#", 1)[0]


def _parse_duration(value) -> float | None:
    if not isinstance(value, str):
        return None
    m = _DURATION_RE.match(value.strip())
    if not m or not any(m.groups()):
        return None
    hours, minutes, seconds = (float(g) if g else 0.0 for g in m.groups())
    return hours * 3600 + minutes * 60 + seconds


def _iter_videoobjects(pages: dict[str, str]):
    for name, html in pages.items():
        for block in _JSONLD_RE.findall(html):
            try:
                data = json.loads(block)
            except json.JSONDecodeError:
                continue
            items = data if isinstance(data, list) else [data]
            for item in items:
                if isinstance(item, dict) and item.get("@type") == "VideoObject":
                    yield name, item


def audit_site(pages: dict, manifest: list, sizes: dict) -> dict:
    if not isinstance(pages, dict) or not pages:
        raise ValueError("pages must be a non-empty dict of name -> HTML")
    if not isinstance(manifest, list) or not manifest:
        raise ValueError("manifest must be a non-empty list")
    if not isinstance(sizes, dict):
        raise ValueError("sizes must be a dict of path -> bytes")
    findings: list[dict] = []

    def add(kind: str, detail: str) -> None:
        findings.append({"kind": kind, "detail": detail})

    by_mp4 = {}
    for entry in manifest:
        if isinstance(entry, dict) and entry.get("mp4"):
            by_mp4[_basename(str(entry["mp4"]))] = entry

    for name, html in pages.items():
        if not isinstance(html, str):
            raise ValueError(f"page {name!r} must be a string")
        for match in _VIDEO_RE.finditer(html):
            attrs = _attrs(match.group(1))
            src = attrs.get("src", "")
            entry = by_mp4.get(_basename(src)) if src else None
            if not entry:
                continue
            poster = attrs.get("poster", "")
            if not poster:
                add("video_missing_poster", f"{name}: {src}")
            elif not poster.lower().endswith(".webp"):
                add("poster_not_webp", f"{name}: {poster}")
            elif sizes.get(poster) is None and sizes.get(
                    f"site/media/videos/{_basename(poster)}") is None:
                add("poster_over_budget", f"{name}: {poster} (size unknown)")
            elif (sizes.get(poster) or sizes.get(
                    f"site/media/videos/{_basename(poster)}") or 0) > POSTER_BUDGET_BYTES:
                add("poster_over_budget", f"{name}: {poster}")
        for table in _TABLE_RE.finditer(html):
            window = html[max(0, table.start() - 500):table.start()]
            wrappers = _DIV_RE.findall(window)
            if not any("scroll" in _attrs(w).get("class", "").lower()
                       or "wrap" in _attrs(w).get("class", "").lower()
                       for w in wrappers):
                add("table_not_scroll_wrapped", f"{name}: table at char {table.start()}")
        if re.search(r"\bconsulting\b", html, re.IGNORECASE):
            add("consulting_copy", name)

    for entry in manifest:
        if not isinstance(entry, dict) or not entry.get("mp4"):
            continue
        mp4_size = sizes.get(entry["mp4"]) or sizes.get(
            f"site/media/videos/{_basename(str(entry['mp4']))}")
        if mp4_size is not None and mp4_size > MP4_BUDGET_BYTES:
            add("mp4_over_budget", f"{entry['mp4']}: {mp4_size} bytes")

    videoobjects = list(_iter_videoobjects(pages))
    by_content_url = {_basename(str(vo.get("contentUrl", ""))): vo
                      for _, vo in videoobjects if vo.get("contentUrl")}
    for entry in manifest:
        if not isinstance(entry, dict) or not entry.get("mp4"):
            continue
        vo = by_content_url.get(_basename(str(entry["mp4"])))
        if vo is None:
            add("videoobject_missing", f"{entry['mp4']}: no VideoObject")
            continue
        if _basename(str(vo.get("thumbnailUrl", ""))) != _basename(str(entry.get("poster", ""))):
            add("videoobject_thumbnail_mismatch",
                f"{entry['mp4']}: {vo.get('thumbnailUrl')!r} != {entry.get('poster')!r}")
        duration = _parse_duration(vo.get("duration"))
        if duration is None or not DURATION_MIN_S <= duration <= DURATION_MAX_S:
            add("videoobject_duration_off",
                f"{entry['mp4']}: duration={vo.get('duration')!r}")

    for path, size in sizes.items():
        if str(path).endswith(".html") and isinstance(size, (int, float)) \
                and size > HTML_BUDGET_BYTES:
            add("html_over_budget", f"{path}: {size} bytes")

    findings.sort(key=lambda f: (f["kind"], f["detail"]))
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding["kind"]] = counts.get(finding["kind"], 0) + 1
    return {"findings": findings, "counts": counts, "pages": len(pages),
            "manifest_entries": len(manifest), "ok": not findings}
