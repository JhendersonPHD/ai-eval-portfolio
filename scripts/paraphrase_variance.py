#!/usr/bin/env python3
"""Prompt-paraphrase score variance reporter over eval JSONL.

Input: one record per (item, paraphrase) run, ``{"item_id": "q1",
"paraphrase_id": "p2", "score": 0.8}`` (paraphrase aliases:
variant/paraphrase; score aliases: quality/accuracy/acc, 0-100
normalized to 0-1). Scores must be finite numbers. Per item: n
paraphrases, mean, sample standard deviation (ddof=1; 0.0 for a
single paraphrase), min, max, range, and mean absolute deviation
from the item mean. Overall: mean per-item std, mean range, max
range, fraction of items with >= 2 paraphrases, and the
worst-``--top`` items by std. ``--max-mean-std`` / ``--max-range``
exit 2 iff the overall mean std / any item range exceeds them.
``--generate N --seed S --mode stable|noisy`` builds N items x
``--paraphrases`` (default 5) deterministic paraphrases around a
per-item base score (noise sd 0.02 stable / 0.15 noisy, clipped
to [0, 1]). Schema ``continuous/paraphrase-variance/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import defaultdict

SCHEMA = "continuous/paraphrase-variance/v1"
_PARA_KEYS = ("paraphrase_id", "variant", "paraphrase")
_SCORE_KEYS = ("score", "quality", "accuracy", "acc")
_MODES = ("stable", "noisy")


def _score(value: object, lineno: int) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"line {lineno}: score must be a finite number, got {value!r}")
    s = float(value) / 100.0 if float(value) > 1.0 else float(value)
    if not 0.0 <= s <= 1.0:
        raise ValueError(f"line {lineno}: score out of range, got {value!r}")
    return s


def load_jsonl(path: str) -> list[tuple[str, str, float]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        rows = []
        for lineno, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(rec, dict):
                raise ValueError(f"line {lineno}: expected object, got {type(rec).__name__}")
            item = rec.get("item_id")
            if not isinstance(item, str) or not item.strip():
                raise ValueError(f"line {lineno}: missing item_id")
            para = next((rec[k] for k in _PARA_KEYS if k in rec), None)
            if not isinstance(para, str) or not para.strip():
                raise ValueError(f"line {lineno}: missing paraphrase_id/variant/paraphrase")
            score = next((rec[k] for k in _SCORE_KEYS if k in rec), None)
            if score is None:
                raise ValueError(f"line {lineno}: missing score/quality/accuracy/acc")
            rows.append((item.strip(), para.strip(), _score(score, lineno)))
        if not rows:
            raise ValueError("no records")
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def generate(n_items: int, seed: int, mode: str, paraphrases: int = 5) -> list[tuple[str, str, float]]:
    if n_items < 1:
        raise ValueError("n must be >= 1")
    if paraphrases < 1:
        raise ValueError("paraphrases must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"mode must be one of {_MODES}, got {mode!r}")
    rng = random.Random(seed)
    sd = 0.02 if mode == "stable" else 0.15
    rows = []
    for i in range(n_items):
        base = rng.uniform(0.2, 0.9)
        for j in range(paraphrases):
            score = min(1.0, max(0.0, rng.gauss(base, sd)))
            rows.append((f"item-{i}", f"p{j}", score))
    return rows


def analyze(rows: list[tuple[str, str, float]], top: int = 5) -> dict:
    if not rows:
        raise ValueError("no records")
    if top < 0:
        raise ValueError("top must be >= 0")
    by_item: dict[str, list[float]] = defaultdict(list)
    for item, _para, score in rows:
        by_item[item].append(score)
    items = []
    for item in sorted(by_item):
        scores = by_item[item]
        n = len(scores)
        mean = sum(scores) / n
        std = math.sqrt(sum((s - mean) ** 2 for s in scores) / (n - 1)) if n >= 2 else 0.0
        items.append({"item_id": item, "n_paraphrases": n, "mean": mean, "std": std,
                      "min": min(scores), "max": max(scores), "range": max(scores) - min(scores),
                      "mean_abs_dev": sum(abs(s - mean) for s in scores) / n})
    multi = [i for i in items if i["n_paraphrases"] >= 2]
    return {"schema": SCHEMA, "n": len(rows), "n_items": len(items),
            "fraction_multi_paraphrase": len(multi) / len(items),
            "mean_std": sum(i["std"] for i in items) / len(items),
            "mean_range": sum(i["range"] for i in items) / len(items),
            "max_range": max(i["range"] for i in items),
            "mean_of_means": sum(i["mean"] for i in items) / len(items),
            "worst_items": sorted(items, key=lambda i: (-i["std"], i["item_id"]))[:top],
            "items": items}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Prompt-paraphrase score variance over eval JSONL")
    p.add_argument("--input", default=None, help="JSONL {item_id, paraphrase_id, score} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N items")
    p.add_argument("--paraphrases", type=int, default=5, help="paraphrases per item (generate only)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="stable", choices=_MODES)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--top", type=int, default=5, help="worst-items count in report")
    p.add_argument("--max-mean-std", type=float, default=None, help="exit 2 iff overall mean std above this")
    p.add_argument("--max-range", type=float, default=None, help="exit 2 iff any item range above this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode, args.paraphrases)
            if args.emit_jsonl:
                for item, para, score in rows:
                    print(json.dumps({"item_id": item, "paraphrase_id": para, "score": score}))
                return 0
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows, args.top)
    except (OSError, ValueError) as exc:
        print(f"paraphrase-variance: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n']} n_items={result['n_items']} mean_std={result['mean_std']:.4f} "
              f"mean_range={result['mean_range']:.4f} max_range={result['max_range']:.4f} "
              f"mean_of_means={result['mean_of_means']:.4f}")
        for i in result["worst_items"]:
            print(f"  {i['item_id']} n={i['n_paraphrases']} mean={i['mean']:.4f} std={i['std']:.4f} range={i['range']:.4f}")
    if (args.max_mean_std is not None and result["mean_std"] > args.max_mean_std) or \
       (args.max_range is not None and result["max_range"] > args.max_range):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
