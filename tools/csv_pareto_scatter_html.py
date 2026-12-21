#!/usr/bin/env python3
"""csv_pareto_scatter_html.py — CSV rows -> accessible dark-theme HTML
scatter-snippet of the latency-vs-accuracy Pareto frontier.

Pure stdlib (argparse, csv, html, io, json, sys, pathlib); no external
deps, no CDN: the snippet is a self-contained <figure> with an inline
<svg> (class-prefixed cps-*, <style> inside the svg, no <script>, no
<link>, no fetched resources). Wave 94 (neon_1_ci_portfolio); research
anchors: MDN <figcaption> (developer.mozilla.org/en-US/docs/Web/HTML/
Element/figcaption) + the wave-91 runtime_accuracy_scatter geometry
laws (5% span padding, degenerate +-0.55, 5+5 ticks, cx-ascending /
cy-inverted placement, round-linejoin polyline, muted-before-accent).

LAWS
  Input CSV: UTF-8 (utf-8-sig; BOM tolerated). First row is the header
    and must contain EXACTLY the columns {model, latency_ms,
    accuracy_pct} — order-insensitive, case-insensitive, whitespace-
    stripped. Data rows: model = non-empty string (exact-duplicate
    model names rejected); latency_ms = plain float >= 0;
    accuracy_pct = plain float in [0, 100]. Any violation -> rc 1 with
    a stderr reason carrying the 1-based DATA row number. Header-only
    CSV is VALID: empty scatter, rc 0.
  Pareto frontier (latency <= and accuracy >=, one strict — a model
    with an IDENTICAL duplicate both sit ON the frontier):
    frontier = models nothing dominates; dominated = the rest.
  Geometry: x = latency, y = accuracy. Axis span padded 5% per side;
    a degenerate span (max == min) gets +-0.5 then 5% of the new
    span (net +-0.55). Plot box 800x500 default (--width/--height),
    margins L70 R24 T36 B56. Five x-ticks then five y-ticks (labels
    %g), axis labels "latency (ms)" / "accuracy (%)" (y rotated).
    Circles r=6 with per-point <title> "NAME: L ms, A% acc" (%g).
    DOMINATED points (class cps-pt-dom, muted #8b949e) render FIRST,
    frontier points (cps-pt-front, accent #58a6ff) after — muted
    before accent. A polyline through frontier points sorted by
    latency ascending (cps-line, accent, stroke-width 2, fill none,
    stroke-linejoin round) renders only when >= 2 frontier points.
  Snippet document: <figure class="cps-wrap"> with <figcaption>
    "{title} — N models · Pareto frontier: a, b, c" (or "none") and
    "· dominated: D"; <svg role="img" aria-label="..."> with a root
    <title>; class names prefixed cps- so an embedding page is not
    restyled by accident. All text XML/HTML-escaped.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered (stdout snippet, or --out FILE); rc 1 usage/IO/
    CSV-law violations; rc 2 argparse. --json prints the payload
    {csv, n_models, n_frontier, n_dominated, frontier[], dominated[],
    models[{model, latency_ms, accuracy_pct, on_frontier}]}.
    --title overrides the figure title (default "Model latency vs
    accuracy — Pareto frontier").

Usage:
  csv_pareto_scatter.py data.csv [--out snippet.html] [--title T]
      [--width 800] [--height 500] [--json]
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import sys
from pathlib import Path

DEFAULT_TITLE = "Model latency vs accuracy — Pareto frontier"
REQUIRED_COLS = {"model", "latency_ms", "accuracy_pct"}
ML, MR, MT, MB = 70, 24, 36, 56          # plot margins
C_FRONT = "#58a6ff"                        # accent (frontier)
C_DOM = "#8b949e"                          # muted (dominated)


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _fmt(v: float) -> str:
    return f"{v:g}"


# ----------------------------------------------------------------- input
def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    """-> (rows, errors). rows: [{model, latency_ms, accuracy_pct}] in
    file order; errors: rc-1 reasons (CSV-law violations)."""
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
    if set(norm) != REQUIRED_COLS or len(norm) != len(set(norm)):
        return [], [f"{path}: header must contain exactly "
                    f"{sorted(REQUIRED_COLS)} (got {header})"]
    idx = {name: norm.index(name) for name in REQUIRED_COLS}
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
        lat: float | None = None
        acc: float | None = None
        try:
            lat = float(cell("latency_ms"))
        except ValueError:
            bad = (f"row {n}: latency_ms "
                   f"{cell('latency_ms')!r} not a plain float")
        if bad is None and lat < 0:
            bad = f"row {n}: latency_ms {lat:g} < 0"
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
        rows.append({"model": model, "latency_ms": lat, "accuracy_pct": acc})
    return rows, errors


# ------------------------------------------------------------- pareto law
def pareto(rows: list[dict]) -> tuple[set[str], set[str]]:
    """-> (frontier, dominated) model-name sets. B dominates A when
    B.latency <= A.latency and B.accuracy >= A.accuracy with one
    strict; identical duplicates dominate each other, so BOTH sit on
    the frontier."""
    frontier: set[str] = set()
    for a in rows:
        dominated = False
        for b in rows:
            if a is b:
                continue
            if (b["latency_ms"] <= a["latency_ms"]
                    and b["accuracy_pct"] >= a["accuracy_pct"]
                    and (b["latency_ms"] < a["latency_ms"]
                         or b["accuracy_pct"] > a["accuracy_pct"])):
                dominated = True
                break
        if not dominated:
            frontier.add(a["model"])
    return frontier, {r["model"] for r in rows} - frontier


# ------------------------------------------------------------- geometry
def _padded(lo: float, hi: float) -> tuple[float, float]:
    if hi > lo:
        pad = 0.05 * (hi - lo)
        return lo - pad, hi + pad
    lo, hi = lo - 0.5, hi + 0.5
    pad = 0.05 * (hi - lo)
    return lo - pad, hi + pad


def render(rows: list[dict], frontier: set[str], dominated: set[str],
           title: str, width: int, height: int) -> str:
    plot_w = width - ML - MR
    plot_h = height - MT - MB
    lat = [r["latency_ms"] for r in rows]
    acc = [r["accuracy_pct"] for r in rows]
    if lat:
        xmin, xmax = _padded(min(lat), max(lat))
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
    aria = (f"{_esc(title)}.{cap_tail}. Scatter plot: latency in "
            f"milliseconds on the x axis, accuracy percent on the y "
            f"axis. Frontier models are accent-coloured circles joined "
            f"by a line; dominated models are muted circles.")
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
                   f"{_fmt(v)}</text>")
    for v in tick_vals(ymin, ymax):        # then y ticks
        y = cy(v)
        out.append(f'<line class="cps-axis" x1="{ML - 5}" y1="{y:.2f}" '
                   f'x2="{ML}" y2="{y:.2f}"/>')
        out.append(f'<text class="cps-tick" x="{ML - 9}" y="{y + 4:.2f}" '
                   f'text-anchor="end">{_fmt(v)}</text>')
    out.append(f'<text class="cps-alabel" x="{ML + plot_w / 2:.2f}" '
               f'y="{height - 12}" text-anchor="middle">latency (ms)</text>')
    out.append(f'<text class="cps-alabel" transform="rotate(-90 16 '
               f'{MT + plot_h / 2:.2f})" x="16" y="{MT + plot_h / 2:.2f}" '
               f'text-anchor="middle">accuracy (%)</text>')

    def point_svg(r: dict, cls: str) -> str:
        tip = (f"{_esc(r['model'])}: {_fmt(r['latency_ms'])} ms, "
               f"{_fmt(r['accuracy_pct'])}% acc")
        return (f'<circle class="{cls}" cx="{cx(r["latency_ms"]):.2f}" '
                f'cy="{cy(r["accuracy_pct"]):.2f}" r="6">'
                f"<title>{tip}</title></circle>")

    dom_rows = sorted((r for r in rows if r["model"] in dominated),
                      key=lambda r: (r["latency_ms"], r["model"]))
    front_rows = sorted((r for r in rows if r["model"] in frontier),
                        key=lambda r: (r["latency_ms"], r["model"]))
    for r in dom_rows:                     # muted BEFORE accent (law)
        out.append(point_svg(r, "cps-pt-dom"))
    if len(front_rows) >= 2:               # polyline only with >= 2
        pts = " ".join(
            f"{cx(r['latency_ms']):.2f},{cy(r['accuracy_pct']):.2f}"
            for r in front_rows)           # latency-ascending (law)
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
    ap.add_argument("--out", type=Path, default=None,
                    help="write the snippet here instead of stdout")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--width", type=int, default=800)
    ap.add_argument("--height", type=int, default=500)
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the snippet")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    rows, errors = read_csv(args.csv_file)
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    frontier, dominated = pareto(rows)
    if args.json:
        payload = {
            "csv": str(args.csv_file),
            "n_models": len(rows),
            "n_frontier": len(frontier),
            "n_dominated": len(dominated),
            "frontier": sorted(frontier),
            "dominated": sorted(dominated),
            "models": [
                {"model": r["model"], "latency_ms": r["latency_ms"],
                 "accuracy_pct": r["accuracy_pct"],
                 "on_frontier": r["model"] in frontier}
                for r in rows
            ],
        }
        text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(rows, frontier, dominated, args.title,
                      args.width, args.height)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
