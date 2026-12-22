#!/usr/bin/env python3
"""latency_throughput_frontier_card_html.py -- per-model latency/throughput
frontier cards under a latency SLO (CSV -> HTML).

Pure stdlib (argparse, csv, html, io, json, math, sys, fractions, pathlib).
Offline: no clock, no RNG, no hostname, no network. One dark-theme HTML
document of PRINTABLE cards -- one <article> per model -- each carrying an
inline <svg> of that model's latency/throughput curve with the SLO ceiling
drawn as a line, plus a per-card table twin, a cross-model summary table and a
results.json envelope. Zero external references: no <script>, no <link>, no
src=, no @import, no url(, no xmlns, and no occurrence of "http" in the bytes.

THE GAP THIS FILLS. The repo's serving-adjacent tools each own a different
pair: ``latency_cost_scatter.py`` plots THROUGHPUT against COST with accuracy
as radius over a hardcoded synthetic census (no CSV, no latency axis);
``csv_pareto_scatter_html.py`` plots LATENCY against ACCURACY;
``latency_accuracy_ci_frontier_html.py`` adds intervals to that same pair;
``pareto_frontier_svg.py`` plots latency against a quality score. None of them
plots LATENCY against THROUGHPUT, and none answers the question a serving
review actually asks: at a fixed latency budget, how much throughput does each
model reach, and which config is the one to ship. That is this tool's axis
pair and its SLO law.

Laws (each pinned in tools/test_latency_throughput_frontier_card_html.py):

 1. SCHEMA LAW: envelope and artefact carry the schema id.
 2. RC LAW: rc 0 clean, rc 1 violation, rc 3 gate; every diagnostic goes to
    stderr with the ``lt:`` prefix and stdout stays pure.
 3. COLUMN LAW: the header must contain model, config, latency_ms and
    throughput_tok_s (case-insensitive, whitespace-stripped, extras allowed,
    duplicates rejected).
 4. ROW LAW: model and config are non-empty, the (model, config) pair is
    unique, latency_ms and throughput_tok_s are finite floats > 0. A row with
    a missing column is a violation, not a zero.
 5. MODEL LAW: at least 2 distinct models -- one model is not a comparison.
 6. ORDER LAW: models render in CSV first-appearance order and configs in CSV
    order inside each card; the drawn curve is the frontier sorted by latency
    ascending, because a curve is not a ranking.
 7. DOMINANCE LAW: within a model, A dominates B iff latency_A <= latency_B
    and throughput_A >= throughput_B with at least one strict, compared as
    EXACT RATIONALS.
 8. TIE LAW: identical coordinates never dominate each other; both stay on
    the frontier.
 9. SLO LAW: a config is within the SLO iff latency_ms <= slo_ms (inclusive);
    slo_throughput is the max throughput among a model's within-SLO configs,
    ties broken by the lowest latency then CSV order.
10. UNMET LAW: a model with no within-SLO config reports slo_throughput None,
    slo_config None, headroom None and rank None, and its card still renders.
11. HEADROOM LAW: headroom_ms = slo_ms - latency of the slo config, so a
    config exactly at the budget reports 0 headroom, not a negative number.
12. RATIO LAW: tok_per_ms = slo_throughput / latency of the slo config, in
    exact rationals, reported only for met models.
13. RANK LAW: met models are ranked by slo_throughput descending with
    COMPETITION ranks (ties share the best rank and the next rank skips).
14. CHAMPION LAW: the champion is the rank-1 model; a tie resolves to the
    lowest slo-config latency, then the model name ascending.
15. AXIS LAW: x is throughput, y is latency ascending, both padded 5% per
    side; a degenerate span gets +-0.5 then 5% of the new span.
16. SLO-VISIBLE LAW: the latency span always CONTAINS slo_ms, so the ceiling
    line is on the plot even when every config is slower than the budget.
17. PAINT LAW: dominated points paint first, frontier points after, the SLO
    line before both, and the slo config additionally carries a ring and a
    direct text label -- never colour alone.
18. TWIN LAW: every card mirrors its configs in a table row, and the
    cross-model summary table carries one row per model.
19. OFFLINE LAW: inline SVG and inline CSS only; no script, no external
    reference.
20. PRINT LAW: the @media print block inverts to white with its own ink set,
    and every print ink clears 4.5:1 on white.
21. ENVELOPE LAW: results.json carries everything; sources never enter HTML.
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

SCHEMA = "l3-portfolio/latency-throughput-frontier-card/v1"
PREFIX = "lt:"
DEFAULT_TITLE = "Latency/throughput frontier cards under a latency SLO"
DEFAULT_SLO_MS = 250.0

BG = "#0b0f14"
CARD = "#111820"
FG = "#e6edf3"
MUTED = "#9fb0c0"
GRID = "#30363d"
ACCENT = "#58a6ff"
GOOD = "#3fb950"
BAD = "#f85149"
DOM = "#8b949e"
SLO = "#d29922"

PRINT_BG = "#ffffff"
PRINT_FG = "#111111"
PRINT_MUTED = "#475569"
PRINT_ACCENT = "#0369a1"
PRINT_GOOD = "#15803d"
PRINT_BAD = "#be123c"
PRINT_DOM = "#64748b"
PRINT_SLO = "#92400e"

W, H = 360, 230
L, R, T, B = 56, 16, 18, 40
PLOTW = W - L - R
PLOTH = H - T - B

REQUIRED_COLUMNS = ("model", "config", "latency_ms", "throughput_tok_s")

LAWS = [
    "SCHEMA LAW: the envelope and the artefact both carry the schema id.",
    "RC LAW: rc 0 clean, rc 1 violation, rc 3 gate; every diagnostic goes to "
    "stderr with the lt: prefix and stdout stays pure.",
    "COLUMN LAW: the header must contain model, config, latency_ms and "
    "throughput_tok_s (case-insensitive, whitespace-stripped, extras allowed, "
    "duplicates rejected).",
    "ROW LAW: model and config are non-empty, the (model, config) pair is "
    "unique, and latency_ms and throughput_tok_s are finite floats > 0; a row "
    "missing a column is a violation, not a zero.",
    "MODEL LAW: at least 2 distinct models (lt:model_count) -- one model is "
    "not a comparison.",
    "ORDER LAW: models render in CSV first-appearance order and configs in "
    "CSV order inside each card; the drawn curve is the frontier sorted by "
    "latency ascending, because a curve is not a ranking.",
    "DOMINANCE LAW: within a model, A dominates B iff latency_A <= latency_B "
    "and throughput_A >= throughput_B with at least one strict, compared as "
    "EXACT RATIONALS.",
    "TIE LAW: identical coordinates never dominate each other; both stay on "
    "the frontier.",
    "SLO LAW: a config is within the SLO iff latency_ms <= slo_ms (inclusive); "
    "slo_throughput is the max throughput among a model's within-SLO configs, "
    "ties broken by the lowest latency then CSV order.",
    "UNMET LAW: a model with no within-SLO config reports slo_throughput, "
    "slo_config, headroom_ms and rank as None, and its card still renders.",
    "HEADROOM LAW: headroom_ms = slo_ms - latency of the slo config, so a "
    "config exactly at the budget reports 0 headroom rather than a negative "
    "number.",
    "RATIO LAW: tok_per_ms = slo_throughput / latency of the slo config, in "
    "exact rationals, reported only for met models.",
    "RANK LAW: met models are ranked by slo_throughput descending with "
    "COMPETITION ranks: ties share the best rank and the next rank skips.",
    "CHAMPION LAW: the champion is the rank-1 model; a tie resolves to the "
    "lowest slo-config latency, then the model name ascending.",
    "AXIS LAW: x is throughput and y is latency ascending, both padded 5% per "
    "side; a degenerate span gets +-0.5 and then 5% of the new span.",
    "SLO-VISIBLE LAW: the latency span always CONTAINS slo_ms, so the ceiling "
    "line is on the plot even when every config is slower than the budget.",
    "PAINT LAW: the SLO line paints before the points, dominated points paint "
    "before frontier points, and the slo config additionally carries a ring "
    "and a direct text label -- never colour alone.",
    "TWIN LAW: every card mirrors its configs in a table row and the "
    "cross-model summary table carries one row per model.",
    "OFFLINE LAW: inline SVG and inline CSS only; no script and no external "
    "reference, so the page opens from a local file with the network off.",
    "PRINT LAW: the @media print block inverts to white with its own ink set, "
    "and every print ink clears WCAG 4.5:1 on white.",
    "ENVELOPE LAW: results.json carries the runs, per-model frontier and SLO "
    "verdicts, the ranking, the findings, the laws and the sources; the "
    "sources never enter the artefact.",
]

SOURCES = [
    "https://evaltude.com/docs/learn/fund-latency/",
    "https://clickhouse.com/resources/engineering/llm-inference-latency",
    "https://blog.ecitis.org/inference-slos/",
    "https://www.digitalocean.com/blog/llm-inference-tradeoffs",
    "https://explainx.ai/blog/baseten-efficient-frontier-llm-inference-guide-2026",
    "https://arxiv.org/html/2609.17863",
]


class Violation(Exception):
    """Input contract broken (rc 1)."""


class Gate(Exception):
    """Nothing to compare (rc 3)."""


# --- colour -------------------------------------------------------------------

def _linear(channel: int) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(colour: str) -> float:
    h = colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def contrast_ratio(a: str, b: str) -> float:
    """WCAG 2.x contrast ratio between two #rrggbb colours."""
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# --- parsing ------------------------------------------------------------------

def _number(text: str, token: str, line: int) -> Fraction:
    raw = text.strip()
    if not raw or "/" in raw:
        raise Violation(f"{token} line {line}: {text!r}")
    try:
        probe = float(raw)
    except ValueError:
        raise Violation(f"{token} line {line}: {text!r}") from None
    if not math.isfinite(probe):
        raise Violation(f"{token} line {line}: {text!r}") from None
    try:
        return Fraction(raw)
    except (ValueError, ZeroDivisionError):
        raise Violation(f"{token} line {line}: {text!r}") from None


def parse_csv(path: str) -> list:
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise Violation(f"io {path}: {exc.strerror or exc}") from None
    rows = [r for r in csv.reader(io.StringIO(text, newline=""))
            if any(cell.strip() for cell in r)]
    if not rows:
        raise Violation("header_missing empty file")
    header = [cell.strip().lower() for cell in rows[0]]
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        raise Violation("header_missing " + ", ".join(missing))
    dupes = [c for c in REQUIRED_COLUMNS if header.count(c) > 1]
    if dupes:
        raise Violation("duplicate_column " + ", ".join(dupes))
    ix = {c: header.index(c) for c in REQUIRED_COLUMNS}
    width = len(header)

    runs: list = []
    seen: set = set()
    for line, raw in enumerate(rows[1:], start=2):
        if len(raw) < width:
            raise Violation(
                f"short_row line {line} has {len(raw)} of {width} columns")
        model = raw[ix["model"]].strip()
        config = raw[ix["config"]].strip()
        if not model:
            raise Violation(f"blank_model line {line}")
        if not config:
            raise Violation(f"blank_config line {line}")
        if (model, config) in seen:
            raise Violation(f"duplicate_run {model}/{config} line {line}")
        seen.add((model, config))
        latency = _number(raw[ix["latency_ms"]], "bad_latency", line)
        if latency <= 0:
            raise Violation(
                f"latency_not_positive {model}/{config}="
                f"{raw[ix['latency_ms']].strip()} line {line}")
        throughput = _number(raw[ix["throughput_tok_s"]], "bad_throughput", line)
        if throughput <= 0:
            raise Violation(
                f"throughput_not_positive {model}/{config}="
                f"{raw[ix['throughput_tok_s']].strip()} line {line}")
        runs.append({"model": model, "config": config, "latency": latency,
                     "throughput": throughput})
    models = {r["model"] for r in runs}
    if len(models) < 2:
        raise Violation(f"model_count {len(models)} (need >= 2)")
    return runs


# --- arithmetic ---------------------------------------------------------------

def _round(value: Fraction, digits: int = 6):
    return None if value is None else float(round(value, digits))


def dominates(a: dict, b: dict) -> bool:
    """True when run a dominates run b (lower latency, higher throughput)."""
    if a["latency"] == b["latency"] and a["throughput"] == b["throughput"]:
        return False
    return (a["latency"] <= b["latency"]
            and a["throughput"] >= b["throughput"])


def span(values, extra=()):
    """Padded axis span; a degenerate span gets +-0.5 then 5% padding."""
    vals = [Fraction(v) for v in values] + [Fraction(v) for v in extra]
    lo, hi = min(vals), max(vals)
    if lo == hi:
        lo -= Fraction(1, 2)
        hi += Fraction(1, 2)
    pad = (hi - lo) * Fraction(1, 20)
    return lo - pad, hi + pad


def analyse(runs: list, slo: Fraction) -> dict:
    models: dict = {}
    for run in runs:
        models.setdefault(run["model"], []).append(run)

    out = []
    for name, rows in models.items():
        configs = []
        for row in rows:
            dominated = any(dominates(other, row) for other in rows
                            if other is not row)
            within = row["latency"] <= slo
            configs.append({
                "config": row["config"],
                "latency_ms": _round(row["latency"]),
                "throughput_tok_s": _round(row["throughput"]),
                "on_frontier": not dominated,
                "within_slo": within,
                "_latency": row["latency"],
                "_throughput": row["throughput"],
            })
        met = [c for c in configs if c["within_slo"]]
        if met:
            best = max(met, key=lambda c: (c["_throughput"],
                                           -c["_latency"]))
            slo_thr = best["_throughput"]
            headroom = slo - best["_latency"]
            ratio = slo_thr / best["_latency"]
            slo_config = best["config"]
        else:
            best, slo_thr, headroom, ratio, slo_config = (None, None, None,
                                                          None, None)
        out.append({
            "model": name,
            "configs": configs,
            "n_configs": len(configs),
            "n_frontier": sum(1 for c in configs if c["on_frontier"]),
            "n_within_slo": len(met),
            "meets_slo": bool(met),
            "slo_config": slo_config,
            "slo_throughput": _round(slo_thr),
            "slo_latency_ms": None if best is None else _round(best["_latency"]),
            "headroom_ms": _round(headroom),
            "tok_per_ms": _round(ratio),
            "rank": None,
            "_slo_thr": slo_thr,
            "_slo_latency": None if best is None else best["_latency"],
        })

    met_models = [m for m in out if m["meets_slo"]]
    if not met_models:
        raise Gate(f"no_run_within_slo 0 of {len(runs)} runs at "
                   f"slo_ms={float(slo):g}")
    ordered = sorted(met_models, key=lambda m: -m["_slo_thr"])
    for position, model in enumerate(ordered, start=1):
        if position == 1 or model["_slo_thr"] != ordered[position - 2]["_slo_thr"]:
            model["rank"] = position
        else:
            model["rank"] = ordered[position - 2]["rank"]
    champion = min(ordered, key=lambda m: (m["rank"], m["_slo_latency"],
                                           m["model"]))

    findings = []
    if any(not c["on_frontier"] for m in out for c in m["configs"]):
        findings.append("dominated_configs_present")
    if any(not m["meets_slo"] for m in out):
        findings.append("unmet_models_present")
    if sum(1 for m in met_models if m["rank"] == 1) > 1:
        findings.append("champion_tie")

    return {"models": out, "champion": champion["model"], "findings": findings}


def build_envelope(runs: list, csv_path: str, slo: Fraction,
                   result: dict) -> dict:
    """Public envelope: the private exact-rational keys are dropped."""
    models = []
    for model in result["models"]:
        entry = {k: v for k, v in model.items() if not k.startswith("_")}
        entry["configs"] = [{k: v for k, v in c.items()
                             if not k.startswith("_")}
                            for c in model["configs"]]
        models.append(entry)
    return {
        "schema": SCHEMA,
        "csv": Path(csv_path).name,
        "slo_ms": float(slo),
        "n_runs": len(runs),
        "n_models": len(models),
        "models": models,
        "champion": result["champion"],
        "findings": result["findings"],
        "laws": LAWS,
        "sources": SOURCES,
    }


# --- rendering ----------------------------------------------------------------

def _esc(text) -> str:
    return html.escape(str(text), quote=True)


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _tick(value: Fraction) -> str:
    return f"{float(value):g}"


def nice_ticks(lo: Fraction, hi: Fraction, target: int = 4):
    """Round tick positions inside [lo, hi] on a 1/2/2.5/5 decade step.

    Ticks are derived from the padded span, so a padded axis never labels a
    gridline with a value like 259.167. Falls back to the span thirds when the
    span is too narrow to hold two round steps.
    """
    raw = float((hi - lo) / target)
    if raw <= 0 or not math.isfinite(raw):
        return [lo + (hi - lo) * Fraction(step, 3) for step in range(4)]
    magnitude = 10.0 ** math.floor(math.log10(raw))
    step = magnitude
    for mult in (1.0, 2.0, 2.5, 5.0, 10.0):
        step = magnitude * mult
        if step >= raw:
            break
    step_f = Fraction(f"{step:.10g}")
    first = (lo / step_f).__ceil__() * step_f
    ticks = []
    value = first
    while value <= hi:
        ticks.append(value)
        value += step_f
    if len(ticks) < 2:
        return [lo + (hi - lo) * Fraction(step, 3) for step in range(4)]
    return ticks


def render_card_svg(model: dict, slo: Fraction) -> str:
    configs = model["configs"]
    x_lo, x_hi = span([c["_throughput"] for c in configs])
    y_lo, y_hi = span([c["_latency"] for c in configs], extra=[slo])

    def px(value):
        return L + float((Fraction(value) - x_lo) / (x_hi - x_lo)) * PLOTW

    def py(value):
        return T + (1 - float((Fraction(value) - y_lo) / (y_hi - y_lo))) * PLOTH

    out = [
        f'<svg class="chart" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="latency against throughput for '
        f'{_esc(model["model"])}: {model["n_configs"]} configs, '
        f'{model["n_frontier"]} on the frontier, {model["n_within_slo"]} '
        f'within the {float(slo):g} ms budget">',
        f"<title>{_esc(model['model'])} — latency vs throughput</title>",
        "<desc>Each point is one config: throughput on the horizontal axis, "
        "latency on the vertical axis, lower latency is better. The "
        "horizontal line is the latency budget; points below it are within "
        "the budget.</desc>",
        f'<rect class="bg" x="0" y="0" width="{W}" height="{H}"/>',
    ]
    for xv in nice_ticks(x_lo, x_hi):
        out.append(f'<line class="grid" x1="{_fmt(px(xv))}" y1="{T}" '
                   f'x2="{_fmt(px(xv))}" y2="{T + PLOTH}"/>')
        out.append(f'<text class="tick" x="{_fmt(px(xv))}" '
                   f'y="{T + PLOTH + 16}" text-anchor="middle">'
                   f'{_tick(xv)}</text>')
    for yv in nice_ticks(y_lo, y_hi):
        out.append(f'<line class="grid" x1="{L}" y1="{_fmt(py(yv))}" '
                   f'x2="{L + PLOTW}" y2="{_fmt(py(yv))}"/>')
        out.append(f'<text class="tick" x="{L - 8}" y="{_fmt(py(yv) + 4)}" '
                   f'text-anchor="end">{_tick(yv)}</text>')
    out.append(f'<line class="axis" x1="{L}" y1="{T + PLOTH}" '
               f'x2="{L + PLOTW}" y2="{T + PLOTH}"/>')
    out.append(f'<line class="axis" x1="{L}" y1="{T}" x2="{L}" '
               f'y2="{T + PLOTH}"/>')
    out.append(f'<line class="slo" x1="{L}" y1="{_fmt(py(slo))}" '
               f'x2="{L + PLOTW}" y2="{_fmt(py(slo))}"/>')
    out.append(f'<text class="slo-label" x="{L + 4}" '
               f'y="{_fmt(py(slo) - 6)}" text-anchor="start">SLO '
               f'{float(slo):g} ms</text>')
    out.append(f'<text class="axis-title" x="{L + PLOTW / 2}" '
               f'y="{H - 6}" text-anchor="middle">throughput (tok/s)</text>')
    out.append(f'<text class="axis-title" x="14" y="{T + PLOTH / 2}" '
               f'text-anchor="middle" transform="rotate(-90 14 '
               f'{T + PLOTH / 2})">latency (ms)</text>')

    frontier = sorted((c for c in configs if c["on_frontier"]),
                      key=lambda c: c["_latency"])
    if len(frontier) >= 2:
        pts = " ".join(f'{_fmt(px(c["_throughput"]))},'
                       f'{_fmt(py(c["_latency"]))}' for c in frontier)
        out.append(f'<polyline class="curve" points="{pts}"/>')
    for c in configs:
        if not c["on_frontier"]:
            out.append(f'<circle class="pt dom" cx="{_fmt(px(c["_throughput"]))}" '
                       f'cy="{_fmt(py(c["_latency"]))}" r="4"><title>'
                       f'{_esc(c["config"])}: {c["latency_ms"]:g} ms, '
                       f'{c["throughput_tok_s"]:g} tok/s, dominated</title>'
                       f'</circle>')
    for c in configs:
        if c["on_frontier"]:
            out.append(f'<circle class="pt front" '
                       f'cx="{_fmt(px(c["_throughput"]))}" '
                       f'cy="{_fmt(py(c["_latency"]))}" r="4"><title>'
                       f'{_esc(c["config"])}: {c["latency_ms"]:g} ms, '
                       f'{c["throughput_tok_s"]:g} tok/s, on the frontier'
                       f'</title></circle>')
    if model["slo_config"] is not None:
        c = next(x for x in configs if x["config"] == model["slo_config"])
        cx, cy = px(c["_throughput"]), py(c["_latency"])
        out.append(f'<circle class="ring" cx="{_fmt(cx)}" cy="{_fmt(cy)}" '
                   f'r="8"/>')
        anchor = "start" if cx < L + PLOTW / 2 else "end"
        dx = 11 if anchor == "start" else -11
        out.append(f'<text class="pt-label" x="{_fmt(cx + dx)}" '
                   f'y="{_fmt(cy - 8)}" text-anchor="{anchor}">'
                   f'{_esc(c["config"])}</text>')
    out.append("</svg>")
    return "\n".join(out)


CSS = f"""
:root {{ color-scheme: dark; }}
body {{ background: {BG}; color: {FG}; font-family: system-ui, sans-serif;
       margin: 24px; line-height: 1.45; }}
h1 {{ font-size: 1.25rem; margin: 0 0 4px; }}
h2 {{ font-size: 1rem; margin: 0 0 2px; }}
p.caption {{ color: {MUTED}; margin: 0 0 16px; max-width: 900px; }}
.cards {{ display: flex; flex-wrap: wrap; gap: 16px; }}
article.card {{ background: {CARD}; border: 1px solid {GRID}; border-radius: 8px;
                padding: 14px; width: {W + 28}px; }}
p.verdict {{ margin: 0 0 8px; font-size: 0.9rem; }}
p.verdict .met {{ color: {GOOD}; font-weight: 600; }}
p.verdict .unmet {{ color: {BAD}; font-weight: 600; }}
p.verdict .champ {{ color: {ACCENT}; font-weight: 600; }}
svg.chart {{ display: block; max-width: 100%; height: auto; }}
svg .bg {{ fill: {CARD}; }}
svg .grid {{ stroke: {GRID}; stroke-width: 1; }}
svg .axis {{ stroke: {MUTED}; stroke-width: 1; }}
svg .slo {{ stroke: {SLO}; stroke-width: 1.5; stroke-dasharray: 5 4; }}
svg .slo-label {{ fill: {SLO}; font-size: 11px; font-weight: 600;
                  paint-order: stroke; stroke: {CARD}; stroke-width: 3; }}
svg .axis-title {{ fill: {FG}; font-size: 11px; font-weight: 600; }}
svg .tick {{ fill: {MUTED}; font-size: 10px; }}
svg .curve {{ fill: none; stroke: {MUTED}; stroke-width: 1.5;
              stroke-linejoin: round; }}
svg .pt.front {{ fill: {ACCENT}; }}
svg .pt.dom {{ fill: {DOM}; }}
svg .ring {{ fill: none; stroke: {GOOD}; stroke-width: 2; }}
svg .pt-label {{ fill: {FG}; font-size: 11px; font-weight: 600;
                 paint-order: stroke; stroke: {CARD}; stroke-width: 3; }}
table {{ border-collapse: collapse; margin: 10px 0; font-size: 0.82rem;
         width: 100%; }}
caption {{ text-align: left; color: {MUTED}; padding-bottom: 4px; }}
th, td {{ border: 1px solid {MUTED}; padding: 3px 8px; text-align: right; }}
th:first-child, td:first-child {{ text-align: left; }}
td.front {{ color: {ACCENT}; font-weight: 600; }}
td.dom {{ color: {MUTED}; }}
ol.laws li {{ color: {MUTED}; font-size: 0.85rem; margin-bottom: 4px; }}
footer {{ color: {MUTED}; font-size: 0.8rem; margin-top: 16px; }}
@media print {{
  body {{ background: {PRINT_BG}; color: {PRINT_FG}; }}
  article.card {{ background: {PRINT_BG}; border-color: {PRINT_MUTED}; }}
  p.caption, caption, ol.laws li, footer {{ color: {PRINT_MUTED}; }}
  p.verdict .met {{ color: {PRINT_GOOD}; }}
  p.verdict .unmet {{ color: {PRINT_BAD}; }}
  p.verdict .champ {{ color: {PRINT_ACCENT}; }}
  svg .bg {{ fill: {PRINT_BG}; }}
  svg .grid {{ stroke: {PRINT_DOM}; }}
  svg .axis {{ stroke: {PRINT_MUTED}; }}
  svg .slo {{ stroke: {PRINT_SLO}; }}
  svg .slo-label {{ fill: {PRINT_SLO}; stroke: {PRINT_BG}; }}
  svg .axis-title, svg .pt-label {{ fill: {PRINT_FG}; }}
  svg .pt-label {{ stroke: {PRINT_BG}; }}
  svg .tick {{ fill: {PRINT_MUTED}; }}
  svg .curve {{ stroke: {PRINT_MUTED}; }}
  svg .pt.front {{ fill: {PRINT_ACCENT}; }}
  svg .pt.dom {{ fill: {PRINT_DOM}; }}
  svg .ring {{ stroke: {PRINT_GOOD}; }}
  td.front {{ color: {PRINT_ACCENT}; }}
  td.dom {{ color: {PRINT_MUTED}; }}
  th, td {{ border-color: {PRINT_MUTED}; }}
}}
"""


def render(env: dict, models: list, title: str) -> str:
    """Render from the analysed models, whose geometry is exact rational."""
    slo = Fraction(str(env["slo_ms"]))
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<meta name="schema" content="{_esc(SCHEMA)}">',
        f"<title>{_esc(title)}</title>",
        f"<style>{CSS}</style>",
        "</head>",
        "<body>",
        f"<h1>{_esc(title)}</h1>",
        f'<p class="caption">{env["n_runs"]} runs across {env["n_models"]} '
        f'models under a {env["slo_ms"]:g} ms latency budget. Champion: '
        f'{_esc(env["champion"])}. A config is within the budget when its '
        f'latency is at or below {env["slo_ms"]:g} ms; a model\'s SLO '
        f'throughput is its best within-budget config.</p>',
        '<div class="cards">',
    ]
    for model in models:
        if model["meets_slo"]:
            verdict = (
                f'<span class="met">rank {model["rank"]}</span> — '
                f'{_esc(model["slo_config"])} at {model["slo_latency_ms"]:g} ms '
                f'reaches {model["slo_throughput"]:g} tok/s, headroom '
                f'{model["headroom_ms"]:g} ms, '
                f'{model["tok_per_ms"]:.4g} tok/ms')
            if model["model"] == env["champion"]:
                verdict += ' <span class="champ">champion</span>'
        else:
            verdict = ('<span class="unmet">unmet</span> — no config is within '
                       f'the {env["slo_ms"]:g} ms budget')
        parts.append('<article class="card">')
        parts.append(f'<h2>{_esc(model["model"])}</h2>')
        parts.append(f'<p class="verdict">{verdict}</p>')
        parts.append(render_card_svg(model, slo))
        parts.append("<table>")
        parts.append(f"<caption>{_esc(model['model'])}: "
                     f"{model['n_configs']} configs, "
                     f"{model['n_frontier']} on the frontier, "
                     f"{model['n_within_slo']} within the budget.</caption>")
        parts.append("<thead><tr><th>config</th><th>latency (ms)</th>"
                     "<th>throughput (tok/s)</th><th>frontier</th>"
                     "<th>within SLO</th></tr></thead><tbody>")
        for c in model["configs"]:
            cls = "front" if c["on_frontier"] else "dom"
            parts.append(
                f'<tr><td>{_esc(c["config"])}</td>'
                f'<td>{c["latency_ms"]:g}</td>'
                f'<td>{c["throughput_tok_s"]:g}</td>'
                f'<td class="{cls}">{"yes" if c["on_frontier"] else "no"}</td>'
                f'<td>{"yes" if c["within_slo"] else "no"}</td></tr>')
        parts.append("</tbody></table>")
        parts.append("</article>")
    parts.append("</div>")

    parts.append("<table>")
    parts.append(f"<caption>Cross-model summary at a {env['slo_ms']:g} ms "
                 f"budget, in CSV model order.</caption>")
    parts.append("<thead><tr><th>model</th><th>rank</th><th>SLO config</th>"
                 "<th>SLO throughput (tok/s)</th><th>headroom (ms)</th>"
                 "<th>tok per ms</th></tr></thead><tbody>")
    for model in env["models"]:
        if model["meets_slo"]:
            parts.append(
                f'<tr><td>{_esc(model["model"])}</td><td>{model["rank"]}</td>'
                f'<td>{_esc(model["slo_config"])}</td>'
                f'<td>{model["slo_throughput"]:g}</td>'
                f'<td>{model["headroom_ms"]:g}</td>'
                f'<td>{model["tok_per_ms"]:.4g}</td></tr>')
        else:
            parts.append(
                f'<tr><td>{_esc(model["model"])}</td><td>—</td><td>—</td>'
                f'<td>—</td><td>—</td><td>—</td></tr>')
    parts.append("</tbody></table>")
    if env["findings"]:
        parts.append('<p class="caption">Findings: '
                     + ", ".join(_esc(f) for f in env["findings"]) + "</p>")
    parts.append('<ol class="laws">')
    for law in env["laws"]:
        parts.append(f"<li>{_esc(law)}</li>")
    parts.append("</ol>")
    parts.append(f'<footer>schema {_esc(env["schema"])} · source '
                 f'{_esc(env["csv"])} · no external reference</footer>')
    parts.append("</body>")
    parts.append("</html>")
    return "\n".join(parts) + "\n"


# --- CLI ----------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="latency_throughput_frontier_card_html.py",
        description="Per-model latency/throughput frontier cards under a "
                    "latency SLO (CSV -> HTML).")
    ap.add_argument("csv_file")
    ap.add_argument("--out", default=None, help="write the HTML here")
    ap.add_argument("--results", default=None, help="write the envelope here")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--slo-ms", type=float, default=DEFAULT_SLO_MS,
                    help="latency budget in ms (default 250)")
    ap.add_argument("--check", default=None,
                    help="compare a rendered artefact with a fresh render")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope on stdout")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        if not math.isfinite(args.slo_ms) or args.slo_ms <= 0:
            raise Violation(f"bad_slo_ms {args.slo_ms} (need a finite value > 0)")
        slo = Fraction(str(args.slo_ms))
        runs = parse_csv(args.csv_file)
        result = analyse(runs, slo)
        env = build_envelope(runs, args.csv_file, slo, result)
        page = render(env, result["models"], args.title)
    except Violation as exc:
        print(f"{PREFIX}{exc}", file=sys.stderr)
        return 1
    except Gate as exc:
        print(f"{PREFIX}{exc}", file=sys.stderr)
        return 3

    if args.check:
        try:
            current = Path(args.check).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"{PREFIX}io {args.check}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 1
        if current == page:
            print(f"{PREFIX}check_ok {len(page.encode('utf-8'))} bytes",
                  file=sys.stderr)
            return 0
        print(f"{PREFIX}check_drift {args.check} differs from a fresh render",
              file=sys.stderr)
        return 1

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(page, encoding="utf-8")
    elif not args.json:
        sys.stdout.write(page)
    if args.results:
        Path(args.results).parent.mkdir(parents=True, exist_ok=True)
        Path(args.results).write_text(json.dumps(env, indent=2) + "\n",
                                      encoding="utf-8")
    if args.json:
        print(json.dumps(env, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
