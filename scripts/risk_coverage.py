#!/usr/bin/env python3
"""Selective-abstention risk-coverage / AURC over confidence/label JSONL.

Input: one record per prediction, ``{"confidence": 0-1, "label": 0|1}``
(aliases: conf/prob for confidence; correct/y/gold for label; bools accepted).
Rows are ranked by confidence descending (ties keep input order); answering
the top-k gives coverage ``k/n`` and risk = error rate among those k. AURC is
the exact integral of the resulting step risk function over coverage in
[0, 1], i.e. the mean of the per-k risks. ``--threshold T`` reports coverage,
risk, and abstention rate at confidence >= T. ``--max-aurc`` exits 2 iff AURC
exceeds it. ``--generate N --seed S --mode calibrated|overconfident|
underconfident`` builds deterministic synthetic rows instead of reading a
file; ``--emit-jsonl`` prints them. Schema ``continuous/risk-coverage/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/risk-coverage/v1"
_CONF_KEYS = ("confidence", "conf", "prob")
_LABEL_KEYS = ("label", "correct", "y", "gold")


def _confidence(value: object, lineno: int) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"line {lineno}: confidence must be in [0, 1], got {value!r}")
    return float(value)


def _label(value: object, lineno: int) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise ValueError(f"line {lineno}: label must be 0, 1, true, or false, got {value!r}")


def load_jsonl(path: str) -> list[tuple[float, int]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        records = []
        for lineno, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            conf = next((obj[k] for k in _CONF_KEYS if k in obj), None)
            label = next((obj[k] for k in _LABEL_KEYS if k in obj), None)
            if conf is None or label is None:
                raise ValueError(f"line {lineno}: missing confidence and/or label")
            records.append((_confidence(conf, lineno), _label(label, lineno)))
        if not records:
            raise ValueError("no records")
        return records
    finally:
        if path != "-":
            handle.close()


def generate(n: int, seed: int, mode: str) -> list[tuple[float, int]]:
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in ("calibrated", "overconfident", "underconfident"):
        raise ValueError(f"unknown mode {mode!r}")
    rng = random.Random(seed)
    records = []
    for _ in range(n):
        p = rng.random()  # latent correctness probability
        if mode == "overconfident":
            conf = min(1.0, p * 1.4)
        elif mode == "underconfident":
            conf = p * 0.6
        else:
            conf = p
        records.append((conf, 1 if rng.random() < p else 0))
    return records


def _risk_at(curve: list[dict], target: float) -> float | None:
    for point in curve:
        if point["coverage"] >= target:
            return point["risk"]
    return None


def analyze(records: list[tuple[float, int]], threshold: float | None = None) -> dict:
    if not records:
        raise ValueError("no records")
    ranked = sorted(enumerate(records), key=lambda t: (-t[1][0], t[0]))
    n = len(records)
    curve = []
    errors = 0
    for k, (_, (_, label)) in enumerate(ranked, start=1):
        errors += 1 - label
        curve.append({"coverage": k / n, "risk": errors / k, "n_answered": k, "errors": errors})
    result: dict = {"schema": SCHEMA, "n": n, "aurc": sum(p["risk"] for p in curve) / n,
                    "full_coverage_risk": curve[-1]["risk"],
                    "risk_at_coverage": {f"{int(t * 100)}": _risk_at(curve, t)
                                         for t in (0.5, 0.8, 0.9, 1.0)},
                    "risk_coverage_curve": curve}
    if threshold is not None:
        answered = [label for conf, label in records if conf >= threshold]
        result["threshold"] = {"threshold": threshold, "coverage": len(answered) / n,
                               "abstention_rate": 1 - len(answered) / n,
                               "risk": (sum(1 - l for l in answered) / len(answered)) if answered else 0.0,
                               "n_answered": len(answered)}
    return result


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Selective abstention: risk-coverage curve and AURC")
    p.add_argument("--input", default=None, help="JSONL {confidence, label} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic rows")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="calibrated", choices=["calibrated", "overconfident", "underconfident"])
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--threshold", type=float, default=None, help="report coverage/risk at confidence >= this")
    p.add_argument("--max-aurc", type=float, default=None, help="exit 2 iff AURC above this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            records = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for conf, label in records:
                    print(json.dumps({"confidence": conf, "label": label}))
                return 0
        elif args.input:
            records = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        if args.threshold is not None and not 0.0 <= args.threshold <= 1.0:
            raise ValueError("threshold must be in [0, 1]")
        result = analyze(records, args.threshold)
    except (OSError, ValueError) as exc:
        print(f"risk-coverage: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        extra = ""
        if "threshold" in result:
            t = result["threshold"]
            extra = f" threshold={t['threshold']} coverage={t['coverage']:.4f} risk={t['risk']:.4f} abstention_rate={t['abstention_rate']:.4f}"
        print(f"n={result['n']} aurc={result['aurc']:.4f} full_coverage_risk={result['full_coverage_risk']:.4f}{extra}")
    if args.max_aurc is not None and result["aurc"] > args.max_aurc:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
