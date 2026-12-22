#!/usr/bin/env python3
"""Wave 180 (2026-12-21) — eval latency-percentiles box-plot SVG generator CLI (queue w2540-2).

Standalone, stdlib-only, offline, deterministic: reads an eval latency JSON
(series = one prompt variant / model / config, each with raw ``samples`` in ms
or precomputed ``p10/p25/p50/p75/p90``) and renders an accessible
dark-theme HORIZONTAL box-plot SVG — whiskers p10..p90, box p25..p75,
median p50 accent line, outlier dots for samples beyond the whiskers, nice
axis ticks. Self-contained: zero external assets at view time.

Accepted input schema (``l3-portfolio/latency-boxplot/v1``)::

    {
      "title": "optional page/figure title",
      "series": [
        {"name": "baseline", "samples": [120.5, 133.0, ...]},
        {"name": "cot", "p10": 90.0, "p25": 110.0, "p50": 130.0,
                          "p75": 160.0, "p90": 210.0}
      ]
    }

A bare top-level LIST is accepted as ``series``. Samples are floats >= 0
(bool rejected); with precomputed percentiles all five must be present,
finite, non-negative and monotonically non-decreasing.

Laws (all pinned by test_latency_boxplot_svg_pins.py):
  - Percentile law: linear interpolation on sorted samples (numpy
    "linear" method): pos = q/100 * (n-1), value interpolated between
    floor/ceil neighbors. [10,20,30,40] -> p10=13, p25=17.5, p50=25,
    p75=32.5, p90=37.
  - Violations (deterministically sorted by (kind, name)):
      bad_series          — series is not an object or lacks "name"
      non_numeric_sample  — sample is not a real number (bool rejected)
      empty_samples       — samples list present but empty
      unsorted_percentiles— precomputed percentiles missing/negative/
                            non-finite/out of order (p10<=p25<=...<=p90)
      empty_input         — zero valid series
  - Nice ticks: step = first of {1, 2, 2.5, 5, 10} x 10^k >= max/6;
    ticks run 0 .. ceil(max/step)*step; all-zero data falls back to
    step 1. Deterministic (pure function of the data max).
  - Geometry: x(v) = ML + v/xmax * plot_width with xmax = top tick;
    box x(p25) <= x(p50) <= x(p75); whisker caps at x(p10) and x(p90);
    one outlier circle per sample outside [p10, p90] (samples mode).
  - Accessibility: root <svg role="img"> + aria-labelledby resolving to
    <title id>/<desc id>; per-series <g> carries a <title> with the full
    percentile readout; axis ticks are real <text> labels; axis title
    "latency (ms)".
  - Zero-external law: NO <script>, <image>, <link>, xlink:href or url()
    anywhere (the xmlns namespace declaration is an identifier, not a
    fetch — allowed).
  - Dark theme: full-canvas background rect #0b0e14; text #e6edf3;
    box fill #164e63 / stroke #4cc9f0; median accent #ffd166; outliers
    #ff6b6b.
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.
  - JSON schema id: l3-portfolio/latency-boxplot/v1.

Search grounding (search_hub web 2026-12-21): opsresolve.com
"Latency percentiles: p50, p90, and p99 explained" + devopsarsenal.com
"P50 vs P90 vs P99: Why Your Average Response Time Is Lying to You" —
tail percentiles (not the mean) are the headline latency numbers for LLM
evals; box plot chosen over bar charts because it shows spread + outliers
per series in one row.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sys
from pathlib import Path

SCHEMA_ID = "l3-portfolio/latency-boxplot/v1"
PCTS = (10, 25, 50, 75, 90)

# dark-theme palette
BG = "#0b0e14"
FG = "#e6edf3"
MUTED = "#9fb3c8"
BOX_FILL = "#164e63"
BOX_STROKE = "#4cc9f0"
MEDIAN = "#ffd166"
OUTLIER = "#ff6b6b"
GRID = "#1f2937"

# geometry
WIDTH = 920
MARGIN_L = 170
MARGIN_R = 40
MARGIN_T = 64
MARGIN_B = 56
ROW_H = 64
BOX_H = 26
CAP_H = 18


# ---------------------------------------------------------------- parsing


def percentile_linear(sorted_vals: list[float], q: float) -> float | None:
    """Linear-interpolation percentile (numpy 'linear' method), q in [0,100]."""
    n = len(sorted_vals)
    if n == 0:
        return None
    if n == 1:
        return sorted_vals[0]
    pos = (q / 100.0) * (n - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def parse_series(payload: object) -> tuple[list[dict], list[str], list[dict]]:
    """Return (valid_series, order, violations).

    valid_series: [{"name", "percentiles": {q: v}, "outliers": [...]}] with
    percentiles always populated (computed from samples when raw).
    """
    violations: list[dict] = []
    if isinstance(payload, list):
        raw = payload
    elif isinstance(payload, dict):
        raw = payload.get("series")
        if raw is None:
            raw = []
        if not isinstance(raw, list):
            violations.append({"kind": "bad_series", "name": "",
                               "detail": "series is not a list"})
            raw = []
    else:
        violations.append({"kind": "bad_series", "name": "",
                           "detail": "top-level input is neither object nor list"})
        raw = []

    valid: list[dict] = []
    for rec in raw:
        if not isinstance(rec, dict) or not isinstance(rec.get("name"), str):
            violations.append({"kind": "bad_series",
                               "name": str(rec.get("name", "")) if isinstance(rec, dict) else "",
                               "detail": "series missing string name"})
            continue
        name = rec["name"]
        pre = {q: rec.get("p%d" % q) for q in PCTS}
        if all(v is not None for v in pre.values()):
            # precomputed path
            vals = list(pre.values())
            bad = (any(isinstance(v, bool) or not isinstance(v, (int, float))
                       for v in vals)
                   or any(v < 0 or not math.isfinite(v) for v in vals)
                   or vals != sorted(vals))
            if bad:
                violations.append({"kind": "unsorted_percentiles", "name": name,
                                   "detail": "percentiles missing/negative/"
                                             "non-finite/out of order"})
                continue
            percentiles = {q: float(pre[q]) for q in PCTS}
            outliers: list[float] = []
        else:
            samples = rec.get("samples")
            if samples is None:
                violations.append({"kind": "unsorted_percentiles", "name": name,
                                   "detail": "no samples and no full "
                                             "p10..p90 set"})
                continue
            if not isinstance(samples, list):
                violations.append({"kind": "bad_series", "name": name,
                                   "detail": "samples is not a list"})
                continue
            good: list[float] = []
            for s in samples:
                if isinstance(s, bool) or not isinstance(s, (int, float)):
                    violations.append({"kind": "non_numeric_sample",
                                       "name": name, "detail": "sample=%r" % (s,)})
                    continue
                if s < 0 or not math.isfinite(s):
                    violations.append({"kind": "non_numeric_sample",
                                       "name": name, "detail": "sample=%r "
                                       "negative/non-finite" % (s,)})
                    continue
                good.append(float(s))
            if not good:
                violations.append({"kind": "empty_samples", "name": name,
                                   "detail": "zero numeric samples"})
                continue
            good.sort()
            percentiles = {q: percentile_linear(good, q) for q in PCTS}
            outliers = [s for s in good
                        if s < percentiles[10] or s > percentiles[90]]
        valid.append({"name": name, "percentiles": percentiles,
                      "outliers": outliers})

    if not valid:
        violations.append({"kind": "empty_input", "name": "",
                           "detail": "zero valid series"})
    violations.sort(key=lambda x: (x["kind"], x["name"]))
    return valid, [r["name"] for r in valid], violations


def title_of(payload: object, override: str | None) -> str:
    if override:
        return override
    if isinstance(payload, dict) and isinstance(payload.get("title"), str):
        return payload["title"]
    return "Latency Percentiles by Series"


# ---------------------------------------------------------------- ticks


def nice_step(raw: float) -> float:
    """First of {1, 2, 2.5, 5, 10} x 10^k >= raw; all-zero data -> 1."""
    if not math.isfinite(raw) or raw <= 0:
        return 1.0
    pow10 = 10.0 ** math.floor(math.log10(raw))
    for m in (1.0, 2.0, 2.5, 5.0, 10.0):
        if m * pow10 >= raw - 1e-12:
            return m * pow10
    return 10.0 * pow10


def make_ticks(data_max: float) -> tuple[float, list[float]]:
    """Return (step, ticks 0..top) covering data_max."""
    step = nice_step(data_max / 6.0) if data_max > 0 else 1.0
    top = math.ceil((data_max + 1e-9) / step) * step
    count = int(round(top / step))
    return step, [i * step for i in range(count + 1)]


def fmt(v: float) -> str:
    return "%g" % v


# ---------------------------------------------------------------- SVG


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def render_svg(valid: list[dict], violations: list[dict], title: str) -> str:
    data_max = 0.0
    for r in valid:
        data_max = max(data_max, r["percentiles"][90],
                       max(r["outliers"]) if r["outliers"] else 0.0)
    step, ticks = make_ticks(data_max)
    xmax = ticks[-1] if ticks[-1] > 0 else 1.0
    plot_w = WIDTH - MARGIN_L - MARGIN_R
    n = len(valid)
    height = MARGIN_T + MARGIN_B + max(n, 1) * ROW_H

    def x(v: float) -> float:
        return MARGIN_L + (v / xmax) * plot_w

    parts: list[str] = []
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
        'viewBox="0 0 %d %d" role="img" aria-labelledby="lb-title lb-desc">'
        % (WIDTH, height, WIDTH, height))
    parts.append("<title id=\"lb-title\">%s</title>" % esc(title))
    desc_bits = "; ".join(
        "%s p10=%s p25=%s p50=%s p75=%s p90=%s ms"
        % (r["name"], *[fmt(r["percentiles"][q]) for q in PCTS])
        for r in valid)
    parts.append("<desc id=\"lb-desc\">Horizontal box plots of latency "
                 "percentiles (ms). %s</desc>" % esc(desc_bits))
    parts.append('<rect width="%d" height="%d" fill="%s"/>'
                 % (WIDTH, height, BG))

    # axis
    base_y = MARGIN_T + n * ROW_H
    parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" '
                 'stroke-width="1"/>'
                 % (MARGIN_L, base_y, WIDTH - MARGIN_R, base_y, MUTED))
    for t in ticks:
        tx = x(t)
        parts.append('<line x1="%.2f" y1="%.1f" x2="%.2f" y2="%.1f" '
                     'stroke="%s"/>' % (tx, base_y, tx, base_y + 5, MUTED))
        parts.append('<text x="%.2f" y="%.1f" fill="%s" font-size="12" '
                     'text-anchor="middle" font-family="system-ui, sans-serif">'
                     '%s</text>' % (tx, base_y + 20, MUTED, fmt(t)))
    parts.append('<text x="%d" y="%d" fill="%s" font-size="13" '
                 'text-anchor="middle" font-family="system-ui, sans-serif">'
                 'latency (ms)</text>'
                 % (MARGIN_L + plot_w // 2, height - 12, MUTED))
    parts.append('<text x="%d" y="36" fill="%s" font-size="18" '
                 'font-family="system-ui, sans-serif">%s</text>'
                 % (MARGIN_L, FG, esc(title)))

    for i, r in enumerate(valid):
        p = r["percentiles"]
        yc = MARGIN_T + i * ROW_H + ROW_H // 2
        x10, x25, x50, x75, x90 = (x(p[q]) for q in PCTS)
        parts.append('<g class="series">')
        parts.append("<title>%s: p10=%s p25=%s p50=%s p75=%s p90=%s ms%s</title>"
                     % (esc(r["name"]),
                        *[fmt(p[q]) for q in PCTS],
                        "; %d outlier samples beyond the whiskers"
                        % len(r["outliers"]) if r["outliers"] else ""))
        # whisker + caps
        parts.append('<line x1="%.2f" y1="%d" x2="%.2f" y2="%d" stroke="%s" '
                     'stroke-width="1.5"/>' % (x10, yc, x90, yc, MUTED))
        for xc in (x10, x90):
            parts.append('<line x1="%.2f" y1="%d" x2="%.2f" y2="%d" '
                         'stroke="%s" stroke-width="1.5"/>'
                         % (xc, yc - CAP_H // 2, xc, yc + CAP_H // 2, MUTED))
        # box p25..p75
        parts.append('<rect class="box" x="%.2f" y="%d" width="%.2f" '
                     'height="%d" fill="%s" stroke="%s" stroke-width="1.5"/>'
                     % (x25, yc - BOX_H // 2, max(x75 - x25, 1.0), BOX_H,
                        BOX_FILL, BOX_STROKE))
        # median accent
        parts.append('<line class="median" x1="%.2f" y1="%d" x2="%.2f" '
                     'y2="%d" stroke="%s" stroke-width="3"/>'
                     % (x50, yc - BOX_H // 2, x50, yc + BOX_H // 2, MEDIAN))
        # outliers
        for s in r["outliers"]:
            parts.append('<circle class="outlier" cx="%.2f" cy="%d" r="3" '
                         'fill="%s"/>' % (x(s), yc, OUTLIER))
        # labels
        parts.append('<text x="%d" y="%d" fill="%s" font-size="14" '
                     'text-anchor="end" font-family="system-ui, sans-serif">'
                     '%s</text>' % (MARGIN_L - 10, yc - 2, FG, esc(r["name"])))
        parts.append('<text x="%d" y="%d" fill="%s" font-size="11" '
                     'text-anchor="end" font-family="system-ui, sans-serif">'
                     'p50=%s ms</text>'
                     % (MARGIN_L - 10, yc + 14, MUTED, fmt(p[50])))
        parts.append("</g>")

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# ---------------------------------------------------------------- CLI


def build_svg(payload: object, title: str | None = None) -> tuple[str, list[dict], list[dict], int]:
    valid, _order, violations = parse_series(payload)
    rc = 2 if violations else 0
    if not valid:
        return "", violations, [], rc
    return render_svg(valid, violations, title_of(payload, title)), violations, valid, rc


def series_json(valid: list[dict], violations: list[dict], title: str) -> str:
    return json.dumps({
        "schema": SCHEMA_ID,
        "title": title,
        "series": [
            {"name": r["name"],
             "percentiles": {("p%d" % q): r["percentiles"][q] for q in PCTS},
             "outliers": r["outliers"]}
            for r in valid],
        "violations": violations,
    }, indent=2)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Latency percentiles -> accessible dark-theme horizontal "
                    "box-plot SVG (stdlib only).")
    ap.add_argument("input", type=Path,
                    help="latency JSON (schema %s)" % SCHEMA_ID)
    ap.add_argument("--out", type=Path, default=None,
                    help="write SVG here (default: stdout)")
    ap.add_argument("--json", action="store_true",
                    help="emit stats JSON instead of SVG")
    ap.add_argument("--title", default=None, help="figure title override")
    args = ap.parse_args(argv)

    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print("error: no such file: %s" % args.input, file=sys.stderr)
        return 1
    except (OSError, json.JSONDecodeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1

    svg, violations, valid, rc = build_svg(payload, args.title)
    if args.json:
        print(series_json(valid, violations, title_of(payload, args.title)))
    elif args.out is not None:
        try:
            args.out.write_text(svg, encoding="utf-8")
        except OSError as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 1
    else:
        sys.stdout.write(svg)
    if violations and not args.json:
        print("violations: %d (%s)" % (
            len(violations),
            ", ".join(sorted({v["kind"] for v in violations}))),
            file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())