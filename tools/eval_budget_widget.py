#!/usr/bin/env python3
"""Wave 89 — offline eval-budget burn-rate forecast widget (HTML+JS).

Self-contained, zero-CDN HTML widget projecting monthly eval spend across
suite size and cadence. Pure stdlib, offline, deterministic:

  monthly_spend = suite_size * runs_per_month * cost_per_test

The widget embeds a projection grid (JSON) and recomputes live in inline JS
from three number inputs (suite size, cadence, cost per test-run), drawing a
12-month cumulative burn curve on a <canvas>. No external scripts, styles,
or fonts — the file opens from disk with zero network.

Also writes results.json (schema l3-portfolio/eval-budget-widget/v1) carrying
the same grid + laws + provenance for pins and parity.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/eval-budget-widget/v1"

SIZES = [40, 80, 120, 200, 320]
CADENCES = [1, 4, 12, 30]
DEFAULT_COST = 0.015
DEFAULT_SIZE = 120
DEFAULT_CADENCE = 4
MONTHS = 12

LAWS = [
    "monthly_spend = suite_size * runs_per_month * cost_per_test (USD); "
    "linear in every factor — the JS function monthlySpend() and the Python "
    "grid are the SAME law, pinned byte-parity",
    "grid monotonicity: spend strictly increases with suite size AND with "
    "cadence (cost fixed) — no plateau, no inversion",
    "cumulative burn: cum[m] = m * monthly_spend for m in 1..12 (12-month "
    "projection horizon, MONTHS constant)",
    "zero-CDN law: no src=/href= attribute may point at http(s); the only "
    "http string allowed in the file is the SVG xmlns namespace",
    "determinism: no clock, no RNG; two renders are byte-identical; "
    "results.json envelope carries schema+grid+laws+provenance only",
]

PROVENANCE = [
    "tools/calibration_abstention_explorer.py (wave precedent) — self-contained "
    "offline HTML with inline <style>, text-alternative tables, dark house "
    "theme (#0f1319). This wave adds the first INLINE JS of the family: the "
    "widget recomputes live in the browser, zero dependencies.",
    "faun.dev chart-library comparison (echarts vs chartjs) searched 2026-12-21 "
    "— NOT adopted: both are external deps; a canvas polyline is 20 lines of "
    "inline JS and keeps the zero-CDN law.",
    "DEFAULT_COST 0.015 USD/test-run is synthetic fleet economics (cloud judge "
    "call); the paiton local pool is $0 marginal, so the widget is an upper "
    "bound by design and every constant is overridable via inputs.",
]


def monthly_spend(size: int, cadence: int, cost: float) -> float:
    """The ONE law, mirrored by JS monthlySpend()."""
    return size * cadence * cost


def build_grid(sizes: list[int], cadences: list[int], cost: float) -> dict:
    """Projection grid: {sizes, cadences, cost, spend[size][cadence], cum12}."""
    if not sizes or not cadences:
        raise ValueError("grid needs >=1 size and >=1 cadence")
    if any(s <= 0 for s in sizes) or any(c <= 0 for c in cadences):
        raise ValueError("sizes and cadences must be positive")
    if cost < 0:
        raise ValueError("cost must be >= 0")
    spend = {str(s): {str(c): monthly_spend(s, c, cost) for c in cadences}
             for s in sizes}
    cum12 = [m * monthly_spend(DEFAULT_SIZE, DEFAULT_CADENCE, cost)
             for m in range(1, MONTHS + 1)]
    return {"sizes": sizes, "cadences": cadences, "cost": cost,
            "spend": spend, "cum12_defaults": cum12}


def build_envelope(grid: dict) -> dict:
    """Deterministic envelope — no clock, no RNG."""
    return {
        "schema": SCHEMA,
        "defaults": {"suite_size": DEFAULT_SIZE, "cadence": DEFAULT_CADENCE,
                     "cost_per_test_run": DEFAULT_COST, "months": MONTHS},
        "grid": grid,
        "laws": LAWS,
        "provenance": PROVENANCE,
    }


HTML_CSS = """
:root { color-scheme: dark; }
body { background:#0f1319; color:#e6e6e6; font:15px/1.5 system-ui,sans-serif;
       margin:2rem auto; max-width:720px; padding:0 1rem; }
h1 { font-size:1.3rem; } .sub { color:#9aa4b2; }
label { display:block; margin:.6rem 0 .2rem; color:#9aa4b2; }
input { background:#1a212b; color:#e6e6e6; border:1px solid #2c3644;
        border-radius:6px; padding:.35rem .5rem; width:8rem; }
canvas { background:#121821; border:1px solid #2c3644; border-radius:8px;
         margin-top:1rem; width:100%; height:auto; }
table { border-collapse:collapse; margin-top:1rem; width:100%; }
th,td { border:1px solid #2c3644; padding:.3rem .55rem; text-align:right; }
th { color:#9aa4b2; } td:first-child, th:first-child { text-align:left; }
#summary { margin-top:1rem; color:#e6e6e6; }
footer { margin-top:1.5rem; color:#6b7684; font-size:.8rem; }
"""

HTML_JS = """
const DATA = __DATA__;
const MONTHS = DATA.defaults.months;
function monthlySpend(size, cadence, cost) {
  return size * cadence * cost;
}
function projectCumulative(size, cadence, cost) {
  const monthly = monthlySpend(size, cadence, cost);
  const out = [];
  for (let m = 1; m <= MONTHS; m++) out.push(m * monthly);
  return out;
}
function fmt(x) { return '$' + x.toFixed(2); }
function readInputs() {
  return [parseInt(document.getElementById('in-size').value, 10),
          parseInt(document.getElementById('in-cadence').value, 10),
          parseFloat(document.getElementById('in-cost').value)];
}
function draw() {
  const [size, cadence, cost] = readInputs();
  const monthly = monthlySpend(size, cadence, cost);
  const cum = projectCumulative(size, cadence, cost);
  document.getElementById('summary').textContent =
    'Monthly spend: ' + fmt(monthly) + '  |  12-month burn: ' +
    fmt(cum[MONTHS - 1]);
  const cv = document.getElementById('chart');
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height, pad = 30;
  ctx.clearRect(0, 0, W, H);
  const max = cum[MONTHS - 1] || 1;
  ctx.strokeStyle = '#2c3644'; ctx.beginPath();
  ctx.moveTo(pad, H - pad); ctx.lineTo(W - 10, H - pad); ctx.stroke();
  ctx.strokeStyle = '#4da3ff'; ctx.lineWidth = 2; ctx.beginPath();
  for (let m = 0; m < MONTHS; m++) {
    const x = pad + m * (W - 10 - pad) / (MONTHS - 1);
    const y = H - pad - (cum[m] / max) * (H - 2 * pad);
    if (m === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.fillStyle = '#9aa4b2'; ctx.font = '11px system-ui';
  ctx.fillText('12-month cumulative burn (max ' + fmt(max) + ')', pad, 14);
}
function renderGrid() {
  const g = DATA.grid, t = document.getElementById('grid');
  let html = '<tr><th>suite size \\\\ cadence</th>';
  for (const c of g.cadences) html += '<th>' + c + ' runs/mo</th>';
  html += '</tr>';
  for (const s of g.sizes) {
    html += '<tr><td>' + s + ' tests</td>';
    for (const c of g.cadences)
      html += '<td>' + fmt(g.spend[String(s)][String(c)]) + '</td>';
    html += '</tr>';
  }
  t.innerHTML = html;
}
for (const id of ['in-size', 'in-cadence', 'in-cost'])
  document.getElementById(id).addEventListener('input', draw);
renderGrid();
draw();
"""


def render_html(envelope: dict) -> str:
    """Self-contained widget HTML. Zero external references."""
    js = HTML_JS.replace("__DATA__",
                         json.dumps(envelope, ensure_ascii=False, indent=1))
    html = (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        "<title>Eval budget burn-rate forecast</title>\n"
        "<style>" + HTML_CSS + "</style>\n</head>\n<body>\n"
        "<h1>Eval budget burn-rate forecast</h1>\n"
        '<p class="sub">Offline, zero-CDN. monthly_spend = suite_size * '
        "runs_per_month * cost_per_test. Edit any input; the curve, summary "
        "and grid law recompute live.</p>\n"
        '<label for="in-size">Suite size (tests)</label>\n'
        '<input id="in-size" type="number" value="__SIZE__" min="1" step="1">\n'
        '<label for="in-cadence">Cadence (runs per month)</label>\n'
        '<input id="in-cadence" type="number" value="__CADENCE__" min="1" step="1">\n'
        '<label for="in-cost">Cost per test-run (USD)</label>\n'
        '<input id="in-cost" type="number" value="__COST__" min="0" step="0.001">\n'
        '<canvas id="chart" width="640" height="240" role="img" '
        'aria-label="Twelve-month cumulative eval burn curve"></canvas>\n'
        '<div id="summary"></div>\n<table id="grid"></table>\n'
        "<footer>schema <code>__SCHEMA__</code> — wave 89, "
        "neon_1_ci_portfolio.</footer>\n"
        "<script>" + js + "</script>\n</body>\n</html>\n"
    )
    return (html
            .replace("__SIZE__", str(DEFAULT_SIZE))
            .replace("__CADENCE__", str(DEFAULT_CADENCE))
            .replace("__COST__", repr(DEFAULT_COST))
            .replace("__SCHEMA__", SCHEMA))


def write_artifacts(out_dir: Path, cost: float) -> tuple[Path, Path, dict]:
    """Write HTML + results.json; returns (html_path, json_path, envelope)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    grid = build_grid(SIZES, CADENCES, cost)
    envelope = build_envelope(grid)
    html_path = out_dir / "eval_budget_widget.html"
    json_path = out_dir / "results.json"
    html_path.write_text(render_html(envelope), encoding="utf-8")
    json_path.write_text(json.dumps(envelope, indent=2, ensure_ascii=False)
                         + "\n", encoding="utf-8")
    return html_path, json_path, envelope


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Offline eval-budget burn-rate forecast widget "
                    "(HTML+JS, zero CDN).")
    ap.add_argument("--out-dir", default="runs/eval-budget-widget",
                    help="artifact directory (default runs/eval-budget-widget)")
    ap.add_argument("--cost", type=float, default=DEFAULT_COST,
                    help="cost per test-run in USD (default %.3f)" % DEFAULT_COST)
    ap.add_argument("--json", action="store_true",
                    help="print the envelope to stdout (byte-parity with file)")
    args = ap.parse_args(argv)
    try:
        html_path, json_path, envelope = write_artifacts(
            Path(args.out_dir), args.cost)
    except ValueError as exc:
        print("EVAL-BUDGET-WIDGET: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(json.dumps(envelope, indent=2, ensure_ascii=False)
                         + "\n")
    else:
        g = envelope["grid"]
        top = max(g["spend"][str(s)][str(c)]
                  for s in g["sizes"] for c in g["cadences"])
        print("EVAL-BUDGET-WIDGET: files=%d sizes=%d cadences=%d | max monthly "
              "$%.2f @%dx%d | wrote %s + %s"
              % (2, len(g["sizes"]), len(g["cadences"]), top,
                 max(g["sizes"]), max(g["cadences"]),
                 html_path.name, json_path.name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
