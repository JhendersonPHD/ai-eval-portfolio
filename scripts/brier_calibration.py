#!/usr/bin/env python3
"""Multiclass Brier score + top-label reliability-bin calibration.

Input: one record per prediction, binary scalar ``{"label": 0|1,
"prob": P(y=1)}`` or vector ``{"label": <int index or class key>,
"probs": [...]}`` / mapping ``{"label": "cat", "probs": {"cat": 0.7}}``
(label aliases label|gold|true|y|target|correct|ok|passed; prob
aliases prob|probability|p; probs aliases probs|probabilities|
pred_probs|predictions). Brier = mean over rows of sum_k (p_k - y_k)^2
with y the one-hot gold vector. Per-class Brier is the mean of
(p_k - y_k)^2 over all rows. Reliability bins bin by max-probability
(confidence) vs empirical top-label accuracy; ECE = sum_b (n_b/N) *
|mean_conf_b - accuracy_b|, MCE = max gap. Bins are equal-width over
[0, 1] or equal-frequency over confidences (--binning). --max-brier /
--max-ece exit 2 iff exceeded. Deterministic --generate
good|random|bad multiclass mode (--num-classes, default 3).
Stdlib only, offline. Schema ``continuous/brier-calibration/v1``.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import random
import sys

SCHEMA = "continuous/brier-calibration/v1"
_LABEL_KEYS = ("label", "gold", "true", "y", "target", "correct", "ok", "passed")
_SCALAR_KEYS = ("prob", "probability", "p")
_VECTOR_KEYS = ("probs", "probabilities", "pred_probs", "predictions")
_MODES = ("good", "random", "bad")


def _first(obj, keys, lineno, what):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing {what} (one of {keys})")


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _normalize(obj, lineno, canonical_classes):
    if not isinstance(obj, dict):
        raise ValueError(f"line {lineno}: expected JSON object")
    label = _first(obj, _LABEL_KEYS, lineno, "label")
    if isinstance(label, bool):
        label = int(label)
    if any(k in obj for k in _VECTOR_KEYS):
        raw = _first(obj, _VECTOR_KEYS, lineno, "probs")
        if isinstance(raw, dict):
            classes = list(raw.keys()) if canonical_classes is None else canonical_classes
            if set(raw) != set(classes):
                raise ValueError(f"line {lineno}: prob classes {sorted(map(str, raw))} != {sorted(map(str, classes))}")
            if label not in classes:
                raise ValueError(f"line {lineno}: label {label!r} not in classes {classes}")
            if not all(_is_number(raw[c]) for c in classes):
                raise ValueError(f"line {lineno}: probs must be finite numbers")
            return label, [float(raw[c]) for c in classes], classes
        if not isinstance(raw, list) or len(raw) < 2 or not isinstance(label, int) or isinstance(label, bool):
            raise ValueError(f"line {lineno}: list probs require int label and >=2 numbers")
        if not (0 <= label < len(raw)) or not all(_is_number(v) for v in raw):
            raise ValueError(f"line {lineno}: bad label/probs {label!r} {raw!r}")
        return label, [float(v) for v in raw], None
    raw = _first(obj, _SCALAR_KEYS, lineno, "prob")
    if not _is_number(raw) or label not in (0, 1):
        raise ValueError(f"line {lineno}: binary label 0/1 and finite prob required, got {label!r} {raw!r}")
    return label, [1.0 - float(raw), float(raw)], None


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    rows, classes = [], None
    try:
        for lineno, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"line {lineno}: invalid JSON: {e}") from e
            label, vec, cls = _normalize(obj, lineno, classes)
            if cls is not None:
                classes = cls
            elif classes is not None:
                raise ValueError(f"line {lineno}: mixed mapping and list probs")
            if rows and len(vec) != len(rows[0][1]):
                raise ValueError(f"line {lineno}: {len(vec)} probs != {len(rows[0][1])} from earlier rows")
            rows.append((label, vec))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not rows:
        raise ValueError("no rows")
    return rows, classes if classes is not None else list(range(len(rows[0][1])))


def generate(n, seed, mode, num_classes=3):
    if n < 1 or num_classes < 2:
        raise ValueError("n >= 1 and num_classes >= 2 required")
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        label = rng.randrange(num_classes)
        if mode == "good":
            true_p = rng.uniform(0.7, 0.95)
        elif mode == "bad":
            true_p = rng.uniform(0.02, 0.1)
        else:
            w = [rng.expovariate(1.0) for _ in range(num_classes)]
            t = sum(w)
            rows.append((label, [x / t for x in w]))
            continue
        vec = [(1.0 - true_p) / (num_classes - 1)] * num_classes
        vec[label] = true_p
        rows.append((label, vec))
    return rows, list(range(num_classes))


def _bin_edges(confidences, bins, binning):
    if binning == "equal-width":
        return [i / bins for i in range(bins + 1)]
    # equal-frequency: quantile edges over sorted confidences, unique only
    s = sorted(confidences)
    edges = sorted({s[min(len(s) - 1, math.ceil(q * len(s)) - 1)] for q in (i / bins for i in range(1, bins))})
    return [0.0] + edges + [1.0] if edges else [0.0, 1.0]


def analyze(rows, classes, bins=10, binning="equal-width"):
    if bins < 2:
        raise ValueError("bins must be >= 2")
    if binning not in ("equal-width", "equal-frequency"):
        raise ValueError("binning must be equal-width or equal-frequency")
    if not rows or len(classes) < 2:
        raise ValueError("need rows and at least 2 classes")
    total_brier, correct = 0.0, 0
    per_class = [0.0] * len(classes)
    scored = []
    for label, vec in rows:
        if len(vec) != len(classes) or label not in classes:
            raise ValueError(f"bad row {label!r} with {len(vec)} probs for {len(classes)} classes")
        if any(not _is_number(v) or v < 0.0 or v > 1.0 for v in vec) or abs(sum(vec) - 1.0) > 1e-6:
            raise ValueError(f"probs must be finite, in [0, 1], sum to 1, got {vec!r}")
        idx = classes.index(label)
        loss = sum((v - (1.0 if k == idx else 0.0)) ** 2 for k, v in enumerate(vec))
        total_brier += loss
        for k, v in enumerate(vec):
            per_class[k] += (v - (1.0 if k == idx else 0.0)) ** 2
        pred = max(range(len(vec)), key=lambda i: vec[i])
        is_correct = pred == idx
        correct += is_correct
        scored.append((max(vec), is_correct))
    edges = _bin_edges([c for c, _ in scored], bins, binning)
    detail, ece, mce = [], 0.0, 0.0
    for i in range(len(edges) - 1):
        members = [(c, ok) for c, ok in scored
                   if (edges[i] <= c < edges[i + 1]) or (i == len(edges) - 2 and c == edges[i + 1])]
        if not members:
            detail.append({"bin": i, "lo": edges[i], "hi": edges[i + 1], "n": 0,
                           "mean_confidence": None, "accuracy": None, "gap": None, "contribution": 0.0})
            continue
        mean_conf = sum(c for c, _ in members) / len(members)
        acc = sum(1 for _, ok in members if ok) / len(members)
        gap = abs(mean_conf - acc)
        contrib = len(members) / len(scored) * gap
        ece += contrib
        mce = max(mce, gap)
        detail.append({"bin": i, "lo": edges[i], "hi": edges[i + 1], "n": len(members),
                       "mean_confidence": mean_conf, "accuracy": acc, "gap": gap, "contribution": contrib})
    return {"schema": SCHEMA, "n": len(rows), "num_classes": len(classes), "classes": list(classes),
            "brier": total_brier / len(rows), "accuracy": correct / len(rows),
            "per_class_brier": {str(c): per_class[k] / len(rows) for k, c in enumerate(classes)},
            "ece": ece, "mce": mce, "binning": binning, "bins_requested": bins,
            "bins": len(detail), "bin_detail": detail}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Multiclass Brier + reliability-bin calibration")
    p.add_argument("--input", default="-")
    p.add_argument("--generate", type=int, metavar="N")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="good")
    p.add_argument("--num-classes", type=int, default=3)
    p.add_argument("--bins", type=int, default=10)
    p.add_argument("--binning", choices=("equal-width", "equal-frequency"), default="equal-width")
    p.add_argument("--max-brier", type=float, default=None)
    p.add_argument("--max-ece", type=float, default=None)
    p.add_argument("--emit-jsonl", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows, classes = generate(args.generate, args.seed, args.mode, args.num_classes)
            if args.emit_jsonl:
                for label, vec in rows:
                    print(json.dumps({"label": label, "probs": vec}))
                return 0
        else:
            rows, classes = load_jsonl(args.input)
        result = analyze(rows, classes, bins=args.bins, binning=args.binning)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"brier={result['brier']:.4f} ece={result['ece']:.4f} mce={result['mce']:.4f} "
              f"accuracy={result['accuracy']:.4f} n={result['n']} classes={result['num_classes']} binning={result['binning']}")
    if (args.max_brier is not None and result["brier"] > args.max_brier) or \
       (args.max_ece is not None and result["ece"] > args.max_ece):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
