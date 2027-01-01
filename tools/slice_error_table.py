#!/usr/bin/env python3
"""Per-slice confusion-matrix error breakdown with Wilson intervals.

Pure Python, stdlib only. Input JSONL (or a JSON array) of
``{"predicted": 0|1, "label": 0|1, "slice": ...}`` records (aliases
``pred``/``true``, ``group``/``category``/``difficulty`` for the slice;
missing slice -> ``unspecified``). Per slice it reports TP/FP/FN/TN,
FP rate = FP/(FP+TN) (among actual negatives) and FN rate =
FN/(FN+TP) (among actual positives), each with a Wilson score
interval at ``--level`` (90/95/99), plus overall error rate
(FP+FN)/n. Slices are ranked descending by ``--rank-by``
(``error_rate`` default, or ``fp_rate``/``fn_rate``); ties break on
larger n, then slice name. ``--out`` writes the JSON report (stdout
default); ``--markdown`` writes a ranked Markdown table. Schema
``l3-portfolio/slice-error-table/v1``. Exit 0 ok, 2 bad input/params.
"""
import argparse
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/slice-error-table/v1"
_Z_BY_LEVEL = {90: 1.6448536269514722, 95: 1.959963984540054, 99: 2.5758293035489004}
_RANK_BY = ("error_rate", "fp_rate", "fn_rate")


def parse_records(data):
    """Normalize JSON/JSONL text to [(predicted, label, slice)] or raise ValueError."""
    text = data.strip()
    if not text:
        raise ValueError("empty input")
    if text.startswith("["):
        raw = json.loads(text)
        if not isinstance(raw, list):
            raise ValueError("JSON input must be an array")
    else:
        raw = [json.loads(line) for line in text.splitlines() if line.strip()]
    records = []
    for rec in raw:
        if not isinstance(rec, dict):
            raise ValueError("each record must be an object")
        predicted = rec.get("predicted", rec.get("pred"))
        label = rec.get("label", rec.get("true"))
        if isinstance(predicted, bool) or predicted not in (0, 1):
            raise ValueError("predicted must be 0 or 1")
        if isinstance(label, bool) or label not in (0, 1):
            raise ValueError("label must be 0 or 1")
        slice_name = next((rec[k] for k in ("slice", "group", "category", "difficulty") if k in rec), "unspecified")
        if not isinstance(slice_name, str) or not slice_name:
            raise ValueError("slice must be a non-empty string")
        records.append((int(predicted), int(label), slice_name))
    if not records:
        raise ValueError("no records")
    return records


def wilson_interval(successes, n, level=95):
    """Wilson score interval (lo, hi) for a binomial proportion; None if n == 0."""
    if n == 0:
        return None, None
    z = _Z_BY_LEVEL[level]
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def _slice_row(slice_name, records, level):
    tp = sum(1 for pred, label, _ in records if pred == 1 and label == 1)
    fp = sum(1 for pred, label, _ in records if pred == 1 and label == 0)
    fn = sum(1 for pred, label, _ in records if pred == 0 and label == 1)
    tn = sum(1 for pred, label, _ in records if pred == 0 and label == 0)
    fp_lo, fp_hi = wilson_interval(fp, fp + tn, level)
    fn_lo, fn_hi = wilson_interval(fn, fn + tp, level)
    return {"slice": slice_name, "n": len(records), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "fp_rate": fp / (fp + tn) if fp + tn else None,
            "fp_rate_ci": [fp_lo, fp_hi] if fp + tn else None,
            "fn_rate": fn / (fn + tp) if fn + tp else None,
            "fn_rate_ci": [fn_lo, fn_hi] if fn + tp else None,
            "error_rate": (fp + fn) / len(records) if records else None}


def build_report(records, rank_by="error_rate", level=95):
    if rank_by not in _RANK_BY:
        raise ValueError(f"--rank-by must be one of {_RANK_BY}")
    if level not in _Z_BY_LEVEL:
        raise ValueError("--level must be 90, 95, or 99")
    grouped = {}
    for record in records:
        grouped.setdefault(record[2], []).append(record)
    rows = [_slice_row(name, grouped[name], level) for name in grouped]
    # Slices with no denominator for the rank metric sort last (rate None).
    rows.sort(key=lambda r: (-(r[rank_by] if r[rank_by] is not None else -1.0), -r["n"], r["slice"]))
    overall = _slice_row("overall", records, level)
    return {"schema": SCHEMA, "n": len(records), "rank_by": rank_by, "level": level,
            "overall": overall, "slices": rows}


def render_markdown(report):
    lines = [f"# Slice error breakdown (ranked by {report['rank_by']}, Wilson {report['level']}% CIs)",
             "", "| Rank | Slice | n | TP | FP | FN | TN | FP rate [CI] | FN rate [CI] | Error rate |",
             "|---:|---|---:|---:|---:|---:|---:|---|---|---:|"]
    for rank, row in enumerate(report["slices"], start=1):
        def fmt(rate, ci):
            return f"{rate:.4f} [{ci[0]:.4f}, {ci[1]:.4f}]" if rate is not None else "n/a"
        lines.append(f"| {rank} | {row['slice']} | {row['n']} | {row['tp']} | {row['fp']} | "
                     f"{row['fn']} | {row['tn']} | {fmt(row['fp_rate'], row['fp_rate_ci'])} | "
                     f"{fmt(row['fn_rate'], row['fn_rate_ci'])} | {row['error_rate']:.4f} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL/JSON file of {predicted, label, slice} records")
    ap.add_argument("--rank-by", choices=_RANK_BY, default="error_rate")
    ap.add_argument("--level", type=int, choices=(90, 95, 99), default=95)
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    ap.add_argument("--markdown", default=None, help="write ranked Markdown table to this path")
    args = ap.parse_args(argv)
    try:
        records = parse_records(Path(args.input).read_text(encoding="utf-8"))
        report = build_report(records, rank_by=args.rank_by, level=args.level)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"slice_error_table: {exc}", file=sys.stderr)
        return 2
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    if args.markdown:
        md = Path(args.markdown)
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(render_markdown(report), encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
