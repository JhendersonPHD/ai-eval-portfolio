#!/usr/bin/env python3
"""eval_coverage_heatmap_html.py — synthetic capability x risk test
counts (JSON) -> accessible dark-theme inline-SVG heatmap HTML SNIPPET.

Pure stdlib (argparse, json, sys, pathlib); no external deps, no CDN:
the snippet is a self-contained <figure> with an inline <svg>
(class-prefixed ech-*, <style> inside the svg, no <script>, no <link>,
no src=, no @import, no http(s) URL and no xmlns anywhere in the
bytes). Wave 111 (neon_1_ci_portfolio).

NOT a third heatmap. The two existing siblings differ on BOTH axes and
on the output kind:
  tools/attack_surface_heatmap_html.py (wave 95) — attack CATEGORY x
    DEFENSE LAYER counts -> an HTML <table>.
  tools/safety_severity_heatmap_svg.py (wave 192) — category x SEVERITY
    FINDING counts -> a standalone .svg FILE.
This tool renders CAPABILITY x RISK TEST counts into an HTML <figure>
SNIPPET with an inline SVG, because eval-suite coverage is a planning
artefact embedded into a page next to prose, not a file you download.

Accepted input schema (``l3-portfolio/eval-coverage-heatmap/v1``)::

    {
      "title":        "...",              # optional
      "capabilities": ["reasoning", ...], # optional explicit ROW order
      "risks":        ["high", ...],      # optional explicit COLUMN order
      "tests": [
        {"capability": "reasoning", "risk": "high", "count": 7}, ...
      ]
    }

Research anchors (fetched live 2026-12-21):
  https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html —
    SC 1.4.3: text needs >= 4.5:1, relaxed to 3:1 only for LARGE-SCALE
    text. Every glyph this tool emits is 11-13px, below the large-scale
    threshold (24px, or 18.66px bold), so 4.5:1 is the binding bar and
    no large-text exemption is being relied on. Measured worst case
    over the whole ramp is 5.048:1, so the bar is met with margin.
  https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html —
    SC 1.4.11: graphical objects required to understand the content need
    >= 3:1 against adjacent colours. This tool does not lean on that
    allowance: every cell prints its count, so the fill is never the
    only channel.
  https://developer.mozilla.org/en-US/docs/Web/SVG/Reference/Element/desc
    — <title> names the SVG, <desc> describes it; neither renders.

LAWS
  COUNT-MATRIX: an absent (capability, risk) pair is a ZERO-count cell,
    NOT a violation — coverage is sparse by nature and the zero cell IS
    the finding.
  duplicate: the same (capability, risk) twice -> FIRST wins.
  count: an int >= 0; bool is REJECTED (True is not a count), negatives
    rejected, floats and numeric strings rejected.
  Violations, deterministically sorted by (kind, capability, risk):
      bad_record  — not an object, or missing capability/risk/count
      bad_count   — count is not an int >= 0
      bad_axis    — capabilities/risks not a list of non-empty strings
      empty_input — zero valid tests after parsing
  Order: without an explicit list, rows/columns keep FIRST-APPEARANCE
    order (deterministic, no hash-order dependence). An explicit list
    defines the order; a name used in `tests` but absent from the
    explicit list is a bad_axis violation, and a name in the list never
    used still renders as a zero row/column.
  Ramp: t = count / max_count over OBSERVED counts; max_count == 0
    gives a flat t = 0.5 for every cell. Linear RGB interpolation
    LOW #0d1b2a -> HIGH #8a5a00.
  LUMINANCE-BOUNDED RAMP (this wave's law, replacing the sibling's
    per-cell text flip): the ramp is chosen so EVERY interpolated fill
    has relative luminance <= 0.1272 (measured: the maximum over 101
    steps is 0.127156, at HIGH itself), so ONE constant text colour
    #e9edf4 clears WCAG 1.4.3 4.5:1 on every possible cell — measured
    worst case 5.048:1. No flip, no threshold, no per-cell colour
    decision that could be wrong. The pin re-derives the luminance of
    101 ramp steps and asserts the bound rather than trusting this line.
  DIRECT-LABEL: every rendered cell carries its count as visible text
    (0 included) — colour is never the only channel.
  Totals: row totals, column totals and the grand total are rendered
    AND carried in the envelope.
  Accessibility: svg role="img" + aria-label + <title> + <desc>;
    per-cell <title> tooltip.
  Determinism: no clock, no hostname, no randomness.
  rc law: 0 rendered clean, 2 rendered with violations, 1 IO/CLI error.
  The envelope's `input` field is the input BASENAME only, so the
  committed artefact stays relocatable.

Usage:
  eval_coverage_heatmap_html.py data.json [--out snippet.html]
      [--title T] [--json]
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/eval-coverage-heatmap/v1"
DEFAULT_TITLE = "Eval-suite coverage — capability × risk"

LOW = "#0d1b2a"            # ramp low
HIGH = "#8a5a00"           # ramp high — luminance-bounded (see LAWS)
TOTAL_FILL = "#1b2433"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
GRID = "#242c38"

CELL_W, CELL_H = 72, 44
MR, MB = 24, 62            # right / bottom margins
MIN_ML, MIN_MT = 92, 62    # label gutters (grow with the longest label)
CHAR_W = 7.0               # width estimate for the 12px label font
LEGEND_STEPS = 11


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def _rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    return "#%02x%02x%02x" % tuple(int(round(c)) for c in rgb)


def ramp_hex(t: float) -> str:
    """Linear RGB interpolation LOW -> HIGH for t in [0, 1]."""
    a, b = _hex_to_rgb(LOW), _hex_to_rgb(HIGH)
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return _rgb_to_hex(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))


def rel_luminance(hexcol: str) -> float:
    """WCAG relative luminance."""
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast_ratio(fg: str, bg: str) -> float:
    a, b = sorted((rel_luminance(fg), rel_luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def _is_count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _axis(raw, name: str, errors: list) -> list[str] | None:
    if raw is None:
        return None
    if not isinstance(raw, list) or not all(
            isinstance(x, str) and x.strip() for x in raw):
        errors.append({"kind": "bad_axis", "capability": name,
                       "risk": "", "detail": f"{name} must be a list of "
                       f"non-empty strings"})
        return None
    out: list[str] = []
    for x in raw:                      # dedupe, first appearance wins
        if x not in out:
            out.append(x)
    return out


def parse(payload: dict) -> tuple[list[dict], list[str], list[str],
                                  list[dict]]:
    """-> (records, capabilities, risks, violations)."""
    errors: list[dict] = []
    if not isinstance(payload, dict):
        return [], [], [], [{"kind": "bad_record", "capability": "",
                             "risk": "", "detail": "top level is not an "
                             "object"}]
    caps_explicit = _axis(payload.get("capabilities"), "capabilities", errors)
    risks_explicit = _axis(payload.get("risks"), "risks", errors)
    tests = payload.get("tests")
    if not isinstance(tests, list):
        return [], [], [], errors + [{"kind": "bad_record", "capability": "",
                                      "risk": "", "detail": "tests must be a "
                                      "list"}]
    seen: dict[tuple[str, str], int] = {}
    order_caps: list[str] = []
    order_risks: list[str] = []
    for rec in tests:
        if not isinstance(rec, dict) or not all(
                k in rec for k in ("capability", "risk", "count")):
            errors.append({"kind": "bad_record", "capability": "",
                           "risk": "", "detail": "record needs capability, "
                           "risk and count"})
            continue
        cap, risk, count = rec["capability"], rec["risk"], rec["count"]
        if not isinstance(cap, str) or not cap.strip() or not isinstance(
                risk, str) or not risk.strip():
            errors.append({"kind": "bad_record", "capability": str(cap),
                           "risk": str(risk), "detail": "capability and risk "
                           "must be non-empty strings"})
            continue
        if not _is_count(count):
            errors.append({"kind": "bad_count", "capability": cap,
                           "risk": risk,
                           "detail": f"count {count!r} is not an int >= 0"})
            continue
        if (cap, risk) in seen:
            continue                       # duplicate: FIRST wins
        seen[(cap, risk)] = count
        if cap not in order_caps:
            order_caps.append(cap)
        if risk not in order_risks:
            order_risks.append(risk)

    if caps_explicit is not None:
        for c in order_caps:
            if c not in caps_explicit:
                errors.append({"kind": "bad_axis", "capability": c, "risk": "",
                               "detail": "capability used in tests but absent "
                               "from the capabilities list"})
        caps = caps_explicit
    else:
        caps = order_caps
    if risks_explicit is not None:
        for r in order_risks:
            if r not in risks_explicit:
                errors.append({"kind": "bad_axis", "capability": "", "risk": r,
                               "detail": "risk used in tests but absent from "
                               "the risks list"})
        risks = risks_explicit
    else:
        risks = order_risks

    records = [{"capability": c, "risk": r, "count": seen.get((c, r), 0)}
               for c in caps for r in risks]
    if not records:
        errors.append({"kind": "empty_input", "capability": "", "risk": "",
                       "detail": "no renderable capability x risk cells"})
    errors.sort(key=lambda e: (e["kind"], e["capability"], e["risk"]))
    return records, caps, risks, errors


def build(payload: dict, source: str | None = None) -> tuple[dict, list[dict]]:
    records, caps, risks, errors = parse(payload)
    table = {(r["capability"], r["risk"]): r["count"] for r in records}
    max_count = max((r["count"] for r in records), default=0)
    cells = []
    for r in records:
        t = (r["count"] / max_count) if max_count else 0.5
        cells.append({"capability": r["capability"], "risk": r["risk"],
                      "count": r["count"], "t": round(t, 6)})
    row_totals = {c: sum(table.get((c, r), 0) for r in risks) for c in caps}
    col_totals = {r: sum(table.get((c, r), 0) for c in caps) for r in risks}
    env = {
        "schema": SCHEMA,
        "title": payload.get("title") if isinstance(payload, dict) and isinstance(
            payload.get("title"), str) and payload.get("title").strip()
            else DEFAULT_TITLE,
        "input": source or "inline",
        "n_capabilities": len(caps),
        "n_risks": len(risks),
        "n_cells": len(cells),
        "grand_total": sum(row_totals.values()),
        "max_count": max_count,
        "capabilities": caps,
        "risks": risks,
        "row_totals": row_totals,
        "col_totals": col_totals,
        "cells": cells,
        "violations": errors,
    }
    return env, errors


def render(env: dict) -> str:
    caps, risks = env["capabilities"], env["risks"]
    cells = {(c["capability"], c["risk"]): c for c in env["cells"]}
    ml = max(MIN_ML, 16 + int(CHAR_W * max((len(c) for c in caps), default=0)))
    mt = max(MIN_MT, 26 + int(CHAR_W * 0.72 * max(
        (len(r) for r in risks), default=0)))
    width = ml + (len(risks) + 1) * CELL_W + MR
    height = mt + (len(caps) + 1) * CELL_H + MB
    zero_cells = sum(1 for c in env["cells"] if c["count"] == 0)

    tail = (f"{env['n_capabilities']} capabilities × {env['n_risks']} risks "
            f"· {env['grand_total']} tests · {zero_cells} zero-coverage "
            f"cells")
    aria = (f"{env['title']}. {tail}. Heatmap: capability on the rows, risk "
            f"on the columns, test count printed in every cell. Row and "
            f"column totals are shown in the final column and row.")
    out: list[str] = []
    out.append('<figure class="ech-wrap">')
    out.append(f"<figcaption>{_esc(env['title'])} — {_esc(tail)}</figcaption>")
    out.append(f'<svg viewBox="0 0 {width} {height}" width="{width}" '
               f'height="{height}" role="img" aria-label="{_esc(aria)}">')
    out.append(f"<title>{_esc(env['title'])}</title>")
    out.append(f"<desc>{_esc(aria)}</desc>")
    out.append(
        "<style>"
        f".ech-rhead{{fill:{TEXT};font:12px sans-serif}}"
        f".ech-chead{{fill:{TEXT};font:12px sans-serif}}"
        f".ech-count{{fill:{TEXT};font:13px sans-serif;"
        "font-variant-numeric:tabular-nums}"
        f".ech-total{{fill:{MUTED};font:12px sans-serif;"
        "font-variant-numeric:tabular-nums}"
        f".ech-totlab{{fill:{MUTED};font:12px sans-serif}}"
        f".ech-edge{{stroke:{GRID};stroke-width:1}}"
        f".ech-legend{{fill:{MUTED};font:11px sans-serif}}"
        "</style>")

    for j, risk in enumerate(risks):          # column headers (rotated)
        x = ml + j * CELL_W + CELL_W / 2
        out.append(f'<text class="ech-chead" transform="rotate(-45 {x:.2f} '
                   f'{mt - 10:.2f})" x="{x:.2f}" y="{mt - 10:.2f}" '
                   f'text-anchor="start">{_esc(risk)}</text>')
    tot_x = ml + len(risks) * CELL_W + CELL_W / 2
    out.append(f'<text class="ech-totlab" x="{tot_x:.2f}" '
               f'y="{mt - 10:.2f}" text-anchor="middle">total</text>')

    for i, cap in enumerate(caps):            # rows
        y = mt + i * CELL_H
        out.append(f'<text class="ech-rhead" x="{ml - 8}" '
                   f'y="{y + CELL_H / 2 + 4:.2f}" text-anchor="end">'
                   f"{_esc(cap)}</text>")
        for j, risk in enumerate(risks):
            cell = cells[(cap, risk)]
            x = ml + j * CELL_W
            out.append(f'<rect class="ech-edge" x="{x}" y="{y}" '
                       f'width="{CELL_W}" height="{CELL_H}" '
                       f'fill="{ramp_hex(cell["t"])}"/>')
            out.append(f'<text class="ech-count" x="{x + CELL_W / 2:.2f}" '
                       f'y="{y + CELL_H / 2 + 5:.2f}" text-anchor="middle">'
                       f'{cell["count"]}<title>{_esc(cap)} × {_esc(risk)}: '
                       f'{cell["count"]} tests</title></text>')
        tx = ml + len(risks) * CELL_W
        out.append(f'<rect class="ech-edge" x="{tx}" y="{y}" '
                   f'width="{CELL_W}" height="{CELL_H}" fill="{TOTAL_FILL}"/>')
        out.append(f'<text class="ech-total" x="{tx + CELL_W / 2:.2f}" '
                   f'y="{y + CELL_H / 2 + 5:.2f}" text-anchor="middle">'
                   f'{env["row_totals"][cap]}</text>')

    ty = mt + len(caps) * CELL_H              # totals row
    out.append(f'<text class="ech-totlab" x="{ml - 8}" '
               f'y="{ty + CELL_H / 2 + 4:.2f}" text-anchor="end">total</text>')
    for j, risk in enumerate(risks):
        x = ml + j * CELL_W
        out.append(f'<rect class="ech-edge" x="{x}" y="{ty}" '
                   f'width="{CELL_W}" height="{CELL_H}" fill="{TOTAL_FILL}"/>')
        out.append(f'<text class="ech-total" x="{x + CELL_W / 2:.2f}" '
                   f'y="{ty + CELL_H / 2 + 5:.2f}" text-anchor="middle">'
                   f'{env["col_totals"][risk]}</text>')
    gx = ml + len(risks) * CELL_W
    out.append(f'<rect class="ech-edge" x="{gx}" y="{ty}" width="{CELL_W}" '
               f'height="{CELL_H}" fill="{TOTAL_FILL}"/>')
    out.append(f'<text class="ech-count" x="{gx + CELL_W / 2:.2f}" '
               f'y="{ty + CELL_H / 2 + 5:.2f}" text-anchor="middle">'
               f'{env["grand_total"]}</text>')

    ly = ty + CELL_H + 18                     # legend
    out.append(f'<text class="ech-legend" x="{ml}" y="{ly + 12}">0</text>')
    sw = CELL_W * len(risks) / LEGEND_STEPS
    for k in range(LEGEND_STEPS):
        t = k / (LEGEND_STEPS - 1)
        out.append(f'<rect class="ech-edge" x="{ml + 18 + k * sw:.2f}" '
                   f'y="{ly}" width="{sw:.2f}" height="14" '
                   f'fill="{ramp_hex(t)}"/>')
    end_x = ml + 18 + LEGEND_STEPS * sw
    out.append(f'<text class="ech-legend" x="{end_x + 6:.2f}" y="{ly + 12}">'
               f'{env["max_count"]} tests</text>')
    out.append("</svg>")
    out.append("</figure>")
    return "\n".join(out) + "\n"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", nargs="?", type=Path, default=None,
                    help="capability x risk JSON (omit for the built-in "
                         "synthetic census)")
    ap.add_argument("--out", type=Path, default=None,
                    help="write the snippet here instead of stdout")
    ap.add_argument("--title", default=None, help="heading override")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON envelope instead of the snippet")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    source = None
    if args.input is None:
        payload = BUILTIN
    else:
        if not args.input.is_file():
            print(f"{args.input}: not a file", file=sys.stderr)
            return 1
        try:
            payload = json.loads(args.input.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"{args.input}: invalid JSON ({exc})", file=sys.stderr)
            return 1
        source = args.input.name
    env, errors = build(payload, source)
    if args.title is not None:
        env["title"] = args.title
    text = (json.dumps(env, ensure_ascii=False, indent=1) + "\n"
            if args.json else render(env))
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    for e in errors:
        print(f"{e['kind']}: {e['capability']} {e['risk']} — {e['detail']}",
              file=sys.stderr)
    return 2 if errors else 0


# Built-in synthetic census: deliberately uneven so the heatmap shows a
# real zero-coverage gap (tool_use x critical) rather than a full matrix.
BUILTIN = {
    "title": DEFAULT_TITLE,
    "capabilities": ["reasoning", "tool_use", "retrieval", "refusal"],
    "risks": ["low", "medium", "high", "critical"],
    "tests": [
        {"capability": "reasoning", "risk": "low", "count": 42},
        {"capability": "reasoning", "risk": "medium", "count": 31},
        {"capability": "reasoning", "risk": "high", "count": 18},
        {"capability": "reasoning", "risk": "critical", "count": 6},
        {"capability": "tool_use", "risk": "low", "count": 27},
        {"capability": "tool_use", "risk": "medium", "count": 14},
        {"capability": "tool_use", "risk": "high", "count": 4},
        {"capability": "retrieval", "risk": "low", "count": 35},
        {"capability": "retrieval", "risk": "medium", "count": 22},
        {"capability": "retrieval", "risk": "high", "count": 9},
        {"capability": "retrieval", "risk": "critical", "count": 2},
        {"capability": "refusal", "risk": "medium", "count": 19},
        {"capability": "refusal", "risk": "high", "count": 26},
        {"capability": "refusal", "risk": "critical", "count": 15},
    ],
}

if __name__ == "__main__":
    sys.exit(main())
