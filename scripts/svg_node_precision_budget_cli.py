#!/usr/bin/env python3
"""svg_node_precision_budget_cli.py — W333 SVG NODE-COUNT and COORDINATE-
DECIMAL-PRECISION size-budget gate. Read-only, pure stdlib, offline,
byte-deterministic.

WHY THIS CLI EXISTS (collision disclosed, not implied)
------------------------------------------------------
Five SVG auditors ship in this repo and none opens the two axes this gate
owns:

  * ``tools/check_inline_svg_budget.py`` — inline ``<svg>`` BYTES + viewBox/
    aria presence. Its own docstring concedes "Bytes are a weak proxy".
  * ``scripts/svg_path_complexity_cli.py`` (W319) — path COMMAND counts and
    no-op transforms. It counts letters in ``d``; it never counts XML nodes
    and never looks at the number of digits in a coordinate.
  * ``scripts/check_svg_viewbox_budget.py`` (W103), ``portfolio_svg_viewbox_
    audit_cli.py`` (W128), ``check_svg_viewbox_aspect_cli.py`` (W213),
    ``svg_asset_fixture_gate_cli.py`` (W309) — the BOX, byte budget, ratio.
  * ``scripts/check_svg_charts.py`` (et6 w289) — title/desc/viewBox presence
    on standalone ``*.svg``; no geometry census.

The unowned surface, exactly: (a) how many drawing ELEMENTS (nodes) one
``<svg>`` contributes to the DOM and to paint cost — a 4 000-node matplotlib
export and a 40-byte one cost the same BYTES-per-node question nobody asks;
(b) how deep editor group-nesting runs (Inkscape/illustrator wrap every
shape in ``<g>`` ladders that clip-path math would flatten); (c) how many
DECIMALS the coordinates carry — design tools export 6+ fractional digits
where SVGO's ``floatPrecision`` default (3) is visually identical, so every
digit past the budget is pure transfer waste. Grounding fetched live
2026-12-28 (SVGO floatPrecision guidance, svg2css/proicons/svg-wow SVG
optimization guides): 2-3 decimals is the production norm; 6+ is editor
residue.

Laws (schema ``l3-portfolio/svg-node-precision-budget/v1``)
-----------------------------------------------------------
  N1 element_count_excess   [error]    a block with more than ``--max-nodes``
       (default 1000) element start-tags inside its root ``<svg>`` (the root
       itself is not counted; nested ``<svg>`` is a node).
  N2 element_count_watch    [advisory] nodes over ``--warn-nodes`` (default
       300) but within the error cap.
  N3 nesting_depth_excess   [advisory] root-relative element depth over
       ``--max-depth`` (default 12) — editor group ladders.
  D1 coordinate_over_precision [error] any coordinate number in a numeric
       attribute with strictly more than ``--max-decimals`` (default 6)
       fractional digits.
  D2 coordinate_needs_rounding [advisory] numbers over ``--warn-decimals``
       (default 3) fractional digits (SVGO floatPrecision norm).
  D3 precision_transfer_waste [advisory] estimated bytes removable by
       rounding every over-``--warn-decimals`` number down to it, at or over
       ``--min-waste-bytes`` (default 200) in one block.

Census only (never a finding here): ``bytes`` are W-inline-budget's law;
``commands`` are W319's; ``routed_missing_viewbox`` is W103/W128/W213/W309's.

Numeric-attribute scope: ``d points x y x1 x2 y1 y2 cx cy r rx ry width
height dx dy offset values from to stroke-width stroke-dasharray
stroke-dashoffset transform viewbox``. Text content (``<text>9.9…</text>``),
ids, class names and non-numeric attributes are NEVER parsed as coordinates.

Tokenizer limits (disclosed): a block runs from ``<svg`` to its matched
``</svg>`` (nesting-aware); ``>`` inside a quoted attribute value can clip a
single tag's census — the same accepted limitation as the sibling inline-byte
tool; comments and CDATA are skipped.

rc: 0 clean (advisories allowed) | 1 any N1/D1 error, or any advisory under
``--strict-advisories`` | 2 usage/IO error. Output sorted by (file, line,
kind); repeatable runs are byte-identical.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from fnmatch import fnmatch
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/svg-node-precision-budget/v1"
DEFAULT_MAX_NODES = 1000
DEFAULT_WARN_NODES = 300
DEFAULT_MAX_DEPTH = 12
DEFAULT_MAX_DECIMALS = 6
DEFAULT_WARN_DECIMALS = 3
DEFAULT_MIN_WASTE_BYTES = 200

NUMERIC_ATTRS = {
    "d", "points", "x", "y", "x1", "x2", "y1", "y2", "cx", "cy", "r", "rx",
    "ry", "width", "height", "dx", "dy", "offset", "values", "from", "to",
    "stroke-width", "stroke-dasharray", "stroke-dashoffset", "transform",
    "viewbox",
}
_SCAN_SUFFIXES = {".html", ".svg"}
_SKIP_DIR_NAMES = {"node_modules", ".git", ".venv", "__pycache__", ".next"}

_TAG_RE = re.compile(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<[^>]+>|$", re.S)
_OPEN_RE = re.compile(r"^<([a-zA-Z][\w:.\-]*)((?:[^>'\"]|'[^']*'|\"[^\"]*\")*)/?>$", re.S)
_CLOSE_NAME_RE = re.compile(r"^</([a-zA-Z][\w:.\-]*)", re.S)
_ATTR_RE = re.compile(r"([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(\"([^\"]*)\"|'([^']*)')")
_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _decimals(token: str) -> int:
    """Fractional digits of a numeric literal, ignoring any exponent
    (``1.25e-7`` carries 2 decimals; the exponent is magnitude, not budget)."""
    body = token.lower().split("e", 1)[0]
    if "." not in body:
        return 0
    return len(body.split(".", 1)[1])


def _iter_blocks(text: str, whole_is_svg: bool) -> List[Tuple[int, str]]:
    """Return [(line, block_text)] for each root-level ``<svg>`` element.
    ``whole_is_svg`` (a ``.svg`` file) takes the entire document as one block
    starting at line 1."""
    low = text.lower()
    blocks: List[Tuple[int, str]] = []
    if whole_is_svg:
        if "<svg" in low:
            blocks.append((1, text))
        return blocks
    i = 0
    while True:
        s = low.find("<svg", i)
        if s < 0:
            return blocks
        nxt = low[s + 4:s + 5]
        if nxt not in (" ", "\t", "\n", "\r", ">", "/"):
            i = s + 4
            continue
        depth = 0
        end = -1
        for m in _TAG_RE.finditer(text, s):
            tag = m.group(0)
            if not tag:
                break
            if tag.startswith("<!--") or tag.startswith("<![CDATA["):
                continue
            tl = tag.lower()
            if tl.startswith("</svg"):
                depth -= 1
                if depth == 0:
                    end = m.end()
                    break
                continue
            om = _OPEN_RE.match(tag)
            if om and om.group(1).lower() == "svg":
                depth += 1
                if tag.rstrip().endswith("/>"):
                    depth -= 1
                    if depth == 0:
                        end = m.end()
                        break
        if end == -1:  # unterminated block: census ends at EOF
            end = len(text)
        blocks.append((text.count("\n", 0, s) + 1, text[s:end]))
        i = max(end, s + 4)


def _scan_block(block: str) -> Tuple[int, int, int, int, int, int]:
    """(nodes, max_depth, numbers_total, worst_decimals, 0, 0) for one block.
    The root ``<svg>`` tag is not a node; its own attributes DO count.
    Depth uses a NAME STACK: every non-self-closing element pushes, its
    matching end tag pops — a flat row of ``<text>…</text>`` siblings must
    not ratchet depth the way the first draft let it."""
    nodes = 0
    stack: List[str] = []
    max_depth = 0
    numbers_total = 0
    worst_decimals = 0
    first_open_skipped = False
    for m in _TAG_RE.finditer(block):
        tag = m.group(0)
        if not tag:
            break
        if tag.startswith("<!--") or tag.startswith("<![CDATA["):
            continue
        if tag.lower().startswith("</"):
            cm = _CLOSE_NAME_RE.match(tag)
            if cm and stack and cm.group(1).lower() == stack[-1]:
                stack.pop()
            continue
        om = _OPEN_RE.match(tag)
        if not om:
            continue
        name = om.group(1).lower()
        attrs_blob = om.group(2) or ""
        selfclose = tag.rstrip().endswith("/>")
        if name == "svg" and not first_open_skipped:
            first_open_skipped = True  # the root itself; its attrs DO count
        else:
            nodes += 1
        for am in _ATTR_RE.finditer(attrs_blob):
            if am.group(1).lower() not in NUMERIC_ATTRS:
                continue
            val = am.group(3) if am.group(3) is not None else am.group(4)
            for tok in _NUM_RE.findall(val or ""):
                if not re.search(r"\d", tok):
                    continue
                numbers_total += 1
                d = _decimals(tok)
                if d > worst_decimals:
                    worst_decimals = d
        if not selfclose:
            stack.append(name)
            if len(stack) > max_depth:
                max_depth = len(stack)
    return nodes, max_depth, numbers_total, worst_decimals, 0, 0


def _precision_pass(block: str, warn_decimals: int) -> Tuple[int, int]:
    """(numbers over warn budget, estimated removable bytes). Each fractional
    digit past the budget is one byte rounding removes."""
    over = 0
    waste = 0
    for m in _TAG_RE.finditer(block):
        tag = m.group(0)
        if not tag or tag.startswith("<!--") or tag.startswith("<![CDATA[") or tag.startswith("</"):
            continue
        om = _OPEN_RE.match(tag)
        if not om:
            continue
        for am in _ATTR_RE.finditer(om.group(2) or ""):
            if am.group(1).lower() not in NUMERIC_ATTRS:
                continue
            val = am.group(3) if am.group(3) is not None else am.group(4)
            for tok in _NUM_RE.findall(val or ""):
                d = _decimals(tok)
                if d > warn_decimals:
                    over += 1
                    waste += d - warn_decimals
    return over, waste


def _iter_files(roots: List[Path], include: List[str], exclude: List[str]) -> List[Path]:
    seen: Dict[str, Path] = {}
    for root in roots:
        if root.is_file():
            cand = [root]
        else:
            cand = sorted(
                p for p in root.rglob("*")
                if p.is_file() and p.suffix.lower() in _SCAN_SUFFIXES
                and not any(part in _SKIP_DIR_NAMES or part.startswith(".") for part in p.relative_to(root).parts[:-1])
            )
        for p in cand:
            rel = p.relative_to(root).as_posix() if p != root else p.name
            if include and not any(fnmatch(rel, g) or fnmatch(p.name, g) for g in include):
                continue
            if exclude and any(fnmatch(rel, g) or fnmatch(p.name, g) for g in exclude):
                continue
            seen[str(p.resolve())] = p
    return sorted(seen.values(), key=lambda q: str(q))


def audit(roots: List[Path], include: List[str], exclude: List[str],
          max_nodes: int, warn_nodes: int, max_depth: int,
          max_decimals: int, warn_decimals: int, min_waste: int) -> Dict:
    findings: List[Dict] = []
    files_scanned = 0
    blocks = 0
    nodes_total = 0
    numbers_total = 0
    worst_decimals_all = 0
    waste_total = 0
    unterminated = 0
    for path in _iter_files(roots, include, exclude):
        files_scanned += 1
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:  # pragma: no cover - IO error is rc 2 territory
            findings.append({"file": str(path), "line": 0, "kind": "read_error",
                             "message": str(exc)})
            continue
        rel = str(path)
        whole = path.suffix.lower() == ".svg"
        for line, block in _iter_blocks(text, whole_is_svg=whole):
            blocks += 1
            if not whole and "</svg" not in block.lower():
                unterminated += 1
            nodes, depth, nnums, worst, _, _ = _scan_block(block)
            over, waste = _precision_pass(block, warn_decimals)
            nodes_total += nodes
            numbers_total += nnums
            waste_total += waste
            if worst > worst_decimals_all:
                worst_decimals_all = worst
            if nodes > max_nodes:
                findings.append({"file": rel, "line": line, "kind": "N1 element_count_excess",
                                 "nodes": nodes, "limit": max_nodes,
                                 "message": f"{nodes} element nodes exceed cap {max_nodes}"})
            elif nodes > warn_nodes:
                findings.append({"file": rel, "line": line, "kind": "N2 element_count_watch",
                                 "nodes": nodes, "limit": warn_nodes,
                                 "message": f"{nodes} element nodes over watch tier {warn_nodes}"})
            if depth > max_depth:
                findings.append({"file": rel, "line": line, "kind": "N3 nesting_depth_excess",
                                 "depth": depth, "limit": max_depth,
                                 "message": f"nesting depth {depth} exceeds {max_depth} (editor group ladder)"})
            if worst > max_decimals:
                findings.append({"file": rel, "line": line, "kind": "D1 coordinate_over_precision",
                                 "decimals": worst, "limit": max_decimals,
                                 "message": f"coordinate with {worst} decimals exceeds hard cap {max_decimals}"})
            elif over:
                findings.append({"file": rel, "line": line, "kind": "D2 coordinate_needs_rounding",
                                 "numbers": over, "limit": warn_decimals,
                                 "message": f"{over} numbers over {warn_decimals}-decimal budget (~{waste} B waste)"})
            if waste >= min_waste:
                findings.append({"file": rel, "line": line, "kind": "D3 precision_transfer_waste",
                                 "waste_bytes": waste, "limit": min_waste,
                                 "message": f"rounding to {warn_decimals} decimals saves ~{waste} B (>= {min_waste})"})
    findings.sort(key=lambda f: (f["file"], f["line"], f["kind"]))
    errors = [f for f in findings if f["kind"].startswith(("N1", "D1", "read_error"))]
    advisories = [f for f in findings if f not in errors]
    counts: Dict[str, int] = {}
    for f in findings:
        counts[f["kind"].split(" ", 1)[0]] = counts.get(f["kind"].split(" ", 1)[0], 0) + 1
    return {
        "schema": SCHEMA,
        "roots": [str(r) for r in roots],
        "files_scanned": files_scanned,
        "svg_blocks": blocks,
        "nodes_total": nodes_total,
        "numbers_total": numbers_total,
        "worst_decimals": worst_decimals_all,
        "estimated_waste_bytes": waste_total,
        "unterminated_blocks": unterminated,
        "config": {
            "max_nodes": max_nodes, "warn_nodes": warn_nodes, "max_depth": max_depth,
            "max_decimals": max_decimals, "warn_decimals": warn_decimals,
            "min_waste_bytes": min_waste,
        },
        "counts_by_kind": counts,
        "errors": len(errors),
        "advisories": len(advisories),
        "findings": findings,
        "clean": not errors,
    }


def _md(payload: Dict) -> str:
    lines = [
        f"# SVG node-count & decimal-precision budget ({SCHEMA})",
        "",
        f"- roots: {', '.join(payload['roots'])}",
        f"- files: {payload['files_scanned']} | svg blocks: {payload['svg_blocks']} "
        f"| nodes: {payload['nodes_total']} | numbers: {payload['numbers_total']}",
        f"- worst decimals: {payload['worst_decimals']} | est. waste: "
        f"{payload['estimated_waste_bytes']} B | unterminated blocks: {payload['unterminated_blocks']}",
        f"- errors: {payload['errors']} | advisories: {payload['advisories']}",
        "",
        "| file | line | kind | detail |",
        "|---|---|---|---|",
    ]
    for f in payload["findings"]:
        lines.append(f"| `{f['file']}` | {f['line']} | {f['kind']} | {f['message']} |")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="SVG node/precision size budget (W333)")
    ap.add_argument("--root", action="append", default=None, help="scan root (repeatable)")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--max-nodes", type=int, default=DEFAULT_MAX_NODES)
    ap.add_argument("--warn-nodes", type=int, default=DEFAULT_WARN_NODES)
    ap.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH)
    ap.add_argument("--max-decimals", type=int, default=DEFAULT_MAX_DECIMALS)
    ap.add_argument("--warn-decimals", type=int, default=DEFAULT_WARN_DECIMALS)
    ap.add_argument("--min-waste-bytes", type=int, default=DEFAULT_MIN_WASTE_BYTES)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(argv)
    if args.version:
        print(SCHEMA)
        return 0
    if not args.root:
        print("error: at least one --root is required", file=sys.stderr)
        return 2
    roots = [Path(r) for r in args.root]
    for r in roots:
        if not r.exists():
            print(f"error: root not found: {r}", file=sys.stderr)
            return 2
    for name in ("max_nodes", "warn_nodes", "max_depth", "max_decimals",
                 "warn_decimals", "min_waste_bytes"):
        if getattr(args, name) < 0:
            print(f"error: --{name.replace('_', '-')} must be >= 0", file=sys.stderr)
            return 2
    if args.warn_nodes > args.max_nodes or args.warn_decimals > args.max_decimals:
        print("error: warn tier must not exceed the error cap", file=sys.stderr)
        return 2
    payload = audit(
        roots, args.include, args.exclude,
        args.max_nodes, args.warn_nodes, args.max_depth,
        args.max_decimals, args.warn_decimals, args.min_waste_bytes,
    )
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(_md(payload), encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    elif not args.quiet:
        print(_md(payload))
    blocking = payload["errors"] + (payload["advisories"] if args.strict_advisories else 0)
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
