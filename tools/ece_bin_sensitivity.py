#!/usr/bin/env python3
"""ECE bin-count sensitivity: sweep equal-width vs equal-mass binning.

Pure Python, stdlib only. ECE is a binning artefact as much as a
measurement (Guo et al. 2017; Naeini et al. 2015), so this CLI reports
ECE/MCE for BOTH schemes across a sweep of bin counts on the same
records, plus a per-scheme stability summary (min/max/range of ECE,
bin count attaining the minimum, monotonicity). A single-bin-count ECE
is never the whole story.

INPUT: JSONL, one prediction per line:
    {"confidence": 0.9, "correct": true}
``confidence`` int/float in [0,1] (bool rejected); ``correct`` true/false
or exactly 0/1. Blank lines skipped.

Equal-width: bins ``[i/M, (i+1)/M)``, last bin absorbs ``p == 1.0``.
Equal-mass: sort by ``(confidence, file order)``; first ``M-1`` bins take
``floor(N/M)`` items, the last takes the remainder (deterministic on ties).
ECE = sum_b (n_b/N) * |acc_b - conf_b|; MCE = max_b |acc_b - conf_b|
over non-empty bins.

``--bins`` takes a comma list (default ``5,10,15,20``); counts above N
are skipped, and an empty sweep is an error. ``--json`` prints the report
(stdout default); ``--out`` writes it. Schema
``l3-portfolio/ece-bin-sensitivity/v1``. Exit 0 ok, 2 bad input.
"""
import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/ece-bin-sensitivity/v1"


def parse_records(lines):
    """Parse JSONL lines into [(confidence, correct)] preserving file order."""
    records = []
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {lineno}: bad JSON: {exc}") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"line {lineno}: expected an object")
        conf, correct = obj.get("confidence"), obj.get("correct")
        if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
            raise ValueError(f"line {lineno}: confidence must be a number in [0, 1]")
        if isinstance(correct, bool):
            outcome = int(correct)
        elif correct in (0, 1):
            outcome = int(correct)
        else:
            raise ValueError(f"line {lineno}: correct must be true/false or 0/1")
        records.append((float(conf), outcome))
    if len(records) < 2:
        raise ValueError("need at least 2 records")
    return records


def _bin_stats(groups):
    """Return (ece, mce, non_empty) for a list of (conf, outcome) groups."""
    total = sum(len(group) for group in groups)
    ece, mce, non_empty = 0.0, 0.0, 0
    for group in groups:
        if not group:
            continue
        non_empty += 1
        gap = abs(sum(y for _, y in group) / len(group)
                  - sum(p for p, _ in group) / len(group))
        ece += (len(group) / total) * gap
        mce = max(mce, gap)
    return ece, mce, non_empty


def equal_width_groups(records, bins):
    groups = [[] for _ in range(bins)]
    for conf, outcome in records:
        index = min(int(conf * bins), bins - 1)  # p == 1.0 lands in last bin
        groups[index].append((conf, outcome))
    return groups


def equal_mass_groups(records, bins):
    ordered = sorted(enumerate(records), key=lambda pair: (pair[1][0], pair[0]))
    per_bin = len(records) // bins
    groups, start = [], 0
    for index in range(bins):
        size = per_bin if index < bins - 1 else len(records) - start
        groups.append([record for _, record in ordered[start:start + size]])
        start += size
    return groups


def compute(records, bin_counts):
    """Return (rows, summary) for the requested bin counts (<= N only)."""
    rows = []
    for bins in bin_counts:
        if bins > len(records):
            continue
        for scheme, builder in (("equal_width", equal_width_groups),
                                ("equal_mass", equal_mass_groups)):
            ece, mce, non_empty = _bin_stats(builder(records, bins))
            rows.append({"bins": bins, "scheme": scheme, "ece": round(ece, 6),
                         "mce": round(mce, 6), "non_empty_bins": non_empty})
    summary = {}
    for scheme in ("equal_width", "equal_mass"):
        scheme_rows = [row for row in rows if row["scheme"] == scheme]
        if not scheme_rows:
            continue
        eces = [row["ece"] for row in scheme_rows]
        summary[scheme] = {
            "min_ece": min(eces), "max_ece": max(eces),
            "range": round(max(eces) - min(eces), 6),
            "argmin_bins": min(scheme_rows, key=lambda row: row["ece"])["bins"],
            "monotonic_decreasing": all(a >= b for a, b in zip(eces, eces[1:])),
        }
    return rows, summary


def build_report(records, bin_counts):
    rows, summary = compute(records, bin_counts)
    return {"schema": SCHEMA, "n": len(records), "bin_counts": sorted({b for b in bin_counts if b <= len(records)}),
            "rows": rows, "summary": summary}


def _parse_bins(text):
    try:
        bins = [int(part) for part in text.split(",") if part.strip()]
    except ValueError:
        raise argparse.ArgumentTypeError("--bins must be comma-separated integers") from None
    if not bins or any(b < 1 for b in bins):
        raise argparse.ArgumentTypeError("--bins must be positive integers")
    return bins


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL file of {confidence, correct} records")
    ap.add_argument("--bins", type=_parse_bins, default=[5, 10, 15, 20],
                    help="comma-separated bin counts (default: 5,10,15,20)")
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        records = parse_records(Path(args.input).read_text(encoding="utf-8").splitlines())
    except (OSError, ValueError) as exc:
        print(f"ece_bin_sensitivity: {exc}", file=sys.stderr)
        return 2
    report = build_report(records, args.bins)
    if not report["rows"]:
        print("ece_bin_sensitivity: all bin counts exceed N", file=sys.stderr)
        return 2
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
