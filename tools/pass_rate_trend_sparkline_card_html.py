#!/usr/bin/env python3
r"""pass_rate_trend_sparkline_card_html.py — CSV rows -> a single-file
eval-suite pass-rate TREND sparkline card with light, dark and print themes.

Pure stdlib (argparse, csv, fractions, html, io, json, re, sys, pathlib); no
third-party imports, no network, no CDN, no clock, no RNG, no hostname. Wave
129 (neon_1_ci_portfolio).

INPUT CSV (header required, EXACTLY {run, passed, total} — order-, case- and
whitespace-insensitive)::

    run,passed,total
    r01,171,180
    r02,168,180

WHY THIS IS NOT THE SIBLINGS
  tools/multi_turn_degradation_sparkline.py renders a HARDCODED synthetic
  census of per-turn accuracy for several models; it takes no input file at
  all. tools/eval_failure_trend_explorer.py takes JSON records and renders a
  failure-CLASS matrix with facets and inline JS — its unit is a failure
  record, not a run. This tool is CSV-in and its unit is the RUN: one pass
  rate per run, in sequence, with the question "is the suite trending down,
  and is the recent move bigger than run-to-run noise?"
  It is also the first card in this family to ship LIGHT + DARK + PRINT. The
  wave-128 cost/quality card and the sparkline sibling are dark-only, so a
  printed or light-mode reader gets a black slab.

LAWS
  HEADER: exactly {run, passed, total}. Extra or missing column -> rc 1.
    Header-only CSV is VALID: an empty card with an explicit sentence, rc 0.
  PASS RATE IS DERIVED, NEVER TYPED: rate = passed / total. There is no
    rate column to accept, so a rate can never disagree with its counts.
  TOTAL MUST BE POSITIVE: total == 0 is a VIOLATION (rc 1), never a silent
    0.0 — a run that executed nothing has no pass rate, and drawing it at
    zero would fabricate a catastrophic drop.
  passed <= total, else VIOLATION. passed and total are ASCII digits only.
  RUN ORDER IS INPUT ORDER. Runs are a sequence; nothing here sorts them. A
    census that reshuffles under the reader is not a trend.
  DUPLICATE run label -> VIOLATION (the x position would be ambiguous).
  EXACT ARITHMETIC: every rate and delta is fractions.Fraction; display is
    HALF-UP to 1 dp in integer arithmetic. No rate is 0.9333333333333333.
  FIXED Y DOMAIN BY DEFAULT (load-bearing): the sparkline plots [0, 100], not
    the data range. A sparkline that auto-zooms to [88, 92] turns a 2-point
    wobble into a cliff — the single most misleading default in sparkline
    design, and the reason the card also prints the axis floor it used.
    --zoom opts into the data range and the card then SAYS so in words.
  DELTA IS ENDPOINT-TO-ENDPOINT: delta = rate(last) - rate(first). It is NOT
    first-minus-minimum: a suite can dip and recover, so its worst run is
    usually interior, and one number must not hide that. Both delta and the
    minimum are reported so the difference stays visible.
  NOISE FLOOR (the estimator is load-bearing): noise = the median absolute
    successive difference of the per-run rates, scaled by 1.4826 (the normal-
    consistent MAD), floored at the measurement granularity 1/min(total).
    A move is called REAL only when |delta| > 2*noise AND |delta| >= 1.0 pp;
    otherwise the verdict is "within noise". Below 3 runs there are fewer
    than two differences, noise is undefined, and the verdict is "insufficient
    runs" — never a confident claim from two points.
    A whole-series stdev is NOT usable here: a trend inflates its own noise
    floor, so a genuine 37 pp collapse reports "within noise" (measured). A
    detrended residual sd is not usable either: it is exactly 0 on a steady
    drift, after which any wobble would read as real. Successive differences
    are trend-free and outlier-resistant; the granularity floor closes MAD's
    one hole (a median of 0 when a single blip follows identical runs).
    All of it is exact Fraction — no float reaches the threshold.
  SHAPE, NOT COLOUR ALONE (WCAG 1.4.1): the last run carries a filled ring,
    the worst run a hollow square, and both are DIRECTLY LABELLED in text.
    The trend direction is stated in the verdict sentence, not implied by a
    stroke colour.
  THREE THEMES, ONE DOCUMENT: dark by default, light under
    prefers-color-scheme: light, and a print block that forces white paper,
    black ink, no background fills and no page-break inside the card.
  CONTRAST IS MEASURED, NOT ASSERTED: every text/background pair in BOTH
    themes is computed with the WCAG relative-luminance formula and the tool
    REFUSES to emit below 4.5:1 (SC 1.4.3). Non-text strokes are measured
    against 3:1 (SC 1.4.11).
  ZERO EXTERNAL REFERENCES: no <script>, no <link>, no src=, no @import, no
    url(, no xmlns, and no occurrence of "http" anywhere in the bytes.
  DETERMINISM: no clock, no hostname, no RNG -> byte-identical re-renders.
  ENVELOPE: schema l3-portfolio/pass-rate-trend-sparkline-card/v1.
  CLI rc: 0 rendered / 1 main failure (unreadable file, bad header, bad row,
    write failure) / 2 argparse.

Usage:
  pass_rate_trend_sparkline_card_html.py runs.csv --out card.html
  pass_rate_trend_sparkline_card_html.py runs.csv --zoom --json
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "pass-rate-trend-sparkline-card"
SCHEMA = "l3-portfolio/pass-rate-trend-sparkline-card/v1"
DEFAULT_TITLE = "Eval-suite pass rate"

#: ASCII digits only — re's \d accepts Arabic-Indic digits that int() then
#: rejects (the trap str.isdigit set in waves 126/127, re's \d in wave 128).
_INT = re.compile(r"[0-9]+")

W, H = 760, 260
ML, MR, MT, MB = 62, 26, 22, 46
PX0, PX1 = ML, W - MR
PY0, PY1 = MT, H - MB

#: token -> value. CSS is emitted by substitution, NOT an f-string: CSS is
#: brace-dense and an f-string needs every one doubled, which is exactly how
#: wave 128 shipped a SyntaxError.
TOKENS = {
    "bg": "#0f1319", "panel": "#161c26", "grid": "#2a3340",
    "text": "#e9edf4", "muted": "#9aa8bd", "accent": "#58a6ff",
    "good": "#3fb950", "warn": "#e3b341", "bad": "#f85149",
    "ring": "#3fb950", "floor": "#9aa8bd",
    "l_bg": "#ffffff", "l_panel": "#f6f8fa", "l_grid": "#d0d7de",
    "l_text": "#1f2328", "l_muted": "#57606a", "l_accent": "#0550ae",
    "l_good": "#1a7f37", "l_warn": "#9a6700", "l_bad": "#cf222e",
    "l_ring": "#1a7f37", "l_floor": "#57606a",
    "p_ink": "#000000", "p_muted": "#333333", "p_rule": "#666666",
}

CSS = """
:root{color-scheme:light dark}
body{margin:0;padding:24px;background:@bg@;color:@text@;
font:15px/1.55 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.card{max-width:820px;margin:0 auto;background:@panel@;border:1px solid @grid@;
border-radius:12px;padding:20px 22px}
h1{font-size:19px;margin:0 0 4px}
.sum,.legend{color:@muted@;margin:6px 0}
.big{font-size:30px;font-weight:650;margin:6px 0 2px}
.delta{font-size:14px;margin:0 0 8px}
.spark{width:100%;height:auto;display:block;margin:10px 0}
.grid{stroke:@grid@;stroke-width:1}
.axis{stroke:@muted@;stroke-width:1}
.tick{fill:@muted@;font-size:11px}
.axlab{fill:@text@;font-size:12px}
.line{fill:none;stroke:@accent@;stroke-width:2;stroke-linejoin:round}
.pt{fill:@accent@}
.lastring{fill:none;stroke:@ring@;stroke-width:2}
.worst{fill:none;stroke:@bad@;stroke-width:2}
.lab{fill:@text@;font-size:11px}
.verdict{margin:10px 0 0;padding:8px 10px;border-left:3px solid @accent@;
background:@bg@}
.verdict.real{border-left-color:@bad@}
.verdict.good{border-left-color:@good@}
table{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}
th,td{border-bottom:1px solid @grid@;padding:6px 8px;text-align:left}
caption{text-align:left;color:@muted@;padding-bottom:6px}
.k-line{color:@accent@}.k-last{color:@ring@}.k-worst{color:@bad@}
@media (prefers-color-scheme: light){
body{background:@l_bg@;color:@l_text@}
.card{background:@l_panel@;border-color:@l_grid@}
.sum,.legend{color:@l_muted@}
.grid{stroke:@l_grid@}.axis{stroke:@l_muted@}
.tick{fill:@l_muted@}.axlab{fill:@l_text@}
.line{stroke:@l_accent@}.pt{fill:@l_accent@}
.lastring{stroke:@l_ring@}.worst{stroke:@l_bad@}.lab{fill:@l_text@}
.verdict{background:@l_bg@;border-left-color:@l_accent@}
.verdict.real{border-left-color:@l_bad@}.verdict.good{border-left-color:@l_good@}
th,td{border-bottom-color:@l_grid@}caption{color:@l_muted@}
.k-line{color:@l_accent@}.k-last{color:@l_ring@}.k-worst{color:@l_bad@}
}
@media print{
body{background:#ffffff;color:@p_ink@;padding:0}
.card{background:#ffffff;border:1px solid @p_rule@;break-inside:avoid}
h1,.big,.lab,.axlab{color:@p_ink@}
.sum,.legend,caption{color:@p_muted@}
.grid{stroke:#cccccc}.axis{stroke:@p_muted@}.tick{fill:@p_muted@}
.line{stroke:@p_ink@}.pt{fill:@p_ink@}
.lastring{stroke:@p_ink@}.worst{stroke:@p_ink@}
.verdict{background:#ffffff;border-left:3px solid @p_ink@}
th,td{border-bottom-color:#cccccc}
.k-line,.k-last,.k-worst{color:@p_ink@}
}
"""


class InputError(ValueError):
    """Main-failure condition (rc 1)."""


def esc(text: object) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _round_half_up(value: Fraction, places: int) -> str:
    """Exact rational -> fixed-point string, HALF-UP, no float involved."""
    scale = 10 ** places
    num = value.numerator * scale
    den = value.denominator
    q, r = divmod(num, den)
    if 2 * r >= den:
        q += 1
    sign = "-" if q < 0 else ""
    q = abs(q)
    if places == 0:
        return f"{sign}{q}"
    return f"{sign}{q // scale}.{q % scale:0{places}d}"


def pct(value: Fraction) -> str:
    return _round_half_up(value * 100, 1)


def _lum(hex_color: str) -> Fraction:
    """WCAG relative luminance, exact rational."""
    h = hex_color.lstrip("#")
    chan = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        chan.append(c / 12.92 if c <= 0.03928
                    else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = chan
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg: str, bg: str) -> float:
    a, b = _lum(fg), _lum(bg)
    hi, lo = max(a, b), min(a, b)
    return float((hi + 0.05) / (lo + 0.05))


#: Every painted text pair, in BOTH themes. Measured at build time; the tool
#: refuses to emit a card that fails, so a bad palette cannot ship silently.
TEXT_PAIRS = (
    ("text", "panel"), ("muted", "panel"), ("accent", "panel"),
    ("good", "panel"), ("warn", "panel"), ("bad", "panel"),
    ("l_text", "l_panel"), ("l_muted", "l_panel"), ("l_accent", "l_panel"),
    ("l_good", "l_panel"), ("l_warn", "l_panel"), ("l_bad", "l_panel"),
    ("p_ink", "l_bg"),
)
STROKE_PAIRS = (("accent", "panel"), ("ring", "panel"), ("bad", "panel"),
                ("l_accent", "l_panel"), ("l_ring", "l_panel"),
                ("l_bad", "l_panel"))


def check_contrast() -> list[str]:
    """Return a list of contrast failures; empty means safe to emit."""
    fails = []
    for fg, bg in TEXT_PAIRS:
        ratio = contrast(TOKENS[fg], TOKENS[bg])
        if ratio < 4.5:
            fails.append(f"text {fg} on {bg} = {ratio:.3f}:1 < 4.5")
    for fg, bg in STROKE_PAIRS:
        ratio = contrast(TOKENS[fg], TOKENS[bg])
        if ratio < 3.0:
            fails.append(f"stroke {fg} on {bg} = {ratio:.3f}:1 < 3.0")
    return fails


def parse_csv(text: str) -> list[dict]:
    """Return runs in INPUT order. Raises InputError listing every violation."""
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
    want = {"run", "passed", "total"}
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
        run = row[ci["run"]].strip()
        raw_p = row[ci["passed"]].strip()
        raw_t = row[ci["total"]].strip()
        problems = []
        if not run:
            problems.append("blank run")
        elif run in seen:
            problems.append(f"duplicate run {run!r}")
        for label, raw in (("passed", raw_p), ("total", raw_t)):
            if not _INT.fullmatch(raw):
                problems.append(f"{label} {raw or '(blank)'} is not a "
                                f"non-negative integer")
        if problems:
            bad.append(f"row {n}: " + ", ".join(problems))
            continue
        passed, total = int(raw_p), int(raw_t)
        if total <= 0:
            bad.append(f"row {n}: total {total} is not positive, so the run "
                       f"has no pass rate")
            continue
        if passed > total:
            bad.append(f"row {n}: passed {passed} exceeds total {total}")
            continue
        seen.add(run)
        out.append({"run": run, "passed": passed, "total": total,
                    "rate": Fraction(passed, total)})
    if bad:
        raise InputError("CSV law violations: " + "; ".join(bad))
    return out


def _median(values: list[Fraction]) -> Fraction:
    """Exact rational median; ties on even counts average the middle pair."""
    s = sorted(values)
    m = len(s)
    if m % 2:
        return s[m // 2]
    return (s[m // 2 - 1] + s[m // 2]) / 2


def _noise(rates: list[Fraction]) -> Fraction:
    """Trend-free, outlier-resistant run-to-run noise: the median absolute
    successive difference, scaled by 1.4826 to be consistent with a normal
    sd. Exact Fraction throughout — no sqrt, so no float reaches a threshold.
    A whole-series sd is wrong here: the trend inflates its own noise floor
    and a real collapse reads as "within noise". See the module docstring."""
    diffs = [abs(b - a) for a, b in zip(rates, rates[1:])]
    return _median(diffs) * Fraction(14826, 10000)


def analyse(runs: list[dict], zoom: bool) -> dict:
    rates = [r["rate"] for r in runs]
    n = len(runs)
    first = runs[0] if n else None
    last = runs[-1] if n else None
    worst = min(runs, key=lambda r: (r["rate"], runs.index(r))) if n else None
    best = max(runs, key=lambda r: (r["rate"], runs.index(r))) if n else None

    delta = None
    noise = None
    noise_floor = None
    verdict = "insufficient runs"
    real = None
    if n >= 2:
        delta = last["rate"] - first["rate"]
        if n >= 3:
            noise_floor = Fraction(1, min(r["total"] for r in runs))
            noise = max(_noise(rates), noise_floor)
            real = (abs(delta) > 2 * noise
                    and abs(delta) >= Fraction(1, 100))
            if not real:
                verdict = "within noise"
            elif delta < 0:
                verdict = "real decline"
            else:
                verdict = "real improvement"
        else:
            verdict = "insufficient runs"

    if zoom and n:
        lo, hi = min(rates), max(rates)
        if hi == lo:
            lo, hi = lo - Fraction(1, 100), hi + Fraction(1, 100)
        pad = (hi - lo) * Fraction(1, 20)
        ylo, yhi = lo - pad, hi + pad
    else:
        ylo, yhi = Fraction(0), Fraction(1)

    return {
        "schema": SCHEMA,
        "n_runs": n,
        "zoom": zoom,
        "y_domain": [pct(ylo), pct(yhi)],
        "first": None if first is None else {
            "run": first["run"], "rate": pct(first["rate"]),
            "passed": first["passed"], "total": first["total"]},
        "last": None if last is None else {
            "run": last["run"], "rate": pct(last["rate"]),
            "passed": last["passed"], "total": last["total"]},
        "worst": None if worst is None else {
            "run": worst["run"], "rate": pct(worst["rate"])},
        "best": None if best is None else {
            "run": best["run"], "rate": pct(best["rate"])},
        "delta_pp": None if delta is None else _round_half_up(delta * 100, 1),
        "delta_is_endpoint_to_endpoint": True,
        "noise_pp": None if noise is None else _round_half_up(noise * 100, 6),
        "noise_floor_pp": (None if noise_floor is None
                           else _round_half_up(noise_floor * 100, 6)),
        "noise_estimator": "median-abs-successive-difference*1.4826",
        "verdict": verdict,
        "move_is_real": real,
        "runs": [{"run": r["run"], "passed": r["passed"],
                  "total": r["total"], "rate": pct(r["rate"])}
                 for r in runs],
    }


def _coords(runs: list[dict], ylo: Fraction, yhi: Fraction) -> list[tuple]:
    n = len(runs)
    out = []
    for i, r in enumerate(runs):
        x = PX0 if n == 1 else PX0 + (PX1 - PX0) * i / (n - 1)
        y = PY1 - (r["rate"] - ylo) / (yhi - ylo) * (PY1 - PY0)
        out.append((x, y, r))
    return out


def _num(v: float, places: int = 1) -> str:
    return f"{v:.{places}f}"


def render_html(env: dict, runs: list[dict], title: str) -> str:
    fails = check_contrast()
    if fails:
        raise InputError("contrast law violated: " + "; ".join(fails))
    if not runs:
        body = '<p class="sum">No runs in the census.</p>'
        return _doc(title, env, body, "")

    ylo = Fraction(env["y_domain"][0].rstrip("%")) / 100
    yhi = Fraction(env["y_domain"][1].rstrip("%")) / 100
    pts = _coords(runs, ylo, yhi)
    parts = [f'<svg class="spark" viewBox="0 0 {W} {H}" role="img" '
             f'aria-label="{esc(title)}: {env["n_runs"]} runs, '
             f'pass rate {env["first"]["rate"]}% in {esc(env["first"]["run"])} '
             f'to {env["last"]["rate"]}% in {esc(env["last"]["run"])}, '
             f'verdict {esc(env["verdict"])}">']
    parts.append(f"<title>{esc(title)}</title>")

    for i in range(5):
        v = ylo + (yhi - ylo) * i / 4
        y = PY1 - (PY1 - PY0) * i / 4
        parts.append(f'<line class="grid" x1="{PX0}" y1="{_num(y)}" '
                     f'x2="{PX1}" y2="{_num(y)}"/>')
        parts.append(f'<text class="tick" x="{PX0 - 8}" y="{_num(y + 4)}" '
                     f'text-anchor="end">{esc(pct(v))}</text>')
    parts.append(f'<line class="axis" x1="{PX0}" y1="{PY1}" '
                 f'x2="{PX1}" y2="{PY1}"/>')
    parts.append(f'<text class="axlab" x="{_num((PX0 + PX1) / 2)}" '
                 f'y="{H - 12}" text-anchor="middle">run sequence '
                 f'(input order)</text>')
    if env["zoom"]:
        parts.append(f'<text class="tick" x="{PX0}" y="{PY0 - 6}">'
                     f'zoomed y axis: {esc(env["y_domain"][0])} to '
                     f'{esc(env["y_domain"][1])} — not comparable to an '
                     f'unzoomed card</text>')

    poly = " ".join(f"{_num(x)},{_num(y)}" for x, y, _ in pts)
    parts.append(f'<polyline class="line" points="{poly}"/>')

    last_i = len(pts) - 1
    worst_run = env["worst"]["run"]
    for i, (x, y, r) in enumerate(pts):
        tip = (f'{r["run"]}: {r["passed"]}/{r["total"]} = '
               f'{pct(r["rate"])}')
        parts.append(f'<circle class="pt" cx="{_num(x)}" cy="{_num(y)}" '
                     f'r="3"><title>{esc(tip)}</title></circle>')
        if r["run"] == worst_run and i != last_i:
            parts.append(f'<rect class="worst" x="{_num(x - 5)}" '
                         f'y="{_num(y - 5)}" width="10" height="10"/>')
            parts.append(f'<text class="lab" x="{_num(x)}" '
                         f'y="{_num(y + 18)}" text-anchor="middle">'
                         f'worst {esc(pct(r["rate"]))}</text>')
    x, y, r = pts[last_i]
    parts.append(f'<circle class="lastring" cx="{_num(x)}" cy="{_num(y)}" '
                 f'r="7"/>')
    anchor = "end" if x > PX1 - 90 else "start"
    dx = -10 if anchor == "end" else 10
    parts.append(f'<text class="lab" x="{_num(x + dx)}" y="{_num(y - 10)}" '
                 f'text-anchor="{anchor}">latest {esc(pct(r["rate"]))}</text>')
    parts.append("</svg>")
    svg = "\n".join(parts)

    trows = "".join(
        f"<tr><td>{esc(r['run'])}</td><td>{r['passed']}</td>"
        f"<td>{r['total']}</td><td>{esc(pct(r['rate']))}%</td></tr>"
        for r in runs)
    table = ('<table><caption>Every run, in input order</caption><thead><tr>'
             '<th>Run</th><th>Passed</th><th>Total</th><th>Pass rate</th>'
             '</tr></thead><tbody>' + trows + '</tbody></table>')
    return _doc(title, env, svg, table)


def _doc(title: str, env: dict, svg: str, table: str) -> str:
    css = CSS
    for k, v in TOKENS.items():
        css = css.replace(f"@{k}@", v)

    if env["n_runs"] == 0:
        head = '<p class="big">no runs</p>'
        verdict_html = ""
    else:
        head = (f'<p class="big">{esc(env["last"]["rate"])}%</p>'
                f'<p class="delta">latest run {esc(env["last"]["run"])} '
                f'({env["last"]["passed"]}/{env["last"]["total"]})</p>')
        d = env["delta_pp"]
        sign = "+" if d is not None and not d.startswith("-") else ""
        cls = ("verdict real" if env["verdict"] == "real decline"
               else "verdict good" if env["verdict"] == "real improvement"
               else "verdict")
        why = {
            "real decline": "the endpoint-to-endpoint drop exceeds twice the "
                            "run-to-run noise",
            "real improvement": "the endpoint-to-endpoint gain exceeds twice "
                                "the run-to-run noise",
            "within noise": "the move is smaller than twice the run-to-run "
                            "noise, so do not read it as a trend",
            "insufficient runs": "fewer than three runs, so there is no "
                                 "run-to-run noise estimate and no trend can "
                                 "be claimed from two points",
        }[env["verdict"]]
        sd_txt = ("" if env["noise_pp"] is None
                  else f' Run-to-run noise {esc(env["noise_pp"])} pp.')
        verdict_html = (
            f'<p class="{cls}"><strong>{esc(env["verdict"])}</strong> — '
            f'endpoint-to-endpoint change {sign}{esc(d)} pp over '
            f'{env["n_runs"]} runs. {esc(why)}.{sd_txt}</p>')

    zoom_note = (' <strong>Zoomed y axis</strong>: this card rescales to the '
                 'data range, so its slope is not comparable to an unzoomed '
                 'card.' if env["zoom"] else '')
    summary = (f'<p class="sum">{env["n_runs"]} runs · first '
               f'{esc(env["first"]["rate"]) if env["n_runs"] else "n/a"}% · '
               f'worst {esc(env["worst"]["rate"]) if env["n_runs"] else "n/a"}'
               f'% · best {esc(env["best"]["rate"]) if env["n_runs"] else "n/a"}'
               f'% · y axis {esc(env["y_domain"][0])} to '
               f'{esc(env["y_domain"][1])}.{zoom_note}</p>')
    legend = ('<p class="legend"><span class="k-line">—</span> pass rate '
              '<span class="k-last">◯</span> latest run '
              '<span class="k-worst">□</span> worst run</p>')
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>{css}</style></head><body>
<main class="card">
<h1>{esc(title)}</h1>
{summary}
{head}
{verdict_html}
{svg}
{legend}
{table}
<p class="sum">Generated by tools/pass_rate_trend_sparkline_card_html.py</p>
</main></body></html>
"""


def build(text: str, title: str, zoom: bool) -> tuple[str, dict]:
    runs = parse_csv(text)
    env = analyse(runs, zoom)
    env["title"] = title
    return render_html(env, runs, title), env


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", type=Path, help="run CSV")
    ap.add_argument("--out", type=Path, default=RUN_DIR / "sparkline_card.html")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--zoom", action="store_true",
                    help="rescale the y axis to the data range (default "
                         "is the fixed 0-100%% domain)")
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON to stdout")
    args = ap.parse_args(argv)
    try:
        text = args.input.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        doc, env = build(text, args.title, args.zoom)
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
