#!/usr/bin/env python3
"""W324 (2026-12-25) mm4_ci_portfolio — JSON-LD **node summary table** CLI:
list EVERY ``@type`` node declared by each HTML page, at ANY nesting depth,
into Markdown (or JSON). Read-only, pure stdlib, deterministic (no wall
clock, no network).

WHY THIS EXISTS NEXT TO THE JSON-LD SIBLINGS (the overlap is real; the gaps
are exact):

  * ``scripts/check_jsonld_inventory.py`` (W246) owns the LISTING axis at
    W263 granularity — block roots + ``@graph`` members only. On the live
    site that is 132 nodes; the depth-aware walk sees 633 typed nodes. Its
    rows never reach an embedded ``author`` / ``publisher`` / ``mainEntity``
    / ``itemListElement`` node, and it prints no property information.
  * ``scripts/portfolio_jsonld_types_cli.py`` (W273, outer lane) owns the
    depth-aware type CENSUS — but ``per_page`` is ``{type: count}``. It
    never emits a node ROW: no json path, no depth, no ``@id``, no name, no
    property list.
  * ``scripts/check_jsonld_fields.py`` (W346) and ``check_jsonld.py`` (W263)
    are required-field VALIDATORS against a hand-maintained map; they never
    report which properties a type actually carries site-wide.
  * ``jsonld_type_coverage_cli.py`` (W307, outer lane) judges context
    scoping, ``@type`` value shape and the ``<video>``-without-VideoObject
    join. No node listing at all.

Two axes only this CLI provides:

  1. **Depth-aware per-page node table.** One row per typed node: page,
     block line, json path, depth (1 = declared root/@graph member,
     >=2 = embedded under a property), ``@type`` values, ``@id``, name
     excerpt, and the node's own non-``@`` property keys. This is the table
     the video overhaul reads to see per-page VideoObject / WebPage /
     ItemList wiring at a glance.
  2. **Observed property-coverage rollup.** For each ``@type``: nodes,
     pages, declared/embedded split, and the properties actually present
     with their counts — a coverage matrix derived from the corpus rather
     than from a required-field map.

Findings (identity axis, grounded in JSON-LD 1.1 node merging):

  S1  ``id_type_conflict``  ERROR   — one non-empty ``@id`` declared by
      nodes whose ``@type`` SETS differ. JSON-LD 1.1: "two nodes with the
      same @id are one node" (w3.org/TR/json-ld11 §node-identifiers), so
      the merged node's type is whatever the consumer picks — the
      declaration is ambiguous, on one page or across pages.
  S2  ``id_redeclared_same_page``  ADVISORY — one ``@id`` declared more
      than once on a single page with an IDENTICAL type set: harmless to
      the merge, but the duplicate block is dead weight and a sign of a
      template emitting the same entity twice.

CENSUS-ONLY (never a finding here, incumbent-owned): unparseable blocks
(``blocks_unparseable`` — W246/W346 J0 own that law), ``@type`` value shape
(W307 T1/T2), context scoping (W307 C1/C3), required fields (W346 J1).

Exit codes: 0 clean or advisories-only · 1 >=1 ERROR (or ANY finding under
``--strict``) · 2 usage/IO (root missing, no page matched, output inside the
scanned root, unwritable output) · 3 banned tree (/home/jonathon/ZWork,
/home/jonathon/Probate) — fail-closed, nothing read, nothing written.

Usage::

    python3 scripts/jsonld_node_summary_cli.py                       # MD on stdout
    python3 scripts/jsonld_node_summary_cli.py --json                # payload
    python3 scripts/jsonld_node_summary_cli.py --out reports/jsonld-node-summary.md
    python3 scripts/jsonld_node_summary_cli.py --root site --pattern "**/*.html"
    python3 scripts/jsonld_node_summary_cli.py --types VideoObject,Person   # slice
    python3 scripts/jsonld_node_summary_cli.py site/index.html site/videos.html

W344 (2026-12-26) slice axes: positional ``pages`` replace the glob with an
explicit page list, ``--types`` keeps only nodes whose ``@type`` set intersects
the allow-list. Both narrow the node/rollup/identity view; the block census
(``blocks`` / ``blocks_unparseable``) stays filter-blind, since "which blocks
exist" is a corpus fact independent of which nodes you asked to read.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "ai-eval-portfolio/jsonld-node-summary/v2"
DEFAULT_ROOT = Path(__file__).resolve().parent.parent / "site"
BANNED = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
NAME_KEYS = ("name", "headline", "title")
EXCERPT = 60
PROP_KEYS_SHOWN = 8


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
        if (dict(attrs).get("type") or "").strip().lower() != "application/ld+json":
            return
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


def type_members(node: Dict[str, Any]) -> List[str]:
    """String @type values of a node (single IRI or array of IRIs)."""
    raw = node.get("@type")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [t for t in raw if isinstance(t, str)]
    return []


def iter_typed(block: Any, path: str = "$", depth: int = 1
               ) -> Iterable[Tuple[str, int, Dict[str, Any]]]:
    """Yield (json-path, depth, node) for EVERY dict carrying ``@type``.

    ``@graph`` is a transparent container (depth unchanged — W246/W273
    granularity); every other property nests one level deeper. Non-``@``
    keys are walked in sorted order so the output is deterministic.
    """
    if isinstance(block, list):
        for i, item in enumerate(block):
            yield from iter_typed(item, f"{path}[{i}]", depth)
        return
    if not isinstance(block, dict):
        return
    if "@type" in block:
        yield path, depth, block
    for key in sorted(block):
        if key.startswith("@") and key != "@graph":
            continue
        child_depth = depth if key == "@graph" else depth + 1
        yield from iter_typed(block[key], f"{path}.{key}", child_depth)


def node_props(node: Dict[str, Any]) -> List[str]:
    return sorted(k for k in node if not k.startswith("@"))


def excerpt(node: Dict[str, Any]) -> str:
    for key in NAME_KEYS:
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            text = re.sub(r"\s+", " ", value).strip()
            return text[:EXCERPT] + "…" if len(text) > EXCERPT else text
    return ""


def _cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


def scan(root: Path, pattern: str = "**/*.html", *,
         paths: Optional[Sequence[Path]] = None,
         types: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """Build the full payload. Never writes, never mutates.

    ``paths`` swaps the glob for an explicit page list (callers validate that
    each entry resolves inside ``root``); ``types`` is an @type allow-list —
    nodes outside it are not listed, counted, rolled up, or fed to the
    identity laws, so a filtered run audits one slice of the graph.
    """
    type_filter = set(types) if types else None
    if paths is not None:
        pages = sorted(paths, key=lambda p: p.relative_to(root).as_posix())
    else:
        pages = sorted((p for p in root.glob(pattern) if p.is_file()),
                       key=lambda p: p.relative_to(root).as_posix())
    fragments_skipped = 0
    blocks_total = 0
    blocks_unparseable = 0
    nodes_total = 0
    declared_total = 0
    embedded_total = 0
    page_rows: List[Dict[str, Any]] = []
    rollup: Dict[str, Dict[str, Any]] = {}
    by_id: Dict[str, List[Dict[str, Any]]] = {}

    for page in pages:
        rel = page.relative_to(root).as_posix()
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not re.search(r"<html[\s>]", text, re.I):
            fragments_skipped += 1  # include-fragment partials (W346 convention)
            continue
        collector = _LdCollector()
        collector.feed(text)
        collector.close()
        blocks_total += len(collector.blocks)
        unparseable = 0
        rows: List[Dict[str, Any]] = []
        for line, body in collector.blocks:
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                unparseable += 1
                continue
            for path, depth, node in iter_typed(data):
                types = type_members(node)
                if type_filter is not None and not (set(types) & type_filter):
                    continue
                ident = node.get("@id")
                ident = ident.strip() if isinstance(ident, str) else ""
                row = {
                    "line": line,
                    "path": path,
                    "depth": depth,
                    "types": types,
                    "id": ident,
                    "name": excerpt(node),
                    "props": node_props(node),
                }
                rows.append(row)
                bucket = "declared" if depth == 1 else "embedded"
                for t in types or ["(no @type)"]:
                    entry = rollup.setdefault(t, {"nodes": 0, "pages": set(),
                                                  "declared": 0, "embedded": 0,
                                                  "props": {}})
                    entry["nodes"] += 1
                    entry["pages"].add(rel)
                    entry[bucket] += 1
                    for prop in row["props"]:
                        entry["props"][prop] = entry["props"].get(prop, 0) + 1
                if ident:
                    by_id.setdefault(ident, []).append(
                        {"page": rel, "line": line, "path": path,
                         "types": sorted(set(types))})
        blocks_unparseable += unparseable
        nodes_total += len(rows)
        declared_total += sum(1 for r in rows if r["depth"] == 1)
        embedded_total += sum(1 for r in rows if r["depth"] > 1)
        page_rows.append({
            "page": rel,
            "blocks": len(collector.blocks),
            "unparseable": unparseable,
            "nodes": len(rows),
            "declared": sum(1 for r in rows if r["depth"] == 1),
            "embedded": sum(1 for r in rows if r["depth"] > 1),
            "types": sorted({t for r in rows for t in r["types"]}),
            "rows": rows,
        })

    findings: List[Dict[str, Any]] = []
    for ident in sorted(by_id):
        decls = by_id[ident]
        if len(decls) < 2:
            continue
        type_sets = {tuple(d["types"]) for d in decls}
        if len(type_sets) > 1:
            findings.append({
                "law": "S1",
                "kind": "id_type_conflict",
                "severity": "error",
                "id": ident,
                "detail": (f"@id {ident!r} declared {len(decls)}x with DIFFERING "
                           f"@type sets {sorted(type_sets)} — JSON-LD 1.1 merges "
                           f"same-@id nodes into one, so the node's type is "
                           f"ambiguous"),
                "where": [f"{d['page']}:{d['line']}" for d in decls],
            })
            continue
        seen: Dict[str, int] = {}
        for d in decls:
            seen[d["page"]] = seen.get(d["page"], 0) + 1
        for page in sorted(seen):
            if seen[page] > 1:
                findings.append({
                    "law": "S2",
                    "kind": "id_redeclared_same_page",
                    "severity": "advisory",
                    "id": ident,
                    "detail": (f"@id {ident!r} declared {seen[page]}x on "
                               f"{page} with an identical @type set — the "
                               f"duplicate declaration is dead weight"),
                    "where": [f"{d['page']}:{d['line']}" for d in decls
                              if d["page"] == page],
                })

    type_rollup = [{
        "type": t,
        "nodes": v["nodes"],
        "pages": sorted(v["pages"]),
        "page_count": len(v["pages"]),
        "declared": v["declared"],
        "embedded": v["embedded"],
        "properties": [[k, v["props"][k]] for k in sorted(v["props"])],
    } for t, v in sorted(rollup.items())]

    filters = {
        "types": sorted(type_filter) if type_filter else [],
        "pages": ([p.relative_to(root).as_posix() for p in pages]
                  if paths is not None else []),
    }
    return {
        "schema": SCHEMA,
        "root": str(root),
        "pages_scanned": len(page_rows),
        "pages_with_nodes": sum(1 for p in page_rows if p["nodes"]),
        "fragments_skipped": fragments_skipped,
        "blocks": blocks_total,
        "blocks_unparseable": blocks_unparseable,
        "nodes": nodes_total,
        "declared": declared_total,
        "embedded": embedded_total,
        "pages": page_rows,
        "type_rollup": type_rollup,
        "findings": findings,
        "filters": filters,
    }


def _props_cell(props: Sequence[str]) -> str:
    shown = list(props)[:PROP_KEYS_SHOWN]
    cell = ", ".join(shown)
    if len(props) > PROP_KEYS_SHOWN:
        cell += f", … (+{len(props) - PROP_KEYS_SHOWN})"
    return cell or "—"


def render_md(payload: Dict[str, Any]) -> str:
    out: List[str] = []
    out.append("# JSON-LD node summary")
    out.append("")
    out.append(f"- root: `{payload['root']}`")
    out.append(f"- pages scanned: {payload['pages_scanned']} "
               f"({payload['pages_with_nodes']} with typed nodes, "
               f"{payload['fragments_skipped']} fragments skipped)")
    out.append(f"- ld+json blocks: {payload['blocks']} "
               f"({payload['blocks_unparseable']} unparseable — census only)")
    out.append(f"- typed nodes: {payload['nodes']} "
               f"({payload['declared']} declared, {payload['embedded']} embedded)")
    flt = payload.get("filters") or {}
    if flt.get("types"):
        out.append(f"- type filter: {', '.join(flt['types'])} — node counts and "
                   f"the rollup describe this slice only; block census is "
                   f"filter-blind")
    if flt.get("pages"):
        out.append(f"- explicit pages: {', '.join(flt['pages'])} — the glob "
                   f"was bypassed for these files")
    out.append("")
    out.append("## Per-page summary")
    out.append("")
    out.append("| page | blocks | nodes | declared | embedded | @types |")
    out.append("| --- | --- | --- | --- | --- | --- |")
    for page in payload["pages"]:
        out.append("| {page} | {blocks} | {nodes} | {declared} | {embedded} | {types} |".format(
            page=_cell(page["page"]), blocks=page["blocks"], nodes=page["nodes"],
            declared=page["declared"], embedded=page["embedded"],
            types=_cell(", ".join(page["types"]) or "—")))
    out.append("")
    for page in payload["pages"]:
        if not page["rows"]:
            continue
        out.append(f"## Node table — `{page['page']}`")
        out.append("")
        out.append("| line | path | depth | @type | @id | name | properties |")
        out.append("| --- | --- | --- | --- | --- | --- | --- |")
        for row in page["rows"]:
            out.append("| {line} | {path} | {depth} | {types} | {id} | {name} | {props} |".format(
                line=row["line"], path=_cell(row["path"]), depth=row["depth"],
                types=_cell(", ".join(row["types"]) or "—"),
                id=_cell(row["id"] or "—"), name=_cell(row["name"] or "—"),
                props=_cell(_props_cell(row["props"]))))
        out.append("")
    out.append("## Type rollup (observed property coverage)")
    out.append("")
    out.append("| @type | nodes | pages | declared | embedded | properties (key×count) |")
    out.append("| --- | --- | --- | --- | --- | --- |")
    for entry in payload["type_rollup"]:
        props = ", ".join(f"{k}×{n}" for k, n in entry["properties"]) or "—"
        out.append("| {t} | {n} | {p} | {d} | {e} | {props} |".format(
            t=_cell(entry["type"]), n=entry["nodes"], p=entry["page_count"],
            d=entry["declared"], e=entry["embedded"], props=_cell(props)))
    out.append("")
    errors = [f for f in payload["findings"] if f["severity"] == "error"]
    advisories = [f for f in payload["findings"] if f["severity"] == "advisory"]
    out.append("## Findings")
    out.append("")
    if not payload["findings"]:
        out.append("None.")
    else:
        for finding in payload["findings"]:
            out.append(f"- **{finding['law']}** `{finding['kind']}` "
                       f"({finding['severity']}) — {finding['detail']} "
                       f"[{', '.join(finding['where'])}]")
    out.append("")
    verdict = "PASS" if not payload["findings"] else ("FAIL" if errors else "WARN")
    out.append(f"## Verdict: **{verdict}** — errors {len(errors)}, "
               f"advisories {len(advisories)}")
    out.append("")
    return "\n".join(out)


def _inside(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="List every JSON-LD @type node per HTML page into Markdown.")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT,
                        help="site root to scan (default: ../site)")
    parser.add_argument("--pattern", default="**/*.html",
                        help="glob under --root (default: **/*.html)")
    parser.add_argument("pages", nargs="*", type=Path,
                        help="explicit HTML pages under --root (bypasses --pattern)")
    parser.add_argument("--types", default="",
                        help="comma-separated @type allow-list; slices the "
                             "node/rollup/identity view (block census stays "
                             "filter-blind)")
    parser.add_argument("--out", type=Path, help="write Markdown here")
    parser.add_argument("--json-out", type=Path, help="write JSON payload here")
    parser.add_argument("--json", action="store_true",
                        help="print JSON instead of Markdown")
    parser.add_argument("--strict", action="store_true",
                        help="advisories become errors (rc 1)")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress stdout report")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    if any(str(root).startswith(b) for b in BANNED):
        print(f"jsonld-node-summary: banned tree, nothing read: {root}",
              file=sys.stderr)
        return 3
    if not root.is_dir():
        print(f"jsonld-node-summary: root not found: {root}", file=sys.stderr)
        return 2
    for target in (args.out, args.json_out):
        if target is not None and _inside(target, root):
            print(f"jsonld-node-summary: output inside scanned root: {target}",
                  file=sys.stderr)
            return 2

    resolved: List[Path] = []
    for raw in args.pages:
        # A relative page may be written under --root ("index.html") or from
        # the caller's cwd ("site/index.html"); the first that exists wins.
        candidates = [raw] if raw.is_absolute() else [root / raw, Path.cwd() / raw]
        hit = next((c.resolve() for c in candidates if c.is_file()), None)
        if hit is None:
            print(f"jsonld-node-summary: page not found: {raw}",
                  file=sys.stderr)
            return 2
        if not _inside(hit, root):
            print(f"jsonld-node-summary: page outside root: {raw}",
                  file=sys.stderr)
            return 2
        resolved.append(hit)
    type_args = [t.strip() for t in args.types.split(",") if t.strip()]
    payload = scan(root, args.pattern, paths=resolved or None,
                   types=type_args or None)
    if not payload["pages_scanned"]:
        what = ("selected pages" if resolved else f"pattern {args.pattern!r}")
        print(f"jsonld-node-summary: no HTML page matched {what} under {root}",
              file=sys.stderr)
        return 2

    md = render_md(payload)
    try:
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(md, encoding="utf-8")
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8")
    except OSError as exc:
        print(f"jsonld-node-summary: cannot write output: {exc}", file=sys.stderr)
        return 2

    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            print(md, end="")

    errors = sum(1 for f in payload["findings"] if f["severity"] == "error")
    if errors or (args.strict and payload["findings"]):
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
