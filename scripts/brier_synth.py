#!/usr/bin/env python3
"""Synthetic multiclass Brier/log-loss evaluator.

Generates seeded prediction JSONL from a latent true distribution, then
scores it with brier_logloss.analyze. Modes distort the true probabilities
before sampling the label: calibrated (identity), overconfident (temperature
< 1, sharpened), underconfident (temperature > 1, flattened). Same seed =>
same latent draws, so modes are directly comparable.
Schema ``continuous/brier-synth/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import brier_logloss as bl  # noqa: E402

SCHEMA = "continuous/brier-synth/v1"
_TEMPERATURE = {"calibrated": 1.0, "overconfident": 0.5, "underconfident": 2.0}


def temper(probs: list[float], temperature: float) -> list[float]:
    if temperature <= 0:
        raise ValueError("temperature must be > 0")
    weights = [p ** (1.0 / temperature) if p > 0 else 0.0 for p in probs]
    total = sum(weights)
    return [w / total for w in weights]


def generate(n: int, n_classes: int, seed: int, mode: str) -> list[tuple[list[float], int]]:
    if n < 1 or n_classes < 2:
        raise ValueError("need n >= 1 and n_classes >= 2")
    if mode not in _TEMPERATURE:
        raise ValueError(f"mode must be one of {sorted(_TEMPERATURE)}")
    rng = random.Random(seed)
    records = []
    for _ in range(n):
        latent = [rng.random() + 0.01 for _ in range(n_classes)]
        total = sum(latent)
        true_probs = [x / total for x in latent]
        # Sample the label from the TRUE distribution, report tempered probs.
        r, acc = rng.random(), 0.0
        label = n_classes - 1
        for k, p in enumerate(true_probs):
            acc += p
            if r < acc:
                label = k
                break
        records.append((temper(true_probs, _TEMPERATURE[mode]), label))
    return records


def evaluate(records: list[tuple[list[float], int]], eps: float = 1e-15) -> dict:
    result = bl.analyze(records, eps)
    return {"schema": SCHEMA, "n": result["n"], "n_classes": result["n_classes"],
            "eps": eps, "mean_brier": result["mean_brier"],
            "mean_log_loss": result["mean_log_loss"], "accuracy": result["accuracy"],
            "per_class_brier": result["per_class_brier"]}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Seeded synthetic multiclass Brier/log-loss evaluator")
    p.add_argument("--mode", choices=sorted(_TEMPERATURE), default="calibrated")
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--classes", type=int, default=3)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--eps", type=float, default=1e-15)
    p.add_argument("--emit-jsonl", help="also write generated rows to this path")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        records = generate(args.n, args.classes, args.seed, args.mode)
        result = evaluate(records, args.eps)
    except ValueError as exc:
        print(f"brier-synth: {exc}", file=sys.stderr)
        return 1
    result["mode"] = args.mode
    result["seed"] = args.seed
    if args.emit_jsonl:
        Path(args.emit_jsonl).write_text(
            "".join(json.dumps({"probabilities": probs, "label": label}) + "\n"
                    for probs, label in records), encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"mode: {args.mode}  seed: {args.seed}  n: {result['n']}  classes: {result['n_classes']}")
        print(f"mean_brier: {result['mean_brier']:.6f}  mean_log_loss: {result['mean_log_loss']:.6f}  accuracy: {result['accuracy']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
