#!/usr/bin/env python3
"""Needle-in-haystack depth x position accuracy matrix.

Input JSONL: {context_tokens, position_frac 0-1, correct 0|1} (aliases
context_tokens/tokens/context_len; position_frac/depth_pct/position, 0-100
scaled to 0-1; correct/label). Rows are binned by --depth-bins token
thresholds (default 0,16384,32768,65536,131072,262144,1048576) and
--position-bins equal-width position deciles (default 10). Reports the
cell matrix {n, accuracy}, depth and position marginals, overall
accuracy, and the worst non-empty cell. --min-accuracy exits 2 iff
overall accuracy is below it. --generate flat|lost-in-middle|degrading
emits deterministic synthetic rows (lost-in-middle: U-shaped accuracy
vs position; degrading: accuracy falls with depth). Schema
continuous/needle-haystack/v1. Stdlib only, offline.
"""
from __future__ import annotations

import argparse, json, math, random, sys
from collections import defaultdict

SCHEMA = "continuous/needle-haystack/v1"
_MODES = ("flat", "lost-in-middle", "degrading")
_DEFAULT_DEPTH_BINS = [0, 16384, 32768, 65536, 131072, 262144, 1048576]


def _pick(obj, keys, lineno, where):
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    raise ValueError(f"line {lineno}: {where} missing one of {keys}")


def _tokens(value, lineno):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"line {lineno}: context_tokens must be a number >= 0, got {value!r}")
    return float(value)


def _position(value, lineno):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"line {lineno}: position must be a number, got {value!r}")
    frac = value / 100.0 if value > 1.0 else float(value)
    if not 0.0 <= frac <= 1.0:
        raise ValueError(f"line {lineno}: position must be in [0, 1] or [0, 100], got {value!r}")
    return frac


def _flag(value, lineno):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise ValueError(f"line {lineno}: correct must be 0, 1, true, or false, got {value!r}")


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    rows = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            rows.append({"context_tokens": _tokens(_pick(obj, ("context_tokens", "tokens", "context_len"), lineno, "context_tokens"), lineno),
                         "position_frac": _position(_pick(obj, ("position_frac", "depth_pct", "position", "depth"), lineno, "position"), lineno),
                         "correct": _flag(_pick(obj, ("correct", "label", "recalled", "found"), lineno, "correct"), lineno)})
        if not rows:
            raise ValueError("no records")
        return rows
    finally:
        if path != "-":
            handle.close()


def _depth_bin(tokens, bins):
    for i in range(len(bins) - 1):
        if bins[i] <= tokens < bins[i + 1]:
            return i
    return len(bins) - 1  # >= last threshold (or beyond top bin edge)


def _position_bin(frac, n_bins):
    return min(int(frac * n_bins), n_bins - 1)


def analyze(rows, depth_bins, position_bins):
    if not rows:
        raise ValueError("no records")
    cells = defaultdict(lambda: [0, 0])  # (depth_bin, pos_bin) -> [n, correct]
    depth_marg, pos_marg = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for r in rows:
        d, p = _depth_bin(r["context_tokens"], depth_bins), _position_bin(r["position_frac"], position_bins)
        cells[(d, p)][0] += 1; cells[(d, p)][1] += r["correct"]
        depth_marg[d][0] += 1; depth_marg[d][1] += r["correct"]
        pos_marg[p][0] += 1; pos_marg[p][1] += r["correct"]
    matrix = []
    for (d, p), (n, c) in sorted(cells.items()):
        matrix.append({"depth_bin": d, "depth_range": [depth_bins[d], depth_bins[d + 1] if d + 1 < len(depth_bins) else None],
                       "position_bin": p, "position_range": [p / position_bins, (p + 1) / position_bins],
                       "n": n, "accuracy": c / n})
    def _marg(marg, kind):
        out = []
        for k in sorted(marg):
            n, c = marg[k]
            out.append({"bin": k, "n": n, "accuracy": c / n})
        return out
    worst = min(matrix, key=lambda cell: (cell["accuracy"], -cell["n"])) if matrix else None
    return {"schema": SCHEMA, "n": len(rows), "depth_bins": depth_bins, "position_bins": position_bins,
            "overall_accuracy": sum(r["correct"] for r in rows) / len(rows),
            "matrix": matrix, "depth_marginals": _marg(depth_marg, "depth"),
            "position_marginals": _marg(pos_marg, "position"), "worst_cell": worst}


def generate(n, seed, mode):
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"unknown mode {mode!r}")
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        tokens = rng.choice([4096, 32768, 131072, 524288, 1048576])
        frac = rng.random()
        if mode == "flat":
            p = 0.9
        elif mode == "lost-in-middle":
            p = 0.9 - 0.6 * (1 - abs(2 * frac - 1))  # 0.9 at edges, 0.3 in middle
        else:  # degrading with depth
            p = max(0.1, 0.95 - 0.8 * math.log2(max(tokens, 1) / 4096) / 8)
        rows.append({"context_tokens": float(tokens), "position_frac": frac,
                     "correct": 1 if rng.random() < p else 0})
    return rows


def main(argv=None):
    p = argparse.ArgumentParser(description="Needle-in-haystack depth x position accuracy matrix")
    p.add_argument("--input", default=None, help="JSONL {context_tokens, position_frac, correct} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic rows")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="flat", choices=list(_MODES))
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--depth-bins", default=",".join(str(b) for b in _DEFAULT_DEPTH_BINS), help="comma-separated token thresholds")
    p.add_argument("--position-bins", type=int, default=10, help="equal-width position bins (default 10)")
    p.add_argument("--min-accuracy", type=float, default=None, help="exit 2 iff overall accuracy below this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        depth_bins = sorted({float(x) for x in args.depth_bins.split(",") if x.strip()})
        if len(depth_bins) < 2 or depth_bins[0] != 0:
            raise ValueError("depth-bins must start at 0 with >= 2 thresholds")
        if args.position_bins < 1:
            raise ValueError("position-bins must be >= 1")
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for r in rows:
                    print(json.dumps(r))
                return 0
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows, depth_bins, args.position_bins)
    except (OSError, ValueError) as exc:
        print(f"needle-haystack: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        w = result["worst_cell"]
        print(f"n={result['n']} overall_accuracy={result['overall_accuracy']:.4f} "
              f"worst_cell=depth_bin={w['depth_bin']} position_bin={w['position_bin']} accuracy={w['accuracy']:.4f} n={w['n']}")
    if args.min_accuracy is not None and result["overall_accuracy"] < args.min_accuracy:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
