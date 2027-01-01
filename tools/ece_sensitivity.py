#!/usr/bin/env python3
"""ECE binning sensitivity: uniform vs quantile binning, variance-focused.

Pure Python, stdlib only. Reads JSONL ``{"confidence": p, "correct": y}``
records. For each requested bin count (default 5, 10, 15, 20, capped at
N) it computes ECE under equal-width (uniform) and equal-mass
(quantile) binning, plus a bootstrap (resample with replacement) mean,
standard deviation and 95% percentile CI for ECE under each scheme.
The summary reports, per scheme, the spread of point ECE across bin
counts and the mean bootstrap std, and names the more stable scheme
(lower ``mean_std + spread``). Schema ``l3-portfolio/ece-sensitivity/v1``;
exit 0 ok, 2 bad input.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/ece-sensitivity/v1"
DEFAULT_BIN_COUNTS = (5, 10, 15, 20)


def load_records(path):
    records = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                confidence = float(record["confidence"])
                if isinstance(record["confidence"], bool) or not 0.0 <= confidence <= 1.0:
                    raise ValueError
                correct = record["correct"]
                if correct in (True, 1):
                    label = 1
                elif correct in (False, 0):
                    label = 0
                else:
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                raise ValueError(f"line {line_no}: need confidence in [0,1] and correct 0/1") from None
            records.append({"confidence": confidence, "label": label})
    if len(records) < 2:
        raise ValueError("need at least 2 records")
    return records


def _ece_from_groups(groups, n):
    total = 0.0
    for group in groups:
        if not group:
            continue
        total += (len(group) / n) * abs(
            sum(r["label"] for r in group) / len(group)
            - sum(r["confidence"] for r in group) / len(group))
    return total


def uniform_ece(records, bins):
    groups = [[] for _ in range(bins)]
    for record in records:
        index = min(bins - 1, int(record["confidence"] * bins))
        groups[index].append(record)
    return _ece_from_groups(groups, len(records))


def quantile_ece(records, bins):
    ordered = sorted(records, key=lambda r: r["confidence"])
    base, remainder = divmod(len(ordered), bins)
    groups, start = [], 0
    for index in range(bins):
        size = base + (1 if index < remainder else 0)
        groups.append(ordered[start:start + size])
        start += size
    return _ece_from_groups(groups, len(records))


def _percentile(sorted_values, q):
    if not sorted_values:
        return None
    index = min(len(sorted_values) - 1, max(0, int(round(q * (len(sorted_values) - 1)))))
    return sorted_values[index]


def bootstrap_stats(records, bins, scheme, resamples, seed):
    rng = random.Random(seed)
    function = uniform_ece if scheme == "uniform" else quantile_ece
    values = []
    for _ in range(resamples):
        sample = [rng.choice(records) for _ in records]
        values.append(function(sample, bins))
    ordered = sorted(values)
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return {"mean": mean, "std": math.sqrt(variance),
            "ci95": {"low": _percentile(ordered, 0.025), "high": _percentile(ordered, 0.975)}}


def build_report(records, bin_counts=DEFAULT_BIN_COUNTS, resamples=500, seed=42):
    counts = sorted({b for b in bin_counts if 1 <= b <= len(records)})
    if not counts:
        raise ValueError("no bin counts <= N")
    rows = []
    for bins in counts:
        row = {"bins": bins}
        for scheme, function in (("uniform", uniform_ece), ("quantile", quantile_ece)):
            entry = {"ece": function(records, bins)}
            if resamples > 0:
                entry["bootstrap"] = bootstrap_stats(records, bins, scheme, resamples, seed)
            row[scheme] = entry
        rows.append(row)
    summary = {}
    for scheme in ("uniform", "quantile"):
        eces = [row[scheme]["ece"] for row in rows]
        stds = [row[scheme]["bootstrap"]["std"] for row in rows if "bootstrap" in row[scheme]]
        summary[scheme] = {"spread_across_bins": max(eces) - min(eces),
                           "mean_bootstrap_std": sum(stds) / len(stds) if stds else None,
                           "stability_score": (sum(stds) / len(stds) if stds else 0.0)
                           + (max(eces) - min(eces))}
    summary["more_stable"] = min(summary, key=lambda s: summary[s]["stability_score"])
    return {"schema": SCHEMA, "n_records": len(records), "bin_counts": counts,
            "resamples": resamples, "seed": seed, "rows": rows, "summary": summary}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL file with confidence/correct records")
    ap.add_argument("--bins", default="5,10,15,20",
                    help="comma-separated bin counts (default: 5,10,15,20)")
    ap.add_argument("--resamples", type=int, default=500)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        counts = [int(part) for part in args.bins.split(",") if part.strip()]
        if not counts or any(b < 1 for b in counts):
            raise ValueError("--bins must be positive integers")
        report = build_report(load_records(args.input), counts, args.resamples, args.seed)
    except (OSError, ValueError) as exc:
        print(f"ece_sensitivity: {exc}", file=sys.stderr)
        return 2
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
