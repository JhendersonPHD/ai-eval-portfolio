#!/usr/bin/env python3
"""Sturges / Freedman-Diaconis histogram bin edges + counts for eval metric arrays.

Pure Python, stdlib only. Score, latency, accuracy or confidence arrays
dumped from eval runs come out lumpy when you bin them by eye: too few
bins hides the calibration bump, too many turns 40 samples into noise
teeth. This CLI computes the two classic normal-reference rules from the
data itself and reports the edges AND the per-bin counts for each, so
the binning choice is auditable instead of vibes-based.

Formulas (pinned against numpy/lib/_histograms_impl.py, fetched 2027-01-01):
  Sturges   k = 1 + ceil(log2 n)                (numpy width ptp/(log2 n + 1))
  FD        h = 2 * IQR * n**(-1/3)             (numpy _hist_bin_fd, exact)
  IQR uses linear-interpolation percentiles (numpy default, R type 7).
  Equal-width edges span [min, max]; when min == max the range is
  expanded symmetrically to [v - 0.5, v + 0.5] (np.histogram's
  single-value extension).
  Bin membership is half-open [e_i, e_i+1); the LAST bin is closed so a
  value equal to the top edge lands inside (sibling convention, matches
  tools/latency_hist_cli.py).

Degenerate guards (the point of this tool, not a footnote):
  - n == 0 after filtering            -> error, exit 2
  - constant data (ptp == 0)          -> synthetic range, guard
    "degenerate_range"
  - IQR == 0 (majority-tie scores, e.g. 90% perfect) -> FD width is 0 and
    FD is meaningless; fall back to the Sturges k, guard "fd_iqr_zero"
  - non-finite / huge ranges (ptp overflow to inf via 1e308-style
    inputs) -> FD skipped, guard "fd_nonfinite_width"
  - heavy-tailed data giving astronomic FD k -> clamped to
    --max-bins (default 1024), guard "fd_clamped_to_max_bins"
  - bool is NOT a number (True/False rejected); int/float only, and
    NaN/inf rows are skipped and counted.

INPUT: one or more JSONL files. A row contributes when it is a bare
finite number, or a dict carrying ``--field`` (default ``score``) as a
finite number. Anything else is skipped and counted. Blank lines ignored.

OUTPUT: ``--format text`` (default) prints stats + one ASCII bar table
per rule; ``--format json`` prints the report (schema
``l3-portfolio/hist-bin-sturges/v1``) to stdout, or ``--out PATH``.
Exit 0 ok, 2 bad input / no values.

Usage: python3 tools/hist_bin_sturges_cli.py FILE.jsonl [...]
        [--field F] [--rules sturges,fd] [--bins N] [--max-bins N]
        [--format text|json] [--out PATH]
"""
import argparse
import bisect
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/hist-bin-sturges/v1"
RULES = ("sturges", "fd")
DEFAULT_FIELD = "score"
DEFAULT_MAX_BINS = 1024


# ---------------------------------------------------------------- values

def is_number(v):
    """Finite int/float, bools excluded (bool is an int subclass)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    return math.isfinite(float(v))


def load_values(paths, field=DEFAULT_FIELD):
    """Extract the metric array from JSONL files.

    Returns (values, used_files, skipped_rows). Dict rows contribute
    rows[field] when finite; bare-number rows contribute themselves.
    """
    values, skipped = [], 0
    for path in paths:
        for line in Path(path).read_text().splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue
            if isinstance(row, dict):
                v = row.get(field)
            else:
                v = row
            if is_number(v):
                values.append(float(v))
            else:
                skipped += 1
    return values, [str(p) for p in paths], skipped


# ---------------------------------------------------------------- stats

def percentile(sorted_vals, q):
    """Linear-interpolation percentile (numpy 'linear', R type 7).

    sorted_vals must be sorted ascending and non-empty; q in [0, 100].
    """
    if not sorted_vals:
        raise ValueError("percentile of empty array")
    if not 0.0 <= q <= 100.0:
        raise ValueError("q out of [0,100]: %r" % (q,))
    n = len(sorted_vals)
    if n == 1:
        return float(sorted_vals[0])
    idx = q / 100.0 * (n - 1)
    lo = math.floor(idx)
    hi = min(lo + 1, n - 1)
    frac = idx - lo
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac)


def data_stats(values):
    """n / min / max / ptp / mean / median / q25 / q75 / iqr."""
    s = sorted(values)
    n = len(s)
    q25 = percentile(s, 25.0)
    q75 = percentile(s, 75.0)
    return {
        "n": n,
        "min": s[0],
        "max": s[-1],
        "ptp": s[-1] - s[0],
        "mean": sum(s) / n,
        "median": percentile(s, 50.0),
        "q25": q25,
        "q75": q75,
        "iqr": q75 - q25,
    }


# ---------------------------------------------------------------- rules

def sturges_k(n):
    """Sturges bin count: 1 + ceil(log2 n); 1 bin for a single value."""
    if n < 1:
        raise ValueError("sturges needs n >= 1")
    if n == 1:
        return 1
    return 1 + math.ceil(math.log2(n))


def fd_k(stats, max_bins=DEFAULT_MAX_BINS):
    """Freedman-Diaconis bin count with degenerate guards.

    Returns (k, guards). IQR == 0 falls back to the Sturges k (guarded);
    non-finite width (overflow range) returns None so the caller can
    skip the rule; k is clamped to [1, max_bins] with a guard.
    """
    guards = []
    n, ptp, iqr = stats["n"], stats["ptp"], stats["iqr"]
    if iqr <= 0.0:
        guards.append("fd_iqr_zero")
        return sturges_k(n), guards
    width = 2.0 * iqr * n ** (-1.0 / 3.0)
    if not math.isfinite(width) or width <= 0.0:
        guards.append("fd_nonfinite_width")
        return None, guards
    k = math.ceil(ptp / width) if ptp > 0 else 1
    if k > max_bins:
        guards.append("fd_clamped_to_max_bins")
        k = max_bins
    return max(1, int(k)), guards


def outer_edges(stats):
    """[lo, hi] span; constant data expands to v +/- 0.5 (np.histogram)."""
    lo, hi = stats["min"], stats["max"]
    degenerate = lo == hi
    if degenerate:
        lo, hi = lo - 0.5, hi + 0.5
    return lo, hi, degenerate


def build_edges(lo, hi, k):
    """k+1 equal-width edges from lo to hi inclusive of both ends."""
    if k < 1:
        raise ValueError("need k >= 1")
    if lo > hi:
        raise ValueError("lo > hi")
    if k == 1:
        return [lo, hi]
    step = (hi - lo) / k
    edges = [lo + i * step for i in range(k)]
    edges.append(hi)
    return edges


def count_bins(values, edges):
    """Half-open [e_i, e_i+1) counts; top edge lands in the last bin."""
    counts = [0] * (len(edges) - 1)
    outside = 0
    top = edges[-1]
    for v in values:
        i = bisect.bisect_right(edges, v) - 1
        if i >= len(counts):
            if v == top:
                i = len(counts) - 1
            else:
                outside += 1
                continue
        elif i < 0:
            outside += 1
            continue
        counts[i] += 1
    return counts, outside


def rule_report(values, stats, rule, max_bins):
    """Edges/counts for one rule, or None when the rule is unusable."""
    guards = []
    if rule == "sturges":
        k = sturges_k(stats["n"])
    else:
        k, guards = fd_k(stats, max_bins)
    if k is None:
        return None, guards
    lo, hi, degenerate = outer_edges(stats)
    if degenerate:
        guards = guards + ["degenerate_range"]
    edges = build_edges(lo, hi, k)
    counts, outside = count_bins(values, edges)
    width = (hi - lo) / k
    return {
        "rule": rule,
        "k": k,
        "width": width,
        "lo": lo,
        "hi": hi,
        "edges": edges,
        "counts": counts,
        "empty_bins": sum(1 for c in counts if c == 0),
        "max_count": max(counts),
        "outside_range": outside,
        "guards": guards,
    }, guards


def analyze(values, rules=RULES, bins_override=None,
            max_bins=DEFAULT_MAX_BINS):
    """Full report dict (schema l3-portfolio/hist-bin-sturges/v1)."""
    if not values:
        raise ValueError("no finite values to bin")
    if not (1 <= max_bins):
        raise ValueError("max_bins must be >= 1")
    if bins_override is not None and bins_override < 1:
        raise ValueError("bins must be >= 1")
    for r in rules:
        if r not in RULES:
            raise ValueError("unknown rule: %r" % (r,))
    stats = data_stats(values)
    if not math.isfinite(stats["ptp"]):
        raise ValueError("data range overflows to infinity")
    guards = []
    if stats["n"] == 1:
        guards.append("single_value")
    if stats["min"] == stats["max"]:
        guards.append("degenerate_range")
    reports = {}
    for r in rules:
        if bins_override is not None:
            lo, hi, degenerate = outer_edges(stats)
            edges = build_edges(lo, hi, bins_override)
            counts, outside = count_bins(values, edges)
            reports[r] = {
                "rule": r, "k": bins_override,
                "width": (hi - lo) / bins_override,
                "lo": lo, "hi": hi, "edges": edges, "counts": counts,
                "empty_bins": sum(1 for c in counts if c == 0),
                "max_count": max(counts), "outside_range": outside,
                "guards": ["bins_override"]
                          + (["degenerate_range"] if degenerate else []),
            }
            guards.append("bins_override")
            continue
        rep, rg = rule_report(values, stats, r, max_bins)
        if rep is not None:
            reports[r] = rep
        for g in rg:
            if g not in guards:
                guards.append(g)
    guards = list(dict.fromkeys(guards))
    return {
        "schema": SCHEMA,
        "stats": stats,
        "rules_requested": list(rules),
        "guards": guards,
        "reports": reports,
    }


# ---------------------------------------------------------------- render

def _bar(count, max_count, width=40):
    if max_count <= 0:
        return ""
    return "#" * max(1 if count else 0,
                     round(width * count / max_count))


def render_text(report):
    """Stats header + one ASCII bar table per computed rule."""
    st = report["stats"]
    lines = ["n=%d  min=%g  max=%g  mean=%.6g  median=%.6g  iqr=%.6g"
             % (st["n"], st["min"], st["max"], st["mean"], st["median"],
                st["iqr"])]
    if report["guards"]:
        lines.append("guards: " + ", ".join(report["guards"]))
    for r in RULES:
        rep = report["reports"].get(r)
        if rep is None:
            lines.append("")
            lines.append("%s: skipped (non-finite width)" % r)
            continue
        lines.append("")
        lines.append("%s: k=%d  width=%.6g" % (r, rep["k"], rep["width"]))
        mx = rep["max_count"]
        for i, c in enumerate(rep["counts"]):
            lines.append("  [%9.4f, %9.4f) %4d %s"
                         % (rep["edges"][i], rep["edges"][i + 1], c,
                            _bar(c, mx)))
        top = rep["edges"][-1]
        lines.append("  top edge %9.4f closed in last bin" % top)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Sturges/FD histogram bin edges + counts for eval metric "
                    "arrays (JSONL), with degenerate guards.")
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--field", default=DEFAULT_FIELD)
    ap.add_argument("--rules", default=",".join(RULES))
    ap.add_argument("--bins", type=int, default=None,
                    help="override k for every rule (auditable override)")
    ap.add_argument("--max-bins", type=int, default=DEFAULT_MAX_BINS)
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)

    rules = [r.strip() for r in args.rules.split(",") if r.strip()]
    if not rules or any(r not in RULES for r in rules):
        print("error: --rules must be a non-empty subset of %s"
              % ",".join(RULES), file=sys.stderr)
        return 2
    try:
        values, used, skipped = load_values(args.files, args.field)
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    try:
        report = analyze(values, tuple(rules), args.bins, args.max_bins)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    report["inputs"] = used
    report["field"] = args.field
    report["values_skipped"] = skipped
    if args.format == "json":
        payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.out:
            args.out.write_text(payload)
        else:
            sys.stdout.write(payload)
    else:
        text = render_text(report)
        if args.out:
            args.out.write_text(text)
        else:
            sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
