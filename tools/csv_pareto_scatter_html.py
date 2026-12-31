#!/usr/bin/env python3
"""csv_pareto_scatter_html.py — CSV rows -> accessible dark-theme HTML
scatter-snippet of an x-axis (cost or latency) vs accuracy Pareto
frontier.

Pure stdlib (argparse, csv, html, io, json, math, sys, pathlib); no
external deps, no CDN: the snippet is a self-contained <figure> with an
inline <svg> (class-prefixed cps-*, <style> inside the svg, no
<script>, no <link>, no fetched resources). Wave 94
(neon_1_ci_portfolio); wave 106 added the cost axis mode (identical
laws, parameterised x column). Research anchors: MDN <figcaption>
(developer.mozilla.org/en-US/docs/Web/HTML/Element/figcaption) + the
wave-91 runtime_accuracy_scatter geometry laws (5% span padding,
degenerate +-0.55, 5+5 ticks, cx-ascending / cy-inverted placement,
round-linejoin polyline, muted-before-accent).

LAWS
  Axis modes (--x-axis, default latency): "latency" -> column
    latency_ms, label "latency (ms)", unit "ms", plain %g ticks, title
    "Model latency vs accuracy — Pareto frontier"; "cost" -> column
    cost_usd_per_1k, label "cost (USD per 1k tasks)", unit "/1k",
    MONEY ticks ("$0.12") and money point titles ("$0.12/1k"), title
    "Model cost vs accuracy — Pareto frontier". Everything else is
    identical in both modes.
  Input CSV: UTF-8 (utf-8-sig; BOM tolerated). First row is the header
    and must contain EXACTLY {model, <x column>, accuracy_pct} —
    order-insensitive, case-insensitive, whitespace-stripped. Data
    rows: model = non-empty string (exact-duplicate model names
    rejected); x = plain float >= 0 AND finite (inf/nan rejected);
    accuracy_pct = plain float in [0, 100]. Any violation -> rc 1 with
    a stderr reason carrying the 1-based DATA row number. Header-only
    CSV is VALID: empty scatter, rc 0. A free tier (x == 0) is legal.
  Pareto frontier (x <= and accuracy >=, one strict — a model with an
    IDENTICAL duplicate both sit ON the frontier):
    frontier = models nothing dominates; dominated = the rest.
  Geometry: x = the axis column, y = accuracy. Axis span padded 5% per
    side; a degenerate span (max == min) gets +-0.5 then 5% of the new
    span (net +-0.55). Plot box 800x500 default (--width/--height),
    margins L70 R24 T36 B56. Five x-ticks then five y-ticks; axis
    labels per mode, "accuracy (%)" always (y rotated). Circles r=6
    with per-point <title> "NAME: <x value>, A% acc". DOMINATED points
    (class cps-pt-dom, muted #8b949e) render FIRST, frontier points
    (cps-pt-front, accent #58a6ff) after — muted before accent. A
    polyline through frontier points sorted by x ascending (cps-line,
    accent, stroke-width 2, fill none, stroke-linejoin round) renders
    only when >= 2 frontier points.
  Snippet document: <figure class="cps-wrap"> with <figcaption>
    "{title} — N models · Pareto frontier: a, b, c" (or "none") and
    "· dominated: D"; <svg role="img" aria-label="..."> with a root
    <title>; class names prefixed cps- so an embedding page is not
    restyled by accident. All text XML/HTML-escaped.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered (stdout snippet, or --out FILE); rc 1 usage/IO/
    CSV-law violations; rc 2 argparse. --json prints the payload
    {csv, x_axis, x_column, x_label, n_models, n_frontier,
    n_dominated, frontier[], dominated[], frontier_segments[],
    models[{model, <x column>, accuracy_pct, on_frontier}]}.
    frontier_segments = the marginal x price of accuracy ALONG the
    frontier: consecutive frontier points x-ascending, each {from,
    to, d_x, d_accuracy_pct, x_per_accuracy_point};
    x_per_accuracy_point is None when the segment gains no accuracy
    (e.g. identical duplicates, which both sit on the frontier).
    --title overrides the figure title (default: the axis mode's).

Usage:
  csv_pareto_scatter_html.py data.csv [--x-axis latency|cost]
      [--out snippet.html] [--title T] [--width 800] [--height 500]
      [--json]
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import math
import sys
from pathlib import Path

X_AXES: dict[str, dict] = {
    "latency": {
        "column": "latency_ms",
        "label": "latency (ms)",
        "aria": "latency in milliseconds on the x axis",
        "unit": "ms",
        "money": False,
        "title": "Model latency vs accuracy — Pareto frontier",
    },
    "cost": {
        "column": "cost_usd_per_1k",
        "label": "cost (USD per 1k tasks)",
        "aria": "cost in US dollars per 1,000 tasks on the x axis",
        "unit": "/1k",
        "money": True,
        "title": "Model cost vs accuracy — Pareto frontier",
    },
}
DEFAULT_X_AXIS = "latency"
DEFAULT_TITLE = X_AXES[DEFAULT_X_AXIS]["title"]
ML, MR, MT, MB = 70, 24, 36, 56          # plot margins
C_FRONT = "#58a6ff"                        # accent (frontier)
C_DOM = "#8b949e"                          # muted (dominated)


def required_cols(x_axis: str = DEFAULT_X_AXIS) -> set[str]:
    """Exact header column set for an axis mode (law)."""
    return {"model", X_AXES[x_axis]["column"], "accuracy_pct"}


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _fmt(v: float) -> str:
    return f"{v:g}"


def _fmt_x(v: float, spec: dict) -> str:
    """x value as text: money modes prefix '$' with no space (law)."""
    return f"${_fmt(v)}" if spec["money"] else _fmt(v)


# ----------------------------------------------------------------- input
def read_csv(path: Path,
             x_axis: str = DEFAULT_X_AXIS) -> tuple[list[dict], list[str]]:
    """-> (rows, errors). rows: [{model, <x column>, accuracy_pct}] in
    file order; errors: rc-1 reasons (CSV-law violations)."""
    spec = X_AXES[x_axis]
    xcol = spec["column"]
    required = required_cols(x_axis)
    if not path.is_file():
        return [], [f"{path}: not a file"]
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        return [], [f"{path}: non-UTF-8 ({exc})"]
    rows_iter = iter(csv.reader(io.StringIO(raw)))
    try:
        header = next(rows_iter)
    except StopIteration:
        return [], [f"{path}: empty CSV (no header row)"]
    norm = [h.strip().lower() for h in header]
    if set(norm) != required or len(norm) != len(set(norm)):
        return [], [f"{path}: header must contain exactly "
                    f"{sorted(required)} (got {header})"]
    idx = {name: norm.index(name) for name in required}
    rows: list[dict] = []
    errors: list[str] = []
    seen: set[str] = set()
    for n, data_row in enumerate(rows_iter, start=1):
        def cell(col: str) -> str:
            i = idx[col]
            return data_row[i].strip() if i < len(data_row) else ""

        model = cell("model")
        if not model:
            errors.append(f"row {n}: empty model name")
            continue
        if model in seen:
            errors.append(f"row {n}: duplicate model {model!r}")
            continue
        bad: str | None = None
        xval: float | None = None
        acc: float | None = None
        try:
            xval = float(cell(xcol))
        except ValueError:
            bad = (f"row {n}: {xcol} "
                   f"{cell(xcol)!r} not a plain float")
        if bad is None and xval < 0:
            bad = f"row {n}: {xcol} {xval:g} < 0"
        if bad is None and not math.isfinite(xval):
            bad = f"row {n}: {xcol} {cell(xcol)!r} not finite"
        if bad is None:
            try:
                acc = float(cell("accuracy_pct"))
            except ValueError:
                bad = (f"row {n}: accuracy_pct "
                       f"{cell('accuracy_pct')!r} not a plain float")
        if bad is None and not (0.0 <= acc <= 100.0):
            bad = f"row {n}: accuracy_pct {acc:g} outside [0, 100]"
        if bad is not None:
            errors.append(bad)
            continue
        seen.add(model)
        rows.append({"model": model, xcol: xval, "accuracy_pct": acc})
    return rows, errors


# ------------------------------------------------------------- pareto law
def pareto(rows: list[dict],
           xcol: str = X_AXES[DEFAULT_X_AXIS]["column"],
           ) -> tuple[set[str], set[str]]:
    """-> (frontier, dominated) model-name sets. B dominates A when
    B.x <= A.x and B.accuracy >= A.accuracy with one strict; identical
    duplicates dominate each other, so BOTH sit on the frontier."""
    frontier: set[str] = set()
    for a in rows:
        dominated = False
        for b in rows:
            if a is b:
                continue
            if (b[xcol] <= a[xcol]
                    and b["accuracy_pct"] >= a["accuracy_pct"]
                    and (b[xcol] < a[xcol]
                         or b["accuracy_pct"] > a["accuracy_pct"])):
                dominated = True
                break
        if not dominated:
            frontier.add(a["model"])
    return frontier, {r["model"] for r in rows} - frontier


def frontier_segments(rows: list[dict], frontier: set[str], xcol: str,
                      ) -> list[dict]:
    """Marginal cost of accuracy ALONG the frontier (law): consecutive
    frontier points sorted x-ascending, then {from, to, d_x,
    d_accuracy_pct, x_per_accuracy_point}. x_per_accuracy_point is the
    extra x units bought per +1 accuracy point; None when the segment
    gains no accuracy (e.g. identical duplicates on the frontier)."""
    pts = sorted((r for r in rows if r["model"] in frontier),
                 key=lambda r: (r[xcol], r["model"]))
    segs: list[dict] = []
    for a, b in zip(pts, pts[1:]):
        dx = b[xcol] - a[xcol]
        da = b["accuracy_pct"] - a["accuracy_pct"]
        segs.append({"from": a["model"], "to": b["model"], "d_x": dx,
                     "d_accuracy_pct": da,
                     "x_per_accuracy_point": (dx / da) if da != 0 else None})
    return segs


# ------------------------------------------------------------- geometry
def _padded(lo: float, hi: float) -> tuple[float, float]:
    if hi > lo:
        pad = 0.05 * (hi - lo)
        return lo - pad, hi + pad
    lo, hi = lo - 0.5, hi + 0.5
    pad = 0.05 * (hi - lo)
    return lo - pad, hi + pad


def render(rows: list[dict], frontier: set[str], dominated: set[str],
           title: str, width: int, height: int,
           x_axis: str = DEFAULT_X_AXIS) -> str:
    spec = X_AXES[x_axis]
    xcol = spec["column"]
    plot_w = width - ML - MR
    plot_h = height - MT - MB
    xvals = [r[xcol] for r in rows]
    acc = [r["accuracy_pct"] for r in rows]
    if xvals:
        xmin, xmax = _padded(min(xvals), max(xvals))
        ymin, ymax = _padded(min(acc), max(acc))
    else:
        xmin, xmax, ymin, ymax = 0.0, 1.0, 0.0, 1.0

    def cx(v: float) -> float:
        return ML + (v - xmin) / (xmax - xmin) * plot_w

    def cy(v: float) -> float:
        return MT + (ymax - v) / (ymax - ymin) * plot_h

    def tick_vals(lo: float, hi: float) -> list[float]:
        return [lo + i * (hi - lo) / 4 for i in range(5)]

    out: list[str] = []
    fr_names = sorted(frontier)
    cap_tail = (f" — {len(rows)} models · Pareto frontier: "
                f"{', '.join(fr_names) if fr_names else 'none'}"
                f" · dominated: {len(dominated)}")
    aria = (f"{_esc(title)}.{cap_tail}. Scatter plot: {spec['aria']}, "
            f"accuracy percent on the y axis. Frontier models are "
            f"accent-coloured circles joined by a line; dominated models "
            f"are muted circles.")
    out.append('<figure class="cps-wrap">')
    out.append(f"<figcaption>{_esc(title)}{_esc(cap_tail)}</figcaption>")
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" width="{width}" '
        f'height="{height}" role="img" aria-label="{aria}">')
    out.append(f"<title>{_esc(title)}</title>")
    out.append(
        "<style>"
        ".cps-tick{fill:#8b949e;font:11px sans-serif}"
        ".cps-axis{stroke:#30363d;stroke-width:1}"
        ".cps-alabel{fill:#c9d1d9;font:12px sans-serif}"
        f".cps-pt-front{{fill:{C_FRONT}}}"
        f".cps-pt-dom{{fill:{C_DOM}}}"
        ".cps-line{fill:none;stroke:" + C_FRONT + ";stroke-width:2;"
        "stroke-linejoin:round}"
        "</style>")
    out.append(f'<line class="cps-axis" x1="{ML}" y1="{MT + plot_h}" '
               f'x2="{ML + plot_w}" y2="{MT + plot_h}"/>')
    out.append(f'<line class="cps-axis" x1="{ML}" y1="{MT}" '
               f'x2="{ML}" y2="{MT + plot_h}"/>')
    for v in tick_vals(xmin, xmax):        # x ticks FIRST (law)
        x = cx(v)
        out.append(f'<line class="cps-axis" x1="{x:.2f}" '
                   f'y1="{MT + plot_h}" x2="{x:.2f}" '
                   f'y2="{MT + plot_h + 5}"/>')
        out.append(f'<text class="cps-tick" x="{x:.2f}" '
                   f'y="{MT + plot_h + 18}" text-anchor="middle">'
                   f"{_esc(_fmt_x(v, spec))}</text>")
    for v in tick_vals(ymin, ymax):        # then y ticks
        y = cy(v)
        out.append(f'<line class="cps-axis" x1="{ML - 5}" y1="{y:.2f}" '
                   f'x2="{ML}" y2="{y:.2f}"/>')
        out.append(f'<text class="cps-tick" x="{ML - 9}" y="{y + 4:.2f}" '
                   f'text-anchor="end">{_esc(_fmt(v))}</text>')
    out.append(f'<text class="cps-alabel" x="{ML + plot_w / 2:.2f}" '
               f'y="{height - 12}" text-anchor="middle">'
               f"{_esc(spec['label'])}</text>")
    out.append(f'<text class="cps-alabel" transform="rotate(-90 16 '
               f'{MT + plot_h / 2:.2f})" x="16" y="{MT + plot_h / 2:.2f}" '
               f'text-anchor="middle">accuracy (%)</text>')

    def point_svg(r: dict, cls: str) -> str:
        val = _fmt_x(r[xcol], spec)
        val = val + spec["unit"] if spec["money"] else f"{val} {spec['unit']}"
        tip = (f"{_esc(r['model'])}: {_esc(val)}, "
               f"{_fmt(r['accuracy_pct'])}% acc")
        return (f'<circle class="{cls}" cx="{cx(r[xcol]):.2f}" '
                f'cy="{cy(r["accuracy_pct"]):.2f}" r="6">'
                f"<title>{tip}</title></circle>")

    dom_rows = sorted((r for r in rows if r["model"] in dominated),
                      key=lambda r: (r[xcol], r["model"]))
    front_rows = sorted((r for r in rows if r["model"] in frontier),
                        key=lambda r: (r[xcol], r["model"]))
    for r in dom_rows:                     # muted BEFORE accent (law)
        out.append(point_svg(r, "cps-pt-dom"))
    if len(front_rows) >= 2:               # polyline only with >= 2
        pts = " ".join(
            f"{cx(r[xcol]):.2f},{cy(r['accuracy_pct']):.2f}"
            for r in front_rows)           # x-ascending (law)
        out.append(f'<polyline class="cps-line" points="{pts}"/>')
    for r in front_rows:
        out.append(point_svg(r, "cps-pt-front"))
    out.append("</svg>")
    out.append("</figure>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv_file", type=Path)
    ap.add_argument("--x-axis", choices=sorted(X_AXES),
                    default=DEFAULT_X_AXIS,
                    help="x axis: latency_ms (default) or cost_usd_per_1k")
    ap.add_argument("--out", type=Path, default=None,
                    help="write the snippet here instead of stdout")
    ap.add_argument("--title", default=None,
                    help="figure title (default: the axis mode's title)")
    ap.add_argument("--width", type=int, default=800)
    ap.add_argument("--height", type=int, default=500)
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the snippet")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    spec = X_AXES[args.x_axis]
    xcol = spec["column"]
    title = args.title if args.title is not None else spec["title"]
    rows, errors = read_csv(args.csv_file, args.x_axis)
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    frontier, dominated = pareto(rows, xcol)
    if args.json:
        payload = {
            "csv": str(args.csv_file),
            "x_axis": args.x_axis,
            "x_column": xcol,
            "x_label": spec["label"],
            "n_models": len(rows),
            "n_frontier": len(frontier),
            "n_dominated": len(dominated),
            "frontier": sorted(frontier),
            "dominated": sorted(dominated),
            "frontier_segments": frontier_segments(rows, frontier, xcol),
            "models": [
                {"model": r["model"], xcol: r[xcol],
                 "accuracy_pct": r["accuracy_pct"],
                 "on_frontier": r["model"] in frontier}
                for r in rows
            ],
        }
        text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(rows, frontier, dominated, title,
                      args.width, args.height, args.x_axis)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
