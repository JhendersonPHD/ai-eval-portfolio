#!/usr/bin/env python3
"""pass_rate_bars.py — accessible dark-theme horizontal pass-rate bar chart
SVG generator for ai-eval-portfolio (et6 wave 304).

Sibling of ``tools/reliability_diagram_svg.py`` (w80 family) and
``tools/pareto_svg.py`` (w301): same dark palette, same ``role="img"`` +
``aria-labelledby`` + ``<title>``/``<desc>`` text-alternative law, direct
value labels on every bar, and text colors kept inside the w173 contrast-safe
set (``check_svg_contrast.py``).

Contract (stdlib-only, deterministic, read-only input):
  ``--input`` JSON ``{"title": str?, "rows": [{"name": str,
  "pass_rate": float in [0,1], "n": int?}, ...]}``. Rows render in INPUT
  order (never re-sorted — the caller owns the ranking). Bar width is
  proportional: ``round(MAX_W * pass_rate)``. Value labels are direct text
  at the bar end, formatted ``{rate*100:.1f}%``. ``--target T`` draws one
  dashed vertical target line labeled ``target {T*100:.0f}%`` and colors bars
  ``GOOD`` when ``pass_rate >= T``, else ``ACCENT`` (no target: all ACCENT).
  Names longer than 28 chars truncate to 27 + ``…`` in the axis label; the
  full name survives in the per-bar ``<title>`` tooltip.

Violation kinds (each ``{row, kind, detail}``, sorted by ``(row, kind)``;
``row`` is the 0-based input index, -1 for corpus-level kinds):
    rows_missing / rows_not_list / empty_rows          (row -1)
    row_missing_name / row_not_object                  (row i)
    row_pass_rate_not_numeric / row_pass_rate_out_of_range (row i)
    row_n_not_numeric                                  (row i)
    read_error / bad_json / bad_input                  (row -1)

Exit codes: 0 = chart emitted, 2 = violations, 1 = usage/IO error.

CLI:
    --input PATH   eval JSON (required)
    --out PATH     write SVG here (default: stdout)
    --title TEXT   override the chart title
    --target F     optional target pass rate in [0, 1]

Importable API: ``build_svg(payload, target=None, title=None)`` returns
``(svg_text, violations)``. No timestamps, no network, no git; identical
input -> byte-identical SVG.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

# w80 dark palette (shared with reliability_diagram_svg.py).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

W = 760
ROW_H = 44
TOP = 92
LABEL_X = 214          # right edge of the name column
BAR_X = 226            # bar origin
MAX_W = 440            # bar width at pass_rate 1.0
NAME_LIMIT = 28        # truncate at 27 chars + ellipsis


def _violation(row: int, kind: str, detail: str) -> Dict[str, Any]:
    return {"row": row, "kind": kind, "detail": detail}


def _fmt_pct(rate: float) -> str:
    return f"{rate * 100:.1f}%"


def _truncate(name: str) -> str:
    if len(name) > NAME_LIMIT:
        return name[: NAME_LIMIT - 1] + "\u2026"
    return name


def validate_rows(payload: Any) -> Tuple[List[Dict[str, Any]],
                                          List[Dict[str, Any]], str]:
    """Split the payload into (usable rows, violations, title). Pure."""
    if not isinstance(payload, dict):
        return [], [_violation(-1, "bad_json",
                               "top-level JSON is not an object")], ""
    title = payload.get("title")
    title = title if isinstance(title, str) and title.strip() else ""
    rows = payload.get("rows")
    if rows is None:
        return [], [_violation(-1, "rows_missing",
                               'no "rows" key in payload')], title
    if not isinstance(rows, list):
        return [], [_violation(-1, "rows_not_list",
                               f'"rows" is {type(rows).__name__}, not list')], title
    if not rows:
        return [], [_violation(-1, "empty_rows",
                               '"rows" is an empty list')], title
    ok: List[Dict[str, Any]] = []
    bad: List[Dict[str, Any]] = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            bad.append(_violation(i, "row_not_object",
                                  f"row {i} is {type(r).__name__}, not object"))
            continue
        name = r.get("name")
        if not isinstance(name, str) or not name.strip():
            bad.append(_violation(i, "row_missing_name",
                                  f"row {i} has no non-empty string name"))
            continue
        rate = r.get("pass_rate")
        if isinstance(rate, bool) or not isinstance(rate, (int, float)):
            bad.append(_violation(i, "row_pass_rate_not_numeric",
                                  f"row {i} pass_rate is not a number"))
            continue
        if not 0.0 <= float(rate) <= 1.0:
            bad.append(_violation(i, "row_pass_rate_out_of_range",
                                  f"row {i} pass_rate {rate} outside [0, 1]"))
            continue
        n = r.get("n")
        if n is not None and (isinstance(n, bool) or not isinstance(n, int) or n <= 0):
            bad.append(_violation(i, "row_n_not_numeric",
                                  f"row {i} n is not a positive int"))
            continue
        ok.append({"name": name, "rate": float(rate), "n": n})
    bad.sort(key=lambda v: (v["row"], v["kind"]))
    return ok, bad, title


def build_svg(payload: Any, target: Optional[float] = None,
              title: Optional[str] = None) -> Tuple[str, List[Dict[str, Any]]]:
    """Render the chart. Returns (svg_text, violations); svg is always a
    valid document (even with violations, rows that parsed still render)."""
    rows, violations, ptitle = validate_rows(payload)
    chart_title = (title if title is not None else ptitle) or "Eval pass rates"
    h = TOP + max(len(rows), 1) * ROW_H + 24

    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
        f'viewBox="0 0 {W} {h}" role="img" '
        f'aria-labelledby="prb-title prb-desc" font-family="system-ui,'
        'sans-serif">',
        f'<title id="prb-title">{escape(chart_title)}</title>',
        f'<desc id="prb-desc">Horizontal bar chart of eval pass rates for '
        f'{len(rows)} benchmark(s). Values are printed at the end of each '
        f'bar.</desc>',
        f'<rect width="{W}" height="{h}" fill="{BG}"/>',
    ]

    # gridlines at 0/25/50/75/100%
    for pct in (0, 25, 50, 75, 100):
        x = BAR_X + MAX_W * pct / 100.0
        parts.append(
            f'<line x1="{x:.1f}" y1="{TOP - 16}" x2="{x:.1f}" '
            f'y2="{TOP + max(len(rows), 1) * ROW_H - 12:.0f}" '
            f'stroke="{GRID}" stroke-width="1"/>')
        parts.append(
            f'<text x="{x:.1f}" y="{TOP - 22}" fill="{MUTED}" font-size="11" '
            f'text-anchor="middle">{pct}%</text>')

    for i, r in enumerate(rows):
        y = TOP + i * ROW_H
        bar_y = y + 8
        width = int(round(MAX_W * r["rate"]))
        color = ACCENT
        if target is not None and r["rate"] >= target:
            color = GOOD
        label = _truncate(r["name"])
        pct = _fmt_pct(r["rate"])
        tip = f"{r['name']}: {pct} pass rate"
        if r["n"] is not None:
            tip += f" (n={r['n']})"
        parts.append(f'<rect x="0" y="{y}" width="{W}" height="{ROW_H}" '
                     f'fill="{PANEL if i % 2 else BG}"/>')
        parts.append(
            f'<text x="{LABEL_X}" y="{bar_y + 17}" fill="{TEXT}" font-size="13" '
            f'text-anchor="end">{escape(label)}'
            f'<title>{escape(tip)}</title></text>')
        if width > 0:
            parts.append(
                f'<rect x="{BAR_X}" y="{bar_y}" width="{width}" height="24" '
                f'rx="3" fill="{color}"><title>{escape(tip)}</title></rect>')
        # direct value label always (zero-width bars included)
        parts.append(
            f'<text x="{BAR_X + width + 8}" y="{bar_y + 17}" fill="{TEXT}" '
            f'font-size="13">{pct}</text>')

    if target is not None:
        tx = BAR_X + MAX_W * target
        bottom = TOP + max(len(rows), 1) * ROW_H - 12
        parts.append(
            f'<line x1="{tx:.1f}" y1="{TOP - 16}" x2="{tx:.1f}" y2="{bottom}" '
            f'stroke="{GOOD}" stroke-width="2" stroke-dasharray="6 4"/>')
        parts.append(
            f'<text x="{tx:.1f}" y="{bottom + 16}" fill="{GOOD}" font-size="12" '
            f'text-anchor="middle">target {_fmt_pct(target)}</text>')

    parts.append("</svg>")
    return "\n".join(parts), violations


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Accessible dark-theme horizontal pass-rate bar chart "
                    "SVG generator (eval JSON -> SVG)")
    ap.add_argument("--input", type=Path, required=True,
                    help='eval JSON {"title": str?, "rows": [...]}')
    ap.add_argument("--out", type=Path, default=None,
                    help="write SVG here (default: stdout)")
    ap.add_argument("--title", default=None, help="override chart title")
    ap.add_argument("--target", type=float, default=None,
                    help="target pass rate in [0, 1] (dashed line + color law)")
    args = ap.parse_args(argv)

    if args.target is not None and not 0.0 <= args.target <= 1.0:
        print(f"error: --target {args.target} outside [0, 1]", file=sys.stderr)
        return 1
    try:
        raw = args.input.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot read --input: {exc}", file=sys.stderr)
        return 1
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"error: bad JSON in --input: {exc}", file=sys.stderr)
        return 1

    svg, violations = build_svg(payload, target=args.target, title=args.title)
    if args.out is not None:
        try:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(svg, encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write --out: {exc}", file=sys.stderr)
            return 1
    else:
        print(svg)
    for v in violations:
        print(f"row {v['row']}: {v['kind']}: {v['detail']}", file=sys.stderr)
    return 2 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
