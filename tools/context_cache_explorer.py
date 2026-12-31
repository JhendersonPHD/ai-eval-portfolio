#!/usr/bin/env python3
"""Context-window cost & cache-hit explorer for the AI-eval portfolio.

Standalone, zero-dependency, OFFLINE generator. Computes synthetic but
fully reproducible prompt-cache economics over a 0%-95% cache-hit-ratio
grid and writes three artefacts into ``--out``:

* ``index.html``   - self-contained interactive page: inline accessible
  dark-mode SVG chart plus a vanilla-JS slider that recomputes every
  readout from the disclosed formula. No external resources of any kind.
* ``chart.svg``    - the same SVG chart, standalone.
* ``results.json`` - the model: workload, pricing, formula, anchors and
  the full 20-point curve.

The numbers are SYNTHETIC - a disclosed deterministic model, not a new
measurement. They exist so a hiring manager can feel the SHAPE of
prompt-cache economics before reading the measured runs
(``runs/moe-kv-slo-eval`` for serving latency, the guardrail census for
precision/recall). Every constant is either cited (live URLs rendered on
the page) or disclosed beside the number.

Determinism law: nothing in the artefacts depends on the clock, the
hostname or the run order - two generations are byte-identical (sha256
pinned by ``test_context_cache_explorer.py``).

CLI::

    python3 tools/context_cache_explorer.py --out runs/context-cache-explorer
    python3 tools/context_cache_explorer.py --check runs/context-cache-explorer
    python3 tools/context_cache_explorer.py --out DIR --json

Exit codes: ``0`` clean, ``1`` --check mismatch, ``2`` usage/environment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

SCHEMA = "l3-portfolio/context-cache-explorer/v1"
DEFAULT_OUT = Path("runs/context-cache-explorer")

# --------------------------------------------------------------------------
# The disclosed synthetic model. Every constant appears on the page.
# --------------------------------------------------------------------------
WORKLOAD = {
    "input_tokens_per_prompt": 8000,
    "output_tokens_per_prompt": 500,
    "prompts_per_batch": 1000,
}
PRICING = {  # USD per 1M tokens
    "input": 3.00,
    "cache_read": 0.75,  # 75% discount - the shape the citations report
    "output": 15.00,
}
TTFT_MODEL = {"floor_ms": 150.0, "prefill_ms": 850.0}
# ttft(h) = floor_ms + prefill_ms * (1 - h)
GRID_N = 20  # hit ratios 0%, 5%, ..., 95%

CITATIONS = [
    ("Prompt caching: the 90% discount most LLM apps aren't using",
     "https://llm-track.com/blog/prompt-caching-reduce-llm-cost"),
    ("Prompt caching cost savings in 2026: cut LLM costs 41-80%",
     "https://compresr.ai/blog/prompt-caching-cost-savings-cut-llm-costs"),
    ("Cached token pricing (glossary)",
     "https://www.infracost.io/resources/glossary/cached-token-pricing"),
    ("Radix-tree prefix caching in LLM serving: reducing TTFT",
     "https://www.onesourcecloud.net/cms/radix-tree-prefix-caching-llm-serving.html"),
    ("LLM latency decomposition: why TTFT and throughput are different problems",
     "https://tianpan.co/blog/2026-03-10-llm-latency-decomposition-ttft-vs-throughput"),
    ("Time to first token (TTFT): what drives LLM API latency",
     "https://lyceum.technology/magazine/time-to-first-token-what-actually-determines-llm/"),
]

# Dark-mode palette. Every TEXT fill must clear WCAG AA (4.5:1) against
# the background; the test recomputes the ratios from these literals.
PAL = {
    "bg": "#12141c",
    "fg": "#e8eaf0",
    "muted": "#aab2c5",
    "grid": "#2a2f3d",
    "cost": "#7cc4ff",
    "ttft": "#ffb454",
}

# Chart geometry (embedded in the model block so the JS moves the cursor
# with exactly the same numbers the server used to draw it).
GEO = {
    "w": 880, "h": 460,
    "ml": 70, "mr": 70, "mt": 52, "mb": 58,
    "cost_max": 32.0,   # USD per batch (cost(0) = 31.50)
    "ttft_max": 1000.0,  # ms (ttft(0) = 1000)
}


# --------------------------------------------------------------------------
# The model
# --------------------------------------------------------------------------
def cost_usd_per_batch(h: float) -> float:
    """USD for one 1,000-prompt batch at cache-hit ratio ``h``."""
    w, p = WORKLOAD, PRICING
    fresh = (1.0 - h) * w["input_tokens_per_prompt"]
    cached = h * w["input_tokens_per_prompt"]
    tokens_usd = (
        fresh * p["input"]
        + cached * p["cache_read"]
        + w["output_tokens_per_prompt"] * p["output"]
    )
    return tokens_usd / 1e6 * w["prompts_per_batch"]


def ttft_ms(h: float) -> float:
    """Median time-to-first-token in ms at cache-hit ratio ``h``."""
    return TTFT_MODEL["floor_ms"] + TTFT_MODEL["prefill_ms"] * (1.0 - h)


def hit_ratios() -> list[float]:
    return [round(i * 0.05, 2) for i in range(GRID_N)]


def build_curve() -> list[dict]:
    base_cost = cost_usd_per_batch(0.0)
    base_ttft = ttft_ms(0.0)
    curve = []
    for i, h in enumerate(hit_ratios()):
        c = cost_usd_per_batch(h)
        t = ttft_ms(h)
        curve.append({
            "i": i,
            "hit_ratio_pct": int(round(h * 100)),
            "hit_ratio": h,
            "cost_usd": round(c, 6),
            "ttft_ms": round(t, 6),
            "cost_saved_usd": round(base_cost - c, 6),
            "cost_saved_pct": round((base_cost - c) / base_cost * 100.0, 4),
            "ttft_saved_ms": round(base_ttft - t, 6),
            "ttft_saved_pct": round((base_ttft - t) / base_ttft * 100.0, 4),
        })
    return curve


def build_anchors(curve: list[dict]) -> dict:
    c0, c95 = curve[0], curve[-1]
    return {
        "cost_usd_at_0": c0["cost_usd"],
        "cost_usd_at_095": c95["cost_usd"],
        "cost_saved_usd_at_095": c95["cost_saved_usd"],
        "cost_saved_pct_at_095": c95["cost_saved_pct"],
        "ttft_ms_at_0": c0["ttft_ms"],
        "ttft_ms_at_095": c95["ttft_ms"],
        "ttft_saved_ms_at_095": c95["ttft_saved_ms"],
        "ttft_saved_pct_at_095": c95["ttft_saved_pct"],
    }


def build_results(curve: list[dict]) -> dict:
    return {
        "schema": SCHEMA,
        "generated_by": "tools/context_cache_explorer.py (deterministic, offline, zero-dependency)",
        "nature": "SYNTHETIC disclosed model - reproducible by formula, not a new measurement",
        "workload": WORKLOAD,
        "pricing_usd_per_mtok": PRICING,
        "ttft_model": TTFT_MODEL,
        "ttft_formula": "ttft_ms(h) = floor_ms + prefill_ms * (1 - h)",
        "cost_formula": "cost(h) = prompts * ((1-h)*in_tok*P_in + h*in_tok*P_cache + out_tok*P_out) / 1e6",
        "hit_ratio_grid_pct": [row["hit_ratio_pct"] for row in curve],
        "anchors": build_anchors(curve),
        "citations": [{"title": t, "url": u} for t, u in CITATIONS],
        "curve": curve,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "config": benchmark_config(),
        "config_sha256": config_sha256(),
    }


# --------------------------------------------------------------------------
# The SVG chart (accessible, dark mode, shape-coded series)
# --------------------------------------------------------------------------
def _x(i: int) -> float:
    return GEO["ml"] + (GEO["w"] - GEO["ml"] - GEO["mr"]) * i / (GRID_N - 1)


def _yc(v: float) -> float:
    return GEO["mt"] + (GEO["h"] - GEO["mt"] - GEO["mb"]) * (1.0 - v / GEO["cost_max"])


def _yt(v: float) -> float:
    return GEO["mt"] + (GEO["h"] - GEO["mt"] - GEO["mb"]) * (1.0 - v / GEO["ttft_max"])


def _fmt(v: float) -> str:
    s = f"{v:.10f}".rstrip("0").rstrip(".")
    return s if s else "0"


def build_svg(curve: list[dict]) -> str:
    a = build_anchors(curve)
    pw = GEO["w"] - GEO["ml"] - GEO["mr"]
    ph = GEO["h"] - GEO["mt"] - GEO["mb"]
    out: list[str] = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {GEO["w"]} {GEO["h"]}" '
        f'width="{GEO["w"]}" height="{GEO["h"]}" role="img" '
        f'aria-labelledby="cce-title cce-desc" font-family="ui-sans-serif, system-ui, sans-serif">'
    )
    out.append(
        '<title id="cce-title">Prompt-cache hit ratio versus token cost and TTFT</title>'
    )
    out.append(
        f'<desc id="cce-desc">Dual-axis line chart over a synthetic disclosed model. '
        f'The blue cost curve (circle markers) falls from ${a["cost_usd_at_0"]:.2f} to '
        f'${a["cost_usd_at_095"]:.2f} per 1,000-prompt batch as the prompt-cache hit ratio '
        f'rises from 0% to 95%. The amber TTFT curve (square markers) falls from '
        f'{a["ttft_ms_at_0"]:.0f} ms to {a["ttft_ms_at_095"]:.1f} ms. Series are coded by '
        f'COLOUR AND MARKER SHAPE, not colour alone.</desc>'
    )
    # background
    out.append(f'<rect x="0" y="0" width="{GEO["w"]}" height="{GEO["h"]}" fill="{PAL["bg"]}"/>')
    # gridlines + ticks
    for pct in (0, 20, 40, 60, 80, 95):
        i = pct // 5
        x = _x(i)
        out.append(
            f'<line x1="{_fmt(x)}" y1="{GEO["mt"]}" x2="{_fmt(x)}" y2="{GEO["mt"] + ph}" '
            f'stroke="{PAL["grid"]}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{_fmt(x)}" y="{GEO["mt"] + ph + 22}" fill="{PAL["muted"]}" '
            f'font-size="13" text-anchor="middle">{pct}%</text>'
        )
    for usd in (0, 8, 16, 24, 32):
        y = _yc(usd)
        out.append(
            f'<line x1="{GEO["ml"]}" y1="{_fmt(y)}" x2="{GEO["ml"] + pw}" y2="{_fmt(y)}" '
            f'stroke="{PAL["grid"]}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{GEO["ml"] - 8}" y="{_fmt(y + 4)}" fill="{PAL["muted"]}" '
            f'font-size="13" text-anchor="end">${usd}</text>'
        )
    for ms in (0, 250, 500, 750, 1000):
        y = _yt(ms)
        out.append(
            f'<text x="{GEO["ml"] + pw + 8}" y="{_fmt(y + 4)}" fill="{PAL["muted"]}" '
            f'font-size="13" text-anchor="start">{ms}</text>'
        )
    # axis titles
    out.append(
        f'<text x="{GEO["ml"] + pw / 2}" y="{GEO["h"] - 12}" fill="{PAL["fg"]}" '
        f'font-size="14" text-anchor="middle">prompt-cache hit ratio (%)</text>'
    )
    out.append(
        f'<text x="18" y="{GEO["mt"] + ph / 2}" fill="{PAL["fg"]}" font-size="14" '
        f'text-anchor="middle" transform="rotate(-90 18 {_fmt(GEO["mt"] + ph / 2)})">'
        f'USD per 1,000-prompt batch</text>'
    )
    out.append(
        f'<text x="{GEO["w"] - 16}" y="{GEO["mt"] + ph / 2}" fill="{PAL["fg"]}" '
        f'font-size="14" text-anchor="middle" transform="rotate(90 {GEO["w"] - 16} '
        f'{_fmt(GEO["mt"] + ph / 2)})">TTFT (ms)</text>'
    )
    # series polylines
    cost_pts = " ".join(f"{_fmt(_x(r['i']))},{_fmt(_yc(r['cost_usd']))}" for r in curve)
    ttft_pts = " ".join(f"{_fmt(_x(r['i']))},{_fmt(_yt(r['ttft_ms']))}" for r in curve)
    out.append(
        f'<polyline points="{cost_pts}" fill="none" stroke="{PAL["cost"]}" stroke-width="2.5"/>'
    )
    out.append(
        f'<polyline points="{ttft_pts}" fill="none" stroke="{PAL["ttft"]}" stroke-width="2.5"/>'
    )
    # markers: CIRCLES for cost, SQUARES for TTFT (shape-coded, not colour-only)
    for r in curve:
        cx, cy = _fmt(_x(r["i"])), _fmt(_yc(r["cost_usd"]))
        out.append(
            f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{PAL["cost"]}" '
            f'stroke="{PAL["bg"]}" stroke-width="1"/>'
        )
        tx, ty = _fmt(_x(r["i"])), _fmt(_yt(r["ttft_ms"]))
        out.append(
            f'<rect x="{_fmt(float(tx) - 3.5)}" y="{_fmt(float(ty) - 3.5)}" width="7" '
            f'height="7" fill="{PAL["ttft"]}" stroke="{PAL["bg"]}" stroke-width="1"/>'
        )
    # legend (colour + shape + text)
    ly = GEO["mt"] - 26
    out.append(
        f'<circle cx="{GEO["ml"] + 6}" cy="{ly}" r="5" fill="{PAL["cost"]}"/>'
        f'<text x="{GEO["ml"] + 18}" y="{ly + 4}" fill="{PAL["fg"]}" font-size="13">'
        f'token cost, USD per batch (circle markers)</text>'
    )
    out.append(
        f'<rect x="{GEO["ml"] + 380}" y="{ly - 5}" width="10" height="10" fill="{PAL["ttft"]}"/>'
        f'<text x="{GEO["ml"] + 396}" y="{ly + 4}" fill="{PAL["fg"]}" font-size="13">'
        f'TTFT, ms (square markers)</text>'
    )
    # direct end labels
    out.append(
        f'<text x="{_fmt(_x(GRID_N - 1) - 6)}" y="{_fmt(_yc(a["cost_usd_at_095"]) - 12)}" '
        f'fill="{PAL["cost"]}" font-size="13" text-anchor="end">${a["cost_usd_at_095"]:.2f}</text>'
    )
    out.append(
        f'<text x="{_fmt(_x(GRID_N - 1) - 6)}" y="{_fmt(_yt(a["ttft_ms_at_095"]) + 20)}" '
        f'fill="{PAL["ttft"]}" font-size="13" text-anchor="end">{a["ttft_ms_at_095"]:.1f} ms</text>'
    )
    # cursor markers (JS moves these; drawn at h=50% so the static SVG is meaningful)
    i50 = 10
    cx50, cy50 = _fmt(_x(i50)), _fmt(_yc(curve[i50]["cost_usd"]))
    ty50 = _fmt(_yt(curve[i50]["ttft_ms"]))
    out.append(
        f'<g id="cce-cursor-cost" transform="translate({cx50} {cy50})">'
        f'<circle r="7" fill="none" stroke="{PAL["cost"]}" stroke-width="2.5"/></g>'
    )
    out.append(
        f'<g id="cce-cursor-ttft" transform="translate({_fmt(_x(i50))} {ty50})">'
        f'<rect x="-6" y="-6" width="12" height="12" fill="none" stroke="{PAL["ttft"]}" '
        f'stroke-width="2.5"/></g>'
    )
    out.append("</svg>")
    return "\n".join(out)


# --------------------------------------------------------------------------
# The interactive HTML page
# --------------------------------------------------------------------------
HTML_CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: #12141c; color: #e8eaf0;
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; line-height: 1.55; }
main { max-width: 960px; margin: 0 auto; padding: 24px 20px 64px; }
h1 { font-size: 1.6rem; margin: 8px 0 4px; }
h2 { font-size: 1.15rem; margin: 28px 0 8px; }
.lede { color: #aab2c5; margin: 0 0 20px; }
.panel { background: #1a1d29; border: 1px solid #2a2f3d; border-radius: 10px;
  padding: 16px 18px; margin: 16px 0; }
.controls { display: flex; flex-wrap: wrap; gap: 16px; align-items: center; }
.controls label { font-weight: 600; }
input[type="range"] { flex: 1 1 260px; accent-color: #7cc4ff; }
.readouts { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px; margin-top: 14px; }
.readout { background: #12141c; border: 1px solid #2a2f3d; border-radius: 8px;
  padding: 10px 12px; }
.readout .k { color: #aab2c5; font-size: 0.8rem; display: block; }
.readout .v { font-size: 1.25rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.readout .v.cost { color: #7cc4ff; }
.readout .v.ttft { color: #ffb454; }
.readout .v.save { color: #8ce99a; }
code, .formula { font-family: ui-monospace, monospace; background: #12141c;
  border: 1px solid #2a2f3d; border-radius: 6px; padding: 2px 6px; font-size: 0.9em; }
.formula { display: block; padding: 10px 12px; margin: 8px 0; overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 0.92rem; }
th, td { border: 1px solid #2a2f3d; padding: 6px 10px; text-align: left; }
th { color: #aab2c5; }
ul.cites { padding-left: 20px; }
ul.cites a { color: #7cc4ff; }
footer { color: #aab2c5; font-size: 0.85rem; margin-top: 28px;
  border-top: 1px solid #2a2f3d; padding-top: 12px; }
:focus-visible { outline: 3px solid #7cc4ff; outline-offset: 2px; }
svg { max-width: 100%; height: auto; display: block; margin: 0 auto; }
"""

HTML_JS = """
(function () {
  var model = JSON.parse(document.getElementById("cce-model").textContent);
  var slider = document.getElementById("cce-slider");
  var el = {
    h: document.getElementById("cce-h"),
    cost: document.getElementById("cce-cost"),
    ttft: document.getElementById("cce-ttft"),
    costSaved: document.getElementById("cce-cost-saved"),
    ttftSaved: document.getElementById("cce-ttft-saved")
  };
  var curCost = document.getElementById("cce-cursor-cost");
  var curTtft = document.getElementById("cce-cursor-ttft");
  var geo = model.geometry;
  var w = model.workload, p = model.pricing_usd_per_mtok, t = model.ttft_model;

  function cost(h) {
    var fresh = (1 - h) * w.input_tokens_per_prompt;
    var cached = h * w.input_tokens_per_prompt;
    var usd = (fresh * p.input + cached * p.cache_read
      + w.output_tokens_per_prompt * p.output) / 1e6;
    return usd * w.prompts_per_batch;
  }
  function ttft(h) { return t.floor_ms + t.prefill_ms * (1 - h); }
  function px(i) { return geo.ml + (geo.w - geo.ml - geo.mr) * i / (geo.n - 1); }
  function pyC(v) { return geo.mt + (geo.h - geo.mt - geo.mb) * (1 - v / geo.cost_max); }
  function pyT(v) { return geo.mt + (geo.h - geo.mt - geo.mb) * (1 - v / geo.ttft_max); }

  function render() {
    var pct = parseInt(slider.value, 10);
    var h = pct / 100;
    var i = pct / 5;
    var c = cost(h), tc = ttft(h);
    var c0 = cost(0), t0 = ttft(0);
    el.h.textContent = pct + "%";
    el.cost.textContent = "$" + c.toFixed(2);
    el.ttft.textContent = tc.toFixed(1) + " ms";
    el.costSaved.textContent = ((c0 - c) / c0 * 100).toFixed(1) + "% saved";
    el.ttftSaved.textContent = ((t0 - tc) / t0 * 100).toFixed(1) + "% saved";
    curCost.setAttribute("transform", "translate(" + px(i) + " " + pyC(c) + ")");
    curTtft.setAttribute("transform", "translate(" + px(i) + " " + pyT(tc) + ")");
  }
  slider.addEventListener("input", render);
  render();
})();
"""


def build_html(curve: list[dict], svg: str) -> str:
    a = build_anchors(curve)
    w, p, t = WORKLOAD, PRICING, TTFT_MODEL
    model = {
        "schema": SCHEMA,
        "workload": w,
        "pricing_usd_per_mtok": p,
        "ttft_model": t,
        "geometry": dict(GEO, n=GRID_N),
        "curve": curve,
    }
    cites = "\n".join(
        f'<li><a href="{u}">{title}</a> <span class="lede">({u})</span></li>'
        for title, u in CITATIONS
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Context-window cost &amp; cache-hit explorer - AI-eval portfolio</title>
<meta name="description" content="Interactive explorer: prompt-cache hit ratio 0-95% versus token cost and TTFT on a disclosed synthetic model. Zero dependencies, fully offline.">
<style>{HTML_CSS}</style>
</head>
<body>
<main>
<h1>Context-window cost &amp; cache-hit explorer</h1>
<p class="lede">How much does a prompt cache buy you? Drag the slider: every
readout and the chart cursor recompute live from the disclosed formula below.
The numbers are a <strong>synthetic, reproducible model</strong> - not a new
measurement - built so the SHAPE of cache economics is felt before reading
the measured runs. Schema <code>{SCHEMA}</code>.</p>

<div class="panel">
<div class="controls">
<label for="cce-slider">Prompt-cache hit ratio:
<output id="cce-h" for="cce-slider">50%</output></label>
<input type="range" id="cce-slider" min="0" max="95" step="5" value="50"
 aria-describedby="cce-formulas">
</div>
<div class="readouts">
<div class="readout"><span class="k">Token cost (1,000-prompt batch)</span>
<span class="v cost" id="cce-cost">${_interpolated_default():.2f}</span></div>
<div class="readout"><span class="k">Median TTFT</span>
<span class="v ttft" id="cce-ttft">{ttft_ms(0.5):.1f} ms</span></div>
<div class="readout"><span class="k">Cost saving vs 0% cache</span>
<span class="v save" id="cce-cost-saved">{curve[10]["cost_saved_pct"]:.1f}% saved</span></div>
<div class="readout"><span class="k">TTFT saving vs 0% cache</span>
<span class="v save" id="cce-ttft-saved">{curve[10]["ttft_saved_pct"]:.1f}% saved</span></div>
</div>
</div>

<div class="panel" id="cce-chart">
{svg}
</div>

<h2 id="cce-formulas">The formulas (disclosed, no hidden constants)</h2>
<div class="panel">
<span class="formula">cost(h) = {w["prompts_per_batch"]} x ((1-h) x {w["input_tokens_per_prompt"]} x ${p["input"]:.2f}/M + h x {w["input_tokens_per_prompt"]} x ${p["cache_read"]:.2f}/M cache-read + {w["output_tokens_per_prompt"]} x ${p["output"]:.2f}/M) / 1e6</span>
<span class="formula">ttft_ms(h) = {t["floor_ms"]:.0f} + {t["prefill_ms"]:.0f} x (1 - h)</span>
<p>Workload: {w["input_tokens_per_prompt"]:,} input + {w["output_tokens_per_prompt"]} output tokens
per prompt, {w["prompts_per_batch"]:,} prompts per batch. Pricing: ${p["input"]:.2f}/M input,
${p["cache_read"]:.2f}/M cache-read (a {100 - int(p["cache_read"] / p["input"] * 100)}% discount),
${p["output"]:.2f}/M output. Anchors: cost 0% = <strong>${a["cost_usd_at_0"]:.2f}</strong>,
95% = <strong>${a["cost_usd_at_095"]:.2f}</strong> (-{a["cost_saved_pct_at_095"]:.1f}%);
TTFT 0% = <strong>{a["ttft_ms_at_0"]:.0f} ms</strong>, 95% =
<strong>{a["ttft_ms_at_095"]:.1f} ms</strong> (-{a["ttft_saved_pct_at_095"]:.1f}%).</p>
<p>The TTFT law is linear and conservative: a real prefix cache reuses the KV
blocks it has (see the radix-tree citation), so measured curves are usually
CONVEX - fast gains early, a floor at the end. This model keeps the floor at
{t["floor_ms"]:.0f} ms (queue + network) and charges full prefill for the
uncached remainder.</p>
</div>

<h2>What this does NOT claim</h2>
<div class="panel">
<ul>
<li>No request was run for this page: the curve is the formula above, evaluated
at 20 grid points, byte-reproducible (two generations are sha256-identical).</li>
<li>Cost is per batch, not per dollar of revenue; no latency SLO is enforced
here (the measured SLO table lives on the tradeoff calculator).</li>
<li>Cache-read pricing is a disclosed assumption in the shape the citations
report (75-90% discounts), not a quoted vendor price.</li>
</ul>
</div>

<h2>Citations (live URLs, fetched via search_hub at authoring time)</h2>
<ul class="cites">
{cites}
</ul>

<footer>Generated by <code>tools/context_cache_explorer.py</code> - deterministic,
offline, zero dependencies. Schema <code>{SCHEMA}</code>. The chart is
dark-mode by design; series are coded by colour AND marker shape.</footer>
</main>
<script type="application/json" id="cce-model">{json.dumps(model, separators=(",", ":"))}</script>
<script>{HTML_JS}</script>
</body>
</html>
"""


def _interpolated_default() -> float:
    """The h=50% cost readout baked into the static HTML (JS overwrites it)."""
    return cost_usd_per_batch(0.5)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def render_all() -> dict[str, str]:
    curve = build_curve()
    svg = build_svg(curve)
    return {
        "chart.svg": svg + "\n",
        "index.html": build_html(curve, svg),
        "results.json": json.dumps(build_results(curve), indent=1) + "\n",
    }


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Context-window cost & cache-hit explorer (offline generator)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help=f"output directory (default {DEFAULT_OUT})")
    ap.add_argument("--check", type=Path, default=None, metavar="DIR",
                    help="regenerate into a temp dir and compare sha256 of all "
                         "three artefacts against DIR; rc 0 match, 1 mismatch")
    ap.add_argument("--json", action="store_true",
                    help="print the anchors + curve summary as JSON")
    args = ap.parse_args(argv)

    try:
        rendered = render_all()
    except Exception as exc:  # noqa: BLE001
        print(f"render error: {exc}", file=sys.stderr)
        return 2

    if args.check is not None:
        target = args.check
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "out"
            tmp.mkdir(parents=True)
            for name, text in rendered.items():
                (tmp / name).write_text(text, encoding="utf-8")
            mismatches = []
            for name in rendered:
                live, fresh = target / name, tmp / name
                if not live.exists():
                    mismatches.append(f"{name}: missing")
                elif sha256_file(live) != sha256_file(fresh):
                    mismatches.append(f"{name}: sha256 differs")
        if mismatches:
            print(json.dumps({"ok": False, "mismatches": mismatches}, indent=1))
            return 1
        print(json.dumps({"ok": True, "compared": sorted(rendered)}, indent=1))
        return 0

    args.out.mkdir(parents=True, exist_ok=True)
    for name, text in rendered.items():
        (args.out / name).write_text(text, encoding="utf-8")

    if args.json:
        curve = build_curve()
        print(json.dumps({
            "schema": SCHEMA,
            "out": str(args.out),
            "files": {n: len(t.encode("utf-8")) for n, t in rendered.items()},
            "anchors": build_anchors(curve),
        }, indent=1))
    else:
        print(f"wrote {len(rendered)} artefacts to {args.out}: "
              + ", ".join(sorted(rendered)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# --- prompt-cache gate provenance API (verify_prompt_cache_repro.py) -----
# HARNESS_API: SEED, SEED_POLICY, ARTIFACT_METADATA_FIELDS,
# benchmark_config(), config_sha256().

SEED = None  # unseeded deterministic tool - no RNG

SEED_POLICY = (
    "unseeded deterministic sweep - pure closed-form formulas over fixed workload and pricing constants; no RNG; timestamp-free results.json"
)

ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def _canonical_order(value):
    if isinstance(value, dict):
        ordered = sorted(value.items(), key=lambda kv: kv[0].encode("utf-16-be"))
        return {k: _canonical_order(v) for k, v in ordered}
    if isinstance(value, list):
        return [_canonical_order(item) for item in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _canonical_json(value):
    return json.dumps(_canonical_order(value), sort_keys=False,
                      separators=(",", ":"), ensure_ascii=False)


def benchmark_config() -> dict:
    """Public module constants are this tool's benchmark configuration.

    Presentation-only constants (CSS/JS/palette) are excluded: the config
    is the provenance of the numbers, not of the rendering.
    """
    raw = {k: v for k, v in sorted(globals().items())
           if k.isupper() and not k.startswith("_")
           and k not in ("HTML_CSS", "HTML_JS", "PAL")
           and isinstance(v, (str, int, float, bool, type(None), list, tuple, dict))}
    return json.loads(json.dumps(raw, sort_keys=True))


def config_sha256() -> str:
    import hashlib
    return hashlib.sha256(
        _canonical_json(benchmark_config()).encode("utf-8")).hexdigest()
