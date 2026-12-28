#!/usr/bin/env python3
"""Expected calibration error (ECE) + reliability bins from confidence JSONL.

Input: JSONL, one record per prediction:
    {"confidence": 0.9, "correct": true}
``correct`` accepts true/false or 1/0; ``confidence`` must be in [0, 1].
``--input -`` reads stdin.

Equal-width bins over [0, 1] (default 10, Guo et al. 2017). Bin i covers
[i/n_bins, (i+1)/n_bins); the last bin also includes 1.0. Per bin:
count, mean_confidence, accuracy, gap = |accuracy - mean_confidence|,
contribution = (count / N) * gap. ECE = sum of contributions; MCE =
max gap over non-empty bins. Brier score = mean((confidence - correct)^2).

Multi-class mode (``--multi-class``): records are
``{"probabilities": [...], "label": int}``; ECE bins the top-1
confidence (argmax probability) against argmax==label, and the
reported Brier score is the multi-class form
``mean sum_k (p_k - onehot(label)_k)^2``. Probabilities must be
non-empty, finite, in [0, 1], and sum to 1 within 1e-6.

Stdlib only, offline, clockless. Schema ``continuous/ece-calibration/v1``.
"""

from __future__ import annotations

import argparse
import json
import sys

SCHEMA = "continuous/ece-calibration/v1"


def _parse_record(obj: object, lineno: int) -> tuple[float, int]:
    if not isinstance(obj, dict) or "confidence" not in obj or "correct" not in obj:
        raise ValueError(f"line {lineno}: need {{'confidence', 'correct'}}")
    conf = obj["confidence"]
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0.0 <= conf <= 1.0:
        raise ValueError(f"line {lineno}: confidence must be a number in [0, 1], got {conf!r}")
    correct = obj["correct"]
    if isinstance(correct, bool):
        return float(conf), int(correct)
    if isinstance(correct, int) and correct in (0, 1):
        return float(conf), correct
    raise ValueError(f"line {lineno}: correct must be true/false or 0/1, got {correct!r}")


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
            records.append(_parse_record(obj, lineno))
    finally:
        if path != "-":
            handle.close()
    if not records:
        raise ValueError("no records")
    return records


def _bin_index(confidence: float, n_bins: int) -> int:
    idx = int(confidence * n_bins)
    return min(idx, n_bins - 1)  # 1.0 lands in the last bin


def analyze(records: list[tuple[float, int]], n_bins: int = 10) -> dict:
    if n_bins < 1:
        raise ValueError("n_bins must be >= 1")
    if not records:
        raise ValueError("no records")
    counts = [0] * n_bins
    conf_sums = [0.0] * n_bins
    correct_sums = [0] * n_bins
    brier_sum = 0.0
    for conf, correct in records:
        idx = _bin_index(conf, n_bins)
        counts[idx] += 1
        conf_sums[idx] += conf
        correct_sums[idx] += correct
        brier_sum += (conf - correct) ** 2
    n = len(records)
    bins = []
    ece = 0.0
    mce = 0.0
    for i in range(n_bins):
        lo, hi = i / n_bins, (i + 1) / n_bins
        if counts[i] == 0:
            bins.append({"bin": i, "range": [lo, hi], "count": 0, "mean_confidence": None,
                         "accuracy": None, "gap": None, "contribution": 0.0})
            continue
        mean_conf = conf_sums[i] / counts[i]
        accuracy = correct_sums[i] / counts[i]
        gap = abs(accuracy - mean_conf)
        contribution = (counts[i] / n) * gap
        ece += contribution
        mce = max(mce, gap)
        bins.append({"bin": i, "range": [lo, hi], "count": counts[i],
                     "mean_confidence": mean_conf, "accuracy": accuracy,
                     "gap": gap, "contribution": contribution})
    return {"n": n, "n_bins": n_bins, "ece": ece, "mce": mce,
            "brier_score": brier_sum / n, "bins": bins}



def _parse_multiclass_record(obj: object, lineno: int) -> tuple[float, int, float]:
    if not isinstance(obj, dict) or "probabilities" not in obj or "label" not in obj:
        raise ValueError(f"line {lineno}: need {{'probabilities', 'label'}}")
    probs, label = obj["probabilities"], obj["label"]
    if not isinstance(probs, list) or not probs or any(
            isinstance(x, bool) or not isinstance(x, (int, float)) or not 0.0 <= x <= 1.0
            for x in probs):
        raise ValueError(f"line {lineno}: probabilities must be non-empty numbers in [0, 1]")
    if abs(sum(probs) - 1.0) > 1e-6:
        raise ValueError(f"line {lineno}: probabilities must sum to 1, got {sum(probs)}")
    if isinstance(label, bool) or not isinstance(label, int) or not 0 <= label < len(probs):
        raise ValueError(f"line {lineno}: label must be int in [0, {len(probs)})")
    top = max(range(len(probs)), key=lambda i: probs[i])
    brier = sum((x - (1.0 if i == label else 0.0)) ** 2 for i, x in enumerate(probs))
    return float(probs[top]), int(top == label), brier


def load_multiclass_jsonl(path: str) -> list[tuple[float, int, float]]:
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
            records.append(_parse_multiclass_record(obj, lineno))
    finally:
        if path != "-":
            handle.close()
    if not records:
        raise ValueError("no records")
    return records


def analyze_multiclass(records: list[tuple[float, int, float]], n_bins: int = 10) -> dict:
    if not records:
        raise ValueError("no records")
    result = analyze([(conf, correct) for conf, correct, _ in records], n_bins)
    result["brier_score"] = sum(b for _, _, b in records) / len(records)
    result["mode"] = "multi-class"
    return result


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="ECE + reliability bins from confidence JSONL")
    p.add_argument("--input", required=True, help="JSONL: {confidence, correct} (or - for stdin)")
    p.add_argument("--multi-class", action="store_true",
                   help="JSONL: {probabilities, label}; ECE on top-1 confidence")
    p.add_argument("--bins", type=int, default=10, help="equal-width bins over [0, 1] (default 10)")
    p.add_argument("--json", action="store_true", help="emit JSON payload")
    args = p.parse_args(argv)
    try:
        if args.multi_class:
            result = analyze_multiclass(load_multiclass_jsonl(args.input), args.bins)
        else:
            result = analyze(load_jsonl(args.input), args.bins)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"schema": SCHEMA, **result}, indent=2, sort_keys=True))
    else:
        print(f"n: {result['n']}  n_bins: {result['n_bins']}")
        print(f"ece: {result['ece']:.4f}  mce: {result['mce']:.4f}  brier: {result['brier_score']:.4f}")
        for b in result["bins"]:
            if b["count"]:
                print(f"  bin {b['bin']} [{b['range'][0]:.2f},{b['range'][1]:.2f}) n={b['count']} "
                      f"conf={b['mean_confidence']:.4f} acc={b['accuracy']:.4f} gap={b['gap']:.4f}")
            else:
                print(f"  bin {b['bin']} [{b['range'][0]:.2f},{b['range'][1]:.2f}) n=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
