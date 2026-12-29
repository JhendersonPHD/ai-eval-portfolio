#!/usr/bin/env python3
"""ECE + reliability-bin summary with equal-width or equal-frequency binning.

Rows: {"confidence"|"probability"|"prob", "label"|"correct"|"outcome"}.
Equal-frequency (adaptive) bins split confidence-sorted rows into near-equal
counts. Reports ECE, MCE, Brier score, accuracy, and per-bin mean confidence /
accuracy / gap / contribution. --generate emits seeded calibrated,
overconfident (T=0.5) or underconfident (T=2.0) temperature-scaled rows.
Schema: continuous/ece-adaptive/v1. Stdlib only, offline.
"""
from __future__ import annotations

import argparse, json, math, random, sys

SCHEMA = "continuous/ece-adaptive/v1"
_CONF_KEYS = ("confidence", "probability", "prob")
_LABEL_KEYS = ("label", "correct", "outcome")
_MODES = ("calibrated", "overconfident", "underconfident")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _number(value, lineno):
    if isinstance(value, bool):
        raise ValueError(f"line {lineno}: confidence must be a number in [0, 1]")
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"line {lineno}: confidence must be a number in [0, 1]") from None
    if not math.isfinite(out) or not 0.0 <= out <= 1.0:
        raise ValueError(f"line {lineno}: confidence must be in [0, 1]")
    return out


def _flag(value, lineno):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)) and value in (0, 1):
        return int(value)
    if isinstance(value, str) and value.strip().lower() in ("true", "false", "1", "0", "yes", "no"):
        return 1 if value.strip().lower() in ("true", "1", "yes") else 0
    raise ValueError(f"line {lineno}: label must be bool/0/1")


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
                raise ValueError(f"line {lineno}: bad JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            rows.append((_number(_pick(obj, _CONF_KEYS, lineno), lineno),
                         _flag(_pick(obj, _LABEL_KEYS, lineno), lineno)))
    finally:
        if handle is not sys.stdin:
            handle.close()
    return rows


def _equal_width_bins(rows, bins):
    out = []
    for i in range(bins):
        lo, hi = i / bins, (i + 1) / bins
        members = [(c, y) for c, y in rows if (lo <= c < hi or (i == bins - 1 and c == 1.0))]
        if members:
            out.append((lo, hi, members))
    return out


def _equal_frequency_bins(rows, bins):
    ordered = sorted(rows, key=lambda r: r[0])
    n = len(ordered)
    base, extra = divmod(n, bins)
    out, start = [], 0
    for i in range(bins):
        size = base + (1 if i < extra else 0)
        if size:
            chunk = ordered[start:start + size]
            out.append((chunk[0][0], chunk[-1][0], chunk))
            start += size
    return out


def analyze(rows, bins=10, binning="equal-frequency"):
    if bins < 1:
        raise ValueError("--bins needs >=1")
    if binning not in ("equal-width", "equal-frequency"):
        raise ValueError("--binning must be equal-width or equal-frequency")
    if not rows:
        raise ValueError("no rows")
    if len(rows) < bins and binning == "equal-frequency":
        raise ValueError(f"need >= {bins} rows for {bins} equal-frequency bins, got {len(rows)}")
    grouped = _equal_width_bins(rows, bins) if binning == "equal-width" else _equal_frequency_bins(rows, bins)
    detail, ece, mce = [], 0.0, 0.0
    for lo, hi, members in grouped:
        mean_conf = sum(c for c, _ in members) / len(members)
        acc = sum(y for _, y in members) / len(members)
        gap = abs(acc - mean_conf)
        contrib = (len(members) / len(rows)) * gap
        ece += contrib
        mce = max(mce, gap)
        detail.append({"bin": len(detail), "lower": lo, "upper": hi, "count": len(members),
                       "mean_confidence": mean_conf, "accuracy": acc, "gap": gap,
                       "contribution": contrib})
    return {"schema": SCHEMA, "ece": ece, "mce": mce, "binning": binning, "n_bins": len(detail),
            "n": len(rows), "accuracy": sum(y for _, y in rows) / len(rows),
            "brier": sum((c - y) ** 2 for c, y in rows) / len(rows), "bins": detail}


def _temperature(p, temp):
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    logit = math.log(p / (1.0 - p)) / temp
    return 1.0 / (1.0 + math.exp(-logit))


def generate(num, seed, mode):
    if num < 1:
        raise ValueError("--generate needs >=1")
    temp = {"calibrated": 1.0, "overconfident": 0.5, "underconfident": 2.0}[mode]
    rng = random.Random(seed)
    rows = []
    for _ in range(num):
        p_true = rng.random()
        rows.append((_temperature(p_true, temp), int(rng.random() < p_true)))
    return rows


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="ECE reliability summary over probability JSONL")
    p.add_argument("input", nargs="?", help="JSONL path, '-' for stdin (default when not generating)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--bins", type=int, default=10)
    p.add_argument("--binning", choices=("equal-width", "equal-frequency"), default="equal-frequency")
    p.add_argument("--max-ece", type=float, default=None, help="exit 2 if ECE above this")
    p.add_argument("--generate", type=int, default=None, metavar="N")
    p.add_argument("--mode", choices=_MODES, default="calibrated")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)
    try:
        rows = generate(args.generate, args.seed, args.mode) if args.generate else load_jsonl(args.input or "-")
        result = analyze(rows, bins=args.bins, binning=args.binning)
    except (ValueError, OSError) as exc:
        print(f"ece_adaptive: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"ece={result['ece']:.4f} mce={result['mce']:.4f} brier={result['brier']:.4f} "
              f"accuracy={result['accuracy']:.4f} binning={result['binning']} n={result['n']} n_bins={result['n_bins']}")
        for b in result["bins"]:
            print(f"bin {b['bin']}: count={b['count']} mean_confidence={b['mean_confidence']:.4f} "
                  f"accuracy={b['accuracy']:.4f} gap={b['gap']:.4f} contribution={b['contribution']:.4f}")
    return 2 if args.max_ece is not None and result["ece"] > args.max_ece else 0


if __name__ == "__main__":
    raise SystemExit(main())
