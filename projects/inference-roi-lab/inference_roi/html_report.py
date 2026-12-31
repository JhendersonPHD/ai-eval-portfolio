"""Self-contained interactive HTML export (no CDN, no external assets).

The report embeds the full scenario payload as JSON and renders charts +
table with vanilla JS: hover tooltips, sort toggles, per-scenario bars for
cost-per-request and KV concurrency. Output is deterministic: same inputs
produce byte-identical HTML (sorted JSON keys, no timestamps).
"""
from __future__ import annotations

import json
from typing import Any

from .cost import Workload
from .model import ModelSpec, PriceSheet
from .scenarios import ScenarioResult, default_prices, default_workload, default_model

PALETTE = {
    "bg": "#0d1117",
    "panel": "#161b22",
    "grid": "#30363d",
    "text": "#c9d1d9",
    "muted": "#8b949e",
    "green": "#3fb950",
    "blue": "#58a6ff",
    "purple": "#bc8cff",
    "amber": "#d29922",
    "red": "#f85149",
}

_COLORS = ("green", "blue", "purple", "amber", "red", "text", "muted")

_STYLE = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; padding: 24px; background: %(bg)s; color: %(text)s;
  font: 14px/1.5 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
h1 { font-size: 20px; margin: 0 0 4px; }
h2 { font-size: 15px; margin: 28px 0 8px; color: %(text)s; }
.sub { color: %(muted)s; margin: 0 0 20px; }
.panel { background: %(panel)s; border: 1px solid %(grid)s; border-radius: 8px;
  padding: 16px; margin-bottom: 16px; }
.toolbar { display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
.toolbar button { background: %(panel)s; color: %(text)s; border: 1px solid %(grid)s;
  border-radius: 6px; padding: 6px 12px; cursor: pointer; font: inherit; }
.toolbar button.active { border-color: %(blue)s; color: %(blue)s; }
.toolbar button:hover { border-color: %(muted)s; }
svg { display: block; width: 100%%; height: auto; }
.bar:hover { stroke: %(text)s; stroke-width: 1.5; }
#tooltip { position: fixed; pointer-events: none; background: %(panel)s;
  border: 1px solid %(grid)s; border-radius: 6px; padding: 8px 10px;
  font-size: 12px; display: none; z-index: 10; max-width: 320px; }
#tooltip b { color: %(blue)s; }
table { border-collapse: collapse; width: 100%%; font-size: 13px; }
th, td { text-align: right; padding: 6px 10px; border-bottom: 1px solid %(grid)s; }
th:first-child, td:first-child { text-align: left; }
th { color: %(muted)s; font-weight: 600; }
td.desc { text-align: left; color: %(muted)s; }
.kv { display: flex; gap: 24px; flex-wrap: wrap; color: %(muted)s; font-size: 13px; }
.kv b { color: %(text)s; font-weight: 600; }
"""

_SCRIPT = """
const data = JSON.parse(document.getElementById('roi-data').textContent);
const P = data.palette;
const fmtUsd = (x, d) => '$' + Number(x).toFixed(d === undefined ? 5 : d);
const fmtPct = (x) => Number(x).toFixed(1) + '%';
const fmtInt = (x) => Number(x).toLocaleString('en-US');
const fmtSec = (x) => Number(x).toFixed(4) + ' s';

const tooltip = document.getElementById('tooltip');
function showTip(evt, html) {
  tooltip.innerHTML = html;
  tooltip.style.display = 'block';
  const x = Math.min(evt.clientX + 14, window.innerWidth - 340);
  tooltip.style.left = x + 'px';
  tooltip.style.top = (evt.clientY + 14) + 'px';
}
function hideTip() { tooltip.style.display = 'none'; }

const NS = 'http://www.w3.org/2000/svg';
function svgEl(tag, attrs) {
  const el = document.createElementNS(NS, tag);
  for (const k in attrs) el.setAttribute(k, attrs[k]);
  return el;
}

function tipHtml(s, metric) {
  return '<b>' + s.name + '</b><br>' + s.description + '<br>' +
    'cost/req: ' + fmtUsd(s.cost_per_request_usd) +
    (metric === 'cost' ? '<br>monthly: ' + fmtUsd(s.monthly_cost_usd, 2) : '') +
    (metric === 'cost' ? '<br>savings vs baseline: ' + fmtPct(s.savings_pct) : '') +
    (metric === 'conc' ? '<br>concurrent seqs: ' + fmtInt(s.max_concurrent) : '') +
    '<br>p50 latency: ' + fmtSec(s.p50_latency_s) +
    (s.quality_penalty > 0 ? '<br>quality penalty: ' + fmtPct(100 * s.quality_penalty) : '');
}

function drawBars(hostId, metric, valueOf, colorKey, fmt, width) {
  const host = document.getElementById(hostId);
  host.innerHTML = '';
  const rows = data.scenarios.slice();
  if (metric === 'cost') rows.sort((a, b) => a.cost_per_request_usd - b.cost_per_request_usd);
  else rows.sort((a, b) => b.max_concurrent - a.max_concurrent);
  const max = Math.max.apply(null, rows.map(valueOf));
  const H = 40 + rows.length * 44;
  const svg = svgEl('svg', { viewBox: '0 0 ' + width + ' ' + H, role: 'img' });
  rows.forEach((s, i) => {
    const v = valueOf(s);
    const y = 30 + i * 44;
    const w = max > 0 ? Math.max(2, (width - 320) * v / max) : 2;
    const label = svgEl('text', { x: 0, y: y + 16, fill: P.text, 'font-size': 13 });
    label.textContent = s.name;
    const bar = svgEl('rect', { x: 170, y: y, width: w, height: 26, rx: 3,
      fill: P[colorKey], class: 'bar' });
    bar.addEventListener('mousemove', (e) => showTip(e, tipHtml(s, metric)));
    bar.addEventListener('mouseleave', hideTip);
    const val = svgEl('text', { x: 170 + w + 8, y: y + 17, fill: P.muted, 'font-size': 12 });
    val.textContent = fmt(v);
    svg.appendChild(label); svg.appendChild(bar); svg.appendChild(val);
  });
  host.appendChild(svg);
}

function renderTable() {
  const tbody = document.getElementById('tbody');
  tbody.innerHTML = '';
  data.scenarios.forEach((s) => {
    const tr = document.createElement('tr');
    const cells = [s.name, s.description, fmtUsd(s.cost_per_request_usd),
      fmtUsd(s.cost_per_effective_request_usd, 5), fmtUsd(s.monthly_cost_usd, 2),
      fmtPct(s.savings_pct), fmtInt(s.max_concurrent), fmtSec(s.p50_latency_s)];
    cells.forEach((c, i) => {
      const td = document.createElement('td');
      td.textContent = c;
      if (i === 1) td.className = 'desc';
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  });
}

function render() {
  drawBars('chart-cost', 'cost', (s) => s.cost_per_request_usd, 'green',
    (v) => fmtUsd(v), 900);
  drawBars('chart-conc', 'conc', (s) => s.max_concurrent, 'blue',
    (v) => fmtInt(v), 900);
  renderTable();
}

document.getElementById('btn-cost').addEventListener('click', () => {
  document.getElementById('btn-cost').classList.add('active');
  document.getElementById('btn-conc').classList.remove('active');
  document.getElementById('chart-cost').scrollIntoView({ behavior: 'smooth' });
});
document.getElementById('btn-conc').addEventListener('click', () => {
  document.getElementById('btn-conc').classList.add('active');
  document.getElementById('btn-cost').classList.remove('active');
  document.getElementById('chart-conc').scrollIntoView({ behavior: 'smooth' });
});
render();
"""

_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Inference ROI Lab — caching / batching / quantization tradeoffs</title>
<style>%(style)s</style>
</head>
<body>
<h1>Inference ROI Lab</h1>
<p class="sub">Token-cost and KV-cache ROI for %(model_name)s — prompt caching,
batching and weight-quantization tradeoffs. Hover any bar for details.</p>
<div class="panel">
  <div class="kv">
    <span>model: <b>%(model_name)s</b></span>
    <span>workload: <b>%(workload_summary)s</b></span>
    <span>prices: <b>%(price_summary)s</b></span>
    <span>seq len: <b>%(seq_len)s</b></span>
  </div>
</div>
<div class="toolbar">
  <button id="btn-cost" class="active">cost per request</button>
  <button id="btn-conc">KV concurrency</button>
</div>
<div class="panel"><h2>Cost per request (USD)</h2><div id="chart-cost"></div></div>
<div class="panel"><h2>Max concurrent sequences (KV-bound)</h2><div id="chart-conc"></div></div>
<div class="panel"><h2>Scenario table</h2>
<table>
<thead><tr><th>scenario</th><th>description</th><th>$/req</th>
<th>$/effective req</th><th>$/month</th><th>savings</th>
<th>max concurrent</th><th>p50 latency</th></tr></thead>
<tbody id="tbody"></tbody>
</table></div>
<div id="tooltip"></div>
<script id="roi-data" type="application/json">%(payload)s</script>
<script>%(script)s</script>
</body>
</html>
"""


def _payload(
    results: list[ScenarioResult],
    model: ModelSpec,
    prices: PriceSheet,
    workload: Workload,
    seq_len: int,
) -> str:
    data: dict[str, Any] = {
        "palette": PALETTE,
        "model": {
            "name": model.name,
            "n_params": model.n_params,
            "n_layers": model.n_layers,
            "n_kv_heads": model.n_kv_heads,
            "head_dim": model.head_dim,
            "weight_bytes": model.weight_bytes,
            "kv_bytes": model.kv_bytes,
            "vram_total_bytes": model.vram_total_bytes,
            "activation_margin_bytes": model.activation_margin_bytes,
        },
        "prices": {
            "input_usd_per_mtok": prices.input_usd_per_mtok,
            "output_usd_per_mtok": prices.output_usd_per_mtok,
            "cache_hit_multiplier": prices.cache_hit_multiplier,
            "batch_multiplier": prices.batch_multiplier,
            "prefill_tps": prices.prefill_tps,
            "decode_tps": prices.decode_tps,
            "batch_queue_factor": prices.batch_queue_factor,
        },
        "workload": {
            "requests_per_month": workload.requests_per_month,
            "prompt_tokens": workload.prompt_tokens,
            "output_tokens": workload.output_tokens,
            "cache_hit_rate": workload.cache_hit_rate,
            "batch_size": workload.batch_size,
        },
        "seq_len": seq_len,
        "scenarios": [
            {
                "name": r.name,
                "description": r.description,
                "monthly_cost_usd": r.monthly_cost_usd,
                "cost_per_request_usd": r.cost_per_request_usd,
                "cost_per_effective_request_usd": r.cost_per_effective_request_usd,
                "p50_latency_s": r.p50_latency_s,
                "max_concurrent": r.max_concurrent,
                "savings_pct": r.savings_pct,
                "quality_penalty": r.quality_penalty,
            }
            for r in results
        ],
    }
    return json.dumps(data, sort_keys=True, indent=1)


def build_html(
    results: list[ScenarioResult],
    model: ModelSpec | None = None,
    prices: PriceSheet | None = None,
    workload: Workload | None = None,
    seq_len: int = 4096,
) -> str:
    """Render the self-contained interactive HTML report."""
    model = default_model() if model is None else model
    prices = default_prices() if prices is None else prices
    workload = default_workload() if workload is None else workload
    return _TEMPLATE % {
        "style": _STYLE % PALETTE,
        "model_name": model.name,
        "workload_summary": (
            f"{workload.requests_per_month:,} req/mo, "
            f"{workload.prompt_tokens}+{workload.output_tokens} tok"
        ),
        "price_summary": (
            f"${prices.input_usd_per_mtok:g}/${prices.output_usd_per_mtok:g} per Mtok, "
            f"cache hit x{prices.cache_hit_multiplier:g}"
        ),
        "seq_len": f"{seq_len:,}",
        "payload": _payload(results, model, prices, workload, seq_len),
        "script": _SCRIPT,
    }
