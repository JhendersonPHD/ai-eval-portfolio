#!/usr/bin/env python3
"""robots_sitemap_count_cli.py — sitemap.xml URL-count vs local HTML pages.

Read-only stdlib audit for the portfolio site (jonathonhendersonphd.com):
counts every ``<loc>`` in ``site/sitemap.xml``, maps each URL to its local
page under the site root, counts the local ``*.html`` pages, and reports the
parity between the two sets as Markdown.

Laws
----
R1 ``sitemap_loc_missing_on_disk`` — a sitemap ``<loc>`` maps to a file
   that does not exist under the root (stale registration; rc 1).
R2 ``page_not_in_sitemap`` — a local HTML page is not registered by any
   ``<loc>`` (invisible to crawlers that only read the sitemap; rc 1).
R3 ``sitemap_duplicate_loc`` — a ``<loc>`` repeats an earlier entry
   (first occurrence wins; duplicates are findings; rc 1).
A1 ``sitemap_host_mismatch`` advisory — a ``<loc>`` host differs from the
   ``--base-url`` host (rc-neutral; the path mapping still applies).

URL -> page mapping: the URL path is unquoted and resolved against the
root; an empty path or a trailing ``/`` resolves to ``index.html``.

Exit codes: 0 clean, 1 findings, 2 InputLaw (missing root/sitemap,
zero locs, zero pages).

Schema: ``l3-portfolio/robots-sitemap-count/v1``.

Usage::

    python3 scripts/robots_sitemap_count_cli.py --root site \
        --sitemap site/sitemap.xml \
        --md-out reports/robots-sitemap-count-2026-12-24.md \
        --json-out reports/robots-sitemap-count-2026-12-24.json
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urlparse

SCHEMA = "l3-portfolio/robots-sitemap-count/v1"

SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
DEFAULT_BASE_URL = "https://jonathonhendersonphd.com"


def _loc_to_rel(loc: str) -> str:
    """Map a sitemap ``<loc>`` URL to a root-relative page path."""
    path = unquote(urlparse(loc).path)
    if path in ("", "/"):
        return "index.html"
    if path.endswith("/"):
        return path.lstrip("/") + "index.html"
    return path.lstrip("/")


def collect_locs(sitemap: Path) -> List[str]:
    """Every ``<loc>`` text in the sitemap, document order, duplicates kept."""
    tree = ET.parse(sitemap)
    return [el.text.strip() for el in tree.getroot().iter(f"{SITEMAP_NS}loc")
            if el.text and el.text.strip()]


def summarize(root: Path, sitemap: Path, base_url: str) -> Dict[str, Any]:
    """Count sitemap URLs against local HTML pages. Deterministic."""
    locs = collect_locs(sitemap)
    base_host = urlparse(base_url).netloc

    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    disk = {str(p.relative_to(root)) for p in pages}

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    mapped: set = set()
    seen_locs: set = set()
    duplicate_locs = 0
    missing_on_disk = 0
    for loc in locs:
        rel = _loc_to_rel(loc)
        if loc in seen_locs:
            duplicate_locs += 1
            findings.append({"law": "sitemap_duplicate_loc", "loc": loc})
            continue
        seen_locs.add(loc)
        if urlparse(loc).netloc and urlparse(loc).netloc != base_host:
            advisories.append({"law": "sitemap_host_mismatch", "loc": loc,
                               "host": urlparse(loc).netloc})
        mapped.add(rel)
        if rel not in disk:
            missing_on_disk += 1
            findings.append({"law": "sitemap_loc_missing_on_disk",
                             "loc": loc, "page": rel})

    unregistered = sorted(disk - mapped)
    for rel in unregistered:
        findings.append({"law": "page_not_in_sitemap", "page": rel})

    findings.sort(key=lambda f: (f["law"], f.get("loc", f.get("page", "")),
                                 f.get("page", "")))
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "root": str(root),
        "sitemap": str(sitemap),
        "base_url": base_url,
        "summary": {
            "sitemap_locs": len(locs),
            "sitemap_unique_locs": len(seen_locs),
            "local_pages": len(pages),
            "matched": len(mapped & disk),
            "sitemap_loc_missing_on_disk": missing_on_disk,
            "sitemap_duplicate_locs": duplicate_locs,
            "page_not_in_sitemap": len(unregistered),
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": dict(sorted(by_law.items())),
            "clean": not findings,
        },
        "findings": findings,
        "advisories": advisories,
        "unregistered_pages": unregistered,
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [f"# {title}", "",
             f"- schema: `{payload['schema']}`",
             f"- root: `{payload['root']}`  sitemap: `{payload['sitemap']}`"
             f"  base-url: `{payload['base_url']}`",
             f"- sitemap `<loc>` entries: {s['sitemap_locs']}"
             f" (unique {s['sitemap_unique_locs']})",
             f"- local HTML pages: {s['local_pages']}"
             f"  matched: {s['matched']}",
             f"- findings: {s['findings']}"
             f"  advisories: {s['advisories']}"
             f"  by_law: {json.dumps(s['by_law'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if s["findings"]:
        lines += ["## Findings", "",
                  "|law|loc|page|", "|---|---|---|"]
        for f in payload["findings"]:
            lines.append(f"|{f['law']}|{f.get('loc') or '-'}"
                         f"|{f.get('page') or '-'}|")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", "",
                  "|law|loc|host|", "|---|---|---|"]
        for a in payload["advisories"]:
            lines.append(f"|{a['law']}|{a['loc']}|{a['host']}|")
        lines.append("")
    lines += ["## Counts", "",
              "|metric|value|", "|---|---|",
              f"|sitemap_locs|{s['sitemap_locs']}|",
              f"|sitemap_unique_locs|{s['sitemap_unique_locs']}|",
              f"|local_pages|{s['local_pages']}|",
              f"|matched|{s['matched']}|",
              f"|sitemap_loc_missing_on_disk|{s['sitemap_loc_missing_on_disk']}|",
              f"|sitemap_duplicate_locs|{s['sitemap_duplicate_locs']}|",
              f"|page_not_in_sitemap|{s['page_not_in_sitemap']}|",
              f"|findings|{s['findings']}|",
              f"|advisories|{s['advisories']}|",
              ""]
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"robots-sitemap-count InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="HTML root to scan (default: site)")
    ap.add_argument("--sitemap", default=None,
                    help="sitemap.xml path (default: <root>/sitemap.xml)")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL,
                    help="canonical site base URL for the host law")
    ap.add_argument("--md-out", default=None,
                    help="write the Markdown report here (default: stdout)")
    ap.add_argument("--json-out", default=None,
                    help="write the JSON payload here")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    sitemap = Path(args.sitemap) if args.sitemap else root / "sitemap.xml"
    if not sitemap.is_file():
        return _inputlaw(f"sitemap missing: {sitemap}")
    try:
        locs = collect_locs(sitemap)
    except ET.ParseError as exc:
        return _inputlaw(f"sitemap XML parse error: {exc}")
    if not locs:
        return _inputlaw(f"zero <loc> entries in {sitemap}")

    payload = summarize(root, sitemap, args.base_url)
    if payload["summary"]["local_pages"] == 0:
        return _inputlaw(f"zero HTML pages under {root}")

    md = render_md(payload, "Robots/sitemap URL-count audit")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"robots-sitemap-count: sitemap_locs={s['sitemap_locs']}"
          f" local_pages={s['local_pages']} matched={s['matched']}"
          f" findings={s['findings']} advisories={s['advisories']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}")
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
