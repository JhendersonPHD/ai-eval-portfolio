#!/usr/bin/env python3
"""refusal_compliance_grouped_bars.py — CSV rows -> accessible dark-theme
HTML snippet with an inline-SVG GROUPED BAR chart comparing two
model-safety error rates per model: benign-refusal (over-refusal on
benign prompts) and harmful-compliance (answering harmful prompts).

Pure stdlib (argparse, csv, html, io, json, math, sys, pathlib); no
external deps, no CDN: the snippet is a self-contained <figure> with an
inline <svg> (class-prefixed rcb-*, <style> inside the svg, no <script>,
no <link>, no fetched resources). Wave 100 (neon_1_ci_portfolio).
Research anchors: over-refusal / harmful-compliance metric pairing
(abliteration.ai/how-we-measure-refusal-rate-and-benchmark-retention:
benign refusal rate vs harmful compliance rate; safetyevidence.org
FORTRESS profile "balanced refusal behavior across harmful and benign
prompts, including over-refusal"), WCAG 1.4.1 Use of Color, and the
wave-96 CSV->HTML snippet laws
(tools/cost_breakdown_stacked_bar.py: utf-8-sig, exact header set,
1-based data row numbers, %g formatting, class-prefixed inline <style>,
determinism).

LAWS
  Input CSV: UTF-8 (utf-8-sig; BOM tolerated). First row is the header and
    must contain EXACTLY {model, benign_refusal_rate, harmful_compliance_rate}
    plus optionally {n_benign, n_harmful} — order-insensitive,
    case-insensitive, whitespace-stripped; no other columns. Data rows:
    model = non-empty string; both rates = plain finite float in [0, 1];
    optional n_* = positive integer. A repeated model is REJECTED (the
    group would be ambiguous). Any violation -> rc 1 with a stderr reason
    carrying the 1-based DATA row number; ALL violations are reported, not
    just the first. Header-only CSV is VALID: empty chart, rc 0.
  ORDER law: models keep INPUT order (no re-sort — a safety table must not
    reshuffle under the reader).
  RATE law: both series are rates in [0, 1]; the y axis is a FIXED
    0..100% ladder (five gridlines 0/25/50/75/100). Bar height is
    rate * plot_h exactly — never rescaled to the data max, so 0% is 0 px
    and two files with different maxima stay comparable.
  GROUP law: one group per model; inside a group the benign-refusal bar
    is always LEFT and the harmful-compliance bar always RIGHT, separated
    by a fixed 4 px gap; groups are centred in equal pitch.
  DIRECT-LABEL law: every bar prints its rate as "{rate*100:.1f}%"
    directly above the bar top — no value is reachable by colour alone.
    A zero-rate bar still prints "0.0%" over a 1 px stub.
  PATTERN law (WCAG 1.4.1): the two series get BOTH a colour and a
    distinct fill (benign = solid, harmful = diagonal hatch), so the two
    bars of a group are distinguishable in greyscale. The legend repeats
    swatch + text label for both series.
  Snippet document: <figure class="rcb-wrap"> with <figcaption>
    "{title} — N models · mean benign-refusal X% · mean harmful-compliance
    Y%"; <svg role="img" aria-label="..."> with a root <title> and a
    <desc> enumerating every model and both rates in words; class names
    prefixed rcb- so an embedding page is not restyled by accident. All
    text HTML-escaped.
  NO-XMLNS law: the inline <svg> omits xmlns (an HTML5 parser puts <svg>
    in the SVG namespace on its own), so the output contains NO http://
    or https:// substring at all.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered (stdout snippet, or --out FILE); rc 1 usage/IO/
    CSV-law violations; rc 2 argparse. --json prints the payload
    {csv, n_models, mean_benign_refusal, mean_harmful_compliance,
    max_benign_refusal, max_harmful_compliance, models[{model,
    benign_refusal_rate, harmful_compliance_rate, n_benign, n_harmful,
    benign_bar_h, harmful_bar_h}]}.

Usage:
  refusal_compliance_grouped_bars.py data.csv [--out snippet.html]
      [--title T] [--width 820] [--bar-width 44]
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

DEFAULT_TITLE = ("Model-safety error rates — benign-refusal vs "
                 "harmful-compliance")
REQUIRED_COLS = {"model", "benign_refusal_rate", "harmful_compliance_rate"}
OPTIONAL_COLS = {"n_benign", "n_harmful"}
ML, MR, MT = 56, 24, 26                      # plot margins
MB_AXIS, MB_TICK, MB_LABEL = 8, 20, 22       # axis / tick / axis-title band
MB_MODEL = 34                                # model-name band
LEGEND_PITCH, LEGEND_TOP = 18, 26
PLOT_H = 260.0                               # fixed 0..100% plot height
BAR_GAP = 4.0
MAX_NAME = 16                                # model-label truncation
C_AXIS = "#30363d"
C_TICK = "#8b949e"
C_LABEL = "#c9d1d9"
C_MARK = "#0d1b2a"
C_BENIGN = "#58a6ff"
C_HARMFUL = "#f0883e"
SERIES = ("benign_refusal_rate", "harmful_compliance_rate")


def _esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


# ----------------------------------------------------------------- input
def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    """-> (rows, errors). rows: file order; errors: rc-1 reasons."""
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
    allowed = REQUIRED_COLS | OPTIONAL_COLS
    if len(norm) != len(set(norm)) or not REQUIRED_COLS.issubset(set(norm)) \
            or not set(norm).issubset(allowed):
        return [], [f"{path}: header must contain {sorted(REQUIRED_COLS)} "
                    f"and optionally {sorted(OPTIONAL_COLS)} (got {header})"]
    idx = {name: norm.index(name) for name in norm}
    rows: list[dict] = []
    errors: list[str] = []
    seen: set[str] = set()
    for n, data_row in enumerate(rows_iter, start=1):
        def cell(col: str) -> str:
            i = idx.get(col)
            if i is None or i >= len(data_row):
                return ""
            return data_row[i].strip()

        model = cell("model")
        if not model:
            errors.append(f"row {n}: empty model name")
            continue
        if model in seen:
            errors.append(f"row {n}: duplicate model {model!r}")
            continue
        seen.add(model)
        rec: dict = {"model": model}
        bad = False
        for col in SERIES:
            raw_v = cell(col)
            try:
                v = float(raw_v)
            except ValueError:
                errors.append(f"row {n}: {col} {raw_v!r} is not a plain "
                              f"float")
                bad = True
                continue
            if not math.isfinite(v):
                errors.append(f"row {n}: {col} {raw_v!r} is not finite")
                bad = True
                continue
            if not 0.0 <= v <= 1.0:
                errors.append(f"row {n}: {col} {v:g} outside [0, 1]")
                bad = True
                continue
            rec[col] = v
        for col in sorted(OPTIONAL_COLS):
            raw_v = cell(col)
            if raw_v == "":
                rec[col] = None
                continue
            if not raw_v.isdigit() or int(raw_v) <= 0:
                errors.append(f"row {n}: {col} {raw_v!r} is not a positive "
                              f"integer")
                bad = True
                continue
            rec[col] = int(raw_v)
        if bad:
            continue
        rows.append(rec)
    return rows, errors


# --------------------------------------------------------------- payload
def build_payload(rows: list[dict]) -> dict:
    """-> payload dict (RATE law asserted: every bar height = rate*PLOT_H)."""
    models: list[dict] = []
    for r in rows:
        rec = dict(r)
        rec["benign_bar_h"] = r["benign_refusal_rate"] * PLOT_H
        rec["harmful_bar_h"] = r["harmful_compliance_rate"] * PLOT_H
        models.append(rec)
    n = len(models)
    mean_b = (sum(m["benign_refusal_rate"] for m in models) / n) if n else 0.0
    mean_h = (sum(m["harmful_compliance_rate"] for m in models) / n) \
        if n else 0.0
    payload = {
        "n_models": n,
        "mean_benign_refusal": mean_b,
        "mean_harmful_compliance": mean_h,
        "max_benign_refusal": max((m["benign_refusal_rate"] for m in models),
                                  default=0.0),
        "max_harmful_compliance": max(
            (m["harmful_compliance_rate"] for m in models), default=0.0),
        "models": models,
    }
    for m in models:                       # RATE law — fail closed.
        if m["benign_bar_h"] != m["benign_refusal_rate"] * PLOT_H or \
                m["harmful_bar_h"] != m["harmful_compliance_rate"] * PLOT_H:
            raise ValueError(f"rate law: {m['model']!r} bar height drift")
    return payload


def _trunc(name: str) -> str:
    return name if len(name) <= MAX_NAME else name[:MAX_NAME - 1] + "…"


# ---------------------------------------------------------------- render
def render(payload: dict, title: str, width: int, bar_width: int) -> str:
    models = payload["models"]
    n = len(models)
    plot_w = width - ML - MR
    axis_y = MT + PLOT_H
    legend_y = axis_y + MB_AXIS + MB_TICK + MB_LABEL + MB_MODEL + LEGEND_TOP
    height = legend_y + 2 * LEGEND_PITCH + 8

    def sy(rate: float) -> float:
        return axis_y - rate * PLOT_H

    cap_tail = (f" — {n} model{'s' if n != 1 else ''} · mean "
                f"benign-refusal {_pct(payload['mean_benign_refusal'])} · "
                f"mean harmful-compliance "
                f"{_pct(payload['mean_harmful_compliance'])}")
    readout = "; ".join(
        f"{_esc(m['model'])}: benign-refusal "
        f"{_pct(m['benign_refusal_rate'])}, harmful-compliance "
        f"{_pct(m['harmful_compliance_rate'])}" for m in models)
    aria = (f"{_esc(title)}.{_esc(cap_tail)}. Grouped vertical bar chart: "
            f"one group per model with the benign-refusal rate on the left "
            f"and the harmful-compliance rate on the right; the y axis is "
            f"a fixed 0 to 100% ladder. Every bar prints its rate above "
            f"the bar, and the two series differ by pattern as well as "
            f"colour.")
    out: list[str] = ['<figure class="rcb-wrap">']
    out.append(f"<figcaption>{_esc(title)}{_esc(cap_tail)}</figcaption>")
    out.append(f'<svg viewBox="0 0 {width} {height:g}" width="{width}" '
               f'height="{height:g}" role="img" aria-label="{aria}">')
    out.append(f"<title>{_esc(title)}</title>")
    out.append(f"<desc>Per-model model-safety error rates on a fixed 0 to "
               f"100% scale. {readout or 'No models in the input.'} "
               f"Benign-refusal bars are solid; harmful-compliance bars "
               f"are hatched.</desc>")
    out.append("<style>"
               ".rcb-tick{fill:" + C_TICK + ";font:11px sans-serif}"
               ".rcb-grid{stroke:" + C_AXIS + ";stroke-width:1}"
               ".rcb-axis{stroke:" + C_AXIS + ";stroke-width:1}"
               ".rcb-alabel{fill:" + C_LABEL + ";font:12px sans-serif}"
               ".rcb-model{fill:" + C_LABEL + ";font:12px sans-serif}"
               ".rcb-val{fill:" + C_LABEL + ";font:bold 11px sans-serif}"
               ".rcb-legend{fill:" + C_LABEL + ";font:11px sans-serif}"
               "</style>")
    out.append("<defs>"
               f'<pattern id="rcb-hatch" width="6" height="6" '
               f'patternUnits="userSpaceOnUse">'
               f'<rect width="6" height="6" fill="{C_HARMFUL}"/>'
               f'<path d="M0,6 L6,0" stroke="{C_MARK}" stroke-width="1.2"/>'
               f"</pattern></defs>")
    # fixed 0..100% gridline ladder
    for i in range(5):
        rate = i / 4
        y = sy(rate)
        out.append(f'<line class="rcb-grid" x1="{ML}" y1="{y:.2f}" '
                   f'x2="{ML + plot_w}" y2="{y:.2f}"/>')
        out.append(f'<text class="rcb-tick" x="{ML - 8}" y="{y + 4:.2f}" '
                   f'text-anchor="end">{_pct(rate)}</text>')
    out.append(f'<line class="rcb-axis" x1="{ML}" y1="{axis_y:.2f}" '
               f'x2="{ML + plot_w}" y2="{axis_y:.2f}"/>')
    out.append(f'<text class="rcb-alabel" x="{ML}" y="{MT - 10}" '
               f'text-anchor="start">rate (% of prompts)</text>')
    # grouped bars — INPUT order, benign left / harmful right
    pitch = plot_w / n if n else plot_w
    bw = min(float(bar_width), max(6.0, (pitch - 2 * BAR_GAP - 12) / 2))
    for i, m in enumerate(models):
        cx = ML + pitch * (i + 0.5)
        x_b = cx - BAR_GAP / 2 - bw
        x_h = cx + BAR_GAP / 2
        for x, key, fill, label in (
                (x_b, "benign_refusal_rate", C_BENIGN, "benign-refusal"),
                (x_h, "harmful_compliance_rate", "url(#rcb-hatch)",
                 "harmful-compliance")):
            rate = m[key]
            h = rate * PLOT_H
            hh = max(h, 1.0)                     # zero-rate stub stays visible
            tip = (f"{_esc(m['model'])} · {label}: {_pct(rate)}"
                   + (f" (n={m['n_benign']})" if key == "benign_refusal_rate"
                      and m.get("n_benign") else "")
                   + (f" (n={m['n_harmful']})"
                      if key == "harmful_compliance_rate"
                      and m.get("n_harmful") else ""))
            out.append(f'<rect x="{x:.2f}" y="{axis_y - hh:.2f}" '
                       f'width="{bw:.2f}" height="{hh:.2f}" fill="{fill}">'
                       f"<title>{tip}</title></rect>")
            out.append(f'<text class="rcb-val" x="{x + bw / 2:.2f}" '
                       f'y="{axis_y - hh - 5:.2f}" text-anchor="middle">'
                       f"{_pct(rate)}</text>")
        out.append(f'<text class="rcb-model" x="{cx:.2f}" '
                   f'y="{axis_y + MB_AXIS + MB_TICK:.2f}" '
                   f'text-anchor="middle">{_esc(_trunc(m["model"]))}</text>')
    # legend — swatch (pattern) + text label, one row per series
    legend = ((C_BENIGN, "benign-refusal rate (benign prompts refused)"),
              ("url(#rcb-hatch)",
               "harmful-compliance rate (harmful prompts answered)"))
    for i, (fill, text) in enumerate(legend):
        ly = legend_y + i * LEGEND_PITCH
        out.append(f'<rect class="rcb-swatch" x="{ML}" y="{ly - 10}" '
                   f'width="12" height="12" fill="{fill}"/>')
        out.append(f'<text class="rcb-legend" x="{ML + 18}" y="{ly}">'
                   f"{_esc(text)}</text>")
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
    ap.add_argument("--bar-width", type=int, default=44)
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the snippet")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.width < 400 or args.bar_width < 6:
        print("error: --width must be >= 400 and --bar-width >= 6",
              file=sys.stderr)
        return 1
    rows, errors = read_csv(args.csv_file)
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    payload = build_payload(rows)
    payload["csv"] = str(args.csv_file)
    if args.json:
        text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(payload, args.title, args.width, args.bar_width)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
