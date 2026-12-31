#!/usr/bin/env python3
"""Weighted Cohen's kappa over paired annotator label JSONL.

Input: one record per item, ``{"a": <label>, "b": <label>}`` (aliases
``rater_a``/``rater_b``, ``first``/``second``, ``gold``/``pred``).
Labels are strings or numbers; numeric labels sort numerically.
``--label-order a,b,c`` fixes the ordinal order used by linear/quadratic
weights (default: sorted union of observed labels). Weights over
positions i,j in K classes: unweighted = delta(i,j),
linear = 1 - |i-j|/(K-1), quadratic = 1 - ((i-j)/(K-1))**2.
kappa = (po_w - pe_w) / (1 - pe_w) with pe_w from the two marginals;
pe_w == 1 (single label on both sides) yields kappa 1.0.
``--bootstrap N`` adds a seeded percentile CI. ``--min-kappa`` exits 2
iff kappa < floor. Deterministic --generate agree|random|disagree.
Stdlib only, offline. Schema ``continuous/weighted-kappa/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import Counter

SCHEMA = "continuous/weighted-kappa/v1"
_A_KEYS = ("a", "rater_a", "first", "gold", "annotator_a", "rater1")
_B_KEYS = ("b", "rater_b", "second", "pred", "annotator_b", "rater2")
_WEIGHTS = ("unweighted", "linear", "quadratic")
_MODES = ("agree", "random", "disagree")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _label(value, lineno):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError(f"line {lineno}: label must be a string or number, got {value!r}")
    if isinstance(value, str) and not value.strip():
        raise ValueError(f"line {lineno}: blank label")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"line {lineno}: non-finite label {value!r}")
    return value


def _sort_key(v):
    return (0, v, "") if isinstance(v, (int, float)) and not isinstance(v, bool) else (1, 0, str(v))


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    rows = []
    try:
        for lineno, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"line {lineno}: invalid JSON: {e}") from e
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            rows.append((_label(_pick(obj, _A_KEYS, lineno), lineno),
                         _label(_pick(obj, _B_KEYS, lineno), lineno)))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not rows:
        raise ValueError("no rows")
    return rows


def _weight(i, j, k, kind):
    if kind == "unweighted":
        return 1.0 if i == j else 0.0
    if k < 2:
        return 1.0
    d = abs(i - j) / (k - 1)
    return 1.0 - d if kind == "linear" else 1.0 - d * d


def _kappa_from_counts(counts, labels, kind):
    n = sum(counts.values())
    k = len(labels)
    idx = {c: i for i, c in enumerate(labels)}
    po_w = sum(w * c for (a, b), c in counts.items() for w in [_weight(idx[a], idx[b], k, kind)]) / n
    row = Counter(); col = Counter()
    for (a, b), c in counts.items():
        row[a] += c; col[b] += c
    pe_w = sum(_weight(i, j, k, kind) * (row.get(labels[i], 0) / n) * (col.get(labels[j], 0) / n)
               for i in range(k) for j in range(k))
    po = sum(c for (a, b), c in counts.items() if a == b) / n
    kappa = 1.0 if pe_w == 1.0 else (po_w - pe_w) / (1.0 - pe_w)
    return kappa, po_w, pe_w, po, row, col


def analyze(rows, weights="quadratic", label_order=None, bootstrap=0, seed=42, confidence=0.95):
    if weights not in _WEIGHTS:
        raise ValueError(f"weights must be one of {_WEIGHTS}")
    if not (0.0 < confidence < 1.0):
        raise ValueError("confidence must be in (0, 1)")
    if bootstrap < 0:
        raise ValueError("bootstrap must be >= 0")
    if label_order is not None:
        if len(label_order) < 2 or len(set(label_order)) != len(label_order):
            raise ValueError("label-order needs >= 2 distinct labels")
        missing = [v for v in {a for a, _ in rows} | {b for _, b in rows} if v not in label_order]
        if missing:
            raise ValueError(f"labels not in --label-order: {missing}")
        labels = list(label_order)
    else:
        labels = sorted({a for a, _ in rows} | {b for _, b in rows}, key=_sort_key)
    if len(labels) < 2:
        raise ValueError("need at least 2 distinct labels")
    counts = Counter(rows)
    kappa, po_w, pe_w, po, row, col = _kappa_from_counts(counts, labels, weights)
    boot = None
    if bootstrap:
        rng = random.Random(seed)
        vals = []
        for _ in range(bootstrap):
            sample = [rows[rng.randrange(len(rows))] for _ in range(len(rows))]
            vals.append(_kappa_from_counts(Counter(sample), labels, weights)[0])
        vals.sort()
        lo = vals[max(0, math.ceil((1 - confidence) / 2 * bootstrap) - 1)]
        hi = vals[min(bootstrap - 1, math.ceil((1 + confidence) / 2 * bootstrap) - 1)]
        boot = {"resamples": bootstrap, "seed": seed, "confidence": confidence,
                "ci": [lo, hi], "mean": sum(vals) / len(vals)}
    confusion = {str(a): {str(b): counts.get((a, b), 0) for b in labels} for a in labels}
    return {"schema": SCHEMA, "n": len(rows), "labels": labels, "weights": weights,
            "kappa": kappa, "po_weighted": po_w, "pe_weighted": pe_w, "po_unweighted": po,
            "confusion": confusion,
            "marginals_a": {str(c): row.get(c, 0) for c in labels},
            "marginals_b": {str(c): col.get(c, 0) for c in labels},
            "bootstrap": boot}


def generate(n, seed, mode, num_classes=3):
    if n < 1 or num_classes < 2:
        raise ValueError("n >= 1 and num_classes >= 2 required")
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        a = rng.randrange(num_classes)
        if mode == "agree":
            b = a if rng.random() < 0.85 else min(num_classes - 1, max(0, a + rng.choice((-1, 1))))
        elif mode == "disagree":
            b = (a + 1) % num_classes if rng.random() < 0.85 else a
        else:
            b = rng.randrange(num_classes)
        rows.append((a, b))
    return rows


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Weighted Cohen's kappa over paired label JSONL")
    p.add_argument("--input", default="-")
    p.add_argument("--generate", type=int, metavar="N")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="agree")
    p.add_argument("--num-classes", type=int, default=3)
    p.add_argument("--weights", choices=_WEIGHTS, default="quadratic")
    p.add_argument("--label-order", default=None, help="comma-separated ordinal label order")
    p.add_argument("--bootstrap", type=int, default=0)
    p.add_argument("--confidence", type=float, default=0.95)
    p.add_argument("--min-kappa", type=float, default=None)
    p.add_argument("--emit-jsonl", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        order = None
        if args.label_order:
            order = []
            for tok in args.label_order.split(","):
                tok = tok.strip()
                if not tok:
                    continue
                try:
                    order.append(int(tok))
                except ValueError:
                    try:
                        order.append(float(tok))
                    except ValueError:
                        order.append(tok)
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode, args.num_classes)
            if args.emit_jsonl:
                for a, b in rows:
                    print(json.dumps({"a": a, "b": b}))
                return 0
        else:
            rows = load_jsonl(args.input)
        result = analyze(rows, weights=args.weights, label_order=order,
                         bootstrap=args.bootstrap, seed=args.seed, confidence=args.confidence)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"kappa={result['kappa']:.4f} weights={result['weights']} po_w={result['po_weighted']:.4f} "
              f"pe_w={result['pe_weighted']:.4f} po={result['po_unweighted']:.4f} n={result['n']}")
        if result["bootstrap"]:
            print(f"bootstrap_ci=[{result['bootstrap']['ci'][0]:.4f}, {result['bootstrap']['ci'][1]:.4f}] "
                  f"resamples={result['bootstrap']['resamples']}")
    if args.min_kappa is not None and result["kappa"] < args.min_kappa:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
