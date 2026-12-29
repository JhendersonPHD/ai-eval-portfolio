#!/usr/bin/env python3
"""Wilson-interval accuracy leaderboard over per-item eval JSONL.

Input: one record per evaluated item, ``{"model": "m1", "correct": true}``
(aliases: system/name for model; label/ok/passed for correct; a record
without a model field is grouped under ``"unknown"``). For each model,
accuracy = correct/n and a Wilson score interval at ``--confidence``
(default 0.95) bounds it. Ranking is by interval LOWER bound (descending),
then accuracy, then n, then name -- so a model with 9/10 does not outrank
one with 900/1000 on raw accuracy alone. ``--min-lower`` exits 2 iff the
leader's lower bound is below it. ``--generate N --seed S`` builds
deterministic synthetic rows for three models with true accuracies
0.90/0.70/0.50 (``--emit-jsonl`` prints them). Schema
``continuous/wilson-leaderboard/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/wilson-leaderboard/v1"
_MODEL_KEYS = ("model", "system", "name")
_CORRECT_KEYS = ("correct", "label", "ok", "passed")
_Z = {0.90: 1.6448536269514722, 0.95: 1.959963984540054, 0.99: 2.5758293035489004}
_GENERATED = (("strong", 0.90), ("mid", 0.70), ("weak", 0.50))


def wilson_interval(correct: int, n: int, confidence: float = 0.95) -> tuple[float, float]:
    if n < 1:
        raise ValueError("n must be >= 1")
    if not 0 <= correct <= n:
        raise ValueError("correct must be between 0 and n")
    if confidence not in _Z:
        raise ValueError(f"confidence must be one of {sorted(_Z)}, got {confidence!r}")
    z = _Z[confidence]
    phat = correct / n
    denom = 1.0 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    half = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def _truthy(value: object, lineno: int) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        if value.lower() in ("true", "1", "yes", "pass"):
            return True
        if value.lower() in ("false", "0", "no", "fail"):
            return False
    raise ValueError(f"line {lineno}: correct must be bool/number/true|false string, got {value!r}")


def load_jsonl(path: str) -> list[tuple[str, bool]]:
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
            model = next((rec[k] for k in _MODEL_KEYS if k in rec), "unknown")
            if not isinstance(model, str) or not model:
                raise ValueError(f"line {lineno}: model must be a non-empty string, got {model!r}")
            key = next((k for k in _CORRECT_KEYS if k in rec), None)
            if key is None:
                raise ValueError(f"line {lineno}: missing correct/label/ok/passed")
            rows.append((model, _truthy(rec[key], lineno)))
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def generate(n: int, seed: int) -> list[tuple[str, bool]]:
    if n < 1:
        raise ValueError("n must be >= 1")
    rng = random.Random(seed)
    rows = []
    for model, p in _GENERATED:
        for _ in range(n):
            rows.append((model, rng.random() < p))
    return rows


def analyze(rows: list[tuple[str, bool]], confidence: float = 0.95) -> dict:
    if confidence not in _Z:
        raise ValueError(f"confidence must be one of {sorted(_Z)}, got {confidence!r}")
    if not rows:
        raise ValueError("no records")
    stats: dict[str, list[int]] = {}
    for model, correct in rows:
        entry = stats.setdefault(model, [0, 0])
        entry[0] += 1
        entry[1] += int(correct)
    leaderboard = []
    for model, (n, correct) in stats.items():
        low, high = wilson_interval(correct, n, confidence)
        leaderboard.append({
            "model": model, "n": n, "correct": correct,
            "accuracy": correct / n, "wilson_low": low, "wilson_high": high,
        })
    leaderboard.sort(key=lambda r: (-r["wilson_low"], -r["accuracy"], -r["n"], r["model"]))
    for rank, entry in enumerate(leaderboard, 1):
        entry["rank"] = rank
    return {"schema": SCHEMA, "confidence": confidence, "n_records": len(rows),
            "n_models": len(leaderboard), "leaderboard": leaderboard}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Wilson-interval accuracy leaderboard over eval JSONL")
    p.add_argument("--input", default=None, help="JSONL {model, correct} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic rows per model (strong/mid/weak)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--confidence", type=float, default=0.95, choices=sorted(_Z))
    p.add_argument("--min-lower", type=float, default=None, help="exit 2 iff leader's Wilson lower bound below this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed)
            if args.emit_jsonl:
                for model, correct in rows:
                    print(json.dumps({"model": model, "correct": correct}))
                return 0
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows, args.confidence)
    except (OSError, ValueError) as exc:
        print(f"wilson-leaderboard: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for r in result["leaderboard"]:
            print(f"#{r['rank']} {r['model']}: accuracy={r['accuracy']:.4f} "
                  f"wilson[{r['wilson_low']:.4f}, {r['wilson_high']:.4f}] n={r['n']} correct={r['correct']}")
    if args.min_lower is not None and result["leaderboard"][0]["wilson_low"] < args.min_lower:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
