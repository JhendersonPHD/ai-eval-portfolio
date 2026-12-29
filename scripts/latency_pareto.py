#!/usr/bin/env python3
"""p95-latency vs quality Pareto frontier over per-run bench JSONL.

Input: one record per run, ``{"model": "name", "latency_ms": 42,
"quality": 0.9}`` (latency aliases: latency/latency_ms_ms; quality
aliases: score/accuracy/acc, 0-100 normalized to 0-1). Latency must
be a finite number >= 0. Per model: n, mean/p50/p95 latency
(nearest-rank percentile: sorted index ``ceil(p/100 * n) - 1``) and
mean quality. A model is dominated when another has <= p95 latency
and >= quality with at least one strict. Frontier is sorted by p95
ascending; dominated rows list their dominators. The knee point is
the frontier point farthest (range-normalized) from the chord between
the lowest-p95 and highest-quality frontier points (needs >= 3
frontier points, else null). ``--max-p95-ms``/``--min-quality``
select the highest-quality frontier point under the constraints
(tie: lowest p95); exit 2 if a selector is given and none qualifies.
``--generate N --seed S`` emits N runs per synthetic model
(fast/mid/slow: latency means 50/200/800 ms, quality 0.6/0.8/0.95).
Schema ``continuous/latency-pareto/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import defaultdict

SCHEMA = "continuous/latency-pareto/v1"
_LAT_KEYS = ("latency_ms", "latency", "latency_ms_ms")
_QUAL_KEYS = ("quality", "score", "accuracy", "acc")
_SYNTH = (("fast", 50.0, 0.6), ("mid", 200.0, 0.8), ("slow", 800.0, 0.95))


def _num(value: object, lineno: int, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) if isinstance(value, (int, float)) else True:
        raise ValueError(f"line {lineno}: {field} must be a finite number, got {value!r}")
    return float(value)


def _quality(value: object, lineno: int) -> float:
    q = _num(value, lineno, "quality")
    q = q / 100.0 if q > 1.0 else q
    if not 0.0 <= q <= 1.0:
        raise ValueError(f"line {lineno}: quality out of range, got {value!r}")
    return q


def load_jsonl(path: str) -> list[tuple[str, float, float]]:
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
            model = rec.get("model")
            if not isinstance(model, str) or not model.strip():
                raise ValueError(f"line {lineno}: missing model")
            lat = next((rec[k] for k in _LAT_KEYS if k in rec), None)
            qual = next((rec[k] for k in _QUAL_KEYS if k in rec), None)
            if lat is None or qual is None:
                raise ValueError(f"line {lineno}: missing latency_ms/quality")
            lat = _num(lat, lineno, "latency_ms")
            if lat < 0:
                raise ValueError(f"line {lineno}: latency_ms must be >= 0, got {lat!r}")
            rows.append((model.strip(), lat, _quality(qual, lineno)))
        if not rows:
            raise ValueError("no records")
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def percentile_nearest_rank(values: list[float], p: float) -> float:
    if not values:
        raise ValueError("no values")
    ordered = sorted(values)
    idx = max(0, math.ceil(p / 100.0 * len(ordered)) - 1)
    return ordered[idx]


def generate(n_per_model: int, seed: int) -> list[tuple[str, float, float]]:
    if n_per_model < 1:
        raise ValueError("n must be >= 1")
    rng = random.Random(seed)
    rows = []
    for name, lat_mean, quality in _SYNTH:
        for _ in range(n_per_model):
            latency = max(0.0, rng.gauss(lat_mean, lat_mean * 0.2))
            q = min(1.0, max(0.0, rng.gauss(quality, 0.03)))
            rows.append((name, latency, q))
    return rows


def analyze(rows: list[tuple[str, float, float]]) -> dict:
    if not rows:
        raise ValueError("no records")
    by_model: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for model, lat, qual in rows:
        by_model[model].append((lat, qual))
    models = []
    for name in sorted(by_model):
        runs = by_model[name]
        lats = [lat for lat, _ in runs]
        models.append({"model": name, "n": len(runs),
                       "mean_latency_ms": sum(lats) / len(lats),
                       "p50_latency_ms": percentile_nearest_rank(lats, 50),
                       "p95_latency_ms": percentile_nearest_rank(lats, 95),
                       "mean_quality": sum(q for _, q in runs) / len(runs)})
    for m in models:
        m["dominators"] = [o["model"] for o in models if o is not m
                           and o["p95_latency_ms"] <= m["p95_latency_ms"]
                           and o["mean_quality"] >= m["mean_quality"]
                           and (o["p95_latency_ms"] < m["p95_latency_ms"] or o["mean_quality"] > m["mean_quality"])]
        m["on_frontier"] = not m["dominators"]
    frontier = sorted((m for m in models if m["on_frontier"]),
                      key=lambda m: (m["p95_latency_ms"], -m["mean_quality"]))
    knee = None
    if len(frontier) >= 3:
        lat_range = frontier[-1]["p95_latency_ms"] - frontier[0]["p95_latency_ms"]
        qual_range = max(m["mean_quality"] for m in frontier) - min(m["mean_quality"] for m in frontier)
        if lat_range > 0 and qual_range > 0:
            ax, ay = 0.0, (frontier[0]["mean_quality"] - min(m["mean_quality"] for m in frontier)) / qual_range
            bx, by = 1.0, (frontier[-1]["mean_quality"] - min(m["mean_quality"] for m in frontier)) / qual_range
            def _dist(m):
                x = (m["p95_latency_ms"] - frontier[0]["p95_latency_ms"]) / lat_range
                y = (m["mean_quality"] - min(o["mean_quality"] for o in frontier)) / qual_range
                return abs((by - ay) * x - (bx - ax) * y + bx * ay - by * ax) / math.hypot(by - ay, bx - ax)
            knee = max(frontier[1:-1], key=_dist)["model"]
    return {"schema": SCHEMA, "n": len(rows), "models": models,
            "frontier": [m["model"] for m in frontier], "knee": knee}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="p95-latency vs quality Pareto frontier over bench JSONL")
    p.add_argument("--input", default=None, help="JSONL {model, latency_ms, quality} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N runs per synthetic model (fast/mid/slow)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print runs instead of analysis")
    p.add_argument("--max-p95-ms", type=float, default=None, help="select frontier point with p95 <= this")
    p.add_argument("--min-quality", type=float, default=None, help="select frontier point with quality >= this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed)
            if args.emit_jsonl:
                for model, lat, qual in rows:
                    print(json.dumps({"model": model, "latency_ms": lat, "quality": qual}))
                return 0
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows)
    except (OSError, ValueError) as exc:
        print(f"latency-pareto: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for m in result["models"]:
            print(f"  {m['model']} n={m['n']} p95={m['p95_latency_ms']:.1f}ms "
                  f"mean_quality={m['mean_quality']:.4f} frontier={m['on_frontier']} dominators={m['dominators']}")
        print(f"frontier={result['frontier']} knee={result['knee']}")
    if args.max_p95_ms is not None or args.min_quality is not None:
        by_name = {m["model"]: m for m in result["models"]}
        candidates = [by_name[name] for name in result["frontier"]
                      if (args.max_p95_ms is None or by_name[name]["p95_latency_ms"] <= args.max_p95_ms)
                      and (args.min_quality is None or by_name[name]["mean_quality"] >= args.min_quality)]
        if not candidates:
            return 2
        if not args.json:
            best = max(candidates, key=lambda m: (m["mean_quality"], -m["p95_latency_ms"]))
            print(f"selected={best['model']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
