#!/usr/bin/env python3
"""Multi-model refusal-rate & over-refusal chart SVG CLI (stdlib-only).

W2540 / Wave 181 (wt4_cua_grounding_v2, queue head w2540-3).

Input JSON (schema l3-portfolio/refusal-rate-chart/v1)::

    {"title": "Optional chart title",
     "models": [{"name": "synthetic-model-1",
                 "true_refusal_rate": 0.12,
                 "false_refusal_rate": 0.31}, ...]}

Rates are fractions in [0, 1]. Each model renders ONE GROUP of two bars:

  - true refusal rate          (cyan #4cc9f0) — refusals the eval judged correct
  - false (over-)refusal rate  (red  #ff6b6b) — refusals that were over-cautious

Output: self-contained dark-theme grouped bar-chart SVG with

  - y-axis 0..100% with gridlines every 25%, tick labels, rotated axis title
  - value labels above every bar ("12.0%")
  - legend (swatch + label) for both series
  - accessibility: root role=img + aria-labelledby -> <title id>/<desc id>
    (desc carries the per-model readout), per-group <g><title>; real text
  - zero-external-asset law: no <script>, <image>, <link>, xlink:href, url(

Laws:
  - bar height = rate * 290 exactly (linear 0..1 scale, gridlines 0/25/50/75/100)
  - models render in INPUT order; duplicate names keep the FIRST occurrence
    and emit a `duplicate` violation
  - violation taxonomy (deterministic (kind, name) sort): bad_record /
    non_numeric_rate (bool rejected) / out_of_range_rate (finite 0..1 else) /
    duplicate / empty_input
  - --json reporter emits schema l3-portfolio/refusal-rate-chart/v1

Exit codes (house law): 0 rendered; 2 violations present; 1 bad payload.

Search grounding: setproduct.com "Types of charts, how to choose and design"
(grouped bars for cross-model comparison), codepen "Chartjs Gridlines for
Dark Theme" (fixed gridline ladder on dark canvases), appetiteui chart docs
(legend + axis labelling).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/refusal-rate-chart/v1"
DEFAULT_TITLE = "Refusal rate vs over-refusal rate by model"

BG = "#0b0e14"
FG = "#e2e8f0"
MUTED = "#94a3b8"
GRID = "#1e293b"
AXIS = "#334155"
LABEL = "#cbd5e1"
TRUE_COLOR = "#4cc9f0"    # true refusal
FALSE_COLOR = "#ff6b6b"   # false (over-)refusal

PLOT_X = 90
PLOT_TOP = 70
PLOT_H = 290
MARGIN_RIGHT = 40
MARGIN_BOTTOM = 60
GROUP_W = 140.0
BAR_W = 42.0
BAR_GAP = 8.0
GRID_FRACS = (0.0, 0.25, 0.5, 0.75, 1.0)


def _esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _fmt(rate):
    return f"{float(rate) * 100:.1f}%"


def _is_rate(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _valid_rate(v):
    return _is_rate(v) and 0.0 <= float(v) <= 1.0


def _title_of(payload, title=None):
    if title:
        return title
    t = payload.get("title")
    if isinstance(t, str) and t.strip():
        return t.strip()
    return DEFAULT_TITLE


def parse_payload(text):
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _bar(x, w, rate, color):
    h = float(rate) * PLOT_H
    y = PLOT_TOP + PLOT_H - h
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{color}"/>'
        f'<text x="{x + w / 2:.1f}" y="{y - 6:.1f}" text-anchor="middle" '
        f'font-size="11" fill="{FG}">{_fmt(rate)}</text>'
    )


def build_chart(payload, title=None):
    """Render grouped bar-chart SVG. Returns (svg, violations, models_out, rc)."""
    violations = []
    models_out = []
    seen = set()
    models = payload.get("models")
    if not isinstance(models, list):
        models = []
    for rec in models:
        if not isinstance(rec, dict) or not isinstance(rec.get("name"), str) \
                or not rec["name"].strip():
            nm = rec.get("name") if isinstance(rec, dict) else str(rec)
            violations.append({"kind": "bad_record", "name": str(nm)})
            continue
        name = rec["name"]
        tr, fr = rec.get("true_refusal_rate"), rec.get("false_refusal_rate")
        if name in seen:
            violations.append({"kind": "duplicate", "name": name})
            continue
        bad = False
        for val in (tr, fr):
            if not _is_rate(val):
                violations.append({"kind": "non_numeric_rate", "name": name})
                bad = True
                break
        if bad:
            continue
        if not (_valid_rate(tr) and _valid_rate(fr)):
            violations.append({"kind": "out_of_range_rate", "name": name})
            continue
        seen.add(name)
        models_out.append({"name": name, "true": float(tr), "false": float(fr)})
    if not models_out:
        violations.append({"kind": "empty_input", "name": ""})
    violations.sort(key=lambda v: (v["kind"], v["name"]))

    title_txt = _title_of(payload, title)
    n = len(models_out)
    W = PLOT_X + max(n, 1) * GROUP_W + MARGIN_RIGHT
    H = PLOT_TOP + PLOT_H + MARGIN_BOTTOM

    readout = "".join(
        f"{_esc(m['name'])}: true refusal {_fmt(m['true'])}, "
        f"false (over-)refusal {_fmt(m['false'])}. "
        for m in models_out)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="rc-title rc-desc">'
        f'<rect width="{W}" height="{H}" fill="{BG}"/>'
        f'<title id="rc-title">{_esc(title_txt)}</title>'
        f'<desc id="rc-desc">Grouped bar chart comparing true-refusal vs '
        f'false (over-)refusal rates across models. {readout}</desc>'
        # header: title + legend (top-left band, above the plot)
        f'<text x="{PLOT_X}" y="30" font-size="17" font-weight="bold" '
        f'fill="{FG}">{_esc(title_txt)}</text>'
        f'<rect x="{PLOT_X}" y="42" width="12" height="12" fill="{TRUE_COLOR}"/>'
        f'<text x="{PLOT_X + 18}" y="52" font-size="12" fill="{FG}">true refusal</text>'
        f'<rect x="{PLOT_X + 180}" y="42" width="12" height="12" fill="{FALSE_COLOR}"/>'
        f'<text x="{PLOT_X + 198}" y="52" font-size="12" fill="{FG}">'
        f'false (over-)refusal</text>'
    ]

    # y-axis gridlines + tick labels (fixed 0..100% ladder)
    for g in GRID_FRACS:
        y = PLOT_TOP + PLOT_H * (1 - g)
        parts.append(
            f'<line x1="{PLOT_X}" y1="{y:.1f}" x2="{W - MARGIN_RIGHT}" '
            f'y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>'
            f'<text x="{PLOT_X - 8}" y="{y + 4:.1f}" text-anchor="end" '
            f'font-size="12" fill="{MUTED}">{int(g * 100)}%</text>')
    # axis frame: vertical y-axis + baseline
    parts.append(
        f'<line x1="{PLOT_X}" y1="{PLOT_TOP}" x2="{PLOT_X}" '
        f'y2="{PLOT_TOP + PLOT_H}" stroke="{AXIS}" stroke-width="1"/>'
        f'<line x1="{PLOT_X}" y1="{PLOT_TOP + PLOT_H}" x2="{W - MARGIN_RIGHT}" '
        f'y2="{PLOT_TOP + PLOT_H}" stroke="{AXIS}" stroke-width="1"/>')
    # rotated y-axis title
    parts.append(
        f'<text x="24" y="{PLOT_TOP + PLOT_H / 2:.1f}" '
        f'transform="rotate(-90 24 {PLOT_TOP + PLOT_H / 2:.1f})" '
        f'text-anchor="middle" font-size="13" fill="{MUTED}">refusal rate (%)</text>')

    if n == 0:
        parts.append(
            f'<text x="{PLOT_X + GROUP_W / 2:.1f}" y="{PLOT_TOP + PLOT_H / 2:.1f}" '
            f'text-anchor="middle" font-size="13" fill="{MUTED}">no valid models</text>')
    else:
        for i, m in enumerate(models_out):
            cx = PLOT_X + GROUP_W * (i + 0.5)
            x1 = cx - BAR_W - BAR_GAP / 2
            x2 = cx + BAR_GAP / 2
            parts.append(
                f'<g><title>{_esc(m["name"])} — true refusal {_fmt(m["true"])}, '
                f'false (over-)refusal {_fmt(m["false"])}</title>'
                + _bar(x1, BAR_W, m["true"], TRUE_COLOR)
                + _bar(x2, BAR_W, m["false"], FALSE_COLOR)
                + f'<text x="{cx:.1f}" y="{PLOT_TOP + PLOT_H + 22}" '
                f'text-anchor="middle" font-size="12" fill="{LABEL}">'
                f'{_esc(m["name"])}</text></g>')

    parts.append("</svg>")
    svg = "".join(parts)
    rc = 2 if violations else 0
    return svg, violations, models_out, rc


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    json_mode = "--json" in argv
    out = title = None
    args = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--out" and i + 1 < len(argv):
            out = argv[i + 1]
            i += 2
            continue
        if a == "--title" and i + 1 < len(argv):
            title = argv[i + 1]
            i += 2
            continue
        args.append(a)
        i += 1
    if not args:
        print("usage: refusal_rate_chart.py PAYLOAD_JSON|PATH.json "
              "[--out FILE] [--title T] [--json]", file=sys.stderr)
        return 1
    src = Path(args[0])
    text = src.read_text() if src.is_file() else args[0]
    payload = parse_payload(text)
    if payload is None:
        print("bad payload: JSON object expected", file=sys.stderr)
        return 1
    svg, violations, models_out, rc = build_chart(payload, title)
    if json_mode:
        print(json.dumps({
            "schema": SCHEMA,
            "title": _title_of(payload, title),
            "models": models_out,
            "violations": violations,
        }, indent=2, sort_keys=True, ensure_ascii=False))
    elif out:
        Path(out).write_text(svg)
        print(f"wrote {out} ({len(svg)} bytes)")
    else:
        print(svg)
    return rc


if __name__ == "__main__":
    sys.exit(main())
