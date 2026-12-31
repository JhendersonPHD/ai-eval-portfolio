#!/usr/bin/env python3
"""oss_benchmark_compare_svg.py — dark-theme zero-CDN OSS benchmark
COMPARISON TABLE SVG generator (schema l3-portfolio/oss-benchmark-compare/v1).

Renders two (or more) OSS-tool benchmark metric sets into ONE accessible
comparison table: rows = the union of metric keys in FIRST-APPEARANCE
order, columns = tools, each cell = a normalized mini-bar plus its DIRECT
value label. Built for the flagship pair ``judge-drift-check`` vs
``rag-injection-fuzz`` (suite-verification matrix + per-tool README
verified outputs) but any tool list works. Sibling of
``tools/benchmark_bars_svg.py`` (grouped model bars) and
``tools/safety_severity_heatmap_svg.py`` (count matrix); new here: the
SHARED-METRIC COMPARISON law across tools.

Contract (stdlib-only, deterministic, read-only input):
  ``--input`` JSON ``{"schema": "l3-portfolio/oss-benchmark-compare/v1",
  "title": str?, "source": str?, "tools": [{"name": str,
  "version": str?, "metrics": [{"key": str, "label": str,
  "value": num, "scale": [lo, hi], "higher_is_better": bool?}, ...]},
  ...]}``.

Laws:
  - order law: tools render in input order; row keys are the union of
    metric keys in first-appearance order across tools (never re-sorted);
    metric keys repeat within a tool -> LAST wins (deterministic).
  - scale law: ``scale`` is a required [lo, hi] numeric pair with
    hi > lo; bar fraction = clamp((value - lo) / (hi - lo), 0, 1);
    width = ``round(CELL_W * frac)``; the value label ``{_fmt_val}`` is
    DIRECT text at the bar end (never colour alone).
  - comparison law: a key present in >= 2 tools compares — the better
    value gets ``GOOD``, the worse ``ACCENT``, ties all ``GOOD``;
    ``higher_is_better`` (default true) is read from the FIRST tool that
    defines the key. A key present in exactly one tool renders ``ACCENT``
    (single-tool, unemphasized). A missing cell renders an em-dash
    ``—`` (MUTED), never an empty bar.
  - a11y law: root ``<svg role="img" aria-labelledby="ocb-title
    ocb-desc">``; ``<title id>`` and ``<desc id>`` are the FIRST TWO
    CHILDREN; the root ``<desc>`` enumerates every tool, metric and value
    in words (trend text, never "table"); every row ``<g>`` owns a
    ``<title>`` with the full label and every tool's value.
  - interactivity law: CSS-only — inline ``<style>`` gives rows
    ``:hover``/``:focus`` bar-stroke emphasis; rows carry ``tabindex="0"``.
    NO ``<script>``, no external anything: zero-CDN law (no ``<link>``,
    ``<image>``, ``xlink:href``, ``url()`` outside the xmlns).
  - truncation law: labels longer than 34 chars truncate to 33 + ``…``;
    tool names longer than 26 truncate to 25 + ``…`` in headers; full
    names survive in the per-row ``<title>`` and the root ``<desc>``.
  - determinism: same input -> byte-identical SVG; no timestamps, no
    network, no git; all coordinates rounded.
  - rc law: 0 = chart emitted; 2 = violations (fail-closed, reasons on
    stderr); 1 = usage/IO error.

Violation kinds (each ``{"row": int, "kind": str, "detail": str}``,
sorted by ``(row, kind)``; ``row`` is the 0-based FLAT metric index
across all tools in tool-major order, the tool index for tool-level
kinds, -1 for corpus-level kinds):
    bad_schema / tools_missing / tools_not_list / empty_tools   (row -1)
    tool_missing_name / tool_metrics_missing / tool_metrics_not_list (row = tool idx)
    metric_not_object / metric_missing_key / metric_missing_label
    metric_value_not_numeric / metric_scale_bad                 (row = flat metric idx)

CLI:
    --input PATH   benchmark JSON (required)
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

SCHEMA = "l3-portfolio/oss-benchmark-compare/v1"

# w80 dark palette (shared with benchmark_bars_svg.py / pass_rate_bars.py).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

W = 760
TITLE_Y = 30
SRC_Y = 48
HEADER_Y = 74
HEADER_RULE_Y = 82
ROWS_Y0 = 92
ROW_H = 38
BAR_H = 14
LABEL_X = 244          # right edge of the metric-label column
COL_X0 = 258           # first tool column origin
COL_STEP = 250         # horizontal distance between tool columns
CELL_W = 168           # bar width at frac 1.0
LABEL_LIMIT = 34       # truncate metric labels at 33 chars + ellipsis
TOOL_NAME_LIMIT = 26   # truncate tool names at 25 chars + ellipsis

_STYLE = (
    "g.ocb-row{cursor:default}"
    "g.ocb-row:hover rect.ocb-bar,g.ocb-row:focus rect.ocb-bar{"
    "stroke:#e9edf4;stroke-width:1.5}"
    "g.ocb-row:focus{outline:none}"
)

_FOOTER = (
    "GOOD = better side of a shared metric · ACCENT = worse side or "
    "single-tool metric · — = not measured"
)


def _violation(row: int, kind: str, detail: str) -> Dict[str, Any]:
    return {"row": row, "kind": kind, "detail": detail}


def _fmt_val(v: float) -> str:
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return str(v)
    return f"{v:g}"


def _trunc(name: str, limit: int) -> str:
    if len(name) > limit:
        return name[: limit - 1] + "\u2026"
    return name


def _frac(value: float, lo: float, hi: float) -> float:
    f = (value - lo) / (hi - lo)
    return max(0.0, min(1.0, f))


def build_svg(
    payload: Any, title: Optional[str] = None
) -> Tuple[str, List[Dict[str, Any]]]:
    """Render the comparison-table SVG. Returns (svg, violations).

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
    tools = payload.get("tools")
    if tools is None:
        violations.append(_violation(-1, "tools_missing", "no 'tools' key"))
        return "", violations
    if not isinstance(tools, list):
        violations.append(_violation(-1, "tools_not_list", "'tools' is not a list"))
        return "", violations
    if not tools:
        violations.append(_violation(-1, "empty_tools", "tools list is empty"))
        return "", violations

    # Validate + flatten. Keep input order everywhere; last-wins per
    # (tool, key) so a repeated key never double-renders.
    parsed: List[Dict[str, Any]] = []  # {name, version, metrics: {key: rec}}
    for t_i, tool in enumerate(tools):
        if not isinstance(tool, dict):
            violations.append(
                _violation(t_i, "tool_missing_name", f"tool #{t_i} is not an object")
            )
            parsed.append({"name": f"(tool #{t_i})", "version": None, "metrics": {}})
            continue
        tname = tool.get("name")
        if not isinstance(tname, str) or not tname.strip():
            violations.append(
                _violation(t_i, "tool_missing_name", f"tool #{t_i} has no name")
            )
            tname = f"(tool #{t_i})"
        version = tool.get("version")
        if version is not None and not isinstance(version, str):
            version = None
        metrics_raw = tool.get("metrics")
        if metrics_raw is None:
            violations.append(
                _violation(t_i, "tool_metrics_missing", f"tool {tname!r} has no 'metrics'")
            )
            metrics_raw = []
        elif not isinstance(metrics_raw, list):
            violations.append(
                _violation(t_i, "tool_metrics_not_list",
                           f"tool {tname!r}: 'metrics' is not a list")
            )
            metrics_raw = []
        recs: Dict[str, Dict[str, Any]] = {}
        flat = _flat_base(parsed, tools, t_i)
        for m in metrics_raw:
            if not isinstance(m, dict):
                violations.append(
                    _violation(flat, "metric_not_object", f"metric #{flat} is not an object")
                )
                flat += 1
                continue
            key = m.get("key")
            if not isinstance(key, str) or not key.strip():
                violations.append(
                    _violation(flat, "metric_missing_key", f"metric #{flat} has no key")
                )
                key = f"(metric #{flat})"
            label = m.get("label")
            if not isinstance(label, str) or not label.strip():
                violations.append(
                    _violation(flat, "metric_missing_label", f"metric #{flat} has no label")
                )
                label = key
            value = m.get("value")
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                violations.append(
                    _violation(flat, "metric_value_not_numeric",
                               f"metric {key!r}: value is not numeric")
                )
                value = None
            scale = m.get("scale")
            lo = hi = None
            if (not isinstance(scale, (list, tuple)) or len(scale) != 2
                    or isinstance(scale[0], bool) or isinstance(scale[1], bool)
                    or not isinstance(scale[0], (int, float))
                    or not isinstance(scale[1], (int, float))):
                violations.append(
                    _violation(flat, "metric_scale_bad",
                               f"metric {key!r}: scale must be [lo, hi] numbers")
                )
            else:
                lo, hi = float(scale[0]), float(scale[1])
                if hi <= lo:
                    violations.append(
                        _violation(flat, "metric_scale_bad",
                                   f"metric {key!r}: scale hi must be > lo")
                    )
                    lo = hi = None
            hib = m.get("higher_is_better", True)
            if not isinstance(hib, bool):
                hib = True
            if value is not None and lo is not None:
                recs[key] = {"label": label, "value": float(value),
                             "lo": lo, "hi": hi, "hib": hib}
            elif value is not None:
                recs[key] = {"label": label, "value": float(value),
                             "lo": None, "hi": None, "hib": hib}
            flat += 1
        parsed.append({"name": tname, "version": version, "metrics": recs})

    if violations:
        violations.sort(key=lambda v: (v["row"], v["kind"]))
        return "", violations

    # Row order: union of keys, first appearance (tool-major, metric order).
    row_keys: List[str] = []
    for p in parsed:
        for k in p["metrics"]:
            if k not in row_keys:
                row_keys.append(k)
    n_rows = len(row_keys)
    n_tools = len(parsed)
    h = ROWS_Y0 + n_rows * ROW_H + 34

    # Comparison direction per key: FIRST tool defining the key wins.
    direction: Dict[str, bool] = {}
    for p in parsed:
        for k, rec in p["metrics"].items():
            if k not in direction:
                direction[k] = rec["hib"]

    chart_title = title or payload.get("title") or "OSS tool benchmark comparison"
    source = payload.get("source")

    out: List[str] = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
        f'viewBox="0 0 {W} {h}" role="img" aria-labelledby="ocb-title ocb-desc">'
    )
    # a11y law: title + desc are the FIRST TWO CHILDREN.
    out.append(f'<title id="ocb-title">{escape(str(chart_title))}</title>')
    desc_parts: List[str] = []
    for p in parsed:
        vtag = f" v{p['version']}" if p["version"] else ""
        items = "; ".join(
            f"{rec['label']} {_fmt_val(rec['value'])}"
            + (f" on scale {rec['lo']:g} to {rec['hi']:g}" if rec["lo"] is not None else "")
            for rec in p["metrics"].values()
        )
        desc_parts.append(f"{p['name']}{vtag}: {items or 'no metrics'}")
    shared = [k for k in row_keys
              if sum(1 for p in parsed if k in p["metrics"]) >= 2]
    for k in shared:
        vals = [(p["name"], p["metrics"][k]["value"]) for p in parsed
                if k in p["metrics"]]
        hib = direction[k]
        better = max(vals, key=lambda tv: tv[1]) if hib else min(vals, key=lambda tv: tv[1])
        desc_parts.append(
            f"shared metric {k}: "
            + ", ".join(f"{n} {_fmt_val(v)}" for n, v in vals)
            + f"; better: {better[0]}"
        )
    out.append(f'<desc id="ocb-desc">{escape(" · ".join(desc_parts))}</desc>')
    out.append(f'<rect x="0" y="0" width="{W}" height="{h}" fill="{BG}"/>')
    out.append(f'<style>{_STYLE}</style>')
    out.append(f'<rect x="0" y="0" width="{W}" height="{HEADER_RULE_Y}" fill="{PANEL}"/>')

    # Title + optional source line.
    out.append(
        f'<text x="12" y="{TITLE_Y}" font-size="15" fill="{TEXT}">'
        f'{escape(str(chart_title))}</text>'
    )
    if source:
        out.append(
            f'<text x="12" y="{SRC_Y}" font-size="10" fill="{MUTED}">'
            f'{escape(str(source))}</text>'
        )

    # Tool column headers.
    for i, p in enumerate(parsed):
        cx = COL_X0 + i * COL_STEP
        vtag = f" v{p['version']}" if p["version"] else ""
        out.append(
            f'<text x="{cx}" y="{HEADER_Y}" font-size="12" fill="{TEXT}">'
            f'{escape(_trunc(p["name"], TOOL_NAME_LIMIT))}{escape(vtag)}</text>'
        )
    out.append(
        f'<line x1="8" y1="{HEADER_RULE_Y}" x2="{W - 8}" y2="{HEADER_RULE_Y}" '
        f'stroke="{GRID}" stroke-width="1"/>'
    )

    # Metric rows.
    for r_i, key in enumerate(row_keys):
        row_y = ROWS_Y0 + r_i * ROW_H
        label = next(parsed[p_i]["metrics"][key]["label"]
                     for p_i in range(n_tools) if key in parsed[p_i]["metrics"])
        out.append(f'<g class="ocb-row" tabindex="0">')
        tips = []
        for p_i, p in enumerate(parsed):
            rec = p["metrics"].get(key)
            tips.append(f"{p['name']}: {_fmt_val(rec['value'])}" if rec
                        else f"{p['name']}: not measured")
        out.append(f'<title>{escape(label + " — " + " · ".join(tips))}</title>')
        out.append(
            f'<text x="{LABEL_X}" y="{row_y + 13}" font-size="11" fill="{TEXT}" '
            f'text-anchor="end">{escape(_trunc(label, LABEL_LIMIT))}</text>'
        )
        holders = [p_i for p_i in range(n_tools) if key in parsed[p_i]["metrics"]]
        if len(holders) >= 2:
            hib = direction[key]
            vals = [parsed[p_i]["metrics"][key]["value"] for p_i in holders]
            better_v = max(vals) if hib else min(vals)
        else:
            better_v = None
        for p_i, p in enumerate(parsed):
            cx = COL_X0 + p_i * COL_STEP
            rec = p["metrics"].get(key)
            if rec is None:
                out.append(
                    f'<text x="{cx + 4}" y="{row_y + 13}" font-size="11" '
                    f'fill="{MUTED}">\u2014</text>'
                )
                continue
            if rec["lo"] is not None:
                frac = _frac(rec["value"], rec["lo"], rec["hi"])
            else:
                frac = 0.0
            bw = round(CELL_W * frac)
            if better_v is not None:
                fill = GOOD if rec["value"] == better_v else ACCENT
            else:
                fill = ACCENT
            out.append(
                f'<rect class="ocb-bar" x="{cx}" y="{row_y + 2}" width="{bw}" '
                f'height="{BAR_H}" rx="2" fill="{fill}"/>'
            )
            out.append(
                f'<text x="{cx + bw + 8}" y="{row_y + 13}" font-size="11" '
                f'fill="{TEXT}">{_fmt_val(rec["value"])}</text>'
            )
        out.append("</g>")

    # Footer legend (colour law: never colour alone).
    fy = ROWS_Y0 + n_rows * ROW_H + 20
    out.append(
        f'<text x="12" y="{fy}" font-size="9.5" fill="{MUTED}">'
        f'{escape(_FOOTER)}</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n", []


def _flat_base(parsed: List[Dict[str, Any]], tools: List[Any], t_i: int) -> int:
    """Flat metric index base for tool t_i = metric counts of earlier
    tools as they appear in the RAW input (bad entries count too)."""
    base = 0
    for j in range(t_i):
        raw = tools[j]
        if isinstance(raw, dict):
            m = raw.get("metrics")
            if isinstance(m, list):
                base += len(m)
        else:
            base += 0
    return base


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
                    help=f"benchmark JSON (schema {SCHEMA})")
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
        rows = svg.count('class="ocb-row"')
        print(json.dumps(
            {"sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest(),
             "bytes": len(svg.encode("utf-8")),
             "rows": rows},
            separators=(",", ":"),
        ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
