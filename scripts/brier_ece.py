#!/usr/bin/env python3
"""Brier score + log-loss + ECE calibration-bin reporter over binary JSONL.

Input: one record per prediction, ``{"confidence": 0.8, "label": 1}``
(aliases: prob/probability/p for confidence; correct/ok/passed for label;
label may be bool or 0/1). Reports mean Brier score, mean log-loss
(eps-clipped), accuracy, mean confidence, ECE and MCE over equal-width
confidence bins, plus per-bin detail (n, mean confidence, empirical
frequency, gap, ECE contribution). ``--max-ece`` / ``--max-brier`` exit 2
iff the metric exceeds the threshold. ``--generate N --seed S --mode
calibrated|overconfident|underconfident`` builds deterministic synthetic
rows (latent truth drawn first, then confidence tempered). Schema
``continuous/brier-ece/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/brier-ece/v1"
_CONF_KEYS = ("confidence", "prob", "probability", "p")
_LABEL_KEYS = ("label", "correct", "ok", "passed")
_MODES = ("calibrated", "overconfident", "underconfident")


def _label(value: object, lineno: int) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)) and value in (0, 1):
        return int(value)
    if isinstance(value, str) and value.lower() in ("true", "1", "yes", "pass"):
        return 1
    if isinstance(value, str) and value.lower() in ("false", "0", "no", "fail"):
        return 0
    raise ValueError(f"line {lineno}: label must be bool/0/1, got {value!r}")


def load_jsonl(path: str) -> list[tuple[float, int]]:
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
            key = next((k for k in _CONF_KEYS if k in rec), None)
            if key is None:
                raise ValueError(f"line {lineno}: missing confidence/prob/probability/p")
            conf = rec[key]
            if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0.0 <= conf <= 1.0:
                raise ValueError(f"line {lineno}: confidence must be in [0, 1], got {conf!r}")
            lkey = next((k for k in _LABEL_KEYS if k in rec), None)
            if lkey is None:
                raise ValueError(f"line {lineno}: missing label/correct/ok/passed")
            rows.append((float(conf), _label(rec[lkey], lineno)))
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def _temper(p: float, mode: str) -> float:
    if mode == "calibrated":
        return p
    # Sharpen (overconfident) or flatten (underconfident) via logit scaling.
    p = min(0.999, max(0.001, p))
    logit = math.log(p / (1 - p)) * (2.0 if mode == "overconfident" else 0.5)
    return 1.0 / (1.0 + math.exp(-logit))


def generate(n: int, seed: int, mode: str) -> list[tuple[float, int]]:
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"mode must be one of {_MODES}, got {mode!r}")
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        truth = rng.random()  # latent probability of the positive class
        rows.append((_temper(truth, mode), int(rng.random() < truth)))
    return rows


def analyze(rows: list[tuple[float, int]], bins: int = 10, eps: float = 1e-15) -> dict:
    if bins < 1:
        raise ValueError("bins must be >= 1")
    if not rows:
        raise ValueError("no records")
    brier = sum((c - y) ** 2 for c, y in rows) / len(rows)
    logloss = -sum(y * math.log(min(1 - eps, max(eps, c))) +
                   (1 - y) * math.log(min(1 - eps, max(eps, 1 - c))) for c, y in rows) / len(rows)
    buckets: dict[int, list[tuple[float, int]]] = {}
    for conf, label in rows:
        idx = min(bins - 1, int(conf * bins))
        buckets.setdefault(idx, []).append((conf, label))
    bin_reports, ece, mce = [], 0.0, 0.0
    for idx in range(bins):
        members = buckets.get(idx, [])
        if not members:
            bin_reports.append({"bin": idx, "lo": idx / bins, "hi": (idx + 1) / bins,
                                "n": 0, "mean_confidence": None, "empirical_frequency": None,
                                "gap": None, "contribution": 0.0})
            continue
        mean_conf = sum(c for c, _ in members) / len(members)
        freq = sum(y for _, y in members) / len(members)
        gap = abs(mean_conf - freq)
        contribution = (len(members) / len(rows)) * gap
        ece += contribution
        mce = max(mce, gap)
        bin_reports.append({"bin": idx, "lo": idx / bins, "hi": (idx + 1) / bins,
                            "n": len(members), "mean_confidence": mean_conf,
                            "empirical_frequency": freq, "gap": gap,
                            "contribution": contribution})
    return {"schema": SCHEMA, "n": len(rows), "bins": bins, "brier_score": brier,
            "log_loss": logloss,
            "accuracy": sum(int(c >= 0.5) == y for c, y in rows) / len(rows),
            "mean_confidence": sum(c for c, _ in rows) / len(rows),
            "ece": ece, "mce": mce, "bins_detail": bin_reports}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Brier score + ECE calibration bins over binary prediction JSONL")
    p.add_argument("--input", default=None, help="JSONL {confidence, label} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic predictions")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="calibrated", choices=_MODES)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--bins", type=int, default=10)
    p.add_argument("--max-ece", type=float, default=None, help="exit 2 iff ECE above this")
    p.add_argument("--max-brier", type=float, default=None, help="exit 2 iff Brier above this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for conf, label in rows:
                    print(json.dumps({"confidence": conf, "label": label}))
                return 0
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows, args.bins)
    except (OSError, ValueError) as exc:
        print(f"brier-ece: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n']} brier={result['brier_score']:.4f} log_loss={result['log_loss']:.4f} "
              f"accuracy={result['accuracy']:.4f} mean_confidence={result['mean_confidence']:.4f} "
              f"ece={result['ece']:.4f} mce={result['mce']:.4f}")
        for b in result["bins_detail"]:
            if b["n"]:
                print(f"  bin [{b['lo']:.1f}, {b['hi']:.1f}) n={b['n']} "
                      f"mean_conf={b['mean_confidence']:.4f} freq={b['empirical_frequency']:.4f} "
                      f"gap={b['gap']:.4f} contribution={b['contribution']:.4f}")
    if (args.max_ece is not None and result["ece"] > args.max_ece) or \
       (args.max_brier is not None and result["brier_score"] > args.max_brier):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
