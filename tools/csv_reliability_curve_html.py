#!/usr/bin/env python3
"""csv_reliability_curve_html.py — CSV reliability bins -> accessible
dark-theme HTML model-calibration reliability curve (inline SVG + a
data-table fallback).

Pure stdlib (argparse, csv, html, io, json, math, sys, pathlib); no
external deps, no CDN: ONE self-contained HTML document with an inline
<svg> (class-prefixed crc-*, <style> in the head, no <script>, no
<link>, no src=, no @import, no http(s) URL anywhere in the bytes).
Wave 110 (neon_1_ci_portfolio).

NOT the wave-80 reliability_diagram_svg.py: that tool takes RAW
confidence/label JSON and bins it itself, writing a standalone .svg.
This tool takes PRE-AGGREGATED bins from a CSV and writes an HTML
document with a chart AND a table, so the two never overlap.

Research anchors (fetched 2026-12-21):
  https://arxiv.org/html/1908.11528v2 — "test samples are binned based on
    the range of confidence" (Bin-wise Temperature Scaling) — the bin is
    the unit a reliability diagram is drawn from.
  https://d2l.smola.org/slides/pytorch/chapter_linear-classification/classification.pdf
    — "Partition [0,1] into B = 10 confidence bins, I_b = [(b-1)/B, b/B)"
    — the half-open equal-width convention this repo already pins.
  https://mbrenndoerfer.com/writing/calibration-machine-learning-confidence-accuracy-ece/code-implementation
    — confidence vs observed accuracy is the calibration axis pair; the
    gap sign convention used below.
  https://wpdean.com/svg-in-html/ — inline SVG accessible name via
    <title> + long description via <desc> (neither renders on screen).
  https://www.w3.org/WAI/tutorials/tables/ — header cells must stay
    identifiable when presentation changes: the scope law on the table.

LAWS
  Input CSV: UTF-8 (utf-8-sig; BOM tolerated). First row is the header
    and must contain EXACTLY {bin, mean_confidence, observed_accuracy,
    n_samples} — order-insensitive, case-insensitive, whitespace-
    stripped, no duplicates, no extras. Data rows: bin = non-empty
    string, exact-duplicate bin labels rejected; mean_confidence and
    observed_accuracy = plain float in [0, 1] AND finite (inf/nan
    rejected); n_samples = a positive INTEGER written without a decimal
    point or exponent ("40" ok, "40.0"/"4e1"/"0"/"-3" rejected). Any
    violation -> rc 1 with a stderr reason carrying the 1-based DATA row
    number. Header-only CSV is VALID: an empty curve, rc 0.
  Derived per bin: gap = observed_accuracy - mean_confidence (positive
    = underconfident, negative = overconfident, zero = calibrated);
    weight = n_samples / N over all bins.
  ECE = sum over bins of weight * |gap|  (L1, sample-weighted);
    MCE = max over bins of |gap|; weighted_mean_confidence and
    weighted_observed_accuracy are the n_samples-weighted means;
    max_abs_gap_bin names the bin with the largest |gap| (ties broken by
    first document order). ECE <= MCE <= 1 and both are 0 iff every gap
    is 0. With no bins, ECE/MCE/weighted means/max_abs_gap_bin are None.
  Geometry: BOTH axes are the fixed calibration square [0, 1] — no
    padding, no auto-scaling (a reliability diagram's meaning is the
    position relative to the diagonal). Plot box 640x520 default
    (--width/--height), margins L64 R24 T36 B56. Five ticks per axis at
    0, 0.25, 0.5, 0.75, 1 rendered with %g. x = mean_confidence, y =
    observed_accuracy (y inverted). A 45-degree perfect-calibration
    diagonal runs corner to corner (crc-diag). Each bin draws a gap
    connector from its diagonal point (conf, conf) to (conf, acc)
    BEFORE its marker, so the signed gap is visible as a length, not as
    a colour alone. Markers r=5, class crc-pt-under / crc-pt-over /
    crc-pt-exact, each with a <title>. A polyline (crc-line) joins the
    markers sorted by mean_confidence ascending and renders ONLY when
    there are >= 2 bins. SVG paint order: gridlines, axes, x ticks, y
    ticks, axis labels, diagonal, gap connectors, polyline, markers.
  Document: <!DOCTYPE html> + <html lang="en">, <title>, one <style>,
    <main> with an <h1>, a <figure class="crc-wrap"> whose
    <figcaption> reads "{title} — N bins · N samples · ECE x · MCE y ·
    {dominant direction}", the <svg role="img" aria-label="..."> with a
    root <title> AND <desc>, then the data-table fallback (<table> with
    <caption>, thead th scope="col", tbody th scope="row" for the bin
    label) carrying the same rounded values as the chart.
  Rounding: every displayed number comes from the SAME helper as the
    envelope value it mirrors — conf/acc/weight to 2 decimals, gap/ECE/
    MCE to 4, ticks with %g; the JSON envelope rounds to 6 decimals.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered (stdout document, or --out FILE); rc 1 usage/IO/
    CSV-law violations; rc 2 argparse. --json prints the payload
    {schema, csv, title, n_bins, n_samples, ece, mce,
    weighted_mean_confidence, weighted_observed_accuracy,
    max_abs_gap_bin, bins[{bin, mean_confidence, observed_accuracy,
    n_samples, weight, gap, direction}]}. The envelope's `csv` field is
    the input BASENAME only — never an absolute path, so the committed
    artefact stays relocatable.

Usage:
  csv_reliability_curve_html.py bins.csv [--out page.html]
      [--title T] [--width 640] [--height 520] [--json]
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

SCHEMA = "l3-portfolio/csv-reliability-curve/v1"
DEFAULT_TITLE = "Model calibration reliability curve"
REQUIRED = {"bin", "mean_confidence", "observed_accuracy", "n_samples"}
ML, MR, MT, MB = 64, 24, 36, 56          # plot margins
TICKS = (0.0, 0.25, 0.5, 0.75, 1.0)       # both axes (law)

# House dark palette (wave-80 / wave-109 precedent); every text/fill pair
# clears WCAG 1.4.3 4.5:1 on both surfaces — re-derived by the pins.
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
UNDER = "#34d399"      # accuracy above confidence
OVER = "#ffb86b"       # accuracy below confidence (overconfident)
EXACT = "#c9d1d9"


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _fmt(v: float) -> str:
    return f"{v:g}"


def _f2(v: float) -> str:
    return f"{round(v, 2):.2f}"


def _f4(v: float) -> str:
    return f"{round(v, 4):.4f}"


def _r6(v: float) -> float:
    return round(v, 6)


def direction_of(gap: float) -> str:
    """Signed-gap word (law): >0 underconfident, <0 overconfident."""
    if gap > 0:
        return "underconfident"
    if gap < 0:
        return "overconfident"
    return "calibrated"


# ----------------------------------------------------------------- input
def _parse_count(raw: str) -> int | None:
    """n_samples law: plain decimal digits ONLY, value > 0. Rejects any
    sign ('+5', '-3'), a decimal point ('40.0'), an exponent ('4e1'),
    zero, and any non-ASCII-digit numeral. isdecimal() (not isdigit()) so
    superscripts such as '²' are refused before int() would raise."""
    if not raw or not raw.isdecimal():
        return None
    value = int(raw)
    return value if value > 0 else None


def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    """-> (rows, errors). rows: [{bin, mean_confidence,
    observed_accuracy, n_samples}] in file order; errors: rc-1 reasons
    (CSV-law violations), each carrying the 1-based DATA row number."""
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
    seen: set[str] = set()
    for n, data_row in enumerate(rows_iter, start=1):
        def cell(col: str) -> str:
            i = idx[col]
            return data_row[i].strip() if i < len(data_row) else ""

        label = cell("bin")
        if not label:
            errors.append(f"row {n}: empty bin label")
            continue
        if label in seen:
            errors.append(f"row {n}: duplicate bin {label!r}")
            continue
        bad: str | None = None
        conf: float | None = None
        acc: float | None = None
        count: int | None = None
        for col in ("mean_confidence", "observed_accuracy"):
            raw_cell = cell(col)
            try:
                value = float(raw_cell)
            except ValueError:
                bad = f"row {n}: {col} {raw_cell!r} not a plain float"
                break
            if not math.isfinite(value):
                bad = f"row {n}: {col} {raw_cell!r} not finite"
                break
            if not (0.0 <= value <= 1.0):
                bad = f"row {n}: {col} {value:g} outside [0, 1]"
                break
            if col == "mean_confidence":
                conf = value
            else:
                acc = value
        if bad is None:
            count = _parse_count(cell("n_samples"))
            if count is None:
                bad = (f"row {n}: n_samples {cell('n_samples')!r} is not a "
                       f"positive integer literal")
        if bad is not None:
            errors.append(bad)
            continue
        seen.add(label)
        rows.append({"bin": label, "mean_confidence": conf,
                     "observed_accuracy": acc, "n_samples": count})
    return rows, errors


# ------------------------------------------------------------- statistics
def calibrate(rows: list[dict]) -> dict:
    """Bin rows -> the calibration envelope (laws above)."""
    total = sum(r["n_samples"] for r in rows)
    bins: list[dict] = []
    for r in rows:
        gap = r["observed_accuracy"] - r["mean_confidence"]
        bins.append({
            "bin": r["bin"],
            "mean_confidence": _r6(r["mean_confidence"]),
            "observed_accuracy": _r6(r["observed_accuracy"]),
            "n_samples": r["n_samples"],
            "weight": _r6(r["n_samples"] / total) if total else 0.0,
            "gap": _r6(gap),
            "direction": direction_of(gap),
        })
    if not bins or not total:
        return {"schema": SCHEMA, "title": DEFAULT_TITLE, "n_bins":
                len(bins), "n_samples": total, "ece": None, "mce": None,
                "weighted_mean_confidence": None,
                "weighted_observed_accuracy": None,
                "max_abs_gap_bin": None, "bins": bins}
    ece = sum(b["weight"] * abs(b["gap"]) for b in bins)
    mce = max(abs(b["gap"]) for b in bins)
    wconf = sum(b["weight"] * b["mean_confidence"] for b in bins)
    wacc = sum(b["weight"] * b["observed_accuracy"] for b in bins)
    # max() keeps the FIRST maximal element, so ties resolve to first
    # document order — stated as a law, not left to CPython detail.
    worst = max(bins, key=lambda b: abs(b["gap"]))
    return {"schema": SCHEMA, "title": DEFAULT_TITLE, "n_bins": len(bins),
            "n_samples": total, "ece": _r6(ece), "mce": _r6(mce),
            "weighted_mean_confidence": _r6(wconf),
            "weighted_observed_accuracy": _r6(wacc),
            "max_abs_gap_bin": worst["bin"], "bins": bins}


def dominant_direction(bins: list[dict]) -> str:
    """The n_samples-weighted majority direction word (figcaption tail)."""
    if not bins:
        return "no bins"
    votes = {"underconfident": 0.0, "overconfident": 0.0, "calibrated": 0.0}
    for b in bins:
        votes[b["direction"]] += b["weight"]
    best = max(votes, key=lambda k: (votes[k], k == "calibrated"))
    if votes[best] == 0.0:
        return "no bins"
    return best


# ---------------------------------------------------------------- render
def _svg(env: dict, title: str, width: int, height: int) -> str:
    bins = env["bins"]
    plot_w = width - ML - MR
    plot_h = height - MT - MB

    def cx(v: float) -> float:
        return ML + v * plot_w

    def cy(v: float) -> float:
        return MT + (1.0 - v) * plot_h

    tail = (f"{env['n_bins']} bins · {env['n_samples']} samples · "
            f"ECE {_f4(env['ece']) if env['ece'] is not None else 'n/a'} · "
            f"MCE {_f4(env['mce']) if env['mce'] is not None else 'n/a'} · "
            f"{dominant_direction(bins)}")
    aria = (f"{title}. {tail}. Reliability diagram: mean confidence in "
            f"0 to 1 on the x axis, observed accuracy in 0 to 1 on the y "
            f"axis, with a 45 degree perfect-calibration diagonal. Each "
            f"bin is a circle joined to the diagonal by a gap connector; "
            f"the same values follow in the data table.")
    out: list[str] = []
    out.append(f'<svg viewBox="0 0 {width} {height}" width="{width}" '
               f'height="{height}" role="img" aria-label="{_esc(aria)}">')
    out.append(f"<title>{_esc(title)}</title>")
    out.append(f"<desc>{_esc(aria)}</desc>")
    out.append(
        "<style>"
        f".crc-tick{{fill:{MUTED};font:11px sans-serif}}"
        f".crc-alabel{{fill:{TEXT};font:12px sans-serif}}"
        f".crc-grid{{stroke:{GRID};stroke-width:1}}"
        f".crc-axis{{stroke:{MUTED};stroke-width:1}}"
        f".crc-diag{{stroke:{MUTED};stroke-width:1.5;"
        "stroke-dasharray:5 4}"
        f".crc-gap-under{{stroke:{UNDER};stroke-width:2}}"
        f".crc-gap-over{{stroke:{OVER};stroke-width:2}}"
        f".crc-gap-exact{{stroke:{EXACT};stroke-width:2}}"
        f".crc-pt-under{{fill:{UNDER}}}"
        f".crc-pt-over{{fill:{OVER}}}"
        f".crc-pt-exact{{fill:{EXACT}}}"
        f".crc-line{{fill:none;stroke:{ACCENT};stroke-width:2;"
        "stroke-linejoin:round}"
        "</style>")
    for v in TICKS:                                   # gridlines FIRST
        out.append(f'<line class="crc-grid" x1="{cx(v):.2f}" y1="{MT}" '
                   f'x2="{cx(v):.2f}" y2="{MT + plot_h}"/>')
        out.append(f'<line class="crc-grid" x1="{ML}" y1="{cy(v):.2f}" '
                   f'x2="{ML + plot_w}" y2="{cy(v):.2f}"/>')
    out.append(f'<line class="crc-axis" x1="{ML}" y1="{MT + plot_h}" '
               f'x2="{ML + plot_w}" y2="{MT + plot_h}"/>')
    out.append(f'<line class="crc-axis" x1="{ML}" y1="{MT}" '
               f'x2="{ML}" y2="{MT + plot_h}"/>')
    for v in TICKS:                                   # x ticks
        x = cx(v)
        out.append(f'<line class="crc-axis" x1="{x:.2f}" '
                   f'y1="{MT + plot_h}" x2="{x:.2f}" '
                   f'y2="{MT + plot_h + 5}"/>')
        out.append(f'<text class="crc-tick" x="{x:.2f}" '
                   f'y="{MT + plot_h + 18}" text-anchor="middle">'
                   f"{_esc(_fmt(v))}</text>")
    for v in TICKS:                                   # then y ticks
        y = cy(v)
        out.append(f'<line class="crc-axis" x1="{ML - 5}" y1="{y:.2f}" '
                   f'x2="{ML}" y2="{y:.2f}"/>')
        out.append(f'<text class="crc-tick" x="{ML - 9}" y="{y + 4:.2f}" '
                   f'text-anchor="end">{_esc(_fmt(v))}</text>')
    out.append(f'<text class="crc-alabel" x="{ML + plot_w / 2:.2f}" '
               f'y="{height - 12}" text-anchor="middle">'
               f"mean confidence (0 to 1)</text>")
    out.append(f'<text class="crc-alabel" transform="rotate(-90 16 '
               f'{MT + plot_h / 2:.2f})" x="16" y="{MT + plot_h / 2:.2f}" '
               f'text-anchor="middle">observed accuracy (0 to 1)</text>')
    out.append(f'<line class="crc-diag" x1="{cx(0.0):.2f}" '
               f'y1="{cy(0.0):.2f}" x2="{cx(1.0):.2f}" '
               f'y2="{cy(1.0):.2f}"/>')
    ordered = sorted(bins, key=lambda b: (b["mean_confidence"], b["bin"]))
    suffix = {"underconfident": "under", "overconfident": "over",
              "calibrated": "exact"}
    for b in ordered:                                 # gap connectors
        c = b["mean_confidence"]
        out.append(f'<line class="crc-gap-{suffix[b["direction"]]}" '
                   f'x1="{cx(c):.2f}" y1="{cy(c):.2f}" '
                   f'x2="{cx(c):.2f}" y2="{cy(b["observed_accuracy"]):.2f}"/>')
    if len(ordered) >= 2:                             # polyline >= 2
        pts = " ".join(
            f"{cx(b['mean_confidence']):.2f},"
            f"{cy(b['observed_accuracy']):.2f}" for b in ordered)
        out.append(f'<polyline class="crc-line" points="{pts}"/>')
    for b in ordered:                                 # markers LAST
        tip = (f"{b['bin']}: confidence {_f2(b['mean_confidence'])}, "
               f"accuracy {_f2(b['observed_accuracy'])}, "
               f"gap {_f4(b['gap'])} ({b['direction']}), "
               f"n={b['n_samples']}")
        out.append(f'<circle class="crc-pt-{suffix[b["direction"]]}" '
                   f'cx="{cx(b["mean_confidence"]):.2f}" '
                   f'cy="{cy(b["observed_accuracy"]):.2f}" r="5">'
                   f"<title>{_esc(tip)}</title></circle>")
    out.append("</svg>")
    return "\n".join(out)


def _table(env: dict) -> str:
    out = ["<table>", "<caption>Per-bin calibration values</caption>",
           "<thead><tr>"
           '<th scope="col">bin</th>'
           '<th scope="col">mean confidence</th>'
           '<th scope="col">observed accuracy</th>'
           '<th scope="col">gap</th>'
           '<th scope="col">direction</th>'
           '<th scope="col">n samples</th>'
           '<th scope="col">weight</th>'
           "</tr></thead>", "<tbody>"]
    for b in env["bins"]:
        out.append(
            f'<tr><th scope="row">{_esc(b["bin"])}</th>'
            f"<td>{_f2(b['mean_confidence'])}</td>"
            f"<td>{_f2(b['observed_accuracy'])}</td>"
            f"<td>{_f4(b['gap'])}</td>"
            f"<td>{_esc(b['direction'])}</td>"
            f"<td>{b['n_samples']}</td>"
            f"<td>{_f2(b['weight'])}</td></tr>")
    out.append("</tbody></table>")
    return "\n".join(out)


def render(env: dict, title: str, width: int, height: int) -> str:
    tail = (f"{env['n_bins']} bins · {env['n_samples']} samples · "
            f"ECE {_f4(env['ece']) if env['ece'] is not None else 'n/a'} · "
            f"MCE {_f4(env['mce']) if env['mce'] is not None else 'n/a'} · "
            f"{dominant_direction(env['bins'])}")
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
        f".crc-wrap{{margin:0 0 24px;padding:16px;background:{PANEL};"
        "border-radius:8px}",
        f".crc-wrap figcaption{{color:{MUTED};font-size:13px;"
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
        '<figure class="crc-wrap">',
        f"<figcaption>{_esc(title)} — {_esc(tail)}</figcaption>",
        _svg(env, title, width, height),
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
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--height", type=int, default=520)
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the document")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    title = args.title if args.title is not None else DEFAULT_TITLE
    rows, errors = read_csv(args.csv_file)
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    env = calibrate(rows)
    env["title"] = title
    if args.json:
        payload = dict(env)
        payload["csv"] = args.csv_file.name
        text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(env, title, args.width, args.height)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
