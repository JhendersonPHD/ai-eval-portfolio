#!/usr/bin/env python3
"""svg_spark_chart.py — accessible dark-theme SVG BAR-SPARK generator
(value sequence -> one compact inline SVG, schema l3-portfolio/svg-spark-chart/v1).

A "bar spark" is the mini bar column you inline in a static eval-report row:
one value per eval run / week / checkpoint, drawn as vertical bars from a
zero baseline, sized by viewBox so the page owns the layout. This is the bar
sibling of ``tools/token_burn_sparkline_svg.py`` (polyline sparklines) and it
fills the one gap the existing bar generators all miss: ``pass_rate_bars.py``,
``benchmark_bars_svg.py`` and ``case_study_metric_bars_svg.py`` each demand
NAMED ROWS (label + pass_rate per bar) and a per-item object schema; none of
them accepts a PLAIN SEQUENCE ``[0.62, 0.58, ...]`` — which is exactly what an
eval run log carries. Nothing here overlaps their grouping/HTML payloads.

Contract (stdlib-only, deterministic, read-only input):
  ``--input`` PATH or ``-`` (stdin). The payload is EITHER a bare JSON array
  of numbers (``[0.1, 0.2, ...]``) OR an object
  ``{"name": str?, "values": [num, ...], "labels": [str,...]?, "unit": str?,
    "caption": str?}``. ``--title`` overrides the accessible title;
  ``--target T`` colours bars against a target and draws a dashed line;
  ``--lower-is-better`` flips that comparison (latency-style metrics);
  ``--id PREFIX`` namespaces the aria ids so several sparks can share a page;
  ``--width``/``--height`` set the viewBox (default 240x48).

Accessibility law (verified 2026-12-31 via live sources; the reason this
tool exists instead of a one-line rect dump):
  A1  root = ``<svg role="img" xmlns viewBox aria-labelledby="{id}-t {id}-d">``
      (w3.org/wiki/SVG_Accessibility/ARIA_roles_for_charts: under role=img the
      child DOM is IGNORED by AT — so per-bar ``<title>`` tooltips serve
      mouse users only, and the screen-reader payload MUST ride in desc).
  A2  non-empty ``<title id="{id}-t">`` and ``<desc id="{id}-d">``; the desc
      is a complete text alternative: count, minimum and maximum with 1-based
      positions, first/last values, trend as WORDS, target verdict, colour
      meaning spelled out. Never colour alone (accessibility.build/guides/
      accessible-charts SC 1.4.1 law; a11y-collective.com/blog/
      svg-accessibility labelledby pattern).
  A3  ids match ``[A-Za-z][A-Za-z0-9_-]*`` so aria-labelledby never dangles
      (tools/check_svg_a11y.py S4 owns that audit; this generator cannot
      violate it by construction).
  A4  every user string goes through ``xml.sax.saxutils.escape``.

Geometry laws:
  G1  zero-baseline: bars grow up from y(0); negatives grow down. The scale
      always includes 0, so a flat-zero series renders flat, not full-height.
  G2  max bars = 60. Longer series are MEAN-BINNED into 60 contiguous bins
      (deterministic, input order preserved); the desc says so. Short series
      render one bar per value untouched.
  G3  value text tags (never colour alone): the maximum and minimum bars are
      tagged with their values; when a target is set, the last bar gets its
      value too. Tags are clamped inside the viewBox.
  G4  deterministic bytes: fixed attribute order, floats via ``%.5g``/pixel
      ``%.3g``; no clock, no RNG, no set iteration. Same input -> same file.

Colour (w80 dark palette, shared with pass_rate_bars.py /
token_burn_sparkline_svg.py; docs/chart-palette-a11y.md is normative):
  ACCENT #5b9dff bars (no target) · GOOD #34d399 bars meeting the target ·
  TEXT #e9edf4 tags · MUTED #98a6bc captions · GRID #242c38 zero/target
  lines · fill #0f1319 only inside --opaque (embedders on other pages set
  their own background; the default is transparent).

Violation kinds (each ``{row, kind, detail}``; ``row`` is the 0-based value
index, -1 for payload-level): ``read_error`` is mapped to rc 1 by the CLI,
everything else to rc 2:
    bad_json / bad_input / values_missing / values_not_list / empty_values
    value_not_numeric / value_not_finite
    name_not_string / unit_not_string / caption_not_string
    labels_not_list / label_count_mismatch / label_not_string
    target_not_finite / id_not_identifier / bad_size

Exit codes: 0 = SVG emitted, 2 = violations, 1 = usage/IO error.
CLI:
    --input PATH   spec JSON or bare array ('-' = stdin), required
    --out PATH     write SVG here (default: stdout)
    --title TEXT   override the accessible title
    --target F     target value (colour law + dashed line)
    --lower-is-better   target comparison flips (default: higher is better)
    --id PREFIX    aria-id namespace (default: spark)
    --width N --height N  viewBox box (default: 240 48)
    --opaque       paint the w80 panel background rect
Importable API: ``build_svg(spec, target=None, title=None, ident="spark",
width=240.0, height=48.0, lower_is_better=False, opaque=False)`` returns
``(svg_text, violations)``. No timestamps, no network, no git.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/svg-spark-chart/v1"
MAX_BARS = 60
MIN_BAR_H = 0.5          # sub-pixel non-zero values stay visible
PAD_T, PAD_B = 11.0, 2.0  # headroom for the value tag inside the viewBox
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")

TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"
GRID = "#242c38"
BG = "#0f1319"


def _num(v: Any) -> Optional[float]:
    """True float iff v is a real (non-bool) number; None otherwise."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def _fmt(v: float) -> str:
    return f"{v:.5g}"


def _px(v: float) -> str:
    out = f"{v:.3g}"
    return "0" if out == "-0" else out


class _Bad(Exception):
    def __init__(self, row: int, kind: str, detail: str) -> None:
        super().__init__(detail)
        self.violation = {"row": row, "kind": kind, "detail": detail}


def _parse(payload: Any) -> Dict[str, Any]:
    """Validate the wire shape into {name, values, labels, unit, caption}."""
    if isinstance(payload, list):
        obj: Dict[str, Any] = {"values": payload}
    elif isinstance(payload, dict):
        obj = payload
    else:
        raise _Bad(-1, "bad_input", f"payload must be an array or object, got "
                                   f"{type(payload).__name__}")
    if "values" not in obj:
        raise _Bad(-1, "values_missing", "no 'values' key and payload is not a "
                                         "bare array")
    vals = obj["values"]
    if not isinstance(vals, list):
        raise _Bad(-1, "values_not_list", f"'values' must be a list, got "
                                          f"{type(vals).__name__}")
    if not vals:
        raise _Bad(-1, "empty_values", "'values' is empty; a spark needs >= 1 "
                                       "number")
    nums: List[float] = []
    for i, v in enumerate(vals):
        f = _num(v)
        if f is None:
            raise _Bad(i, "value_not_numeric", f"values[{i}] is "
                                               f"{v!r}, not a number")
        if not math.isfinite(f):
            raise _Bad(i, "value_not_finite", f"values[{i}] is {f}; "
                                              "nan/inf rejected")
        nums.append(f)
    out: Dict[str, Any] = {"values": nums}
    for key in ("name", "unit", "caption"):
        v = obj.get(key)
        if v is not None and not isinstance(v, str):
            raise _Bad(-1, f"{key}_not_string", f"'{key}' must be a string")
        out[key] = v or ""
    labels = obj.get("labels")
    if labels is not None:
        if not isinstance(labels, list):
            raise _Bad(-1, "labels_not_list", "'labels' must be a list")
        if len(labels) != len(nums):
            raise _Bad(-1, "label_count_mismatch",
                       f"labels has {len(labels)} entries, values has "
                       f"{len(nums)}")
        for i, lab in enumerate(labels):
            if not isinstance(lab, str):
                raise _Bad(i, "label_not_string",
                           f"labels[{i}] is {lab!r}, not a string")
        out["labels"] = labels
    else:
        out["labels"] = None
    return out


def _bin(values: List[float], labels: Optional[List[str]]
         ) -> Tuple[List[float], Optional[List[str]], bool]:
    """G2: contiguous mean bins when len > MAX_BARS; input order kept."""
    n = len(values)
    if n <= MAX_BARS:
        return values, labels, False
    edges = [i * n // MAX_BARS for i in range(MAX_BARS + 1)]
    binned: List[float] = []
    blabels: List[str] = []
    for i in range(MAX_BARS):
        lo, hi = edges[i], edges[i + 1]
        seg = values[lo:hi]
        binned.append(sum(seg) / len(seg))
        src = f"items {lo + 1}-{hi}"
        if labels:
            ends = [labels[lo], labels[hi - 1]]
            src = f"{ends[0]}..{ends[1]} ({src})"
        blabels.append(src)
    return binned, blabels, True


def _trend(first: float, last: float) -> str:
    tol = 1e-9 * max(1.0, abs(first), abs(last))
    if abs(last - first) <= tol:
        return "flat"
    return "up" if last > first else "down"


def build_svg(spec: Dict[str, Any], *, target: Optional[float] = None,
              title: Optional[str] = None, ident: str = "spark",
              width: float = 240.0, height: float = 48.0,
              lower_is_better: bool = False,
              opaque: bool = False) -> Tuple[str, List[Dict[str, Any]]]:
    """Return (svg_text, violations). Pure: never touches the filesystem."""
    violations: List[Dict[str, Any]] = []
    try:
        if not ID_RE.match(ident):
            raise _Bad(-1, "id_not_identifier",
                       f"--id {ident!r} must match [A-Za-z][A-Za-z0-9_-]*")
        if not (_num(width) and width >= 24 and _num(height) and height >= 16):
            raise _Bad(-1, "bad_size", f"box {width}x{height} needs "
                                       "width>=24, height>=16")
        if target is not None:
            t = _num(target)
            if t is None or not math.isfinite(t):
                raise _Bad(-1, "target_not_finite", "target must be a finite "
                                                    "number")
            target = t
        parsed = _parse(spec)
    except _Bad as bad:
        return "", [bad.violation]

    values = parsed["values"]
    bars, blabels, binned = _bin(values, parsed["labels"])
    n = len(bars)
    vmin, vmax = min(bars), max(bars)
    lo_scale = min(0.0, vmin, target or 0.0)
    hi_scale = max(0.0, vmax, target if target is not None else 0.0)
    span = hi_scale - lo_scale
    if span <= 0:                      # flat zero series: 0..1 keeps geometry
        hi_scale, span = 1.0, 1.0
    plot_h = height - PAD_T - PAD_B
    unit = parsed["unit"]

    def y_of(v: float) -> float:
        return PAD_T + (hi_scale - v) / span * plot_h

    y0 = y_of(0.0)
    tid, did = f"{ident}-t", f"{ident}-d"

    imax = bars.index(vmax)
    imin = bars.index(vmin)
    trend = _trend(bars[0], bars[-1])
    where = {i: (blabels[i] if blabels else f"position {i + 1}")
             for i in range(n)}
    if target is not None:
        meets = (lambda v: v <= target) if lower_is_better else (
            lambda v: v >= target)
        n_hit = sum(1 for v in bars if meets(v))
        verdict = "at or below" if lower_is_better else "at or above"
    else:
        meets = None
        n_hit = 0

    name = title or parsed["name"] or "Bar spark chart"
    subject = f" of {name}" if (title or parsed["name"]) else ""
    parts = [f"Vertical bar spark chart{subject}: {len(values)} values"]
    if binned:
        parts.append(f"contiguous mean-binned into {n} bars, first bin "
                     f"{blabels[0]}, last bin {blabels[-1]}")
    elif blabels and n > 1:
        parts.append(f"from {blabels[0]} to {blabels[-1]}")
    if unit:
        parts.append("unit " + unit)
    if vmax > vmin:
        parts.append(f"maximum {_fmt(vmax)}{unit} at {where[imax]}")
        parts.append(f"minimum {_fmt(vmin)}{unit} at {where[imin]}")
        parts.append(f"first {_fmt(bars[0])}{unit}, last {_fmt(bars[-1])}"
                     f"{unit}, trend {trend}")
    else:
        parts.append(f"constant {_fmt(vmin)}{unit}")
    if target is not None:
        parts.append(f"target {_fmt(target)}{unit}: {n_hit} of {n} bars "
                     f"{verdict} target")
        parts.append("green bars meet the target, blue bars do not")
    else:
        parts.append("all bars blue")
    if parsed["caption"]:
        parts.append("caption: " + parsed["caption"])
    desc = "; ".join(parts) + "."

    # ---- geometry ----
    gap = 1.0
    bar_w = (width - gap * (n - 1)) / n
    bar_w = max(1.0, bar_w)
    lines: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'viewBox="0 0 {_px(width)} {_px(height)}" '
        f'aria-labelledby="{tid} {did}">',
        f'<title id="{tid}">{escape(name)}</title>',
        f'<desc id="{did}">{escape(desc)}</desc>',
    ]
    if opaque:
        lines.append(f'<rect x="0" y="0" width="{_px(width)}" '
                     f'height="{_px(height)}" fill="{BG}"/>')
    if lo_scale < 0.0 < hi_scale:
        lines.append(f'<line x1="0" y1="{_px(y0)}" x2="{_px(width)}" '
                     f'y2="{_px(y0)}" stroke="{GRID}" stroke-width="1"/>')
    if target is not None:
        ty = y_of(target)
        lines.append(f'<line x1="0" y1="{_px(ty)}" x2="{_px(width)}" '
                     f'y2="{_px(ty)}" stroke="{MUTED}" stroke-width="1" '
                     f'stroke-dasharray="3 2"/>')

    tag_idx = {imax, imin}
    if target is not None:
        tag_idx.add(n - 1)
    for i, v in enumerate(bars):
        x = i * (bar_w + gap)
        yv = y_of(v)
        ytop, hgt = min(y0, yv), abs(yv - y0)
        if v != 0.0:
            hgt = max(hgt, MIN_BAR_H)
        else:
            hgt = MIN_BAR_H if hgt < MIN_BAR_H else hgt
        fill = ACCENT if meets is None else (GOOD if meets(v) else ACCENT)
        tip = f"{where[i]}: {_fmt(v)}{unit}"
        lines.append(f'<rect x="{_px(x)}" y="{_px(ytop)}" '
                     f'width="{_px(bar_w)}" height="{_px(hgt)}" rx="1" '
                     f'fill="{fill}"><title>{escape(tip)}</title></rect>')
        if i in tag_idx:
            ly = (ytop - 2.5) if yv <= y0 else (ytop + hgt + 8.0)
            ly = min(max(ly, 8.0), height - 1.0)
            roles = [w for w, on in (("max", i == imax and vmax > vmin),
                                     ("min", i == imin and vmax > vmin),
                                     ("last", i == n - 1)) if on]
            tag_tip = f"{where[i]}: {_fmt(v)}{unit}"
            if roles:
                tag_tip += " (" + "/".join(roles) + ")"
            lines.append(f'<text x="{_px(x + bar_w / 2)}" y="{_px(ly)}" '
                         f'font-family="sans-serif" font-size="7" '
                         f'fill="{TEXT}" text-anchor="middle">'
                         f'{escape(_fmt(v))}<title>{escape(tag_tip)}</title>'
                         f'</text>')
    lines.append("</svg>")
    return "\n".join(lines) + "\n", violations


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="svg_spark_chart.py",
        description="Accessible SVG bar-spark generator (value sequence -> SVG)")
    ap.add_argument("--input", required=True,
                    help="spec JSON / bare array ('-' = stdin)")
    ap.add_argument("--out", help="write SVG here (default stdout)")
    ap.add_argument("--title", help="override the accessible title")
    ap.add_argument("--target", type=float, help="target value (colour law)")
    ap.add_argument("--lower-is-better", action="store_true",
                    help="target flips: below-or-equal meets it")
    ap.add_argument("--id", default="spark", help="aria id prefix")
    ap.add_argument("--width", type=float, default=240.0)
    ap.add_argument("--height", type=float, default=48.0)
    ap.add_argument("--opaque", action="store_true",
                    help="paint the w80 background rect")
    args = ap.parse_args(argv)

    if args.input == "-":
        raw = sys.stdin.read()
    else:
        try:
            raw = Path(args.input).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"spark: read_error {args.input}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 1
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"spark: bad_json {args.input}: {exc}", file=sys.stderr)
        return 2

    svg, violations = build_svg(payload, target=args.target, title=args.title,
                                ident=args.id, width=args.width,
                                height=args.height,
                                lower_is_better=args.lower_is_better,
                                opaque=args.opaque)
    if not svg:
        for v in violations:
            print(f"spark: [{v['row']}] {v['kind']}: {v['detail']}",
                  file=sys.stderr)
        return 2
    if violations:  # build_svg currently cannot warn-and-emit; defensive
        for v in violations:
            print(f"spark: [{v['row']}] {v['kind']}: {v['detail']}",
                  file=sys.stderr)
        return 2
    if args.out:
        try:
            Path(args.out).write_text(svg, encoding="utf-8")
        except OSError as exc:
            print(f"spark: write_error {args.out}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 1
    else:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
