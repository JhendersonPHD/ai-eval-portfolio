#!/usr/bin/env python3
"""Calibration-error binning report from offline probability predictions.

Input: a JSON array, or {"predictions": [...]}, one object per prediction:
    {"probability": 0-1, "label": bool | 0 | 1}
Aliases: confidence/prob for probability; correct/outcome for label.
Predictions are bucketed into equal-width bins over [0, 1] (last bin
inclusive of 1.0). Per bin: count, mean predicted probability, observed
positive frequency, signed gap (observed - predicted), and the bin's
contribution to ECE (count/N * |gap|). ECE = sum of contributions;
MCE = max |gap| over non-empty bins. Empty bins are reported, not dropped.
Stdlib only, offline, clockless. rc 0 ok / 1 --max-ece exceeded / 2 input law.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path

DEMO = [
    {"probability": 0.05, "label": 0},
    {"probability": 0.15, "label": 0},
    {"probability": 0.25, "label": 1},
    {"probability": 0.55, "label": 1},
    {"probability": 0.85, "label": 1},
    {"probability": 0.95, "label": 0},
]


def _pick(d: dict, keys: tuple[str, ...], field: str):
    for k in keys:
        if k in d:
            return d[k]
    raise ValueError(f"missing one of {keys} for {field}")


def normalize(data) -> list[tuple[float, int]]:
    rows = data.get("predictions") if isinstance(data, dict) else data
    if not isinstance(rows, list) or not rows:
        raise ValueError("input must be a non-empty array or {predictions: [...]}")
    out: list[tuple[float, int]] = []
    for i, d in enumerate(rows):
        if not isinstance(d, dict):
            raise ValueError(f"predictions[{i}]: must be an object")
        p = _pick(d, ("probability", "confidence", "prob"), f"predictions[{i}]")
        y = _pick(d, ("label", "correct", "outcome"), f"predictions[{i}]")
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0.0 <= p <= 1.0:
            raise ValueError(f"predictions[{i}].probability: finite number in [0, 1] required")
        if isinstance(y, bool):
            label = int(y)
        elif isinstance(y, int) and y in (0, 1):
            label = y
        else:
            raise ValueError(f"predictions[{i}].label: bool or 0/1 required")
        out.append((float(p), label))
    return out


def bin_report(rows: list[tuple[float, int]], bins: int = 10) -> dict:
    if not isinstance(bins, int) or isinstance(bins, bool) or not 1 <= bins <= 100:
        raise ValueError("bins must be an integer in [1, 100]")
    n = len(rows)
    buckets: list[list[tuple[float, int]]] = [[] for _ in range(bins)]
    for p, y in rows:
        idx = min(int(p * bins), bins - 1)  # 1.0 lands in last bin
        buckets[idx].append((p, y))
    detail = []
    for i, bucket in enumerate(buckets):
        lo, hi = i / bins, (i + 1) / bins
        if not bucket:
            detail.append({"bin": i, "lo": lo, "hi": hi, "count": 0,
                           "mean_pred": None, "observed": None, "gap": None,
                           "contribution": 0.0})
            continue
        mean_pred = sum(p for p, _ in bucket) / len(bucket)
        observed = sum(y for _, y in bucket) / len(bucket)
        gap = observed - mean_pred
        detail.append({"bin": i, "lo": lo, "hi": hi, "count": len(bucket),
                       "mean_pred": mean_pred, "observed": observed, "gap": gap,
                       "contribution": len(bucket) / n * abs(gap)})
    return {
        "n": n, "bins": bins,
        "ece": sum(b["contribution"] for b in detail),
        "mce": max((abs(b["gap"]) for b in detail if b["count"]), default=0.0),
        "accuracy": sum(y for _, y in rows) / n,
        "mean_pred": sum(p for p, _ in rows) / n,
        "brier": sum((p - y) ** 2 for p, y in rows) / n,
        "bins_detail": detail,
    }


def render_md(r: dict) -> str:
    lines = ["# Calibration Error Binning Report", "",
             f"Predictions: {r['n']}. Bins: {r['bins']} (equal-width). "
             f"ECE: {r['ece']:.4f}. MCE: {r['mce']:.4f}. "
             f"Accuracy: {r['accuracy']:.4f}. Mean predicted: {r['mean_pred']:.4f}. "
             f"Brier: {r['brier']:.4f}.", "",
             "| bin | range | count | mean_pred | observed | gap | contribution |",
             "|---|---|---|---|---|---|---|"]
    for b in r["bins_detail"]:
        fmt = lambda v: "—" if v is None else f"{v:.4f}"
        lines.append(f"| {b['bin']} | [{b['lo']:.2f}, {b['hi']:.2f}) | {b['count']} "
                     f"| {fmt(b['mean_pred'])} | {fmt(b['observed'])} | {fmt(b['gap'])} "
                     f"| {b['contribution']:.4f} |")
    return "\n".join(lines) + "\n"


def render_csv(r: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["bin", "lo", "hi", "count", "mean_pred", "observed", "gap", "contribution"])
    for b in r["bins_detail"]:
        w.writerow([b["bin"], f"{b['lo']:.4f}", f"{b['hi']:.4f}", b["count"],
                    "" if b["mean_pred"] is None else f"{b['mean_pred']:.4f}",
                    "" if b["observed"] is None else f"{b['observed']:.4f}",
                    "" if b["gap"] is None else f"{b['gap']:.4f}",
                    f"{b['contribution']:.4f}"])
    return out.getvalue()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", nargs="?", type=Path)
    ap.add_argument("--format", choices=("md", "json", "csv"), default="md")
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--max-ece", type=float, default=None)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args(argv)
    try:
        data = DEMO if args.demo else json.loads(args.input.read_text(encoding="utf-8"))
        report = bin_report(normalize(data), bins=args.bins)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"calibration_error_binning: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report, indent=2, sort_keys=True))
    elif args.format == "csv":
        sys.stdout.write(render_csv(report))
    else:
        sys.stdout.write(render_md(report))
    return 1 if args.max_ece is not None and report["ece"] > args.max_ece else 0


if __name__ == "__main__":
    sys.exit(main())
