#!/usr/bin/env python3
"""Rubric calibration report: judge agreement + score-distribution bins.

Input CSV with two judge score columns (defaults judge_a/judge_b; aliases
auto-detected, override with --judge-a/--judge-b). Scores must be numeric
within [--min, --max] (default 0-5). Computes exact agreement, agreement
within --tolerance (default 1.0), mean absolute difference, and Pearson r,
plus equal-width score-distribution bins per judge. Emits publish-ready
Markdown (or --json). Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse, csv, io, json, math, sys
from pathlib import Path

SCHEMA = "l3-portfolio/rubric-calibration/v1"
A_ALIASES = ("judge_a", "judge1", "rater_a", "score_a", "human_a")
B_ALIASES = ("judge_b", "judge2", "rater_b", "score_b", "human_b")


class InputError(ValueError):
    pass


def _pick(fieldnames, aliases, flag):
    for a in aliases:
        if a in fieldnames:
            return a
    raise InputError(f"no column for {flag} (looked for {'/'.join(aliases)})")


def ingest(text, judge_a=None, judge_b=None, lo=0.0, hi=5.0):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise InputError("empty CSV")
    ac = judge_a or _pick(reader.fieldnames, A_ALIASES, "--judge-a")
    bc = judge_b or _pick(reader.fieldnames, B_ALIASES, "--judge-b")
    rows = []
    for n, r in enumerate(reader, 2):
        if not any((v or "").strip() for v in r.values()):
            continue
        try:
            a, b = float(r.get(ac)), float(r.get(bc))
        except (TypeError, ValueError):
            raise InputError(f"line {n}: scores must be numeric") from None
        if not (lo <= a <= hi and lo <= b <= hi):
            raise InputError(f"line {n}: scores must be in [{lo:g}, {hi:g}], got {a:g}, {b:g}")
        rows.append((a, b))
    if not rows:
        raise InputError("no data rows")
    return rows


def _pearson(xs, ys):
    if len(xs) < 2:
        return None
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    return num / den if den else None


def _bins(values, lo, hi, n_bins):
    width = (hi - lo) / n_bins
    counts = [0] * n_bins
    for v in values:
        idx = min(n_bins - 1, int((v - lo) / width)) if width else 0
        counts[idx] += 1
    return [{"bin": f"{lo + i * width:g}–{lo + (i + 1) * width:g}",
             "count": counts[i]} for i in range(n_bins)]


def compute(rows, lo=0.0, hi=5.0, tolerance=1.0, n_bins=5):
    if not lo < hi or tolerance < 0 or n_bins < 1:
        raise InputError("need min < max, tolerance >= 0, bins >= 1")
    xs = [a for a, _ in rows]
    ys = [b for _, b in rows]
    n = len(rows)
    return {"schema": SCHEMA, "n": n, "min": lo, "max": hi, "tolerance": tolerance,
            "exact_agreement": sum(1 for a, b in rows if a == b) / n,
            "within_tolerance": sum(1 for a, b in rows if abs(a - b) <= tolerance) / n,
            "mean_abs_diff": sum(abs(a - b) for a, b in rows) / n,
            "pearson_r": _pearson(xs, ys),
            "judge_a": {"mean": sum(xs) / n, "bins": _bins(xs, lo, hi, n_bins)},
            "judge_b": {"mean": sum(ys) / n, "bins": _bins(ys, lo, hi, n_bins)}}


def render_markdown(result):
    def fmt(v):
        return "—" if v is None else f"{v:.3f}"
    lines = ["# Rubric Calibration Report", "",
             f"- Items scored by both judges: **{result['n']}**",
             f"- Score range: {result['min']:g}–{result['max']:g}; tolerance: {result['tolerance']:g}",
             "", "## Agreement", "",
             "| Metric | Value |", "|---|---|",
             f"| Exact agreement | {fmt(result['exact_agreement'])} |",
             f"| Within tolerance | {fmt(result['within_tolerance'])} |",
             f"| Mean absolute difference | {fmt(result['mean_abs_diff'])} |",
             f"| Pearson r | {fmt(result['pearson_r'])} |",
             f"| Judge A mean | {fmt(result['judge_a']['mean'])} |",
             f"| Judge B mean | {fmt(result['judge_b']['mean'])} |",
             "", "## Score distribution", "",
             "| Bin | Judge A | Judge B |", "|---|---|---|"]
    for ba, bb in zip(result["judge_a"]["bins"], result["judge_b"]["bins"]):
        lines.append(f"| {ba['bin']} | {ba['count']} | {bb['count']} |")
    return "\n".join(lines) + "\n"


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV file, or - for stdin")
    ap.add_argument("--judge-a", help="first judge score column")
    ap.add_argument("--judge-b", help="second judge score column")
    ap.add_argument("--min", type=float, default=0.0)
    ap.add_argument("--max", type=float, default=5.0)
    ap.add_argument("--tolerance", type=float, default=1.0)
    ap.add_argument("--bins", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write Markdown to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        result = compute(ingest(text, args.judge_a, args.judge_b, args.min, args.max),
                         args.min, args.max, args.tolerance, args.bins)
    except (InputError, OSError) as e:
        print(f"rubric_calibration: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        md = render_markdown(result)
        if args.out:
            Path(args.out).write_text(md)
        else:
            print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
