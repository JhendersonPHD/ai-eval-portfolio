#!/usr/bin/env python3
"""csv_seed_variance_boxplot_html.py — CSV of per-seed benchmark scores
-> accessible dark-theme HTML multi-seed score-variance boxplot (inline
SVG + a data-table fallback).

Pure stdlib (argparse, csv, html, io, json, math, sys, pathlib); no
external deps, no CDN: ONE self-contained HTML document with an inline
<svg> (class-prefixed svb-*, <style> in the head, no <script>, no
<link>, no src=, no @import, no url(), no xmlns, no http(s) URL
anywhere in the bytes). Wave 115 (neon_1_ci_portfolio).

NOT the wave-180 latency_boxplot_svg.py: that tool takes a JSON of raw
latency samples or precomputed p10..p90 percentiles and writes a
standalone HORIZONTAL .svg with Tukey p10/p90 whiskers. This tool takes
a long-format CSV of (model, seed, score) rows, aggregates the seeds
per model ITSELF, writes an HTML document with a VERTICAL boxplot AND a
data table, and its whiskers are the true MIN and MAX (no fence, no
outlier trimming). Disjoint input, disjoint output, disjoint whisker
law.

Research anchors (fetched 2026-12-21 via ops/research/search_hub.py):
  https://numpy.org/doc/stable/reference/generated/numpy.percentile.html
    — the default `method="linear"` quartile convention reproduced here
    (Hyndman & Fan type 7): the q-quantile of n sorted values sits at
    position q*(n-1), linearly interpolated between the two neighbours.
  https://mlcalculators.com/percentile-calculator/ — "Hyndman and Fan
    catalogued nine definitions in 1996", so the convention MUST be
    named rather than assumed; this tool names it in the <desc> and in
    the envelope, and reduces to it exactly.
  https://www.w3.org/WAI/tutorials/tables/ — header cells must stay
    identifiable when presentation changes: the scope law on the table.
  https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html —
    SC 1.4.3, 4.5:1 for non-large text; every glyph here is 11-13px.

LAWS
  Input CSV: UTF-8 (utf-8-sig; BOM tolerated). The first row is the
    header and must contain EXACTLY {model, seed, score} —
    order-insensitive, case-insensitive, whitespace-stripped, no
    duplicates, no extras. Data rows: model = non-empty string;
    (model, seed) must be unique — a repeated pair is a violation;
    seed = a non-negative INTEGER literal written without a decimal
    point, exponent or sign ("0" and "7" ok, "7.0"/"7e0"/"+7"/"-7"
    rejected, and non-ASCII-digit numerals such as superscripts are
    refused before int() could raise); score = a finite float in
    [0, 100] (the percentage domain; inf/nan rejected). Any violation
    -> rc 1 with a stderr reason carrying the 1-based DATA row number.
    Header-only CSV is VALID: an empty figure, rc 0.
  Aggregation: one five-number summary per model, over that model's
    seed scores. min = smallest, max = largest, Q1/median/Q3 by the
    linear type-7 law. A model with FEWER THAN TWO seeds is a
    violation (single_seed) — a one-seed "distribution" has no variance
    to plot, and this tool does not silently draw a zero-height box.
  Invariants (pinned): min <= Q1 <= median <= Q3 <= max for every
    model; IQR = Q3 - Q1 >= 0; spread = max - min >= IQR; IQR == spread
    iff every seed scored the same. With n = 2 the quartiles sit a
    QUARTER and THREE-QUARTERS of the way along the pair, so IQR is
    exactly HALF the spread — type 7 interpolates, it does not snap to
    observations (that would be a different, named convention).
  Whisker law: whiskers run to the observed MIN and MAX. No 1.5*IQR
    fence, no outlier dots — the chart shows the full observed range,
    and the <desc> says so. DISCLOSED CAVEAT (adversary 2026-12-21):
    at the seed counts this tool is built for (n = 2..10) the Tukey
    fence usually lies OUTSIDE the data anyway, so min/max whiskers and
    fenced whiskers frequently COINCIDE and the law is not a claim that
    the two differ — it is a claim that the convention is STATED, which
    the boxplot literature demands because implementations disagree.
    The fixed axis has the mirror cost: scores clustered in a narrow
    band are visually compressed, so the caption names the widest and
    narrowest spread and the data table carries the exact numbers.
  Axis law: the y axis is the FIXED percentage domain [0, 100] — no
    cropping to the data, no padding, no auto-scaling. A boxplot
    encodes position AND length; cropping the axis would make a
    lower-scoring model look higher (the wave-114 defect). Ticks at
    0, 20, 40, 60, 80, 100.
  Order law: boxes are drawn in CSV DOCUMENT ORDER of first
    appearance, never re-sorted — the reader's row order is the chart's
    x order. The envelope additionally carries `median_rank`, the
    models sorted by median DESC then model ASC, so a reader can rank
    without the chart re-ordering itself.
  Geometry: vertical boxes, one equal slot per model. Slot width =
    plot_w / n_models; box width = min(72, 0.55 * slot). Whisker line
    runs min..max at the slot centre with caps at both ends; the box
    rect spans Q1..Q3; the median is an amber line across the box. A
    zero-IQR box still emits its rect (height 0) plus the median line,
    so a collapsed distribution stays visible.
  Document: <!DOCTYPE html> + <html lang="en">, <title>, one <style>,
    <main> with an <h1>, a <figure class="svb-wrap"> whose
    <figcaption> reads "{title} — N models · M seed runs · widest
    spread {model} ({x}) · narrowest {model} ({y})", the
    <svg role="img" aria-label="..."> with a root <title> AND <desc>,
    then the data-table fallback (<table> with <caption>, thead
    th scope="col", tbody th scope="row" for the model label) carrying
    the same rounded values as the chart.
  Rounding: every displayed number comes from the SAME helper as the
    envelope value it mirrors — five-number values, IQR and spread to 2
    decimals, ticks with %g; the JSON envelope rounds to 6 decimals.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered (stdout document, or --out FILE); rc 1 usage/IO/
    CSV-law violations; rc 2 argparse. --json prints the payload
    {schema, csv, title, n_models, n_rows, n_seeds_total,
    widest_spread_model, narrowest_spread_model, median_rank[...],
    models[{model, n_seeds, min, q1, median, q3, max, iqr, spread}]}.
    The envelope's `csv` field is the input BASENAME only — never an
    absolute path, so the committed artefact stays relocatable.

Usage:
  csv_seed_variance_boxplot_html.py seeds.csv [--out page.html]
      [--title T] [--width 720] [--json]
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

SCHEMA = "l3-portfolio/csv-seed-variance-boxplot/v1"
DEFAULT_TITLE = "Multi-seed benchmark score variance"
REQUIRED = {"model", "seed", "score"}
ML, MR, MT, MB = 72, 24, 36, 72   # plot margins
ROW_H = 112                        # per-model slot height
TICKS = (0.0, 20.0, 40.0, 60.0, 80.0, 100.0)  # fixed percentage domain
MAX_BOX_W = 72.0
BOX_FRAC = 0.55

# House dark palette (wave-110 / wave-113 precedent). Every text pair
# clears WCAG 1.4.3 4.5:1 and every graphical pair clears SC 1.4.11
# 3:1 — both re-derived by the pins, not asserted here.
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
BOX_FILL = "#233047"
WHISKER = "#98a6bc"
BOX_EDGE = "#5b9dff"
MEDIAN = "#ffb86b"


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _fmt(v: float) -> str:
    return f"{v:g}"


def _f2(v: float) -> str:
    return f"{round(v, 2):.2f}"


def _r6(v: float) -> float:
    return round(v, 6)


# ----------------------------------------------------------------- input
def _parse_seed(raw: str) -> int | None:
    """seed law: plain decimal digits ONLY, value >= 0. Rejects any sign
    ('+7', '-7'), a decimal point ('7.0'), an exponent ('7e0'), and any
    non-ASCII-digit numeral. isdecimal() (not isdigit()) so superscripts
    such as '²' are refused before int() would raise."""
    if not raw or not raw.isdecimal():
        return None
    return int(raw)


def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    """-> (rows, errors). rows: [{model, seed, score}] in file order;
    errors: rc-1 reasons (CSV-law violations), each carrying the 1-based
    DATA row number."""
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
    if set(norm) != REQUIRED or len(norm) != len(set(norm)):
        return [], [f"{path}: header must contain exactly "
                    f"{sorted(REQUIRED)} (got {header})"]
    idx = {name: norm.index(name) for name in REQUIRED}
    rows: list[dict] = []
    errors: list[str] = []
    seen: set[tuple[str, int]] = set()
    for n, data_row in enumerate(rows_iter, start=1):
        def cell(col: str) -> str:
            i = idx[col]
            return data_row[i].strip() if i < len(data_row) else ""

        model = cell("model")
        if not model:
            errors.append(f"row {n}: empty model label")
            continue
        seed = _parse_seed(cell("seed"))
        if seed is None:
            errors.append(f"row {n}: seed {cell('seed')!r} is not a "
                          f"non-negative integer literal")
            continue
        key = (model, seed)
        if key in seen:
            errors.append(f"row {n}: duplicate (model, seed) pair "
                          f"({model!r}, {seed})")
            continue
        raw_score = cell("score")
        try:
            score = float(raw_score)
        except ValueError:
            errors.append(f"row {n}: score {raw_score!r} not a plain float")
            continue
        if not math.isfinite(score):
            errors.append(f"row {n}: score {raw_score!r} not finite")
            continue
        if not (0.0 <= score <= 100.0):
            errors.append(f"row {n}: score {score:g} outside [0, 100]")
            continue
        seen.add(key)
        rows.append({"model": model, "seed": seed, "score": score})
    return rows, errors


# ------------------------------------------------------------- statistics
def quantile(sorted_vals: list[float], q: float) -> float:
    """Linear (Hyndman & Fan type 7, the numpy default) quantile of an
    ASCENDING list: position p = q * (n - 1); interpolate between the
    floor and ceil neighbours. n == 1 returns that value for every q."""
    n = len(sorted_vals)
    if n == 0:
        raise ValueError("quantile of an empty sequence")
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    frac = pos - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def summarize(rows: list[dict]) -> tuple[list[dict], list[str]]:
    """rows -> (per-model summaries in document order, single_seed
    violations). A model with < 2 seeds is a violation, not a rendered
    zero-height box."""
    order: list[str] = []
    groups: dict[str, list[float]] = {}
    for r in rows:
        if r["model"] not in groups:
            order.append(r["model"])
            groups[r["model"]] = []
        groups[r["model"]].append(r["score"])
    models: list[dict] = []
    errors: list[str] = []
    for model in order:
        vals = sorted(groups[model])
        if len(vals) < 2:
            errors.append(f"model {model!r}: {len(vals)} seed(s) — a "
                          f"variance boxplot needs at least 2")
            continue
        q1 = quantile(vals, 0.25)
        med = quantile(vals, 0.50)
        q3 = quantile(vals, 0.75)
        models.append({
            "model": model,
            "n_seeds": len(vals),
            "min": _r6(vals[0]),
            "q1": _r6(q1),
            "median": _r6(med),
            "q3": _r6(q3),
            "max": _r6(vals[-1]),
            "iqr": _r6(q3 - q1),
            "spread": _r6(vals[-1] - vals[0]),
        })
    return models, errors


def build_envelope(rows: list[dict], models: list[dict],
                   title: str) -> dict:
    """The --json payload (laws above)."""
    if not models:
        return {"schema": SCHEMA, "title": title, "n_models": 0,
                "n_rows": len(rows), "n_seeds_total": 0,
                "widest_spread_model": None,
                "narrowest_spread_model": None, "median_rank": [],
                "models": []}
    # max()/min() keep the FIRST extremal element, so ties resolve to
    # first document order — stated as a law, not left to CPython detail.
    widest = max(models, key=lambda m: m["spread"])
    narrowest = min(models, key=lambda m: m["spread"])
    rank = [m["model"] for m in
            sorted(models, key=lambda m: (-m["median"], m["model"]))]
    return {
        "schema": SCHEMA,
        "title": title,
        "n_models": len(models),
        "n_rows": len(rows),
        "n_seeds_total": sum(m["n_seeds"] for m in models),
        "widest_spread_model": widest["model"],
        "narrowest_spread_model": narrowest["model"],
        "median_rank": rank,
        "models": models,
    }


# ---------------------------------------------------------------- render
def _caption_tail(env: dict) -> str:
    if not env["models"]:
        return f"{env['n_models']} models · {env['n_rows']} seed runs"
    return (f"{env['n_models']} models · {env['n_rows']} seed runs · "
            f"widest spread {env['widest_spread_model']} "
            f"({_f2(max(m['spread'] for m in env['models']))}) · "
            f"narrowest spread {env['narrowest_spread_model']} "
            f"({_f2(min(m['spread'] for m in env['models']))})")


def _svg(env: dict, title: str, width: int) -> str:
    models = env["models"]
    n = len(models)
    height = MT + n * ROW_H + MB
    plot_w = width - ML - MR
    plot_h = n * ROW_H

    def cy(v: float) -> float:
        return MT + (1.0 - v / 100.0) * plot_h

    slot = plot_w / n if n else plot_w
    box_w = min(MAX_BOX_W, BOX_FRAC * slot)

    tail = _caption_tail(env)
    aria = (f"{title}. {tail}. Box plot of per-model benchmark scores "
            f"across seeds: score in percent from 0 to 100 on the y axis, "
            f"one box per model on the x axis. Each box spans the first "
            f"to third quartile with an amber median line; whiskers run to "
            f"the observed minimum and maximum, with no outlier trimming. "
            f"Quartiles use the linear type-7 convention. The same values "
            f"follow in the data table.")
    out: list[str] = []
    out.append(f'<svg viewBox="0 0 {width} {height}" width="{width}" '
               f'height="{height}" role="img" aria-label="{_esc(aria)}">')
    out.append(f"<title>{_esc(title)}</title>")
    out.append(f"<desc>{_esc(aria)}</desc>")
    out.append(
        "<style>"
        f".svb-tick{{fill:{MUTED};font:11px sans-serif}}"
        f".svb-alabel{{fill:{TEXT};font:12px sans-serif}}"
        f".svb-mlabel{{fill:{TEXT};font:12px sans-serif}}"
        f".svb-grid{{stroke:{GRID};stroke-width:1}}"
        f".svb-axis{{stroke:{MUTED};stroke-width:1}}"
        f".svb-whisker{{stroke:{WHISKER};stroke-width:1.5}}"
        f".svb-box{{fill:{BOX_FILL};stroke:{BOX_EDGE};stroke-width:1.5}}"
        f".svb-median{{stroke:{MEDIAN};stroke-width:2.5}}"
        "</style>")
    for v in TICKS:                                   # gridlines FIRST
        out.append(f'<line class="svb-grid" x1="{ML}" y1="{cy(v):.2f}" '
                   f'x2="{ML + plot_w}" y2="{cy(v):.2f}"/>')
    out.append(f'<line class="svb-axis" x1="{ML}" y1="{MT}" '
               f'x2="{ML}" y2="{MT + plot_h}"/>')
    out.append(f'<line class="svb-axis" x1="{ML}" y1="{MT + plot_h}" '
               f'x2="{ML + plot_w}" y2="{MT + plot_h}"/>')
    for v in TICKS:                                   # y ticks
        y = cy(v)
        out.append(f'<line class="svb-axis" x1="{ML - 5}" y1="{y:.2f}" '
                   f'x2="{ML}" y2="{y:.2f}"/>')
        out.append(f'<text class="svb-tick" x="{ML - 9}" y="{y + 4:.2f}" '
                   f'text-anchor="end">{_esc(_fmt(v))}</text>')
    out.append(f'<text class="svb-alabel" transform="rotate(-90 18 '
               f'{MT + plot_h / 2:.2f})" x="18" y="{MT + plot_h / 2:.2f}" '
               f'text-anchor="middle">score (percent)</text>')
    for i, m in enumerate(models):                     # boxes, in order
        cx = ML + slot * (i + 0.5)
        half = box_w / 2
        tip = (f"{m['model']}: n={m['n_seeds']} seeds, "
               f"min {_f2(m['min'])}, Q1 {_f2(m['q1'])}, "
               f"median {_f2(m['median'])}, Q3 {_f2(m['q3'])}, "
               f"max {_f2(m['max'])}, IQR {_f2(m['iqr'])}, "
               f"spread {_f2(m['spread'])}")
        out.append(f'<g class="svb-series"><title>{_esc(tip)}</title>')
        out.append(f'<line class="svb-whisker" x1="{cx:.2f}" '
                   f'y1="{cy(m["max"]):.2f}" x2="{cx:.2f}" '
                   f'y2="{cy(m["min"]):.2f}"/>')
        for v in (m["min"], m["max"]):
            out.append(f'<line class="svb-whisker" x1="{cx - half / 2:.2f}" '
                       f'y1="{cy(v):.2f}" x2="{cx + half / 2:.2f}" '
                       f'y2="{cy(v):.2f}"/>')
        top = cy(m["q3"])
        box_h = cy(m["q1"]) - top
        out.append(f'<rect class="svb-box" x="{cx - half:.2f}" '
                   f'y="{top:.2f}" width="{box_w:.2f}" '
                   f'height="{box_h:.2f}"/>')
        out.append(f'<line class="svb-median" x1="{cx - half:.2f}" '
                   f'y1="{cy(m["median"]):.2f}" x2="{cx + half:.2f}" '
                   f'y2="{cy(m["median"]):.2f}"/>')
        out.append("</g>")
    for i, m in enumerate(models):                     # x labels LAST
        cx = ML + slot * (i + 0.5)
        out.append(f'<text class="svb-mlabel" x="{cx:.2f}" '
                   f'y="{MT + plot_h + 20}" text-anchor="middle">'
                   f"{_esc(m['model'])}</text>")
        out.append(f'<text class="svb-tick" x="{cx:.2f}" '
                   f'y="{MT + plot_h + 38}" text-anchor="middle">'
                   f"n={m['n_seeds']}</text>")
    out.append("</svg>")
    return "\n".join(out)


def _table(env: dict) -> str:
    out = ["<table>", "<caption>Per-model five-number score summaries "
           "(percent)</caption>",
           "<thead><tr>"
           '<th scope="col">model</th>'
           '<th scope="col">n seeds</th>'
           '<th scope="col">min</th>'
           '<th scope="col">Q1</th>'
           '<th scope="col">median</th>'
           '<th scope="col">Q3</th>'
           '<th scope="col">max</th>'
           '<th scope="col">IQR</th>'
           '<th scope="col">spread</th>'
           "</tr></thead>", "<tbody>"]
    for m in env["models"]:
        out.append(
            f'<tr><th scope="row">{_esc(m["model"])}</th>'
            f"<td>{m['n_seeds']}</td>"
            f"<td>{_f2(m['min'])}</td>"
            f"<td>{_f2(m['q1'])}</td>"
            f"<td>{_f2(m['median'])}</td>"
            f"<td>{_f2(m['q3'])}</td>"
            f"<td>{_f2(m['max'])}</td>"
            f"<td>{_f2(m['iqr'])}</td>"
            f"<td>{_f2(m['spread'])}</td></tr>")
    out.append("</tbody></table>")
    return "\n".join(out)


def render(env: dict, title: str, width: int) -> str:
    doc = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, '
        'initial-scale=1">',
        f"<title>{_esc(title)}</title>",
        "<style>",
        f"body{{margin:0;padding:24px;background:{BG};color:{TEXT};"
        "font:15px/1.5 system-ui,sans-serif}",
        "main{max-width:960px;margin:0 auto}",
        "h1{font-size:20px;margin:0 0 16px}",
        f".svb-wrap{{margin:0 0 24px;padding:16px;background:{PANEL};"
        "border-radius:8px}",
        f".svb-wrap figcaption{{color:{MUTED};font-size:13px;"
        "margin-bottom:12px}",
        "svg{display:block;max-width:100%;height:auto}",
        "table{border-collapse:collapse;width:100%}"
        f"caption{{text-align:left;color:{MUTED};font-size:13px;"
        "padding-bottom:8px}",
        f"th,td{{border:1px solid {GRID};padding:6px 8px;text-align:right;"
        "font-variant-numeric:tabular-nums}",
        f"th[scope]{{color:{TEXT};text-align:left}}",
        "tbody th[scope=row]{font-weight:600}",
        "</style>",
        "</head>",
        "<body>",
        "<main>",
        f"<h1>{_esc(title)}</h1>",
        '<figure class="svb-wrap">',
        f"<figcaption>{_esc(title)} — {_esc(_caption_tail(env))}"
        "</figcaption>",
        _svg(env, title, width),
        "</figure>",
        _table(env),
        "</main>",
        "</body>",
        "</html>",
    ]
    return "\n".join(doc) + "\n"


# ------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv_file", type=Path)
    ap.add_argument("--out", type=Path, default=None,
                    help="write the document here instead of stdout")
    ap.add_argument("--title", default=None,
                    help=f"figure title (default: {DEFAULT_TITLE!r})")
    ap.add_argument("--width", type=int, default=720)
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the document")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    title = args.title if args.title is not None else DEFAULT_TITLE
    rows, errors = read_csv(args.csv_file)
    models, seed_errors = summarize(rows) if not errors else ([], [])
    if errors or seed_errors:
        for e in errors + seed_errors:
            print(e, file=sys.stderr)
        return 1
    env = build_envelope(rows, models, title)
    if args.json:
        payload = dict(env)
        payload["csv"] = args.csv_file.name
        text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(env, title, args.width)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
