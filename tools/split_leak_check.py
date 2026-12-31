#!/usr/bin/env python3
"""Train/dev/test split leak checker over JSONL datasets.

Compares normalized text between splits (``--train``/``--dev``/
``--test``, at least two required). Normalization: casefold,
punctuation stripped, whitespace collapsed — so ``"Hello, World!"``
and ``"hello world"`` match. Two kinds of cross-split leaks:

* exact: identical normalized text;
* near: word 3-shingle Jaccard similarity >= ``--near`` (default
  0.8) for pairs that are not exact.

Within-split duplicates are counted in the summary but are not
leaks. Output lists at most ``--max-pairs`` (default 50) pairs,
sorted by similarity descending, then split names, then line numbers.

Usage: python3 tools/split_leak_check.py --train train.jsonl
        [--dev dev.jsonl] [--test test.jsonl] [--field text]
        [--near 0.8] [--max-pairs 50] [--format text|json]
        [--output PATH]
Exit 0 no cross-split leaks, 1 leaks found, 2 bad input.
"""
import argparse
import json
import re
import sys
from itertools import combinations
from pathlib import Path

_NON_WORD = re.compile(r"[^\w\s]", re.UNICODE)
_WHITESPACE = re.compile(r"\s+")


def normalize_text(text):
    """Casefold, strip punctuation, collapse whitespace."""
    return _WHITESPACE.sub(" ", _NON_WORD.sub("", text.casefold())).strip()


def shingles(text, size=3):
    """Set of word ``size``-shingles of normalized text.

    Texts with fewer than ``size`` words yield one shingle of the
    whole text (so short items can still near-match).
    """
    words = normalize_text(text).split()
    if not words:
        return set()
    if len(words) < size:
        return {" ".join(words)}
    return {" ".join(words[i:i + size]) for i in range(len(words) - size + 1)}


def jaccard(a, b):
    """Jaccard similarity of two shingle sets (0.0 when either empty)."""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load_split(path, field="text"):
    """Return (records, skipped) for one JSONL split.

    Records are ``{"line", "text", "normalized", "shingles"}`` for
    rows whose ``field`` is a non-empty string; other rows are counted
    as skipped.
    """
    records, skipped = [], 0
    for lineno, line in enumerate(
            Path(path).read_text(encoding="utf-8", errors="replace")
            .splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            skipped += 1
            continue
        value = row.get(field) if isinstance(row, dict) else None
        if not isinstance(value, str) or not value.strip():
            skipped += 1
            continue
        records.append({"line": lineno, "text": value,
                        "normalized": normalize_text(value),
                        "shingles": shingles(value)})
    return records, skipped


def find_leaks(splits, near=0.8):
    """Return (pairs, within_dupes) for {split_name: records}.

    Pairs are cross-split dicts {split_a, line_a, split_b, line_b,
    kind, similarity} sorted by similarity desc, then split names,
    then lines. ``within_dupes`` counts duplicate normalized texts
    inside each split.
    """
    pairs = []
    for name_a, name_b in combinations(sorted(splits), 2):
        for rec_a in splits[name_a]:
            for rec_b in splits[name_b]:
                if rec_a["normalized"] == rec_b["normalized"]:
                    pairs.append({"split_a": name_a, "line_a": rec_a["line"],
                                  "split_b": name_b, "line_b": rec_b["line"],
                                  "kind": "exact", "similarity": 1.0})
                else:
                    sim = jaccard(rec_a["shingles"], rec_b["shingles"])
                    if sim >= near:
                        pairs.append({"split_a": name_a,
                                      "line_a": rec_a["line"],
                                      "split_b": name_b,
                                      "line_b": rec_b["line"],
                                      "kind": "near",
                                      "similarity": round(sim, 4)})
    pairs.sort(key=lambda p: (-p["similarity"], p["split_a"], p["split_b"],
                              p["line_a"], p["line_b"]))
    within_dupes = {}
    for name, records in splits.items():
        seen, dupes = set(), 0
        for rec in records:
            if rec["normalized"] in seen:
                dupes += 1
            seen.add(rec["normalized"])
        within_dupes[name] = dupes
    return pairs, within_dupes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--train", type=Path)
    ap.add_argument("--dev", type=Path)
    ap.add_argument("--test", type=Path)
    ap.add_argument("--field", default="text",
                    help="text field in each JSONL row (default: text)")
    ap.add_argument("--near", type=float, default=0.8,
                    help="near-duplicate Jaccard threshold (default: 0.8)")
    ap.add_argument("--max-pairs", type=int, default=50)
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--output", type=Path, default=None,
                    help="write here instead of stdout")
    args = ap.parse_args(argv)
    splits_arg = {name: getattr(args, name)
                  for name in ("train", "dev", "test")}
    splits_arg = {k: v for k, v in splits_arg.items() if v is not None}
    if len(splits_arg) < 2:
        print("error: give at least two of --train/--dev/--test",
              file=sys.stderr)
        return 2
    if not 0 < args.near <= 1:
        print("error: --near must be in (0, 1]", file=sys.stderr)
        return 2
    if args.max_pairs < 1:
        print("error: --max-pairs must be >= 1", file=sys.stderr)
        return 2
    for name, path in splits_arg.items():
        if not path.is_file():
            print(f"error: {name} not a file: {path}", file=sys.stderr)
            return 2
    splits, skipped = {}, {}
    for name, path in splits_arg.items():
        splits[name], skipped[name] = load_split(path, args.field)
    pairs, within_dupes = find_leaks(splits, args.near)
    summary = {"splits": {name: {"records": len(recs),
                                 "skipped": skipped[name],
                                 "within_split_duplicates": within_dupes[name]}
                          for name, recs in splits.items()},
               "leaks": len(pairs), "near_threshold": args.near}
    if args.format == "json":
        text = json.dumps({"summary": summary,
                           "pairs": pairs[:args.max_pairs]}, indent=2) + "\n"
    else:
        lines = [f"leaks: {len(pairs)} (near threshold {args.near:g})"]
        for name in sorted(summary["splits"]):
            s = summary["splits"][name]
            lines.append(f"  {name}: {s['records']} records, "
                         f"{s['skipped']} skipped, "
                         f"{s['within_split_duplicates']} within-split "
                         f"duplicates")
        for pair in pairs[:args.max_pairs]:
            lines.append(f"{pair['kind']} {pair['similarity']:.4f}: "
                         f"{pair['split_a']} line {pair['line_a']} <-> "
                         f"{pair['split_b']} line {pair['line_b']}")
        if len(pairs) > args.max_pairs:
            lines.append(f"... and {len(pairs) - args.max_pairs} more")
        text = "\n".join(lines) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 1 if pairs else 0


if __name__ == "__main__":
    raise SystemExit(main())
