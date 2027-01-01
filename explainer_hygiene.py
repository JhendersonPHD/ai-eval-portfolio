#!/usr/bin/env python3
"""Explainer-page hygiene helpers (pure stdlib, no I/O).

Companion to ``site_hygiene_audit.audit_site`` (whole-site, in-memory).
This module fixes and checks one explainer page at a time:

* ``wrap_tables(html)`` — wrap every bare ``<table>...</table>`` in
  ``<div class="table-scroll">`` so tables scroll horizontally on
  mobile instead of overflowing the viewport (CWV / CLS hygiene).
  Idempotent: already-wrapped tables are left alone.
* ``build_videoobject(entry, base_url)`` — build a schema.org
  ``VideoObject`` dict from a ``site/media/videos/manifest.json``
  entry (``slug``, ``mp4``, ``poster``, ``duration_s``; optional
  ``title``/``description``/``uploadDate``). Duration is rendered as
  ISO-8601 (``PT30S``); ``contentUrl``/``thumbnailUrl`` are absolute
  under ``base_url``.
* ``audit_explainer_page(html, entry, base_url)`` — per-page checks:
  a ``<video>`` for the manifest mp4 with a ``.webp`` poster, a
  ``VideoObject`` JSON-LD block whose ``contentUrl``/``thumbnailUrl``
  basenames match the manifest and whose duration is 25-35 s, every
  table scroll-wrapped, page <= 90 KiB, and no ``consulting`` copy
  (strict L2/L3 air-gap). Returns ``{"findings": [...], "ok": bool}``.
"""
from __future__ import annotations

import json
import re

HTML_BUDGET_BYTES = 90 * 1024
DURATION_MIN_S, DURATION_MAX_S = 25.0, 35.0

_TABLE_RE = re.compile(r"(<table\b[^>]*>.*?</table\s*>)", re.IGNORECASE | re.DOTALL)
_WRAPPED_RE = re.compile(
    r'<div\b[^>]*class\s*=\s*["\'][^"\']*(?:scroll|wrap)[^"\']*["\'][^>]*>\s*$',
    re.IGNORECASE)
_VIDEO_RE = re.compile(r"<video\b([^>]*)>", re.IGNORECASE)
_ATTR_RE = re.compile(r"""(\w[\w-]*)\s*=\s*["']([^"']*)["']""", re.IGNORECASE)
_JSONLD_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL)
_DURATION_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$")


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


def _iso_duration(seconds: float) -> str:
    if seconds == int(seconds):
        return f"PT{int(seconds)}S"
    return f"PT{seconds}S"


def wrap_tables(html: str) -> str:
    """Wrap bare tables in a scroll div; idempotent."""
    if not isinstance(html, str):
        raise ValueError("html must be a string")

    def _wrap(match: re.Match) -> str:
        prefix = html[max(0, match.start() - 500):match.start()]
        if _WRAPPED_RE.search(prefix):
            return match.group(1)
        return f'<div class="table-scroll">{match.group(1)}</div>'

    return _TABLE_RE.sub(_wrap, html)


def build_videoobject(entry: dict, base_url: str) -> dict:
    """Build a schema.org VideoObject dict from a manifest entry."""
    if not isinstance(entry, dict):
        raise ValueError("entry must be a dict")
    for key in ("slug", "mp4", "poster", "duration_s"):
        if key not in entry:
            raise ValueError(f"missing {key}")
    duration = entry["duration_s"]
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration <= 0:
        raise ValueError("duration_s must be a positive number")
    base = base_url.rstrip("/") + "/media/videos/"
    obj = {
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": entry.get("title") or f"{entry['slug']} (30-Second Explainer)",
        "contentUrl": base + entry["mp4"],
        "thumbnailUrl": base + entry["poster"],
        "duration": _iso_duration(float(duration)),
    }
    if entry.get("description"):
        obj["description"] = entry["description"]
    if entry.get("uploadDate"):
        obj["uploadDate"] = entry["uploadDate"]
    return obj


def _iter_videoobjects(html: str):
    for m in _JSONLD_RE.finditer(html):
        try:
            data = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "VideoObject":
                yield item


def audit_explainer_page(html: str, entry: dict, base_url: str = "") -> dict:
    """Audit one explainer page against its manifest entry."""
    if not isinstance(html, str) or not html:
        raise ValueError("html must be a non-empty string")
    if not isinstance(entry, dict) or "mp4" not in entry or "poster" not in entry:
        raise ValueError("entry needs mp4 and poster")
    findings: list[dict] = []

    def add(kind: str, detail: str) -> None:
        findings.append({"kind": kind, "detail": detail})

    # Poster: a <video> for this mp4 with a .webp poster.
    videos = []
    for m in _VIDEO_RE.finditer(html):
        attrs = {k.lower(): v for k, v in _ATTR_RE.findall(m.group(1))}
        if _basename(attrs.get("src", "")) == entry["mp4"]:
            videos.append(attrs)
    if not videos:
        add("video_missing", f"no <video> for {entry['mp4']}")
    elif not videos[0].get("poster"):
        add("video_missing_poster", f"{entry['mp4']} has no poster")
    elif not videos[0]["poster"].lower().endswith(".webp"):
        add("poster_not_webp", videos[0]["poster"])

    # VideoObject parity.
    matches = [vo for vo in _iter_videoobjects(html)
               if _basename(vo.get("contentUrl", "")) == entry["mp4"]]
    if not matches:
        add("videoobject_missing", f"no VideoObject for {entry['mp4']}")
    else:
        vo = matches[0]
        if _basename(vo.get("thumbnailUrl", "")) != entry["poster"]:
            add("videoobject_thumbnail_mismatch", vo.get("thumbnailUrl", ""))
        secs = _parse_duration(vo.get("duration"))
        if secs is None or not DURATION_MIN_S <= secs <= DURATION_MAX_S:
            add("videoobject_duration_off", str(vo.get("duration")))

    # Tables: every <table> preceded within 500 chars by a scroll/wrap div.
    for m in re.finditer(r"<table\b", html, re.IGNORECASE):
        prefix = html[max(0, m.start() - 500):m.start()]
        if not _WRAPPED_RE.search(prefix):
            add("table_not_scroll_wrapped", f"table at char {m.start()}")

    if len(html.encode("utf-8")) > HTML_BUDGET_BYTES:
        add("html_over_budget", f"{len(html.encode('utf-8'))} bytes")
    if "consulting" in html.lower():
        add("consulting_copy", "word 'consulting' present (L2/L3 air-gap)")
    return {"findings": findings, "ok": not findings}
