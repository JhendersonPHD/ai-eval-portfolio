#!/usr/bin/env python3
"""Exact-match gate (MIT-licensed, L3 Portfolio).

Gate a generation / extraction run on exact-match accuracy, computed from
counts only (zero-leak: no ids, no text, no labels):

    exact_match = exact / total        (0.0 when total == 0)

A list of aggregates is summed first, then scored once — never averaged
per-row, so a tiny row cannot outweigh a large one. Exit 0 = passes,
1 = below floor, 2 = bad input. Stdlib only. --demo runs a synthetic
fixture (no external data).
"""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

DEFAULT_MIN_EXACT = 0.8


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def exact_match_from_counts(exact, total) -> dict:
    for name, v in (("exact", exact), ("total", total)):
        if not _is_int(v) or v < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    if exact > total:
        raise ValueError("exact must be <= total")
    return {"exact": exact, "total": total,
            "exact_match": round(exact / total, 4) if total else 0.0}


def score_exact_match(data, min_exact=DEFAULT_MIN_EXACT) -> dict:
    if isinstance(min_exact, bool) or not isinstance(min_exact, (int, float)) or not 0 <= min_exact <= 1:
        raise ValueError("min_exact must be between 0 and 1")
    records = data if isinstance(data, list) else [data]
    if not records:
        raise ValueError("input must be a record or a non-empty list")
    exact = total = 0
    for rec in records:
        if not isinstance(rec, dict) or set(rec) - {"exact", "total"}:
            raise ValueError("each record needs only exact/total counts")
        for key in ("exact", "total"):
            if key not in rec:
                raise ValueError(f"missing {key}")
            if not _is_int(rec[key]) or rec[key] < 0:
                raise ValueError(f"{key} must be a non-negative integer")
        exact += rec["exact"]
        total += rec["total"]
    result = exact_match_from_counts(exact, total)
    result["min_exact"] = min_exact
    result["passes"] = result["exact_match"] >= min_exact
    return result


def demo_data() -> dict:
    """Synthetic fixture: counts only, no ids/text/labels."""
    return {"exact": 38, "total": 50}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--min-exact", type=float, default=DEFAULT_MIN_EXACT)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.demo:
            data = demo_data()
        elif args.input:
            data = json.loads(Path(args.input).read_text(encoding="utf-8"))
        else:
            raise ValueError("pass --input or --demo")
        report = score_exact_match(data, min_exact=args.min_exact)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"exact_match={report['exact_match']} "
              f"exact={report['exact']} total={report['total']} passes={report['passes']}")
    return 0 if report["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
