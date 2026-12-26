#!/usr/bin/env python3
"""list_jsonld_types_md.py — read-only JSON-LD @type census: HTML pages ->
Markdown inventory tables (wave 344, mm4_ci_portfolio).

WHY THIS EXISTS / DEDUPLICATION
-------------------------------
The video-overhaul spec needs one answer nobody currently has on disk:
"which structured-data types does the published site actually declare, and
where?" — for OG/Deep-Dive caption claims and for the SEO hygiene loops.
The three sibling JSON-LD tools are gates for one type each, none is a
census:

  * ``check_jsonld.py`` (W306) VALIDATES syntax + required fields, but its
    own docstring says deep descendants of a top-level object are NOT
    node-checked — Person/ListItem/ImageObject etc. are invisible to it.
  * ``check_article_ld.py`` (FT5 W367) extracts ONLY Article/TechArticle
    nodes; ``check_video_object_parity.py`` (W351) ONLY VideoObject;
    ``check_breadcrumb_list.py`` ONLY BreadcrumbList;
    ``videoobject_manifest_parity.py`` (W218) ONLY VideoObject parity vs
    manifest.

This CLI is the INVENTORY: every ``application/ld+json`` block in every
scanned page, every dict carrying ``@type`` anywhere in the tree (top-level,
``@graph`` children, array values, nested entities), listed per page with
its in-document path and identity, plus a distinct-type summary table.
READ-ONLY law: it never writes to any scanned file; its only writes are
``--md`` report files under ``reports/``. It emits no verdict on schema
correctness — validation stays with the gates above.

Laws (findings, rc-affecting — only census-integrity ones, so the syntax
gates are never duplicated):
  N1 block_unparseable  an ld+json block fails json.loads -> its types
                        cannot be counted (a silent hole in the census)
  N2 type_unenumerable  @type is present but neither a string nor a list
                        of strings (e.g. dict/int) -> same hole

Advisories (rc-neutral unless --strict):
  A1 no_blocks          page scanned but has zero ld+json blocks
  A2 type_missing       a document-level node (top-level object, array
                        item, or @graph child) carries no @type

Output shape (Markdown, GFM):
  1. header (source line, schema, params echoed)
  2. distinct @type summary table ``| @type | pages | nodes |`` sorted
     (-nodes, @type)
  3. per-page sections ``### <rel path>`` with node table
     ``| blk | line | path | @type | identity |`` in document order;
     truncated to --max-rows with an ellipsis row; census-integrity
     findings listed per page.

DETERMINISM law: no clock, no absolute paths for in-repo files, files
sorted by rel path, blocks in document order, nodes in depth-first
insertion order, summary sorted (-nodes, type). Two runs over the same
inputs are byte-identical.

CLI: ``list_jsonld_types_md.py PATH [PATH ...] [--root DIR] [--md] [--json]
[--strict] [--types T1,T2] [--max-rows N] [--title STR]``.  PATH is a file
or a directory (recursive ``*.html``).  rc: 0 clean / 1 findings (or
advisories under --strict) / 2 usage/IO / 3 banned-root refusal.
Pure stdlib (argparse, json, pathlib, re, sys, html.parser), offline,
zero CDN.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SCHEMA = "l3-portfolio/jsonld-type-census-md/v1"
REPO = Path(__file__).resolve().parent.parent
BANNED_ROOTS = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))
REPORT_STEM = "jsonld-type-census"
IDENTITY_KEYS = ("@id", "name", "headline", "url", "additionalType")


class InputError(Exception):
    """Usage/IO failure; main turns it into rc 2."""


def rel_display(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root))
    except ValueError:
        return str(path)


class BlockCollector(HTMLParser):
    """Collect (line, raw_text) for every application/ld+json script."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[int, str]] = []
        self._cur: list[str] | None = None
        self._line = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "script" or self._cur is not None:
            return
        a = dict(attrs)
        if (a.get("type") or "").strip().lower() == "application/ld+json":
            self._cur = []
            self._line = self.getpos()[0]

    def handle_data(self, data: str) -> None:
        if self._cur is not None:
            self._cur.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._cur is not None:
            self.blocks.append((self._line, "".join(self._cur)))
            self._cur = None


def collect_blocks(text: str) -> list[tuple[int, str]]:
    p = BlockCollector()
    p.feed(text)
    return p.blocks


def _trunc(value: str, n: int = 64) -> str:
    value = " ".join(value.split())
    return value if len(value) <= n else value[: n - 1] + "\u2026"


def identity_of(node: dict[str, Any]) -> str:
    for key in IDENTITY_KEYS:
        v = node.get(key)
        if isinstance(v, str) and v.strip():
            return _trunc(v)
        if isinstance(v, dict) and isinstance(v.get("name"), str):
            return _trunc(v["name"])
    return ""


def walk_nodes(parsed: Any) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Depth-first over dicts/lists. Returns (nodes, integrity issues).

    Each node: {path, type, kinds (comma-joined for list @type)}.
    Issues: {path, kind: N2} for @type values that cannot be enumerated.
    """
    nodes: list[dict[str, str]] = []
    issues: list[dict[str, str]] = []

    def visit(obj: Any, path: str) -> None:
        if isinstance(obj, dict):
            t = obj.get("@type")
            if t is None:
                pass
            elif isinstance(t, str) and t.strip():
                nodes.append({"path": path, "type": t.strip(),
                              "identity": identity_of(obj)})
            elif isinstance(t, list) and t and all(
                    isinstance(x, str) and x.strip() for x in t):
                for x in t:
                    nodes.append({"path": path, "type": x.strip(),
                                  "identity": identity_of(obj)})
            else:
                issues.append({"path": path, "kind": "N2"})
            for k, v in obj.items():
                if k == "@type":
                    continue
                visit(v, f"{path}.{k}" if path else k)
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                visit(v, f"{path}[{i}]")

    visit(parsed, "")
    return nodes, issues


def doc_level_missing_type(parsed: Any) -> int:
    """A2 count: document-level nodes (top object, array items, @graph
    children) with no @type key at all."""
    count = 0
    if isinstance(parsed, dict):
        if "@type" not in parsed:
            count += 1
        g = parsed.get("@graph")
        if isinstance(g, list):
            count += sum(1 for x in g if isinstance(x, dict) and "@type" not in x)
    elif isinstance(parsed, list):
        count += sum(1 for x in parsed if isinstance(x, dict) and "@type" not in x)
    return count


def census_page(path: Path, rel: str) -> dict[str, Any]:
    """Parse one HTML file -> page census record."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    rec: dict[str, Any] = {"file": rel, "line_rows": [], "findings": [],
                           "advisories": [], "block_count": 0}
    blocks = collect_blocks(text)
    rec["block_count"] = len(blocks)
    if not blocks:
        rec["advisories"].append({"kind": "A1",
                                  "detail": "page has no application/ld+json block"})
        return rec
    for bi, (line, raw) in enumerate(blocks, start=1):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            rec["findings"].append({"kind": "N1", "block": bi, "line": line,
                                    "detail": f"block {bi} at line {line} "
                                              f"failed to parse: {exc.msg}"})
            continue
        nodes, issues = walk_nodes(parsed)
        for iss in issues:
            rec["findings"].append({"kind": "N2", "block": bi, "line": line,
                                    "detail": f"block {bi} @type at "
                                              f"'{iss['path'] or '<root>'}' "
                                              "is not a string or list of strings"})
        miss = doc_level_missing_type(parsed)
        if miss:
            rec["advisories"].append({"kind": "A2", "block": bi, "line": line,
                                      "detail": f"block {bi}: {miss} document-level "
                                                "node(s) without @type"})
        for n in nodes:
            rec["line_rows"].append({"block": bi, "line": line,
                                     "path": n["path"] or "<root>",
                                     "type": n["type"], "identity": n["identity"]})
    return rec


def gather_files(paths: list[Path], root: Path) -> list[tuple[Path, str]]:
    """Expand positional files/dirs into a sorted unique (path, rel) list."""
    found: dict[str, Path] = {}
    for p in paths:
        if p.is_dir():
            for h in p.rglob("*.html"):
                if h.is_file():
                    found[rel_display(h, root)] = h
        elif p.is_file():
            found[rel_display(p, root)] = p
        else:
            raise InputError(f"no such file or directory: {p}")
    if not found:
        raise InputError("no HTML files found in the given paths")
    return sorted(found.items())


def summarize(pages: list[dict[str, Any]]) -> tuple[list[dict[str, Any]],
                                                     dict[str, int]]:
    """Distinct @type table rows + counts."""
    per_type: dict[str, dict[str, int]] = {}
    for pg in pages:
        seen_here: set[str] = set()
        for row in pg["line_rows"]:
            t = row["type"]
            agg = per_type.setdefault(t, {"pages": 0, "nodes": 0})
            agg["nodes"] += 1
            seen_here.add(t)
        for t in seen_here:
            per_type[t]["pages"] += 1
    rows = [{"type": t, "pages": v["pages"], "nodes": v["nodes"]}
            for t, v in per_type.items()]
    rows.sort(key=lambda r: (-r["nodes"], r["type"]))
    counts = {
        "pages_scanned": len(pages),
        "pages_with_blocks": sum(1 for pg in pages if pg["block_count"]),
        "blocks": sum(pg["block_count"] for pg in pages),
        "nodes": sum(len(pg["line_rows"]) for pg in pages),
        "distinct_types": len(rows),
        "findings": sum(len(pg["findings"]) for pg in pages),
        "advisories": sum(len(pg["advisories"]) for pg in pages),
    }
    return rows, counts


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def render_md(summary: list[dict[str, Any]], pages: list[dict[str, Any]],
              counts: dict[str, int], opts: dict[str, Any]) -> str:
    out: list[str] = []
    out.append(f"# {opts['title']}")
    out.append("")
    out.append(f"- Schema: `{SCHEMA}`")
    srcs = ", ".join(f"`{s}`" for s in opts["sources"])
    out.append(f"- Sources: {srcs}")
    out.append(f"- Pages scanned: {counts['pages_scanned']} | with ld+json: "
               f"{counts['pages_with_blocks']} | blocks: {counts['blocks']} | "
               f"@type nodes: {counts['nodes']} | distinct types: "
               f"{counts['distinct_types']}")
    if opts["types_filter"]:
        out.append(f"- Type filter: "
                   f"{', '.join(f'`{t}`' for t in sorted(opts['types_filter']))}")
    out.append("")
    out.append("## Distinct @type summary")
    out.append("")
    out.append("| @type | pages | nodes |")
    out.append("|---|---:|---:|")
    shown = summary[: opts["max_rows"]] if opts["max_rows"] else summary
    for r in shown:
        out.append(f"| {_cell(r['type'])} | {r['pages']} | {r['nodes']} |")
    if opts["max_rows"] and len(summary) > opts["max_rows"]:
        out.append(f"| … {len(summary) - opts['max_rows']} more | | |")
    out.append("")
    out.append("## Per-page inventory")
    for pg in pages:
        out.append("")
        out.append(f"### `{pg['file']}`")
        out.append("")
        if not pg["block_count"]:
            out.append("_No ld+json blocks._")
            if opts["strict"] and pg["advisories"]:
                for a in pg["advisories"]:
                    out.append(f"- {a['kind']} {a['detail']}")
            continue
        if not pg["line_rows"]:
            out.append("_Blocks present but no enumerable @type nodes._")
        else:
            out.append("| blk | line | path | @type | identity |")
            out.append("|---|---:|---|---|---|")
            rows = pg["line_rows"]
            shown = rows[: opts["max_rows"]] if opts["max_rows"] else rows
            for row in shown:
                out.append(f"| {row['block']} | {row['line']} | "
                           f"`{_cell(row['path'])}` | {_cell(row['type'])} | "
                           f"{_cell(row['identity'])} |")
            if opts["max_rows"] and len(rows) > opts["max_rows"]:
                out.append(f"| … | | {len(rows) - opts['max_rows']} more rows | | |")
        if pg["findings"]:
            out.append("")
            for f in pg["findings"]:
                out.append(f"- **{f['kind']}** {f['detail']}")
        if opts["strict"] and pg["advisories"]:
            out.append("")
            for a in pg["advisories"]:
                out.append(f"- {a['kind']} {a['detail']}")
    out.append("")
    out.append(f"_Totals: {counts['findings']} finding(s), "
               f"{counts['advisories']} advisory/advisories._")
    out.append("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="list_jsonld_types_md.py",
        description="Read-only JSON-LD @type census of HTML pages -> "
                    "reproducible Markdown inventory tables.")
    ap.add_argument("paths", nargs="+", help="HTML file(s) and/or dir(s) to scan")
    ap.add_argument("--root", default=str(REPO),
                    help="base dir for relative display (default: repo root)")
    ap.add_argument("--types", default="",
                    help="comma-separated @type allowlist (case-sensitive)")
    ap.add_argument("--max-rows", type=int, default=0,
                    help="truncate summary + per-page tables (0 = all)")
    ap.add_argument("--title", default="JSON-LD Type Census")
    ap.add_argument("--md", action="store_true",
                    help=f"write reports/{REPORT_STEM}.md + .json instead of stdout")
    ap.add_argument("--json", action="store_true",
                    help="machine-readable payload on stdout")
    ap.add_argument("--strict", action="store_true",
                    help="advisories affect rc and print per page")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: --root not a directory: {root}", file=sys.stderr)
        return 2

    resolved = []
    for p in args.paths:
        pp = Path(p)
        for cand in (pp, pp.resolve()):
            if any(cand == b or cand.is_relative_to(b) for b in BANNED_ROOTS):
                print(f"ERROR: {p} is inside a banned tree", file=sys.stderr)
                return 3
        if not (pp.exists()):
            print(f"ERROR: no such file or directory: {pp}", file=sys.stderr)
            return 2
        resolved.append(pp)

    try:
        files = gather_files(resolved, root)
        pages = [census_page(path, rel) for rel, path in files]
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    types_filter = {t.strip() for t in args.types.split(",") if t.strip()}
    if types_filter:
        for pg in pages:
            pg["line_rows"] = [r for r in pg["line_rows"]
                               if r["type"] in types_filter]
    summary, counts = summarize(pages)
    if not counts["nodes"]:
        print("ERROR: zero @type nodes enumerated across the scanned pages"
              + (" under the --types filter" if types_filter else ""),
              file=sys.stderr)
        return 2

    opts = {"title": args.title,
            "sources": [rel_display(p, root) for p in resolved],
            "types_filter": types_filter, "max_rows": args.max_rows,
            "strict": args.strict}
    doc = {
        "schema": SCHEMA,
        "sources": opts["sources"],
        "params": {"types": sorted(types_filter), "max_rows": args.max_rows,
                   "strict": args.strict, "title": args.title},
        "counts": counts,
        "summary": summary,
        "pages": [{"file": pg["file"], "blocks": pg["block_count"],
                   "nodes": pg["line_rows"], "findings": pg["findings"],
                   "advisories": pg["advisories"]} for pg in pages],
    }
    md = render_md(summary, pages, counts, opts)
    rc = 1 if (counts["findings"] or (args.strict and counts["advisories"])) else 0

    if args.md:
        out_dir = REPO / "reports"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{REPORT_STEM}.md").write_text(md, encoding="utf-8")
        (out_dir / f"{REPORT_STEM}.json").write_text(
            json.dumps(doc, indent=1, ensure_ascii=True) + "\n",
            encoding="utf-8")
        print(f"wrote reports/{REPORT_STEM}.md + .json")
    if args.json:
        print(json.dumps(doc, indent=1, ensure_ascii=True))
    elif not args.md:
        sys.stdout.write(md)
    return rc


if __name__ == "__main__":
    sys.exit(main())
