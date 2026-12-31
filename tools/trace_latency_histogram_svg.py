#!/usr/bin/env python3
"""trace_latency_histogram_svg.py — accessible latency-histogram SVG generator CLI.

Pure-Python stdlib, offline, deterministic. Reads a JSONL roster of eval
trace rows (one latency observation per line) and renders ONE dark-theme
accessible SVG histogram: nice-step bins, direct count labels on every bar,
nearest-rank p50/p95/p99 marker lines, an optional SLO threshold line with
an over-budget readout, and a text alternative that states the distribution
in words.

Sibling of ``tools/trace_latency_waterfall_svg.py`` (per-trace span
waterfall) and ``tools/latency_boxplot_svg.py`` (per-series percentiles):
this one answers "where does the mass sit, and how fat is the tail?" for a
flat list of observations.

Input: JSONL, one record per line::

    {"latency_ms": 412.5, "trace": "agent-debate", "span": "plan"}

``latency_ms`` is required: a real finite number >= 0 (bool rejected).
``trace`` and ``span`` are optional strings, validated (a non-string value is
a ``bad_record``) but not rendered: the histogram aggregates over rows, so
row identity is lost by design. One row = one observation; the histogram is
over rows, never over aggregated traces.

Laws (all pinned by test_trace_latency_histogram_svg.py):
  - bin law: ``step = nice_step(max_ms / target_bins)`` where nice_step is
    the first of {1, 2, 2.5, 5, 10} x 10^k that is >= the argument, and 1
    when the argument is <= 0 (all-zero input). Bin ``i`` covers
    ``[i*step, (i+1)*step)``; ``n_bins = max(1, ceil(max_ms / step))``.
  - edge law: a value equal to ``max_ms`` lands in the LAST bin (the top
    edge is closed), never in a phantom bin past the axis.
  - percentile law (nearest-rank, the observability definition): sort
    values ascending; ``p_q`` index = ``ceil(q * n) - 1`` clamped to
    ``[0, n-1]``. ``n == 1`` -> p50 == p95 == p99 == that value.
  - SLO law: ``--slo MS`` draws one dashed vertical line labelled
    ``SLO MS ms`` plus ``over SLO: k of n (p%)`` as text; rows strictly
    greater than the threshold count as over (equal is within). A
    threshold past the axis end clamps to the last edge and its label
    gains ``(off scale)`` — the over-budget count stays exact.
  - label law: x-axis tick labels thin to ``ceil(n_bins / 12)`` stride so
    they never overprint; percentile labels closer than ``MARK_GAP`` px
    take the next free row above the plot, and a label within half a gap
    of a canvas edge anchors inward (``start``/``end``) so it never
    overhangs the viewBox.
  - violations (deterministically sorted by ``(kind, name)``):
      bad_json     name = str(line index)
      bad_record   latency_ms missing / non-numeric / bool / non-finite /
                   negative, or trace/span present but not a string;
                   name = trace when it is a string else str(line index)
      empty_input  zero valid rows
  - SVG: zero-external (no <script>, <image>, <link>, href/src, url());
    root ``role="img"`` + ``aria-labelledby`` resolving to ``<title>``/
    ``<desc>`` as the FIRST TWO children; every bar carries a ``<title>``
    with its range, count and share; counts are direct ``<text>`` above
    each bar (never colour alone); axis ticks are real text; determinism:
    same input -> byte-identical SVG, no timestamps, no network.
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.

CLI:
    python3 trace_latency_histogram_svg.py traces.jsonl --out hist.svg
    python3 trace_latency_histogram_svg.py traces.jsonl --json
    python3 trace_latency_histogram_svg.py traces.jsonl --slo 800 --bins 16
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/trace-latency-histogram/v1"

BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e6edf3"
MUTED = "#8b98a9"
BAR = "#5b9dff"
MARK = "#ffd166"
SLO = "#ff6b6b"

W = 760
ML = 68
MR = 24
# MT leaves room above the plot for up to three staggered percentile-label
# rows (y = MT-8, MT-22, MT-36) clear of the title/subtitle at y=30/50
MT = 108
PLOT_W = W - ML - MR
PLOT_H = 260
MB = 96
H = MT + PLOT_H + MB

NICE = (1.0, 2.0, 2.5, 5.0, 10.0)

# two percentile labels closer than this (px) stagger onto a second row
MARK_GAP = 74


# ------------------------------------------------------------------ helpers


def _esc(text: Any) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _num(value: float) -> str:
    """Compact deterministic number text (no trailing .0, no exponent)."""
    if value == int(value):
        return str(int(value))
    return f"{value:.4f}".rstrip("0").rstrip(".")


def _ms(value: float) -> str:
    return _num(round(float(value), 4))


def nice_step(raw: float) -> float:
    """First of {1,2,2.5,5,10} x 10^k that is >= raw; 1.0 when raw <= 0."""
    if raw <= 0:
        return 1.0
    exp = math.floor(math.log10(raw))
    base = 10.0 ** exp
    for mult in NICE:
        step = mult * base
        if step >= raw - 1e-12:
            return step
    return 10.0 * base


def percentile(sorted_values: List[float], q: float) -> float:
    """Nearest-rank percentile over an ascending list."""
    n = len(sorted_values)
    idx = max(0, min(n - 1, math.ceil(q * n) - 1))
    return sorted_values[idx]


def parse_rows(lines: List[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    """Return (valid rows, violations). Violations sorted by (kind, name)."""
    rows: List[Dict[str, Any]] = []
    violations: List[Dict[str, str]] = []
    for index, raw in enumerate(lines):
        if not raw.strip():
            continue
        try:
            rec = json.loads(raw)
        except (ValueError, TypeError):
            violations.append({"kind": "bad_json", "name": str(index),
                               "detail": "line is not valid JSON"})
            continue
        if not isinstance(rec, dict):
            violations.append({"kind": "bad_record", "name": str(index),
                               "detail": "row is not a JSON object"})
            continue
        trace = rec.get("trace")
        span = rec.get("span")
        name = trace if isinstance(trace, str) else str(index)
        raw_value = rec.get("latency_ms")
        problem = None
        latency = 0.0
        if raw_value is None:
            problem = "latency_ms missing"
        elif isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
            problem = "latency_ms is not a real number"
        else:
            latency = float(raw_value)
            if not math.isfinite(latency):
                problem = "latency_ms is not finite"
            elif latency < 0:
                problem = "latency_ms is negative"
            elif trace is not None and not isinstance(trace, str):
                problem = "trace is not a string"
            elif span is not None and not isinstance(span, str):
                problem = "span is not a string"
        if problem:
            violations.append({"kind": "bad_record", "name": name,
                               "detail": problem})
            continue
        rows.append({"latency_ms": latency,
                     "trace": trace if isinstance(trace, str) else "",
                     "span": span if isinstance(span, str) else "",
                     "line": index})
    if not rows:
        violations.append({"kind": "empty_input", "name": "",
                           "detail": "zero valid rows"})
    violations.sort(key=lambda v: (v["kind"], v["name"]))
    return rows, violations


def bin_values(values: List[float], target_bins: int) -> Dict[str, Any]:
    """Bin law + edge law. Returns step, n_bins, edges and per-bin rows."""
    max_ms = max(values)
    step = nice_step(max_ms / max(1, target_bins))
    n_bins = max(1, int(math.ceil(max_ms / step - 1e-12))) if max_ms > 0 else 1
    counts = [0] * n_bins
    for value in values:
        idx = int(math.floor(value / step + 1e-12))
        counts[min(idx, n_bins - 1)] += 1
    bins = []
    for i, count in enumerate(counts):
        low = i * step
        high = low + step
        bins.append({"index": i, "low_ms": low, "high_ms": high,
                     "count": count,
                     "share": count / len(values) if values else 0.0})
    return {"step_ms": step, "n_bins": n_bins, "bins": bins}


# ------------------------------------------------------------------ SVG


def _x(value: float, xmax: float) -> float:
    return ML + (value / xmax) * PLOT_W if xmax > 0 else ML


def build_svg(rows: List[Dict[str, Any]], *, title: str = "Eval trace latency histogram",
              target_bins: int = 12, slo_ms: Optional[float] = None) -> Tuple[str, Dict[str, Any]]:
    values = [r["latency_ms"] for r in rows]
    ordered = sorted(values)
    n = len(values)
    binned = bin_values(values, target_bins)
    step = binned["step_ms"]
    n_bins = binned["n_bins"]
    xmax = step * n_bins
    max_count = max(b["count"] for b in binned["bins"])
    ystep = nice_step(max_count / 4.0)
    ymax = max(ystep, math.ceil(max_count / ystep) * ystep)

    p50 = percentile(ordered, 0.50)
    p95 = percentile(ordered, 0.95)
    p99 = percentile(ordered, 0.99)
    over = sum(1 for v in values if slo_ms is not None and v > slo_ms)

    out: List[str] = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
               f'width="{W}" height="{H}" role="img" '
               f'aria-labelledby="tlh-title tlh-desc">')
    out.append(f'<title id="tlh-title">{_esc(title)}</title>')
    desc = (f"Histogram of {n} latency observations in {_ms(min(values))} to "
            f"{_ms(max(values))} ms across {n_bins} bins of {_ms(step)} ms. "
            f"p50 {_ms(p50)} ms, p95 {_ms(p95)} ms, p99 {_ms(p99)} ms.")
    if slo_ms is not None:
        desc += (f" SLO {_ms(slo_ms)} ms: {over} of {n} observations over "
                 f"budget.")
    out.append(f'<desc id="tlh-desc">{_esc(desc)}</desc>')
    out.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="{BG}"/>')
    out.append(f'<rect x="{ML}" y="{MT}" width="{PLOT_W}" height="{PLOT_H}" '
               f'fill="{PANEL}"/>')
    out.append(f'<text x="{ML}" y="30" fill="{TEXT}" font-size="16" '
               f'font-family="system-ui, sans-serif">{_esc(title)}</text>')
    out.append(f'<text x="{ML}" y="50" fill="{MUTED}" font-size="12" '
               f'font-family="system-ui, sans-serif">n = {n} · p50 {_ms(p50)} ms · '
               f'p95 {_ms(p95)} ms · p99 {_ms(p99)} ms · max {_ms(max(values))} ms'
               f'</text>')

    # y gridlines + tick labels
    tick = 0.0
    while tick <= ymax + 1e-9:
        y = MT + PLOT_H - (tick / ymax) * PLOT_H if ymax > 0 else MT + PLOT_H
        out.append(f'<line x1="{ML}" y1="{_num(round(y, 2))}" x2="{ML + PLOT_W}" '
                   f'y2="{_num(round(y, 2))}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{ML - 8}" y="{_num(round(y + 4, 2))}" fill="{MUTED}" '
                   f'font-size="11" text-anchor="end" '
                   f'font-family="system-ui, sans-serif">{_num(tick)}</text>')
        tick += ystep

    # bars + direct count labels
    bin_w = PLOT_W / n_bins
    for b in binned["bins"]:
        bx = ML + b["index"] * bin_w
        bh = (b["count"] / ymax) * PLOT_H if ymax > 0 else 0
        by = MT + PLOT_H - bh
        width = max(1, int(round(bin_w)) - 2)
        tip = (f'{_ms(b["low_ms"])}–{_ms(b["high_ms"])} ms: {b["count"]} of {n} '
               f'({b["share"] * 100:.1f}%)')
        out.append(f'<g class="tlh-bar"><title>{_esc(tip)}</title>'
                   f'<rect x="{_num(round(bx + 1, 2))}" y="{_num(round(by, 2))}" '
                   f'width="{width}" height="{_num(round(bh, 2))}" fill="{BAR}" '
                   f'rx="2"/></g>')
        out.append(f'<text x="{_num(round(bx + bin_w / 2, 2))}" '
                   f'y="{_num(round(by - 6, 2))}" fill="{TEXT}" font-size="11" '
                   f'text-anchor="middle" font-family="system-ui, sans-serif">'
                   f'{b["count"]}</text>')

    # x axis ticks at every bin edge; labels thin out so they never overlap
    stride = max(1, math.ceil(n_bins / 12))
    for i in range(n_bins + 1):
        edge = i * step
        x = _x(edge, xmax)
        out.append(f'<line x1="{_num(round(x, 2))}" y1="{MT + PLOT_H}" '
                   f'x2="{_num(round(x, 2))}" y2="{MT + PLOT_H + 5}" '
                   f'stroke="{MUTED}" stroke-width="1"/>')
        if i % stride and i != n_bins:
            continue
        out.append(f'<text x="{_num(round(x, 2))}" y="{MT + PLOT_H + 19}" '
                   f'fill="{MUTED}" font-size="11" text-anchor="middle" '
                   f'font-family="system-ui, sans-serif">{_ms(edge)}</text>')
    out.append(f'<text x="{ML + PLOT_W / 2}" y="{MT + PLOT_H + 38}" fill="{MUTED}" '
               f'font-size="12" text-anchor="middle" '
               f'font-family="system-ui, sans-serif">latency (ms)</text>')
    out.append(f'<text x="18" y="{MT + PLOT_H / 2}" fill="{MUTED}" font-size="12" '
               f'text-anchor="middle" font-family="system-ui, sans-serif" '
               f'transform="rotate(-90 18 {MT + PLOT_H / 2})">observations</text>')

    # percentile markers (direct text labels, never colour alone); a label that
    # would collide with a neighbour takes the next free row, and a label near
    # a canvas edge anchors inward so it never overhangs the viewBox
    tier_last_x: List[float] = []
    for label, value in (("p50", p50), ("p95", p95), ("p99", p99)):
        x = _x(value, xmax)
        tier = 0
        while tier < len(tier_last_x) and x - tier_last_x[tier] < MARK_GAP:
            tier += 1
        if tier == len(tier_last_x):
            tier_last_x.append(x)
        else:
            tier_last_x[tier] = x
        anchor = "middle"
        if x > ML + PLOT_W - MARK_GAP / 2:
            anchor = "end"
        elif x < ML + MARK_GAP / 2:
            anchor = "start"
        out.append(f'<line x1="{_num(round(x, 2))}" y1="{MT}" '
                   f'x2="{_num(round(x, 2))}" y2="{MT + PLOT_H}" '
                   f'stroke="{MARK}" stroke-width="1" stroke-dasharray="4 3"/>')
        out.append(f'<text x="{_num(round(x, 2))}" y="{MT - 8 - 14 * tier}" '
                   f'fill="{MARK}" font-size="11" text-anchor="{anchor}" '
                   f'font-family="system-ui, sans-serif">{label} {_ms(value)}</text>')

    if slo_ms is not None:
        off_scale = slo_ms > xmax
        x = _x(min(slo_ms, xmax), xmax)
        out.append(f'<line x1="{_num(round(x, 2))}" y1="{MT}" '
                   f'x2="{_num(round(x, 2))}" y2="{MT + PLOT_H}" '
                   f'stroke="{SLO}" stroke-width="2" stroke-dasharray="6 3"/>')
        slo_label = f'SLO {_ms(slo_ms)} ms' + (' (off scale)' if off_scale else '')
        out.append(f'<text x="{_num(round(x, 2))}" y="{MT + PLOT_H + 56}" '
                   f'fill="{SLO}" font-size="11" text-anchor="end" '
                   f'font-family="system-ui, sans-serif">{slo_label}</text>')
        share = (over / n * 100) if n else 0.0
        out.append(f'<text x="{ML}" y="{MT + PLOT_H + 76}" fill="{TEXT}" '
                   f'font-size="12" font-family="system-ui, sans-serif">'
                   f'over SLO: {over} of {n} ({share:.1f}%)</text>')
    else:
        out.append(f'<text x="{ML}" y="{MT + PLOT_H + 76}" fill="{MUTED}" '
                   f'font-size="12" font-family="system-ui, sans-serif">'
                   f'bins: {_ms(step)} ms each · counts are direct labels; '
                   f'p50/p95/p99 are nearest-rank</text>')

    out.append("</svg>")
    svg = "\n".join(out) + "\n"

    envelope = {
        "schema": SCHEMA,
        "title": title,
        "summary": {
            "n": n,
            "min_ms": min(values),
            "max_ms": max(values),
            "p50_ms": p50,
            "p95_ms": p95,
            "p99_ms": p99,
            "step_ms": step,
            "n_bins": n_bins,
            "slo_ms": slo_ms,
            "over_slo": over if slo_ms is not None else None,
        },
        "bins": binned["bins"],
        "violations": [],
    }
    return svg, envelope


def build_report(lines: List[str], title: str = "Eval trace latency histogram",
                 target_bins: int = 12, slo_ms: Optional[float] = None
                 ) -> Tuple[str, List[Dict[str, str]], Dict[str, Any], int]:
    rows, violations = parse_rows(lines)
    if violations and not rows:
        return "", violations, {"schema": SCHEMA, "title": title,
                                "summary": None, "bins": [],
                                "violations": violations}, 2
    svg, envelope = build_svg(rows, title=title, target_bins=target_bins,
                              slo_ms=slo_ms)
    envelope["violations"] = violations
    return svg, violations, envelope, (2 if violations else 0)


# ------------------------------------------------------------------ CLI


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", nargs="?", type=Path, default=None,
                    help="JSONL of {latency_ms, trace?, span?}")
    ap.add_argument("--out", type=Path, default=None,
                    help="write SVG here (default: stdout)")
    ap.add_argument("--summary-out", type=Path, default=None,
                    help="envelope JSON path (default: next to --out)")
    ap.add_argument("--title", default="Eval trace latency histogram")
    ap.add_argument("--bins", type=int, default=12,
                    help="target bin count (nice step chosen from it)")
    ap.add_argument("--slo", type=float, default=None,
                    help="SLO threshold in ms; draws a line + over-budget count")
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON to stdout")
    args = ap.parse_args(argv)
    input_path: Optional[Path] = args.input
    if input_path is None:
        print("error: input JSONL required", file=sys.stderr)
        return 1
    if args.bins < 1:
        print("error: --bins must be >= 1", file=sys.stderr)
        return 1
    if args.slo is not None and (not math.isfinite(args.slo) or args.slo < 0):
        print("error: --slo must be a finite number >= 0", file=sys.stderr)
        return 1
    try:
        lines = input_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    svg, violations, envelope, rc = build_report(lines, args.title, args.bins,
                                                args.slo)
    if svg:
        try:
            if args.out is not None:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(svg, encoding="utf-8")
                summary_out = args.summary_out or args.out.with_suffix(".json")
                summary_out.write_text(json.dumps(envelope, indent=2) + "\n",
                                       encoding="utf-8")
            elif not args.json:
                sys.stdout.write(svg)
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    if args.json:
        print(json.dumps(envelope, indent=2))
    if rc == 2:
        kinds = sorted({v["kind"] for v in violations})
        print(f"violations: {len(violations)} ({', '.join(kinds)})",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
