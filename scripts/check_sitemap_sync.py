#!/usr/bin/env python3
"""check_sitemap_sync.py — sitemap vs site/*.html coverage diff checker
(wave 175, queue head wt4_cua_grounding_v2-w2280-3).

Contract (stdlib-only, read-only, deterministic):
  Cross-checks the portfolio sitemap (default ``site/sitemap.xml``, supporting
  both ``<urlset>`` and ``<sitemapindex>`` roots) against the actual HTML
  pages under ``--root`` (default: portfolio ``site/``) and reports TWO
  violation kinds:

    stale_sitemap_url  a ``<loc>`` whose path has no matching file under
                       ``--root`` (page deleted/renamed but still listed).
    orphan_page        an HTML file under ``--root`` that no ``<loc>``
                       covers (page shipped but missing from the sitemap).

  Loc-to-file mapping uses ONLY the URL path component: host/scheme are
  ignored (``https://x.com/a/b.html`` -> ``a/b.html`` under root), the path
  is unquoted, and the root path ``/`` (or empty) maps to ``index.html``.
  This makes the checker host-agnostic and fixture-friendly.

  Hidden directories (any path part starting with ``.``) are skipped, and
  ``--exclude GLOB`` (repeatable, fnmatch where ``*`` crosses ``/``) drops
  root-relative paths from the orphan side only (a stale loc is still stale
  even if its file would be excluded).

  Violations are ``{kind, path, loc?}`` dicts sorted by ``(kind, path)``;
  ``by_kind`` counts them. Deterministic: same tree -> same output bytes.

Exit codes: 0 = clean, 2 = violations, 1 = bad input (missing/unreadable
  root or sitemap, or XML that does not parse).

CLI:
    --root PATH      HTML root (default: portfolio ``site/``)
    --sitemap PATH   sitemap file (default: ``<root>/sitemap.xml``)
    --exclude GLOB   repeatable; drop root-relative paths from the orphan scan
    --json           print the JSON payload
                     {root, sitemap, locs, files, stale, orphans, by_kind}

Importable API: ``parse_locs(sitemap_text)``, ``scan(root, sitemap,
excludes)``. No git, no network, no writes.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

REPO = Path(__file__).resolve().parents[1]  # portfolio root

LOC_RE = re.compile(r"<loc>\s*(.*?)\s*</loc>", re.DOTALL)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def parse_locs(sitemap_text: str) -> Tuple[List[str], str]:
    """Return (loc_strings_in_document_order, root_tag_without_namespace).

    Raises ValueError when the XML does not parse. For a ``<sitemapindex>``
    root the returned locs are the CHILD sitemap locations.
    """
    root = ET.fromstring(sitemap_text)
    rtag = _strip_ns(root.tag)
    locs: List[str] = []
    if rtag == "sitemapindex":
        for child in root:
            if _strip_ns(child.tag) != "sitemap":
                continue
            for el in child:
                if _strip_ns(el.tag) == "loc" and (el.text or "").strip():
                    locs.append(el.text.strip())
        return locs, rtag
    for el in root.iter():
        if _strip_ns(el.tag) == "loc" and (el.text or "").strip():
            locs.append(el.text.strip())
    return locs, rtag


def loc_to_rel(loc: str) -> str:
    """Map a sitemap <loc> URL to a root-relative file path ('' -> index)."""
    path = urlparse(loc).path
    path = unquote(path)
    path = path.lstrip("/")
    return path if path else "index.html"


def _iter_html(root: Path) -> List[str]:
    out: List[str] = []
    for p in sorted(root.rglob("*.html")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(part.startswith(".") for part in rel.split("/")[:-1]):
            continue
        out.append(rel)
    return out


def _excluded(rel: str, excludes: List[str]) -> bool:
    return any(fnmatch.fnmatch(rel, g) for g in excludes)


def scan(root: Path, sitemap: Path,
         excludes: Optional[List[str]] = None) -> Dict[str, Any]:
    """Read-only cross-check. Raises ValueError on bad input."""
    excludes = list(excludes or [])
    if not root.is_dir():
        raise ValueError(f"root not a directory: {root}")
    if not sitemap.is_file():
        raise ValueError(f"sitemap not a file: {sitemap}")
    try:
        text = sitemap.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"sitemap unreadable: {exc}") from exc
    try:
        locs, root_tag = parse_locs(text)
    except ET.ParseError as exc:
        raise ValueError(f"sitemap XML does not parse: {exc}") from exc

    # Resolve child sitemaps for <sitemapindex> roots: child <loc>s name
    # child sitemap FILES, not pages, so they never enter the page mapping.
    all_locs: List[str] = []
    missing_children: List[str] = []
    if root_tag == "sitemapindex":
        for child_loc in locs:
            child_path = _resolve_child(child_loc, sitemap, root)
            if child_path is None or not child_path.is_file():
                missing_children.append(child_loc)
                continue
            try:
                child_locs, _ = parse_locs(child_path.read_text(encoding="utf-8"))
            except (ET.ParseError, ValueError, OSError, UnicodeDecodeError):
                missing_children.append(child_loc)
                continue
            all_locs.extend(child_locs)
    else:
        all_locs = list(locs)

    files = _iter_html(root)
    file_set = set(files)
    rel_of: Dict[str, str] = {}
    stale: List[Dict[str, str]] = []
    seen_paths: set = set()
    for loc in all_locs:
        rel = loc_to_rel(loc)
        if rel in seen_paths:
            stale.append({"kind": "stale_sitemap_url", "path": rel, "loc": loc,
                          "detail": "duplicate <loc> path"})
            continue
        seen_paths.add(rel)
        rel_of[rel] = loc
        if rel not in file_set:
            stale.append({"kind": "stale_sitemap_url", "path": rel, "loc": loc})
    orphans: List[Dict[str, str]] = []
    for rel in files:
        if rel in rel_of:
            continue
        if _excluded(rel, excludes):
            continue
        orphans.append({"kind": "orphan_page", "path": rel})
    for m in missing_children:
        stale.append({"kind": "stale_sitemap_url", "path": loc_to_rel(m),
                      "loc": m, "detail": "child sitemap missing/unparsable"})

    stale.sort(key=lambda v: (v["path"], v.get("loc", "")))
    orphans.sort(key=lambda v: v["path"])
    violations = stale + orphans
    violations.sort(key=lambda v: (v["kind"], v["path"], v.get("loc", "")))
    by_kind: Dict[str, int] = {}
    for v in violations:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1
    return {
        "root": str(root),
        "sitemap": str(sitemap),
        "locs": sorted(all_locs),
        "files": sorted(files),
        "stale": stale,
        "orphans": orphans,
        "by_kind": by_kind,
        "violation_count": len(violations),
    }


def _resolve_child(child_loc: str, parent: Path, root: Path) -> Optional[Path]:
    rel = loc_to_rel(child_loc)
    for cand in (root / rel, parent.parent / rel, parent / rel):
        if cand.is_file():
            return cand
    return None


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=REPO / "site")
    ap.add_argument("--sitemap", type=Path, default=None)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root: Path = args.root
    sitemap: Path = args.sitemap or (root / "sitemap.xml")
    try:
        payload = scan(root, sitemap, args.exclude)
    except ValueError as exc:
        print(f"check_sitemap_sync: ERROR {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"sitemap: {payload['sitemap']}  locs={len(payload['locs'])}")
        print(f"root:    {payload['root']}  html files={len(payload['files'])}")
        for v in payload["stale"]:
            detail = f" ({v['detail']})" if v.get("detail") else ""
            print(f"STALE  {v['path']}{detail}  loc={v['loc']}")
        for v in payload["orphans"]:
            print(f"ORPHAN {v['path']}")
        print(f"by_kind={json.dumps(payload['by_kind'], sort_keys=True)} "
              f"total={payload['violation_count']}")
    return 2 if payload["violation_count"] else 0


if __name__ == "__main__":
    sys.exit(main())
