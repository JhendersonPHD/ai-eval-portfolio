#!/usr/bin/env python3
"""Wave 186 — trace-latency percentile waterfall SVG generator CLI.

Pure-Python stdlib, offline, deterministic. Converts a JSONL roster of
multi-span agent trace timings into a compact dark-theme accessible SVG
waterfall chart (one row per trace, span bars positioned at real start
offsets) with p50/p95 vertical marker lines and labels.

Input: JSONL, one record per line:
  {"trace": str, "span": str, "start_ms": number >= 0,
   "dur_ms": number >= 0}

Trace law (deterministic):
  - trace total_ms = max(start_ms + dur_ms) over its spans (the trace
    ends when its last span ends; gaps between spans are preserved, not
    closed -- a waterfall shows real offsets, cf. gantt charts).
  - traces are ordered by total_ms DESC, name ASC (slowest on top, the
    observability convention; ties broken deterministically).
  - a trace whose records all violate is dropped; a trace with at least
    one good record keeps only its good spans.

Percentile law (nearest-rank, the standard observability definition):
  - sort trace totals ascending; p50 index = ceil(0.50 * n) - 1,
    p95 index = ceil(0.95 * n) - 1, clamped to [0, n - 1].
  - n == 1 -> p50 == p95 == that total. Percentiles are computed over
    trace totals (one value per trace), never over spans.

Violations (deterministic (kind, name) sort):
  bad_json (name = str(line index)), bad_record (trace/span missing or
  not a string, start_ms/dur_ms missing, non-numeric, bool, or negative;
  name = trace field when a string else str(line index)), empty_input.

SVG laws:
  - zero-external: no href/src/http references outside the xmlns; no
    <script>.
  - role="img" + aria-labelledby; <title> and <desc> are the first two
    children (text alternative); desc states n, p50, p95, max in words.
  - p50/p95 dashed vertical lines with direct text labels ("p50 = Xms");
    span bars carry <title> tooltips "trace / span: a..b ms (d ms)";
    span palette cycles; legend lists span names with swatches; in-SVG
    summary text (never colour alone).
  - x scale: common linear axis 0..max_total_ms; integer crisp geometry
    (round()); height grows with trace count (compact); deterministic:
    no timestamps, no hashes, input order otherwise preserved.

Envelope: schema l3-portfolio/trace-latency-waterfall/v1 with title,
summary (n_traces/p50_ms/p95_ms/max_ms), traces_detail rows
(trace/total_ms/n_spans/spans), violations.
CLI rc: 0 clean, 2 violations, 1 main failure (missing file, write
failure).

Usage:
  python3 trace_latency_waterfall_svg.py traces.jsonl --out wf.svg
  python3 trace_latency_waterfall_svg.py traces.jsonl --json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "trace-latency-waterfall"
SCHEMA = "l3-portfolio/trace-latency-waterfall/v1"

BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"
WARN = "#f0a35c"
# span palette (cycles); distinct hues on the dark panel
PALETTE = ("#5b9dff", "#34d399", "#f0a35c", "#c084fc", "#f472b6",
           "#38bdf8", "#a3e635", "#fb923c")

W = 880
ML, MR, MT, MB = 150, 40, 64, 84  # margins (wide left label gutter)
ROW_H = 34
PLOT_BOTTOM_PAD = 30  # space for summary text inside the bottom margin


def _num(v: object) -> float | None:
    """Finite non-negative number or None (bool rejected)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    if math.isnan(f) or math.isinf(f) or f < 0.0:
        return None
    return f


def parse_records(lines: list[str]) -> tuple[list[dict], list[dict]]:
    """(good records, violations). bad_json names = line index."""
    good: list[dict] = []
    viol: list[dict] = []
    for i, raw in enumerate(lines):
        raw = raw.strip()
        if not raw:
            continue
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError:
            viol.append({"kind": "bad_json", "name": str(i),
                         "detail": "line is not valid JSON"})
            continue
        if not isinstance(rec, dict):
            viol.append({"kind": "bad_json", "name": str(i),
                         "detail": "line is not a JSON object"})
            continue
        trace, span = rec.get("trace"), rec.get("span")
        name = trace if isinstance(trace, str) else str(i)
        bad = None
        if not isinstance(trace, str) or not trace.strip():
            bad = "trace missing or not a string"
        elif not isinstance(span, str) or not span.strip():
            bad = "span missing or not a string"
        else:
            start = _num(rec.get("start_ms"))
            dur = _num(rec.get("dur_ms"))
            if start is None:
                bad = "start_ms missing, non-numeric, bool, or negative"
            elif dur is None:
                bad = "dur_ms missing, non-numeric, bool, or negative"
        if bad is not None:
            viol.append({"kind": "bad_record", "name": name,
                         "detail": bad})
            continue
        good.append({"trace": trace, "span": span,
                     "start_ms": start, "dur_ms": dur,
                     "end_ms": start + dur})
    if not good and not viol:
        viol.append({"kind": "empty_input", "name": "",
                     "detail": "no records in input"})
    viol.sort(key=lambda v: (v["kind"], v["name"]))
    return good, viol


def trace_totals(records: list[dict]) -> list[dict]:
    """Aggregate spans into ordered trace rows (total desc, name asc)."""
    by_trace: dict[str, list[dict]] = {}
    for r in records:
        by_trace.setdefault(r["trace"], []).append(r)
    rows = []
    for trace, spans in by_trace.items():
        spans = sorted(spans, key=lambda s: (s["start_ms"], s["span"]))
        rows.append({
            "trace": trace,
            "total_ms": max(s["end_ms"] for s in spans),
            "n_spans": len(spans),
            "spans": [{"span": s["span"], "start_ms": s["start_ms"],
                       "dur_ms": s["dur_ms"], "end_ms": s["end_ms"]}
                      for s in spans],
        })
    rows.sort(key=lambda t: (-t["total_ms"], t["trace"]))
    return rows


def percentile_nearest_rank(sorted_asc: list[float], p: float) -> float:
    """Nearest-rank percentile: ceil(p*n)-th smallest (clamped)."""
    n = len(sorted_asc)
    if n == 0:
        return 0.0
    idx = math.ceil(p * n) - 1
    idx = max(0, min(idx, n - 1))
    return sorted_asc[idx]


def build_report(lines: list[str], title: str) -> tuple[str, list[dict],
                                                          dict, int]:
    """(svg_text, violations, envelope, rc). rc 0 clean, 2 violations."""
    good, viol = parse_records(lines)
    traces = trace_totals(good)
    totals_sorted = sorted(t["total_ms"] for t in traces)
    summary = {
        "n_traces": len(traces),
        "p50_ms": percentile_nearest_rank(totals_sorted, 0.50),
        "p95_ms": percentile_nearest_rank(totals_sorted, 0.95),
        "max_ms": totals_sorted[-1] if totals_sorted else 0.0,
    }
    env = {"schema": SCHEMA, "title": title, "summary": summary,
           "traces_detail": traces, "violations": viol}
    svg = render_svg(env)
    rc = 2 if viol else 0
    return svg, viol, env, rc


# ------------------------------------------------------------------ SVG


def _esc(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _ms(v: float) -> str:
    """Integer-ms display law."""
    return f"{round(v)}"


def render_svg(env: dict) -> str:
    traces: list[dict] = env["traces_detail"]
    s: dict = env["summary"]
    title = _esc(env["title"])
    n = len(traces)
    plot_h = max(n, 1) * ROW_H
    h = MT + plot_h + MB
    scale_max = max(s["max_ms"], 1.0)
    pw = W - ML - MR

    def _x(v: float) -> int:
        return round(ML + (v / scale_max) * pw)

    # span -> color assignment by first-appearance order of span names
    span_names: list[str] = []
    for t in traces:
        for sp in t["spans"]:
            if sp["span"] not in span_names:
                span_names.append(sp["span"])
    color_of = {name: PALETTE[i % len(PALETTE)]
                for i, name in enumerate(span_names)}

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
        f'viewBox="0 0 {W} {h}" role="img" '
        f'aria-labelledby="tw-title tw-desc">',
        f'<title id="tw-title">{title}</title>',
        '<desc id="tw-desc">Waterfall chart of agent trace latencies: one '
        f'row per trace, span bars positioned at real start offsets on a '
        f'milliseconds axis. {s["n_traces"]} traces; median trace latency '
        f'{_ms(s["p50_ms"])} milliseconds; 95th percentile '
        f'{_ms(s["p95_ms"])} milliseconds; slowest '
        f'{_ms(s["max_ms"])} milliseconds. Dashed vertical lines mark p50 '
        'and p95.</desc>',
        f'<rect width="{W}" height="{h}" fill="{BG}"/>',
    ]
    # header
    out.append(f'<text x="{ML}" y="28" fill="{TEXT}" font-size="16" '
               f'font-weight="bold">{title}</text>')
    out.append(f'<text x="{ML}" y="46" fill="{MUTED}" font-size="12">'
               f'{s["n_traces"]} traces · p50 {_ms(s["p50_ms"])} ms · '
               f'p95 {_ms(s["p95_ms"])} ms · max {_ms(s["max_ms"])} ms'
               f'</text>')
    # plot panel
    plot_top = MT
    plot_bottom = MT + plot_h
    out.append(f'<rect x="{ML}" y="{plot_top}" width="{pw}" '
               f'height="{plot_h}" fill="{PANEL}" stroke="{GRID}"/>')
    # x grid + tick labels (5 ticks, 0..scale_max)
    for k in range(5):
        val = scale_max * k / 4
        gx = _x(val)
        out.append(f'<line x1="{gx}" y1="{plot_top}" x2="{gx}" '
                   f'y2="{plot_bottom}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{gx}" y="{plot_bottom + 18}" fill="{MUTED}" '
                   f'font-size="12" text-anchor="middle">'
                   f'{_ms(val)}</text>')
    out.append(f'<text x="{ML + pw // 2}" y="{plot_bottom + 36}" '
               f'fill="{MUTED}" font-size="12" text-anchor="middle">'
               f'milliseconds</text>')
    # trace rows: label + span bars
    for ri, t in enumerate(traces):
        ry = plot_top + ri * ROW_H
        out.append(f'<text x="{ML - 10}" y="{ry + ROW_H // 2 + 4}" '
                   f'fill="{TEXT}" font-size="12" text-anchor="end">'
                   f'{_esc(t["trace"])} <tspan fill="{MUTED}">'
                   f'({_ms(t["total_ms"])} ms)</tspan></text>')
        for sp in t["spans"]:
            bx = _x(sp["start_ms"])
            bw = max(_x(sp["start_ms"] + sp["dur_ms"]) - bx, 1)
            by = ry + 7
            bh = ROW_H - 14
            color = color_of[sp["span"]]
            tip = (f'{t["trace"]} / {sp["span"]}: {_ms(sp["start_ms"])}'
                   f'..{_ms(sp["end_ms"])} ms ({_ms(sp["dur_ms"])} ms)')
            out.append(
                f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" '
                f'fill="{color}" rx="2"><title>{_esc(tip)}</title></rect>')
    # p50 / p95 dashed markers + labels (drawn above bars)
    for p, color, label_y in ((s["p50_ms"], GOOD, plot_top - 6),
                              (s["p95_ms"], WARN, plot_top - 6)):
        mx = _x(p)
        out.append(f'<line x1="{mx}" y1="{plot_top}" x2="{mx}" '
                   f'y2="{plot_bottom}" stroke="{color}" stroke-width="2" '
                   f'stroke-dasharray="6 4"/>')
        anchor = "start" if mx < ML + pw - 90 else "end"
        dx = 5 if anchor == "start" else -5
        out.append(f'<text x="{mx + dx}" y="{label_y}" fill="{color}" '
                   f'font-size="12" text-anchor="{anchor}" '
                   f'font-weight="bold">p{"50" if color == GOOD else "95"}'
                   f' = {_ms(p)} ms</text>')
    # legend (span palette, first-appearance order)
    lx = ML
    ly = plot_bottom + 56
    for name in span_names:
        out.append(f'<rect x="{lx}" y="{ly - 9}" width="10" height="10" '
                   f'fill="{color_of[name]}" rx="2"/>')
        out.append(f'<text x="{lx + 14}" y="{ly}" fill="{MUTED}" '
                   f'font-size="11">{_esc(name)}</text>')
        lx += 14 + 7 * max(len(name), 1) + 24
    # in-SVG summary text (never colour alone)
    out.append(f'<text x="{ML}" y="{ly + 20}" fill="{MUTED}" '
               f'font-size="11">p50/p95 = nearest-rank percentiles of '
               f'trace totals ({_ms(s["p50_ms"])} / '
               f'{_ms(s["p95_ms"])} ms of {_ms(s["max_ms"])} ms max); '
               f'bar position = real span start offset</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", nargs="?", type=Path, default=None,
                    help="JSONL of {trace, span, start_ms, dur_ms}")
    ap.add_argument("--out", type=Path,
                    default=RUN_DIR / "trace_latency_waterfall.svg")
    ap.add_argument("--summary-out", type=Path, default=None,
                    help="envelope JSON path (default: next to --out)")
    ap.add_argument("--title", default="Agent trace latency waterfall")
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON to stdout")
    args = ap.parse_args(argv)
    if args.input is None:
        print("error: input JSONL required", file=sys.stderr)
        return 1
    try:
        lines = args.input.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    svg, viol, env, rc = build_report(lines, args.title)
    summary_out = args.summary_out or args.out.with_suffix(".json")
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(svg, encoding="utf-8")
        summary_out.write_text(json.dumps(env, indent=2) + "\n",
                               encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(env, indent=2))
    if rc == 2:
        kinds = sorted({v["kind"] for v in viol})
        print(f"violations: {len(viol)} ({', '.join(kinds)})",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
