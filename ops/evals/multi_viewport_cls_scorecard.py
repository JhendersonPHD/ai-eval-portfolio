#!/usr/bin/env python3
"""multi_viewport_cls_scorecard.py — multi-viewport layout-shift scorecard (CSV -> HTML).

Pure-stdlib CLI. Input: one CSV with header exactly

  route,viewport,cls,lcp_ms,inp_ms

One row per (route, viewport) pair holding synthetic Core Web Vitals readings.
Every cell is banded against the web.dev thresholds:

  CLS      good <= 0.10 · poor > 0.25 · else needs improvement
  LCP ms   good <= 2500 · poor > 4000 · else needs improvement
  INP ms   good <= 200  · poor > 500  · else needs improvement

A row verdict is the WORST of its three bands (poor > ni > good). A route
verdict is the worst row verdict across its viewports.

Output: ONE deterministic accessible dark-theme HTML scorecard (stdout, or
--out FILE) with zero external CDN (strict: the literal substring `http` never
appears in the output) plus a JSON envelope (--json) with schema
l3-portfolio/multi-viewport-cls-scorecard/v1.

Accessibility: <table> with <caption>, <th scope="col">/<th scope="row">,
band chips carry aria-label="METRIC value band" so color is never the sole
carrier (text value + band word are in the label and the legend).

rc: 0 ok · 3 validation error (stderr receipt, `mvs:` prefix).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/multi-viewport-cls-scorecard/v1"
HEADER = ["route", "viewport", "cls", "lcp_ms", "inp_ms"]

BANDS = ("good", "ni", "poor")  # ascending severity
SEVERITY = {name: i for i, name in enumerate(BANDS)}
BAND_LABEL = {"good": "good", "ni": "needs improvement", "poor": "poor"}

# (metric, poor_above, good_at_most)
THRESHOLDS = {
    "cls": (0.25, 0.10),
    "lcp_ms": (4000.0, 2500.0),
    "inp_ms": (500.0, 200.0),
}

BG = "#0b0e14"
FG = "#c9d1d9"
MUTED = "#8b949e"
BAND_COLOR = {"good": "#3fb96a", "ni": "#d29922", "poor": "#f0655f"}


class MvsError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _band(metric, value):
    poor_above, good_at_most = THRESHOLDS[metric]
    if value <= good_at_most:
        return "good"
    if value > poor_above:
        return "poor"
    return "ni"


def _worst(a, b):
    return a if SEVERITY[a] >= SEVERITY[b] else b


def parse_csv(text):
    lines = [ln for ln in text.splitlines() if ln.strip() != ""]
    if not lines:
        raise MvsError("empty")
    if lines[0].strip() != ",".join(HEADER):
        raise MvsError("bad_header")
    rows = []
    seen = set()
    for n, ln in enumerate(lines[1:], start=2):
        fields = [f.strip() for f in ln.split(",")]
        if len(fields) != len(HEADER):
            raise MvsError(f"bad_field_count_line_{n}")
        route, viewport = fields[0], fields[1]
        if not route or not viewport:
            raise MvsError(f"bad_row_line_{n}")
        if (route, viewport) in seen:
            raise MvsError(f"dup_row_line_{n}")
        seen.add((route, viewport))
        readings = {}
        for metric in ("cls", "lcp_ms", "inp_ms"):
            try:
                readings[metric] = float(fields[HEADER.index(metric)])
            except ValueError:
                raise MvsError(f"bad_number_line_{n}") from None
        cells = {m: _band(m, readings[m]) for m in THRESHOLDS}
        verdict = cells["cls"]
        for m in ("lcp_ms", "inp_ms"):
            verdict = _worst(verdict, cells[m])
        rows.append(
            {
                "route": route,
                "viewport": viewport,
                "readings": readings,
                "cells": cells,
                "verdict": verdict,
                "line": n,
            }
        )
    if not rows:
        raise MvsError("empty")
    return rows


def score(rows):
    # Route order = first appearance in the CSV (document order, deterministic).
    route_order = []
    for r in rows:
        if r["route"] not in route_order:
            route_order.append(r["route"])
    routes = []
    for route in route_order:
        rrows = [r for r in rows if r["route"] == route]
        verdict = rrows[0]["verdict"]
        for r in rrows[1:]:
            verdict = _worst(verdict, r["verdict"])
        mean_cls = round(sum(r["readings"]["cls"] for r in rrows) / len(rrows), 3)
        routes.append(
            {
                "route": route,
                "rows": len(rrows),
                "verdict": verdict,
                "mean_cls": mean_cls,
            }
        )
    verdict_counts = {b: 0 for b in BANDS}
    for r in rows:
        verdict_counts[r["verdict"]] += 1
    return {
        "n_rows": len(rows),
        "n_routes": len(route_order),
        "n_viewports": len({r["viewport"] for r in rows}),
        "row_verdicts": verdict_counts,
        "routes": routes,
    }


def _chip(metric, value, display, band):
    return (
        f'<td><span class="chip {band}" aria-label="{metric.upper()} {display} '
        f'{BAND_LABEL[band]}">{display}</span></td>'
    )


def render(title, rows, agg):
    v = agg["row_verdicts"]
    summary = (
        f'{agg["n_rows"]} rows · {agg["n_routes"]} routes · '
        f'{agg["n_viewports"]} viewports · row verdicts: good {v["good"]}, '
        f'ni {v["ni"]}, poor {v["poor"]}'
    )
    out = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>Multi-viewport Layout-Shift Scorecard — {title}</title>",
        "<style>",
        f"body{{background:{BG};color:{FG};font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;margin:2rem auto;max-width:60rem;padding:0 1rem}}",
        "h1{font-size:1.2rem} h2{font-size:1rem;margin-top:2rem}",
        ".summary{color:"+MUTED+"}",
        "table{border-collapse:collapse;width:100%;margin-top:.5rem}",
        "caption{text-align:left;color:"+MUTED+";padding:.25rem 0}",
        "th,td{border:1px solid #21262d;padding:.35rem .5rem;text-align:left}",
        ".chip{display:inline-block;padding:.05rem .45rem;border-radius:.6rem;color:"+BG+";font-weight:700}",
    ]
    for band in BANDS:
        out.append(f".chip.{band}{{background:{BAND_COLOR[band]}}}")
    out.append(f".legend{{color:{MUTED};margin-top:1.5rem}}")
    out.append("</style>")
    out.append("</head>")
    out.append("<body>")
    out.append("<main>")
    out.append(f"<h1>Multi-viewport Layout-Shift Scorecard — {title}</h1>")
    out.append(f'<p class="summary">{summary}</p>')
    out.append("<table>")
    out.append("<caption>Per route x viewport Core Web Vitals readings and bands</caption>")
    out.append(
        "<thead><tr>"
        '<th scope="col">route</th><th scope="col">viewport</th>'
        '<th scope="col">CLS</th><th scope="col">LCP (ms)</th>'
        '<th scope="col">INP (ms)</th><th scope="col">row verdict</th>'
        "</tr></thead>"
    )
    out.append("<tbody>")
    for r in rows:
        cells = [
            f'<tr><th scope="row">{r["route"]}</th><td>{r["viewport"]}</td>',
            _chip("cls", r["readings"]["cls"], _fmt_cls(r["readings"]["cls"]), r["cells"]["cls"]),
            _chip("lcp", r["readings"]["lcp_ms"], _fmt_num(r["readings"]["lcp_ms"]), r["cells"]["lcp_ms"]),
            _chip("inp", r["readings"]["inp_ms"], _fmt_num(r["readings"]["inp_ms"]), r["cells"]["inp_ms"]),
            f'<td><span class="chip {r["verdict"]}" aria-label="row verdict {BAND_LABEL[r["verdict"]]}">{BAND_LABEL[r["verdict"]]}</span></td>',
            "</tr>",
        ]
        out.append("".join(cells))
    out.append("</tbody>")
    out.append("</table>")
    out.append("<h2>Route verdicts</h2>")
    out.append("<table>")
    out.append("<caption>Worst row band per route (first-appearance order) with mean CLS</caption>")
    out.append(
        "<thead><tr>"
        '<th scope="col">route</th><th scope="col">rows</th>'
        '<th scope="col">mean CLS</th><th scope="col">route verdict</th>'
        "</tr></thead>"
    )
    out.append("<tbody>")
    for rt in agg["routes"]:
        out.append(
            f'<tr><th scope="row">{rt["route"]}</th><td>{rt["rows"]}</td>'
            f'<td>{rt["mean_cls"]:.3f}</td>'
            f'<td><span class="chip {rt["verdict"]}" aria-label="route verdict {BAND_LABEL[rt["verdict"]]}">{BAND_LABEL[rt["verdict"]]}</span></td></tr>'
        )
    out.append("</tbody>")
    out.append("</table>")
    legend = ' · '.join(
        f'<span class="chip {b}">{BAND_LABEL[b]}</span>' for b in BANDS
    )
    out.append(f'<p class="legend">bands: {legend}</p>')
    out.append("</main>")
    out.append("</body>")
    out.append("</html>")
    return "\n".join(out) + "\n"


def _fmt_cls(value):
    return f"{value:.3f}".rstrip("0").rstrip(".") if value != int(value) else f"{value:.1f}"


def _fmt_num(value):
    return str(int(value)) if value == int(value) else f"{value:g}"


def run(csv_text, title="multi-viewport CLS scorecard"):
    rows = parse_csv(csv_text)
    agg = score(rows)
    html = render(title, rows, agg)
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": {
            "rows": agg["n_rows"],
            "routes": agg["n_routes"],
            "viewports": agg["n_viewports"],
            "row_verdicts": agg["row_verdicts"],
        },
        "rows": rows,
        "routes": agg["routes"],
        "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
    }
    return env, html


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV input document")
    ap.add_argument("--title", default="multi-viewport CLS scorecard", help="scorecard title")
    ap.add_argument("--out", help="write the HTML scorecard to this path")
    ap.add_argument("--json", action="store_true", help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout report")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"mvs: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, html = run(text, args.title)
    except MvsError as exc:
        print(f"mvs: {exc.code}", file=sys.stderr)
        return 3
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(html, end="")
    if args.out and not args.quiet:
        print(f"mvs: wrote {args.out} (sha256 {env['html_sha256'][:12]})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())