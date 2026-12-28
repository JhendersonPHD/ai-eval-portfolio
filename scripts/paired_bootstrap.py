#!/usr/bin/env python3
"""Paired bootstrap CI comparator for two eval JSONL runs.

Each run: one record per item, ``{"id": <str|int>, "score": <number>}``
(aliases ``item_id``/``key`` for id, ``metric``/``value`` for score).
Runs are paired on id; ids present in only one run are dropped and
reported. Each resample draws n paired items with replacement (same
indices for both runs) and records ``mean_b - mean_a``. The percentile
interval uses ``random.Random(seed)`` so results are reproducible.
``--require-significant`` exits 2 iff the CI includes 0.
Stdlib only, offline, clockless. Schema ``paired-bootstrap/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/paired-bootstrap/v1"


def _pick(obj: dict, keys: tuple[str, ...], lineno: int, path: str) -> object:
    for key in keys:
        if key in obj:
            return obj[key]
    raise ValueError(f"{path} line {lineno}: missing one of {keys}")


def load_scores(path: str, id_field: str, score_field: str) -> dict[str, float]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    scores: dict[str, float] = {}
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path} line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"{path} line {lineno}: expected JSON object")
            raw_id = _pick(obj, (id_field, "id", "item_id", "key"), lineno, path)
            raw_score = _pick(obj, (score_field, "score", "metric", "value"), lineno, path)
            if isinstance(raw_id, bool) or not isinstance(raw_id, (str, int)):
                raise ValueError(f"{path} line {lineno}: id must be str or int")
            if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)) or not math.isfinite(raw_score):
                raise ValueError(f"{path} line {lineno}: score must be a finite number")
            key = str(raw_id)
            if key in scores:
                raise ValueError(f"{path} line {lineno}: duplicate id {key!r}")
            scores[key] = float(raw_score)
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not scores:
        raise ValueError(f"{path}: no records found")
    return scores


def _percentile(sorted_values: list[float], q: float) -> float:
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = q * (len(sorted_values) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_values[lo] if lo == hi else sorted_values[lo] + (pos - lo) * (sorted_values[hi] - sorted_values[lo])


def analyze(a: dict[str, float], b: dict[str, float], resamples: int = 2000,
            seed: int = 42, confidence: float = 0.95) -> dict:
    if resamples < 100:
        raise ValueError("--resamples must be >= 100")
    if not 0.5 < confidence < 1.0:
        raise ValueError("--confidence must be in (0.5, 1)")
    common = sorted(set(a) & set(b))
    if not common:
        raise ValueError("no ids shared between runs")
    pairs = [(a[k], b[k]) for k in common]
    n = len(pairs)
    mean_a = sum(x for x, _ in pairs) / n
    mean_b = sum(y for _, y in pairs) / n
    rng = random.Random(seed)
    deltas: list[float] = []
    for _ in range(resamples):
        idx = [rng.randrange(n) for _ in range(n)]
        deltas.append(sum(pairs[i][1] - pairs[i][0] for i in idx) / n)
    deltas.sort()
    alpha = 1.0 - confidence
    lo = _percentile(deltas, alpha / 2)
    hi = _percentile(deltas, 1.0 - alpha / 2)
    return {"schema": SCHEMA, "n_paired": n,
            "unpaired_a": sorted(set(a) - set(b)), "unpaired_b": sorted(set(b) - set(a)),
            "mean_a": mean_a, "mean_b": mean_b, "delta": mean_b - mean_a,
            "resamples": resamples, "seed": seed, "confidence": confidence,
            "ci_low": lo, "ci_high": hi, "significant": lo > 0 or hi < 0}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Paired bootstrap CI for two eval JSONL runs")
    p.add_argument("--input-a", required=True, help="baseline JSONL {id, score} (or -)")
    p.add_argument("--input-b", required=True, help="candidate JSONL {id, score} (or -)")
    p.add_argument("--id-field", default="id")
    p.add_argument("--score-field", default="score")
    p.add_argument("--resamples", type=int, default=2000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--confidence", type=float, default=0.95)
    p.add_argument("--require-significant", action="store_true", help="exit 2 iff CI includes 0")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        result = analyze(load_scores(args.input_a, args.id_field, args.score_field),
                         load_scores(args.input_b, args.id_field, args.score_field),
                         resamples=args.resamples, seed=args.seed, confidence=args.confidence)
    except (ValueError, OSError) as exc:
        print(f"paired_bootstrap: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n_paired']} mean_a={result['mean_a']:.4f} mean_b={result['mean_b']:.4f} "
              f"delta={result['delta']:.4f} CI[{result['confidence']}]="
              f"[{result['ci_low']:.4f}, {result['ci_high']:.4f}] significant={result['significant']}")
    if args.require_significant and not result["significant"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
