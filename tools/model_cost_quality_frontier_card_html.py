#!/usr/bin/env python3
r"""model_cost_quality_frontier_card_html.py — CSV rows -> a single-file
dark-theme HTML CARD with an inline SVG of USD-per-1k-tasks vs eval
accuracy, an ACCURACY FLOOR, and the cheapest model that clears it.

Pure stdlib (argparse, csv, decimal, html, io, json, re, sys, pathlib); no
third-party imports, no network, no CDN, no clock, no RNG, no hostname. Wave
128 (neon_1_ci_portfolio).

INPUT CSV (header required, EXACTLY {model, cost_usd_per_1k, accuracy_pct}
— order-, case- and whitespace-insensitive; the SAME header as
tools/csv_pareto_scatter_cost_example.csv, so fixtures interchange between
the two tools)::

    model,cost_usd_per_1k,accuracy_pct
    small-fast,0.05,62.5
    mid-workhorse,0.40,84

WHY THIS IS NOT csv_pareto_scatter_html.py --x-axis cost
  That sibling (waves 94/106) answers "where is the Pareto frontier": it
  classes every model as frontier or dominated and reports the marginal
  price of accuracy ALONG the frontier. It has no notion of a requirement.
  This tool answers the question a buyer actually asks — "I need >= 85%
  accuracy; what is the cheapest thing that gives it to me, and what does
  going to the most expensive qualifying model buy me?" — which is a
  FLOOR constraint (horizontal, a minimum on y), not a frontier property.
  Three consequences the sibling cannot express:
    * a THIRD class, ``below_floor``: a model that is on the Pareto frontier
      yet disqualified by the requirement;
    * a PICK — the cheapest qualifying model — with a savings figure against
      the dearest qualifying one;
    * the floor is a line the reader can see crossing the plot.
  The sibling also parses money as a float and formats it with %g; here money
  is decimal.Decimal end to end, so $0.30 is never 0.30000000000000004 and
  every displayed dollar figure is an exact HALF-UP quantisation of the
  parsed value.

LAWS
  HEADER: exactly {model, cost_usd_per_1k, accuracy_pct}. An extra or missing
    column is a main failure (rc 1). Header-only CSV is VALID: an empty card
    with an explicit sentence, rc 0.
  ROW: model non-blank and unique; cost_usd_per_1k and accuracy_pct match
    [0-9]+(\.[0-9]+)? (ASCII digits only — re's \\d would accept Arabic-Indic
    digits that Decimal then rejects) with cost >= 0 and accuracy in [0,100].
    A zero cost is LEGAL (a free tier is a real option). Every violation is
    FATAL (rc 1) and ALL violations are reported together with their 1-based
    DATA row number, never just the first.
  MONEY IS DECIMAL: parsed with decimal.Decimal, never float. Displayed via
    quantize(0.01, ROUND_HALF_UP); the payload carries both the exact string
    and the rounded one.
  FRONTIER FIRST, FLOOR SECOND (load-bearing): the frontier is computed over
    ALL models, THEN the floor is applied to classify. Filtering to qualifying
    models first would redraw the frontier LINE itself, so the plot would show
    a frontier that is not the real one — the reader would see a different
    cost-of-accuracy curve than the census supports. (Note the classification
    cannot be distorted: if A dominates B then acc_A >= acc_B, so a dominator
    of an eligible model is always itself eligible — no promotion of a
    below-floor model onto the frontier is possible. The ordering protects the
    LINE, not the classes.) The plot therefore always shows the true frontier.
  PARETO: A dominates B iff cost_A <= cost_B and acc_A >= acc_B with one
    strict. Identical (cost, accuracy) duplicates both sit ON the frontier.
  CLASSES: below_floor (accuracy < floor) is decided BEFORE dominance, so a
    frontier point can still be disqualified; eligible models are then
    frontier or dominated. on_frontier stays in the payload for every model
    regardless of floor — the two axes of the classification are independent
    and the envelope never conflates them.
  PICK: the cheapest eligible model; ties broken by HIGHER accuracy, then by
    INPUT order (deterministic, never by dict order). No eligible model ->
    pick null and the card says so in words. A below-floor model is NEVER
    picked, however cheap.
  SAVINGS: dearest eligible cost minus pick cost, exact Decimal; null when
    fewer than two models qualify, never 0.
  MARGINAL: frontier_segments = consecutive frontier points by ascending
    cost, each {from, to, d_cost, d_accuracy_pct, cost_per_accuracy_point};
    None when the segment gains no accuracy.
  GEOMETRY: 760x460 plot, margins L74 R26 T30 B58; both spans padded 5% per
    side, a degenerate span gets +-0.5 then 5% of the new span; five ticks per
    axis; x = cost, y = accuracy (inverted). The floor is a dashed line with a
    DIRECT text label, never a colour-only cue.
  SHAPE ENCODES CLASS (WCAG 1.4.1): frontier = filled circle, dominated =
    filled square, below_floor = hollow diamond; the pick additionally gets a
    ring and a direct text label. Colour alone never carries the class.
  ZERO EXTERNAL REFERENCES: no <script>, no <link>, no src=, no @import, no
    url(, no xmlns, and no occurrence of "http" anywhere in the bytes.
  DETERMINISM: no clock, no hostname, no RNG -> byte-identical re-renders.
  ENVELOPE: schema l3-portfolio/model-cost-quality-frontier-card/v1.
  CLI rc: 0 rendered / 1 main failure (unreadable file, bad header, bad row,
    bad --min-accuracy, write failure) / 2 argparse.

Usage:
  model_cost_quality_frontier_card_html.py models.csv --min-accuracy 85
  model_cost_quality_frontier_card_html.py models.csv --json --out card.html
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "model-cost-quality-frontier-card"
SCHEMA = "l3-portfolio/model-cost-quality-frontier-card/v1"
DEFAULT_TITLE = "Model cost vs eval accuracy"
DEFAULT_MIN_ACCURACY = Decimal("80")

#: ASCII digits only. re's \d matches Arabic-Indic digits, which Decimal
#: then rejects — the same trap str.isdigit set in waves 126 and 127.
_NUM = re.compile(r"[0-9]+(\.[0-9]+)?")

BG = "#0f1319"
PANEL = "#161c26"
GRID = "#2a3340"
TEXT = "#e9edf4"
MUTED = "#9aa8bd"
ACCENT = "#58a6ff"
GOOD = "#3fb950"
WARN = "#e3b341"
BELOW = "#8b949e"

W, H = 760, 460
ML, MR, MT, MB = 74, 26, 30, 58
PX0, PX1 = ML, W - MR
PY0, PY1 = MT, H - MB

CLASSES = ("frontier", "dominated", "below_floor")


class InputError(ValueError):
    """Main-failure condition (rc 1)."""


def money(value: Decimal) -> str:
    return f"${value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}"


def pct(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}%"


def parse_csv(text: str) -> list[dict]:
    """Return rows in input order. Raises InputError listing every violation."""
    rows = list(csv.reader(io.StringIO(text, newline="")))
    header = None
    start = 0
    for idx, row in enumerate(rows):
        if any(c.strip() for c in row):
            header = [c.strip().lower() for c in row]
            start = idx + 1
            break
    if header is None:
        raise InputError("empty input: no header row")
    want = {"model", "cost_usd_per_1k", "accuracy_pct"}
    got = set(header)
    if got != want:
        parts = []
        if want - got:
            parts.append("missing column(s) " + ", ".join(sorted(want - got)))
        if got - want:
            parts.append("unexpected column(s) "
                         + ", ".join(sorted(got - want)))
        raise InputError("bad header: " + "; ".join(parts))
    ci = {c: header.index(c) for c in want}

    out: list[dict] = []
    seen: set[str] = set()
    bad: list[str] = []
    for n, row in enumerate(rows[start:], 1):
        if not any(c.strip() for c in row):
            continue
        if len(row) != len(header):
            bad.append(f"row {n}: expected {len(header)} fields, "
                       f"got {len(row)}")
            continue
        model = row[ci["model"]].strip()
        raw_cost = row[ci["cost_usd_per_1k"]].strip()
        raw_acc = row[ci["accuracy_pct"]].strip()
        problems = []
        if not model:
            problems.append("blank model")
        elif model in seen:
            problems.append(f"duplicate model {model!r}")
        for label, raw in (("cost_usd_per_1k", raw_cost),
                           ("accuracy_pct", raw_acc)):
            if not _NUM.fullmatch(raw):
                problems.append(f"{label} {raw or '(blank)'} is not a "
                                f"plain non-negative decimal")
        if problems:
            bad.append(f"row {n}: " + ", ".join(problems))
            continue
        try:
            cost = Decimal(raw_cost)
            acc = Decimal(raw_acc)
        except InvalidOperation:
            bad.append(f"row {n}: undecodable number")
            continue
        if acc > 100:
            bad.append(f"row {n}: accuracy_pct {raw_acc} exceeds 100")
            continue
        seen.add(model)
        out.append({"model": model, "cost": cost, "accuracy": acc})
    if bad:
        raise InputError("CSV law violations: " + "; ".join(bad))
    return out


def dominates(a: dict, b: dict) -> bool:
    """A dominates B: no worse on both, strictly better on at least one."""
    return (a["cost"] <= b["cost"] and a["accuracy"] >= b["accuracy"]
            and (a["cost"] < b["cost"] or a["accuracy"] > b["accuracy"]))


def analyse(rows: list[dict], floor: Decimal) -> dict:
    # 1. Frontier over ALL models — before any floor is applied.
    for r in rows:
        r["on_frontier"] = not any(
            dominates(o, r) for o in rows if o is not r)
    # 2. Floor second; the class never rewrites on_frontier.
    for r in rows:
        r["eligible"] = r["accuracy"] >= floor
        if not r["eligible"]:
            r["class"] = "below_floor"
        else:
            r["class"] = "frontier" if r["on_frontier"] else "dominated"

    eligible = [r for r in rows if r["eligible"]]
    pick = None
    savings = None
    dearest = None
    if eligible:
        pick = min(enumerate(eligible), key=lambda t: (
            t[1]["cost"], -t[1]["accuracy"], t[0]))[1]
        dearest = max(eligible, key=lambda r: (r["cost"], r["accuracy"]))
        if len(eligible) >= 2:
            savings = dearest["cost"] - pick["cost"]

    front = sorted((r for r in rows if r["on_frontier"]),
                   key=lambda r: (r["cost"], r["accuracy"]))
    segments = []
    for a, b in zip(front, front[1:]):
        d_cost = b["cost"] - a["cost"]
        d_acc = b["accuracy"] - a["accuracy"]
        per = None
        if d_acc > 0:
            per = (d_cost / d_acc).quantize(Decimal("0.0001"),
                                             rounding=ROUND_HALF_UP)
        segments.append({
            "from": a["model"], "to": b["model"],
            "d_cost": str(d_cost.quantize(Decimal("0.0001"))),
            "d_accuracy_pct": str(d_acc.quantize(Decimal("0.1"))),
            "cost_per_accuracy_point": None if per is None else str(per),
        })

    def pub(r: dict) -> dict:
        return {
            "model": r["model"],
            "cost_usd_per_1k": str(r["cost"]),
            "cost_display": money(r["cost"]),
            "accuracy_pct": str(r["accuracy"]),
            "accuracy_display": pct(r["accuracy"]),
            "on_frontier": r["on_frontier"],
            "eligible": r["eligible"],
            "class": r["class"],
            "is_pick": pick is not None and r is pick,
        }

    return {
        "schema": SCHEMA,
        "min_accuracy_pct": str(floor),
        "n_models": len(rows),
        "n_frontier": sum(1 for r in rows if r["on_frontier"]),
        "n_eligible": len(eligible),
        "n_below_floor": sum(1 for r in rows if not r["eligible"]),
        "pick": None if pick is None else pub(pick),
        "dearest_eligible": None if dearest is None else pub(dearest),
        "savings_usd_per_1k": (None if savings is None
                               else str(savings.quantize(
                                   Decimal("0.01"), rounding=ROUND_HALF_UP))),
        "savings_display": None if savings is None else money(savings),
        "class_counts": {c: sum(1 for r in rows if r["class"] == c)
                         for c in CLASSES},
        "frontier_segments": segments,
        "models": [pub(r) for r in rows],
    }


def _nice_span(vals: list[Decimal],
               floor_at_zero: bool = False) -> tuple[Decimal, Decimal]:
    lo, hi = min(vals), max(vals)
    if hi == lo:
        lo, hi = lo - Decimal("0.5"), hi + Decimal("0.5")
    pad = (hi - lo) * Decimal("0.05")
    lo -= pad
    # A cost axis must never show a negative dollar tick: padding below a
    # min cost of 0 produced "$-0.28", which is not a price that exists.
    if floor_at_zero and lo < 0:
        lo = Decimal(0)
    return lo, hi + pad


def _ticks(lo: Decimal, hi: Decimal, n: int = 5) -> list[Decimal]:
    step = (hi - lo) / (n - 1)
    return [lo + step * i for i in range(n)]


def render_html(env: dict, rows: list[dict], title: str) -> str:
    e = html_esc
    if not rows:
        return _doc(title, env, '<p class="empty">No models in the census.</p>',
                    "", "")
    xlo, xhi = _nice_span([r["cost"] for r in rows], floor_at_zero=True)
    ylo, yhi = _nice_span([r["accuracy"] for r in rows])
    floor = Decimal(env["min_accuracy_pct"])

    def sx(v: Decimal) -> Decimal:
        return PX0 + (v - xlo) / (xhi - xlo) * (PX1 - PX0)

    def sy(v: Decimal) -> Decimal:
        return PY1 - (v - ylo) / (yhi - ylo) * (PY1 - PY0)

    def f(v, places: int = 2) -> str:
        """Coordinate -> fixed-point string. Accepts int/float/Decimal because
        the pixel constants (PX0, H-14 ...) are plain ints."""
        d = v if isinstance(v, Decimal) else Decimal(str(v))
        return f"{d.quantize(Decimal(10) ** -places, rounding=ROUND_HALF_UP):f}"

    parts = [f'<svg class="cq-svg" viewBox="0 0 {W} {H}" role="img" '
             f'aria-label="{e(title)}: {env["n_models"]} models, '
             f'{env["n_frontier"]} on the Pareto frontier, '
             f'{env["n_eligible"]} at or above the '
             f'{e(pct(floor))} accuracy floor">']
    parts.append(f"<title>{e(title)}</title>")
    parts.append(f'<rect x="0" y="0" width="{W}" height="{H}" '
                 f'fill="{PANEL}" rx="8"/>')
    # Grid + ticks
    for t in _ticks(xlo, xhi):
        x = f(sx(t), 1)
        parts.append(f'<line class="cq-grid" x1="{x}" y1="{PY0}" x2="{x}" '
                     f'y2="{PY1}"/>')
        parts.append(f'<text class="cq-tick" x="{x}" y="{PY1 + 18}" '
                     f'text-anchor="middle">{e(money(t))}</text>')
    for t in _ticks(ylo, yhi):
        y = f(sy(t), 1)
        parts.append(f'<line class="cq-grid" x1="{PX0}" y1="{y}" '
                     f'x2="{PX1}" y2="{y}"/>')
        parts.append(f'<text class="cq-tick" x="{PX0 - 8}" '
                     f'y="{f(Decimal(y) + 4, 1)}" '
                     f'text-anchor="end">{e(pct(t))}</text>')
    parts.append(f'<line class="cq-axis" x1="{PX0}" y1="{PY1}" '
                 f'x2="{PX1}" y2="{PY1}"/>')
    parts.append(f'<line class="cq-axis" x1="{PX0}" y1="{PY0}" '
                 f'x2="{PX0}" y2="{PY1}"/>')
    parts.append(f'<text class="cq-axlab" x="{f((PX0 + PX1) / 2, 1)}" '
                 f'y="{H - 14}" text-anchor="middle">'
                 f'cost (USD per 1k tasks)</text>')
    parts.append(f'<text class="cq-axlab" transform="translate(18,'
                 f'{f((PY0 + PY1) / 2, 1)}) rotate(-90)" '
                 f'text-anchor="middle">eval accuracy</text>')

    # Floor line, drawn under the points, with a DIRECT label.
    if ylo <= floor <= yhi:
        fy = f(sy(floor), 1)
        parts.append(f'<line class="cq-floor" x1="{PX0}" y1="{fy}" '
                     f'x2="{PX1}" y2="{fy}"/>')
        parts.append(f'<text class="cq-floorlab" x="{PX1 - 4}" '
                     f'y="{f(Decimal(fy) - 6, 1)}" text-anchor="end">'
                     f'accuracy floor {e(pct(floor))}</text>')

    # Frontier polyline through ON-FRONTIER points only (floor-independent).
    front = sorted((r for r in rows if r["on_frontier"]),
                   key=lambda r: (r["cost"], r["accuracy"]))
    if len(front) >= 2:
        pts = " ".join(f"{f(sx(r['cost']), 1)},{f(sy(r['accuracy']), 1)}"
                       for r in front)
        parts.append(f'<polyline class="cq-line" points="{pts}"/>')

    # Points: muted classes first so accent/ring render on top.
    order = {"below_floor": 0, "dominated": 1, "frontier": 2}
    pick = env["pick"]
    for r in sorted(rows, key=lambda r: order[r["class"]]):
        x, y = f(sx(r["cost"]), 1), f(sy(r["accuracy"]), 1)
        cls = r["class"]
        tip = (f'{r["model"]}: {money(r["cost"])}/1k, '
               f'{pct(r["accuracy"])} accuracy — {cls.replace("_", " ")}'
               + (" (pick)" if pick and pick["model"] == r["model"] else ""))
        if cls == "frontier":
            shape = f'<circle class="cq-pt-front" cx="{x}" cy="{y}" r="6"/>'
        elif cls == "dominated":
            shape = (f'<rect class="cq-pt-dom" x="{f(Decimal(x) - 5, 1)}" '
                     f'y="{f(Decimal(y) - 5, 1)}" width="10" height="10"/>')
        else:
            shape = (f'<polygon class="cq-pt-below" points="'
                     f'{x},{f(Decimal(y) - 7, 1)} {f(Decimal(x) + 7, 1)},{y} '
                     f'{x},{f(Decimal(y) + 7, 1)} {f(Decimal(x) - 7, 1)},{y}"/>')
        parts.append(f"<g>{shape}<title>{e(tip)}</title></g>")
        if pick and pick["model"] == r["model"]:
            parts.append(f'<circle class="cq-pickring" cx="{x}" cy="{y}" '
                         f'r="11"/>')
            parts.append(f'<text class="cq-picklab" x="{f(Decimal(x) + 14, 1)}" '
                         f'y="{f(Decimal(y) - 10, 1)}">'
                         f'pick: {e(r["model"])}</text>')
    parts.append("</svg>")
    svg = "\n".join(parts)

    # Table twin — the same data, readable without the plot.
    trows = []
    for r in sorted(rows, key=lambda r: (r["cost"], -r["accuracy"])):
        trows.append(
            f"<tr><td>{e(r['model'])}</td><td>{e(money(r['cost']))}</td>"
            f"<td>{e(pct(r['accuracy']))}</td>"
            f"<td>{'yes' if r['on_frontier'] else 'no'}</td>"
            f"<td>{'yes' if r['eligible'] else 'no'}</td>"
            f"<td>{e(r['class'].replace('_', ' '))}</td></tr>")
    table = ('<table class="cq-table"><caption>Every model, cheapest '
             'first</caption><thead><tr><th>Model</th><th>Cost / 1k</th>'
             '<th>Accuracy</th><th>On frontier</th><th>Meets floor</th>'
             '<th>Class</th></tr></thead><tbody>'
             + "".join(trows) + "</tbody></table>")

    legend = (
        '<p class="cq-legend"><span class="k-front">●</span> frontier '
        '<span class="k-dom">■</span> dominated '
        '<span class="k-below">◇</span> below floor '
        '<span class="k-ring">◯</span> pick</p>')
    return _doc(title, env, svg, table, legend)


def html_esc(text: object) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _doc(title: str, env: dict, svg: str, table: str, legend: str) -> str:
    e = html_esc
    pick = env["pick"]
    if pick is None:
        verdict = (f'<p class="cq-none">No model reaches '
                   f'{e(pct(Decimal(env["min_accuracy_pct"])))} accuracy, so '
                   f'there is nothing to pick. Lower the floor or add '
                   f'models.</p>')
    else:
        sav = env["savings_display"]
        extra = ("" if sav is None else
                 f' Going to the dearest qualifying model '
                 f'({e(env["dearest_eligible"]["model"])}) costs '
                 f'{e(sav)} more per 1k tasks.')
        verdict = (f'<p class="cq-pick"><strong>Cheapest model at or above '
                   f'{e(pct(Decimal(env["min_accuracy_pct"])))}: '
                   f'{e(pick["model"])}</strong> — '
                   f'{e(pick["cost_display"])} per 1k tasks at '
                   f'{e(pick["accuracy_display"])} accuracy.{e(extra)}</p>')
    cc = env["class_counts"]
    summary = (f'<p class="cq-sum">{env["n_models"]} models · '
               f'{env["n_frontier"]} on the Pareto frontier · '
               f'{env["n_eligible"]} meet the floor · '
               f'{env["n_below_floor"]} below it '
               f'(frontier {cc["frontier"]}, dominated {cc["dominated"]}, '
               f'below floor {cc["below_floor"]})</p>')
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<style>
body{{margin:0;padding:24px;background:{BG};color:{TEXT};
font:15px/1.55 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
.cq-card{{max-width:820px;margin:0 auto;background:{PANEL};border:1px solid {GRID};
border-radius:12px;padding:20px 22px}}
h1{{font-size:19px;margin:0 0 4px}}
.cq-sum,.cq-legend{{color:{MUTED};margin:6px 0}}
.cq-svg{{width:100%;height:auto;display:block;margin:10px 0}}
.cq-grid{{stroke:{GRID};stroke-width:1}}
.cq-axis{{stroke:{MUTED};stroke-width:1}}
.cq-tick{{fill:{MUTED};font-size:11px}}
.cq-axlab{{fill:{TEXT};font-size:12px}}
.cq-floor{{stroke:{WARN};stroke-width:2;stroke-dasharray:6 4}}
.cq-floorlab{{fill:{WARN};font-size:11px}}
.cq-line{{fill:none;stroke:{ACCENT};stroke-width:2;stroke-linejoin:round}}
.cq-pt-front{{fill:{ACCENT}}}
.cq-pt-dom{{fill:{MUTED}}}
.cq-pt-below{{fill:none;stroke:{BELOW};stroke-width:2}}
.cq-pickring{{fill:none;stroke:{GOOD};stroke-width:2}}
.cq-picklab{{fill:{GOOD};font-size:11px}}
.cq-table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}}
.cq-table th,.cq-table td{{border-bottom:1px solid {GRID};padding:6px 8px;
text-align:left}}
.cq-table caption{{text-align:left;color:{MUTED};padding-bottom:6px}}
.cq-pick{{color:{GOOD}}}
.cq-none{{color:{WARN}}}
.empty{{color:{MUTED}}}
.k-front{{color:{ACCENT}}}.k-dom{{color:{MUTED}}}
.k-below{{color:{BELOW}}}.k-ring{{color:{GOOD}}}
</style></head><body>
<main class="cq-card">
<h1>{e(title)}</h1>
{summary}
{verdict}
{svg}
{legend}
{table}
<p class="cq-sum">Generated by tools/model_cost_quality_frontier_card_html.py</p>
</main></body></html>
"""


def build(text: str, title: str, floor: Decimal) -> tuple[str, dict]:
    if not (Decimal(0) <= floor <= Decimal(100)):
        raise InputError("--min-accuracy must be within [0, 100]")
    rows = parse_csv(text)
    env = analyse(rows, floor)
    env["title"] = title
    return render_html(env, rows, title), env


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", type=Path, help="model CSV")
    ap.add_argument("--out", type=Path, default=RUN_DIR / "frontier_card.html")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--min-accuracy", default=str(DEFAULT_MIN_ACCURACY),
                    help="accuracy floor in percent (default 80)")
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON to stdout")
    args = ap.parse_args(argv)
    try:
        text = args.input.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        floor = Decimal(args.min_accuracy)
    except InvalidOperation:
        print(f"error: --min-accuracy {args.min_accuracy} is not a number",
              file=sys.stderr)
        return 1
    try:
        doc, env = build(text, args.title, floor)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(doc, encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(env, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
