#!/usr/bin/env python3
"""breadcrumb_nav_depth_cli.py — visible breadcrumb chain RESOLUTION + DEPTH audit.

For every local HTML page under ``--root`` (default ``site/``), collect the
VISIBLE breadcrumb nav — ``<nav aria-label="Breadcrumb">`` (case-insensitive)
or a nav whose class contains ``crumb``/``breadcrumb`` — and walk its crumb
``<li>`` items: first ``<a href>`` per crumb, the ``aria-current="page"``
terminal crumb, and each crumb's chain depth. Every crumb href is resolved
against the page's directory (root-relative ``/...`` and page-relative
``../...`` both supported) and checked to exist on disk; ``#fragment``
crumbs are checked against the target page's ``id=`` attributes.

WHY THIS CLI EXISTS (divergence stated, not implied)
----------------------------------------------------
* ``scripts/check_breadcrumb_jsonld.py`` (W174) owns the BreadcrumbList
  JSON-LD parity laws (position 1..n ordering, element order vs declared
  position, crumb names, last-crumb self-reference). This CLI owns the
  VISIBLE nav's chain: does every crumb RESOLVE, and is the chain DEPTH sane.
* ``scripts/check_internal_links.py`` owns whether hrefs resolve for humans
  site-wide; this CLI owns the crumb chain specifically, with per-chain depth
  laws and per-page rollups.
* ``scripts/internal_anchor_depth_cli.py`` owns global anchor depth; this CLI
  owns crumb fragments only (``#frag`` must exist as an id in the target).

Laws (one verdict per crumb; first law wins):
  V1 ``crumb_unresolved``    crumb href maps to no local file under --root
  V2 ``crumb_malformed``     crumb <li> has an empty/missing href anchor, or
                             is neither an anchor nor an aria-current span
  V3 ``crumb_anchor_missing`` href resolves, but its #fragment is not an id
                             in the target page
  V4 ``deep_traversal``      the crumb's relative path traverses more than
                             ``--max-traversal`` ``..`` segments (default 2)
                             — a chain climbing out of the site tree
  V5 ``chain_too_deep``      the whole chain exceeds ``--max-depth`` crumbs
                             (default 5; nav-depth convention)
  A1 ``crumb_external``      ADVISORY, rc-neutral: http(s)/mailto/tel/data
                             crumb — off-site chain, nothing local to resolve
  A2 ``breadcrumb_absent``   ADVISORY, rc-neutral: page carries no breadcrumb
                             nav at all

Outputs a Markdown report (``--md-out``, or stdout when omitted) plus optional
JSON (``--json-out``). Deterministic: pages sorted, crumbs in document order,
byte-identical across runs. Zero clock.

rc: 0 clean | 1 findings | 2 InputLaw (root missing / not a dir / zero pages /
negative bounds).
Schema: ``l3-portfolio/breadcrumb-nav-depth/v1``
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

SCHEMA = "l3-portfolio/breadcrumb-nav-depth/v1"
DEFAULT_MAX_TRAVERSAL = 2
DEFAULT_MAX_DEPTH = 5
_ID_RX = re.compile(r'id="([^"]+)"')


class _BreadcrumbCollector(HTMLParser):
    """One-pass collector of the first visible breadcrumb nav per page.

    Captures crumb <li> items: (li_index, first_anchor_href|None,
    has_aria_current). Nested navs inside a breadcrumb nav are ignored;
    only the FIRST breadcrumb nav on a page is audited (duplicate-nav drift
    is the W174 surface).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_nav = False
        self.nav_depth = 0
        self.found_nav = False
        self.crumbs: List[Dict[str, Any]] = []  # {"li": n, "href": s|None, "current": bool}
        self._li = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        d = {(k or "").lower(): (v or "").lower() for k, v in attrs}
        if not self.in_nav and tag == "nav":
            label = d.get("aria-label", "")
            cls = d.get("class", "")
            if "breadcrumb" in label or "crumb" in cls or "breadcrumb" in cls:
                self.in_nav = True
                self.found_nav = True
                self.nav_depth = 1
                self._li = 0
                return
        if not self.in_nav:
            return
        if tag == "nav":
            self.nav_depth += 1
            return
        if self.nav_depth > 0 and tag == "li":
            self.crumbs.append({"li": len(self.crumbs) + 1, "href": None,
                                "current": False})
        elif self.crumbs and tag == "a":
            crumb = self.crumbs[-1]
            if crumb["href"] is None:  # first anchor per crumb wins
                crumb["href"] = d.get("href") or None  # empty -> malformed
        elif self.crumbs and d.get("aria-current") == "page":
            self.crumbs[-1]["current"] = True

    def handle_endtag(self, tag: str) -> None:
        if not self.in_nav:
            return
        if tag == "nav":
            if self.nav_depth <= 1:
                self.in_nav = False
            else:
                self.nav_depth -= 1


def _resolve(href: str, page: Path, root: Path) -> Tuple[Optional[Path], int]:
    """Resolve a crumb href. Returns (target|None, traversal_count)."""
    raw = unquote(href).strip()
    if not raw:
        return (None, 0)
    parsed = urlparse(raw)
    if parsed.scheme:
        return (None, 0)  # external handled by caller
    rel = parsed.path
    if not rel:  # bare "#fragment": the page itself
        return (page, 0)
    traversals = rel_count(rel)
    if rel.startswith("/"):
        return (root / rel.lstrip("/"), traversals)
    return (page.parent / rel, traversals)


def rel_count(path: str) -> int:
    """Number of ``..`` segments traversed (depth climb out of the tree)."""
    return sum(1 for seg in path.split("/") if seg == "..")


_ids_cache: Dict[str, Optional[set]] = {}


def _frag_in(target: Path, frag: str) -> bool:
    key = str(target)
    if key not in _ids_cache:
        try:
            text = target.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        _ids_cache[key] = set(_ID_RX.findall(text))
    return frag in _ids_cache[key]


def audit_page(page: Path, root: Path, max_traversal: int,
               max_depth: int) -> Dict[str, Any]:
    """Audit one HTML page's visible breadcrumb chain."""
    collector = _BreadcrumbCollector()
    try:
        collector.feed(page.read_text(encoding="utf-8", errors="replace"))
    except OSError as exc:
        return {"page": str(page.relative_to(root)), "error": str(exc),
                "crumbs": []}
    records: List[Dict[str, Any]] = []
    for crumb in collector.crumbs:
        rec: Dict[str, Any] = {"li": crumb["li"], "current": crumb["current"],
                               "href": crumb["href"]}
        href = crumb["href"]
        if href is None:
            if crumb["current"]:
                rec["verdict"] = "ok"  # terminal link-free aria-current crumb
                records.append(rec)
                continue
            rec["verdict"] = "crumb_malformed"
            records.append(rec)
            continue
        parsed = urlparse(unquote(href).strip())
        if parsed.scheme in ("http", "https", "mailto", "tel", "data"):
            rec["verdict"] = "crumb_external"
            records.append(rec)
            continue
        target, traversals = _resolve(href, page, root)
        rec["traversal"] = traversals
        frag = parsed.fragment
        if target is None or not target.is_file():
            rec["verdict"] = "crumb_unresolved"
            records.append(rec)
            continue
        try:
            rec["asset_path"] = str(target.resolve().relative_to(root.resolve()))
        except ValueError:
            rec["asset_path"] = str(target)
        if traversals > max_traversal:
            rec["verdict"] = "deep_traversal"
            records.append(rec)
            continue
        if frag and not _frag_in(target, frag):
            rec["verdict"] = "crumb_anchor_missing"
            records.append(rec)
            continue
        rec["verdict"] = "ok"
        records.append(rec)
    chain_too_deep = len(records) > max_depth
    return {"page": str(page.relative_to(root)), "crumbs": records,
            "has_nav": collector.found_nav,
            "chain_depth": len(records),
            "chain_too_deep": chain_too_deep}


def summarize(root: Path, max_traversal: int,
              max_depth: int) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    results = [audit_page(p, root, max_traversal, max_depth) for p in pages]
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    crumbs_checked = 0
    nav_pages = 0
    for res in results:
        if res["has_nav"]:
            nav_pages += 1
            if res["chain_too_deep"]:
                findings.append({"page": res["page"],
                                 "verdict": "chain_too_deep",
                                 "chain_depth": res["chain_depth"]})
        else:
            advisories.append({"page": res["page"], "law": "breadcrumb_absent"})
        for rec in res["crumbs"]:
            crumbs_checked += 1
            if rec["verdict"] == "ok":
                continue
            if rec["verdict"] == "crumb_external":
                advisories.append({"page": res["page"],
                                   "law": rec["verdict"], **rec})
            else:
                findings.append({"page": res["page"], **rec})
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["verdict"]] = by_law.get(f["verdict"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "max_traversal": max_traversal,
        "max_depth": max_depth,
        "summary": {
            "pages": len(pages),
            "pages_with_nav": nav_pages,
            "crumbs_checked": crumbs_checked,
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": dict(sorted(by_law.items())),
            "clean": not findings,
        },
        "findings": findings,
        "advisories": advisories,
        "pages": results,
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [f"# {title}", "",
             f"- schema: `{payload['schema']}`",
             f"- root: `{payload['root']}`  max_traversal:"
             f" {payload['max_traversal']}  max_depth: {payload['max_depth']}",
             f"- pages: {s['pages']}  with breadcrumb nav: {s['pages_with_nav']}"
             f"  crumbs checked: {s['crumbs_checked']}",
             f"- findings: {s['findings']}  advisories: {s['advisories']}"
             f"  by_law: {json.dumps(s['by_law'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if s["findings"]:
        lines += ["## Findings", "",
                  "|page|li|law|href|traversal|",
                  "|---|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(
                f"|{f['page']}|{f.get('li', '-')}|{f['verdict']}"
                f"|{f.get('href', f.get('chain_depth', '-'))}"
                f"|{f.get('traversal', '-')}|")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", ""]
        by_page: Dict[str, List[str]] = {}
        for a in payload["advisories"]:
            by_page.setdefault(a["page"], []).append(a["law"])
        for page, laws in by_page.items():
            lines.append(f"- {page}: {', '.join(sorted(set(laws)))}")
        lines.append("")
    lines += ["## Per-page rollup", "",
              "|page|nav|crumbs|findings|advisories|",
              "|---|---|---|---|---|"]
    fmap: Dict[str, int] = {}
    amap: Dict[str, int] = {}
    for f in payload["findings"]:
        fmap[f["page"]] = fmap.get(f["page"], 0) + 1
    for a in payload["advisories"]:
        amap[a["page"]] = amap.get(a["page"], 0) + 1
    for res in payload["pages"]:
        lines.append(f"|{res['page']}|{1 if res['has_nav'] else 0}"
                     f"|{res['chain_depth']}|{fmap.get(res['page'], 0)}"
                     f"|{amap.get(res['page'], 0)}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"breadcrumb-nav-depth InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="HTML root to scan (default: site)")
    ap.add_argument("--md-out", default=None,
                    help="write the Markdown report here (default: stdout)")
    ap.add_argument("--json-out", default=None,
                    help="write the JSON payload here")
    ap.add_argument("--max-traversal", type=int, default=DEFAULT_MAX_TRAVERSAL,
                    help="max ``..`` segments per crumb (default 2)")
    ap.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH,
                    help="max crumbs per chain (default 5)")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    if args.max_traversal < 0 or args.max_depth < 0:
        return _inputlaw(f"negative bound: traversal={args.max_traversal}"
                         f" depth={args.max_depth}")
    payload = summarize(root, args.max_traversal, args.max_depth)
    if payload["summary"]["pages"] == 0:
        return _inputlaw(f"zero HTML pages under {root}")

    md = render_md(payload, "Breadcrumb nav depth + resolution audit")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"breadcrumb-nav-depth: pages={s['pages']} nav_pages={s['pages_with_nav']}"
          f" crumbs={s['crumbs_checked']} findings={s['findings']}"
          f" advisories={s['advisories']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}")
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
