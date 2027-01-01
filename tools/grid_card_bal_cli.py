#!/usr/bin/env python3
"""Showcase grid card balance audit (stdlib only).

Audits featured-project JSON arrays (``{grids: [...]}``, one
``{columns, cards}`` grid, or a bare card list with ``--columns``)
for clean 2/3-column row parity: greedy row packing honoring card
``span`` (1 or 2) must leave no single-card orphan row, no empty
rows, and no span wider than the grid. Flags duplicate/missing ids,
missing titles, and strict L3 air-gap leaks. Exit 0/1/2, --json/--out.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/grid-card-bal/v1"


class InputError(ValueError):
    pass


def _validate_columns(columns, where):
    if isinstance(columns, bool) or columns not in (2, 3):
        raise InputError(f"{where}: columns must be 2 or 3, got {columns!r}")
    return columns


def _pack_rows(cards, columns):
    """Greedy row packing; returns (rows, issues)."""
    rows, current, used = [], [], 0
    for card in cards:
        span = card.get("span", 1)
        if isinstance(span, bool) or span not in (1, 2):
            rows.append(current) if current else None
            return rows, [{"kind": "bad_span", "card": card.get("id"),
                           "detail": f"span {span!r} must be 1 or 2"}]
        if span > columns:
            return rows, [{"kind": "span_too_wide", "card": card.get("id"),
                           "detail": f"span {span} exceeds {columns} columns"}]
        if used + span > columns:
            rows.append(current)
            current, used = [], 0
        current.append(card.get("id"))
        used += span
    if current:
        rows.append(current)
    return rows, []


def audit_grid(grid, default_columns=None, allow_orphan=False):
    """Return a per-grid audit row."""
    if not isinstance(grid, dict):
        raise InputError("grid must be an object")
    grid_id = grid.get("id") or grid.get("name") or "grid"
    if not isinstance(grid_id, str) or not grid_id.strip():
        raise InputError("grid needs a non-empty id/name")
    columns = _validate_columns(grid.get("columns", default_columns), grid_id)
    cards = grid.get("cards")
    if not isinstance(cards, list) or not cards:
        raise InputError(f"{grid_id}: non-empty cards required")
    issues, seen = [], set()
    for index, card in enumerate(cards, 1):
        if not isinstance(card, dict):
            raise InputError(f"{grid_id} card {index}: object required")
        card_id = card.get("id")
        if not isinstance(card_id, str) or not card_id.strip():
            issues.append({"kind": "missing_id", "card": f"card-{index}",
                           "detail": f"card {index} has no id"})
            card_id = f"card-{index}"
        elif card_id in seen:
            issues.append({"kind": "duplicate_id", "card": card_id,
                           "detail": f"{card_id} appears twice"})
        seen.add(card_id)
        if not isinstance(card.get("title"), str) or not card["title"].strip():
            issues.append({"kind": "missing_title", "card": card_id,
                           "detail": f"{card_id} has no title"})
        elif re.search(r"\bL2\b|GlassThorn", card["title"], re.IGNORECASE):
            issues.append({"kind": "air_gap", "card": card_id,
                           "detail": f"{card_id} breaks the strict L3 air-gap"})
    rows, pack_issues = _pack_rows(cards, columns)
    issues.extend(pack_issues)
    if not pack_issues and rows:
        last_ids = rows[-1]
        last_used = sum(c.get("span", 1) for c in cards if c.get("id") in last_ids)
        if last_used < columns and not allow_orphan:
            issues.append({"kind": "orphan", "card": last_ids[-1],
                           "detail": f"last row uses {last_used}/{columns} slots"})
    return {"id": grid_id.strip(), "ok": not issues, "issues": issues,
            "columns": columns, "cards": len(cards), "rows": rows}


def audit_grids(data, default_columns=None, allow_orphan=False):
    if isinstance(data, dict) and isinstance(data.get("grids"), list):
        grids = data["grids"]
    elif isinstance(data, dict) and isinstance(data.get("cards"), list):
        grids = [data]
    elif isinstance(data, list):
        if default_columns is None:
            raise InputError("bare card list needs --columns 2 or 3")
        grids = [{"cards": data}]
    else:
        raise InputError("input must be {grids: [...]}, {columns, cards}, or a card list")
    if not grids:
        raise InputError("no grids")
    rows = [audit_grid(grid, default_columns, allow_orphan) for grid in grids]
    summary = {"schema": SCHEMA, "grids": len(rows),
               "pass": sum(r["ok"] for r in rows), "fail": sum(not r["ok"] for r in rows)}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="featured-project JSON file, or - for stdin")
    ap.add_argument("--columns", type=int, choices=(2, 3),
                    help="default column count for bare card lists")
    ap.add_argument("--allow-orphan", action="store_true",
                    help="permit a single-card last row")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = audit_grids(json.loads(text), args.columns, args.allow_orphan)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"grid_card_bal: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {'PASS' if r['ok'] else 'FAIL'}"
                 + (f" ({'; '.join(i['detail'] for i in r['issues'])})" if r["issues"] else "")
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['grids']} grids pass")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
