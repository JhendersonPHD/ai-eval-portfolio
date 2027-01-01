#!/usr/bin/env python3
"""Expected calibration curve (reliability diagram) SVG.

Input CSV with predicted probability and binary outcome (defaults:
p/probability, outcome/label; aliases auto-detected, override with
--prob/--outcome). Equal-width bins over [0,1] (--bins, default 10):
each bin plots mean predicted vs observed frequency, with bin count
as a light bar and in the point tooltip. Perfect-calibration diagonal
included. Also reports ECE. --output writes the SVG; --json prints
the bin table instead. Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse, csv, html, io, json, math, sys
from pathlib import Path

SCHEMA = "l3-portfolio/cal-curve/v1"
PROB_ALIASES = ("p", "prob", "probability", "forecast", "pred", "confidence")
OUT_ALIASES = ("outcome", "label", "y", "truth", "event", "correct")
W, H, ML, MR, MT, MB = 900, 520, 70, 20, 50, 70


class InputError(ValueError):
    pass


def _pick(fieldnames, aliases, flag):
    for a in aliases:
        if a in fieldnames:
            return a
    raise InputError(f"no column for {flag} (looked for {'/'.join(aliases)})")


def ingest(text, prob=None, outcome=None):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise InputError("empty CSV")
    pk = prob or _pick(reader.fieldnames, PROB_ALIASES, "prob")
    ok = outcome or _pick(reader.fieldnames, OUT_ALIASES, "outcome")
    rows = []
    for ln, row in enumerate(reader, 2):
        if not any((v or "").strip() for v in row.values()):
            continue
        try:
            p = float(row.get(pk))
        except (TypeError, ValueError):
            raise InputError(f"line {ln}: {pk} not numeric: {row.get(pk)!r}")
        if not math.isfinite(p) or not 0.0 <= p <= 1.0:
            raise InputError(f"line {ln}: {pk} must be in [0,1], got {p!r}")
        v = (row.get(ok) or "").strip().lower()
        if v in ("1", "true", "yes", "pass", "positive"):
            y = 1.0
        elif v in ("0", "false", "no", "fail", "negative"):
            y = 0.0
        else:
            raise InputError(f"line {ln}: {ok} not binary: {row.get(ok)!r}")
        rows.append((p, y))
    if not rows:
        raise InputError("no data rows")
    return rows


def bin_rows(rows, bins):
    if bins < 1:
        raise InputError("--bins must be >= 1")
    width = 1.0 / bins
    buckets = [[] for _ in range(bins)]
    for p, y in rows:
        buckets[min(bins - 1, int(p / width))].append((p, y))
    out = []
    for i, bucket in enumerate(buckets):
        if not bucket:
            out.append({"bin": i, "lo": round(i * width, 12), "hi": round((i + 1) * width, 12),
                        "count": 0, "mean_predicted": None, "observed_frequency": None})
        else:
            out.append({"bin": i, "lo": round(i * width, 12), "hi": round((i + 1) * width, 12),
                        "count": len(bucket),
                        "mean_predicted": round(sum(p for p, _ in bucket) / len(bucket), 12),
                        "observed_frequency": round(sum(y for _, y in bucket) / len(bucket), 12)})
    ece = sum(b["count"] * abs(b["mean_predicted"] - b["observed_frequency"])
              for b in out if b["count"]) / len(rows)
    return out, round(ece, 12)


def compute(rows, bins=10):
    bins_out, ece = bin_rows(rows, bins)
    return {"schema": SCHEMA, "n": len(rows), "bins": bins, "ece": ece, "bin_table": bins_out}


def build_svg(result, title="Calibration curve (reliability diagram)"):
    plot_w, plot_h = W - ML - MR, H - MT - MB
    def x(v):
        return ML + plot_w * v
    def y(v):
        return MT + plot_h * (1 - v)
    max_count = max((b["count"] for b in result["bin_table"]), default=0) or 1
    desc = (f"Reliability diagram for {result['n']} predictions in {result['bins']} bins. "
            f"ECE={result['ece']}. Points plot mean predicted vs observed frequency; "
            f"bar height is bin count; diagonal is perfect calibration.")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'role="img" aria-labelledby="cc-title cc-desc">',
           f'<title id="cc-title">{html.escape(title)}</title>',
           f'<desc id="cc-desc">{html.escape(desc)}</desc>',
           f'<text x="{ML}" y="28" font-size="16" font-weight="bold">{html.escape(title)}</text>',
           f'<line x1="{x(0):.2f}" y1="{y(0):.2f}" x2="{x(1):.2f}" y2="{y(1):.2f}" stroke="#94a3b8" stroke-dasharray="5 4"/>',
           f'<text x="{x(0.98):.2f}" y="{y(0.98):.2f}" font-size="11" fill="#64748b" text-anchor="end">perfect calibration</text>']
    for b in result["bin_table"]:
        if not b["count"]:
            continue
        bar_h = plot_h * b["count"] / max_count
        out.append(f'<rect x="{x(b["lo"]) + 1:.2f}" y="{MT + plot_h - bar_h:.2f}" '
                   f'width="{max(1.0, x(b["hi"]) - x(b["lo"]) - 2):.2f}" height="{bar_h:.2f}" fill="#dbeafe"/>')
        out.append(f'<circle cx="{x(b["mean_predicted"]):.2f}" cy="{y(b["observed_frequency"]):.2f}" r="6" fill="#2563eb">'
                   f'<title>bin {b["lo"]:g}–{b["hi"]:g}: n={b["count"]}, mean predicted '
                   f'{b["mean_predicted"]:g}, observed {b["observed_frequency"]:g}</title></circle>')
        out.append(f'<text x="{x(b["mean_predicted"]):.2f}" y="{y(b["observed_frequency"]) - 9:.2f}" '
                   f'font-size="11" text-anchor="middle">n={b["count"]}</text>')
    out.append(f'<line x1="{ML}" y1="{MT + plot_h}" x2="{W - MR}" y2="{MT + plot_h}" stroke="#333"/>')
    out.append(f'<line x1="{ML}" y1="{MT}" x2="{ML}" y2="{MT + plot_h}" stroke="#333"/>')
    for v in (0.0, 0.5, 1.0):
        out.append(f'<text x="{x(v):.2f}" y="{MT + plot_h + 18}" font-size="11" text-anchor="middle">{v:g}</text>')
        out.append(f'<text x="{ML - 8}" y="{y(v) + 4:.2f}" font-size="11" text-anchor="end">{v:g}</text>')
    out.append(f'<text x="{ML + plot_w / 2}" y="{H - 12}" font-size="12" text-anchor="middle">Mean predicted probability</text>')
    out.append(f'<text x="16" y="{MT + plot_h / 2}" font-size="12" text-anchor="middle" transform="rotate(-90 16 {MT + plot_h / 2})">Observed frequency</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV file, or '-' for stdin")
    ap.add_argument("--prob", help="probability column name")
    ap.add_argument("--outcome", help="outcome column name")
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--output", "-o", help="write SVG here (default: stdout)")
    ap.add_argument("--json", action="store_true", help="print bin table JSON instead of SVG")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        result = compute(ingest(text, args.prob, args.outcome), args.bins)
    except (InputError, OSError) as e:
        print(f"cal_curve_svg: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        svg = build_svg(result)
        Path(args.output).write_text(svg, encoding="utf-8") if args.output else sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
