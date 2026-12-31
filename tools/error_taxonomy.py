#!/usr/bin/env python3
"""Hierarchical failure-category share rollup over JSONL logs (stdlib).

Each row carries a category path (``--category``, default ``category``),
e.g. ``parse/json`` or ``model/hallucination``, split on ``--sep``
(default ``/``). By default only failures are counted (``--accepted``
field is false); ``--all`` counts every row. Every prefix of a path is
rolled up, so ``parse`` includes ``parse/json`` and ``parse/regex``.
Output is a flat table sorted by count desc then path, plus a nested
tree in JSON mode. Shares are fractions of the counted total.

Usage:
    python3 tools/error_taxonomy.py LOG.jsonl [--category category]
        [--accepted accepted] [--all] [--sep /] [--min-share 0.0] [--json]
Exit 0 ok, 2 bad input.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path


class TaxonomyError(ValueError):
    """Bad input: missing category, bad JSON, no counted rows."""


def load_categories(path, category="category", accepted="accepted", only_failures=True):
    """Return the list of category paths for the counted rows."""
    categories = []
    for lineno, line in enumerate(Path(path).read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise TaxonomyError(f"{path}:{lineno}: bad JSON: {exc}") from None
        if not isinstance(row, dict) or category not in row or row[category] is None:
            raise TaxonomyError(f"{path}:{lineno}: missing {category!r}")
        if only_failures and accepted in row and row[accepted] is not False:
            continue
        categories.append(str(row[category]))
    if not categories:
        raise TaxonomyError(f"{path}: no counted rows")
    return categories


def rollup(categories, sep="/"):
    """Return flat prefix counts: [{path, count, share}] sorted desc."""
    counts = Counter()
    for category in categories:
        parts = [p.strip() for p in category.split(sep) if p.strip()]
        if not parts:
            parts = ["<uncategorized>"]
        for depth in range(1, len(parts) + 1):
            counts[sep.join(parts[:depth])] += 1
    total = len(categories)
    return [{"path": path, "count": count, "share": count / total}
            for path, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def build_tree(flat, sep="/"):
    """Nest flat prefix counts into a tree of {count, share, children}."""
    tree = {}
    for entry in flat:
        node = tree
        for part in entry["path"].split(sep):
            children = node if node is tree else node["children"]
            node = children.setdefault(part, {"count": 0, "share": 0.0, "children": {}})
            if entry["count"] > node["count"]:
                node["count"] = entry["count"]
                node["share"] = entry["share"]
    return tree


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="JSONL log with category paths")
    ap.add_argument("--category", default="category")
    ap.add_argument("--accepted", default="accepted")
    ap.add_argument("--all", action="store_true", help="count all rows, not just failures")
    ap.add_argument("--sep", default="/")
    ap.add_argument("--min-share", type=float, default=0.0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        categories = load_categories(args.file, args.category, args.accepted,
                                     only_failures=not args.all)
        flat = [e for e in rollup(categories, args.sep) if e["share"] >= args.min_share]
    except (OSError, TaxonomyError) as exc:
        print(f"error_taxonomy: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"total": len(categories), "entries": flat,
                          "tree": build_tree(flat, args.sep)}, indent=2, sort_keys=True))
    else:
        print(f"total={len(categories)}")
        for entry in flat:
            print(f"{entry['path']}: {entry['count']} ({entry['share']:.1%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
