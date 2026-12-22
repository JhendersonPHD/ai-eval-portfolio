#!/usr/bin/env python3
"""cost_breakdown_stacked_bar.py — CSV rows -> accessible dark-theme HTML
snippet with an inline-SVG STACKED BAR chart of eval cost per 1,000 items.

Pure stdlib (argparse, csv, html, io, json, math, sys, pathlib); no external
deps, no CDN: the snippet is a self-contained <figure> with an inline <svg>
(class-prefixed cbs-*, <style> inside the svg, no <script>, no <link>, no
fetched resources). Wave 96 (neon_1_ci_portfolio); research anchors: WCAG
1.4.1 Use of Color (accsible.com/kb/wcag-1-4-1-use-of-color,
accessibility.build/wcag/1-4-1) and the wave-94 CSV->HTML snippet laws
(tools/csv_pareto_scatter_html.py: utf-8-sig, exact header set, 1-based data
row numbers, %g formatting, class-prefixed inline <style>, determinism).

LAWS
  Input CSV: UTF-8 (utf-8-sig; BOM tolerated). First row is the header and
    must contain EXACTLY the columns {suite, component, cost_per_1k_usd}
    — order-insensitive, case-insensitive, whitespace-stripped. Data rows:
    suite = non-empty string; component = non-empty string;
    cost_per_1k_usd = plain finite float >= 0. A repeated (suite, component)
    pair is REJECTED (the stacking would be ambiguous). Any violation ->
    rc 1 with a stderr reason carrying the 1-based DATA row number; all
    violations are reported, not just the first. Header-only CSV is VALID:
    empty chart, rc 0.
  ORDER law (disclosed divergence from the wave-92 digest): suites keep
    INPUT order (no re-sort — a cost table must not reshuffle under the
    reader), components keep FIRST-APPEARANCE order across the file
    (wave-179 order law; no hash-order dependence).
  CONSERVATION law: every suite total == the sum of its component costs;
    every component total == the sum across suites; the grand total ==
    the sum of suite totals == the sum of component totals. All three are
    asserted in the payload and pinned.
  GEOMETRY: horizontal stacked bars, one per suite. The x domain is
    [0, max_suite_total * 1.05] (bars start at ZERO — no left padding, a
    padded bar origin would misstate the ratio); a degenerate all-zero
    census gets the flat domain [0, 1] (wave-179 flat-range law). Segment
    x = cumulative start, width = cost / xmax * plot_w. Plot margins
    ML 170 / MR 96 / MT 18; row pitch --row-height (default 34), bar
    height = round(row_height * 0.6), vertically centred in the pitch.
  DIRECT-LABEL law: every segment wide enough to hold text (>= 30 px)
    prints its cost INSIDE the bar; every bar prints its suite total at
    the bar end; and EVERY segment carries a <title> with the suite, the
    component, the cost and its share of the suite — so no value is
    reachable by colour alone.
  PATTERN law (WCAG 1.4.1): each component gets BOTH a colour and a
    distinct SVG <pattern> fill (solid / diagonal hatch / dots /
    horizontal rules / cross hatch / vertical rules, cycling), so two
    adjacent segments are distinguishable in greyscale. The legend
    repeats swatch + text label for every component.
  Snippet document: <figure class="cbs-wrap"> with <figcaption>
    "{title} — N suites · M components · $TOTAL per 1,000 items · top
    suite S ($Y)"; <svg role="img" aria-label="..."> with a root <title>
    and a <desc>; class names prefixed cbs- so an embedding page is not
    restyled by accident. All text HTML-escaped.
  NO-XMLNS law (disclosed divergence from the wave-94 sibling): the
    inline <svg> omits xmlns — an HTML5 parser puts <svg> in the SVG
    namespace on its own — which keeps the "zero external reference"
    assertion literal: the output contains NO http:// or https://
    substring at all.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered (stdout snippet, or --out FILE); rc 1 usage/IO/
    CSV-law violations; rc 2 argparse. --json prints the payload
    {csv, n_suites, n_components, n_rows, grand_total, max_suite_total,
    components[], component_totals{}, suites[{suite, total, shares{},
    segments[{component, cost, start, share}]}]}. --title overrides the
    figure title (default "Eval cost per 1,000 items — stacked breakdown").

Usage:
  cost_breakdown_stacked_bar.py data.csv [--out snippet.html]
      [--title T] [--width 820] [--row-height 34] [--json]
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

DEFAULT_TITLE = "Eval cost per 1,000 items — stacked breakdown"
REQUIRED_COLS = {"suite", "component", "cost_per_1k_usd"}
ML, MR, MT = 170, 96, 18                     # plot margins
MB_AXIS, MB_TICK, MB_LABEL = 8, 20, 22       # axis / tick / axis-title band
LEGEND_PITCH, LEGEND_TOP = 18, 26
MIN_LABEL_W = 30.0                           # direct-label threshold (px)
HEADROOM = 1.05                              # x domain headroom factor
C_AXIS = "#30363d"
C_TICK = "#8b949e"
C_LABEL = "#c9d1d9"
C_INBAR = "#0d1b2a"
C_MARK = "#0d1b2a"                           # pattern stroke colour
PALETTE = ("#58a6ff", "#f0883e", "#3fb950", "#d2a8ff", "#f778ba", "#79c0ff")
PATTERNS = ("solid", "diag", "dots", "hrule", "cross", "vrule")


def _esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def _fmt(v: float) -> str:
    return f"{v:g}"


# ----------------------------------------------------------------- input
def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    """-> (rows, errors). rows: [{suite, component, cost_per_1k_usd}] in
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
    seen: set[tuple[str, str]] = set()
    for n, data_row in enumerate(rows_iter, start=1):
        def cell(col: str) -> str:
            i = idx[col]
            return data_row[i].strip() if i < len(data_row) else ""

        suite = cell("suite")
        comp = cell("component")
        if not suite:
            errors.append(f"row {n}: empty suite name")
            continue
        if not comp:
            errors.append(f"row {n}: empty component name")
            continue
        raw_cost = cell("cost_per_1k_usd")
        try:
            cost = float(raw_cost)
        except ValueError:
            errors.append(f"row {n}: cost_per_1k_usd {raw_cost!r} is not a "
                          f"plain float")
            continue
        if not math.isfinite(cost):
            errors.append(f"row {n}: cost_per_1k_usd {raw_cost!r} is not "
                          f"finite")
            continue
        if cost < 0:
            errors.append(f"row {n}: cost_per_1k_usd {_fmt(cost)} < 0")
            continue
        key = (suite, comp)
        if key in seen:
            errors.append(f"row {n}: duplicate (suite, component) pair "
                          f"{suite!r} / {comp!r}")
            continue
        seen.add(key)
        rows.append({"suite": suite, "component": comp,
                     "cost_per_1k_usd": cost})
    return rows, errors


# --------------------------------------------------------------- stacking
def stack(rows: list[dict]) -> dict:
    """-> payload dict (CONSERVATION law asserted here)."""
    suites: list[str] = []
    comps: list[str] = []
    for r in rows:
        if r["suite"] not in suites:
            suites.append(r["suite"])
        if r["component"] not in comps:
            comps.append(r["component"])
    by_suite: dict[str, dict[str, float]] = {s: {} for s in suites}
    for r in rows:
        by_suite[r["suite"]][r["component"]] = r["cost_per_1k_usd"]
    out_suites: list[dict] = []
    for s in suites:
        present = by_suite[s]
        total = sum(present.values())
        start = 0.0
        segments: list[dict] = []
        shares: dict[str, float] = {}
        for c in comps:
            cost = present.get(c, 0.0)
            share = (cost / total) if total > 0 else 0.0
            segments.append({"component": c, "cost": cost,
                             "start": round(start, 10), "share": share})
            shares[c] = share
            start += cost
        out_suites.append({"suite": s, "total": total, "shares": shares,
                           "segments": segments})
    comp_totals = {
        c: sum(sg["cost"] for su in out_suites for sg in su["segments"]
               if sg["component"] == c)
        for c in comps
    }
    grand = sum(su["total"] for su in out_suites)
    payload = {
        "n_suites": len(suites),
        "n_components": len(comps),
        "n_rows": len(rows),
        "grand_total": grand,
        "max_suite_total": max((su["total"] for su in out_suites),
                               default=0.0),
        "components": comps,
        "component_totals": comp_totals,
        "suites": out_suites,
    }
    # CONSERVATION law — fail closed rather than render a lying chart.
    for su in out_suites:
        if sum(sg["cost"] for sg in su["segments"]) != su["total"]:
            raise ValueError(f"conservation: suite {su['suite']!r} segments "
                             f"do not sum to its total")
    if sum(comp_totals.values()) != grand:
        raise ValueError("conservation: component totals do not sum to the "
                         "grand total")
    return payload


# --------------------------------------------------------------- geometry
def _pattern_defs(comps: list[str]) -> str:
    out: list[str] = ["<defs>"]
    for i, _c in enumerate(comps):
        kind = PATTERNS[i % len(PATTERNS)]
        fill = PALETTE[i % len(PALETTE)]
        pid = f"cbs-p{i}"
        if kind == "solid":
            body = (f'<rect width="6" height="6" fill="{fill}"/>')
        elif kind == "diag":
            body = (f'<rect width="6" height="6" fill="{fill}"/>'
                    f'<path d="M0,6 L6,0" stroke="{C_MARK}" '
                    f'stroke-width="1.2"/>')
        elif kind == "dots":
            body = (f'<rect width="6" height="6" fill="{fill}"/>'
                    f'<circle cx="3" cy="3" r="1.2" fill="{C_MARK}"/>')
        elif kind == "hrule":
            body = (f'<rect width="6" height="6" fill="{fill}"/>'
                    f'<path d="M0,3 H6" stroke="{C_MARK}" '
                    f'stroke-width="1.2"/>')
        elif kind == "cross":
            body = (f'<rect width="6" height="6" fill="{fill}"/>'
                    f'<path d="M0,6 L6,0 M0,0 L6,6" stroke="{C_MARK}" '
                    f'stroke-width="1.1"/>')
        else:  # vrule
            body = (f'<rect width="6" height="6" fill="{fill}"/>'
                    f'<path d="M3,0 V6" stroke="{C_MARK}" '
                    f'stroke-width="1.2"/>')
        out.append(f'<pattern id="{pid}" width="6" height="6" '
                   f'patternUnits="userSpaceOnUse">{body}</pattern>')
    out.append("</defs>")
    return "".join(out)


def render(payload: dict, title: str, width: int,
           row_height: int) -> str:
    suites = payload["suites"]
    comps = payload["components"]
    plot_w = width - ML - MR
    n = len(suites)
    bars_h = n * row_height
    axis_y = MT + bars_h
    legend_y = axis_y + MB_AXIS + MB_TICK + MB_LABEL + LEGEND_TOP
    height = legend_y + max(1, len(comps)) * LEGEND_PITCH + 8
    max_total = payload["max_suite_total"]
    xmax = max_total * HEADROOM if max_total > 0 else 1.0
    bar_h = max(6, round(row_height * 0.6))

    def sx(v: float) -> float:
        return ML + (v / xmax) * plot_w

    top = max(suites, key=lambda s: s["total"], default=None)
    cap_tail = (f" — {n} suite{'s' if n != 1 else ''} · "
                f"{len(comps)} component{'s' if len(comps) != 1 else ''} · "
                f"${_fmt(payload['grand_total'])} per 1,000 items"
                + (f" · top suite {top['suite']} (${_fmt(top['total'])})"
                   if top else ""))
    aria = (f"{_esc(title)}.{_esc(cap_tail)}. Stacked bar chart: one "
            f"horizontal bar per suite, split into cost components; the x "
            f"axis is cost in US dollars per 1,000 items. Every component "
            f"has its own colour AND pattern, and wide segments print "
            f"their cost inside the bar.")
    out: list[str] = []
    out.append('<figure class="cbs-wrap">')
    out.append(f"<figcaption>{_esc(title)}{_esc(cap_tail)}</figcaption>")
    out.append(f'<svg viewBox="0 0 {width} {height}" width="{width}" '
               f'height="{height}" role="img" aria-label="{aria}">')
    out.append(f"<title>{_esc(title)}</title>")
    out.append("<desc>Stacked horizontal bars of eval cost per 1,000 "
               "items, one bar per suite, split by cost component. "
               "Components are distinguished by pattern as well as "
               "colour.</desc>")
    out.append("<style>"
               ".cbs-tick{fill:" + C_TICK + ";font:11px sans-serif}"
               ".cbs-axis{stroke:" + C_AXIS + ";stroke-width:1}"
               ".cbs-alabel{fill:" + C_LABEL + ";font:12px sans-serif}"
               ".cbs-row{fill:" + C_LABEL + ";font:12px sans-serif}"
               ".cbs-inbar{fill:" + C_INBAR + ";font:bold 11px sans-serif}"
               ".cbs-total{fill:" + C_LABEL + ";font:12px sans-serif}"
               ".cbs-legend{fill:" + C_LABEL + ";font:11px sans-serif}"
               "</style>")
    out.append(_pattern_defs(comps))
    # x axis + ticks (five, %g)
    out.append(f'<line class="cbs-axis" x1="{ML}" y1="{axis_y}" '
               f'x2="{ML + plot_w}" y2="{axis_y}"/>')
    for i in range(5):
        v = xmax * i / 4
        x = sx(v)
        out.append(f'<line class="cbs-axis" x1="{x:.2f}" y1="{axis_y}" '
                   f'x2="{x:.2f}" y2="{axis_y + 5}"/>')
        out.append(f'<text class="cbs-tick" x="{x:.2f}" '
                   f'y="{axis_y + MB_AXIS + 12}" text-anchor="middle">'
                   f"{_fmt(v)}</text>")
    out.append(f'<text class="cbs-alabel" x="{ML + plot_w / 2:.2f}" '
               f'y="{axis_y + MB_AXIS + MB_TICK + 12}" '
               f'text-anchor="middle">cost per 1,000 items (USD)</text>')
    # bars
    for i, su in enumerate(suites):
        y = MT + i * row_height
        by = y + (row_height - bar_h) / 2
        out.append(f'<text class="cbs-row" x="{ML - 8}" '
                   f'y="{by + bar_h / 2 + 4:.2f}" text-anchor="end">'
                   f"{_esc(su['suite'])}</text>")
        for sg in su["segments"]:
            if sg["cost"] <= 0:
                continue                      # zero-width: legend + JSON only
            x = sx(sg["start"])
            w = (sg["cost"] / xmax) * plot_w
            ci = comps.index(sg["component"])
            share_txt = (f"{sg['share'] * 100:.1f}% of suite"
                         if su["total"] > 0 else "n/a")
            tip = (f"{_esc(su['suite'])} · {_esc(sg['component'])}: "
                   f"${_fmt(sg['cost'])} per 1,000 items ({share_txt})")
            out.append(f'<rect x="{x:.2f}" y="{by:.2f}" width="{w:.2f}" '
                       f'height="{bar_h}" fill="url(#cbs-p{ci})">'
                       f"<title>{tip}</title></rect>")
            if w >= MIN_LABEL_W:
                # Backing plate: the label sits on a PATTERN fill, and the
                # dots/hatch cut through bare glyphs (found in the wave-96
                # visual proof). A plate in the segment's FLAT colour,
                # sized from the glyph count, keeps every label legible
                # without relying on paint-order support.
                txt = _fmt(sg["cost"])
                pw = min(6.5 * len(txt) + 10, max(w - 2, 1.0))
                ph = 15.0
                cx = x + w / 2
                out.append(f'<rect class="cbs-halo" x="{cx - pw / 2:.2f}" '
                           f'y="{by + bar_h / 2 - ph / 2:.2f}" '
                           f'width="{pw:.2f}" height="{ph:g}" rx="2" '
                           f'fill="{PALETTE[ci % len(PALETTE)]}"/>')
                out.append(f'<text class="cbs-inbar" x="{cx:.2f}" '
                           f'y="{by + bar_h / 2 + 4:.2f}" '
                           f'text-anchor="middle">{txt}</text>')
        end_x = sx(su["total"])
        out.append(f'<text class="cbs-total" x="{end_x + 6:.2f}" '
                   f'y="{by + bar_h / 2 + 4:.2f}">'
                   f"${_fmt(su['total'])}</text>")
    # legend — swatch (pattern) + text label, one row per component
    for i, c in enumerate(comps):
        ly = legend_y + i * LEGEND_PITCH
        out.append(f'<rect class="cbs-swatch" x="{ML}" y="{ly - 10}" '
                   f'width="12" height="12" fill="url(#cbs-p{i})"/>')
        out.append(f'<text class="cbs-legend" x="{ML + 18}" y="{ly}">'
                   f"{_esc(c)} — ${_fmt(payload['component_totals'][c])} "
                   f"total</text>")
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
    ap.add_argument("--width", type=int, default=820)
    ap.add_argument("--row-height", type=int, default=34)
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the snippet")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.width < 400 or args.row_height < 12:
        print("error: --width must be >= 400 and --row-height >= 12",
              file=sys.stderr)
        return 1
    rows, errors = read_csv(args.csv_file)
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    payload = stack(rows)
    payload["csv"] = str(args.csv_file)
    if args.json:
        text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(payload, args.title, args.width, args.row_height)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
