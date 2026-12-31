#!/usr/bin/env python3
"""token_burn_sparkline_svg.py — dark-theme zero-CDN token-burn SVG
sparkline generator (schema l3-portfolio/token-burn-sparkline/v1).

Renders per-iteration token burn for several agent-trace loops (as read by
``agent-zombie-trace`` from an OTel spans JSONL export) into stacked
sparkline rows: one polyline per loop, burn DERIVED never typed
(``burn[i] = input_tokens[i] + output_tokens[i]``), a shared y-scale across
series, DIRECT end labels (name + Σtotal), and the zombie law — a loop of
>= 3 iterations whose output tokens are ALL zero burns without producing
output and gets an explicit ``ZOMBIE`` text tag (colour never alone).
Sibling of ``tools/multi_turn_degradation_sparkline.py`` (SVG+HTML page)
and ``tools/pass_rate_trend_sparkline_card_html.py``; new here: the pure
SVG sparkline with the zombie-tag law.

Contract (stdlib-only, deterministic, read-only input):
  ``--input`` JSON ``{"schema": "l3-portfolio/token-burn-sparkline/v1",
  "title": str?, "source": str?, "budget": int?, "series": [{"name": str,
  "input_tokens": [int >= 0], "output_tokens": [int >= 0]}, ...]}``.

Laws:
  - derive law: burn per iteration = input + output; totals = sum(burn);
    a series with non-integer, negative or bool tokens is a violation
    (never a silent 0); equal-length lists per series (mismatch ->
    ``series_lengths_mismatch``).
  - zombie law: ``len >= 3 AND every output token == 0`` -> the series is
    a SILENT ZOMBIE: ACCENT stroke + an explicit ``ZOMBIE`` text tag in
    the end label; otherwise GOOD stroke. The tag is TEXT, never colour
    alone.
  - scale law: ONE shared y-scale — ``vmax = max(1, max burn over all
    series)``; every band maps v -> ``bottom - (v / vmax) * plot_h``
    (comparability across series is the point of the chart).
  - label law: every series is labelled at its own LAST vertex with the
    name (truncated at 22 chars + ``…``) and ``Σ{total}``; the reader
    never crosses a legend to attribute a line.
  - budget law: optional ``budget`` (int >= 0 per iteration) draws one
    MUTED dashed line per band at ``y_of(budget)`` plus a footer note;
    ``vmax`` is raised to cover it (``max(vmax, budget)``).
  - a11y law: root ``<svg role="img" aria-labelledby="tbs-title
    tbs-desc">``; ``<title id>``/``<desc id>`` FIRST TWO CHILDREN; the
    desc enumerates every series (name, iterations, totals, in/out split,
    zombie verdict) in words; every band ``<g>`` owns a ``<title>``.
  - zero-CDN law: no ``<script>``, ``<link>``, ``<image>``, ``xlink:href``
    or ``url()``; CSS-only hover/focus emphasis; bands carry
    ``tabindex="0"``. Determinism: same input -> byte-identical SVG; no
    timestamps, no network, no git; all coordinates rounded.
  - rc law: 0 = chart emitted; 2 = violations (fail-closed, reasons on
    stderr); 1 = usage/IO error.

Violation kinds (each ``{"row": int, "kind": str, "detail": str}``,
sorted by ``(row, kind)``; ``row`` = 0-based series index, -1 corpus):
    bad_schema / series_missing / series_not_list / empty_series /
    bad_budget                                                        (row -1)
    series_missing_name / series_tokens_missing / series_tokens_not_list
    series_token_not_numeric / series_lengths_mismatch                (row i)

CLI:
    --input PATH   series JSON (required)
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

SCHEMA = "l3-portfolio/token-burn-sparkline/v1"

# w80 dark palette (shared with benchmark_bars_svg.py family).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

W = 760
PLOT_X0 = 24
PLOT_X1 = 560            # sparkline plot right edge (labels live right)
BAND_H = 64
TOP = 92
NAME_LIMIT = 22
MIN_ZOMBIE_RUN = 3

_STYLE = (
    "g.tbs-band{cursor:default}"
    "g.tbs-band:hover polyline,g.tbs-band:focus polyline{"
    "stroke-width:3}"
    "g.tbs-band:focus{outline:none}"
)


def _violation(row: int, kind: str, detail: str) -> Dict[str, Any]:
    return {"row": row, "kind": kind, "detail": detail}


def _trunc(name: str, limit: int) -> str:
    if len(name) > limit:
        return name[: limit - 1] + "\u2026"
    return name


def build_svg(
    payload: Any, title: Optional[str] = None
) -> Tuple[str, List[Dict[str, Any]]]:
    """Render the token-burn sparkline SVG. Returns (svg, violations)."""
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
    series = payload.get("series")
    if series is None:
        violations.append(_violation(-1, "series_missing", "no 'series' key"))
        return "", violations
    if not isinstance(series, list):
        violations.append(_violation(-1, "series_not_list", "'series' is not a list"))
        return "", violations
    if not series:
        violations.append(_violation(-1, "empty_series", "series list is empty"))
        return "", violations
    budget = payload.get("budget")
    if budget is not None:
        if isinstance(budget, bool) or not isinstance(budget, int) or budget < 0:
            violations.append(
                _violation(-1, "bad_budget", f"budget must be an int >= 0, got {budget!r}")
            )
            budget = None

    # Validate + flatten (input order preserved).
    parsed: List[Dict[str, Any]] = []
    for i, s in enumerate(series):
        if not isinstance(s, dict):
            violations.append(
                _violation(i, "series_missing_name", f"series #{i} is not an object")
            )
            continue
        name = s.get("name")
        if not isinstance(name, str) or not name.strip():
            violations.append(
                _violation(i, "series_missing_name", f"series #{i} has no name")
            )
            name = f"(series #{i})"
        ins, outs = s.get("input_tokens"), s.get("output_tokens")
        bad = False
        if ins is None or outs is None:
            violations.append(
                _violation(i, "series_tokens_missing",
                           f"series {name!r} needs input_tokens and output_tokens lists")
            )
            bad = True
        elif not isinstance(ins, list) or not isinstance(outs, list):
            violations.append(
                _violation(i, "series_tokens_not_list",
                           f"series {name!r}: token fields must be lists")
            )
            bad = True
        else:
            for tag, arr in (("input_tokens", ins), ("output_tokens", outs)):
                for v in arr:
                    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                        violations.append(
                            _violation(i, "series_token_not_numeric",
                                       f"series {name!r}: {tag} has a non-negative-int "
                                       f"violation at {v!r}")
                        )
                        bad = True
                        break
                if bad:
                    break
            if not bad and len(ins) != len(outs):
                violations.append(
                    _violation(i, "series_lengths_mismatch",
                               f"series {name!r}: input/output token lists differ in length")
                )
                bad = True
            if not bad and not ins:
                violations.append(
                    _violation(i, "series_tokens_not_list",
                               f"series {name!r}: token lists are empty")
                )
                bad = True
        if bad:
            continue
        burn = [a + b for a, b in zip(ins, outs)]
        zombie = len(ins) >= MIN_ZOMBIE_RUN and all(o == 0 for o in outs)
        parsed.append({"name": name, "ins": ins, "outs": outs,
                       "burn": burn, "zombie": zombie})

    if violations:
        violations.sort(key=lambda v: (v["row"], v["kind"]))
        return "", violations

    chart_title = title or payload.get("title") or "Agent-trace token burn per iteration"
    source = payload.get("source")

    vmax = max(1, max(max(s["burn"]) for s in parsed))
    if budget is not None:
        vmax = max(vmax, budget)
    n = len(parsed)
    h = TOP + n * BAND_H + 26
    plot_w = PLOT_X1 - PLOT_X0

    def y_of(v: float, band_top: float) -> float:
        return round(band_top + BAND_H - 10 - (v / vmax) * (BAND_H - 20), 1)

    def x_of(i: int, count: int) -> float:
        if count <= 1:
            return round(PLOT_X0 + plot_w / 2, 1)
        return round(PLOT_X0 + (i / (count - 1)) * plot_w, 1)

    out: List[str] = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
        f'viewBox="0 0 {W} {h}" role="img" aria-labelledby="tbs-title tbs-desc">'
    )
    out.append(f'<title id="tbs-title">{escape(str(chart_title))}</title>')
    desc_parts = []
    for s in parsed:
        desc_parts.append(
            f"{s['name']}: {len(s['burn'])} iterations, total {sum(s['burn'])} tokens "
            f"(in {sum(s['ins'])}, out {sum(s['outs'])})"
            + (" — silent zombie, no output" if s["zombie"] else "")
        )
    out.append(f'<desc id="tbs-desc">{escape(" · ".join(desc_parts))}</desc>')
    out.append(f'<rect x="0" y="0" width="{W}" height="{h}" fill="{BG}"/>')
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
    data_max = max(max(s["burn"]) for s in parsed)
    out.append(
        f'<text x="12" y="64" font-size="9.5" fill="{MUTED}">'
        f'shared y-scale: max burn {data_max} tokens/iteration'
        + (f" · budget line {budget}/iter" if budget is not None else "")
        + "</text>"
    )
    out.append(
        f'<line x1="8" y1="72" x2="{W - 8}" y2="72" stroke="{GRID}" stroke-width="1"/>'
    )

    for i, s in enumerate(parsed):
        band_top = TOP + i * BAND_H
        stroke = ACCENT if s["zombie"] else GOOD
        out.append(f'<g class="tbs-band" tabindex="0">')
        tip = (s["name"] + ": total " + str(sum(s["burn"])) + " tokens over "
               + str(len(s["burn"])) + " iterations (in " + str(sum(s["ins"]))
               + ", out " + str(sum(s["outs"])) + ")"
               + (" — ZOMBIE (no output)" if s["zombie"] else ""))
        out.append(f'<title>{escape(tip)}</title>')
        # Band baseline.
        base_y = band_top + BAND_H - 10
        out.append(
            f'<line x1="{PLOT_X0}" y1="{base_y}" x2="{PLOT_X1}" y2="{base_y}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        # Budget line.
        if budget is not None:
            by = y_of(budget, band_top)
            out.append(
                f'<line x1="{PLOT_X0}" y1="{by}" x2="{PLOT_X1}" y2="{by}" '
                f'stroke="{MUTED}" stroke-width="1" stroke-dasharray="5 4"/>'
            )
        # Polyline + vertices.
        pts = " ".join(
            f"{x_of(j, len(s['burn']))},{y_of(v, band_top)}"
            for j, v in enumerate(s["burn"])
        )
        out.append(
            f'<polyline class="tbs-line" points="{pts}" fill="none" '
            f'stroke="{stroke}" stroke-width="2" stroke-linejoin="round"/>'
        )
        for j, v in enumerate(s["burn"]):
            out.append(
                f'<circle cx="{x_of(j, len(s["burn"]))}" cy="{y_of(v, band_top)}" '
                f'r="2.5" fill="{stroke}"/>'
            )
        # DIRECT end label at the last vertex.
        lx = x_of(len(s["burn"]) - 1, len(s["burn"])) + 10
        ly = y_of(s["burn"][-1], band_top) + 4
        tag = "  ZOMBIE" if s["zombie"] else ""
        out.append(
            f'<text x="{lx}" y="{ly}" font-size="10.5" fill="{TEXT}">'
            f'{escape(_trunc(s["name"], NAME_LIMIT))} \u03a3{sum(s["burn"])}{tag}</text>'
        )
        out.append("</g>")

    fy = TOP + n * BAND_H + 14
    out.append(
        f'<text x="12" y="{fy}" font-size="9.5" fill="{MUTED}">'
        f'GOOD = produces output · ACCENT + ZOMBIE = silent zombie (>= '
        f'{MIN_ZOMBIE_RUN} iterations, zero output tokens)</text>'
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
                    help=f"series JSON (schema {SCHEMA})")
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
        rows = svg.count('class="tbs-band"')
        print(json.dumps(
            {"sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest(),
             "bytes": len(svg.encode("utf-8")),
             "rows": rows},
            separators=(",", ":"),
        ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
