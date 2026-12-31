#!/usr/bin/env python3
"""Wave 103 (2026-12-21) — groundedness vs hallucination matrix CLI (JSON->HTML).

Standalone, stdlib-only, offline, deterministic: reads a synthetic evaluation
census of per-(task, model) groundedness and hallucination scores and renders
an accessible dark-theme INLINE-SVG heatmap snippet (colour ramp + direct
labels + marginal means + legend + a visually-hidden mirror ``<table>``), plus
a ``results.json`` envelope. Zero external references in the output.

Divergence from siblings:
  - ``tools/attack_surface_heatmap_html.py`` (wave 95) renders COUNTS into an
    HTML ``<table>``; counts are additive, so an absent pair is a zero cell.
  - ``tools/safety_severity_heatmap_svg.py`` renders finding counts into SVG.
  This tool renders SCORES into SVG, and a score is not additive: an absent
  (task, model) pair is a VIOLATION, never a zero-filled cell.

Accepted input schema (``l3-portfolio/hallucination-matrix/v1``)::

    {
      "title":  "...",                       # optional
      "tasks":  ["summarisation"],           # optional explicit ROW order
      "models": ["model-a"],                 # optional explicit COLUMN order
      "cells": [
        {"task": "summarisation", "model": "model-a",
         "groundedness": 0.96, "hallucination": 0.04},
        ...
      ]
    }

Without an explicit order list, rows/columns keep FIRST-APPEARANCE order
(deterministic, no hash-order dependence). Both scores must be finite numbers
in [0, 1]; ``bool`` is rejected.

Laws (all pinned by tools/test_hallucination_matrix_html.py):
  - COMPLETENESS law (disclosed divergence from wave-95 sparse zero-cell): a
    declared (task, model) pair with no cell is a ``missing_cell`` violation.
    A hallucination rate cannot be invented as 0.0 — that would silently
    promote an unmeasured model.
  - NO-RENDER-ON-VIOLATION law: with any violation the tool writes the
    envelope only and NO matrix HTML (rc 2). A matrix missing a measurement,
    or silently dropping a duplicated one, is worse than no matrix.
  - DUPLICATE law: the same (task, model) twice is a ``duplicate_cell``
    violation; first-wins is refused because two different scores for one
    pair means the run is ambiguous, not that one of them is noise.
  - OFF-AXIS law: when ``tasks``/``models`` are given explicitly, a cell
    naming a task or model outside its list is an ``off_axis`` violation
    (typo guard — otherwise the cell would vanish from the render).
  - CONSERVATION law: with a complete grid, the grand mean equals the mean of
    the row means and the mean of the column means. Checked numerically and
    reported in the envelope; a broken identity means the grid is not
    rectangular, which the completeness law already forbids.
  - RISK law: colour encodes RISK, not the raw metric, so the same ramp reads
    the same way for both metrics: ``risk = hallucination`` or
    ``risk = 1 - groundedness`` (``--metric``). Cell text always prints the
    selected metric's own value, never the risk.
  - BAND law (strict, on risk): ``low`` if risk < 0.05, ``moderate`` if
    risk < 0.15, else ``high``. Printed in every cell — colour is never the
    only channel (WCAG 1.4.1).
  - FIXED-DOMAIN law: the ramp domain is [0, 1] of risk, NOT min/max of the
    observed data. A normalised ramp makes a clean 0.02 run look as bad as a
    0.30 one.
  - Ramp: piecewise linear dark-navy #0d1b2a (risk 0) -> amber #ff9e00
    (0.5) -> red #e5484d (1); cell text flips to dark on relative luminance
    > 0.35.
  - MARGINAL law: row means (right) and column means (bottom) of the selected
    metric are drawn with a dashed stroke, and the corner cell carries the
    grand mean. Means, not sums: scores do not add.
  - A11Y law: ``<figure>`` -> ``<svg role="img" aria-labelledby>`` with
    ``<title>`` + ``<desc>``; every cell ``<g>`` carries a ``<title>``
    tooltip naming both metrics; a visually-hidden mirror ``<table>`` with
    ``scope="col"``/``scope="row"`` carries BOTH metrics per cell as text.
  - Zero-CDN law: NO http/https substring anywhere in the output (no
    ``xmlns``, no script/link/img/@import/xlink); inline ``<style>`` only;
    ``hm-`` id prefix so an embedding page's ids cannot collide.
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.
  - Determinism: no clock, no hostname, no RNG -> byte-identical re-renders.
  - Leak law: envelope ``input`` spelled repo-root-relative via
    relocatable(); committed artefacts pinned free of the private home root.

Search grounding (search_hub web + deep, 2026-12-21): WCAG 1.4.1 redundant
channels for heatmaps (cleanchart.app colour guide; colorpalettefinder.com
colour-blind palette review); groundedness/faithfulness vs factuality axis
split (elevatedev.co.in LLM-evaluation cheat sheet; activepieces.com
groundedness-vs-faithfulness; lyzr.ai hallucination-detection tools; RAGAS
faithfulness thresholding in arxiv.org/html/2407.08488v2). The two-metric
mirror table exists because that literature treats groundedness and
hallucination as distinct axes, so collapsing them to one colour would hide
the disagreement.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/hallucination-matrix/v1"
HTML_NAME = "matrix.html"
JSON_NAME = "results.json"
DEFAULT_TITLE = "Groundedness vs hallucination matrix"
DEFAULT_INPUT = Path(__file__).resolve().parent / \
    "hallucination_matrix_example.json"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / \
    "runs" / "hallucination-matrix"

METRICS = ("hallucination", "groundedness")
LOW_BELOW = 0.05
MOD_BELOW = 0.15

STOPS = ((0.0, (0x0D, 0x1B, 0x2A)),      # dark navy
         (0.5, (0xFF, 0x9E, 0x00)),      # amber
         (1.0, (0xE5, 0x48, 0x4D)))      # red
LIGHT_TEXT = "#e6e7e3"
DARK_TEXT = "#0d1b2a"
BG = "#0d1b2a"
PANEL = "#161b22"
FG = "#e6e7e3"
MUTED = "#9aa4b2"
BORDER = "#30363d"
ACCENT = "#58a6ff"

CELL_W = 132
CELL_H = 58
LABEL_W = 168
HEAD_H = 46
MARG_W = 96
PAD = 16
MAX_LABEL = 18


def esc(s: object) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def relocatable(path: Path) -> Optional[str]:
    """Repo-root-relative spelling of *path* (leak law), else None."""
    try:
        return str(path.resolve().relative_to(DEFAULT_OUT.parent.parent))
    except (ValueError, OSError):
        return None


def _is_str(x: object) -> bool:
    return isinstance(x, str) and x != ""


def _is_score(x: object) -> bool:
    return (isinstance(x, (int, float)) and not isinstance(x, bool)
            and math.isfinite(x) and 0.0 <= float(x) <= 1.0)


def band(risk: float) -> str:
    if risk < LOW_BELOW:
        return "low"
    if risk < MOD_BELOW:
        return "moderate"
    return "high"


def risk_of(metric: str, groundedness: float, hallucination: float) -> float:
    return hallucination if metric == "hallucination" else 1.0 - groundedness


def _axis_order(valid: List[dict], axis: List[str], key: str) -> List[str]:
    seen: List[str] = []
    for rec in valid:
        if rec[key] not in seen:
            seen.append(rec[key])
    return axis or seen


def parse_input(payload: object) -> Tuple[List[dict], List[str], List[str],
                                          List[dict]]:
    """Return (valid cells, tasks, models, violations)."""
    viol: List[dict] = []
    if not isinstance(payload, dict):
        return [], [], [], [{"kind": "bad_root", "task": "", "model": "",
                             "detail": "input is not an object"}]
    tasks_axis = payload.get("tasks", [])
    models_axis = payload.get("models", [])
    for name, axis in (("tasks", tasks_axis), ("models", models_axis)):
        if not isinstance(axis, list) or not all(_is_str(x) for x in axis):
            viol.append({"kind": "bad_axis", "task": "", "model": "",
                         "detail": f"{name} must be a list of non-empty "
                                   "strings"})
            tasks_axis = [] if name == "tasks" else tasks_axis
            models_axis = [] if name == "models" else models_axis
    if isinstance(tasks_axis, list) and len(set(tasks_axis)) != len(tasks_axis):
        viol.append({"kind": "bad_axis", "task": "", "model": "",
                     "detail": "tasks contains a duplicate label"})
    if isinstance(models_axis, list) and len(set(models_axis)) != len(models_axis):
        viol.append({"kind": "bad_axis", "task": "", "model": "",
                     "detail": "models contains a duplicate label"})
    cells = payload.get("cells")
    if not isinstance(cells, list):
        cells = []
        viol.append({"kind": "bad_cells", "task": "", "model": "",
                     "detail": "cells must be a list"})
    valid: List[dict] = []
    seen: set = set()
    for raw in cells:
        if not isinstance(raw, dict):
            viol.append({"kind": "bad_record", "task": "", "model": "",
                         "detail": "cell is not an object"})
            continue
        task = raw.get("task")
        model = raw.get("model")
        if not _is_str(task) or not _is_str(model):
            viol.append({"kind": "bad_record", "task": str(task),
                         "model": str(model),
                         "detail": "cell needs non-empty task and model"})
            continue
        g = raw.get("groundedness")
        h = raw.get("hallucination")
        bad = [n for n, v in (("groundedness", g), ("hallucination", h))
               if not _is_score(v)]
        if bad:
            viol.append({"kind": "bad_score", "task": task, "model": model,
                         "detail": "not a finite number in [0, 1]: "
                                   + ", ".join(bad)})
            continue
        if tasks_axis and task not in tasks_axis:
            viol.append({"kind": "off_axis", "task": task, "model": model,
                         "detail": "task is not in the declared tasks list"})
            continue
        if models_axis and model not in models_axis:
            viol.append({"kind": "off_axis", "task": task, "model": model,
                         "detail": "model is not in the declared models list"})
            continue
        if (task, model) in seen:
            viol.append({"kind": "duplicate_cell", "task": task,
                         "model": model,
                         "detail": "pair appears more than once"})
            continue
        seen.add((task, model))
        valid.append({"task": task, "model": model,
                      "groundedness": float(g), "hallucination": float(h)})
    tasks = _axis_order(valid, list(tasks_axis), "task")
    models = _axis_order(valid, list(models_axis), "model")
    if not valid and not viol:
        viol.append({"kind": "empty_input", "task": "", "model": "",
                     "detail": "no cells"})
    # completeness is checked ALWAYS, not only when everything else is clean:
    # a run with one bad score must still name every pair it failed to measure
    for t in tasks:
        for m in models:
            if (t, m) not in seen:
                viol.append({"kind": "missing_cell", "task": t,
                             "model": m,
                             "detail": "declared pair has no score"})
    viol.sort(key=lambda v: (v["kind"], v["task"], v["model"], v["detail"]))
    return valid, tasks, models, viol


def heat_color(t: float) -> str:
    t = min(1.0, max(0.0, t))
    for (t0, c0), (t1, c1) in zip(STOPS, STOPS[1:]):
        if t <= t1:
            f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return "#" + "".join(
                f"{round(c0[i] + f * (c1[i] - c0[i])):02x}" for i in range(3))
    return "#%02x%02x%02x" % STOPS[-1][1]


def rel_luminance(hex_color: str) -> float:
    def lin(c: float) -> float:
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def text_color_for(hex_fill: str) -> str:
    return DARK_TEXT if rel_luminance(hex_fill) > 0.35 else LIGHT_TEXT


def _mean(xs: List[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def build_grid(valid: List[dict], tasks: List[str], models: List[str],
               metric: str) -> Dict[str, Any]:
    lookup = {(c["task"], c["model"]): c for c in valid}
    rows: List[Dict[str, Any]] = []
    for t in tasks:
        cells: List[Dict[str, Any]] = []
        for m in models:
            rec = lookup.get((t, m))
            if rec is None:
                continue
            val = rec[metric]
            risk = risk_of(metric, rec["groundedness"], rec["hallucination"])
            fill = heat_color(risk)
            cells.append({"model": m, "value": val, "risk": risk,
                          "band": band(risk), "fill": fill,
                          "text": text_color_for(fill),
                          "groundedness": rec["groundedness"],
                          "hallucination": rec["hallucination"]})
        rows.append({"task": t, "cells": cells,
                     "mean": _mean([c["value"] for c in cells])})
    col_means = [_mean([r["cells"][i]["value"] for r in rows
                        if i < len(r["cells"])]) for i in range(len(models))]
    all_vals = [c["value"] for r in rows for c in r["cells"]]
    return {"rows": rows, "col_means": col_means,
            "grand_mean": _mean(all_vals),
            "mean_of_row_means": _mean([r["mean"] for r in rows]),
            "mean_of_col_means": _mean(col_means), "n_cells": len(all_vals)}


def build_report(doc: object, title: Optional[str] = None,
                 metric: str = "hallucination",
                 source_path: Optional[Path] = None
                 ) -> Tuple[Optional[str], Dict[str, Any], int]:
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {METRICS}")
    valid, tasks, models, viol = parse_input(doc)
    resolved = title or (doc.get("title") if isinstance(doc, dict) else None) \
        or DEFAULT_TITLE
    grid = build_grid(valid, tasks, models, metric) if not viol else {
        "rows": [], "col_means": [], "grand_mean": 0.0,
        "mean_of_row_means": 0.0, "mean_of_col_means": 0.0, "n_cells": 0}
    cons_ok = (not viol and grid["n_cells"] > 0
               and abs(grid["grand_mean"] - grid["mean_of_row_means"]) < 1e-9
               and abs(grid["grand_mean"] - grid["mean_of_col_means"]) < 1e-9)
    bands = {"low": 0, "moderate": 0, "high": 0}
    for r in grid["rows"]:
        for c in r["cells"]:
            bands[c["band"]] += 1
    env: Dict[str, Any] = {
        "schema": SCHEMA,
        "input": relocatable(source_path) if source_path else None,
        "title": resolved,
        "metric": metric,
        "risk_definition": ("hallucination" if metric == "hallucination"
                            else "1 - groundedness"),
        "tasks": tasks,
        "models": models,
        "n_tasks": len(tasks),
        "n_models": len(models),
        "n_cells": grid["n_cells"],
        "bands": bands,
        "rows": [{"task": r["task"], "mean": r["mean"],
                  "cells": [{k: c[k] for k in
                             ("model", "value", "risk", "band", "fill",
                              "text", "groundedness", "hallucination")}
                            for c in r["cells"]]}
                 for r in grid["rows"]],
        "col_means": grid["col_means"],
        "grand_mean": grid["grand_mean"],
        "conservation": {"ok": cons_ok,
                         "mean_of_row_means": grid["mean_of_row_means"],
                         "mean_of_col_means": grid["mean_of_col_means"]},
        "violations": viol,
        "rendered": not viol,
    }
    if viol:
        return None, env, 2
    return render_html(env), env, 0


def _clip(label: str) -> str:
    return label if len(label) <= MAX_LABEL else label[:MAX_LABEL - 1] + "…"


def render_html(env: Dict[str, Any]) -> str:
    tasks = env["tasks"]
    models = env["models"]
    rows = env["rows"]
    metric = env["metric"]
    n_m = len(models)
    grid_w = LABEL_W + n_m * CELL_W + MARG_W
    grid_h = HEAD_H + len(tasks) * CELL_H + CELL_H
    svg_w = grid_w + 2 * PAD
    legend_h = 74
    svg_h = grid_h + legend_h + 2 * PAD
    out: List[str] = []
    a = out.append
    a('<figure class="hm-fig">')
    a(f'<figcaption class="hm-cap" id="hm-cap">{esc(env["title"])} '
      f'<span class="hm-metric">colour = {esc(env["risk_definition"])}; '
      f'cell text = {esc(metric)}</span></figcaption>')
    a('<style>'
      '.hm-fig{margin:0;background:%s;color:%s;font:14px/1.5 sans-serif;'
      'border:1px solid %s;border-radius:6px;padding:14px 16px}'
      '.hm-cap{font-size:16px;color:%s;margin:0 0 6px}'
      '.hm-metric{font-size:12px;color:%s}'
      '.hm-sum{font-size:12px;color:%s;margin:0 0 10px}'
      '.hm-svg{display:block;max-width:100%%;height:auto}'
      '.hm-t{font:12px sans-serif}'
      '.hm-l{font:13px sans-serif;fill:%s}'
      '.hm-v{font:600 14px ui-monospace,monospace}'
      '.hm-b{font:11px sans-serif;letter-spacing:.04em}'
      '.hm-m{font:600 13px ui-monospace,monospace}'
      '.hm-sr{position:absolute;width:1px;height:1px;margin:-1px;padding:0;'
      'border:0;overflow:hidden;clip:rect(0 0 0 0);clip-path:inset(50%%);'
      'white-space:nowrap}'
      '</style>' % (BG, FG, BORDER, FG, MUTED, MUTED, FG))
    # highest-risk cell; first in render order wins ties (deterministic)
    worst_task, worst = "", {"risk": -1.0, "value": 0.0, "model": ""}
    for r in rows:
        for c in r["cells"]:
            if c["risk"] > worst["risk"]:
                worst_task, worst = r["task"], c
    a(f'<p class="hm-sum" role="status">{env["n_tasks"]} tasks × '
      f'{env["n_models"]} models · {env["n_cells"]} scored pairs · '
      f'mean {esc(metric)} {env["grand_mean"]:.2f} · '
      f'low {env["bands"]["low"]} / moderate {env["bands"]["moderate"]} / '
      f'high {env["bands"]["high"]} · highest risk '
      f'{esc(worst_task)} × {esc(worst["model"])} '
      f'({worst["value"]:.2f})</p>')
    a(f'<svg class="hm-svg" role="img" aria-labelledby="hm-t hm-d" '
      f'viewBox="0 0 {svg_w} {svg_h}" width="{svg_w}" height="{svg_h}">')
    a(f'<title id="hm-t">{esc(env["title"])}</title>')
    a(f'<desc id="hm-d">Heatmap of {esc(metric)} for {env["n_tasks"]} tasks '
      f'by {env["n_models"]} models. Colour encodes '
      f'{esc(env["risk_definition"])} from {esc(models[0])} columns. Every '
      f'cell prints its value and a low, moderate or high risk word. The '
      f'same numbers follow as a table.</desc>')
    a(f'<rect x="0" y="0" width="{svg_w}" height="{svg_h}" fill="{BG}"/>')
    # column headers
    for j, m in enumerate(models):
        x = PAD + LABEL_W + j * CELL_W + CELL_W / 2
        a(f'<text class="hm-l" x="{x:g}" y="{PAD + 28}" '
          f'text-anchor="middle" fill="{FG}">{esc(_clip(m))}</text>')
    a(f'<text class="hm-b" x="{PAD + LABEL_W + n_m * CELL_W + MARG_W / 2:g}" '
      f'y="{PAD + 28}" text-anchor="middle" fill="{MUTED}">MEAN</text>')
    # cells
    for i, row in enumerate(rows):
        y = PAD + HEAD_H + i * CELL_H
        a(f'<text class="hm-l" x="{PAD + LABEL_W - 10}" y="{y + 34}" '
          f'text-anchor="end" fill="{FG}">{esc(_clip(row["task"]))}</text>')
        for j, c in enumerate(row["cells"]):
            x = PAD + LABEL_W + j * CELL_W
            a(f'<g><title>{esc(row["task"])} × {esc(c["model"])}: '
              f'{esc(metric)} {c["value"]:.2f} ({c["band"]} risk), '
              f'groundedness {c["groundedness"]:.2f}, hallucination '
              f'{c["hallucination"]:.2f}</title>')
            a(f'<rect x="{x}" y="{y}" width="{CELL_W - 2}" '
              f'height="{CELL_H - 2}" rx="4" fill="{c["fill"]}" '
              f'stroke="{BORDER}"/>')
            a(f'<text class="hm-v" x="{x + (CELL_W - 2) / 2:g}" '
              f'y="{y + 26}" text-anchor="middle" fill="{c["text"]}">'
              f'{c["value"]:.2f}</text>')
            a(f'<text class="hm-b" x="{x + (CELL_W - 2) / 2:g}" '
              f'y="{y + 44}" text-anchor="middle" fill="{c["text"]}">'
              f'{esc(c["band"].upper())}</text>')
            a('</g>')
        mx = PAD + LABEL_W + n_m * CELL_W
        a(f'<rect x="{mx}" y="{y}" width="{MARG_W - 2}" '
          f'height="{CELL_H - 2}" rx="4" fill="{PANEL}" stroke="{ACCENT}" '
          f'stroke-dasharray="4 3"/>')
        a(f'<text class="hm-m" x="{mx + (MARG_W - 2) / 2:g}" y="{y + 34}" '
          f'text-anchor="middle" fill="{FG}">{row["mean"]:.2f}</text>')
    # column means
    my = PAD + HEAD_H + len(tasks) * CELL_H
    for j, cm in enumerate(env["col_means"]):
        x = PAD + LABEL_W + j * CELL_W
        a(f'<rect x="{x}" y="{my}" width="{CELL_W - 2}" '
          f'height="{CELL_H - 2}" rx="4" fill="{PANEL}" stroke="{ACCENT}" '
          f'stroke-dasharray="4 3"/>')
        a(f'<text class="hm-m" x="{x + (CELL_W - 2) / 2:g}" y="{my + 34}" '
          f'text-anchor="middle" fill="{FG}">{cm:.2f}</text>')
    gx = PAD + LABEL_W + n_m * CELL_W
    a(f'<rect x="{gx}" y="{my}" width="{MARG_W - 2}" height="{CELL_H - 2}" '
      f'rx="4" fill="{PANEL}" stroke="{FG}"/>')
    a(f'<text class="hm-m" x="{gx + (MARG_W - 2) / 2:g}" y="{my + 34}" '
      f'text-anchor="middle" fill="{FG}">{env["grand_mean"]:.2f}</text>')
    a(f'<text class="hm-b" x="{PAD + LABEL_W - 10}" y="{my + 34}" '
      f'text-anchor="end" fill="{MUTED}">MEAN</text>')
    # legend
    ly = PAD + grid_h + 14
    lw = min(grid_w, 420)
    a(f'<text class="hm-b" x="{PAD}" y="{ly}" fill="{MUTED}">'
      f'RISK RAMP (FIXED 0.00 – 1.00)</text>')
    steps = 40
    for s in range(steps):
        t0 = s / steps
        a(f'<rect x="{PAD + lw * t0:g}" y="{ly + 8}" '
          f'width="{lw / steps + 0.6:g}" height="12" '
          f'fill="{heat_color(t0)}"/>')
    for t in (LOW_BELOW, MOD_BELOW):
        x = PAD + lw * t
        a(f'<line x1="{x:g}" y1="{ly + 8}" x2="{x:g}" y2="{ly + 20}" '
          f'stroke="{FG}" stroke-width="1"/>')
    for t, anchor in ((0.0, "start"), (0.5, "middle"), (1.0, "end")):
        x = PAD + lw * t
        a(f'<text class="hm-t" x="{x:g}" y="{ly + 36}" text-anchor="{anchor}" '
          f'fill="{MUTED}">{t:.2f}</text>')
    a(f'<text class="hm-t" x="{PAD}" y="{ly + 54}" fill="{MUTED}">'
      f'LOW &lt; {LOW_BELOW:.2f} · MODERATE &lt; {MOD_BELOW:.2f} · HIGH '
      f'≥ {MOD_BELOW:.2f}</text>')
    a('</svg>')
    # mirror table
    a('<table class="hm-sr"><caption>'
      f'{esc(env["title"])} — {esc(metric)} per task and model</caption>')
    a('<thead><tr><th scope="col">task</th>'
      + "".join(f'<th scope="col">{esc(m)}</th>' for m in models)
      + '<th scope="col">mean</th></tr></thead><tbody>')
    for row in rows:
        a(f'<tr><th scope="row">{esc(row["task"])}</th>')
        for c in row["cells"]:
            # both metrics always, each named once (no duplicated label when
            # the selected metric is one of them); band word carries the risk
            a(f'<td>groundedness {c["groundedness"]:.2f}; hallucination '
              f'{c["hallucination"]:.2f}; {c["band"]} risk</td>')
        a(f'<td>{esc(metric)} mean {row["mean"]:.2f}</td></tr>')
    a('<tr><th scope="row">mean</th>'
      + "".join(f'<td>{esc(metric)} mean {cm:.2f}</td>'
                for cm in env["col_means"])
      + f'<td>{esc(metric)} mean {env["grand_mean"]:.2f}</td></tr>')
    a('</tbody></table></figure>')
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------- main


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="hallucination_matrix_html",
        description="Task x model groundedness/hallucination matrix as an "
                    "accessible dark-theme inline-SVG heatmap. rc 0 clean / "
                    "1 unreadable / 2 violations (no HTML written).")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help=f"score JSON (default {DEFAULT_INPUT.name})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="output directory")
    ap.add_argument("--title", default=None, help="heading override")
    ap.add_argument("--metric", choices=METRICS, default="hallucination",
                    help="metric printed in cells and marginals "
                         "(colour always encodes risk)")
    ap.add_argument("--json", action="store_true",
                    help="print the results envelope to stdout")
    args = ap.parse_args(argv)
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text, env, rc = build_report(doc, args.title, args.metric,
                                 source_path=args.input)
    rendered = {JSON_NAME: json.dumps(env, indent=1, sort_keys=True) + "\n"}
    if text is not None:
        rendered[HTML_NAME] = text
    if args.json:
        print(rendered[JSON_NAME], end="")
    args.out.mkdir(parents=True, exist_ok=True)
    for name, body in rendered.items():
        (args.out / name).write_text(body, encoding="utf-8")
    print(f"wrote {len(rendered)} artefact(s) to {args.out}: "
          + ", ".join(sorted(rendered)), file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
