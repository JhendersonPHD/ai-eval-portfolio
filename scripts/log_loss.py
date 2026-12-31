#!/usr/bin/env python3
"""Binary and multiclass log-loss scorer over probability JSONL.

Input rows (one JSON object per line), label aliases: label|gold|true|y|target.
Binary scalar: {"label": 0|1|bool, "prob": P(label=1)} (aliases prob|probability|p).
Vector: {"label": <int index or class key>, "probs": [...]} (aliases
probs|probabilities|pred_probs|predictions) or a mapping
{"label": "cat", "probs": {"cat": 0.7, "dog": 0.3}}.
Probabilities are clipped to [eps, 1-eps]; vector rows must sum to 1
(within 1e-6) unless --renormalize. Log-loss is the natural-log mean
of -ln(p_true). Accuracy is argmax agreement. Per-class log-loss is
the mean over rows whose gold label is that class.
Deterministic --generate good|random|bad synthetic multiclass mode.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/log-loss/v1"
_LABEL_KEYS = ("label", "gold", "true", "y", "target", "correct", "ok", "passed")
_SCALAR_KEYS = ("prob", "probability", "p")
_VECTOR_KEYS = ("probs", "probabilities", "pred_probs", "predictions")
_MODES = ("good", "random", "bad")
_SUM_TOL = 1e-6


def _first(obj: dict, keys, lineno: int, what: str):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing {what} (one of {keys})")


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _normalize(obj, lineno: int, canonical_classes):
    """Return (label_key, prob_vector, classes). classes None for list/int rows."""
    if not isinstance(obj, dict):
        raise ValueError(f"line {lineno}: expected JSON object")
    label = _first(obj, _LABEL_KEYS, lineno, "label")
    if isinstance(label, bool):
        label = int(label)
    if any(k in obj for k in _VECTOR_KEYS):
        raw = _first(obj, _VECTOR_KEYS, lineno, "probs")
        if isinstance(raw, dict):
            if canonical_classes is None:
                classes = list(raw.keys())
            else:
                if set(raw) != set(canonical_classes):
                    raise ValueError(f"line {lineno}: prob classes {sorted(map(str, raw))} != {sorted(map(str, canonical_classes))}")
                classes = canonical_classes
            if label not in classes:
                raise ValueError(f"line {lineno}: label {label!r} not in classes {classes}")
            vec = []
            for c in classes:
                v = raw[c]
                if not _is_number(v):
                    raise ValueError(f"line {lineno}: prob for {c!r} must be a finite number, got {v!r}")
                vec.append(float(v))
            return label, vec, classes
        if not isinstance(raw, list) or len(raw) < 2:
            raise ValueError(f"line {lineno}: probs must be a list of >=2 numbers or a mapping")
        if not isinstance(label, int) or isinstance(label, bool):
            raise ValueError(f"line {lineno}: list probs require int label, got {label!r}")
        if not (0 <= label < len(raw)):
            raise ValueError(f"line {lineno}: label {label} out of range for {len(raw)} probs")
        if not all(_is_number(v) for v in raw):
            raise ValueError(f"line {lineno}: probs must be finite numbers, got {raw!r}")
        return label, [float(v) for v in raw], None
    # Binary scalar: P(label == 1)
    raw = _first(obj, _SCALAR_KEYS, lineno, "prob")
    if not _is_number(raw):
        raise ValueError(f"line {lineno}: prob must be a finite number, got {raw!r}")
    if label not in (0, 1):
        raise ValueError(f"line {lineno}: binary label must be 0/1, got {label!r}")
    return label, [1.0 - float(raw), float(raw)], None


def load_jsonl(path: str):
    """Return (rows, classes); rows are (label_key, prob_vector)."""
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
    if classes is None:
        classes = list(range(len(rows[0][1])))
    return rows, classes


def generate(n: int, seed: int, mode: str, num_classes: int = 3):
    if n < 1:
        raise ValueError("n must be >= 1")
    if num_classes < 2:
        raise ValueError("num_classes must be >= 2")
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        label = rng.randrange(num_classes)
        if mode == "good":
            true_p = rng.uniform(0.7, 0.95)
        elif mode == "bad":
            true_p = rng.uniform(0.02, 0.1)
        else:  # random: uniform Dirichlet(1)
            weights = [rng.expovariate(1.0) for _ in range(num_classes)]
            total = sum(weights)
            vec = [w / total for w in weights]
            rows.append((label, vec))
            continue
        rest = (1.0 - true_p) / (num_classes - 1)
        vec = [rest] * num_classes
        vec[label] = true_p
        rows.append((label, vec))
    return rows, list(range(num_classes))


def analyze(rows, classes, eps: float = 1e-15, renormalize: bool = False) -> dict:
    if not rows:
        raise ValueError("no rows")
    if not (0.0 < eps < 0.5):
        raise ValueError("eps must be in (0, 0.5)")
    if len(classes) < 2:
        raise ValueError("need at least 2 classes")
    total, correct, renormalized = 0.0, 0, 0
    per = {c: {"support": 0, "loss_sum": 0.0, "correct": 0} for c in classes}
    for label, vec in rows:
        if len(vec) != len(classes):
            raise ValueError(f"row has {len(vec)} probs, expected {len(classes)}")
        if any(not _is_number(v) or v < 0.0 or v > 1.0 for v in vec):
            raise ValueError(f"probs must be finite numbers in [0, 1], got {vec!r}")
        s = sum(vec)
        if abs(s - 1.0) > _SUM_TOL:
            if not renormalize:
                raise ValueError(f"probs sum to {s}, expected 1.0 (use --renormalize)")
            vec = [v / s for v in vec]
            renormalized += 1
        if label not in per:
            raise ValueError(f"label {label!r} not in classes {classes}")
        clipped = [min(max(v, eps), 1.0 - eps) for v in vec]
        idx = classes.index(label)
        loss = -math.log(clipped[idx])
        total += loss
        pred = max(range(len(clipped)), key=lambda i: clipped[i])
        if pred == idx:
            correct += 1
            per[label]["correct"] += 1
        per[label]["support"] += 1
        per[label]["loss_sum"] += loss
    per_class = []
    for c in classes:
        d = per[c]
        per_class.append({
            "label": c, "support": d["support"],
            "log_loss": d["loss_sum"] / d["support"] if d["support"] else None,
            "accuracy": d["correct"] / d["support"] if d["support"] else None,
        })
    return {"schema": SCHEMA, "n": len(rows), "num_classes": len(classes),
            "classes": list(classes), "eps": eps, "renormalized": renormalized,
            "log_loss": total / len(rows), "accuracy": correct / len(rows),
            "per_class": per_class}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Binary/multiclass log-loss scorer over probability JSONL")
    p.add_argument("--input", default="-", help="stdin or JSONL path")
    p.add_argument("--generate", type=int, metavar="N", help="generate N synthetic rows")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="good")
    p.add_argument("--num-classes", type=int, default=3, help="classes for --generate")
    p.add_argument("--eps", type=float, default=1e-15)
    p.add_argument("--renormalize", action="store_true")
    p.add_argument("--max-log-loss", type=float, default=None)
    p.add_argument("--emit-jsonl", action="store_true", help="emit generated rows as JSONL")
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
        result = analyze(rows, classes, eps=args.eps, renormalize=args.renormalize)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"log_loss={result['log_loss']:.4f} accuracy={result['accuracy']:.4f} "
              f"n={result['n']} classes={result['num_classes']} eps={args.eps:g}")
        for pc in result["per_class"]:
            ll = f"{pc['log_loss']:.4f}" if pc["log_loss"] is not None else "n/a"
            acc = f"{pc['accuracy']:.4f}" if pc["accuracy"] is not None else "n/a"
            print(f"  class={pc['label']!r} support={pc['support']} log_loss={ll} accuracy={acc}")
    if args.max_log_loss is not None and result["log_loss"] > args.max_log_loss:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
