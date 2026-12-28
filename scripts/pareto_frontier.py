#!/usr/bin/env python3
"""Accuracy-vs-cost Pareto frontier over model eval rows (JSONL).

Input: JSONL, one record per model:
    {"model": "name", "accuracy": 0.0-1.0, "cost_per_1m_tokens": >= 0}
``--input -`` reads stdin. A row is dominated when another row has
cost <= and accuracy >=, with at least one strict. Identical
(cost, accuracy) rows do not dominate each other.

Selectors (over the frontier only): ``--max-cost`` keeps cost <= value,
``--min-accuracy`` keeps accuracy >= value; among survivors pick the
highest accuracy, ties broken by lowest cost. No survivor -> selected
null, exit 2. No selectors -> selected null, exit 0.

Stdlib only, offline, clockless. Schema ``continuous/pareto-frontier/v1``.
"""

from __future__ import annotations

import argparse
import json
import sys

SCHEMA = "continuous/pareto-frontier/v1"


def _num(obj: dict, key: str, lineno: int, lo: float, hi: float | None = None) -> float:
    v = obj.get(key)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < lo or (hi is not None and v > hi):
        raise ValueError(f"line {lineno}: {key} must be a number >= {lo}"
                         + (f" and <= {hi}" if hi is not None else "") + f", got {v!r}")
    return float(v)


def load_jsonl(path: str) -> list[dict]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        rows = []
        seen: set[str] = set()
        for lineno, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict) or not isinstance(obj.get("model"), str) or not obj["model"].strip():
                raise ValueError(f"line {lineno}: need non-empty string 'model'")
            if obj["model"] in seen:
                raise ValueError(f"line {lineno}: duplicate model {obj['model']!r}")
            seen.add(obj["model"])
            rows.append({"model": obj["model"],
                         "accuracy": _num(obj, "accuracy", lineno, 0.0, 1.0),
                         "cost_per_1m_tokens": _num(obj, "cost_per_1m_tokens", lineno, 0.0)})
    finally:
        if path != "-":
            handle.close()
    if not rows:
        raise ValueError("no records")
    return rows


def _dominates(a: dict, b: dict) -> bool:
    return (a["cost_per_1m_tokens"] <= b["cost_per_1m_tokens"]
            and a["accuracy"] >= b["accuracy"]
            and (a["cost_per_1m_tokens"] < b["cost_per_1m_tokens"] or a["accuracy"] > b["accuracy"]))


def frontier(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    front = [r for r in rows if not any(_dominates(o, r) for o in rows if o is not r)]
    front.sort(key=lambda r: (r["cost_per_1m_tokens"], -r["accuracy"], r["model"]))
    dominated = sorted((r for r in rows if r not in front),
                       key=lambda r: (r["cost_per_1m_tokens"], -r["accuracy"], r["model"]))
    return front, dominated


def select(front: list[dict], max_cost: float | None, min_accuracy: float | None) -> dict | None:
    pool = [r for r in front
            if (max_cost is None or r["cost_per_1m_tokens"] <= max_cost)
            and (min_accuracy is None or r["accuracy"] >= min_accuracy)]
    if not pool:
        return None
    return max(pool, key=lambda r: (r["accuracy"], -r["cost_per_1m_tokens"], r["model"]))


def analyze(rows: list[dict], max_cost: float | None = None,
            min_accuracy: float | None = None) -> dict:
    front, dominated = frontier(rows)
    selected = None if max_cost is None and min_accuracy is None else select(front, max_cost, min_accuracy)
    return {"n": len(rows), "frontier": front, "dominated": dominated, "selected": selected}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Pareto frontier: accuracy vs cost per 1M tokens")
    p.add_argument("--input", required=True, help="JSONL: {model, accuracy, cost_per_1m_tokens} (or -)")
    p.add_argument("--max-cost", type=float, help="selector: cost_per_1m_tokens <= value")
    p.add_argument("--min-accuracy", type=float, help="selector: accuracy >= value")
    p.add_argument("--json", action="store_true", help="emit JSON payload")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input), args.max_cost, args.min_accuracy)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"schema": SCHEMA, **result}, indent=2, sort_keys=True))
    else:
        print(f"n: {result['n']}  frontier: {len(result['frontier'])}  dominated: {len(result['dominated'])}")
        for r in result["frontier"]:
            print(f"  FRONTIER {r['model']}: accuracy={r['accuracy']:.4f} cost={r['cost_per_1m_tokens']:.4f}/1M")
        sel = result["selected"]
        print(f"selected: {sel['model'] if sel else None}")
    if (args.max_cost is not None or args.min_accuracy is not None) and result["selected"] is None:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
