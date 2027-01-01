#!/usr/bin/env python3
"""Population Stability Index (PSI) and Jensen-Shannon divergence.

Pure Python, stdlib only. ``--baseline`` and ``--current`` are JSONL
(or JSON array) files of scores: bare numbers, or objects with
``score``/``probability``/``value``. Bins are baseline quantiles
(``--bins`` default 10); current values fall into the same bins via
bisect (values outside the baseline range clip to the edge bins).

PSI = sum((a - e) * ln(a / e)) over bins, where ``e``/``a`` are
baseline/current proportions, floored at ``--epsilon`` (default
1e-4) so empty bins stay finite. Verdict: PSI < 0.1 ``stable``,
< 0.25 ``moderate``, else ``significant`` (conventional cutoffs).
Jensen-Shannon divergence uses natural log, so it lies in [0, ln 2].

Schema ``l3-portfolio/psi-drift/v1``. ``--out`` writes the JSON
report (stdout default). Exit 0 ok, 2 bad input/params.
"""
import argparse
import bisect
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/psi-drift/v1"


def parse_scores(data):
    """Normalize JSON/JSONL text to a list of finite floats."""
    text = data.strip()
    if not text:
        raise ValueError("empty input")
    if text.startswith("["):
        raw = json.loads(text)
        if not isinstance(raw, list):
            raise ValueError("JSON input must be an array")
    else:
        raw = [json.loads(line) for line in text.splitlines() if line.strip()]
    scores = []
    for rec in raw:
        value = rec
        if isinstance(rec, dict):
            value = next((rec[k] for k in ("score", "probability", "value") if k in rec), None)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("each score must be a finite number")
        scores.append(float(value))
    if not scores:
        raise ValueError("no scores")
    return scores


def quantile_edges(scores, bins):
    """Interior quantile edges of baseline scores; deduped, strictly increasing."""
    ordered = sorted(scores)
    edges = []
    for i in range(1, bins):
        pos = i * (len(ordered) - 1) / bins
        lo, hi = math.floor(pos), math.ceil(pos)
        edge = ordered[lo] if lo == hi else ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)
        if not edges or edge > edges[-1]:
            edges.append(edge)
    return edges


def bin_counts(scores, edges):
    counts = [0] * (len(edges) + 1)
    for value in scores:
        counts[bisect.bisect_right(edges, value)] += 1
    return counts


def _proportions(counts, epsilon):
    total = sum(counts)
    return [max(count / total, epsilon) for count in counts]


def build_report(baseline, current, bins=10, epsilon=1e-4):
    if bins < 2:
        raise ValueError("--bins must be >= 2")
    if not 0 < epsilon < 1:
        raise ValueError("--epsilon must be in (0, 1)")
    if len(baseline) < bins or len(current) < 1:
        raise ValueError("baseline needs at least --bins scores; current needs >= 1")
    edges = quantile_edges(baseline, bins)
    base_counts = bin_counts(baseline, edges)
    curr_counts = bin_counts(current, edges)
    expected = _proportions(base_counts, epsilon)
    actual = _proportions(curr_counts, epsilon)
    bin_rows = []
    for i, (e, a, bc, cc) in enumerate(zip(expected, actual, base_counts, curr_counts)):
        lo = edges[i - 1] if i else None
        hi = edges[i] if i < len(edges) else None
        bin_rows.append({"bin": i, "lo": lo, "hi": hi, "baseline_count": bc,
                         "current_count": cc, "expected": e, "actual": a,
                         "psi_contribution": (a - e) * math.log(a / e)})
    psi = sum(row["psi_contribution"] for row in bin_rows)
    def kl(p, m):
        return sum(pi * math.log(pi / mi) for pi, mi in zip(p, m) if pi > 0)
    midpoint = [(e + a) / 2 for e, a in zip(expected, actual)]
    js = 0.5 * kl(expected, midpoint) + 0.5 * kl(actual, midpoint)
    verdict = "stable" if psi < 0.1 else "moderate" if psi < 0.25 else "significant"
    return {"schema": SCHEMA, "n_baseline": len(baseline), "n_current": len(current),
            "bins_requested": bins, "bins_used": len(bin_rows), "edges": edges,
            "epsilon": epsilon, "psi": psi, "jensen_shannon": js, "verdict": verdict,
            "bins_detail": bin_rows}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--baseline", required=True, help="JSONL/JSON baseline scores")
    ap.add_argument("--current", required=True, help="JSONL/JSON current scores")
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--epsilon", type=float, default=1e-4)
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        baseline = parse_scores(Path(args.baseline).read_text(encoding="utf-8"))
        current = parse_scores(Path(args.current).read_text(encoding="utf-8"))
        report = build_report(baseline, current, bins=args.bins, epsilon=args.epsilon)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"psi_drift_cli: {exc}", file=sys.stderr)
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
