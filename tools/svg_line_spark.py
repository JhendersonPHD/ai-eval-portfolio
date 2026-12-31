#!/usr/bin/env python3
"""svg_line_spark.py — accessible dark-theme SVG LINE-SPARK generator
(value sequence -> one compact inline SVG, schema l3-portfolio/svg-line-spark/v1).

A "line spark" is the mini trend line you inline in a static eval-report row:
one value per eval run / week / checkpoint, drawn as a polyline over a
responsive viewBox, with the maximum and minimum called out by SHAPE plus a
text tag. It is the line sibling of ``tools/svg_spark_chart.py`` (bar spark)
and fills the one gap the line neighbours leave:

  * tools/svg_spark_chart.py          — BAR spark of a plain sequence; bars
    encode magnitude from a zero baseline, so it has no min/max markers and no
    trend line.
  * tools/token_burn_sparkline_svg.py — multi-series polylines with a SHARED
    y-scale, derived burn and end labels; requires an object schema with
    input/output token arrays, never a plain sequence.
  * tools/multi_turn_degradation_sparkline.py — SVG + HTML page for a fixed
    synthetic 10-turn fixture; no CLI over caller data.
  * tools/pass_rate_trend_sparkline_card_html.py — HTML card with CSS classes
    and an ``aria-label`` name, but it emits a page, not a standalone SVG, and
    marks only the worst run.
Nothing here takes a PLAIN SEQUENCE and returns one responsive SVG that names
itself with ``aria-label``, wires its ``<desc>`` through ``aria-describedby``,
and marks BOTH the maximum and the minimum.

Contract (stdlib-only, deterministic, read-only input):
  ``--input`` PATH or ``-`` (stdin). The payload is EITHER a bare JSON array
  of numbers (``[0.62, 0.58, ...]``) OR an object
  ``{"name": str?, "values": [num, ...], "labels": [str,...]?, "unit": str?,
    "caption": str?}``. ``--title`` overrides the accessible name;
  ``--id PREFIX`` namespaces the ids so several sparks can share a page;
  ``--width``/``--height`` set the viewBox (default 240x48); ``--transparent``
  drops the backdrop rect; ``--json`` prints a one-line stats envelope
  instead of the SVG on stdout (the SVG still goes to ``--out``).

Accessibility law:
  A1  root = ``<svg xmlns viewBox role="img" aria-label="SHORT"
      aria-describedby="{id}-d" preserveAspectRatio="xMidYMid meet">``. The
      accessible NAME is ``aria-label`` (short, one sentence); the long
      description is the ``<desc>`` wired by ``aria-describedby``, which is
      the only way AT reaches ``<desc>`` under ``role="img"``
      (tools/check_svg_desc_a11y.py D1/D2 own that law). No ``width``/
      ``height`` attributes: the element is sized by its host, so the chart is
      responsive (tools/check_inline_svg_budget.py A1 is advisory for this).
  A2  ``<title id="{id}-t">`` and ``<desc id="{id}-d">`` are the FIRST TWO
      CHILDREN and both non-empty; the desc is the complete text alternative:
      count, decimation law, maximum and minimum with 1-based positions,
      first/last, trend as WORDS, unit, the non-zero-based scale, and what the
      two marker shapes mean. The title text never equals the desc text
      (check_svg_desc_a11y.py D3). ``<title>`` is kept because
      scripts/check_svg_contrast.py A2 requires a non-empty title; that makes
      tools/check_svg_a11y.py report its rc-neutral ``A1 svg_double_name``
      advisory (aria-label AND <title>) — a deliberate, documented trade: a
      root title is what a browser shows as a tooltip and what a standalone
      ``.svg`` file falls back to.
  A3  ids match ``[A-Za-z][A-Za-z0-9_-]*`` and every ``aria-describedby``
      target exists, so no reference can dangle by construction.
  A4  every user string is escaped exactly once via ``xml.sax.saxutils``
      (``&``, ``<``, ``>`` in text; ``"`` too in attributes).
  A5  never colour alone: the maximum is marked with an UP-pointing triangle
      and the minimum with a DOWN-pointing triangle, both in the neutral text
      colour, each with a value tag; the last point gets a ring. Shape and
      text carry the meaning, colour carries none (docs/chart-palette-a11y.md
      §5 rules 1 and 5).

Geometry laws:
  G1  y-scale spans the data (``vmin``..``vmax``), NOT zero: a sparkline
      encodes position and shape, and a zero baseline would flatten every
      real series into a band. The desc says so, so the truncation is
      disclosed rather than hidden. A constant series renders as a centred
      line with one ``constant`` tag and no markers (no division by zero).
  G2  max rendered vertices = 120. A longer series is ENVELOPE-DECIMATED into
      60 contiguous buckets that each contribute their minimum and maximum
      vertex in original index order: peaks and dips survive, x positions stay
      on the original index axis, and the true global minimum and maximum are
      always rendered vertices (so the markers are never invented). The desc
      discloses the decimation.
  G3  labels longer than 24 characters are truncated with ``…`` in tags and in
      the desc, which keeps the markup inside the inline byte budget.
  G4  deterministic bytes: fixed attribute order, values ``%.5g``, pixels
      ``%.3g``; no clock, no RNG, no set iteration. Same input -> same file.

Colour (docs/chart-palette-a11y.md is normative; §2 committed dark palette):
  LINE #58a6ff · MARK/TEXT #e9edf4 · BACKDROP #0f1319. The backdrop rect is
  painted by DEFAULT and covers the whole viewBox, because both contrast
  auditors otherwise assume a ``#ffffff`` plane (scripts/check_svg_contrast.py
  ``find_background`` fallback; tools/check_sparkline_contrast.py A2) and the
  dark-mode marks would be judged against the wrong surface. ``--transparent``
  is for embedders that own the background and accept that audit.

Violation kinds (each ``{row, kind, detail}``; ``row`` is the 0-based value
index, -1 for payload-level): ``read_error`` is mapped to rc 1 by the CLI,
everything else to rc 2:
    bad_json / bad_input / values_missing / values_not_list / empty_values
    too_few_values / value_not_numeric / value_not_finite
    name_not_string / unit_not_string / caption_not_string
    labels_not_list / label_count_mismatch / label_not_string
    id_not_identifier / bad_size

Exit codes: 0 = SVG emitted, 2 = violations, 1 = usage/IO error.
CLI:
    --input PATH   spec JSON or bare array ('-' = stdin), required
    --out PATH     write SVG here (default: stdout)
    --title TEXT   override the accessible name
    --id PREFIX    id namespace (default: linespark)
    --width N --height N  viewBox box (default: 240 48)
    --transparent  do not paint the backdrop rect
    --json         one-line {"schema","sha256","bytes",...} on stdout
Importable API: ``build_svg(spec, title=None, ident="linespark",
width=240.0, height=48.0, opaque=True)`` returns ``(svg_text, violations)``.
No timestamps, no network, no git.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/svg-line-spark/v1"
VERSION = "1.0.0"

MAX_POINTS = 120          # rendered vertices; 60 envelope buckets x 2
MAX_LABEL = 24            # G3: labels are truncated to this many characters
PAD_L, PAD_R = 4.0, 4.0
PAD_T, PAD_B = 12.0, 12.0  # headroom for the marker tags inside the viewBox
MIN_W, MIN_H = 48.0, 24.0
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")

LINE = "#58a6ff"
MARK = "#e9edf4"
BACKDROP = "#0f1319"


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


def _esc_text(s: str) -> str:
    return escape(s)


def _esc_attr(s: str) -> str:
    return escape(s, {'"': "&quot;"})


def _short(s: str) -> str:
    """G3: truncate a label for tags and the desc."""
    return s if len(s) <= MAX_LABEL else s[:MAX_LABEL - 1] + "\u2026"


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
        raise _Bad(-1, "empty_values", "'values' is empty; a line spark needs "
                                       ">= 2 numbers")
    nums: List[float] = []
    for i, v in enumerate(vals):
        f = _num(v)
        if f is None:
            raise _Bad(i, "value_not_numeric", f"values[{i}] is {v!r}, not a "
                                               "number")
        if not math.isfinite(f):
            raise _Bad(i, "value_not_finite", f"values[{i}] is {f}; nan/inf "
                                              "rejected")
        nums.append(f)
    if len(nums) < 2:
        raise _Bad(-1, "too_few_values", f"a line spark needs >= 2 values, got "
                                         f"{len(nums)}")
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
                raise _Bad(i, "label_not_string", f"labels[{i}] is {lab!r}, not "
                                                  "a string")
        out["labels"] = labels
    else:
        out["labels"] = None
    return out


def _envelope(values: List[float]) -> Tuple[List[Tuple[int, float]], bool]:
    """G2: (index, value) vertices, envelope-decimated when len > MAX_POINTS.

    Each of the 60 contiguous buckets contributes its minimum and its maximum
    in original index order, so the global minimum and maximum always survive
    as rendered vertices and x positions stay on the original index axis.
    """
    n = len(values)
    if n <= MAX_POINTS:
        return list(enumerate(values)), False
    buckets = MAX_POINTS // 2
    edges = [i * n // buckets for i in range(buckets + 1)]
    out: List[Tuple[int, float]] = []
    for b in range(buckets):
        lo, hi = edges[b], edges[b + 1]
        if lo >= hi:
            continue
        i_min = lo
        i_max = lo
        for i in range(lo + 1, hi):
            if values[i] < values[i_min]:
                i_min = i
            if values[i] > values[i_max]:
                i_max = i
        for i in sorted({i_min, i_max}):
            out.append((i, values[i]))
    return out, True


def _trend(first: float, last: float) -> str:
    tol = 1e-9 * max(1.0, abs(first), abs(last))
    if abs(last - first) <= tol:
        return "flat"
    return "up" if last > first else "down"


def build_svg(spec: Any, title: Optional[str] = None,
              ident: str = "linespark", width: float = 240.0,
              height: float = 48.0,
              opaque: bool = True) -> Tuple[str, List[Dict[str, Any]]]:
    """Return (svg_text, violations). Pure: never touches the filesystem."""
    violations: List[Dict[str, Any]] = []
    try:
        if not ID_RE.match(ident):
            raise _Bad(-1, "id_not_identifier",
                       f"--id {ident!r} must match [A-Za-z][A-Za-z0-9_-]*")
        if not (_num(width) and width >= MIN_W and _num(height)
                and height >= MIN_H):
            raise _Bad(-1, "bad_size", f"box {width}x{height} needs "
                                       f"width>={MIN_W:g}, height>={MIN_H:g}")
        parsed = _parse(spec)
    except _Bad as bad:
        return "", [bad.violation]

    values = parsed["values"]
    labels = parsed["labels"]
    unit = parsed["unit"]
    n = len(values)
    verts, decimated = _envelope(values)
    vmin, vmax = min(values), max(values)
    imin = values.index(vmin)
    imax = values.index(vmax)
    flat = vmax == vmin
    span = vmax - vmin
    plot_w = width - PAD_L - PAD_R
    plot_h = height - PAD_T - PAD_B

    def x_of(i: int) -> float:
        return PAD_L + (i / (n - 1)) * plot_w

    def y_of(v: float) -> float:
        if flat:
            return PAD_T + plot_h / 2
        return PAD_T + (vmax - v) / span * plot_h

    def where(i: int) -> str:
        if labels:
            return _short(labels[i])
        return f"position {i + 1}"

    trend = _trend(values[0], values[-1])
    name = title or parsed["name"] or "Line spark chart"
    subject = f" of {name}" if (title or parsed["name"]) else ""

    parts = [f"Line sparkline{subject}: {n} values"]
    if decimated:
        parts.append(f"envelope-decimated to {len(verts)} rendered vertices "
                     f"(60 buckets, each keeping its minimum and maximum)")
    if unit:
        parts.append("unit " + unit)
    if flat:
        parts.append(f"constant {_fmt(vmin)}{unit}")
    else:
        parts.append(f"maximum {_fmt(vmax)}{unit} at {where(imax)}")
        parts.append(f"minimum {_fmt(vmin)}{unit} at {where(imin)}")
        parts.append(f"first {_fmt(values[0])}{unit}, last "
                     f"{_fmt(values[-1])}{unit}, trend {trend}")
        parts.append(f"scale spans {_fmt(vmin)} to {_fmt(vmax)}, not "
                     f"zero-based")
        parts.append("up triangle marks the maximum, down triangle marks the "
                     "minimum, ring marks the last value")
    if parsed["caption"]:
        parts.append("caption: " + _short(parsed["caption"]))
    desc = "; ".join(parts) + "."

    label = (f"Line sparkline{subject}: {n} values, trend {trend}, "
             f"max {_fmt(vmax)}{unit}, min {_fmt(vmin)}{unit}")

    tid, did = f"{ident}-t", f"{ident}-d"
    lines: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'viewBox="0 0 {_px(width)} {_px(height)}" '
        f'preserveAspectRatio="xMidYMid meet" '
        f'aria-label="{_esc_attr(label)}" aria-describedby="{did}">',
        f'<title id="{tid}">{_esc_text(name)}</title>',
        f'<desc id="{did}">{_esc_text(desc)}</desc>',
    ]
    if opaque:
        lines.append(f'<rect x="0" y="0" width="{_px(width)}" '
                     f'height="{_px(height)}" fill="{BACKDROP}"/>')

    pts = " ".join(f"{_px(x_of(i))},{_px(y_of(v))}" for i, v in verts)
    lines.append(f'<polyline points="{pts}" fill="none" stroke="{LINE}" '
                 f'stroke-width="1.5" stroke-linejoin="round" '
                 f'stroke-linecap="round"/>')

    def tag(i: int, v: float, word: str, above: bool) -> str:
        x = min(max(x_of(i), 16.0), width - 16.0)
        y = y_of(v) - 4.0 if above else y_of(v) + 9.0
        y = min(max(y, 8.0), height - 2.0)
        tip = f"{word} {where(i)}: {_fmt(v)}{unit}"
        return (f'<text x="{_px(x)}" y="{_px(y)}" font-family="sans-serif" '
                f'font-size="7" fill="{MARK}" text-anchor="middle">'
                f'{_esc_text(word + " " + _fmt(v))}'
                f'<title>{_esc_text(tip)}</title></text>')

    def marker(i: int, v: float, up: bool) -> str:
        x, y = x_of(i), y_of(v)
        d = -4.0 if up else 4.0
        tri = (f"{_px(x)},{_px(y + d)} {_px(x - 3)},{_px(y - d * 0.5)} "
               f"{_px(x + 3)},{_px(y - d * 0.5)}")
        word = "max" if up else "min"
        return (f'<polygon points="{tri}" fill="{MARK}">'
                f'<title>{_esc_text(word + " " + where(i) + ": " + _fmt(v) + unit)}'
                f'</title></polygon>')

    if flat:
        lines.append(tag(n - 1, vmin, "constant", True))
    else:
        lines.append(marker(imax, vmax, True))
        lines.append(tag(imax, vmax, "max", True))
        lines.append(marker(imin, vmin, False))
        lines.append(tag(imin, vmin, "min", False))
    lx, ly = x_of(n - 1), y_of(values[-1])
    lines.append(f'<circle cx="{_px(lx)}" cy="{_px(ly)}" r="2.5" '
                 f'fill="none" stroke="{MARK}" stroke-width="1">'
                 f'<title>{_esc_text("last " + where(n - 1) + ": " + _fmt(values[-1]) + unit)}'
                 f'</title></circle>')
    lines.append("</svg>")
    return "\n".join(lines) + "\n", violations


def stats(svg: str, spec: Any) -> Dict[str, Any]:
    """One-line envelope for --json. Deterministic; no clock."""
    parsed = _parse(spec)
    values = parsed["values"]
    verts, decimated = _envelope(values)
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest(),
        "bytes": len(svg.encode("utf-8")),
        "values": len(values),
        "rendered_vertices": len(verts),
        "decimated": decimated,
        "min": min(values),
        "max": max(values),
        "trend": _trend(values[0], values[-1]),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="svg_line_spark.py",
        description="Accessible SVG line-spark generator (value sequence -> "
                    "responsive SVG with min/max markers)")
    ap.add_argument("--input", required=True,
                    help="spec JSON / bare array ('-' = stdin)")
    ap.add_argument("--out", help="write SVG here (default stdout)")
    ap.add_argument("--title", help="override the accessible name")
    ap.add_argument("--id", default="linespark", help="id namespace")
    ap.add_argument("--width", type=float, default=240.0)
    ap.add_argument("--height", type=float, default=48.0)
    ap.add_argument("--transparent", action="store_true",
                    help="do not paint the backdrop rect")
    ap.add_argument("--json", action="store_true",
                    help="one-line stats envelope on stdout instead of the SVG")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)

    if args.input == "-":
        raw = sys.stdin.read()
    else:
        try:
            raw = Path(args.input).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"linespark: read_error {args.input}: "
                  f"{exc.strerror or exc}", file=sys.stderr)
            return 1
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"linespark: bad_json {args.input}: {exc}", file=sys.stderr)
        return 2

    svg, violations = build_svg(payload, title=args.title, ident=args.id,
                                width=args.width, height=args.height,
                                opaque=not args.transparent)
    if not svg:
        for v in violations:
            print(f"linespark: [{v['row']}] {v['kind']}: {v['detail']}",
                  file=sys.stderr)
        return 2
    if args.out:
        try:
            Path(args.out).write_text(svg, encoding="utf-8")
        except OSError as exc:
            print(f"linespark: write_error {args.out}: "
                  f"{exc.strerror or exc}", file=sys.stderr)
            return 1
    if args.json:
        sys.stdout.write(json.dumps(stats(svg, payload), sort_keys=True) + "\n")
    elif not args.out:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
