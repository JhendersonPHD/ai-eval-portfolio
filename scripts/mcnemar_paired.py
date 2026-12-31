#!/usr/bin/env python3
"""Paired McNemar significance test over model outcome JSONL.

Two input shapes, auto-detected per file:
- paired: ``{"a_correct": true, "b_correct": false}`` (aliases: a/b,
  model_a_correct/model_b_correct, correct_a/correct_b; bool or 0/1).
- long: ``{"item_id": "q1", "model": "A", "correct": true}`` rows grouped
  by item_id; every item must have exactly one row for each of the two
  distinct models (names reported as ``model_a``/``model_b`` in sorted
  order). Reports both accuracies, accuracy difference, discordant counts
  (a-only ``b`` and b-only ``c``), discordant odds ratio b/c, exact
  two-sided binomial p, and chi-square p with and without continuity
  correction. ``--method exact|chi2|chi2-corrected`` picks the primary p;
  exit 2 iff primary p < ``--alpha`` (default 0.05). ``--generate N
  --seed S --mode a_better|equal|b_better`` builds deterministic paired
  rows. Schema ``continuous/mcnemar-paired/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/mcnemar-paired/v1"
_A_KEYS = ("a_correct", "a", "model_a_correct", "correct_a")
_B_KEYS = ("b_correct", "b", "model_b_correct", "correct_b")
_MODES = ("a_better", "equal", "b_better")
# (both_correct, a_only, b_only, both_wrong) probabilities per mode.
_GEN = {"a_better": (0.70, 0.15, 0.05, 0.10), "equal": (0.70, 0.10, 0.10, 0.10),
        "b_better": (0.70, 0.05, 0.15, 0.10)}


def _flag(value: object, lineno: int, field: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)) and value in (0, 1):
        return int(value)
    if isinstance(value, str) and value.lower() in ("true", "1", "yes"):
        return 1
    if isinstance(value, str) and value.lower() in ("false", "0", "no"):
        return 0
    raise ValueError(f"line {lineno}: {field} must be bool/0/1, got {value!r}")


def _first(rec: dict, keys: tuple[str, ...], lineno: int, field: str):
    for key in keys:
        if key in rec:
            return rec[key]
    raise ValueError(f"line {lineno}: missing {field} ({'/'.join(keys)})")


def load_jsonl(path: str) -> tuple[list[tuple[int, int]], tuple[str, str] | None]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        records = []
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
            records.append((lineno, rec))
        if not records:
            raise ValueError("no records")
        if any(any(k in rec for k in _A_KEYS) or any(k in rec for k in _B_KEYS)
               for _, rec in records):
            if not all(any(k in rec for k in _A_KEYS) and any(k in rec for k in _B_KEYS)
                       for _, rec in records):
                raise ValueError("mixed paired/long shapes: every row needs both a and b fields")
            return ([(_flag(_first(r, _A_KEYS, ln, "a_correct"), ln, "a_correct"),
                      _flag(_first(r, _B_KEYS, ln, "b_correct"), ln, "b_correct"))
                     for ln, r in records], None)
        by_item: dict[str, dict[str, int]] = {}
        for lineno, rec in records:
            item = rec.get("item_id", rec.get("id"))
            model = rec.get("model", rec.get("system"))
            if not isinstance(item, str) or not item or not isinstance(model, str) or not model:
                raise ValueError(f"line {lineno}: long rows need string item_id and model")
            if "correct" not in rec and "label" not in rec:
                raise ValueError(f"line {lineno}: long rows need correct/label")
            by_item.setdefault(item, {})[model] = _flag(
                rec.get("correct", rec.get("label")), lineno, "correct")
        models = sorted({m for group in by_item.values() for m in group})
        if len(models) != 2:
            raise ValueError(f"long input needs exactly 2 models, got {models}")
        pairs = []
        for item, group in sorted(by_item.items()):
            if set(group) != set(models):
                raise ValueError(f"item {item!r} missing a model: {group}")
            pairs.append((group[models[0]], group[models[1]]))
        return pairs, (models[0], models[1])
    finally:
        if handle is not sys.stdin:
            handle.close()


def generate(n: int, seed: int, mode: str) -> list[tuple[int, int]]:
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _GEN:
        raise ValueError(f"mode must be one of {_MODES}, got {mode!r}")
    rng = random.Random(seed)
    probs, outcomes = _GEN[mode], [(1, 1), (1, 0), (0, 1), (0, 0)]
    return [rng.choices(outcomes, weights=probs, k=1)[0] for _ in range(n)]


def _exact_p(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def _chi2_p(b: int, c: int, corrected: bool) -> tuple[float, float]:
    n = b + c
    if n == 0:
        return 0.0, 1.0
    stat = ((abs(b - c) - 1) ** 2 / n) if corrected else ((b - c) ** 2 / n)
    return stat, math.erfc(math.sqrt(stat / 2))


def analyze(pairs: list[tuple[int, int]], method: str = "exact", alpha: float = 0.05,
            model_names: tuple[str, str] | None = None) -> dict:
    if method not in ("exact", "chi2", "chi2-corrected"):
        raise ValueError(f"method must be exact|chi2|chi2-corrected, got {method!r}")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be in (0, 1)")
    if not pairs:
        raise ValueError("no records")
    both = sum(1 for a, b in pairs if a and b)
    a_only = sum(1 for a, b in pairs if a and not b)
    b_only = sum(1 for a, b in pairs if b and not a)
    neither = sum(1 for a, b in pairs if not a and not b)
    chi2_stat, chi2_p = _chi2_p(a_only, b_only, corrected=False)
    corr_stat, corr_p = _chi2_p(a_only, b_only, corrected=True)
    exact = _exact_p(a_only, b_only)
    primary = {"exact": exact, "chi2": chi2_p, "chi2-corrected": corr_p}[method]
    acc_a = sum(a for a, _ in pairs) / len(pairs)
    acc_b = sum(b for _, b in pairs) / len(pairs)
    return {"schema": SCHEMA, "n": len(pairs), "model_a": model_names[0] if model_names else "a",
            "model_b": model_names[1] if model_names else "b",
            "accuracy_a": acc_a, "accuracy_b": acc_b,
            "accuracy_diff_a_minus_b": acc_a - acc_b,
            "both_correct": both, "a_only": a_only, "b_only": b_only, "neither_correct": neither,
            "discordant": a_only + b_only,
            "odds_ratio_a_only_over_b_only": (a_only / b_only) if b_only else (float("inf") if a_only else 1.0),
            "p_exact": exact, "chi2_statistic": chi2_stat, "p_chi2": chi2_p,
            "chi2_corrected_statistic": corr_stat, "p_chi2_corrected": corr_p,
            "method": method, "p_value": primary, "alpha": alpha,
            "significant": primary < alpha}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Paired McNemar significance test over model outcome JSONL")
    p.add_argument("--input", default=None, help="paired or long JSONL (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N paired synthetic rows")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="a_better", choices=_MODES)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print paired rows instead of analysis")
    p.add_argument("--method", default="exact", choices=["exact", "chi2", "chi2-corrected"])
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            pairs = generate(args.generate, args.seed, args.mode)
            names = None
            if args.emit_jsonl:
                for a, b in pairs:
                    print(json.dumps({"a_correct": bool(a), "b_correct": bool(b)}))
                return 0
        elif args.input:
            pairs, names = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(pairs, args.method, args.alpha, names)
    except (OSError, ValueError) as exc:
        print(f"mcnemar-paired: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n']} acc_a={result['accuracy_a']:.4f} acc_b={result['accuracy_b']:.4f} "
              f"diff={result['accuracy_diff_a_minus_b']:+.4f} a_only={result['a_only']} "
              f"b_only={result['b_only']} p_{result['method']}={result['p_value']:.4f} "
              f"significant={result['significant']}")
    return 2 if result["significant"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
