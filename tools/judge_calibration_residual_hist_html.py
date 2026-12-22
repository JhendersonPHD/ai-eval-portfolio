#!/usr/bin/env python3
"""Judge-calibration residual histogram card (CSV -> standalone HTML).

Reads a CSV of paired human-vs-LLM judge scores, computes the exact residual
``judge_score - human_score`` for every item, and renders ONE standalone HTML
card: an inline SVG histogram of the residuals plus a text table carrying the
same numbers. Zero CDN, zero JavaScript, zero clock, zero randomness -- the
same input bytes give the same output bytes.

Laws (each pinned by ``tools/test_judge_calibration_residual_hist_html.py``):

1.  ``residual = judge_score - human_score`` in exact ``Fraction`` arithmetic.
    Sign convention: POSITIVE means the judge scored HIGHER than the human.
2.  Bins are anchored at ZERO with a fixed ``--bin-width`` and span the
    OBSERVED residual range. A residual on a bin boundary belongs to the UPPER
    bin; the topmost bin is closed on both ends so the maximum is never lost.
3.  Every bin in the span renders, empty ones included (a zero-height bar), so
    the axis never lies about the shape.
4.  Bias is the MEAN residual; the MEDIAN residual is reported beside it
    because the two disagree under skew. MAE is the mean of ``|residual|``.
    All are exact Fractions, displayed HALF-UP at 1 decimal place.
5.  A disagreement is ``|residual| > --disagree-tol``. The disagreement share
    is that count over the rendered rows, HALF-UP 1dp percent.
6.  The verdict is a fact, not a score: PASS iff ``|bias| <= --bias-tol`` AND
    the disagreement share ``<= --disagree-share-tol``. BOTH gates are named
    with their measured values in the detail line, so a failure is diagnosable.
7.  Duplicate ``item_id`` keeps the FIRST occurrence and reports
    ``duplicate_item``. A score outside ``--scale-min/--scale-max`` is an
    ``off_scale`` finding and still renders. A non-numeric score is a
    ``bad_number`` finding and SKIPS the row.
8.  Structural failures (missing / duplicate / empty header cell, row count
    over ``MAX_ROWS``, bad scale, bad bin width, bad tolerances) render
    STRUCTURAL and exit 2. Exit codes: 0 clean / 1 breach-or-finding /
    2 structural.
9.  One inline SVG, ``role="img"`` + ``aria-labelledby`` pointing at a
    ``<title>`` and a ``<desc>``, plus a per-bar ``<title>`` carrying the bin
    range and the count.
10. The card states its own scope: it measures judge-vs-human calibration on
    the supplied pairs only. It says nothing about inter-annotator agreement
    among humans, and nothing about rank order.

Usage::

    judge_calibration_residual_hist_html.py PAIRED.csv \
        --bin-width 1 --scale-min 1 --scale-max 5 --report
"""
from __future__ import annotations

import argparse
import csv
import html as html_mod
import io
import json
import os
import re
import sys
from fractions import Fraction

GENERATOR = "judge_calibration_residual_hist_html"
SCHEMA = "l3-portfolio/judge-calibration-residual-hist/v1"

REQUIRED_COLS = ("item_id", "human_score", "judge_score")
OPTIONAL_COLS = ("judge_model", "rubric_version", "run_id")
NUM_COLS = ("human_score", "judge_score")

SCALE_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
EM_DASH = "\u2014"

# House palette -- identical constants to latency_sla_percentile_card_html.py
# (w133) and the other lane cards.
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"

# Geometry (pinned): vertical histogram, one column per bin.
SVG_W = 860
PAD_L = 52
PAD_R = 18
PAD_T = 30
PAD_B = 54
PLOT_H = 200
BAR_W_MAX = 72
BAR_W_MIN = 20
BAR_GAP = 8

MAX_ROWS = 80
DEFAULT_BIN_WIDTH = 1
DEFAULT_SCALE_MIN = 1
DEFAULT_SCALE_MAX = 5
DEFAULT_DISAGREE_TOL = 1
DEFAULT_BIAS_TOL = Fraction(1, 2)
DEFAULT_SHARE_TOL = Fraction(1, 4)

STYLE = """
:root{--bg:%(bg)s;--card:%(card)s;--line:%(line)s;--text:%(text)s;
--muted:%(muted)s;--dim:%(dim)s;--obsidian:%(obsidian)s;--pass:%(pass)s;
--warn:%(warn)s;}
*{box-sizing:border-box;}
body{margin:0;padding:28px 18px 48px;background:var(--bg);color:var(--text);
font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;}
main{max-width:940px;margin:0 auto;}
h1{font-size:1.5rem;margin:0 0 6px;letter-spacing:.2px;}
.ls-sub{color:var(--muted);font-size:.86rem;margin:0 0 10px;}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.86em;
background:rgba(148,163,184,.12);padding:1px 5px;border-radius:4px;}
.ls-badge{display:inline-block;padding:3px 10px;border-radius:999px;
font-size:.78rem;font-weight:700;letter-spacing:.6px;vertical-align:2px;}
.ls-badge-pass{background:rgba(56,189,248,.16);color:var(--pass);
border:1px solid rgba(56,189,248,.4);}
.ls-badge-breach{background:rgba(251,113,133,.16);color:var(--warn);
border:1px solid rgba(251,113,133,.4);}
figure{margin:18px 0;padding:14px;background:var(--card);
border:1px solid var(--line);border-radius:12px;}
figcaption{color:var(--muted);font-size:.8rem;margin-top:8px;}
svg{display:block;max-width:100%%;height:auto;}
.jh-bar-ok{fill:var(--pass);}
.jh-bar-over{fill:var(--warn);}
.jh-bar-mix{fill:var(--obsidian);}
.jh-axis{stroke:%(line)s;stroke-width:1;}
.jh-zero{stroke:var(--obsidian);stroke-width:1.5;stroke-dasharray:4 3;}
.jh-count{fill:var(--text);font-size:12px;font-weight:700;text-anchor:middle;}
.jh-lbl{fill:var(--muted);font-size:11px;text-anchor:middle;}
.jh-axlbl{fill:var(--dim);font-size:11px;}
table{border-collapse:collapse;width:100%%;margin:16px 0;
background:var(--card);border:1px solid var(--line);border-radius:10px;
overflow:hidden;}
caption{caption-side:top;text-align:left;color:var(--muted);font-size:.8rem;
padding:10px 12px;}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;
font-size:.86rem;}
th{color:var(--muted);font-weight:600;background:rgba(148,163,184,.06);}
td{font-variant-numeric:tabular-nums;}
tr:last-child td{border-bottom:none;}
dl.jh-stats{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px;
margin:14px 0;padding:14px;background:var(--card);border:1px solid
var(--line);border-radius:10px;font-size:.88rem;}
dt.jh-stats{color:var(--muted);}
dd.jh-stats{margin:0;font-variant-numeric:tabular-nums;}
section.jh-findings ul{margin:6px 0;padding-left:20px;color:var(--muted);
font-size:.86rem;}
p.jh-notes{color:var(--dim);font-size:.78rem;margin-top:22px;}
""" % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
    "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN, "pass": C_PASS,
    "warn": C_WARN,
}


# ------------------------------------------------------------------ helpers


def _frac(text: str) -> Fraction | None:
    """Exact signed decimal -> Fraction, else None (no float rounding)."""
    cell = (text or "").strip()
    if not SCALE_RE.match(cell):
        return None
    return Fraction(cell)


def _half_up(value: Fraction, places: int = 1) -> str:
    """HALF-UP fixed-point display of an exact Fraction (house helper)."""
    if places == 0:
        return str(value.numerator // value.denominator)
    scale = 10 ** places
    scaled = value * scale
    floor = scaled.numerator // scaled.denominator
    rem = scaled - floor
    if rem >= Fraction(1, 2):
        floor += 1
    sign = "-" if floor < 0 else ""
    body = str(abs(floor)).rjust(places + 1, "0")
    return f"{sign}{body[:-places]}.{body[-places:]}"


def _fmt(value: Fraction | None) -> str:
    """Render an exact score-unit value: integer when integral, else 1dp."""
    if value is None:
        return EM_DASH
    if value.denominator == 1:
        return str(value.numerator)
    return _half_up(value, 1)


def md_cell(text: str, width: int) -> str:
    """Truncate + escape for a fixed-width label column (house helper)."""
    cell = (text or "").strip()
    if width > 0 and len(cell) > width:
        cell = cell[: max(width - 1, 1)] + "\u2026"
    return html_mod.escape(cell, quote=True)


# ------------------------------------------------------------------ parsing


def parse_header(header: list) -> dict:
    """Map canonical column name -> index. Raises KeyError on a bad header."""
    seen: dict[str, int] = {}
    for idx, raw in enumerate(header):
        name = (raw or "").strip().lower()
        if not name:
            raise KeyError("empty_header_cell")
        if name in seen:
            raise KeyError(f"duplicate_column:{name}")
        seen[name] = idx
    missing = [c for c in REQUIRED_COLS if c not in seen]
    if missing:
        raise KeyError("missing:" + ",".join(missing))
    return seen


def _cell(row: list, cols: dict, name: str) -> str:
    idx = cols.get(name)
    if idx is None or idx >= len(row):
        return ""
    return (row[idx] or "").strip()


def _num(value: str) -> Fraction | None:
    return _frac(value)


def validate(text: str, source: str, opts: dict) -> dict:
    """Parse + validate the CSV. Never raises for a row-level defect."""
    state: dict = {
        "source": source, "schema": SCHEMA, "generator": GENERATOR,
        "structural": None, "rows": [], "cols": {},
        "ignored_columns": [], "present_optional": [], "absent_optional": [],
        "total_rows": 0,
        "bin_width": opts["bin_width"], "scale_min": opts["scale_min"],
        "scale_max": opts["scale_max"],
        "disagree_tol": opts["disagree_tol"],
        "bias_tol": opts["bias_tol"], "share_tol": opts["share_tol"],
    }
    width = state["bin_width"]
    if width <= 0:
        state["structural"] = "bad_bin_width"
        return state
    if state["scale_min"] >= state["scale_max"]:
        state["structural"] = "bad_scale"
        return state
    if opts["bias_tol"] < 0 or opts["disagree_tol"] < 0 \
            or not (Fraction(0) <= opts["share_tol"] <= Fraction(1)):
        state["structural"] = "bad_tolerance"
        return state
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or not rows[0]:
        state["structural"] = "empty_file"
        return state
    header = rows[0]
    try:
        cols = parse_header(header)
    except KeyError as exc:
        state["structural"] = str(exc.args[0])
        return state
    state["cols"] = cols
    data = rows[1:]
    state["total_rows"] = len(data)
    known = set(REQUIRED_COLS) | set(OPTIONAL_COLS)
    state["ignored_columns"] = sorted(
        n for n in ((c or "").strip().lower() for c in header)
        if n and n not in known)
    state["present_optional"] = [c for c in OPTIONAL_COLS if c in cols]
    state["absent_optional"] = [c for c in OPTIONAL_COLS if c not in cols]
    if len(data) > MAX_ROWS:
        state["structural"] = "row_count"
        return state

    for n, row in enumerate(data):
        rec = {"row": n + 1, "kinds": [], "skip": False, "item_id": "",
               "human": None, "judge": None, "residual": None,
               "off_scale": False, "context": {}, "duplicate": False}
        for col in OPTIONAL_COLS:
            if col not in cols:
                continue
            cell = _cell(row, cols, col)
            if cell:
                rec["context"][col] = cell

        item_id = _cell(row, cols, "item_id")
        rec["item_id"] = item_id
        if not item_id:
            rec["kinds"].append("bad_item_id")

        human = _num(_cell(row, cols, "human_score"))
        judge = _num(_cell(row, cols, "judge_score"))
        if human is None or judge is None:
            rec["kinds"].append("bad_number")
            rec["skip"] = True
        else:
            rec["human"], rec["judge"] = human, judge
            rec["residual"] = judge - human
            lo, hi = state["scale_min"], state["scale_max"]
            if human < lo or human > hi or judge < lo or judge > hi:
                rec["kinds"].append("off_scale")
                rec["off_scale"] = True
        state["rows"].append(rec)
    return state


# -------------------------------------------------------------------- build


def _bin_layout(residuals: list, width: Fraction) -> dict:
    """Zero-anchored bins spanning the observed range. Top bin is closed."""
    lo = min(residuals)
    hi = max(residuals)
    start = (lo // width) * width              # Fraction floordiv -> int
    span = hi - start
    n = max(1, -((-span) // width))            # exact ceiling
    counts = [0] * n
    index: list[int] = []
    for value in residuals:
        i = (value - start) // width           # boundary -> UPPER bin
        if i < 0:
            i = 0
        elif i > n - 1:
            i = n - 1                          # topmost bin closed
        counts[i] += 1
        index.append(i)
    edges = [start + i * width for i in range(n + 1)]
    return {"start": start, "edges": edges, "counts": counts, "index": index,
            "n_bins": n, "width": width}


def _median(values: list) -> Fraction:
    ordered = sorted(values)
    n = len(ordered)
    if n % 2:
        return ordered[n // 2]
    return (ordered[n // 2 - 1] + ordered[n // 2]) / 2


def build(state: dict) -> tuple[list, dict]:
    """Resolve duplicates + order + bins + stats. Returns (rendered, env)."""
    findings: list[dict] = []
    rendered: list[dict] = []
    seen: dict[str, int] = {}
    for rec in state["rows"]:
        for kind in rec["kinds"]:
            findings.append({"row": rec["row"], "kind": kind})
        if rec["skip"]:
            continue
        if rec["item_id"]:
            if rec["item_id"] in seen:
                findings.append({"row": rec["row"], "kind": "duplicate_item"})
                rec["duplicate"] = True
                continue
            seen[rec["item_id"]] = rec["row"]
        rendered.append(rec)

    residuals = [r["residual"] for r in rendered]
    findings.sort(key=lambda f: (f["row"], f["kind"]))
    n = len(rendered)
    layout = _bin_layout(residuals, state["bin_width"]) if n else None
    if layout:
        for rec, idx in zip(rendered, layout["index"]):
            rec["bin"] = idx

    if n:
        bias = sum(residuals) / n
        mae = sum(abs(r) for r in residuals) / n
        median = _median(residuals)
        worst_rec = max(rendered, key=lambda r: (abs(r["residual"]),
                                                 -r["row"]))
        disagree_tol = state["disagree_tol"]
        disagree = [r for r in rendered if abs(r["residual"]) > disagree_tol]
        share = Fraction(len(disagree), n)
    else:
        bias = mae = median = Fraction(0)
        worst_rec = None
        disagree = []
        share = Fraction(0)

    env = {
        "schema": SCHEMA, "source": state["source"],
        "total_rows": state["total_rows"], "rendered_count": n,
        "structural": state["structural"], "findings": findings,
        "rows": rendered, "findings_count": len(findings),
        "bias": bias, "mae": mae, "median": median, "share": share,
        "disagreements": disagree, "worst": worst_rec,
        "layout": layout, "max_count": max(layout["counts"]) if layout else 0,
        "bin_width": state["bin_width"], "scale_min": state["scale_min"],
        "scale_max": state["scale_max"],
        "disagree_tol": state["disagree_tol"],
        "bias_tol": state["bias_tol"], "share_tol": state["share_tol"],
        "ignored_columns": state["ignored_columns"],
        "present_optional": state["present_optional"],
        "absent_optional": state["absent_optional"],
    }
    return rendered, env


def _empty_env(state: dict) -> dict:
    return {
        "schema": SCHEMA, "source": state["source"], "total_rows": 0,
        "rendered_count": 0, "structural": state["structural"],
        "findings": [], "rows": [], "findings_count": 0,
        "bias": Fraction(0), "mae": Fraction(0), "median": Fraction(0),
        "share": Fraction(0), "disagreements": [], "worst": None,
        "layout": None, "max_count": 0,
        "bin_width": state["bin_width"], "scale_min": state["scale_min"],
        "scale_max": state["scale_max"],
        "disagree_tol": state["disagree_tol"], "bias_tol": state["bias_tol"],
        "share_tol": state["share_tol"],
        "ignored_columns": state["ignored_columns"],
        "present_optional": state["present_optional"],
        "absent_optional": state["absent_optional"],
    }


def _verdict(env: dict) -> tuple[str, str]:
    if env["structural"]:
        return "STRUCTURAL", f"structural finding: {env['structural']}"
    if not env["rendered_count"]:
        return "PASS", "no residuals to calibrate; the header is valid"
    bias = env["bias"]
    share = env["share"]
    tol_b, tol_s = env["bias_tol"], env["share_tol"]
    ok_b = abs(bias) <= tol_b
    ok_s = share <= tol_s
    gates = (
        f"|bias| {_fmt(abs(bias))} vs tolerance {_fmt(tol_b)}: "
        f"{'ok' if ok_b else 'OVER'}",
        f"disagreement share {_half_up(share * 100)}% vs tolerance "
        f"{_half_up(tol_s * 100)}%: {'ok' if ok_s else 'OVER'}",
    )
    detail = "; ".join(gates)
    if ok_b and ok_s:
        return "PASS", detail
    return "BREACH", detail


# --------------------------------------------------------------------- svg


def _bin_label(layout: dict, i: int) -> str:
    close = "]" if i == layout["n_bins"] - 1 else ")"
    return f"[{_fmt(layout['edges'][i])},{_fmt(layout['edges'][i + 1])}{close}"


def _svg(env: dict) -> str:
    layout = env["layout"]
    parts: list[str] = []
    height = PAD_T + PLOT_H + PAD_B
    parts.append(
        f'<svg role="img" aria-labelledby="jh-t jh-d" viewBox="0 0 {SVG_W} '
        f'{height}" width="{SVG_W}" height="{height}" '
        f'xmlns="http://www.w3.org/2000/svg">')
    parts.append('<title id="jh-t">Judge calibration residual histogram</title>')
    parts.append(
        '<desc id="jh-d">One vertical bar per residual bin. Bar height is the '
        'number of items whose judge score minus human score falls in that '
        'bin. Bins are anchored at zero. Bar colour states the bin against '
        'the disagreement tolerance: blue = entirely inside it, violet = '
        'straddles the boundary, rose = entirely outside it. Every bar is '
        'labelled '
        'with its bin range and count in text.</desc>')
    if not layout:
        parts.append(f'<text class="jh-axlbl" x="{PAD_L}" y="{PAD_T + 20}">'
                     'no measured residuals</text>')
        parts.append("</svg>")
        return "\n".join(parts)

    n_bins = layout["n_bins"]
    plot_w = SVG_W - PAD_L - PAD_R
    bar_w = min(BAR_W_MAX,
                max(BAR_W_MIN, (plot_w - BAR_GAP * (n_bins - 1)) // n_bins))
    total_w = bar_w * n_bins + BAR_GAP * (n_bins - 1)
    x0 = PAD_L + max(0, (plot_w - total_w) // 2)
    baseline = PAD_T + PLOT_H
    max_count = env["max_count"] or 1
    tol = env["disagree_tol"]

    for i, count in enumerate(layout["counts"]):
        x = x0 + i * (bar_w + BAR_GAP)
        h = round(count / max_count * PLOT_H, 1)
        y = baseline - h
        label = _bin_label(layout, i)
        # three states against the disagreement tolerance: a bin whose whole
        # |residual| range is outside it, one entirely inside it, or one that
        # straddles the boundary.
        lo_abs, hi_abs = abs(layout["edges"][i]), abs(layout["edges"][i + 1])
        tol_cls = ("over" if min(lo_abs, hi_abs) > tol
                   else "ok" if max(lo_abs, hi_abs) <= tol else "mix")
        word = {"ok": "inside", "over": "outside", "mix": "straddles"}[tol_cls]
        parts.append(f"<g><title>{md_cell(label, 24)}: {count} item(s), "
                     f"bin width {_fmt(layout['width'])}, "
                     f"{word} the "
                     f"\u00b1{_fmt(tol)} disagreement tolerance</title>")
        parts.append(f'<rect class="jh-bar-{tol_cls}" '
                     f'x="{x}" y="{y}" width="{bar_w}" height="{h}" rx="2"/>')
        parts.append(f'<text class="jh-count" x="{x + bar_w // 2}" '
                     f'y="{y - 6 if h else baseline - 6}">{count}</text>')
        parts.append(f'<text class="jh-lbl" x="{x + bar_w // 2}" '
                     f'y="{baseline + 16}">{md_cell(label, 14)}</text>')
        parts.append("</g>")

    # zero line, when zero falls inside the observed span
    zero_x = None
    for i in range(n_bins):
        if layout["edges"][i] < 0 < layout["edges"][i + 1]:
            zero_x = x0 + i * (bar_w + BAR_GAP) + bar_w + BAR_GAP // 2
            break
        if layout["edges"][i] == 0:
            zero_x = (x0 + i * (bar_w + BAR_GAP) - BAR_GAP // 2
                      if i else x0)
            break
    if zero_x is None and n_bins > 1 and layout["edges"][-1] == 0:
        zero_x = x0 + (n_bins - 1) * (bar_w + BAR_GAP) + bar_w
    if zero_x is not None:
        parts.append(f'<line class="jh-zero" x1="{zero_x}" y1="{PAD_T - 6}" '
                     f'x2="{zero_x}" y2="{baseline}"/>')
    parts.append(f'<line class="jh-axis" x1="{PAD_L}" y1="{baseline}" '
                 f'x2="{SVG_W - PAD_R}" y2="{baseline}"/>')
    parts.append(f'<text class="jh-axlbl" x="{PAD_L}" '
                 f'y="{PAD_T - 12}">count (max {env["max_count"]})</text>')
    parts.append(f'<text class="jh-axlbl" x="{PAD_L}" '
                 f'y="{baseline + 34}">residual = judge_score - human_score; '
                 f'positive means the judge scored HIGHER than the human</text>')
    parts.append("</svg>")
    return "\n".join(parts)


# ------------------------------------------------------------------- table


def _stats_block(env: dict) -> str:
    rows = [
        ("items scored", str(env["rendered_count"])),
        ("scale", f"{_fmt(env['scale_min'])}..{_fmt(env['scale_max'])}"),
        ("bin width", f"{_fmt(env['bin_width'])} (anchored at zero)"),
        ("bias (mean residual)", _fmt(env["bias"])),
        ("median residual", _fmt(env["median"])),
        ("MAE (mean |residual|)", _fmt(env["mae"])),
    ]
    worst = env["worst"]
    if worst:
        who = md_cell(worst["item_id"] or f"row {worst['row']}", 24)
        ctx = md_cell(", ".join(f"{k}={v}" for k, v in
                                sorted(worst["context"].items())), 40)
        rows.append(("largest |residual|",
                     f"{_fmt(worst['residual'])} ({who}"
                     f"{', ' + ctx if ctx else ''})"))
    rows.append(("disagreements (|residual| > "
                 f"{_fmt(env['disagree_tol'])})",
                 f"{len(env['disagreements'])} of {env['rendered_count']} "
                 f"({_half_up(env['share'] * 100)}%)"))
    rows.append(("tolerances",
                 f"|bias| <= {_fmt(env['bias_tol'])}, share <= "
                 f"{_half_up(env['share_tol'] * 100)}%"))
    out = ['<dl class="jh-stats">']
    for name, value in rows:
        out.append(f"<dt>{md_cell(name, 44)}</dt><dd>{value}</dd>")
    out.append("</dl>")
    return "\n".join(out)


def _table(env: dict) -> str:
    out = ["<table>",
           "<caption>Residual bins -- the same numbers as the chart, as "
           "text. Shares are of the rendered items and are HALF-UP at one "
           "decimal place.</caption>",
           "<thead><tr>",
           '<th scope="col">bin</th>',
           '<th scope="col">count</th>',
           '<th scope="col">share of items</th>',
           '<th scope="col">tolerance</th>',
           "</tr></thead><tbody>"]
    layout = env["layout"]
    if not layout:
        out.append('<tr><td colspan="4">no measured residuals</td></tr>')
        out.append("</tbody></table>")
        return "\n".join(out)
    n = env["rendered_count"] or 1
    tol = env["disagree_tol"]
    for i, count in enumerate(layout["counts"]):
        label = _bin_label(layout, i)
        share = _half_up(Fraction(count, n) * 100)
        lo_abs, hi_abs = abs(layout["edges"][i]), abs(layout["edges"][i + 1])
        tol_cls = ("over" if min(lo_abs, hi_abs) > tol
                   else "ok" if max(lo_abs, hi_abs) <= tol else "mix")
        word = {"ok": "inside", "over": "outside", "mix": "straddles"}[tol_cls]
        out.append(
            f'<tr><td>{md_cell(label, 18)}</td><td>{count}</td>'
            f"<td>{share}%</td>"
            f"<td>{word} \u00b1{_fmt(tol)}</td>"
            "</tr>")
    out.append("</tbody></table>")
    return "\n".join(out)


def render(state: dict, env: dict, title: str) -> str:
    verdict, detail = _verdict(env)
    badge = "ls-badge-pass" if verdict == "PASS" else "ls-badge-breach"
    parts: list[str] = []
    parts.append('<!DOCTYPE html>\n<html lang="en">\n<head>\n')
    parts.append('<meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width, '
                 'initial-scale=1">')
    parts.append(f"<title>{md_cell(title, 90)}</title>\n")
    parts.append(f"<style>\n{STYLE}\n</style>\n</head>\n<body>\n<main>\n")
    parts.append(f"<h1>{md_cell(title, 90)}</h1>\n")
    parts.append(
        f'<p class="ls-sub">Source: <code>{md_cell(env["source"], 70)}</code>'
        f" -- {env['total_rows']} data row(s), {env['rendered_count']} "
        f"scored. Schema <code>{SCHEMA}</code>.</p>\n")
    parts.append(f'<p><span class="ls-badge {badge}">{verdict}</span> '
                 f"{md_cell(detail, 170)}</p>\n")

    present = ", ".join(f"<code>{c}</code>" for c in env["present_optional"])
    absent = ", ".join(f"<code>{c}</code>" for c in env["absent_optional"])
    ignored = ", ".join(f"<code>{c}</code>" for c in env["ignored_columns"])
    parts.append("<p class=\"ls-sub\">Provenance columns present: "
                 f"{present or '<em>none</em>'}. Absent: "
                 f"{absent or '<em>none</em>'}. Ignored columns: "
                 f"{ignored or '<em>none</em>'}. A residual compares two "
                 "scores of the SAME item, so a pair scored by two different "
                 "judges is two rows, not one.</p>\n")

    parts.append('<figure class="jh-fig">\n')
    parts.append(_svg(env))
    parts.append("\n<figcaption>Bar height = items per residual bin on a "
                 "shared count scale; the dashed line marks residual zero. "
                 "Bar colour: blue = inside the disagreement tolerance, "
                 "violet = straddles it, rose = outside it. Empty bins "
                 "still draw, so a gap in the distribution is "
                 "visible rather than hidden.</figcaption>\n</figure>\n")
    parts.append(_stats_block(env))
    parts.append(_table(env))
    parts.append("\n")

    if env["findings"]:
        parts.append('<section class="jh-findings">\n<h2>Findings</h2>\n'
                     "<ul>\n")
        for f in env["findings"]:
            parts.append(f'<li>row {f["row"]}: '
                         f'<code>{md_cell(f["kind"], 24)}</code></li>\n')
        parts.append("</ul>\n</section>\n")

    parts.append("<p class=\"jh-notes\">\n")
    parts.append("Laws: residual is <code>judge_score - human_score</code> in "
                 "exact <code>Fraction</code> arithmetic, so POSITIVE means "
                 "the judge scored HIGHER than the human; bins are anchored "
                 "at zero and span the observed range, a residual on a bin "
                 "boundary belongs to the UPPER bin and the topmost bin is "
                 "closed; empty bins still render; bias is the MEAN residual "
                 "and the median is reported beside it because they disagree "
                 f"under skew; MAE is the mean of <code>|residual|</code>; "
                 "display is HALF-UP at one decimal place; duplicates keep "
                 "the first occurrence; the verdict names BOTH tolerances "
                 f"with their measured values; generator <code>{GENERATOR}"
                 "</code>; no clock, no randomness, no JavaScript, no CDN. "
                 "Scope: judge-vs-human calibration on these pairs only -- "
                 "not inter-annotator agreement among humans, and not rank "
                 "order.\n</p>\n")
    parts.append("</main>\n</body>\n</html>\n")
    return "".join(parts)


# --------------------------------------------------------------------- json


def json_payload(env: dict, title: str) -> dict:
    verdict, detail = _verdict(env)
    layout = env["layout"]
    bins = []
    if layout:
        n = env["rendered_count"] or 1
        for i, count in enumerate(layout["counts"]):
            bins.append({
                "index": i, "label": _bin_label(layout, i),
                "lo": float(layout["edges"][i]),
                "hi": float(layout["edges"][i + 1]),
                "closed": i == layout["n_bins"] - 1,
                "count": count,
                "share_pct": float(Fraction(count, n) * 100),
            })
    worst = env["worst"]
    return {
        "schema": SCHEMA, "generator": GENERATOR, "title": title,
        "source": env["source"], "verdict": verdict, "detail": detail,
        "structural": env["structural"], "total_rows": env["total_rows"],
        "rendered_count": env["rendered_count"],
        "findings": env["findings"],
        "bin_width": float(env["bin_width"]),
        "scale": [float(env["scale_min"]), float(env["scale_max"])],
        "bias": float(env["bias"]), "median_residual": float(env["median"]),
        "mae": float(env["mae"]),
        "disagree_tol": float(env["disagree_tol"]),
        "bias_tol": float(env["bias_tol"]),
        "share_tol": float(env["share_tol"]),
        "disagreement_count": len(env["disagreements"]),
        "disagreement_share_pct": float(env["share"] * 100),
        "max_count": env["max_count"], "bins": bins,
        "worst": ({"item_id": worst["item_id"], "row": worst["row"],
                   "residual": float(worst["residual"])}
                  if worst else None),
        "ignored_columns": env["ignored_columns"],
        "present_optional": env["present_optional"],
        "absent_optional": env["absent_optional"],
        "rows": [{"row": r["row"], "item_id": r["item_id"],
                  "human_score": float(r["human"]) if r["human"] is not None
                  else None,
                  "judge_score": float(r["judge"]) if r["judge"] is not None
                  else None,
                  "residual": float(r["residual"])
                  if r["residual"] is not None else None,
                  "bin": r.get("bin"), "off_scale": r["off_scale"],
                  "context": dict(sorted(r["context"].items()))}
                 for r in env["rows"]],
    }


def compute(text: str, source: str, title: str, opts: dict) -> dict:
    state = validate(text, source, opts)
    if state["structural"]:
        return {"state": state, "env": _empty_env(state), "title": title}
    rendered, env = build(state)
    return {"state": state, "env": env, "title": title}


def rc_of(env: dict) -> int:
    if env["structural"]:
        return 2
    verdict, _ = _verdict(env)
    return 0 if verdict == "PASS" else 1


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv_file", help="the paired human/judge score CSV")
    ap.add_argument("--title", default=None, help="card heading")
    ap.add_argument("--out", help="write the selected format here")
    ap.add_argument("--format", choices=("html", "json", "both"),
                    default="html")
    ap.add_argument("--bin-width", type=Fraction, default=DEFAULT_BIN_WIDTH,
                    help="histogram bin width in score units (default 1)")
    ap.add_argument("--scale-min", type=Fraction, default=DEFAULT_SCALE_MIN)
    ap.add_argument("--scale-max", type=Fraction, default=DEFAULT_SCALE_MAX)
    ap.add_argument("--disagree-tol", type=Fraction,
                    default=DEFAULT_DISAGREE_TOL,
                    help="|residual| strictly above this is a disagreement")
    ap.add_argument("--bias-tol", type=Fraction, default=DEFAULT_BIAS_TOL,
                    help="PASS gate on |mean residual|")
    ap.add_argument("--share-tol", type=Fraction, default=DEFAULT_SHARE_TOL,
                    help="PASS gate on the disagreement share (0..1)")
    ap.add_argument("--report", action="store_true",
                    help="print the rc line and the counts to stderr")
    args = ap.parse_args(argv)

    opts = {"bin_width": args.bin_width, "scale_min": args.scale_min,
            "scale_max": args.scale_max, "disagree_tol": args.disagree_tol,
            "bias_tol": args.bias_tol, "share_tol": args.share_tol}
    title = (args.title or "Judge calibration residual histogram").strip()
    if not title:
        print("jh: bad title", file=sys.stderr)
        return 2
    try:
        with open(args.csv_file, encoding="utf-8-sig", newline="") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"jh: {exc}", file=sys.stderr)
        return 2
    bundle = compute(text, args.csv_file, title, opts)
    env = bundle["env"]
    page = render(bundle["state"], env, title)
    rc = rc_of(env)
    payload = json.dumps(json_payload(env, title), indent=2,
                         ensure_ascii=False, sort_keys=True)
    if args.format == "json":
        out = payload
    elif args.format == "both":
        out = page + "\n" + payload
    else:
        out = page
    if args.out:
        parent = os.path.dirname(args.out)
        if parent:
            os.makedirs(parent, exist_ok=True)
        try:
            with open(args.out, "w", encoding="utf-8", newline="") as fh:
                fh.write(out)
        except OSError as exc:
            print(f"jh: cannot write {args.out}: {exc}", file=sys.stderr)
            return 2
    sys.stdout.write(out if out.endswith("\n") else out + "\n")
    if args.report:
        verdict, _ = _verdict(env)
        print(f"jh: rc={rc} verdict={verdict} "
              f"rows={env['rendered_count']} "
              f"bins={0 if not env['layout'] else env['layout']['n_bins']} "
              f"max_count={env['max_count']} "
              f"disagreements={len(env['disagreements'])} "
              f"findings={len(env['findings'])}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())