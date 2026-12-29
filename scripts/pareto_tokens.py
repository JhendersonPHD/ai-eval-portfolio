#!/usr/bin/env python3
"""Accuracy-vs-token-cost Pareto frontier over model eval JSONL.

Input: one record per model eval, ``{"model": "name", "accuracy": 0-1|0-100,
"tokens_per_query": >= 0}`` (aliases: acc/score for accuracy;
mean_tokens/avg_tokens/token_cost/tokens for tokens). Duplicate models are
aggregated by mean accuracy and mean tokens. A model is dominated when another
has <= tokens and >= accuracy with at least one strict. Frontier is sorted by
tokens ascending; dominated rows list their dominators. The knee point is the
frontier point farthest (in range-normalized coordinates) from the chord
between the cheapest and most-accurate frontier points (needs >= 3 frontier
points, else null). ``--max-tokens``/``--min-accuracy`` select the best
frontier point under the constraints; exit 2 if a selector is given and none
qualifies. Schema ``continuous/pareto-tokens/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict

SCHEMA = "continuous/pareto-tokens/v1"
_ACC_KEYS = ("accuracy", "acc", "score")
_TOK_KEYS = ("tokens_per_query", "mean_tokens", "avg_tokens", "token_cost", "tokens")


def _accuracy(value: object, lineno: int) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"line {lineno}: accuracy must be a finite number, got {value!r}")
    acc = float(value) / 100.0 if value > 1.0 else float(value)
    if not 0.0 <= acc <= 1.0:
        raise ValueError(f"line {lineno}: accuracy out of range, got {value!r}")
    return acc


def _tokens(value: object, lineno: int) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"line {lineno}: tokens_per_query must be a finite number >= 0, got {value!r}")
    return float(value)


def load_jsonl(path: str) -> list[dict]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        by_model: dict[str, list[tuple[float, float]]] = defaultdict(list)
        for lineno, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            model = obj.get("model")
            acc = next((obj[k] for k in _ACC_KEYS if k in obj), None)
            tok = next((obj[k] for k in _TOK_KEYS if k in obj), None)
            if not isinstance(model, str) or not model.strip() or acc is None or tok is None:
                raise ValueError(f"line {lineno}: missing model/accuracy/tokens_per_query")
            by_model[model.strip()].append((_accuracy(acc, lineno), _tokens(tok, lineno)))
        if not by_model:
            raise ValueError("no records")
        return [{"model": m,
                 "accuracy": sum(a for a, _ in v) / len(v),
                 "tokens_per_query": sum(t for _, t in v) / len(v),
                 "n_runs": len(v)} for m, v in sorted(by_model.items())]
    finally:
        if path != "-":
            handle.close()


def _dominates(a: dict, b: dict) -> bool:
    return (a["tokens_per_query"] <= b["tokens_per_query"] and a["accuracy"] >= b["accuracy"]
            and (a["tokens_per_query"] < b["tokens_per_query"] or a["accuracy"] > b["accuracy"]))


def _knee(front: list[dict]) -> str | None:
    if len(front) < 3:
        return None
    t_range = front[-1]["tokens_per_query"] - front[0]["tokens_per_query"]
    a_range = front[-1]["accuracy"] - front[0]["accuracy"]
    if not t_range or not a_range:
        return None
    # Chord in normalized (tokens, accuracy) space runs from (0,0) to (1,1);
    # distance = |x - y| / sqrt(2), maximized by the most "above-diagonal" point.
    best = max(front[1:-1], key=lambda r: (r["accuracy"] / a_range - r["tokens_per_query"] / t_range))
    return best["model"]


def analyze(rows: list[dict], max_tokens: float | None = None,
            min_accuracy: float | None = None) -> dict:
    if not rows:
        raise ValueError("no records")
    front = sorted((r for r in rows if not any(_dominates(o, r) for o in rows if o is not r)),
                   key=lambda r: (r["tokens_per_query"], -r["accuracy"], r["model"]))
    dominated = [{"model": r["model"], "accuracy": r["accuracy"],
                  "tokens_per_query": r["tokens_per_query"],
                  "dominators": sorted(o["model"] for o in rows if o is not r and _dominates(o, r))}
                 for r in sorted((r for r in rows if any(_dominates(o, r) for o in rows if o is not r)),
                                 key=lambda r: (r["tokens_per_query"], r["model"]))]
    marginal = [{"from": a["model"], "to": b["model"],
                 "delta_accuracy": b["accuracy"] - a["accuracy"],
                 "delta_tokens": b["tokens_per_query"] - a["tokens_per_query"],
                 "accuracy_per_1k_extra_tokens": (1000 * (b["accuracy"] - a["accuracy"])
                                                  / (b["tokens_per_query"] - a["tokens_per_query"])
                                                  if b["tokens_per_query"] > a["tokens_per_query"] else None)}
                for a, b in zip(front, front[1:])]
    selected = None
    if max_tokens is not None or min_accuracy is not None:
        pool = [r for r in front
                if (max_tokens is None or r["tokens_per_query"] <= max_tokens)
                and (min_accuracy is None or r["accuracy"] >= min_accuracy)]
        if pool:
            selected = max(pool, key=lambda r: (r["accuracy"], -r["tokens_per_query"], r["model"]))
    return {"schema": SCHEMA, "n": len(rows), "frontier": front, "dominated": dominated,
            "knee": _knee(front), "marginal_gains": marginal, "selected": selected}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Pareto frontier: accuracy vs tokens per query")
    p.add_argument("--input", required=True, help="JSONL {model, accuracy, tokens_per_query} (or -)")
    p.add_argument("--max-tokens", type=float, help="selector: tokens_per_query <= value")
    p.add_argument("--min-accuracy", type=float, help="selector: accuracy >= value")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input), args.max_tokens, args.min_accuracy)
    except (OSError, ValueError) as exc:
        print(f"pareto-tokens: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"frontier: {', '.join(r['model'] for r in result['frontier']) or '(none)'}")
        for r in result["frontier"]:
            print(f"  {r['model']}: accuracy={r['accuracy']:.4f} tokens_per_query={r['tokens_per_query']:.1f}")
        print(f"knee={result['knee']} selected={result['selected']['model'] if result['selected'] else None}")
    if (args.max_tokens is not None or args.min_accuracy is not None) and result["selected"] is None:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
