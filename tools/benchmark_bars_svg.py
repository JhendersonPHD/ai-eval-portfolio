#!/usr/bin/env python3
"""benchmark_bars_svg.py — interactive dark-theme benchmark-comparison
horizontal bar-chart SVG generator (schema l3-portfolio/benchmark-bars/v1).

Renders synthetic model-eval pass-rate JSON into ONE crisp accessible
horizontal bar-chart SVG: one row per (benchmark, model), grouped by
benchmark in INPUT order, best pass rate per benchmark emphasized.
Sibling of ``tools/pass_rate_bars.py`` (et6 wave 304: single-value
horizontal pass-rate bars, static) and ``tools/latency_boxplot_svg.py``
(w80 family: dark palette + role=img/aria-labelledby text-alternative
law). New here: grouped comparison + CSS-only interactivity.

Contract (stdlib-only, deterministic, read-only input):
  ``--input`` JSON ``{"schema": "l3-portfolio/benchmark-bars/v1",
  "title": str?, "benchmarks": [{"name": str, "models": [
  {"name": str, "pass_rate": float in [0,1], "n": int?}, ...]}, ...]}``.

Laws:
  - group law: benchmarks render in input order; models within a
    benchmark render in input order (never re-sorted — the caller owns
    the ranking, pass_rate_bars.py precedent).
  - bar law: bar width = ``round(MAX_W * pass_rate)``; the value label
    ``{rate*100:.1f}%`` is DIRECT text at the bar end (never colour
    alone); optional ``n`` rides in the per-row tooltip.
  - comparison law: the best ``pass_rate`` inside each benchmark gets
    ``GOOD``, ties all get ``GOOD``, the rest ``ACCENT``; ``--target T``
    independently draws one dashed vertical target line labelled
    ``target {T*100:.0f}%`` (colour law is target-independent).
  - interactivity law: CSS-only — an inline ``<style>`` inside the SVG
    gives every row ``:hover``/``:focus`` bar stroke+width emphasis and
    rows carry ``tabindex="0"`` + native ``<title>`` tooltips. NO
    ``<script>``, no external anything: zero-CDN law (no ``<link>``,
    ``<image>``, ``xlink:href``, ``url()`` outside the xmlns).
  - a11y law: root ``<svg role="img" aria-labelledby="bb-title
    bb-desc">``; ``<title id>`` and ``<desc id>`` are the FIRST TWO
    CHILDREN; the root ``<desc>`` enumerates every benchmark, model and
    rate in words (trend text, never "bar chart"); every row ``<g>``
    owns a ``<title>`` with the full name, rate and n.
  - truncation law: names longer than 28 chars truncate to 27 + ``…``
    in axis labels (32 for benchmark headers); full names survive in
    the per-row ``<title>``.
  - determinism: same input -> byte-identical SVG; no timestamps, no
    network, no git; all coordinates rounded.
  - rc law: 0 = chart emitted; 2 = violations (fail-closed, reason on
    stderr); 1 = usage/IO error.

Violation kinds (each ``{"row": int, "kind": str, "detail": str}``,
sorted by ``(row, kind)``; ``row`` is the 0-based FLAT row index across
all benchmarks, -1 for corpus-level kinds):
    bad_schema / benchmarks_missing / benchmarks_not_list / empty_rows  (row -1)
    benchmark_missing_name / benchmark_models_missing                   (row = group start)
    row_missing_name / row_not_object                                   (row i)
    row_pass_rate_not_numeric / row_pass_rate_out_of_range              (row i)
    row_n_not_numeric                                                   (row i)
    bad_target                                                          (row -1)
    read_error / bad_json                                               (row -1)

CLI:
    --input PATH   benchmark JSON (required)
    --out PATH     write SVG here (atomic mkstemp+rename; default stdout)
    --title TEXT   override the chart title
    --target F     optional target pass rate in [0, 1]
    --json         compact one-line {"sha256","bytes","rows"} payload (payload only; no SVG on stdout)

Importable API: ``build_svg(payload, target=None, title=None)`` returns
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

SCHEMA = "l3-portfolio/benchmark-bars/v1"

# w80 dark palette (shared with pass_rate_bars.py / reliability_diagram_svg.py).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

W = 760
ROW_H = 30
BAR_H = 18
GROUP_GAP = 16
TOP = 96
LABEL_X = 214          # right edge of the name column
BAR_X = 226            # bar origin
MAX_W = 440            # bar width at pass_rate 1.0
NAME_LIMIT = 28        # truncate model names at 27 chars + ellipsis
GROUP_NAME_LIMIT = 32  # truncate benchmark headers at 31 chars + ellipsis
AXIS_H = 40            # tick axis under the last group

_STYLE = (
    "g.bb-row{cursor:default}"
    "g.bb-row:hover rect.bb-bar,g.bb-row:focus rect.bb-bar{"
    "stroke:#e9edf4;stroke-width:1.5}"
    "g.bb-row:focus{outline:none}"
)


def _violation(row: int, kind: str, detail: str) -> Dict[str, Any]:
    return {"row": row, "kind": kind, "detail": detail}


def _fmt_pct(rate: float) -> str:
    return f"{rate * 100:.1f}%"


def _trunc(name: str, limit: int) -> str:
    if len(name) > limit:
        return name[: limit - 1] + "\u2026"
    return name


def _row_title(model_name: str, rate: float, n: Optional[int]) -> str:
    tip = f"{model_name}: pass rate {_fmt_pct(rate)}"
    if n is not None:
        tip += f" (n = {n})"
    return tip


def build_svg(
    payload: Any, target: Optional[float] = None, title: Optional[str] = None
) -> Tuple[str, List[Dict[str, Any]]]:
    """Render the benchmark-comparison SVG. Returns (svg, violations).

    ``violations`` empty + rc 0 when the chart rendered; non-empty means
    the caller must fail closed (rc 2) with the reasons on stderr.
    """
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
    benchmarks = payload.get("benchmarks")
    if benchmarks is None:
        violations.append(_violation(-1, "benchmarks_missing", "no 'benchmarks' key"))
        return "", violations
    if not isinstance(benchmarks, list):
        violations.append(_violation(-1, "benchmarks_not_list", "'benchmarks' is not a list"))
        return "", violations
    if not benchmarks:
        violations.append(_violation(-1, "empty_rows", "benchmarks list is empty"))
        return "", violations
    if target is not None and not (isinstance(target, (int, float)) and 0.0 <= float(target) <= 1.0):
        violations.append(_violation(-1, "bad_target", f"target must be in [0, 1], got {target!r}"))

    # Validate + flatten; keep input order everywhere.
    groups: List[Dict[str, Any]] = []  # {name, models: [{name, rate, n}], start}
    flat_i = 0
    for bench in benchmarks:
        if not isinstance(bench, dict):
            violations.append(_violation(flat_i, "row_not_object", f"benchmark #{flat_i} is not an object"))
            groups.append({"name": f"(benchmark #{flat_i})", "models": [], "start": flat_i, "bad": True})
            continue
        bname = bench.get("name")
        if not isinstance(bname, str) or not bname.strip():
            violations.append(_violation(flat_i, "benchmark_missing_name", f"benchmark #{flat_i} has no name"))
            bname = f"(benchmark #{flat_i})"
        models = bench.get("models")
        if models is None:
            violations.append(_violation(flat_i, "benchmark_models_missing", f"benchmark {bname!r} has no 'models'"))
            models = []
        elif not isinstance(models, list):
            violations.append(_violation(flat_i, "benchmark_models_missing", f"benchmark {bname!r}: 'models' is not a list"))
            models = []
        clean: List[Dict[str, Any]] = []
        for m in models:
            if not isinstance(m, dict):
                violations.append(_violation(flat_i, "row_not_object", f"row #{flat_i} is not an object"))
                flat_i += 1
                continue
            mname = m.get("name")
            if not isinstance(mname, str) or not mname.strip():
                violations.append(_violation(flat_i, "row_missing_name", f"row #{flat_i} has no name"))
                mname = f"(row #{flat_i})"
            rate = m.get("pass_rate")
            if not isinstance(rate, (int, float)) or isinstance(rate, bool):
                violations.append(
                    _violation(flat_i, "row_pass_rate_not_numeric", f"row #{flat_i}: pass_rate is not numeric")
                )
                rate = None
            elif not (0.0 <= float(rate) <= 1.0):
                violations.append(
                    _violation(flat_i, "row_pass_rate_out_of_range", f"row #{flat_i}: pass_rate {rate} outside [0, 1]")
                )
                rate = None
            else:
                rate = float(rate)
            n = m.get("n")
            if n is not None and (not isinstance(n, int) or isinstance(n, bool)):
                violations.append(_violation(flat_i, "row_n_not_numeric", f"row #{flat_i}: n is not an integer"))
                n = None
            elif n is not None:
                n = int(n)
            clean.append({"name": mname, "rate": rate, "n": n})
            flat_i += 1
        groups.append({"name": bname, "models": clean, "start": flat_i - len(clean), "bad": False})

    if violations:
        violations.sort(key=lambda v: (v["row"], v["kind"]))
        return "", violations

    chart_title = title if title else payload.get("title") or "Benchmark pass rates by model"
    n_rows = sum(len(g["models"]) for g in groups)
    content_h = 0
    for g in groups:
        content_h += len(g["models"]) * ROW_H + GROUP_GAP
    height = TOP + content_h - GROUP_GAP + AXIS_H

    out: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" role="img" aria-labelledby="bb-title bb-desc" '
        f'font-family="ui-sans-serif, system-ui, sans-serif">'
    ]
    out.append(f'<title id="bb-title">{escape(chart_title)}</title>')
    desc_bits: List[str] = []
    for g in groups:
        for m in g["models"]:
            if m["rate"] is None:
                continue
            bit = f"{m['name']} {_fmt_pct(m['rate'])}" + (f" (n={m['n']})" if m["n"] is not None else "")
            desc_bits.append(bit)
    # Best-in-benchmark emphasis words in the desc (trend, not "bar chart").
    best_words: List[str] = []
    for g in groups:
        ok = [m for m in g["models"] if m["rate"] is not None]
        if ok:
            top = max(m["rate"] for m in ok)
            winners = ", ".join(m["name"] for m in ok if m["rate"] == top)
            best_words.append(f"best on {g['name']}: {winners} at {_fmt_pct(top)}")
    desc_text = (
        "Horizontal bar chart comparing model pass rates "
        f"across {len(groups)} benchmark(s) and {n_rows} runs. "
        + "; ".join(desc_bits)
        + ". "
        + "; ".join(best_words)
        + ". Bar length is proportional to pass rate; every value is printed "
        "at its bar end. Hover or focus a row for the full detail."
    )
    out.append(f'<desc id="bb-desc">{escape(desc_text)}</desc>')
    out.append(f"<style>{_STYLE}</style>")
    out.append(f'<rect x="0" y="0" width="{W}" height="{height}" fill="{BG}"/>')
    out.append(
        f'<text x="24" y="40" font-size="17" font-weight="600" fill="{TEXT}">'
        f"{escape(chart_title)}</text>"
    )
    out.append(
        f'<text x="24" y="62" font-size="11" fill="{MUTED}">pass rate per model within each '
        f"benchmark — bars grouped in input order; best per benchmark in green</text>"
    )

    # Tick axis (0/25/50/75/100%) painted under the last group.
    axis_y = TOP + content_h - GROUP_GAP + 18
    out.append(f'<line x1="{BAR_X}" y1="{axis_y}" x2="{BAR_X + MAX_W}" y2="{axis_y}" '
               f'stroke="{GRID}" stroke-width="1"/>')
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        tx = BAR_X + round(MAX_W * frac)
        out.append(f'<line x1="{tx}" y1="{axis_y}" x2="{tx}" y2="{axis_y + 5}" '
                   f'stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{tx}" y="{axis_y + 18}" font-size="10" fill="{MUTED}" '
                   f'text-anchor="middle">{round(frac * 100)}%</text>')

    # Target line (independent of the colour law).
    if target is not None:
        t_x = BAR_X + round(MAX_W * float(target))
        out.append(f'<line x1="{t_x}" y1="{TOP - 14}" x2="{t_x}" y2="{axis_y}" '
                   f'stroke="{MUTED}" stroke-width="1.5" stroke-dasharray="5 4"/>')
        out.append(f'<text x="{t_x}" y="{TOP - 20}" font-size="10" fill="{MUTED}" '
                   f'text-anchor="middle">target {round(float(target) * 100)}%</text>')

    y = TOP
    for g in groups:
        if g["models"]:
            out.append(
                f'<text x="{LABEL_X + 12}" y="{y + 2}" font-size="12" font-weight="600" '
                f'fill="{MUTED}">{escape(_trunc(g["name"], GROUP_NAME_LIMIT))}</text>'
            )
        ok = [m for m in g["models"] if m["rate"] is not None]
        top_rate = max((m["rate"] for m in ok), default=None)
        for m in g["models"]:
            rate = m["rate"]
            row_y = y
            fill = ACCENT
            if rate is not None and top_rate is not None and rate == top_rate:
                fill = GOOD
            tip = _row_title(m["name"], rate if rate is not None else 0.0, m["n"])
            out.append(f'<g class="bb-row" tabindex="0"><title>{escape(tip)}</title>')
            out.append(
                f'<text x="{LABEL_X}" y="{row_y + BAR_H // 2 + 4}" font-size="11" '
                f'fill="{MUTED}" text-anchor="end">{escape(_trunc(m["name"], NAME_LIMIT))}</text>'
            )
            if rate is not None:
                bw = round(MAX_W * rate)
                out.append(
                    f'<rect class="bb-bar" x="{BAR_X}" y="{row_y}" width="{bw}" '
                    f'height="{BAR_H}" rx="2" fill="{fill}"/>'
                )
                out.append(
                    f'<text x="{BAR_X + bw + 8}" y="{row_y + BAR_H // 2 + 4}" '
                    f'font-size="11" fill="{TEXT}">{_fmt_pct(rate)}</text>'
                )
            out.append("</g>")
            y += ROW_H
        y += GROUP_GAP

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
    ap.add_argument("--input", required=True, help="benchmark JSON (schema l3-portfolio/benchmark-bars/v1)")
    ap.add_argument("--out", default="", help="write SVG here (atomic); default stdout")
    ap.add_argument("--title", default="", help="override the chart title")
    ap.add_argument("--target", default="", help="optional target pass rate in [0, 1]")
    ap.add_argument("--json", action="store_true", help="compact sha256/bytes/rows payload on stdout")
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

    target: Optional[float] = None
    if args.target != "":
        try:
            target = float(args.target)
        except ValueError:
            print(f"bad_target: --target {args.target!r} is not a number", file=sys.stderr)
            return 1

    svg, violations = build_svg(payload, target=target, title=args.title or None)
    if violations:
        for v in violations:
            print(f"violation row={v['row']} kind={v['kind']}: {v['detail']}", file=sys.stderr)
        return 2

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(out_path, svg)
    elif not args.json:
        sys.stdout.write(svg)

    if args.json:
        rows = svg.count('class="bb-row"')
        print(json.dumps(
            {"sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest(),
             "bytes": len(svg.encode("utf-8")),
             "rows": rows},
            separators=(",", ":"),
        ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())