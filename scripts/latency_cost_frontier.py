#!/usr/bin/env python3
"""Latency-vs-token-cost frontier over per-run eval JSONL.

Input: {"model": ..., "latency_ms": >=0, "prompt_tokens": >=0,
"completion_tokens": >=0, "quality": 0-1|0-100} (aliases: latency,
input_tokens/output_tokens, score/accuracy/acc). Cost per run =
prompt_tokens*input_price + completion_tokens*output_price, prices
per 1M tokens from per-row input_price_per_1m/output_price_per_1m
or --input-price-per-1m/--output-price-per-1m (default 1.0/3.0).
Per model: n, mean/p95 latency (nearest-rank), mean cost, mean
quality, mean tokens. A model is dominated when another has <= mean
cost, <= p95 latency, and >= quality with at least one strict.
Frontier sorted by mean cost ascending; knee = frontier point
farthest (range-normalized cost/latency) from the chord between the
cheapest and highest-quality frontier points (needs >=3 frontier
points, else null). --max-cost/--max-p95-ms/--min-quality select the
highest-quality frontier point under constraints (tie: lowest cost);
exit 2 if a selector is given and none qualifies.
Schema: continuous/latency-cost-frontier/v1.
"""
from __future__ import annotations

import argparse, json, math, random, sys
from collections import defaultdict

SCHEMA = "continuous/latency-cost-frontier/v1"
_LAT_KEYS = ("latency_ms", "latency")
_QUAL_KEYS = ("quality", "score", "accuracy", "acc")
_IN_KEYS = ("prompt_tokens", "input_tokens", "prompt_token_count")
_OUT_KEYS = ("completion_tokens", "output_tokens", "completion_token_count")
_SYNTH = (("cheap-fast", 40.0, 200, 50, 0.55),
          ("balanced", 250.0, 1500, 300, 0.80),
          ("premium-slow", 1200.0, 8000, 2000, 0.95))


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _num(v, lineno, field, minimum=None):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"line {lineno}: {field} must be a finite number")
    if minimum is not None and v < minimum:
        raise ValueError(f"line {lineno}: {field} must be >= {minimum}")
    return float(v)


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        rows = []
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            model = _pick(obj, ("model", "model_id", "name"), lineno)
            if not isinstance(model, str) or not model.strip():
                raise ValueError(f"line {lineno}: model must be a non-empty string")
            q = _num(_pick(obj, _QUAL_KEYS, lineno), lineno, "quality")
            if q > 1.0:
                if q > 100.0:
                    raise ValueError(f"line {lineno}: quality must be 0-1 or 0-100")
                q /= 100.0
            rows.append({"model": model,
                         "latency_ms": _num(_pick(obj, _LAT_KEYS, lineno), lineno, "latency_ms", 0),
                         "prompt_tokens": _num(_pick(obj, _IN_KEYS, lineno), lineno, "prompt_tokens", 0),
                         "completion_tokens": _num(_pick(obj, _OUT_KEYS, lineno), lineno, "completion_tokens", 0),
                         "quality": q,
                         "input_price": _num(obj["input_price_per_1m"], lineno, "input_price_per_1m", 0) if "input_price_per_1m" in obj else None,
                         "output_price": _num(obj["output_price_per_1m"], lineno, "output_price_per_1m", 0) if "output_price_per_1m" in obj else None})
        if not rows:
            raise ValueError("need >=1 row")
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def _p95(vals):
    s = sorted(vals)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


def _knee(frontier):
    if len(frontier) < 3:
        return None
    costs = [r["mean_cost"] for r in frontier]; lats = [r["p95_latency_ms"] for r in frontier]
    cr = max(costs) - min(costs) or 1.0; lr = max(lats) - min(lats) or 1.0
    pts = [((r["mean_cost"] - min(costs)) / cr, (r["p95_latency_ms"] - min(lats)) / lr) for r in frontier]
    a, b = pts[0], pts[-1]  # cheapest .. highest-quality (frontier sorted by cost; last is max quality by dominance)
    vx, vy = b[0] - a[0], b[1] - a[1]
    denom = math.hypot(vx, vy) or 1.0
    best = max(range(len(pts)), key=lambda i: abs(vx * (pts[i][1] - a[1]) - vy * (pts[i][0] - a[0])) / denom)
    return frontier[best]["model"]


def analyze(rows, input_price=1.0, output_price=3.0):
    by = defaultdict(list)
    for r in rows:
        by[r["model"]].append(r)
    models = []
    for name, rs in by.items():
        costs = [r["prompt_tokens"] * (r["input_price"] if r["input_price"] is not None else input_price) / 1e6
                 + r["completion_tokens"] * (r["output_price"] if r["output_price"] is not None else output_price) / 1e6 for r in rs]
        models.append({"model": name, "n": len(rs),
                       "mean_latency_ms": sum(r["latency_ms"] for r in rs) / len(rs),
                       "p95_latency_ms": _p95([r["latency_ms"] for r in rs]),
                       "mean_cost": sum(costs) / len(costs),
                       "mean_quality": sum(r["quality"] / 100.0 if r["quality"] > 1.0 else r["quality"] for r in rs) / len(rs),
                       "mean_prompt_tokens": sum(r["prompt_tokens"] for r in rs) / len(rs),
                       "mean_completion_tokens": sum(r["completion_tokens"] for r in rs) / len(rs)})
    def dominates(x, y):
        return (x["mean_cost"] <= y["mean_cost"] and x["p95_latency_ms"] <= y["p95_latency_ms"]
                and x["mean_quality"] >= y["mean_quality"]
                and (x["mean_cost"] < y["mean_cost"] or x["p95_latency_ms"] < y["p95_latency_ms"] or x["mean_quality"] > y["mean_quality"]))
    frontier, dominated = [], []
    for m in models:
        doms = sorted(o["model"] for o in models if o is not m and dominates(o, m))
        (dominated if doms else frontier).append({**m, "dominators": doms})
    frontier.sort(key=lambda r: (r["mean_cost"], r["p95_latency_ms"], r["model"]))
    dominated.sort(key=lambda r: r["model"])
    return {"schema": SCHEMA, "n": len(rows), "n_models": len(models),
            "input_price_per_1m": input_price, "output_price_per_1m": output_price,
            "frontier": frontier, "dominated": dominated, "knee": _knee(frontier)}


def generate(num, seed):
    if num < 1:
        raise ValueError("--generate needs >=1")
    rng = random.Random(seed)
    rows = []
    for name, lat, pin, pout, qual in _SYNTH:
        for _ in range(num):
            rows.append({"model": name,
                         "latency_ms": max(0.0, rng.gauss(lat, lat * 0.15)),
                         "prompt_tokens": max(0, int(rng.gauss(pin, pin * 0.2))),
                         "completion_tokens": max(0, int(rng.gauss(pout, pout * 0.2))),
                         "quality": min(1.0, max(0.0, rng.gauss(qual, 0.03))),
                         "input_price": None, "output_price": None})
    return rows


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Latency-vs-token-cost frontier over eval JSONL")
    p.add_argument("input", nargs="?", help="JSONL path, '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--input-price-per-1m", type=float, default=1.0)
    p.add_argument("--output-price-per-1m", type=float, default=3.0)
    p.add_argument("--max-cost", type=float, default=None)
    p.add_argument("--max-p95-ms", type=float, default=None)
    p.add_argument("--min-quality", type=float, default=None)
    p.add_argument("--generate", type=int, default=None, metavar="N")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)
    try:
        rows = generate(args.generate, args.seed) if args.generate else load_jsonl(args.input or "-")
        result = analyze(rows, args.input_price_per_1m, args.output_price_per_1m)
    except (ValueError, OSError) as exc:
        print(f"latency_cost_frontier: {exc}", file=sys.stderr)
        return 1
    selected = None
    if any(v is not None for v in (args.max_cost, args.max_p95_ms, args.min_quality)):
        cand = [r for r in result["frontier"]
                if (args.max_cost is None or r["mean_cost"] <= args.max_cost)
                and (args.max_p95_ms is None or r["p95_latency_ms"] <= args.max_p95_ms)
                and (args.min_quality is None or r["mean_quality"] >= args.min_quality)]
        if cand:
            selected = max(cand, key=lambda r: (r["mean_quality"], -r["mean_cost"]))["model"]
    if args.json:
        print(json.dumps({**result, "selected": selected}, indent=2, sort_keys=True))
    else:
        for r in result["frontier"]:
            print(f"frontier {r['model']}: cost={r['mean_cost']:.6f} p95={r['p95_latency_ms']:.1f}ms quality={r['mean_quality']:.4f} n={r['n']}")
        for r in result["dominated"]:
            print(f"dominated {r['model']}: cost={r['mean_cost']:.6f} p95={r['p95_latency_ms']:.1f}ms quality={r['mean_quality']:.4f} by={','.join(r['dominators'])}")
        print(f"knee={result['knee']} selected={selected}")
    return 2 if any(v is not None for v in (args.max_cost, args.max_p95_ms, args.min_quality)) and selected is None else 0


if __name__ == "__main__":
    raise SystemExit(main())
