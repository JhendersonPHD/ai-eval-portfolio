#!/usr/bin/env python3
"""W246 (2026-12-24) — JSON-LD structured-data INVENTORY CLI (page × node ×
@type -> Markdown table + JSON).

Read-only, pure stdlib, deterministic (no wall clock). For every HTML page
under the site root it extracts each ``<script type="application/ld+json">``
block, parses it, walks every schema.org node (block-root nodes and ``@graph``
members — W263/W346 granularity), and emits:

1. a per-page summary table   page | blocks | nodes | @types present
2. a node detail table        page | line | node path | @type(s) | @id | name
3. a type rollup              @type | nodes | pages

Why this exists next to the four JSON-LD validators (DIVERGENCE stated
because the overlap is real): ``check_jsonld.py`` (W263) and
``check_jsonld_fields.py`` (W346) count VIOLATIONS against field maps, and
W346's ``type_census`` is a site-global ``{type: count}`` of MAPPED types.
None of them answers "what structured data does page X actually declare, at
which node, with which @id and name?" — the inventory question the video
overhaul (PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22) needs to see per-page
VideoObject/WebPage wiring at a glance. This CLI owns the LISTING axis:
nothing is a finding except an unparseable block (fail-closed, W259 law).

Grounding: Google parses JSON-LD anywhere in head or body and only ingests
blocks that parse (developers.google.com/search/docs/crawling-indexing/
join-structured-data); a silently broken block is invisible to Rich Results,
so N1 makes an unparseable block exit 1 instead of listing an empty page.

Exit codes: 0 clean inventory · 1 at least one parse error · 2 usage/IO.

Usage::

    python3 scripts/check_jsonld_inventory.py                 # MD on stdout
    python3 scripts/check_jsonld_inventory.py --json          # payload
    python3 scripts/check_jsonld_inventory.py --out reports/jsonld-inventory.md
    python3 scripts/check_jsonld_inventory.py --site-root site --page-glob "*.html"
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

SCHEMA = "l3-portfolio/jsonld-inventory/v1"
DEFAULT_SITE = Path(__file__).resolve().parent.parent / "site"
NAME_EXCERPT = 60


class _LdCollector(HTMLParser):
    """Capture ld+json block bodies with their opening-tag line numbers."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: List[Tuple[int, str]] = []
        self._depth = 0
        self._start_line = 0
        self._buf: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Any]]) -> None:
        if tag != "script":
            return
        a = dict(attrs)
        if (a.get("type") or "").strip().lower() == "application/ld+json":
            self._depth += 1
            if self._depth == 1:
                self._start_line = self.getpos()[0]
                self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._depth >= 1:
            self._depth -= 1
            if self._depth == 0:
                self.blocks.append((self._start_line, "".join(self._buf)))

    def handle_data(self, data: str) -> None:
        if self._depth >= 1:
            self._buf.append(data)

    def error(self, message: str) -> None:  # pragma: no cover (py3.10+)
        pass


def _type_members(node: Dict[str, Any]) -> List[str]:
    raw = node.get("@type")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [t for t in raw if isinstance(t, str)]
    return []


def _iter_nodes(block: Any, path: str) -> Iterable[Tuple[str, Dict[str, Any]]]:
    """Block-root nodes + @graph members (W263 granularity).

    A dict carrying ``@graph`` without ``@type`` is a pure CONTAINER: descend
    only. List forms recurse element-wise."""
    if isinstance(block, list):
        for i, item in enumerate(block):
            if isinstance(item, dict):
                yield (f"{path}[{i}]", item)
                yield from _iter_nodes(item.get("@graph"), f"{path}[{i}].@graph")
        return
    if not isinstance(block, dict):
        return
    if block.get("@graph") is not None and "@type" not in block:
        pass
    else:
        yield (path, block)
    graph = block.get("@graph")
    if graph is not None:
        yield from _iter_nodes(graph, f"{path}.@graph")


def _excerpt(node: Dict[str, Any]) -> str:
    for key in ("name", "headline", "title"):
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            text = re.sub(r"\s+", " ", value).strip()
            return text[:NAME_EXCERPT] + "…" if len(text) > NAME_EXCERPT else text
    return ""


def _cell(text: str) -> str:
    """Markdown-table-safe cell."""
    return (text or "").replace("|", "\\|").replace("\n", " ")


def inventory_site(site: Path, page_glob: str = "**/*.html",
                   skip_fragments: bool = True) -> Dict[str, Any]:
    """Build the full inventory payload. Never writes, never mutates."""
    pages = sorted((p for p in site.glob(page_glob) if p.is_file()),
                   key=lambda p: p.relative_to(site).as_posix())
    rows: List[Dict[str, Any]] = []
    parse_errors: List[Dict[str, Any]] = []
    type_roll: Dict[str, Dict[str, Any]] = {}
    page_summaries: List[Dict[str, Any]] = []
    blocks_total = 0

    for page in pages:
        rel = page.relative_to(site).as_posix()
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            parse_errors.append({"page": rel, "line": 0,
                                 "kind": "read_error", "detail": str(exc)})
            continue
        if skip_fragments and not re.search(r"<html[\s>]", text, re.I):
            continue  # include-fragment partials, W346 convention
        collector = _LdCollector()
        collector.feed(text)
        collector.close()
        blocks_total += len(collector.blocks)
        node_count = 0
        types_here: List[str] = []
        for line, body in collector.blocks:
            try:
                data = json.loads(body)
            except json.JSONDecodeError as exc:
                parse_errors.append({"page": rel, "line": line,
                                     "kind": "parse_error",
                                     "detail": str(exc)})
                continue
            for path, node in _iter_nodes(data, "$"):
                types = _type_members(node)
                node_count += 1
                row = {"page": rel, "line": line, "path": path,
                       "types": types,
                       "id": node.get("@id") if isinstance(node.get("@id"), str) else "",
                       "name": _excerpt(node)}
                rows.append(row)
                for t in types:
                    types_here.append(t)
                    entry = type_roll.setdefault(
                        t, {"nodes": 0, "pages": set()})
                    entry["nodes"] += 1
                    entry["pages"].add(rel)
                if not types:
                    entry = type_roll.setdefault(
                        "(no @type)", {"nodes": 0, "pages": set()})
                    entry["nodes"] += 1
                    entry["pages"].add(rel)
        if not types_here:
            types_here = []
        page_summaries.append({
            "page": rel, "blocks": len(collector.blocks), "nodes": node_count,
            "types": sorted(set(types_here)),
        })

    rollup = [{"type": t, "nodes": v["nodes"], "pages": sorted(v["pages"])}
              for t, v in sorted(type_roll.items())]
    for entry in rollup:
        entry["page_count"] = len(entry["pages"])
    return {
        "schema": SCHEMA,
        "site_root": str(site),
        "pages_scanned": len(page_summaries),
        "ld_blocks": blocks_total,
        "nodes": len(rows),
        "pages_without_ld": sorted(
            p["page"] for p in page_summaries if p["nodes"] == 0),
        "rows": rows,
        "pages": page_summaries,
        "type_rollup": rollup,
        "parse_errors": parse_errors,
        "clean": not parse_errors,
    }


def render_md(payload: Dict[str, Any]) -> str:
    nold = payload["pages_without_ld"]
    old_suffix = (" (" + ", ".join("`" + p + "`" for p in nold) + ")"
                  if nold else "")
    err_line = (f"- **parse errors: {len(payload['parse_errors'])}**"
                if payload["parse_errors"] else "- parse errors: 0")
    lines = [
        "# JSON-LD structured-data inventory",
        "",
        f"- schema: `{payload['schema']}`",
        f"- site root: `{payload['site_root']}`",
        f"- pages scanned: {payload['pages_scanned']} · ld+json blocks: "
        f"{payload['ld_blocks']} · nodes: {payload['nodes']}",
        f"- pages without ld+json: {len(nold)}{old_suffix}",
        err_line,
        "",
        "## Pages",
        "",
        "| page | blocks | nodes | @types |",
        "|---|---|---|---|",
    ]
    for p in payload["pages"]:
        lines.append(f"| `{_cell(p['page'])}` | {p['blocks']} | {p['nodes']} "
                     f"| {_cell(', '.join(p['types']) or '—')} |")
    lines += ["", "## Nodes", "",
              "| page | line | node path | @type | @id | name |",
              "|---|---|---|---|---|---|"]
    for r in payload["rows"]:
        lines.append(f"| `{_cell(r['page'])}` | {r['line']} "
                     f"| `{_cell(r['path'])}` | {_cell(', '.join(r['types']) or '—')} "
                     f"| {_cell(r['id'])} | {_cell(r['name'])} |")
    lines += ["", "## Type rollup", "",
              "| @type | nodes | pages |", "|---|---|---|"]
    for t in payload["type_rollup"]:
        lines.append(f"| `{_cell(t['type'])}` | {t['nodes']} | {t['page_count']} |")
    if payload["parse_errors"]:
        lines += ["", "## Parse errors (fail-closed)", "",
                  "| page | line | kind | detail |", "|---|---|---|---|"]
        for e in payload["parse_errors"]:
            lines.append(f"| `{_cell(e['page'])}` | {e['line']} | {e['kind']} "
                         f"| {_cell(e['detail'])} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-root", default=str(DEFAULT_SITE),
                    help=f"site root (default {DEFAULT_SITE})")
    ap.add_argument("--page-glob", default="**/*.html",
                    help="glob relative to site root (default **/*.html; "
                         "use *.html for the top level only)")
    ap.add_argument("--include-fragments", action="store_true",
                    help="also scan files without an <html> tag")
    ap.add_argument("--json", action="store_true",
                    help="print the machine payload on stdout")
    ap.add_argument("--out", default=None,
                    help="write the Markdown inventory here")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    site = Path(args.site_root)
    if not site.is_dir():
        print(f"jsonld-inventory: site root not found: {site}", file=sys.stderr)
        return 2
    payload = inventory_site(site, args.page_glob,
                             skip_fragments=not args.include_fragments)
    md = render_md(payload)
    if args.out:
        out = Path(args.out)
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(md, encoding="utf-8")
        except OSError as exc:
            print(f"jsonld-inventory: cannot write {out}: {exc}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(md, end="")
    return 1 if not payload["clean"] else 0


if __name__ == "__main__":
    sys.exit(main())
