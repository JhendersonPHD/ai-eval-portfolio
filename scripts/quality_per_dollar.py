#!/usr/bin/env python3
"""Quality-per-dollar / quality-per-second ranker over model JSONL.

Input: one record per model measurement, ``{"model": "m1", "quality": 0.9,
"cost": 0.002, "latency_s": 0.4}`` where quality is in [0, 1], cost is USD
per query, latency_s is seconds per query (aliases: system/name for model;
accuracy/score for quality; cost_per_query/cost_usd for cost;
latency/seconds for latency). Duplicate model rows are averaged. Metrics:
quality_per_dollar = quality / cost, quality_per_second = quality /
latency_s. Ranking defaults to quality_per_dollar (``--rank-by
qpd|qps|quality``). ``--min-qpd`` exits 2 iff the leader's quality_per_dollar
is below it. ``--generate N --seed S`` builds deterministic synthetic rows
for cheap-fast, balanced, premium-slow models (N rows each, jittered).
Schema ``continuous/quality-per-dollar/v1``.
"""
from __future__ import annotations

import argparse
import json
import random
import sys

SCHEMA = "continuous/quality-per-dollar/v1"
_MODEL_KEYS = ("model", "system", "name")
_QUALITY_KEYS = ("quality", "accuracy", "score")
_COST_KEYS = ("cost", "cost_per_query", "cost_usd")
_LATENCY_KEYS = ("latency_s", "latency", "seconds")
_GENERATED = (("cheap-fast", 0.60, 0.0002, 0.05),
              ("balanced", 0.80, 0.002, 0.40),
              ("premium-slow", 0.95, 0.020, 3.0))


def _num(rec: dict, keys: tuple[str, ...], lineno: int, field: str) -> float:
    key = next((k for k in keys if k in rec), None)
    if key is None:
        raise ValueError(f"line {lineno}: missing {field} ({'/'.join(keys)})")
    value = rec[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"line {lineno}: {field} must be a number, got {value!r}")
    return float(value)


def load_jsonl(path: str) -> list[dict]:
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
            quality = _num(rec, _QUALITY_KEYS, lineno, "quality")
            cost = _num(rec, _COST_KEYS, lineno, "cost")
            latency = _num(rec, _LATENCY_KEYS, lineno, "latency_s")
            if not 0.0 <= quality <= 1.0:
                raise ValueError(f"line {lineno}: quality must be in [0, 1], got {quality}")
            if cost <= 0:
                raise ValueError(f"line {lineno}: cost must be > 0, got {cost}")
            if latency <= 0:
                raise ValueError(f"line {lineno}: latency_s must be > 0, got {latency}")
            rows.append({"model": model, "quality": quality, "cost": cost, "latency_s": latency})
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def generate(n: int, seed: int) -> list[dict]:
    if n < 1:
        raise ValueError("n must be >= 1")
    rng = random.Random(seed)
    rows = []
    for model, quality, cost, latency in _GENERATED:
        for _ in range(n):
            rows.append({
                "model": model,
                "quality": min(1.0, max(0.0, quality + rng.uniform(-0.05, 0.05))),
                "cost": cost * rng.uniform(0.9, 1.1),
                "latency_s": latency * rng.uniform(0.9, 1.1),
            })
    return rows


def analyze(rows: list[dict], rank_by: str = "qpd") -> dict:
    if rank_by not in ("qpd", "qps", "quality"):
        raise ValueError(f"rank_by must be qpd|qps|quality, got {rank_by!r}")
    if not rows:
        raise ValueError("no records")
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row["model"], []).append(row)
    ranked = []
    for model, group in grouped.items():
        quality = sum(r["quality"] for r in group) / len(group)
        cost = sum(r["cost"] for r in group) / len(group)
        latency = sum(r["latency_s"] for r in group) / len(group)
        ranked.append({
            "model": model, "n": len(group), "quality": quality,
            "cost_per_query": cost, "latency_s": latency,
            "quality_per_dollar": quality / cost,
            "quality_per_second": quality / latency,
        })
    key = {"qpd": "quality_per_dollar", "qps": "quality_per_second",
           "quality": "quality"}[rank_by]
    ranked.sort(key=lambda r: (-r[key], -r["quality"], r["model"]))
    for rank, entry in enumerate(ranked, 1):
        entry["rank"] = rank
    return {"schema": SCHEMA, "rank_by": rank_by, "n_records": len(rows),
            "n_models": len(ranked), "ranked": ranked}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Quality-per-dollar / quality-per-second ranker over model JSONL")
    p.add_argument("--input", default=None, help="JSONL {model, quality, cost, latency_s} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic rows per model")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--rank-by", default="qpd", choices=["qpd", "qps", "quality"])
    p.add_argument("--min-qpd", type=float, default=None, help="exit 2 iff leader's quality_per_dollar below this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed)
            if args.emit_jsonl:
                for row in rows:
                    print(json.dumps(row))
                return 0
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows, args.rank_by)
    except (OSError, ValueError) as exc:
        print(f"quality-per-dollar: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for r in result["ranked"]:
            print(f"#{r['rank']} {r['model']}: quality={r['quality']:.4f} "
                  f"qpd={r['quality_per_dollar']:.4f} qps={r['quality_per_second']:.4f} "
                  f"cost={r['cost_per_query']:.6f} latency_s={r['latency_s']:.4f} n={r['n']}")
    if args.min_qpd is not None and result["ranked"][0]["quality_per_dollar"] < args.min_qpd:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
