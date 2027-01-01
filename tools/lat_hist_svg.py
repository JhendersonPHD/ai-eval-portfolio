#!/usr/bin/env python3
"""Latency histogram SVG: JSONL latency values -> accessible chart.

Input: JSONL / JSON array of {"latency_ms"|"latency"|"ms"|"duration_ms":
number} (bare numbers also accepted). Renders a standalone SVG with
role="img", title/desc, axis labels, per-bar count tooltips, and
dashed p50/p95/p99 markers (nearest-rank percentiles). Bins are
equal-width over [min, max]; --bins controls count (default 20).
Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse, html, json, math, sys
from pathlib import Path

SCHEMA = "l3-portfolio/lat-hist/v1"
KEYS = ("latency_ms", "latency", "ms", "duration_ms", "response_time_ms", "elapsed_ms")
W, H, ML, MR, MT, MB = 900, 520, 70, 20, 50, 70


class InputError(ValueError):
    pass


def ingest(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        rows = []
        for ln, line in enumerate(text.splitlines(), 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise InputError(f"line {ln}: bad JSON: {e}")
    else:
        rows = data.get("rows", data.get("data", data)) if isinstance(data, dict) else data
    if not isinstance(rows, list) or not rows:
        raise InputError("no records found")
    vals = []
    for i, r in enumerate(rows):
        v = None
        if isinstance(r, (int, float)) and not isinstance(r, bool):
            v = float(r)
        elif isinstance(r, dict):
            for k in KEYS:
                if k in r and r[k] is not None:
                    try:
                        v = float(r[k])
                    except (TypeError, ValueError):
                        raise InputError(f"record {i}: {k} not numeric: {r[k]!r}")
                    break
        if v is None:
            raise InputError(f"record {i}: no latency field ({'/'.join(KEYS)})")
        if not math.isfinite(v) or v < 0:
            raise InputError(f"record {i}: latency must be finite and >= 0, got {v!r}")
        vals.append(v)
    return vals


def percentile(sorted_vals, q):
    """Nearest-rank percentile (q in (0,100])."""
    idx = max(0, math.ceil(q / 100.0 * len(sorted_vals)) - 1)
    return sorted_vals[idx]


def histogram(vals, bins):
    lo, hi = min(vals), max(vals)
    if hi == lo:
        return [(lo, hi, len(vals))], lo, hi
    width = (hi - lo) / bins
    counts = [0] * bins
    for v in vals:
        counts[min(bins - 1, int((v - lo) / width))] += 1
    return [(lo + i * width, lo + (i + 1) * width, counts[i]) for i in range(bins)], lo, hi


def build_svg(vals, bins=20, title="Latency distribution"):
    if bins < 1:
        raise InputError("--bins must be >= 1")
    svals = sorted(vals)
    stats = {f"p{q}": percentile(svals, q) for q in (50, 95, 99)}
    hist, lo, hi = histogram(vals, bins)
    max_count = max(c for _, _, c in hist) or 1
    plot_w, plot_h = W - ML - MR, H - MT - MB
    def x(v):
        return ML + (plot_w * (v - lo) / (hi - lo) if hi > lo else plot_w / 2)
    def y(c):
        return MT + plot_h * (1 - c / max_count)
    desc = (f"Histogram of {len(vals)} latency values. Minimum {lo:g}, maximum {hi:g}. "
            f"p50={stats['p50']:g}, p95={stats['p95']:g}, p99={stats['p99']:g}.")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="lat-title lat-desc">',
           f'<title id="lat-title">{html.escape(title)}</title>',
           f'<desc id="lat-desc">{html.escape(desc)}</desc>',
           f'<text x="{ML}" y="28" font-size="16" font-weight="bold">{html.escape(title)}</text>']
    for edge, label in ((lo, f"{lo:g}"), (hi, f"{hi:g}")):
        out.append(f'<line x1="{x(edge):.2f}" y1="{MT}" x2="{x(edge):.2f}" y2="{MT + plot_h}" stroke="#333"/>')
    out.append(f'<line x1="{ML}" y1="{MT + plot_h}" x2="{W - MR}" y2="{MT + plot_h}" stroke="#333"/>')
    for edge, label in ((lo, f"{lo:g}"), (hi, f"{hi:g}")):
        out.append(f'<text x="{x(edge):.2f}" y="{MT + plot_h + 18}" font-size="11" text-anchor="middle">{label}</text>')
    out.append(f'<text x="{ML + plot_w / 2}" y="{H - 12}" font-size="12" text-anchor="middle">Latency (ms)</text>')
    out.append(f'<text x="16" y="{MT + plot_h / 2}" font-size="12" text-anchor="middle" transform="rotate(-90 16 {MT + plot_h / 2})">Count</text>')
    for i, (blo, bhi, count) in enumerate(hist):
        if count == 0:
            continue
        x0, x1 = x(blo), x(bhi)
        out.append(f'<rect x="{x0 + 1:.2f}" y="{y(count):.2f}" width="{max(1.0, x1 - x0 - 2):.2f}" '
                   f'height="{MT + plot_h - y(count):.2f}" fill="#2563eb">'
                   f'<title>{blo:g}–{bhi:g} ms: {count} samples</title></rect>')
    for q, label in (("p50", "p50"), ("p95", "p95"), ("p99", "p99")):
        out.append(f'<line x1="{x(stats[q]):.2f}" y1="{MT}" x2="{x(stats[q]):.2f}" y2="{MT + plot_h}" '
                   f'stroke="#dc2626" stroke-dasharray="6 4"/>')
        out.append(f'<text x="{x(stats[q]) + 4:.2f}" y="{MT + 14}" font-size="12" fill="#dc2626">{label} {stats[q]:g}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n", stats


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON/JSONL file, or '-' for stdin")
    ap.add_argument("--output", "-o", help="write SVG here (default: stdout)")
    ap.add_argument("--bins", type=int, default=20)
    ap.add_argument("--title", default="Latency distribution")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        svg, _stats = build_svg(ingest(text), args.bins, args.title)
    except (InputError, OSError) as e:
        print(f"lat_hist_svg: {e}", file=sys.stderr)
        return 2
    if args.output:
        Path(args.output).write_text(svg, encoding="utf-8")
    else:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
