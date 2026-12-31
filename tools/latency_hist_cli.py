#!/usr/bin/env python3
"""Latency percentile histogram over JSONL eval runs (stdlib only).

Reads one or more ``.jsonl`` files, extracts a numeric latency field
(default ``latency_s`` — the field used by
``runs/eval-pipeline-production/raw/*.jsonl``), and reports
nearest-rank percentiles (``ceil(p/100 * n) - 1``, matching
``scripts/latency_pareto.py``) plus an equal-width histogram.

Formats: ``ascii`` (percentile table + ``#`` bars, default),
``svg`` (accessible ``role="img"`` chart, ``<title>``/``<desc>`` first
children, per-bar ``<title>``), ``json`` (stats + bins).

Rows missing the field, or with non-numeric / negative values, are
skipped and counted. Blank lines are ignored. ``--unit ms`` rescales
the seconds-valued field by 1000 for display.

Usage: python3 tools/latency_hist_cli.py FILE.jsonl [...] [--field F]
        [--bins N] [--percentiles 50,90,95,99] [--format ascii|svg|json]
        [--unit s|ms] [--output PATH] [--width N]
Exit 0 ok, 2 bad input / no values.
"""
import argparse
import html
import json
import math
import sys
from pathlib import Path

DEFAULT_PERCENTILES = (50, 90, 95, 99)


def percentile_nearest_rank(values, p):
    """Nearest-rank percentile of a non-empty sequence (p in (0, 100])."""
    if not values:
        raise ValueError("percentile of empty values")
    if not 0 < p <= 100:
        raise ValueError(f"percentile out of range: {p}")
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


def load_latencies(paths, field="latency_s"):
    """Return (values, skipped) across JSONL ``paths``.

    ``values`` are floats in file order; ``skipped`` counts non-blank
    rows that are not JSON objects or lack a numeric, non-negative
    ``field``. Booleans are rejected (``bool`` subclasses ``int``).
    """
    values, skipped = [], 0
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8",
                                         errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue
            value = row.get(field) if isinstance(row, dict) else None
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or value < 0 or not math.isfinite(value):
                skipped += 1
            else:
                values.append(float(value))
    return values, skipped


def build_histogram(values, bins=10):
    """Equal-width histogram over [min, max].

    Returns a list of ``{"lo", "hi", "count"}`` dicts. A value equal to
    the top edge falls in the last bin. If all values are equal, one
    bin ``[v, v]`` is returned regardless of ``bins``.
    """
    if not values:
        raise ValueError("histogram of empty values")
    if bins < 1:
        raise ValueError(f"bins must be >= 1: {bins}")
    lo, hi = min(values), max(values)
    if lo == hi:
        return [{"lo": lo, "hi": hi, "count": len(values)}]
    width = (hi - lo) / bins
    counts = [0] * bins
    for value in values:
        idx = min(int((value - lo) / width), bins - 1)
        counts[idx] += 1
    return [{"lo": lo + i * width, "hi": lo + (i + 1) * width,
             "count": counts[i]} for i in range(bins)]


def summarize(values, percentiles=DEFAULT_PERCENTILES, bins=10):
    """Stats dict: count, min/max/mean, percentiles, histogram bins."""
    if not values:
        raise ValueError("summary of empty values")
    return {
        "count": len(values),
        "min": min(values),
        "max": max(values),
        "mean": sum(values) / len(values),
        "percentiles": {f"p{int(p)}": percentile_nearest_rank(values, p)
                        for p in percentiles},
        "bins": build_histogram(values, bins),
    }


def _fmt(value, unit):
    return f"{value:.3f} {unit}" if unit == "s" else f"{value:.1f} {unit}"


def render_ascii(summary, unit="s", width=60):
    """Percentile table + ``#`` histogram scaled to ``width`` bar chars."""
    lines = [
        f"count={summary['count']} min={_fmt(summary['min'], unit)} "
        f"max={_fmt(summary['max'], unit)} "
        f"mean={_fmt(summary['mean'], unit)}",
        "percentiles: " + ", ".join(
            f"{k}={_fmt(v, unit)}"
            for k, v in summary["percentiles"].items()),
    ]
    peak = max((b["count"] for b in summary["bins"]), default=0)
    for b in summary["bins"]:
        bar = "#" * (round(width * b["count"] / peak) if peak else 0)
        lines.append(f"[{_fmt(b['lo'], unit):>12}, {_fmt(b['hi'], unit):>12}) "
                     f"{b['count']:>6}  {bar}")
    return "\n".join(lines) + "\n"


def render_svg(summary, unit="s", title="Latency histogram"):
    """Accessible SVG histogram: title/desc first, per-bar <title>."""
    bins = summary["bins"]
    plot_w, plot_h, pad_l, pad_t = 720, 360, 70, 40
    peak = max((b["count"] for b in bins), default=0)
    bar_w = plot_w / len(bins) if bins else 0
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="460" '
        f'viewBox="0 0 800 460" role="img" aria-labelledby="lh-title lh-desc">',
        f'<title id="lh-title">{html.escape(title)}</title>',
        f'<desc id="lh-desc">Latency histogram, n={summary["count"]}, '
        f'min {_fmt(summary["min"], unit)}, max {_fmt(summary["max"], unit)}, '
        + ", ".join(f'{k} {_fmt(v, unit)}'
                    for k, v in summary["percentiles"].items()) + ".</desc>",
        '<rect x="0" y="0" width="800" height="460" fill="#0d1117"/>',
    ]
    for i, b in enumerate(bins):
        h = plot_h * b["count"] / peak if peak else 0
        x, y = pad_l + i * bar_w, pad_t + plot_h - h
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w - 2:.1f}" '
            f'height="{h:.1f}" fill="#58a6ff">'
            f'<title>{_fmt(b["lo"], unit)} to {_fmt(b["hi"], unit)}: '
            f'{b["count"]} samples</title></rect>')
        parts.append(
            f'<text x="{x + bar_w / 2:.1f}" y="{pad_t + plot_h + 18}" '
            f'fill="#c9d1d9" font-size="11" text-anchor="middle">'
            f'{_fmt(b["lo"], unit)}</text>')
    parts.append(
        f'<text x="{pad_l}" y="{pad_t + plot_h + 44}" fill="#c9d1d9" '
        f'font-size="12">unit: {html.escape(unit)}; '
        f'percentiles: ' + ", ".join(
            f'{k}={_fmt(v, unit)}'
            for k, v in summary["percentiles"].items()) + '</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _parse_percentiles(raw):
    try:
        values = tuple(float(p) for p in raw.split(",") if p.strip())
    except ValueError:
        raise argparse.ArgumentTypeError(f"bad percentiles: {raw!r}")
    if not values or any(not 0 < p <= 100 for p in values):
        raise argparse.ArgumentTypeError(
            f"percentiles must be in (0, 100]: {raw!r}")
    return values


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path, help="JSONL eval runs")
    ap.add_argument("--field", default="latency_s",
                    help="numeric latency field (default: latency_s)")
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--percentiles", type=_parse_percentiles,
                    default=DEFAULT_PERCENTILES)
    ap.add_argument("--format", choices=("ascii", "svg", "json"),
                    default="ascii")
    ap.add_argument("--unit", choices=("s", "ms"), default="s",
                    help="display unit; input field is in seconds")
    ap.add_argument("--output", type=Path, default=None,
                    help="write here instead of stdout")
    ap.add_argument("--width", type=int, default=60,
                    help="max ASCII bar width in characters")
    args = ap.parse_args(argv)
    for path in args.files:
        if not path.is_file():
            print(f"error: not a file: {path}", file=sys.stderr)
            return 2
    if args.bins < 1:
        print("error: --bins must be >= 1", file=sys.stderr)
        return 2
    values, skipped = load_latencies(args.files, args.field)
    if not values:
        print(f"error: no numeric {args.field!r} values in "
              f"{len(args.files)} file(s) ({skipped} skipped)", file=sys.stderr)
        return 2
    scale = 1000.0 if args.unit == "ms" else 1.0
    summary = summarize([v * scale for v in values],
                        args.percentiles, args.bins)
    if args.format == "json":
        summary["skipped"] = skipped
        summary["unit"] = args.unit
        text = json.dumps(summary, indent=2) + "\n"
    elif args.format == "svg":
        text = render_svg(summary, args.unit)
    else:
        text = render_ascii(summary, args.unit, args.width)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
