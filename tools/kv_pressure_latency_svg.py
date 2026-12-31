#!/usr/bin/env python3
"""kv_pressure_latency_svg.py — dark-theme zero-CDN latency-vs-KV-pressure
scatter SVG generator (schema l3-portfolio/kv-pressure-latency/v1).

Renders per-request (kv_cache pressure %, latency ms) points into ONE
accessible scatter chart for ``kv-slo-bench`` traces: x = KV-cache pressure
(DERIVED, never typed: ``pressure_pct = 100 * kv_used / kv_total``), y =
latency ms, optional dashed SLO line, worst point DIRECT-labelled. Sibling
of ``tools/latency_cost_scatter.py`` (latency vs cost) and
``tools/trace_latency_waterfall_svg.py``; new here: the pressure axis +
the SLO verdict colour law.

Contract (stdlib-only, deterministic, read-only input):
  ``--input`` JSON ``{"schema": "l3-portfolio/kv-pressure-latency/v1",
  "title": str?, "source": str?, "slo_ms": num?, "points": [{"id": str,
  "kv_used": num, "kv_total": num, "latency_ms": num, "ttft_ms": num?},
  ...]}``.

Laws:
  - derive law: ``pressure_pct = 100 * kv_used / kv_total`` computed by the
    tool; ``kv_total <= 0`` or non-numeric kv fields are a violation
    (never a silent 0).
  - axis law: x is the FIXED 0..100 pressure axis with quarter ticks
    (0%/25%/50%/75%/100%); y is 0..``max(1, max_latency*1.05)`` with
    quarter ticks labelled ``%g`` (latency_percentile_distribution law).
  - verdict law: with ``slo_ms`` present, points strictly above it render
    ``ACCENT`` (breach) and the rest ``GOOD`` (within SLO); without it,
    every point renders ``ACCENT`` and the footer says colour carries no
    verdict (never colour-alone: the per-point ``<title>`` + root
    ``<desc>`` carry the numbers in words).
  - worst-point law: the max-latency point (ties -> FIRST in input order)
    gets a direct ``{id} {lat} ms @ {pct}%`` label clamped inside the plot.
  - a11y law: root ``<svg role="img" aria-labelledby="kpl-title
    kpl-desc">``; ``<title id>``/``<desc id>`` FIRST TWO CHILDREN; the
    desc enumerates every point (id, pressure, latency, ttft when given)
    and names the worst point; every point ``<g>`` owns a ``<title>``.
  - interactivity law: CSS-only hover/focus stroke emphasis; points carry
    ``tabindex="0"``. NO ``<script>``, zero-CDN (no ``<link>``,
    ``<image>``, ``xlink:href``, ``url()`` outside the xmlns).
  - determinism: same input -> byte-identical SVG; no timestamps, no
    network, no git; all coordinates rounded.
  - rc law: 0 = chart emitted; 2 = violations (fail-closed, reasons on
    stderr); 1 = usage/IO error.

Violation kinds (each ``{"row": int, "kind": str, "detail": str}``,
sorted by ``(row, kind)``; ``row`` = 0-based point index, -1 corpus):
    bad_schema / points_missing / points_not_list / empty_points (row -1)
    bad_slo                                                              (row -1)
    point_missing_id / point_kv_bad / point_latency_not_numeric          (row i)

CLI:
    --input PATH   trace JSON (required)
    --out PATH     write SVG here (atomic mkstemp+rename; default stdout)
    --title TEXT   override the chart title
    --json         compact one-line {"sha256","bytes","rows"} payload

Importable API: ``build_svg(payload, title=None)`` returns
``(svg_text, violations)``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/kv-pressure-latency/v1"

# w80 dark palette (shared with benchmark_bars_svg.py family).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

W = 760
H = 420
ML = 64            # left margin (y tick labels)
MR = 16
MT = 76            # top margin (title + header rule)
MB = 64            # bottom margin (x tick labels + axis title)
PLOT_W = W - ML - MR
PLOT_H = H - MT - MB

_STYLE = (
    "g.kpl-pt{cursor:default}"
    "g.kpl-pt:hover circle,g.kpl-pt:focus circle{"
    "stroke:#e9edf4;stroke-width:1.5}"
    "g.kpl-pt:focus{outline:none}"
)


def _violation(row: int, kind: str, detail: str) -> Dict[str, Any]:
    return {"row": row, "kind": kind, "detail": detail}


def _fmt(v: float) -> str:
    return f"{v:g}"


def build_svg(
    payload: Any, title: Optional[str] = None
) -> Tuple[str, List[Dict[str, Any]]]:
    """Render the latency-vs-KV-pressure SVG. Returns (svg, violations)."""
    violations: List[Dict[str, Any]] = []

    if not isinstance(payload, dict):
        violations.append(_violation(-1, "bad_schema", "top-level JSON is not an object"))
        return "", violations
    schema = payload.get("schema")
    if schema != SCHEMA:
        violations.append(
            _violation(-1, "bad_schema", f"schema must be {SCHEMA!r}, got {schema!r}")
        )
        return "", violations
    points = payload.get("points")
    if points is None:
        violations.append(_violation(-1, "points_missing", "no 'points' key"))
        return "", violations
    if not isinstance(points, list):
        violations.append(_violation(-1, "points_not_list", "'points' is not a list"))
        return "", violations
    if not points:
        violations.append(_violation(-1, "empty_points", "points list is empty"))
        return "", violations
    slo = payload.get("slo_ms")
    if slo is not None:
        if isinstance(slo, bool) or not isinstance(slo, (int, float)) or float(slo) < 0:
            violations.append(
                _violation(-1, "bad_slo", f"slo_ms must be a number >= 0, got {slo!r}")
            )
            slo = None
        else:
            slo = float(slo)

    # Validate + flatten (input order preserved everywhere).
    pts: List[Dict[str, Any]] = []
    for i, p in enumerate(points):
        if not isinstance(p, dict):
            violations.append(_violation(i, "point_missing_id", f"point #{i} is not an object"))
            continue
        pid = p.get("id")
        if not isinstance(pid, str) or not pid.strip():
            violations.append(_violation(i, "point_missing_id", f"point #{i} has no id"))
            pid = f"(point #{i})"
        ku, kt = p.get("kv_used"), p.get("kv_total")
        press = None
        if (isinstance(ku, bool) or isinstance(kt, bool)
                or not isinstance(ku, (int, float)) or not isinstance(kt, (int, float))
                or float(kt) <= 0):
            violations.append(
                _violation(i, "point_kv_bad",
                           f"point {pid!r}: kv_used/kv_total must be numbers, kv_total > 0")
            )
        else:
            press = 100.0 * float(ku) / float(kt)
        lat = p.get("latency_ms")
        if isinstance(lat, bool) or not isinstance(lat, (int, float)) or float(lat) < 0:
            violations.append(
                _violation(i, "point_latency_not_numeric",
                           f"point {pid!r}: latency_ms is not a number >= 0")
            )
            lat = None
        ttft = p.get("ttft_ms")
        if ttft is not None and (isinstance(ttft, bool) or not isinstance(ttft, (int, float))):
            ttft = None
        if press is not None and lat is not None:
            pts.append({"id": pid, "press": press, "lat": float(lat), "ttft": ttft})

    if violations:
        violations.sort(key=lambda v: (v["row"], v["kind"]))
        return "", violations

    chart_title = title or payload.get("title") or "KV-cache pressure vs latency"
    source = payload.get("source")

    max_lat = max(p["lat"] for p in pts)
    y_max = max(1.0, max_lat * 1.05)
    worst_i = max(range(len(pts)), key=lambda i: (pts[i]["lat"], -i))

    def x_of(press: float) -> float:
        return round(ML + (press / 100.0) * PLOT_W, 1)

    def y_of(lat: float) -> float:
        return round(MT + PLOT_H - (lat / y_max) * PLOT_H, 1)

    out: List[str] = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="kpl-title kpl-desc">'
    )
    out.append(f'<title id="kpl-title">{escape(str(chart_title))}</title>')
    desc_parts = [
        f"{p['id']}: pressure {p['press']:.1f}%, latency {_fmt(p['lat'])} ms"
        + (f", ttft {_fmt(p['ttft'])} ms" if p["ttft"] is not None else "")
        for p in pts
    ]
    wp = pts[worst_i]
    desc_parts.append(
        f"worst point: {wp['id']} at {_fmt(wp['lat'])} ms and {wp['press']:.1f}% pressure"
    )
    if slo is not None:
        desc_parts.append(f"SLO line at {_fmt(slo)} ms; points above it are breaches")
    out.append(f'<desc id="kpl-desc">{escape(" · ".join(desc_parts))}</desc>')
    out.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="{BG}"/>')
    out.append(f'<style>{_STYLE}</style>')

    out.append(
        f'<text x="12" y="30" font-size="15" fill="{TEXT}">'
        f'{escape(str(chart_title))}</text>'
    )
    if source:
        out.append(
            f'<text x="12" y="48" font-size="10" fill="{MUTED}">'
            f'{escape(str(source))}</text>'
        )
    out.append(
        f'<line x1="8" y1="56" x2="{W - 8}" y2="56" stroke="{GRID}" stroke-width="1"/>'
    )

    # Axes + quarter ticks.
    base_y = MT + PLOT_H
    for f in (0.0, 0.25, 0.5, 0.75, 1.0):
        tx = x_of(f * 100.0)
        out.append(
            f'<line x1="{tx}" y1="{base_y}" x2="{tx}" y2="{base_y + 5}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{tx}" y="{base_y + 17}" font-size="9.5" fill="{MUTED}" '
            f'text-anchor="middle">{f * 100:.0f}%</text>'
        )
        ty = y_of(f * y_max)
        out.append(
            f'<line x1="{ML - 5}" y1="{ty}" x2="{ML}" y2="{ty}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{ML - 8}" y="{ty + 3}" font-size="9.5" fill="{MUTED}" '
            f'text-anchor="end">{_fmt(f * y_max)}</text>'
        )
    out.append(
        f'<line x1="{ML}" y1="{MT}" x2="{ML}" y2="{base_y}" '
        f'stroke="{GRID}" stroke-width="1"/>'
    )
    out.append(
        f'<line x1="{ML}" y1="{base_y}" x2="{ML + PLOT_W}" y2="{base_y}" '
        f'stroke="{GRID}" stroke-width="1"/>'
    )
    out.append(
        f'<text x="{ML + PLOT_W / 2}" y="{H - 18}" font-size="10.5" fill="{MUTED}" '
        f'text-anchor="middle">KV-cache pressure (% of cache)</text>'
    )
    out.append(
        f'<text x="16" y="{MT + PLOT_H / 2}" font-size="10.5" fill="{MUTED}" '
        f'text-anchor="middle" transform="rotate(-90 16 {MT + PLOT_H / 2})">'
        f'latency (ms)</text>'
    )

    # SLO line.
    if slo is not None:
        sy = y_of(min(slo, y_max))
        out.append(
            f'<line x1="{ML}" y1="{sy}" x2="{ML + PLOT_W}" y2="{sy}" '
            f'stroke="{MUTED}" stroke-width="1.5" stroke-dasharray="6 4"/>'
        )
        out.append(
            f'<text x="{ML + PLOT_W - 4}" y="{sy - 5}" font-size="10" '
            f'fill="{MUTED}" text-anchor="end">SLO {_fmt(slo)} ms</text>'
        )

    # Points.
    for i, p in enumerate(pts):
        cx, cy = x_of(p["press"]), y_of(p["lat"])
        if slo is not None:
            fill = ACCENT if p["lat"] > slo else GOOD
        else:
            fill = ACCENT
        tip = (f"{p['id']}: pressure {p['press']:.1f}%, "
               f"latency {_fmt(p['lat'])} ms")
        if p["ttft"] is not None:
            tip += f", ttft {_fmt(p['ttft'])} ms"
        if slo is not None:
            tip += " — SLO breach" if p["lat"] > slo else " — within SLO"
        out.append(f'<g class="kpl-pt" tabindex="0"><title>{escape(tip)}</title>')
        out.append(f'<circle cx="{cx}" cy="{cy}" r="4.5" fill="{fill}"/>')
        out.append("</g>")
        if i == worst_i:
            lx = min(cx + 10, ML + PLOT_W - 120)
            ly = max(cy - 8, MT + 12)
            out.append(
                f'<text x="{lx}" y="{ly}" font-size="10" fill="{TEXT}">'
                f'{escape(p["id"])} {_fmt(p["lat"])} ms @ {p["press"]:.1f}%</text>'
            )

    # Footer legend (colour law: never colour alone).
    footer = ("ACCENT = SLO breach · GOOD = within SLO" if slo is not None
              else "no SLO line — colour carries no verdict; numbers are in the tooltips")
    out.append(
        f'<text x="12" y="{H - 4}" font-size="9.5" fill="{MUTED}">'
        f'{escape(footer)}</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n", []


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".svg.tmp")
    try:
        with open(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        Path(tmp).replace(path)
    except BaseException:
        try:
            Path(tmp).unlink()
        except OSError:
            pass
        raise


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", required=True,
                    help=f"trace JSON (schema {SCHEMA})")
    ap.add_argument("--out", default="", help="write SVG here (atomic); default stdout")
    ap.add_argument("--title", default="", help="override the chart title")
    ap.add_argument("--json", action="store_true",
                    help="compact sha256/bytes/rows payload on stdout")
    args = ap.parse_args(argv)

    src = Path(args.input)
    try:
        raw = src.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"read_error: {src}: {exc}", file=sys.stderr)
        return 1
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"bad_json: {src}: {exc}", file=sys.stderr)
        return 1

    svg, violations = build_svg(payload, title=args.title or None)
    if violations:
        for v in violations:
            print(f"violation row={v['row']} kind={v['kind']}: {v['detail']}",
                  file=sys.stderr)
        return 2

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(out_path, svg)
    elif not args.json:
        sys.stdout.write(svg)

    if args.json:
        rows = svg.count('class="kpl-pt"')
        print(json.dumps(
            {"sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest(),
             "bytes": len(svg.encode("utf-8")),
             "rows": rows},
            separators=(",", ":"),
        ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
