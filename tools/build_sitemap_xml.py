#!/usr/bin/env python3
"""build_sitemap_xml.py — sitemap.xml generator CLI (wave 313).

Pure-stdlib CLI: a synthetic route manifest JSON
``{"base_url": …, "routes": [{"path": …, "lastmod": …,
"priority": …, "changefreq": …}]}``
-> one deterministic, valid sitemap 0.9 XML document
(``<?xml …?>`` + ``<urlset xmlns=…>`` + ``<url>`` entries).

Laws pinned:
- Loc law: ``base_url.rstrip("/") + "/" + path.strip("/")`` —
  exactly one slash between base and path, both sides normalized.
- Escape law: xml.sax.saxutils.escape(quote=True) — ``& " < >``
  all escaped in loc/lastmod/changefreq text.
- Priority law: EVERY entry emits ``<priority>``; missing ->
  ``0.5`` documented default (sitemaps.org/protocol.html); present
  but non-numeric/bool/out-of-[0,1]/NaN -> violation
  ``priority_invalid`` + default 0.5. Formatted via ``repr(float)``.
- Lastmod law: optional; must be ``YYYY-MM-DD`` or W3C datetime
  (``YYYY-MM-DDThh:mm:ss(.fff)?(Z|±hh:mm)``); invalid -> violation
  ``lastmod_invalid`` + row omitted; missing -> row omitted.
- Changefreq law: optional; one of {always, hourly, daily, weekly,
  monthly, yearly, never} (case-sensitive); invalid -> violation
  ``changefreq_invalid`` + row omitted; missing -> row omitted.
- Duplicate law: duplicate normalized loc -> violation
  ``duplicate_path``, FIRST occurrence wins.
- Sort law: entries sorted by loc ascending — byte-identical output
  for any input route order.
- Element order law: loc, lastmod, changefreq, priority.
- Required law: base_url + per-route path required; missing ->
  violation ``base_url_missing``/``path_missing`` and rc 1
  (fail-closed; surviving routes still render).
- Empty law: non-object manifest or missing/empty/non-list routes
  -> rc 2 (house empty-input law). Unreadable/bad JSON -> rc 2.
- Determinism: identical manifest bytes -> identical output.

CLI: ``build_sitemap_xml.py MANIFEST.json [--out FILE] [--report]``.
--report prints stderr JSON
``{schema: l3-portfolio/sitemap-xml/v1, n_urls, violations,
xml_sha256}``. rc 0/1/2. Importable: compute/render/main.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

CHANGEFREQ_OK = {"always", "hourly", "daily", "weekly", "monthly",
                 "yearly", "never"}
DEFAULT_PRIORITY = 0.5
_LASTMOD_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}$"
    r"|^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(\.\d+)?([Zz]|[+-]\d{2}:\d{2})$")


def _esc(value) -> str:
    return escape(str(value), {'"': "&quot;"})


def _clean(value) -> str | None:
    """String-strip; empty/None -> None (row omitted)."""
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _priority_line(value) -> tuple[str, dict | None]:
    """Return (repr(float) priority string, violation-or-None)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return repr(DEFAULT_PRIORITY), \
            {"kind": "priority_invalid", "detail": str(value)}
    p = float(value)
    if not (0.0 <= p <= 1.0):
        return repr(DEFAULT_PRIORITY), \
            {"kind": "priority_invalid", "detail": str(value)}
    return repr(p), None


def compute(manifest) -> tuple[list[dict], list[dict]]:
    """Return (entries sorted by loc, violations sorted by (kind,detail)).

    Each entry: {"loc": str, "lastmod": str|None,
    "changefreq": str|None, "priority": str}.
    """
    violations: list[dict] = []
    if not isinstance(manifest, dict):
        return [], [{"kind": "not_object",
                     "detail": str(type(manifest).__name__)}]

    routes = manifest.get("routes")
    if not isinstance(routes, list) or not routes:
        return [], [{"kind": "no_routes",
                     "detail": str(type(routes).__name__)}]

    base = _clean(manifest.get("base_url"))
    if base is None:
        violations.append({"kind": "base_url_missing", "detail": ""})

    seen: set[str] = set()
    entries: list[dict] = []
    for idx, route in enumerate(routes):
        if not isinstance(route, dict):
            violations.append({"kind": "route_not_object",
                               "detail": str(idx)})
            continue
        path = _clean(route.get("path"))
        if path is None:
            violations.append({"kind": "path_missing", "detail": str(idx)})
            continue
        loc = (base.rstrip("/") + "/" + path.strip("/")) if base else None
        if loc is None:
            continue  # base_url_missing already recorded
        if loc in seen:
            violations.append({"kind": "duplicate_path", "detail": loc})
            continue
        seen.add(loc)

        lastmod = _clean(route.get("lastmod"))
        if lastmod is not None and not _LASTMOD_RE.match(lastmod):
            violations.append({"kind": "lastmod_invalid",
                               "detail": lastmod})
            lastmod = None

        changefreq = _clean(route.get("changefreq"))
        if changefreq is not None and changefreq not in CHANGEFREQ_OK:
            violations.append({"kind": "changefreq_invalid",
                               "detail": changefreq})
            changefreq = None

        pri_val = route.get("priority", DEFAULT_PRIORITY)
        if pri_val is None:  # explicit null == missing (documented law)
            pri_val = DEFAULT_PRIORITY
        pri, viol = _priority_line(pri_val)
        if viol is not None:
            violations.append(viol)

        entries.append({"loc": loc, "lastmod": lastmod,
                        "changefreq": changefreq, "priority": pri})

    entries.sort(key=lambda e: e["loc"])
    violations.sort(key=lambda v: (v["kind"], v["detail"]))
    return entries, violations


def render(entries: list[dict]) -> str:
    """Full sitemap 0.9 document; element order loc/lastmod/changefreq/priority."""
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for e in entries:
        lines.append("  <url>")
        lines.append("    <loc>" + _esc(e["loc"]) + "</loc>")
        if e["lastmod"] is not None:
            lines.append("    <lastmod>" + _esc(e["lastmod"]) + "</lastmod>")
        if e["changefreq"] is not None:
            lines.append("    <changefreq>"
                         + _esc(e["changefreq"]) + "</changefreq>")
        lines.append("    <priority>" + e["priority"] + "</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("manifest", nargs="?", default=None,
                    help="route manifest JSON path")
    ap.add_argument("--out", default=None, help="write XML document to FILE")
    ap.add_argument("--report", action="store_true",
                    help="print stderr JSON summary")
    args = ap.parse_args(argv)

    if args.manifest is None:
        print("usage: build_sitemap_xml.py MANIFEST.json", file=sys.stderr)
        return 2
    path = Path(args.manifest)
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"unreadable manifest: {exc}", file=sys.stderr)
        return 2

    entries, violations = compute(manifest)
    kinds = {v["kind"] for v in violations}
    if kinds & {"not_object", "no_routes"}:
        print("empty manifest — no sitemap entries", file=sys.stderr)
        return 2
    body = render(entries)
    rc = 1 if (kinds & {"base_url_missing", "path_missing"}) else 0

    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    else:
        sys.stdout.write(body)

    if args.report:
        payload = {
            "schema": "l3-portfolio/sitemap-xml/v1",
            "n_urls": len(entries),
            "violations": violations,
            "xml_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        }
        print(json.dumps(payload, sort_keys=True), file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
