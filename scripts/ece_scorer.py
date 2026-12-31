#!/usr/bin/env python3
"""Expected Calibration Error (ECE) reliability-binning scorer.

Reads JSONL rows with a confidence in [0, 1] and a binary outcome:
    {"confidence": 0.9, "label": 1}
    {"confidence": 0.9, "correct": true}   # alias for label
Bins are equal-width over [0, 1]; ECE is the count-weighted mean of
|accuracy - mean_confidence| across non-empty bins. MCE is the max gap.
Empty input is an error (exit 1); malformed rows report their line number.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "continuous/ece/v1"


def parse_row(obj: object, line_no: int) -> tuple[float, int]:
    if not isinstance(obj, dict):
        raise ValueError(f"line {line_no}: expected JSON object")
    if "confidence" not in obj:
        raise ValueError(f"line {line_no}: missing 'confidence'")
    conf = obj["confidence"]
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0.0 <= conf <= 1.0:
        raise ValueError(f"line {line_no}: confidence must be a number in [0, 1], got {conf!r}")
    if "label" in obj:
        label = obj["label"]
        if label not in (0, 1, True, False):
            raise ValueError(f"line {line_no}: label must be 0 or 1, got {label!r}")
        return float(conf), int(label)
    if "correct" in obj and isinstance(obj["correct"], bool):
        return float(conf), int(obj["correct"])
    raise ValueError(f"line {line_no}: missing 'label' (0/1) or 'correct' (bool)")


def load_rows(text: str) -> list[tuple[float, int]]:
    rows = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_no}: invalid JSON: {exc.msg}") from exc
        rows.append(parse_row(obj, line_no))
    return rows


def score(rows: list[tuple[float, int]], bins: int = 10) -> dict:
    if bins < 1:
        raise ValueError("bins must be >= 1")
    if not rows:
        raise ValueError("no rows to score")
    buckets: list[list[tuple[float, int]]] = [[] for _ in range(bins)]
    for conf, label in rows:
        idx = min(int(conf * bins), bins - 1)  # conf == 1.0 lands in last bin
        buckets[idx].append((conf, label))
    bin_reports, ece, mce = [], 0.0, 0.0
    for i, bucket in enumerate(buckets):
        if not bucket:
            continue
        mean_conf = sum(c for c, _ in bucket) / len(bucket)
        accuracy = sum(l for _, l in bucket) / len(bucket)
        gap = abs(accuracy - mean_conf)
        contribution = len(bucket) / len(rows) * gap
        ece += contribution
        mce = max(mce, gap)
        bin_reports.append({
            "bin": i, "lo": i / bins, "hi": (i + 1) / bins, "count": len(bucket),
            "mean_confidence": mean_conf, "accuracy": accuracy,
            "gap": gap, "contribution": contribution,
        })
    return {
        "schema": SCHEMA, "bins": bins, "n": len(rows),
        "ece": ece, "mce": mce,
        "accuracy": sum(l for _, l in rows) / len(rows),
        "mean_confidence": sum(c for c, _ in rows) / len(rows),
        "bin_reports": bin_reports,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="ECE reliability-binning scorer over JSONL confidence/label rows")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--bins", type=int, default=10, help="equal-width bins (default 10)")
    p.add_argument("--json", action="store_true", help="emit JSON instead of plain text")
    args = p.parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        result = score(load_rows(text), bins=args.bins)
    except (OSError, ValueError) as exc:
        print(f"ece: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"n: {result['n']}  bins: {result['bins']}")
        print(f"ece: {result['ece']:.4f}  mce: {result['mce']:.4f}")
        print(f"accuracy: {result['accuracy']:.4f}  mean_confidence: {result['mean_confidence']:.4f}")
        for b in result["bin_reports"]:
            print(f"  bin {b['bin']} [{b['lo']:.2f},{b['hi']:.2f}) n={b['count']} "
                  f"conf={b['mean_confidence']:.4f} acc={b['accuracy']:.4f} gap={b['gap']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
