#!/usr/bin/env python3
"""benchmark_delta_waterfall_html.py — task-by-task delta waterfall CLI.

Wave 118 deliverable (mm4_ci_portfolio): pure-Python stdlib (csv/json/argparse/
math/sys/hashlib/pathlib), zero deps, zero external CDN. Reads a task-by-task
BASELINE vs CANDIDATE score CSV and writes ONE dark-theme, printable HTML page
whose inline SVG is a CUMULATIVE WATERFALL of the per-task score deltas, plus a
timestamp-free `results.json` envelope.

WHY THIS TOOL EXISTS NEXT TO ITS THREE NEIGHBOURS
  `benchmark_delta_badge_svg.py` emits one badge per metric: it answers "did
  each metric move?" and nothing about ORDER or OFFSET.
  `regression_diff_matrix_html.py` (wave 193) emits a pass/fail matrix: it
  answers "which task broke?" but treats scores as informational only.
  `trace_latency_waterfall_svg.py` (wave 186) is a GANTT waterfall — bars at
  real start offsets, not deltas.
  This one answers the question a benchmark review actually asks: **where did
  the net movement come from, task by task, and does the net hide a
  regression?** A waterfall of CUMULATIVE sums shows an offsetting regression
  as a real dip in the running total instead of letting a positive net sum
  bury it. So the net identity, the per-task direction word, the worst and best
  task, and an offsetting-mask flag all ship on every page.

Input CSV (header row REQUIRED):

    task,baseline,candidate,lower_is_better
    retrieval_f1,0.71,0.84,no
    citation_recall,0.62,0.58,yes
    refusal_rate,0.04,0.03,yes

`task`, `baseline` and `candidate` are required columns; `lower_is_better` is
optional and defaults to `no` (higher is better). Header columns may appear in
ANY order; unknown columns are a violation (fail closed, never guessed).

Laws (each one pinned by tools/test_benchmark_delta_waterfall_html.py):

  1. CSV LAW — header present; required columns present; no unknown columns;
     2..12 data rows; every row the same width; task names non-empty and
     UNIQUE; scores finite numbers (bool rejected); `lower_is_better` in
     {yes,no,true,false,1,0}. Any break -> rc 1, a `dw:`-prefixed stderr line,
     nothing written.
  2. DIRECTION LAW — per task, from its OWN `lower_is_better`: tie iff
     delta == 0; improvement iff (higher_is_better and delta > 0) or
     (lower_is_better and delta < 0); else regression. House lineage:
     `benchmark_delta_badge_svg.py` DIRECTION law, unchanged.
  3. GLYPH-FROM-DELTA LAW — the arrow glyph shows CHANGE (up iff delta > 0,
     down iff delta < 0, dash iff tie); the COLOUR shows GOODNESS. They are
     independent laws, so a lower-is-better task paints a DOWN glyph in the
     improvement colour. Pinned on a fixture that needs both at once.
  4. CUMULATIVE LAW — the running total is an ABSOLUTE score total: bar 0 is
     the BASELINE anchor (sum of baselines), bars 1..n FLOAT from the running
     total BEFORE the task to the running total AFTER it, bar n+1 is the
     CANDIDATE anchor (sum of candidates). The net identity
     `candidate_total - baseline_total == sum(deltas)` is computed and pinned.
  5. ANCHOR LAW — anchors are FULL bars from the axis floor; deltas are
     FLOATING bars that never touch the floor unless the running total does.
     IBCS C06 lineage: a variance waterfall "extended by an additional bar"
     for the reference value.
  6. ZERO-AXIS LAW — the axis floor is the minimum running total whenever any
     running total is <= 0, else that minimum minus a 6% pad; BOTH ends get
     the pad, so no bar is ever clipped and every value twin has headroom.
     The zero line is painted whenever the range spans it.
  7. CONNECTOR LAW — a thin horizontal connector at the running-total level
     joins every consecutive pair of bars, so the eye can follow the total
     across a dip. Connectors are drawn only between existing neighbours.
  8. VALUE-TWIN LAW — every bar paints its own numbers as TEXT: the signed
     delta (`%+.3f`) with its change glyph ABOVE the bar and the running total
     after it BELOW the bar, flipping the running total above the bar only when
     the bar reaches the axis-label band (LABEL-PLACEMENT sub-law). Every bar
     also carries a `<title>` spelling the same numbers and its direction in
     words. Colour is never the only channel.
  9. CONTRAST LAW — bar and glyph colours are the badge-tool family; every
     painted colour clears 4.5:1 as text and 3:1 as a non-text mark against
     the page background (WCAG 2.2 SC 1.4.3 / SC 1.4.11), measured at build
     time and shipped in the envelope.
 10. SCALE LAW — the value axis is linear with 1/2/2.5/5 x 10^k tick steps,
     every tick painted with its label, and a rotated axis title naming the
     unit ("cumulative score total"). The floor is disclosed, never hidden.
 11. TRAP LAW — the page ships the SAME DELTAS THREE WAYS (absolute, percent
     of baseline, share of the net) in one table, plus an offsetting-mask flag
     when >= 1 regression coexists with a positive net, naming how much
     movement the net hides. Worst and best task are named in words.
 12. TABLE TWIN LAW — a full `<table>` (task, baseline, candidate, delta,
     delta %, share of net, direction word, running total before/after) with a
     `<caption>`, `scope`d headers and a TOTAL row: the screen-reader twin of
     the picture.
 13. ACCESSIBILITY LAW — root `<svg role="img" aria-labelledby>`, its first
     two children a non-empty `<title>` and `<desc>`; the `<desc>` enumerates
     every task's delta and direction in words.
 14. DOCUMENT-ORDER LAW — tasks render in CSV order; nothing is ever sorted
     (IBCS C06 sorts by variance magnitude; that divergence is disclosed).
 15. ZERO-EXTERNAL-REF LAW — no `script`, `link`, `src=`, `@import`, `url(`,
     `xmlns`, and no `http` substring anywhere in the page.
 16. PRINT LAW — the `@media print` block is ALWAYS emitted; printable is a
     property of the artefact, not of a flag.
 17. DETERMINISM LAW — no clock, no hostname, no cwd dependence; the same
     input yields byte-identical HTML and envelope; the envelope carries
     `html_sha256` (house wave-187 self-hash law).
 18. LEAK LAW — artefacts never contain the private root (`str(Path.home())`);
     the input is recorded as a repo-root-relative relocatable path.
 19. RC LAW — 0 rendered clean with no regression / 1 validation, IO or
     `--check` drift / 2 usage / 3 rendered clean but >= 1 REGRESSED task
     (house wave-191 gate law). The gate rc applies to EVERY output mode
     (stdout, `--out`, `--json`); only `--check` (0/1) and usage (2) override
     it. `--check` reads the committed file BEFORE any write, so
     `--out X --check X` is a real drift check and a drift leaves X untouched.
     Precedence: 1 beats 3 beats 0; 2 beats everything.

Research anchors (search_hub --mode web + --fetch-url, 2026-12-22): IBCS C06
vertical waterfall chart of absolute variances extended by an additional
reference bar <https://www.ibcs.com/resource/chart-template-06/>, the Plotly
waterfall guide <https://plotly.com/blog/waterfall-chart-guide/>, the
microcharts waterfalls reference <https://microcharts.dev/docs/charts/waterfall>
and WCAG 2.2 SC 1.4.3
<https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/benchmark-delta-waterfall/v1"
REPO = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO / "runs" / "benchmark-delta-waterfall"
PAGE_NAME = "benchmark_delta_waterfall.html"
ENV_NAME = "results.json"
REQUIRED_COLS = ("task", "baseline", "candidate")
OPTIONAL_COLS = ("lower_is_better",)
BOOL_WORDS = {"yes": True, "no": False, "true": True, "false": False,
              "1": True, "0": False}

# --- Obsidian graphite palette (site/style.css :root + sibling tools) ------
BG = "#0b0f15"          # page backdrop
CARD = "#11151d"        # card / table head
FG = "#e6edf3"          # page text
MUTED = "#b9c5d8"       # secondary text
GRID = "#64748b"        # axis gridlines, >= 3:1 vs BG (SC 1.4.11)
BORDER = "#5c6e88"      # bar stroke + connectors, >= 3:1 vs BG
IMPROVE = "#3fb950"     # goodness: improvement (badge-tool lineage)
REGRESS = "#f85149"     # goodness: regression
TIE = "#8b949e"         # goodness: tie
ANCHOR_BASE = "#6e7f96"  # BASELINE anchor bar
ANCHOR_CAND = "#4d9fd6"  # CANDIDATE anchor bar
EM_DASH = "\u2014"
GLYPH = {"up": "\u25b2", "down": "\u25bc", "tie": "\u2500"}
DIRECTIONS = {"improvement": IMPROVE, "regression": REGRESS, "tie": TIE}

FONT_STACK = ("system-ui,-apple-system,'Segoe UI',Inter,Roboto,"
              "'Helvetica Neue',Arial,sans-serif")

# --- crisp integer geometry ------------------------------------------------
BAR_W = 68
BAR_GAP = 22
PITCH = BAR_W + BAR_GAP
LEFT = 96               # value-axis gutter
RIGHT = 44
TOP = 92                # chart title + axis title gutter
PLOT_H = 300
X_LABEL_H = 96          # task labels + anchor names below the axis
LABEL_BAND = TOP + PLOT_H + 14   # a running-total label never crosses this
LABEL_MAX = 16
TICK_TARGET = 5
PAD_FRAC = 0.06

LAWS = [
    "CSV LAW: header present; task/baseline/candidate required; no unknown "
    "columns; 2..12 data rows; equal row widths; unique non-empty task names; "
    "finite numeric scores (bool rejected); lower_is_better in "
    "yes/no/true/false/1/0. Any break -> rc 1 + 'dw:' stderr, nothing written.",
    "DIRECTION LAW: per task, from its OWN lower_is_better. tie iff delta == "
    "0; improvement iff (higher_is_better and delta > 0) or (lower_is_better "
    "and delta < 0); else regression.",
    "GLYPH-FROM-DELTA LAW: the arrow glyph shows CHANGE (up/down/dash from "
    "the SIGN of delta); the colour shows GOODNESS. Independent laws, so a "
    "lower-is-better task paints a down glyph in the improvement colour.",
    "CUMULATIVE LAW: the running total is an ABSOLUTE score total starting at "
    "the BASELINE anchor (sum of baselines); bars 1..n FLOAT from the running "
    "total before to after the task; bar n+1 = CANDIDATE anchor (sum of "
    "candidates). candidate_total - baseline_total == sum(deltas), pinned.",
    "ANCHOR LAW: anchors are FULL bars from the axis floor; deltas are "
    "FLOATING bars that never touch the floor unless the running total does. "
    "IBCS C06: a variance waterfall extended by an additional reference bar.",
    "ZERO-AXIS LAW: the floor is the minimum running total whenever any "
    "running total is <= 0, else that minimum minus a 6% pad; BOTH ends get "
    "the pad, so no bar is ever clipped and every value twin has headroom. "
    "The zero line is painted whenever the range spans it.",
    "CONNECTOR LAW: a thin horizontal connector at the running-total level "
    "joins every consecutive pair of bars, so the eye can follow the total "
    "across a dip.",
    "VALUE-TWIN LAW: every bar paints its signed delta with its change glyph "
    "ABOVE the bar and the running total after it BELOW the bar (flipping "
    "above only when the bar reaches the axis-label band), plus a <title> "
    "spelling the same numbers and the direction in words. Colour is never "
    "the only channel.",
    "CONTRAST LAW: every painted colour clears 4.5:1 as text and 3:1 as a "
    "non-text mark against the page background (WCAG 2.2 SC 1.4.3 / 1.4.11), "
    "measured at build time and shipped in the envelope.",
    "SCALE LAW: linear axis, 1/2/2.5/5 x 10^k tick steps, every tick painted "
    "with its label, rotated axis title naming the unit (cumulative score "
    "total). The floor is disclosed, never hidden.",
    "TRAP LAW: the same deltas three ways (absolute, percent of baseline, "
    "share of net) in one table; an offsetting-mask flag when >= 1 regression "
    "coexists with a positive net, naming the hidden magnitude; worst and best "
    "task named in words.",
    "TABLE TWIN LAW: a full <table> with <caption>, scoped headers and a TOTAL "
    "row is the screen-reader twin of the picture.",
    "ACCESSIBILITY LAW: root <svg role=\"img\" aria-labelledby>, its first two "
    "children a non-empty <title> and <desc>; the <desc> enumerates every "
    "task's delta and direction in words.",
    "DOCUMENT-ORDER LAW: tasks render in CSV order; nothing is ever sorted. "
    "IBCS C06 sorts by variance magnitude; that divergence is disclosed.",
    "ZERO-EXTERNAL-REF LAW: no script, no link, no src=, no @import, no url(, "
    "no xmlns, no http substring anywhere in the page.",
    "PRINT LAW: the @media print block is always emitted.",
    "DETERMINISM LAW: no clock, no hostname, no cwd dependence; byte-identical "
    "re-renders; the envelope carries html_sha256.",
    "LEAK LAW: artefacts never contain the private root; the input is recorded "
    "as a repo-root-relative relocatable path.",
    "RC LAW: 0 clean with no regression / 1 validation, IO or --check drift / "
    "2 usage / 3 at least one REGRESSED task. The gate rc applies to stdout, "
    "--out and --json alike; only --check (0/1) and usage (2) override it. "
    "--check reads the committed file BEFORE any write, so `--out X --check X` "
    "is a real drift check and a drift leaves X untouched.",
]

SOURCES = [
    "https://www.ibcs.com/resource/chart-template-06/",
    "https://plotly.com/blog/waterfall-chart-guide/",
    "https://microcharts.dev/docs/charts/waterfall",
    "https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html",
]


class DwViolation(Exception):
    """A `dw:`-prefixed validation break (rc 1)."""


# --- colour maths ----------------------------------------------------------

def _lin(c: int) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def esc(s: Any) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def relocatable(path: Any) -> str:
    """Repo-root-relative path when inside the repo, else the bare name."""
    try:
        return str(Path(path).resolve().relative_to(REPO))
    except (ValueError, OSError):
        return Path(str(path)).name


def _num(v: object, where: str) -> float:
    if isinstance(v, bool):
        raise DwViolation("dw:bad_number %s (boolean is not a score)" % where)
    if isinstance(v, str):
        s = v.strip()
        if not s:
            raise DwViolation("dw:bad_number %s (empty)" % where)
        try:
            f = float(s)
        except ValueError:
            raise DwViolation("dw:bad_number %s (%r)" % (where, v)) from None
    elif isinstance(v, (int, float)):
        f = float(v)
    else:
        raise DwViolation("dw:bad_number %s (%r)" % (where, v))
    if not math.isfinite(f):
        raise DwViolation("dw:bad_number %s (not finite)" % where)
    return f


# --- parsing ---------------------------------------------------------------

def parse_rows(path: Any) -> Dict[str, Any]:
    """Wide task CSV -> {tasks, columns}. Raises DwViolation."""
    with open(path, newline="", encoding="utf-8") as fh:
        raw = [r for r in csv.reader(fh) if any(f.strip() for f in r)]
    if not raw:
        raise DwViolation("dw:empty_file")
    header = [h.strip() for h in raw[0]]
    known = set(REQUIRED_COLS) | set(OPTIONAL_COLS)
    unknown = [h for h in header if h not in known]
    if unknown:
        raise DwViolation("dw:unknown_columns %s" % ",".join(unknown))
    missing = [c for c in REQUIRED_COLS if c not in header]
    if missing:
        raise DwViolation("dw:missing_columns %s" % ",".join(missing))
    idx = {name: header.index(name) for name in header}
    width = len(header)
    body = raw[1:]
    if len(body) < 2:
        raise DwViolation("dw:too_few_rows %d (need >= 2)" % len(body))
    if len(body) > 12:
        raise DwViolation("dw:too_many_rows %d (need <= 12)" % len(body))
    tasks: List[Dict[str, Any]] = []
    seen = set()
    for k, row in enumerate(body):
        if len(row) != width:
            raise DwViolation("dw:ragged_row %d (%d fields, header %d)"
                              % (k + 2, len(row), width))
        cells = [c.strip() for c in row]
        name = cells[idx["task"]]
        if not name:
            raise DwViolation("dw:empty_task row %d" % (k + 2))
        if name in seen:
            raise DwViolation("dw:duplicate_task %s" % name)
        seen.add(name)
        base = _num(cells[idx["baseline"]], "row %d baseline" % (k + 2))
        cand = _num(cells[idx["candidate"]], "row %d candidate" % (k + 2))
        hib = True
        if "lower_is_better" in idx:
            word = cells[idx["lower_is_better"]].lower()
            if word not in BOOL_WORDS:
                raise DwViolation("dw:bad_direction %r (row %d)"
                                  % (cells[idx["lower_is_better"]], k + 2))
            hib = not BOOL_WORDS[word]
        tasks.append({"task": name, "baseline": base, "candidate": cand,
                      "higher_is_better": hib})
    return {"tasks": tasks, "columns": header}


# --- model -----------------------------------------------------------------

def direction_of(delta: float, hib: bool) -> str:
    if delta == 0:
        return "tie"
    if hib and delta > 0:
        return "improvement"
    if (not hib) and delta < 0:
        return "improvement"
    return "regression"


def glyph_of(delta: float) -> str:
    if delta > 0:
        return "up"
    if delta < 0:
        return "down"
    return "tie"


def nice_step(span: float, target: int = TICK_TARGET) -> float:
    """1/2/2.5/5 x 10^k step giving 3..7 ticks, nearest `target` otherwise.

    A plain "first ladder rung >= span/target" rule is wrong twice over: it
    returns a step so coarse that a 0.14-unit span gets 2 gridlines, or so
    fine that a 2.11-unit span gets 21. So the ladder is walked for the tick
    COUNT it yields and the first rung landing in [3, 7] wins; if none does,
    the rung closest to `target` ticks wins.
    """
    if span <= 0:
        return 1.0
    raw = span / max(1, target)
    mag = 10.0 ** math.floor(math.log10(raw))
    best_step = 10.0 * mag
    best_gap = None
    for m in (1.0, 2.0, 2.5, 5.0, 10.0):
        step = m * mag
        n = span / step
        if 3.0 <= n <= 7.0:
            return step
        gap = abs(n - target)
        if best_gap is None or gap < best_gap:
            best_gap = gap
            best_step = step
    return best_step


def axis_bounds(runs: List[float]) -> Tuple[float, float, List[float], bool]:
    """(lo, hi, ticks, zero_in_range) covering EVERY running total.

    The floor is the minimum running total whenever any running total is <= 0,
    so a dip below zero is painted instead of hidden by a padded floor;
    otherwise it is that minimum minus a 6% pad. BOTH ends get the pad, so a
    bar reaching the top of the data range still has headroom for its own
    value-twin text and no bar is ever clipped by the frame. Every tick is a
    multiple of the step and 0 is a multiple of every step, so the zero line
    is painted whenever the range spans it.
    """
    zero_floor = any(v <= 0 for v in runs)
    lo_data = min(runs)
    hi_data = max(runs)
    span = hi_data - lo_data
    pad = span * PAD_FRAC if span > 0 else (abs(hi_data) or 1.0) * PAD_FRAC
    lo = lo_data if zero_floor else lo_data - pad
    hi = hi_data + pad
    if hi <= lo:
        hi = lo + 1.0
    step = nice_step(hi - lo)
    ticks: List[float] = []
    v = math.ceil(lo / step) * step
    while v <= hi + step * 1e-9:
        ticks.append(round(v, 10))
        v += step
    return lo, hi, ticks, zero_floor


def trunc(s: str, limit: int = LABEL_MAX) -> str:
    return s if len(s) <= limit else s[: limit - 1] + "\u2026"


def build_model(parsed: Dict[str, Any], title: Optional[str],
                source: str) -> Dict[str, Any]:
    tasks = parsed["tasks"]
    base_total = sum(t["baseline"] for t in tasks)
    # CUMULATIVE LAW: the running total is an ABSOLUTE score total. It starts
    # at the BASELINE anchor (sum of baselines) and every task bar moves it by
    # that task's own delta, so the last bar lands exactly on the CANDIDATE
    # anchor (sum of candidates). Anchors and deltas share ONE scale.
    running = base_total
    rows: List[Dict[str, Any]] = []
    for t in tasks:
        delta_raw = t["candidate"] - t["baseline"]
        before = running
        after = running + delta_raw
        running = after
        pct = (100.0 * delta_raw / t["baseline"]) if t["baseline"] else None
        rows.append({
            "task": t["task"],
            "baseline": round(t["baseline"], 6),
            "candidate": round(t["candidate"], 6),
            "higher_is_better": t["higher_is_better"],
            "delta_raw": delta_raw,
            "delta": round(delta_raw, 3),
            "direction": direction_of(delta_raw, t["higher_is_better"]),
            "glyph": glyph_of(delta_raw),
            "cum_before_raw": before,
            "cum_after_raw": after,
            "cum_before": round(before, 6),
            "cum_after": round(after, 6),
            "delta_pct_raw": pct,
            "delta_pct": None if pct is None else round(pct, 1),
        })
    cand_total = running
    net_raw = cand_total - base_total
    delta_sum = sum(r["delta_raw"] for r in rows)
    for r in rows:
        r["share_of_net_raw"] = (r["delta_raw"] / net_raw) if net_raw else None
        r["share_of_net"] = (None if not net_raw
                             else round(100.0 * r["delta_raw"] / net_raw, 1))
    n_imp = sum(1 for r in rows if r["direction"] == "improvement")
    n_reg = sum(1 for r in rows if r["direction"] == "regression")
    n_tie = sum(1 for r in rows if r["direction"] == "tie")
    hidden = sum(abs(r["delta_raw"]) for r in rows
                 if r["direction"] == "regression")
    if n_reg and net_raw > 0:
        note = ("The net is %+.3f but %d task%s regressed, hiding %.3f of "
                "movement behind the positive total. Read the per-task bars, "
                "not just the net."
                % (net_raw, n_reg, "" if n_reg == 1 else "s", hidden))
    else:
        note = ("Net %+.3f across %d task%s: %d improvement%s, %d "
                "regression%s, %d tie%s. No offsetting mask here — the net "
                "and the parts agree in sign."
                % (net_raw, len(rows), "" if len(rows) == 1 else "s", n_imp,
                   "" if n_imp == 1 else "s", n_reg,
                   "" if n_reg == 1 else "s", n_tie,
                   "" if n_tie == 1 else "s"))
    trap = {"flagged": bool(n_reg) and net_raw > 0, "note": note,
            "n_regressed": n_reg, "hidden_magnitude": round(hidden, 6)}
    regressed = [r for r in rows if r["direction"] == "regression"]
    worst = min(regressed, key=lambda r: r["delta_raw"]) if regressed else None
    gainers = [r for r in rows if r["direction"] == "improvement"]
    best = max(gainers, key=lambda r: r["delta_raw"]) if gainers else None
    runs = [base_total] + [r["cum_after_raw"] for r in rows] + [cand_total]
    lo, hi, ticks, zero_floor = axis_bounds(runs)
    return {
        "schema": SCHEMA,
        "source": source,
        "source_note": "relocatable: %s" % relocatable(source),
        "title": title or "Benchmark delta waterfall: baseline -> candidate",
        "caption": title or ("Benchmark delta waterfall (cumulative score "
                             "total, baseline -> candidate)"),
        "columns": parsed["columns"],
        "n_tasks": len(rows),
        "tasks": rows,
        "baseline_total": round(base_total, 6),
        "candidate_total": round(cand_total, 6),
        "net_delta_raw": net_raw,
        "net_delta": round(net_raw, 3),
        "net_pct": (round(100.0 * net_raw / base_total, 1)
                    if base_total else None),
        "delta_sum_raw": delta_sum,
        "net_identity_holds": abs(net_raw - delta_sum) < 1e-9,
        "n_improved": n_imp,
        "n_regressed": n_reg,
        "n_tie": n_tie,
        "totals_identity": (n_imp + n_reg + n_tie == len(rows)),
        "worst": None if worst is None else {
            "task": worst["task"], "delta": worst["delta"],
            "direction": worst["direction"]},
        "best": None if best is None else {
            "task": best["task"], "delta": best["delta"],
            "direction": best["direction"]},
        "trap": trap,
        "axis": {"lo": round(lo, 6), "hi": round(hi, 6), "ticks": ticks,
                 "step": nice_step(hi - lo), "zero_in_range": zero_floor,
                 "unit": "cumulative score total"},
        "contrast": {
            "improve_vs_bg": round(contrast(IMPROVE, BG), 3),
            "regress_vs_bg": round(contrast(REGRESS, BG), 3),
            "tie_vs_bg": round(contrast(TIE, BG), 3),
            "anchor_base_vs_bg": round(contrast(ANCHOR_BASE, BG), 3),
            "anchor_cand_vs_bg": round(contrast(ANCHOR_CAND, BG), 3),
            "grid_vs_bg": round(contrast(GRID, BG), 3),
            "border_vs_bg": round(contrast(BORDER, BG), 3),
            "fg_vs_bg": round(contrast(FG, BG), 3),
            "muted_vs_bg": round(contrast(MUTED, BG), 3),
            "min_text_vs_bg": min(round(contrast(c, BG), 3)
                                  for c in (FG, MUTED, IMPROVE, REGRESS, TIE,
                                            ANCHOR_BASE, ANCHOR_CAND)),
            "min_mark_vs_bg": min(round(contrast(c, BG), 3)
                                  for c in (GRID, BORDER)),
        },
        "gate_rc": 3 if n_reg else 0,
        "laws": LAWS,
        "sources": SOURCES,
    }


# --- geometry --------------------------------------------------------------

def layout(env: Dict[str, Any]) -> Dict[str, Any]:
    n = env["n_tasks"]
    k = n + 2                      # baseline anchor + tasks + candidate anchor
    width = LEFT + (k - 1) * PITCH + BAR_W + RIGHT
    height = TOP + PLOT_H + X_LABEL_H
    lo, hi = env["axis"]["lo"], env["axis"]["hi"]

    def y(v: float) -> float:
        if hi == lo:
            return TOP + PLOT_H
        t = (v - lo) / (hi - lo)
        t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
        return TOP + PLOT_H - t * PLOT_H

    bars: List[Dict[str, Any]] = [{"kind": "anchor_base", "x": LEFT,
                                   "label": "BASELINE",
                                   "value": env["baseline_total"]}]
    x = LEFT + PITCH
    for r in env["tasks"]:
        bars.append({"kind": "delta", "x": x, "label": r["task"], "row": r})
        x += PITCH
    bars.append({"kind": "anchor_cand", "x": x, "label": "CANDIDATE",
                 "value": env["candidate_total"], "net": env["net_delta_raw"]})
    for b in bars:
        b["y"] = y(b["value"]) if b["kind"] != "delta" else y(
            b["row"]["cum_after_raw"])
        b["y_before"] = (y(b["row"]["cum_before_raw"])
                         if b["kind"] == "delta" else b["y"])
        b["y_floor"] = y(lo)
    return {"width": width, "height": height, "lo": lo, "hi": hi,
            "bars": bars, "y": y, "labels_y": TOP + PLOT_H + 22}


# --- SVG -------------------------------------------------------------------

def _text(x: float, y: float, s: str, size: int, fill: str,
          weight: str = "normal", anchor: str = "start") -> str:
    return ('<text x="%.1f" y="%.1f" font-size="%d" fill="%s" '
            'font-weight="%s" text-anchor="%s" font-family="%s">%s</text>'
            % (x, y, size, fill, weight, anchor, FONT_STACK, s))


def bar_title(b: Dict[str, Any]) -> str:
    if b["kind"] == "anchor_base":
        return ("BASELINE anchor: the sum of every baseline score is %.3f. "
                "A full bar from the axis floor, not a variance."
                % b["value"])
    if b["kind"] == "anchor_cand":
        return ("CANDIDATE anchor: the sum of every candidate score is %.3f, "
                "a net move of %+.3f from the baseline. A full bar from the "
                "axis floor, not a variance." % (b["value"], b["net"]))
    r = b["row"]
    return ("%s: baseline %.3f -> candidate %.3f, delta %+.3f (%s), running "
            "total %.3f -> %.3f."
            % (r["task"], r["baseline"], r["candidate"], r["delta_raw"],
               r["direction"], r["cum_before_raw"], r["cum_after_raw"]))


def build_svg(env: Dict[str, Any]) -> str:
    lay = layout(env)
    W, H = lay["width"], lay["height"]
    bars = lay["bars"]
    out: List[str] = []
    out.append('<svg width="%d" height="%d" viewBox="0 0 %d %d" role="img" '
               'aria-labelledby="dw-t dw-d" font-family="%s">'
               % (W, H, W, H, FONT_STACK))
    out.append('<title id="dw-t">%s</title>' % esc(env["caption"]))
    desc = ("Waterfall of task-by-task score deltas: a BASELINE anchor bar, "
            "one FLOATING bar per task showing that task's contribution to "
            "the running total, and a CANDIDATE anchor bar. %d tasks; "
            "baseline total %.3f; candidate total %.3f; net %+.3f; %d "
            "improvements, %d regressions, %d ties. "
            % (env["n_tasks"], env["baseline_total"], env["candidate_total"],
               env["net_delta_raw"], env["n_improved"], env["n_regressed"],
               env["n_tie"]))
    for r in env["tasks"]:
        desc += " %s: %+.3f %s." % (r["task"], r["delta_raw"], r["direction"])
    out.append('<desc id="dw-d">%s</desc>' % esc(desc))
    out.append('<rect width="%d" height="%d" fill="%s"/>' % (W, H, BG))
    out.append(_text(LEFT, 30, esc(env["caption"]), 16, FG, "bold"))
    out.append(_text(LEFT, 50,
                     "%d tasks · baseline %.3f → candidate %.3f · net %+.3f "
                     "(%s) · %d improved / %d regressed / %d tied"
                     % (env["n_tasks"], env["baseline_total"],
                        env["candidate_total"], env["net_delta_raw"],
                        "up" if env["net_delta_raw"] > 0 else
                        ("down" if env["net_delta_raw"] < 0 else "flat"),
                        env["n_improved"], env["n_regressed"], env["n_tie"]),
                     12, MUTED))
    out.append(_text(LEFT, 70, "running total = baseline total + the deltas "
                               "of the tasks so far · tasks in CSV order, "
                               "never sorted · glyph = change, colour = "
                               "goodness · axis floor %.3f (%s)"
                               % (env["axis"]["lo"],
                                  "zero line painted"
                                  if env["axis"]["zero_in_range"]
                                  else "not zero"),
                     11, MUTED))
    for t in env["axis"]["ticks"]:
        yy = lay["y"](t)
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" '
                   'stroke-width="1"/>' % (LEFT, yy, W - RIGHT, yy, GRID))
        out.append(_text(LEFT - 8, yy + 4, "%g" % t, 11, MUTED, anchor="end"))
    mid = TOP + PLOT_H / 2.0
    out.append('<text x="18" y="%.1f" font-size="11" fill="%s" '
               'text-anchor="middle" transform="rotate(-90 18 %.1f)" '
               'font-family="%s">cumulative score total</text>'
               % (mid, MUTED, mid, FONT_STACK))
    # connectors at the running-total level (CONNECTOR LAW)
    for i in range(len(bars) - 1):
        a, b = bars[i], bars[i + 1]
        out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                   'stroke="%s" stroke-width="1" stroke-dasharray="3 3"/>'
                   % (a["x"] + BAR_W, a["y"], b["x"], b["y"], BORDER))
    # bars + value twins
    for b in bars:
        kind = b["kind"]
        fill = (ANCHOR_BASE if kind == "anchor_base" else
                ANCHOR_CAND if kind == "anchor_cand" else
                DIRECTIONS[b["row"]["direction"]])
        if kind == "delta":
            top = min(b["y"], b["y_before"])
            hgt = max(2.0, abs(b["y"] - b["y_before"]))
        else:
            top = min(b["y"], b["y_floor"])
            hgt = max(2.0, abs(b["y"] - b["y_floor"]))
            if abs(b["y"] - b["y_floor"]) < 2.0:
                # A zero-height anchor (its value IS the axis floor) is drawn
                # as a 2px sliver sitting ON the axis, never 2px past it.
                top = b["y_floor"] - 2.0
        bottom = top + hgt
        cx = b["x"] + BAR_W / 2.0
        out.append('<g><title>%s</title><rect x="%.1f" y="%.1f" width="%d" '
                   'height="%.1f" fill="%s" stroke="%s" stroke-width="1" '
                   'rx="2"/></g>'
                   % (esc(bar_title(b)), b["x"], top, BAR_W, hgt, fill,
                      BORDER))
        if kind == "delta":
            r = b["row"]
            # VALUE-TWIN LAW: delta above, running total below, flipped only
            # when the bar reaches the axis-label band.
            dy = top - 8
            cy = bottom + 15
            if cy > LABEL_BAND:
                cy = top - 24
            out.append(_text(cx, dy, "%s %+.3f"
                             % (GLYPH[r["glyph"]], r["delta_raw"]),
                             12, fill, "bold", "middle"))
            out.append(_text(cx, cy, "→ %.3f" % r["cum_after_raw"], 10,
                             MUTED, "normal", "middle"))
        else:
            out.append(_text(cx, top - 8, "%.3f" % b["value"], 11, fill,
                             "bold", "middle"))
        out.append(_text(cx, lay["labels_y"], esc(trunc(b["label"])), 11,
                         FG if kind != "delta" else MUTED,
                         "bold" if kind != "delta" else "normal", "middle"))
    yf = lay["y"](lay["lo"])
    out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" '
               'stroke-width="1.5"/>' % (LEFT, yf, W - RIGHT, yf, BORDER))
    out.append("</svg>")
    return "".join(out)


CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0b0e14;color:#c9d1d9;
font-family:system-ui,-apple-system,'Segoe UI',Inter,Roboto,'Helvetica Neue',
Arial,sans-serif;font-size:15px;line-height:1.5}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 48px}
h1{font-size:24px;color:#e6edf3;margin:0 0 6px}
.sub{color:#9aa7b4;font-size:13px;margin:0 0 22px}
.card{background:#11151d;border:1px solid #232b38;border-radius:10px;
padding:18px;margin:0 0 22px;overflow-x:auto}
.card h2{font-size:16px;color:#e6edf3;margin:0 0 10px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border:1px solid #2a3342;padding:6px 9px;text-align:right}
th{background:#161c26;color:#e6edf3;text-align:right}
td:first-child,th:first-child{text-align:left}
caption{caption-side:top;text-align:left;color:#9aa7b4;font-size:12px;
padding:0 0 8px}
.flag{border-left:4px solid #f7b955;background:#1a1710;color:#e8d9b5;
padding:10px 14px;border-radius:6px;margin:0 0 22px;font-size:13px}
.laws{background:#0d1117;border:1px solid #232b38;border-radius:10px;
padding:16px 20px}
.laws h2{font-size:15px;color:#e6edf3;margin:0 0 10px}
.laws ol{margin:0;padding-left:20px}
.laws li{margin:0 0 7px;color:#9aa7b4;font-size:13px}
.laws code{color:#c9d1d9}
svg{max-width:100%;height:auto}
@media print{
body{background:#fff;color:#111}
.sub,caption,.laws li,.flag{color:#333}
.card,.laws{background:#fff;border-color:#555}
.card h2,.laws h2,h1{color:#111}
th{background:#eee;color:#111}
th,td{border-color:#555}
.flag{background:#fff;border-left-color:#555;color:#111}
}
"""


def build_html(env: Dict[str, Any], svg: str) -> str:
    rows = env["tasks"]
    out: List[str] = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en"><head><meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width,'
               'initial-scale=1">')
    out.append("<title>%s</title>" % esc(env["caption"]))
    out.append('<style>%s</style></head><body><div class="wrap">' % CSS)
    out.append("<h1>%s</h1>" % esc(env["caption"]))
    out.append('<p class="sub">%s &middot; tasks in <b>CSV order</b> &middot;'
               " baseline total <b>%.3f</b> → candidate total <b>%.3f</b> "
               "&middot; net <b>%+.3f</b>%s &middot; %d improved / %d "
               "regressed / %d tied</p>"
               % (esc(env["source_note"]), env["baseline_total"],
                  env["candidate_total"], env["net_delta_raw"],
                  ("" if env["net_pct"] is None
                   else " (%+.1f%%)" % env["net_pct"]),
                  env["n_improved"], env["n_regressed"], env["n_tie"]))
    out.append('<p class="flag">%s</p>' % esc(env["trap"]["note"]))
    out.append('<div class="card"><h2>Cumulative delta waterfall</h2>%s'
               "</div>" % svg)
    # table twin + three-ways comparison (TRAP / TABLE TWIN LAWS)
    out.append('<div class="card"><h2>Per-task deltas, three ways '
               '(screen-reader twin)</h2>')
    out.append("<table><caption>Every task in CSV order: the raw scores, the "
               "absolute delta, the delta as a percent of its OWN baseline, "
               "its share of the NET movement, the direction word from its "
               "own lower-is-better setting, and the running total before and "
               "after it. Percent of baseline shows an em dash when the "
               "baseline is zero; share of net does the same when the net is "
               "zero.</caption><thead><tr><th scope=\"col\">task</th>"
               "<th scope=\"col\">baseline</th><th scope=\"col\">candidate"
               "</th><th scope=\"col\">delta</th><th scope=\"col\">delta % "
               "of baseline</th><th scope=\"col\">share of net</th>"
               "<th scope=\"col\">direction</th><th scope=\"col\">running "
               "total before</th><th scope=\"col\">running total after</th>"
               "</tr></thead><tbody>")
    for r in rows:
        out.append("<tr><td>%s</td><td>%.3f</td><td>%.3f</td><td>%s%+.3f"
                   "</td><td>%s</td><td>%s</td><td>%s</td><td>%.3f</td>"
                   "<td>%.3f</td></tr>"
                   % (esc(r["task"]), r["baseline"], r["candidate"],
                      GLYPH[r["glyph"]], r["delta_raw"],
                      EM_DASH if r["delta_pct"] is None
                      else "%+.1f%%" % r["delta_pct"],
                      EM_DASH if r["share_of_net"] is None
                      else "%+.1f%%" % r["share_of_net"],
                      r["direction"], r["cum_before_raw"], r["cum_after_raw"]))
    out.append('<tr><th scope="row">TOTAL</th><th>%.3f</th><th>%.3f</th>'
               "<th>%+.3f</th><th>%s</th><th>%s</th><th>%d imp / %d reg / "
               "%d tie</th><th>%.3f</th><th>%.3f</th></tr>"
               % (env["baseline_total"], env["candidate_total"],
                  env["net_delta_raw"],
                  EM_DASH if env["net_pct"] is None else "%+.1f%%"
                  % env["net_pct"],
                  EM_DASH,
                  env["n_improved"], env["n_regressed"], env["n_tie"],
                  env["baseline_total"], env["candidate_total"]))
    out.append("</tbody></table></div>")
    # worst / best in words
    out.append('<div class="card"><h2>Worst and best task, in words</h2>')
    out.append("<table><caption>Named from the same deltas, not from the "
               "colours. A flat net with no regression, or no improvement at "
               "all, leaves one slot empty and the table says so with an em "
               "dash.</caption><thead><tr><th scope=\"col\">slot</th>"
               "<th scope=\"col\">task</th><th scope=\"col\">delta</th>"
               "<th scope=\"col\">direction</th></tr></thead><tbody>")
    for slot, key in (("worst regression", "worst"),
                      ("best improvement", "best")):
        w = env[key]
        out.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                   % (slot, esc(w["task"]) if w else EM_DASH,
                      "%+.3f" % w["delta"] if w else EM_DASH,
                      w["direction"] if w else EM_DASH))
    out.append("</tbody></table></div>")
    # laws + disclosure
    out.append('<div class="laws"><h2>Read this before the numbers</h2><ol>')
    for li in (
        "<li><b>This is a waterfall of CUMULATIVE SUMS.</b> Each floating bar "
        "moves the running total by that task's own delta, so the bars read "
        "as CONTRIBUTIONS, not as shares. The BASELINE and CANDIDATE bars are "
        "full bars from the axis floor — anchors, not variances (IBCS C06 "
        "lineage).</li>",
        "<li><b>The glyph shows change, the colour shows goodness.</b> A "
        "lower-is-better task that improves paints a DOWN glyph in the "
        "improvement colour. Both channels are painted as text, so neither "
        "carries the meaning alone.</li>",
        "<li><b>The net can hide a regression.</b> %s</li>"
        % esc(env["trap"]["note"]),
        "<li><b>Three views of the same deltas ship together:</b> absolute, "
        "percent of that task's own baseline, and share of the net. A large "
        "absolute delta on a large baseline can be a small percent, and one "
        "task can carry most of the net while another cancels it.</li>",
        "<li><b>Tasks stay in CSV order;</b> nothing is sorted, so the picture "
        "matches the input line for line. IBCS C06 sorts by variance "
        "magnitude — a disclosed divergence, not an oversight.</li>",
        "<li>Colours come from <b>measured WCAG contrast</b> against the page "
        "background: every text colour clears 4.5:1 and every non-text mark "
        "clears 3:1. The measured ratios ship in the envelope.</li>",
        "<li>Scope limit, disclosed rather than fudged: scores are "
        "<b>synthetic</b>, with no significance test, no sample-size weighting "
        "and no per-task confidence interval. A delta of +0.004 across 20 "
        "tasks is not evidence of anything here.</li>",
        "<li>Zero external references: no script, no CDN, no webfont. The "
        "<code>@media print</code> block is always present, so the page is "
        "paper-ready without a flag.</li>",
    ):
        out.append(li)
    out.append("</ol></div>")
    out.append("</div></body></html>")
    return "".join(out)


# --- orchestration ---------------------------------------------------------

def render(csv_file: str, title: Optional[str]) -> Tuple[Dict[str, Any], str,
                                                         str]:
    parsed = parse_rows(csv_file)
    env = build_model(parsed, title, csv_file)
    svg = build_svg(env)
    page = build_html(env, svg)
    env["html_sha256"] = hashlib.sha256(page.encode("utf-8")).hexdigest()
    env["page_bytes"] = len(page.encode("utf-8"))
    return env, svg, page


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="benchmark_delta_waterfall_html.py",
        description="Task-by-task baseline vs candidate score CSV -> "
                    "cumulative delta waterfall in an accessible dark-theme "
                    "printable HTML page (zero external CDN, pure stdlib).")
    ap.add_argument("csv_file", type=str)
    ap.add_argument("--out", type=str, default=None,
                    help="write the HTML here instead of stdout")
    ap.add_argument("--results", type=str, default=None,
                    help="write the results.json envelope here")
    ap.add_argument("--title", type=str, default=None)
    ap.add_argument("--check", type=str, default=None,
                    help="compare a committed HTML byte-for-byte")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope instead of the HTML")
    args = ap.parse_args(argv)
    try:
        env, _svg, page = render(args.csv_file, args.title)
    except DwViolation as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except OSError as exc:
        print("dw:io %s" % exc, file=sys.stderr)
        return 1
    committed = None
    if args.check is not None:
        # Read the committed file BEFORE any write, so `--out X --check X` is
        # a real drift check instead of a self-comparison, and a drift leaves
        # the committed artefact untouched.
        try:
            with open(args.check, encoding="utf-8") as fh:
                committed = fh.read()
        except OSError as exc:
            print("dw:io %s" % exc, file=sys.stderr)
            return 1
    if committed is not None and committed != page:
        print("dw:check_drift", file=sys.stderr)
        return 1
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(page)
            if args.results:
                with open(args.results, "w", encoding="utf-8") as fh:
                    json.dump(env, fh, indent=1, ensure_ascii=False)
                    fh.write("\n")
        except OSError as exc:
            print("dw:io %s" % exc, file=sys.stderr)
            return 1
    if args.check is not None:
        print("dw:check_ok %d bytes" % env["page_bytes"])
        return 0
    if args.json:
        print(json.dumps(env, indent=1, ensure_ascii=False))
        return env["gate_rc"]
    if args.out:
        print("wrote %s (%d bytes), n=%d, net %+.3f, improved %d / "
              "regressed %d / tie %d, gate rc %d"
              % (args.out, env["page_bytes"], env["n_tasks"],
                 env["net_delta_raw"], env["n_improved"], env["n_regressed"],
                 env["n_tie"], env["gate_rc"]))
        return env["gate_rc"]
    sys.stdout.write(page)
    return env["gate_rc"]


if __name__ == "__main__":
    raise SystemExit(main())
