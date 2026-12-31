#!/usr/bin/env python3
"""Multi-turn conversation degradation sparkline.

Standalone, offline, deterministic (no clock, no RNG, stdlib-only). Renders
per-turn accuracy for several synthetic models across a turn-1..turn-10
conversation as a dark-theme inline SVG line chart with DIRECT END LABELS,
plus a self-contained HTML page carrying a real data table and accessible
per-model show/hide toggles.

Design laws
-----------
1. The fixture is SYNTHETIC and declared as such in the envelope, the page and
   the pins. It is a demonstration of the drift shape, not a measurement of
   any model, guardrail or product.
2. Accuracy is DERIVED, never typed in: acc[m][t] = correct[m][t] / total[m][t].
   A turn whose total is not positive is an error, never a silent 0.0.
3. Degradation (drift) of a model = acc[m][turn 1] - acc[m][turn 10]: the
   ENDPOINT-TO-ENDPOINT change. It is NOT (first - minimum). A model can dip
   and recover, so its worst turn can be interior; both quantities are
   reported so the difference is visible instead of hidden behind one number.
4. steepest_degradation = argmax drift; flattest = argmin drift. The ranking
   is derived from the fixture, never hand-ordered.
5. DIRECT END LABELS: every line is labelled at its own turn-10 vertex with
   the model name and its final accuracy, so the reader never crosses a legend
   to attribute a line. The end label sits exactly at the line's last point.
6. Every painted text colour is measured against the dark background and the
   tool REFUSES to emit below 4.5:1 (SC 1.4.3); every line stroke and the axis
   rules are measured and refused below 3:1 (SC 1.4.11, non-text).
7. The page carries ZERO absolute URLs. The SVG is inline, and inline SVG in
   an HTML5 document is parsed into the SVG namespace without an ``xmlns``
   attribute, so not even the namespace URI appears.
8. The figure's numbers are duplicated as a real ``<table>`` text alternative,
   with the raw correct/total counts and the drift column.
9. Per-model toggles are real ``<button type="button">`` elements carrying
   ``aria-pressed``, grouped in ``role="group"``, controlling the chart via
   ``aria-controls``, and announcing the visible-model count through a
   ``role="status"`` live region. They are revealed by the inline script, so a
   no-JS reader gets the complete chart and never a dead control.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

SCHEMA = "l3-portfolio/turn-degradation/v1"
RUN_DIR = Path(__file__).resolve().parent.parent / "runs" / "turn-degradation-sparkline"

# --- palette (Obsidian graphite, dark theme — as the sibling tools) ---------
BG = "#0b0f15"
PANEL = "#141b24"
BORDER = "#5c6e88"        # axis rules / card edges: >= 3:1 vs BG (SC 1.4.11)
GRID = "#243040"          # faint gridlines: decorative, never the message
TEXT_LIGHT = "#eef2f8"
MUTED = "#b9c5d8"         # axis + caption text: >= 4.5:1 vs BG
FOCUS = "#f7b955"
AA = 4.5
NON_TEXT = 3.0

FONT_STACK = ("system-ui,-apple-system,'Segoe UI',Inter,Roboto,"
              "'Helvetica Neue',Arial,sans-serif")

# --- fixture ---------------------------------------------------------------
TURNS: Tuple[int, ...] = tuple(range(1, 11))   # turn 1 .. turn 10
TURN_TOTAL = 50                                # items judged at every turn

MODELS: Tuple[Dict[str, str], ...] = (
    {"id": "steady", "label": "Steady", "color": "#4cc9f0"},
    {"id": "gradual", "label": "Gradual decay", "color": "#f4a261"},
    {"id": "cliff", "label": "Post-turn-6 cliff", "color": "#ef476f"},
    {"id": "recovering", "label": "Dip and recover", "color": "#80ed99"},
)
MODEL_IDS: Tuple[str, ...] = tuple(m["id"] for m in MODELS)
MODEL_LABELS: Dict[str, str] = {m["id"]: m["label"] for m in MODELS}
MODEL_COLORS: Dict[str, str] = {m["id"]: m["color"] for m in MODELS}

# correct[m][t] out of TURN_TOTAL, indexed by turn position (turn 1 first).
# Authored so the four models exercise four distinct drift shapes:
#   steady     — flattest, monotone, minimum at turn 10
#   gradual    — monotone decline, minimum at turn 10
#   cliff      — steepest, sharp interior collapse, minimum at turn 10
#   recovering — dip THEN recover: its minimum is INTERIOR (turn 5), so
#                first_minus_min (40 pts) > drift (18 pts)
CORRECT: Dict[str, Tuple[int, ...]] = {
    "steady":     (50, 49, 48, 48, 47, 47, 46, 46, 45, 44),
    "gradual":    (47, 45, 44, 42, 40, 38, 36, 34, 33, 31),
    "cliff":      (46, 45, 45, 44, 43, 42, 20, 14, 12, 10),
    "recovering": (44, 40, 33, 28, 24, 26, 30, 33, 34, 35),
}
TOTALS: Dict[str, Tuple[int, ...]] = {
    mid: (TURN_TOTAL,) * len(TURNS) for mid in MODEL_IDS
}

FIXTURE_NOTE = (
    "Synthetic demonstration fixture. The per-turn correct counts are authored "
    "to exercise four distinct drift shapes (flat, monotone, interior cliff, "
    "dip-and-recover); they are not measurements of any model, guardrail or "
    "product."
)


# --- colour + contrast -----------------------------------------------------
def _esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&apos;"))


def _hex_to_rgb(value: str) -> Tuple[int, int, int]:
    s = value.lstrip("#")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_lum(hex_color: str) -> float:
    r, g, b = (v / 255.0 for v in _hex_to_rgb(hex_color))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def wcag_ratio(fg: str, bg: str) -> float:
    a, b = rel_lum(fg), rel_lum(bg)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


# --- fixture validation ----------------------------------------------------
def validate_fixture() -> None:
    """Structural invariants; raises ValueError naming the first violation."""
    if len(set(MODEL_IDS)) != len(MODEL_IDS):
        raise ValueError("duplicate model id")
    if set(CORRECT) != set(MODEL_IDS):
        raise ValueError("CORRECT must cover exactly the declared models")
    if set(TOTALS) != set(MODEL_IDS):
        raise ValueError("TOTALS must cover exactly the declared models")
    for mid in MODEL_IDS:
        if len(CORRECT[mid]) != len(TURNS):
            raise ValueError(f"{mid}: must have one accuracy per turn {TURNS}")
        if len(TOTALS[mid]) != len(TURNS):
            raise ValueError(f"{mid}: totals length != number of turns")
        for i, turn in enumerate(TURNS):
            correct = CORRECT[mid][i]
            total = TOTALS[mid][i]
            if not isinstance(correct, int) or correct < 0:
                raise ValueError(
                    f"{mid} turn {turn}: correct must be a non-negative int")
            if total <= 0:
                raise ValueError(f"{mid} turn {turn}: total must be positive")
            if correct > total:
                raise ValueError(
                    f"{mid} turn {turn}: correct ({correct}) > total ({total})")
        color = MODEL_COLORS[mid]
        if not (isinstance(color, str) and color.startswith("#")
                and len(color) == 7):
            raise ValueError(f"{mid}: colour must be #rrggbb, got {color!r}")


# --- maths -----------------------------------------------------------------
def accuracy(mid: str, turn: int) -> float:
    """acc = correct / total for one (model, turn). total <= 0 is an error."""
    i = TURNS.index(turn)
    total = TOTALS[mid][i]
    if total <= 0:
        raise ValueError("total must be positive")
    return CORRECT[mid][i] / total


def accuracy_curve(mid: str) -> List[float]:
    """The full turn-1..turn-10 accuracy curve, ordered by turn."""
    return [accuracy(mid, t) for t in TURNS]


def drift(mid: str) -> float:
    """Endpoint-to-endpoint degradation: acc[turn 1] - acc[turn 10] (fraction).
    Positive = accuracy was lost over the conversation."""
    curve = accuracy_curve(mid)
    return curve[0] - curve[-1]


def drift_points(mid: str) -> float:
    return drift(mid) * 100.0


def first_minus_min(mid: str) -> float:
    """acc[turn 1] - min(accuracy over turns) (fraction). Equals drift only
    when the minimum is at turn 10; exceeds it for a dip-and-recover model."""
    curve = accuracy_curve(mid)
    return curve[0] - min(curve)


def worst_turn(mid: str) -> int:
    """The turn with the LOWEST accuracy (ties resolve to the earliest)."""
    curve = accuracy_curve(mid)
    return TURNS[curve.index(min(curve))]


def pts(value: float) -> str:
    """Percentage-point text; trims a whole .0 (72.0 -> '72')."""
    return f"{value:.1f}" if abs(value - round(value)) > 1e-9 else f"{round(value):.0f}"


def pct(value: float) -> str:
    """Accuracy percentage text. Never a bare 0 % of nothing."""
    whole = value * 100.0
    return f"{whole:.0f}%" if abs(whole - round(whole)) < 1e-9 else f"{whole:.1f}%"


# --- envelope --------------------------------------------------------------
def contrast_evidence() -> Dict[str, object]:
    """Measured ratios the render gate enforces, for the envelope + pins."""
    model_ratios = {mid: round(wcag_ratio(MODEL_COLORS[mid], BG), 3)
                    for mid in MODEL_IDS}
    return {
        "model_color_vs_bg": model_ratios,
        "min_model_color_ratio": min(model_ratios.values()),
        "axis_text_vs_bg": round(wcag_ratio(MUTED, BG), 3),
        "border_vs_bg": round(wcag_ratio(BORDER, BG), 3),
        "text_light_vs_bg": round(wcag_ratio(TEXT_LIGHT, BG), 3),
        "threshold_text": AA,
        "threshold_non_text": NON_TEXT,
    }


def build_summary() -> Dict[str, object]:
    validate_fixture()
    acc = {mid: {str(t): accuracy(mid, t) for t in TURNS} for mid in MODEL_IDS}
    drifts = {mid: drift(mid) for mid in MODEL_IDS}
    drift_pts = {mid: round(drifts[mid] * 100.0, 6) for mid in MODEL_IDS}
    fmm = {mid: round(first_minus_min(mid) * 100.0, 6) for mid in MODEL_IDS}
    worst = {mid: worst_turn(mid) for mid in MODEL_IDS}
    ranking = sorted(MODEL_IDS, key=lambda m: (-drifts[m], m))
    steepest = ranking[0]
    flattest = ranking[-1]
    interior_min = [mid for mid in MODEL_IDS if worst[mid] != TURNS[-1]]
    return {
        "schema": SCHEMA,
        "source": "synthetic",
        "fixture_note": FIXTURE_NOTE,
        "turns": list(TURNS),
        "turn_total": TURN_TOTAL,
        "models": [dict(m) for m in MODELS],
        "model_ids": list(MODEL_IDS),
        "model_labels": dict(MODEL_LABELS),
        "model_colors": dict(MODEL_COLORS),
        "accuracy": acc,
        "correct_counts": {mid: list(CORRECT[mid]) for mid in MODEL_IDS},
        "totals": {mid: list(TOTALS[mid]) for mid in MODEL_IDS},
        "drift_points": drift_pts,
        "first_minus_min_points": fmm,
        "worst_turn": worst,
        "interior_minimum_models": interior_min,
        "drift_ranking": ranking,
        "steepest_degradation": steepest,
        "flattest": flattest,
        "contrast": contrast_evidence(),
        "laws": [
            "the fixture is SYNTHETIC and authored; it demonstrates the drift shape and measures no model, guardrail or product",
            "accuracy is derived as correct / total per (model, turn); a turn whose total is not positive is an error, never a silent 0.0",
            "degradation (drift) = acc[turn 1] - acc[turn 10], the endpoint-to-endpoint change; it is NOT first minus minimum",
            "a dip-and-recover model has an INTERIOR worst turn, so first_minus_min exceeds drift; both are reported",
            "steepest_degradation = argmax drift and flattest = argmin drift, derived from the fixture and never hand-ordered",
            "every line carries a DIRECT END LABEL at its own turn-10 vertex (model name + final accuracy), so no legend cross-reference is needed",
            "every painted text colour is measured against the dark background and the tool refuses to emit below 4.5:1 (SC 1.4.3); line strokes and axis rules are refused below 3:1 (SC 1.4.11)",
            "the page carries zero absolute URLs: the SVG is inline and needs no xmlns in an HTML5 document",
        ],
    }


# --- SVG -------------------------------------------------------------------
PAD = 16
LEFT = 58            # y-axis accuracy labels
TOP = 56             # chart headroom
RIGHT = 210          # direct end labels live here
BOTTOM = 54          # x-axis turn labels + caption
PLOT_W = 620
PLOT_H = 360
N_TURNS = len(TURNS)
STEP_X = PLOT_W / (N_TURNS - 1)
Y_TICKS: Tuple[float, ...] = (0.0, 0.25, 0.5, 0.75, 1.0)
END_DX = 12          # end-label x offset past the last vertex
AXIS_FS = 12
TURN_FS = 11
END_FS = 12
CAPTION_FS = 11


def _x_of(turn: int) -> float:
    return PAD + LEFT + (turn - 1) * STEP_X


def _y_of(acc: float) -> float:
    """acc 0..1 -> y; 1.0 (100%) at the top, 0.0 at the axis."""
    return PAD + TOP + PLOT_H - acc * PLOT_H


def svg_size(summary: Dict[str, object]) -> Tuple[int, int]:
    width = PAD + LEFT + PLOT_W + RIGHT + PAD
    height = PAD + TOP + PLOT_H + BOTTOM + PAD
    return width, height


def render_svg(summary: Dict[str, object]) -> str:
    """Inline SVG line chart with direct end labels. No xmlns: an inline <svg>
    in an HTML5 document is already in the SVG namespace, and omitting it keeps
    the page at zero absolute URLs."""
    width, height = svg_size(summary)
    turns: List[int] = summary["turns"]  # type: ignore[assignment]
    model_ids: List[str] = summary["model_ids"]  # type: ignore[assignment]
    labels: Dict[str, str] = summary["model_labels"]  # type: ignore[assignment]
    colors: Dict[str, str] = summary["model_colors"]  # type: ignore[assignment]
    acc: Dict[str, Dict[str, float]] = summary["accuracy"]  # type: ignore[assignment]

    out: List[str] = []
    out.append(f'<svg viewBox="0 0 {width} {height}" width="{width}" '
               f'height="{height}" role="img" aria-labelledby="spark-title '
               f'spark-desc">')
    out.append('<title id="spark-title">Multi-turn accuracy degradation, '
               'turn 1 to turn 10</title>')
    out.append(f'<desc id="spark-desc">Accuracy of {len(model_ids)} synthetic '
               f'models across a {len(turns)}-turn conversation. Each line is '
               f'labelled directly at its own turn-{turns[-1]} point with the '
               f'model name and its final accuracy, so no legend is needed. '
               f'The same numbers, with raw counts and the drift column, are '
               f'in the data table below the figure.</desc>')
    out.append(f'<rect width="{width}" height="{height}" fill="{BG}"/>')

    # y-axis gridlines + tick labels
    for tick in Y_TICKS:
        y = _y_of(tick)
        out.append(f'<line x1="{PAD + LEFT}" y1="{y:.1f}" x2="{PAD + LEFT + PLOT_W}" '
                   f'y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{PAD + LEFT - 8}" y="{y + 4:.1f}" '
                   f'font-family="{FONT_STACK}" font-size="{AXIS_FS}" '
                   f'text-anchor="end" fill="{MUTED}">{pct(tick)}</text>')

    # axis rules (non-text, >= 3:1)
    if wcag_ratio(BORDER, BG) < NON_TEXT:
        raise ValueError(f"axis rule contrast {wcag_ratio(BORDER, BG):.3f}:1 "
                         f"< {NON_TEXT}:1 on {BG}")
    out.append(f'<line x1="{PAD + LEFT}" y1="{PAD + TOP}" '
               f'x2="{PAD + LEFT}" y2="{PAD + TOP + PLOT_H}" '
               f'stroke="{BORDER}" stroke-width="1"/>')
    out.append(f'<line x1="{PAD + LEFT}" y1="{PAD + TOP + PLOT_H}" '
               f'x2="{PAD + LEFT + PLOT_W}" y2="{PAD + TOP + PLOT_H}" '
               f'stroke="{BORDER}" stroke-width="1"/>')

    # x-axis turn labels + caption
    for turn in turns:
        x = _x_of(turn)
        out.append(f'<text x="{x:.1f}" y="{PAD + TOP + PLOT_H + 18:.1f}" '
                   f'font-family="{FONT_STACK}" font-size="{TURN_FS}" '
                   f'text-anchor="middle" fill="{MUTED}">T{turn}</text>')
    cap_x = PAD + LEFT + PLOT_W / 2
    out.append(f'<text x="{cap_x:.1f}" y="{PAD + TOP + PLOT_H + 38:.1f}" '
               f'font-family="{FONT_STACK}" font-size="{CAPTION_FS}" '
               f'text-anchor="middle" fill="{MUTED}">conversation turn</text>')
    out.append(f'<text x="{PAD + LEFT - 8}" y="{PAD + TOP - 14:.1f}" '
               f'font-family="{FONT_STACK}" font-size="{CAPTION_FS}" '
               f'text-anchor="end" fill="{MUTED}">accuracy</text>')

    # one line per model: polyline + vertices + DIRECT END LABEL
    for mid in model_ids:
        color = colors[mid]
        label = labels[mid]
        curve = [acc[mid][str(t)] for t in turns]
        last_acc = curve[-1]
        # non-text gate on the stroke
        stroke_ratio = wcag_ratio(color, BG)
        if stroke_ratio < NON_TEXT:
            raise ValueError(
                f"{mid}: line stroke contrast {stroke_ratio:.3f}:1 < "
                f"{NON_TEXT}:1 on {BG}")
        # text gate on the end label (painted in the model colour on BG)
        if stroke_ratio < AA:
            raise ValueError(
                f"{mid}: end-label contrast {stroke_ratio:.3f}:1 < {AA}:1 "
                f"on {BG}")

        points = " ".join(f"{_x_of(t):.1f},{_y_of(a):.1f}"
                          for t, a in zip(turns, curve))
        out.append(f'<g data-model="{mid}">')
        out.append(f'<title>{_esc(label)}: {pct(curve[0])} at turn {turns[0]} '
                   f'to {pct(last_acc)} at turn {turns[-1]} '
                   f'({pts(drift_points_from(curve))} pt drift over the '
                   f'conversation)</title>')
        out.append(f'<polyline points="{points}" fill="none" stroke="{color}" '
                   f'stroke-width="2.5" stroke-linejoin="round" '
                   f'stroke-linecap="round"/>')
        for t, a in zip(turns, curve):
            out.append(f'<circle data-vertex="{mid}" cx="{_x_of(t):.1f}" '
                       f'cy="{_y_of(a):.1f}" r="3" fill="{color}"/>')
        # direct end label at the line's own turn-10 vertex
        ex = _x_of(turns[-1]) + END_DX
        ey = _y_of(last_acc)
        out.append(f'<text data-endlabel="{mid}" x="{ex:.1f}" '
                   f'y="{ey + 4:.1f}" font-family="{FONT_STACK}" '
                   f'font-size="{END_FS}" font-weight="600" '
                   f'text-anchor="start" fill="{color}">{_esc(label)} · '
                   f'{pct(last_acc)}</text>')
        out.append('</g>')

    out.append('</svg>')
    return "\n".join(out)


def drift_points_from(curve: Sequence[float]) -> float:
    """Endpoint-to-endpoint drift in percentage points from an ordered curve."""
    return (curve[0] - curve[-1]) * 100.0


# --- HTML ------------------------------------------------------------------
def render_html(summary: Dict[str, object], svg: str) -> str:
    turns: List[int] = summary["turns"]  # type: ignore[assignment]
    model_ids: List[str] = summary["model_ids"]  # type: ignore[assignment]
    labels: Dict[str, str] = summary["model_labels"]  # type: ignore[assignment]
    colors: Dict[str, str] = summary["model_colors"]  # type: ignore[assignment]
    acc: Dict[str, Dict[str, float]] = summary["accuracy"]  # type: ignore[assignment]
    correct: Dict[str, List[int]] = summary["correct_counts"]  # type: ignore[assignment]
    totals: Dict[str, List[int]] = summary["totals"]  # type: ignore[assignment]
    drift_pts: Dict[str, float] = summary["drift_points"]  # type: ignore[assignment]
    fmm_pts: Dict[str, float] = summary["first_minus_min_points"]  # type: ignore[assignment]
    worst: Dict[str, int] = summary["worst_turn"]  # type: ignore[assignment]
    interior: List[str] = summary["interior_minimum_models"]  # type: ignore[assignment]

    toggles = "".join(
        f'<button type="button" class="toggle" data-toggle-model="{mid}" '
        f'aria-pressed="true" aria-controls="spark-region" '
        f'style="--swatch:{colors[mid]}">{_esc(labels[mid])}</button>'
        for mid in model_ids)

    head_cells = "".join(f'<th scope="col">Turn {t}</th>' for t in turns)
    head_cells += '<th scope="col">Drift (pts)</th>'
    body_rows: List[str] = []
    for mid in model_ids:
        cells = "".join(
            f'<td>{pct(acc[mid][str(t)])} '
            f'<span class="n">({correct[mid][i]}/{totals[mid][i]})</span></td>'
            for i, t in enumerate(turns))
        body_rows.append(
            f'<tr data-model="{mid}"><th scope="row">'
            f'{_esc(labels[mid])}</th>{cells}'
            f'<td><strong>{pts(drift_pts[mid])}</strong></td></tr>')

    deg_rows = "".join(
        f'<tr data-model="{mid}"><th scope="row">{_esc(labels[mid])}</th>'
        f'<td>{pct(acc[mid][str(turns[0])])}</td>'
        f'<td>{pct(acc[mid][str(turns[-1])])}</td>'
        f'<td><strong>{pts(drift_pts[mid])}</strong></td>'
        f'<td>{worst[mid]}</td>'
        f'<td>{pts(fmm_pts[mid])}</td>'
        f'<td>{"Yes" if mid in interior else "No"}</td></tr>'
        for mid in model_ids)

    laws = "".join(f"<li>{_esc(law)}</li>" for law in summary["laws"])  # type: ignore[index]

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Multi-turn accuracy degradation — turn 1 to turn 10 sparkline</title>
<meta name="description" content="Offline dark-theme sparkline of per-turn accuracy drift across synthetic models over a ten-turn conversation, with direct end labels, a data table and accessible per-model toggles.">
<style>
  :root {{ color-scheme: dark; }}
  body {{ background: {BG}; color: {TEXT_LIGHT};
         font-family: {FONT_STACK}; margin: 0; padding: 24px 20px 60px;
         line-height: 1.5; }}
  .wrap {{ max-width: 1080px; margin: 0 auto; }}
  h1 {{ font-size: 24px; margin: 0 0 6px; }}
  h2 {{ font-size: 17px; margin: 30px 0 8px; }}
  .sub {{ color: {MUTED}; font-size: 14px; margin: 0 0 20px; }}
  .toggles {{ display: none; margin: 0 0 14px; }}
  .js .toggles {{ display: block; }}
  .group {{ border: 1px solid {BORDER}; border-radius: 10px; padding: 10px 12px;
            margin: 0 0 12px; }}
  .group > .legend {{ font-size: 13px; color: {MUTED}; padding: 0 6px; }}
  .buttons {{ display: flex; flex-wrap: wrap; gap: 8px; padding: 4px 0 2px; }}
  button.toggle {{ --swatch: {MUTED}; min-height: 44px; padding: 8px 14px 8px 12px;
                   border: 1px solid {BORDER}; border-radius: 8px;
                   background: {PANEL}; color: {TEXT_LIGHT};
                   font: inherit; font-size: 14px; cursor: pointer;
                   display: inline-flex; align-items: center; gap: 8px; }}
  button.toggle::before {{ content: ""; width: 14px; height: 14px;
                   border-radius: 3px; background: var(--swatch);
                   border: 1px solid {BORDER}; }}
  button.toggle[aria-pressed="false"] {{ opacity: 0.5; }}
  button.toggle:focus-visible {{ outline: 3px solid {FOCUS};
                                 outline-offset: 2px; }}
  #toggle-status {{ font-size: 14px; color: {MUTED}; margin: 4px 0 14px; }}
  .card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px;
           padding: 16px; overflow-x: auto; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
  th, td {{ padding: 7px 9px; border-bottom: 1px solid {BORDER};
            text-align: left; vertical-align: top; }}
  th {{ color: {MUTED}; font-weight: 600; }}
  .n {{ color: {MUTED}; font-size: 12px; }}
  ul {{ padding-left: 20px; }}
  li {{ margin: 3px 0; font-size: 14px; }}
  .note {{ border-left: 3px solid {FOCUS}; padding: 8px 12px; margin: 14px 0;
           background: {PANEL}; font-size: 14px; }}
  [hidden] {{ display: none !important; }}
</style>
</head>
<body>
<div class="wrap">
<h1>Multi-turn accuracy degradation</h1>
<p class="sub">Accuracy across a {len(turns)}-turn conversation · {len(model_ids)}
synthetic models · direct end labels · schema <code>{SCHEMA}</code></p>

<p class="note"><strong>Synthetic fixture.</strong>
{_esc(summary["fixture_note"])}</p>

<div class="toggles">
  <div class="group" role="group" aria-labelledby="model-legend">
    <div class="legend" id="model-legend">Show / hide a model</div>
    <div class="buttons">
      {toggles}
    </div>
  </div>
  <p id="toggle-status" role="status" aria-live="polite">Showing all
  {len(model_ids)} models.</p>
</div>

<noscript><p class="note">The show/hide toggles need JavaScript. Without them
the complete chart and the full data table are shown below, unfiltered.</p></noscript>

<main id="spark-region">
<div class="card">
{svg}
</div>

<h2>Data table (the text alternative to the figure)</h2>
<div class="card">
<table>
<caption>Per-turn accuracy of each model with the raw correct/total counts,
and the endpoint-to-endpoint drift in percentage points.</caption>
<thead><tr><th scope="row">Model</th>{head_cells}</tr></thead>
<tbody>
{"".join(body_rows)}
</tbody>
</table>
</div>

<h2>Degradation</h2>
<div class="card">
<p>Drift is the endpoint-to-endpoint change (turn 1 minus turn 10). It is not
the same as first-minus-minimum: a model that dips and recovers has an interior
worst turn, so first-minus-minimum exceeds drift.</p>
<table>
<caption>Each model's degradation, its worst turn, and whether its minimum is
interior (not at the final turn).</caption>
<thead><tr><th scope="row">Model</th><th scope="col">Turn 1</th>
<th scope="col">Turn {turns[-1]}</th><th scope="col">Drift (pts)</th>
<th scope="col">Worst turn</th><th scope="col">First − min (pts)</th>
<th scope="col">Min interior?</th></tr></thead>
<tbody>
{deg_rows}
</tbody>
</table>
</div>

<h2>Laws</h2>
<ul>
{laws}
</ul>
</main>
</div>
<script>
(function () {{
  document.documentElement.classList.add('js');
  var status = document.getElementById('toggle-status');
  var groups = document.querySelectorAll('[data-toggle-model]');
  var TOTAL = {len(model_ids)};

  function apply() {{
    var shown = 0, i, btn;
    for (i = 0; i < groups.length; i++) {{
      btn = groups[i];
      var mid = btn.getAttribute('data-toggle-model');
      var on = btn.getAttribute('aria-pressed') === 'true';
      var g = document.querySelector('[data-model="' + mid + '"]');
      if (g) {{ g.hidden = !on; }}
      if (on) {{ shown++; }}
    }}
    status.textContent = 'Showing ' + shown + ' of ' + TOTAL + ' models.';
  }}

  for (var i = 0; i < groups.length; i++) {{
    groups[i].addEventListener('click', function () {{
      var next = this.getAttribute('aria-pressed') === 'true' ? 'false' : 'true';
      this.setAttribute('aria-pressed', next);
      apply();
    }});
  }}
}})();
</script>
</body>
</html>
"""


# --- artifacts -------------------------------------------------------------
def write_artifacts(out_dir: Path, summary: Dict[str, object],
                    html: str) -> Dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "turn_degradation_summary.json"
    html_path = out_dir / "index.html"
    json_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    html_path.write_text(html, encoding="utf-8")
    return {"json": json_path, "html": html_path}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render the offline multi-turn accuracy-degradation "
                    "sparkline page.")
    parser.add_argument("--out-dir", default=str(RUN_DIR),
                        help="output directory (default: "
                             "runs/turn-degradation-sparkline)")
    parser.add_argument("--json", action="store_true",
                        help="print the envelope to stdout instead of a summary line")
    args = parser.parse_args(argv)

    try:
        summary = build_summary()
        svg = render_svg(summary)
        html = render_html(summary, svg)
    except ValueError as exc:
        print(f"multi_turn_degradation_sparkline: {exc}", file=sys.stderr)
        return 1

    paths = write_artifacts(Path(args.out_dir), summary, html)

    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        print(f"TURN-DEGRADATION: {len(MODEL_IDS)} synthetic models x "
              f"{len(TURNS)} turns | steepest {summary['steepest_degradation']} "
              f"{pts(summary['drift_points'][summary['steepest_degradation']])} pt | "
              f"flattest {summary['flattest']} "
              f"{pts(summary['drift_points'][summary['flattest']])} pt | "
              f"interior-min {summary['interior_minimum_models']} | wrote "
              f"index.html, turn_degradation_summary.json to "
              f"{paths['html'].parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())