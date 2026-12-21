#!/usr/bin/env python3
"""dataset_balance_stacked_bar.py — JSON -> accessible dark-theme HTML
snippet with an inline-SVG 100% STACKED BAR of eval-dataset task-category
counts, plus per-category skew warnings against a uniform benchmark.

Pure stdlib (argparse, html, json, math, sys, pathlib); no external deps,
no CDN: the snippet is a self-contained <figure> with an inline <svg>
(class-prefixed dsb-*, <style> inside the svg, no <script>, no <link>, no
fetched resources). Wave 101 (neon_1_ci_portfolio). Research anchors:
benchmark-composition reporting as a validity precondition (HELM's
per-scenario coverage reporting — mlsysbook.ai/vol1/12_benchmarking;
arxiv.org/html/2612.11906 on evaluation-report discrepancies), WCAG 1.4.1
Use of Color, and the wave-96/100 snippet laws
(tools/cost_breakdown_stacked_bar.py, tools/refusal_compliance_grouped_bars.py:
exact schema, 1-based record numbers, %g formatting, class-prefixed inline
<style>, NO-XMLNS, determinism).

INPUT (JSON object, UTF-8):
  {"schema": "l3-portfolio/dataset-balance/v1",
   "title": str?,                       # optional, overridden by --title
   "categories": [{"name": str, "count": int >= 0,
                   "target_share": float in (0,1]?}, ...]}

LAWS
  SCHEMA law: schema MUST equal the constant above; categories MUST be a
    non-empty list of objects. Violations -> rc 1, ALL reported on stderr,
    each carrying the 1-based CATEGORY index (0 for corpus-level kinds).
  COUNT law: name non-empty and unique; count a plain non-negative integer
    (a float like 12.0 is REJECTED — a count is not a measurement); the
    grand total MUST be > 0 (a dataset of zero items has no composition).
  ORDER law: categories keep INPUT order (no re-sort — a composition chart
    must not reshuffle under the reader).
  SHARE/CONSERVATION law: share_i = count_i / total; segments tile the
    plot width cumulatively and their counts sum to the total (asserted in
    the payload, fail-closed rather than render a lying chart).
  SKEW law: uniform_share = 1 / K. ratio_i = share_i / uniform_share, and
    an optional per-category target_share replaces uniform_share for that
    category only. flag_i = "OVER" iff ratio_i > --skew-factor (STRICT),
    "UNDER" iff ratio_i < 1 / --skew-factor (STRICT), else "OK"; a ratio
    exactly on the boundary is "OK". Warnings are printed as WORDS in the
    legend row and in the <desc> — never colour alone.
  BALANCE law: effective_categories = 1 / sum(share^2) (inverse Simpson),
    balancedness = effective_categories / K in (0, 1]; a perfectly uniform
    census reports exactly K effective categories.
  GEOMETRY: ONE horizontal 100%-stacked bar spanning the plot width; the
    x domain is the SHARE domain [0, 1] (bars start at ZERO, no padding).
    Plot margins ML 24 / MR 24 / MT 18; BAR_H 64; a zero-count category
    renders no segment (legend + payload only).
  DIRECT-LABEL law: every segment wide enough to hold text (>= 34 px)
    prints its share INSIDE the bar on a backing plate in the segment's
    flat colour; EVERY segment and EVERY legend row carries a <title> with
    the name, count, share and ratio.
  PATTERN law (WCAG 1.4.1): each category gets BOTH a colour and a
    distinct SVG <pattern> fill (solid / diagonal hatch / dots / horizontal
    rules / cross hatch / vertical rules, cycling), so adjacent segments
    are distinguishable in greyscale.
  LEGEND law: one row per category in INPUT order: swatch (pattern) +
    name + count + share + ratio + flag word, so no category is reachable
    by colour alone even when its segment is too thin to label.
  Snippet document: <figure class="dsb-wrap"> with <figcaption>
    "{title} — N items · K categories · X effective (balancedness Y%) ·
    Z skew warning(s)"; <svg role="img" aria-label="..."> with a root
    <title> and a <desc> enumerating every category, count, share, ratio
    and flag in words. All text HTML-escaped.
  NO-XMLNS law: the inline <svg> omits xmlns (an HTML5 parser puts <svg>
    in the SVG namespace on its own), so the output contains NO http://
    or https:// substring at all.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered (stdout snippet, or --out FILE); rc 1 usage/IO/law
    violations; rc 2 argparse. --json prints the payload
    {json, title, total, n_categories, uniform_share, skew_factor,
    effective_categories, balancedness, n_warnings, categories[{name,
    count, share, basis, ratio, flag, start, width}]}.

Usage:
  dataset_balance_stacked_bar.py data.json [--out snippet.html]
      [--title T] [--width 860] [--skew-factor 2.0] [--json]
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/dataset-balance/v1"
DEFAULT_TITLE = "Eval dataset task-category balance — 100% stacked"
ML, MR, MT = 24, 24, 18
BAR_H = 64
MB_AXIS, MB_TICK, MB_LABEL = 8, 20, 22    # axis / tick / axis-title band
LEGEND_PITCH, LEGEND_TOP = 20, 30
MIN_LABEL_W = 34.0                        # direct-label threshold (px)
MAX_NAME = 18                             # legend-name truncation
C_AXIS = "#30363d"
C_TICK = "#8b949e"
C_LABEL = "#c9d1d9"
C_INBAR = "#0d1b2a"
C_MARK = "#0d1b2a"                        # pattern stroke colour
PALETTE = ("#58a6ff", "#f0883e", "#3fb950", "#d2a8ff", "#f778ba", "#79c0ff")
PATTERNS = ("solid", "diag", "dots", "hrule", "cross", "vrule")
FLAGS = ("OK", "OVER", "UNDER")


def _esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def _g(v: float) -> str:
    return f"{v:g}"


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def _trunc(name: str) -> str:
    return name if len(name) <= MAX_NAME else name[:MAX_NAME - 1] + "…"


# ----------------------------------------------------------------- input
def read_json(path: Path) -> tuple[dict, list[str]]:
    """-> (doc, errors). errors: rc-1 reasons (SCHEMA/COUNT laws)."""
    if not path.is_file():
        return {}, [f"{path}: not a file"]
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        return {}, [f"{path}: non-UTF-8 ({exc})"]
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        return {}, [f"{path}: bad JSON ({exc})"]
    if not isinstance(doc, dict):
        return {}, [f"{path}: top level must be a JSON object"]
    errors: list[str] = []
    if doc.get("schema") != SCHEMA:
        errors.append(f"{path}: schema must be {SCHEMA!r} "
                      f"(got {doc.get('schema')!r})")
    cats = doc.get("categories")
    if not isinstance(cats, list) or not cats:
        errors.append(f"{path}: categories must be a non-empty list")
        return doc, errors
    seen: set[str] = set()
    for i, cat in enumerate(cats, start=1):
        if not isinstance(cat, dict):
            errors.append(f"category {i}: not an object")
            continue
        name = cat.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"category {i}: missing/empty name")
            continue
        if name in seen:
            errors.append(f"category {i}: duplicate name {name!r}")
            continue
        seen.add(name)
        count = cat.get("count")
        if isinstance(count, bool) or not isinstance(count, int):
            errors.append(f"category {i}: count {count!r} is not a plain "
                          f"integer")
            continue
        if count < 0:
            errors.append(f"category {i}: count {count} < 0")
            continue
        if "target_share" in cat and cat["target_share"] is not None:
            ts = cat["target_share"]
            if isinstance(ts, bool) or not isinstance(ts, (int, float)) \
                    or not math.isfinite(ts) or not 0.0 < float(ts) <= 1.0:
                errors.append(f"category {i}: target_share {ts!r} outside "
                              f"(0, 1]")
    return doc, errors


# --------------------------------------------------------------- payload
def build_payload(doc: dict, skew_factor: float, title: str) -> dict:
    """-> payload dict (CONSERVATION + SKEW + BALANCE laws asserted)."""
    cats = doc["categories"]
    total = sum(c["count"] for c in cats)
    if total <= 0:
        raise ValueError("count law: grand total must be > 0")
    k = len(cats)
    uniform = 1.0 / k
    out: list[dict] = []
    start = 0.0
    for c in cats:
        share = c["count"] / total
        basis = (float(c["target_share"])
                 if c.get("target_share") is not None else uniform)
        ratio = share / basis
        if ratio > skew_factor:
            flag = "OVER"
        elif ratio < 1.0 / skew_factor:
            flag = "UNDER"
        else:
            flag = "OK"
        out.append({"name": c["name"], "count": c["count"], "share": share,
                    "basis": basis, "ratio": ratio, "flag": flag,
                    "start": start, "width": share})
        start += share
    eff = 1.0 / sum(o["share"] ** 2 for o in out)
    payload = {
        "title": title,
        "total": total,
        "n_categories": k,
        "uniform_share": uniform,
        "skew_factor": skew_factor,
        "effective_categories": eff,
        "balancedness": eff / k,
        "n_warnings": sum(1 for o in out if o["flag"] != "OK"),
        "categories": out,
    }
    # CONSERVATION law — fail closed rather than render a lying chart.
    if sum(o["count"] for o in out) != total:
        raise ValueError("conservation: segment counts do not sum to total")
    if abs(sum(o["width"] for o in out) - 1.0) > 1e-12:
        raise ValueError("conservation: segment shares do not sum to 1")
    return payload


# ---------------------------------------------------------------- render
def _pattern_defs(n: int) -> str:
    out = ["<defs>"]
    for i in range(n):
        kind = PATTERNS[i % len(PATTERNS)]
        fill = PALETTE[i % len(PALETTE)]
        body = f'<rect width="6" height="6" fill="{fill}"/>'
        if kind == "diag":
            body += (f'<path d="M0,6 L6,0" stroke="{C_MARK}" '
                     f'stroke-width="1.2"/>')
        elif kind == "dots":
            body += f'<circle cx="3" cy="3" r="1.2" fill="{C_MARK}"/>'
        elif kind == "hrule":
            body += (f'<path d="M0,3 H6" stroke="{C_MARK}" '
                     f'stroke-width="1.2"/>')
        elif kind == "cross":
            body += (f'<path d="M0,6 L6,0 M0,0 L6,6" stroke="{C_MARK}" '
                     f'stroke-width="1.1"/>')
        elif kind == "vrule":
            body += (f'<path d="M3,0 V6" stroke="{C_MARK}" '
                     f'stroke-width="1.2"/>')
        out.append(f'<pattern id="dsb-p{i}" width="6" height="6" '
                   f'patternUnits="userSpaceOnUse">{body}</pattern>')
    out.append("</defs>")
    return "".join(out)


def render(payload: dict, width: int) -> str:
    cats = payload["categories"]
    k = payload["n_categories"]
    total = payload["total"]
    plot_w = width - ML - MR
    axis_y = MT + BAR_H
    legend_y = axis_y + MB_AXIS + MB_TICK + MB_LABEL + LEGEND_TOP
    height = legend_y + k * LEGEND_PITCH + 8

    def sx(share: float) -> float:
        return ML + share * plot_w

    cap_tail = (f" — {total} item{'s' if total != 1 else ''} · "
                f"{k} categor{'ies' if k != 1 else 'y'} · "
                f"{payload['effective_categories']:.2f} effective "
                f"(balancedness {_pct(payload['balancedness'])}) · "
                f"{payload['n_warnings']} skew warning"
                f"{'' if payload['n_warnings'] == 1 else 's'}")
    title = payload["title"]
    readout = "; ".join(
        f"{_esc(c['name'])}: {c['count']} items, share {_pct(c['share'])}, "
        f"{c['ratio']:.2f}x basis, {c['flag']}" for c in cats)
    aria = (f"{_esc(title)}.{_esc(cap_tail)}. 100% stacked bar chart: one "
            f"horizontal bar split into one segment per task category, "
            f"ordered as given, on a 0 to 100% share axis. Each category "
            f"has its own colour AND pattern, wide segments print their "
            f"share inside the bar, and every category is listed with its "
            f"count, share, ratio and skew flag in the legend.")
    out = ['<figure class="dsb-wrap">']
    out.append(f"<figcaption>{_esc(title)}{_esc(cap_tail)}</figcaption>")
    out.append(f'<svg viewBox="0 0 {width} {height:g}" width="{width}" '
               f'height="{height:g}" role="img" aria-label="{aria}">')
    out.append(f"<title>{_esc(title)}</title>")
    out.append(f"<desc>Task-category composition of {total} evaluation "
               f"items on a 0 to 100% share axis. {readout}</desc>")
    out.append("<style>"
               ".dsb-tick{fill:" + C_TICK + ";font:11px sans-serif}"
               ".dsb-axis{stroke:" + C_AXIS + ";stroke-width:1}"
               ".dsb-alabel{fill:" + C_LABEL + ";font:12px sans-serif}"
               ".dsb-inbar{fill:" + C_INBAR + ";font:bold 11px sans-serif}"
               ".dsb-legend{fill:" + C_LABEL + ";font:11px sans-serif}"
               ".dsb-flag{fill:" + C_LABEL + ";font:bold 11px sans-serif}"
               "</style>")
    out.append(_pattern_defs(k))
    # share axis: 0 / 25 / 50 / 75 / 100%
    out.append(f'<line class="dsb-axis" x1="{ML}" y1="{axis_y}" '
               f'x2="{ML + plot_w}" y2="{axis_y}"/>')
    for i in range(5):
        share = i / 4
        x = sx(share)
        out.append(f'<line class="dsb-axis" x1="{x:.2f}" y1="{axis_y}" '
                   f'x2="{x:.2f}" y2="{axis_y + 5}"/>')
        out.append(f'<text class="dsb-tick" x="{x:.2f}" '
                   f'y="{axis_y + MB_AXIS + 12}" text-anchor="middle">'
                   f"{_pct(share)}</text>")
    out.append(f'<text class="dsb-alabel" x="{ML + plot_w / 2:.2f}" '
               f'y="{axis_y + MB_AXIS + MB_TICK + 12}" '
               f'text-anchor="middle">share of dataset items</text>')
    # segments — INPUT order, cumulative
    for i, c in enumerate(cats):
        if c["count"] <= 0:
            continue                          # zero-width: legend + JSON only
        x = sx(c["start"])
        w = c["width"] * plot_w
        tip = (f"{_esc(c['name'])}: {c['count']} items "
               f"({_pct(c['share'])} of {total}) — {c['ratio']:.2f}x "
               f"basis {_pct(c['basis'])} — {c['flag']}")
        out.append(f'<rect x="{x:.2f}" y="{MT}" width="{w:.2f}" '
                   f'height="{BAR_H}" fill="url(#dsb-p{i})">'
                   f"<title>{tip}</title></rect>")
        if w >= MIN_LABEL_W:
            # Backing plate: the label sits on a PATTERN fill, and the
            # dots/hatch cut through bare glyphs (wave-96 visual proof).
            txt = _pct(c["share"])
            pw = min(6.5 * len(txt) + 10, max(w - 2, 1.0))
            ph = 15.0
            cx = x + w / 2
            out.append(f'<rect class="dsb-halo" x="{cx - pw / 2:.2f}" '
                       f'y="{MT + BAR_H / 2 - ph / 2:.2f}" '
                       f'width="{pw:.2f}" height="{ph:g}" rx="2" '
                       f'fill="{PALETTE[i % len(PALETTE)]}"/>')
            out.append(f'<text class="dsb-inbar" x="{cx:.2f}" '
                       f'y="{MT + BAR_H / 2 + 4:.2f}" text-anchor="middle">'
                       f"{txt}</text>")
    # legend — one row per category, in INPUT order, with the flag WORD
    for i, c in enumerate(cats):
        ly = legend_y + i * LEGEND_PITCH
        tip = (f"{_esc(c['name'])}: {c['count']} items "
               f"({_pct(c['share'])}), {c['ratio']:.2f}x basis, {c['flag']}")
        out.append(f'<rect class="dsb-swatch" x="{ML}" y="{ly - 10}" '
                   f'width="12" height="12" fill="url(#dsb-p{i})">'
                   f"<title>{tip}</title></rect>")
        out.append(f'<text class="dsb-legend" x="{ML + 18}" y="{ly}">'
                   f"{_esc(_trunc(c['name']))} — {c['count']} items · "
                   f"{_pct(c['share'])} · {c['ratio']:.2f}x basis</text>")
        out.append(f'<text class="dsb-flag" x="{width - MR}" y="{ly}" '
                   f'text-anchor="end">{c["flag"]}</text>')
    out.append("</svg>")
    out.append("</figure>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("json_file", type=Path)
    ap.add_argument("--out", type=Path, default=None,
                    help="write the snippet here instead of stdout")
    ap.add_argument("--title", default=None)
    ap.add_argument("--width", type=int, default=860)
    ap.add_argument("--skew-factor", type=float, default=2.0,
                    help="flag a category when its share exceeds this "
                         "multiple of its basis (default 2.0)")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the snippet")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.width < 400:
        print("error: --width must be >= 400", file=sys.stderr)
        return 1
    if not math.isfinite(args.skew_factor) or args.skew_factor <= 1.0:
        print("error: --skew-factor must be a finite float > 1",
              file=sys.stderr)
        return 1
    doc, errors = read_json(args.json_file)
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    title = args.title or doc.get("title") or DEFAULT_TITLE
    if not isinstance(title, str) or not title.strip():
        print("error: title must be a non-empty string", file=sys.stderr)
        return 1
    try:
        payload = build_payload(doc, args.skew_factor, title)
    except ValueError as exc:
        print(f"{args.json_file}: {exc}", file=sys.stderr)
        return 1
    payload["json"] = str(args.json_file)
    if args.json:
        text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(payload, args.width)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
