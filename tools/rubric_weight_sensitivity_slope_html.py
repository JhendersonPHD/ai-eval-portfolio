#!/usr/bin/env python3
"""rubric_weight_sensitivity_slope_html.py -- rubric-weight sensitivity slope chart.

Long CSV ``model,criterion,score,weight_baseline,weight_alt`` -> a dark-theme
inline-SVG slope chart of model RANK SHIFTS between a baseline weight vector
and an alternative one, an HTML table twin of every slope, and a JSON envelope.

Pure stdlib, zero network, zero CDN, zero URLs in the artefact (research
sources live in the envelope only).

Laws (each pinned in tools/test_rubric_weight_sensitivity_slope_html.py):

 1. SCHEMA LAW: envelope and artefact carry the schema id.
 2. RC LAW: rc 0 clean, rc 1 violation, rc 3 gate; diagnostics go to stderr
    with the ``rw:`` prefix and stdout stays pure.
 3. ORDER LAW: models and criteria render in CSV first-appearance order.
 4. COUNT LAW: >= 2 models, full criterion coverage per model, no duplicate cell.
 5. WEIGHT LAW: per-criterion weights are constant inside a scenario, never
    negative, and each scenario's weight sum is > 0.
 6. SCALE LAW: composites use weights normalised to sum 1, so scaling one
    scenario's weights cannot move any composite or rank.
 7. ZERO-WEIGHT LAW: a criterion weighted 0 in a scenario is parsed and listed
    but cannot move that scenario's composite.
 8. COMPOSITE LAW: weighted mean of scores in exact rationals, reported to 4 dp.
 9. RANK LAW: competition ranks on the EXACT composite; tied models share the
    best rank and the next rank skips.
10. SHIFT LAW: shift = rank_baseline - rank_alt, positive = moved UP.
11. BAND LAW: improved / regressed / unchanged, always named in text.
12. GATE LAW: identical or proportional weight vectors gate at rc 3.
13. FINDING LAW: zero rank movement is reported as a finding, not an error.
14. TABLE-TWIN LAW: every slope line is mirrored by a table row.
15. OFFLINE LAW: inline SVG + inline CSS, no script, no external reference.
16. ENVELOPE LAW: results.json carries everything; sources never enter the HTML.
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

SCHEMA = "l3-portfolio/rubric-weight-sensitivity-slope/v1"
PREFIX = "rw:"
DEFAULT_TITLE = "Rubric-weight sensitivity — rank shifts under alternative weights"

BG = "#0b0f14"
FG = "#e6edf3"
MUTED = "#9fb0c0"
BAND_COLORS = {"improved": "#3fb950", "regressed": "#f85149",
               "unchanged": "#8b949e"}
MAX_LABEL = 19

LAWS = [
    "SCHEMA LAW: the envelope and the artefact both carry the schema id.",
    "RC LAW: rc 0 clean, rc 1 violation, rc 3 gate; every diagnostic goes to "
    "stderr with the rw: prefix and stdout stays pure (HTML, or JSON with "
    "--json).",
    "ORDER LAW: models and criteria render in CSV first-appearance order; "
    "nothing sorts.",
    "COUNT LAW: at least 2 models (rw:model_count, rc 1); every model must "
    "cover every criterion (rw:ragged_model); a repeated (model, criterion) "
    "cell is rw:duplicate_cell.",
    "WEIGHT LAW: a criterion's weight is constant across models within a "
    "scenario (rw:weight_inconsistent); weights are never negative "
    "(rw:negative_weight); each scenario's weight sum must be greater than 0 "
    "(rw:zero_weight_sum).",
    "SCALE LAW: composites use weights normalised to sum 1, so multiplying one "
    "scenario's weights by a constant cannot change any composite or rank.",
    "ZERO-WEIGHT LAW: a criterion weighted 0 in a scenario is still parsed and "
    "still listed, but its score cannot move that scenario's composite.",
    "COMPOSITE LAW: composite = sum over criteria of normalised_weight * "
    "score, computed as exact rationals and reported rounded to 4 decimals.",
    "RANK LAW: ranks are competition ranks on the exact composite; tied models "
    "share the best rank and the next rank skips. Rounded values are never "
    "compared.",
    "SHIFT LAW: shift = rank_baseline - rank_alt, so a positive shift is a move "
    "UP the leaderboard and rank 1 in the alternative scenario is that "
    "scenario's winner.",
    "BAND LAW: shift above 0 is improved, below 0 regressed, equal to 0 "
    "unchanged; the band is always named in text (class, table cell, legend), "
    "never colour-only.",
    "GATE LAW: identical or proportional weight vectors prove nothing "
    "(rw:no_sensitivity, rc 3); the tool exits 3 rather than draw a chart with "
    "no sensitivity in it.",
    "FINDING LAW: when no model changes rank the envelope carries the "
    "no_rank_movement finding, because a flat slope chart is a result, not an "
    "error.",
    "TABLE-TWIN LAW: every slope line is mirrored by a table row carrying both "
    "composites, both ranks, the delta, the shift and the band.",
    "OFFLINE LAW: inline SVG and inline CSS only; no script and no external "
    "reference, so the page opens from a local file with the network off.",
    "ENVELOPE LAW: results.json carries schema, counts, criteria, normalised "
    "weights, per-model composites, ranks, shifts, bands, findings, laws and "
    "sources; the sources never enter the artefact.",
]

SOURCES = [
    "https://www.mdpi.com/2078-2489/16/11/926",
    "https://arxiv.org/html/2610.21214",
    "https://arxiv.org/html/2607.29252v1",
    "https://aman.ai/primers/ai/LLM-as-a-judge/",
    "https://www.nature.com/articles/s41598-026-71999-w",
]

SCENARIOS = ("baseline", "alternative")
REQUIRED_COLUMNS = ("model", "criterion", "score", "weight_baseline",
                    "weight_alt")


class Violation(Exception):
    """Input contract broken (rc 1)."""


class Gate(Exception):
    """Nothing to prove (rc 3)."""


# --- colour -------------------------------------------------------------------

def _linear(channel: int) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(colour: str) -> float:
    h = colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (0.2126 * _linear(r) + 0.7152 * _linear(g)
            + 0.0722 * _linear(b))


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
        raise Violation(f"{token} line {line}: {text!r}")
    try:
        return Fraction(raw)
    except (ValueError, ZeroDivisionError):
        raise Violation(f"{token} line {line}: {text!r}") from None


def parse_csv(path: str) -> dict:
    """Read the long CSV and validate the input contract (rc 1 on failure)."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise Violation(f"io {path}: {exc.strerror or exc}") from None
    rows = [r for r in csv.reader(io.StringIO(text, newline=""))
            if any(cell.strip() for cell in r)]
    if not rows:
        raise Violation("header_missing empty file")
    header = [cell.strip() for cell in rows[0]]
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        raise Violation("header_missing " + ", ".join(missing))
    ix = {c: header.index(c) for c in REQUIRED_COLUMNS}
    width = len(header)

    cells: dict = {}
    models: list = []
    criteria: list = []
    weights = {s: {} for s in SCENARIOS}
    for line, raw in enumerate(rows[1:], start=2):
        if len(raw) < width:
            raise Violation(
                f"short_row line {line} has {len(raw)} of {width} columns")
        model = raw[ix["model"]].strip()
        criterion = raw[ix["criterion"]].strip()
        if not model:
            raise Violation(f"blank_model line {line}")
        if not criterion:
            raise Violation(f"blank_criterion line {line}")
        if (model, criterion) in cells:
            raise Violation(f"duplicate_cell {model}/{criterion} line {line}")
        score = _number(raw[ix["score"]], "bad_score", line)
        pair = (("baseline", raw[ix["weight_baseline"]]),
                ("alternative", raw[ix["weight_alt"]]))
        parsed_weights = {}
        for scenario, cell in pair:
            value = _number(cell, "bad_weight", line)
            if value < 0:
                raise Violation(
                    f"negative_weight {model}/{criterion} line {line}")
            parsed_weights[scenario] = value
            seen = weights[scenario].get(criterion)
            if seen is None:
                weights[scenario][criterion] = value
            elif seen != value:
                raise Violation(
                    f"weight_inconsistent {criterion} in {scenario} line {line}")
        cells[(model, criterion)] = (score, parsed_weights["baseline"],
                                    parsed_weights["alternative"])
        if model not in models:
            models.append(model)
        if criterion not in criteria:
            criteria.append(criterion)

    if len(models) < 2:
        raise Violation(f"model_count {len(models)} (need >= 2)")
    for model in models:
        for criterion in criteria:
            if (model, criterion) not in cells:
                raise Violation(
                    f"ragged_model {model} is missing criterion {criterion}")
    for scenario in SCENARIOS:
        if sum(weights[scenario].values(), Fraction(0)) == 0:
            raise Violation(f"zero_weight_sum {scenario}")
    return {"models": models, "criteria": criteria, "cells": cells,
            "weights": weights}


# --- arithmetic ---------------------------------------------------------------

def competition_rank(composites: dict, models: list) -> dict:
    """1-based competition ranks; ties share the best rank."""
    return {m: 1 + sum(1 for o in models if composites[o] > composites[m])
            for m in models}


def _round(value: Fraction, digits: int) -> float:
    return float(round(value, digits))


def compute(parsed: dict) -> dict:
    """Composites, ranks, shifts and bands for both scenarios."""
    models = parsed["models"]
    criteria = parsed["criteria"]
    cells = parsed["cells"]
    scenario = {}
    for name in SCENARIOS:
        weights = parsed["weights"][name]
        total = sum(weights.values(), Fraction(0))
        norm = {c: weights[c] / total for c in criteria}
        comp = {m: sum((norm[c] * cells[(m, c)][0] for c in criteria),
                       Fraction(0)) for m in models}
        scenario[name] = {"norm": norm, "composite": comp,
                          "rank": competition_rank(comp, models)}
    if all(scenario["baseline"]["norm"][c] == scenario["alternative"]["norm"][c]
           for c in criteria):
        raise Gate("no_sensitivity normalised weight vectors are identical")
    rows = []
    for m in models:
        base = scenario["baseline"]["composite"][m]
        alt = scenario["alternative"]["composite"][m]
        rank_base = scenario["baseline"]["rank"][m]
        rank_alt = scenario["alternative"]["rank"][m]
        shift = rank_base - rank_alt
        band = ("improved" if shift > 0 else
                "regressed" if shift < 0 else "unchanged")
        rows.append({
            "model": m,
            "composite_baseline": _round(base, 4),
            "composite_alt": _round(alt, 4),
            "delta_composite": _round(alt - base, 4),
            "rank_baseline": rank_base,
            "rank_alt": rank_alt,
            "shift": shift,
            "band": band,
        })
    return {"rows": rows,
            "norm": {n: scenario[n]["norm"] for n in SCENARIOS}}


def build_envelope(parsed: dict, csv_path: str, baseline_name: str,
                   alt_name: str) -> dict:
    result = compute(parsed)
    rows = result["rows"]
    max_shift = max(abs(r["shift"]) for r in rows)
    findings = ["no_rank_movement"] if max_shift == 0 else []
    return {
        "schema": SCHEMA,
        "csv": Path(csv_path).name,
        "n_models": len(parsed["models"]),
        "n_criteria": len(parsed["criteria"]),
        "criteria": parsed["criteria"],
        "scenarios": {
            "baseline": {
                "name": baseline_name,
                "weights_normalised": {
                    c: _round(result["norm"]["baseline"][c], 6)
                    for c in parsed["criteria"]},
            },
            "alternative": {
                "name": alt_name,
                "weights_normalised": {
                    c: _round(result["norm"]["alternative"][c], 6)
                    for c in parsed["criteria"]},
            },
        },
        "models": rows,
        "max_abs_shift": max_shift,
        "findings": findings,
        "laws": LAWS,
        "sources": SOURCES,
    }


# --- rendering ----------------------------------------------------------------

def _esc(text) -> str:
    return html.escape(str(text), quote=True)


def _label(name: str) -> str:
    return name if len(name) <= MAX_LABEL else name[:MAX_LABEL] + "…"


def _groups(models: list, ranks: dict) -> dict:
    groups: dict = {}
    for row in models:
        groups.setdefault(ranks[row["model"]], []).append(row["model"])
    return groups


def _positions(models: list, ranks: dict, groups: dict, top: int, step: int,
               gap: int) -> dict:
    out = {}
    for rank, members in groups.items():
        for k, name in enumerate(members):
            out[name] = top + (rank - 1) * step + k * gap
    return out


def render_svg(env: dict) -> str:
    rows = env["models"]
    n = len(rows)
    left, right = 280, 620
    top, step, gap = 84, 56, 12
    ranks_b = {r["model"]: r["rank_baseline"] for r in rows}
    ranks_a = {r["model"]: r["rank_alt"] for r in rows}
    gb, ga = _groups(rows, ranks_b), _groups(rows, ranks_a)
    max_group = max(len(g) for g in list(gb.values()) + list(ga.values()))
    bottom = top + (n - 1) * step + gap * (max_group - 1)
    height = bottom + 48
    yb = _positions(rows, ranks_b, gb, top, step, gap)
    ya = _positions(rows, ranks_a, ga, top, step, gap)
    base_name = _esc(env["scenarios"]["baseline"]["name"])
    alt_name = _esc(env["scenarios"]["alternative"]["name"])
    out = [
        f'<svg class="chart" viewBox="0 0 900 {height}" width="900" '
        f'height="{height}" role="img" aria-label="slope chart of model rank '
        f'shifts between {base_name} and {alt_name}">',
        f'<rect class="bg" x="0" y="0" width="900" height="{height}"/>',
        f'<text class="axis-title" x="{left}" y="44" '
        f'text-anchor="middle">{base_name}</text>',
        f'<text class="axis-title" x="{right}" y="44" '
        f'text-anchor="middle">{alt_name}</text>',
        f'<line class="axis" x1="{left}" y1="{top - 24}" x2="{left}" '
        f'y2="{bottom + 16}"/>',
        f'<line class="axis" x1="{right}" y1="{top - 24}" x2="{right}" '
        f'y2="{bottom + 16}"/>',
    ]
    for rank in sorted(set(ranks_b.values()) | set(ranks_a.values())):
        y = top + (rank - 1) * step
        out.append(f'<text class="tick" x="{left - 8}" y="{y + 4}" '
                   f'text-anchor="end">{rank}</text>')
        out.append(f'<text class="tick" x="{right + 8}" y="{y + 4}" '
                   f'text-anchor="start">{rank}</text>')
    for row in rows:
        name = row["model"]
        band = row["band"]
        label = _esc(_label(name))
        out.append(f'<line class="slope {band}" x1="{left}" y1="{yb[name]}" '
                   f'x2="{right}" y2="{ya[name]}"/>')
        out.append(f'<circle class="dot {band}" cx="{left}" cy="{yb[name]}" '
                   f'r="5"/>')
        out.append(f'<circle class="dot {band}" cx="{right}" cy="{ya[name]}" '
                   f'r="5"/>')
        out.append(f'<text class="label {band}" x="{left - 40}" '
                   f'y="{yb[name] + 4}" text-anchor="end">{label}</text>')
        out.append(f'<text class="label {band}" x="{right + 40}" '
                   f'y="{ya[name] + 4}" text-anchor="start">{label}</text>')
    out.append("</svg>")
    return "\n".join(out)


CSS = f"""
:root {{ color-scheme: dark; }}
body {{ background: {BG}; color: {FG}; font-family: system-ui, sans-serif;
       margin: 24px; line-height: 1.45; }}
h1 {{ font-size: 1.25rem; margin: 0 0 4px; }}
p.caption {{ color: {MUTED}; margin: 0 0 16px; max-width: 900px; }}
svg.chart {{ display: block; max-width: 100%; height: auto; }}
svg .bg {{ fill: {BG}; }}
svg .axis {{ stroke: {MUTED}; stroke-width: 1; }}
svg .axis-title {{ fill: {FG}; font-size: 14px; font-weight: 600; }}
svg .tick {{ fill: {MUTED}; font-size: 12px; }}
svg .slope {{ stroke-width: 2.5; fill: none; }}
svg .dot {{ stroke: {BG}; stroke-width: 1.5; }}
svg .label {{ font-size: 13px; }}
.improved {{ stroke: {BAND_COLORS['improved']}; fill: {BAND_COLORS['improved']}; }}
.regressed {{ stroke: {BAND_COLORS['regressed']}; fill: {BAND_COLORS['regressed']}; }}
.unchanged {{ stroke: {BAND_COLORS['unchanged']}; fill: {BAND_COLORS['unchanged']}; }}
p.legend span {{ margin-right: 18px; font-size: 0.9rem; }}
p.legend .swatch {{ display: inline-block; width: 22px; height: 4px;
                    margin-right: 6px; vertical-align: middle; }}
table {{ border-collapse: collapse; margin: 16px 0; font-size: 0.9rem; }}
caption {{ text-align: left; color: {MUTED}; padding-bottom: 6px; }}
th, td {{ border: 1px solid {MUTED}; padding: 4px 10px; text-align: right; }}
th:first-child, td:first-child {{ text-align: left; }}
td.improved, td.regressed, td.unchanged {{ font-weight: 600; }}
ol.laws li {{ color: {MUTED}; font-size: 0.85rem; margin-bottom: 4px; }}
footer {{ color: {MUTED}; font-size: 0.8rem; margin-top: 16px; }}
"""


def render(env: dict, title: str) -> str:
    base_name = _esc(env["scenarios"]["baseline"]["name"])
    alt_name = _esc(env["scenarios"]["alternative"]["name"])
    crit = ", ".join(_esc(c) for c in env["criteria"])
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
        f'<p class="caption">Rank of {env["n_models"]} models on '
        f'{env["n_criteria"]} criteria ({crit}) under two weight vectors. '
        f'Left column: {base_name}; right column: {alt_name}. A line that '
        f'rises means the model climbs the leaderboard under the alternative '
        f'weights. Largest rank move: {env["max_abs_shift"]}.</p>',
        render_svg(env),
        '<p class="legend">'
        '<span><span class="swatch improved"></span>improved</span>'
        '<span><span class="swatch regressed"></span>regressed</span>'
        '<span><span class="swatch unchanged"></span>unchanged</span></p>',
        "<table>",
        f"<caption>Table twin of the slope chart: {base_name} vs {alt_name}."
        f"</caption>",
        "<thead>",
        f"<tr><th>model</th><th>{base_name} composite</th><th>rank</th>"
        f"<th>{alt_name} composite</th><th>rank</th><th>delta composite</th>"
        f"<th>shift</th><th>band</th></tr>",
        "</thead>",
        "<tbody>",
    ]
    for row in env["models"]:
        parts.append(
            f'<tr><td>{_esc(row["model"])}</td>'
            f'<td>{row["composite_baseline"]:.4f}</td>'
            f'<td>{row["rank_baseline"]}</td>'
            f'<td>{row["composite_alt"]:.4f}</td>'
            f'<td>{row["rank_alt"]}</td>'
            f'<td>{row["delta_composite"]:+.4f}</td>'
            f'<td>{row["shift"]:+d}</td>'
            f'<td class="{row["band"]}">{row["band"]}</td></tr>')
    parts.append("</tbody>")
    parts.append("</table>")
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
        prog="rubric_weight_sensitivity_slope_html.py",
        description="Rubric-weight sensitivity slope chart (CSV -> HTML/SVG).")
    ap.add_argument("csv_file")
    ap.add_argument("--out", default=None, help="write the HTML here")
    ap.add_argument("--results", default=None, help="write the envelope here")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--check", default=None,
                    help="compare a rendered artefact with a fresh render")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope on stdout")
    ap.add_argument("--baseline-name", default="baseline")
    ap.add_argument("--alt-name", default="alternative")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        parsed = parse_csv(args.csv_file)
        env = build_envelope(parsed, args.csv_file, args.baseline_name,
                             args.alt_name)
        page = render(env, args.title)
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
        Path(args.out).write_text(page, encoding="utf-8")
    elif not args.json:
        sys.stdout.write(page)
    if args.results:
        Path(args.results).write_text(json.dumps(env, indent=2) + "\n",
                                      encoding="utf-8")
    if args.json:
        print(json.dumps(env, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
