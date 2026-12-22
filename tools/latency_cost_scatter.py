#!/usr/bin/env python3
"""latency_cost_scatter.py — interactive model latency-vs-cost scatter generator.

Offline, stdlib-only, deterministic generator for the AI-eval portfolio. It
renders a DARK-THEME, keyboard-navigable SVG scatter of a DISCLOSED SYNTHETIC
model census on three axes at once:

  x      throughput (output tokens / second, linear)
  y      cost (USD per 1M tokens, log10 — the field spans ~500x)
  size   accuracy (%) — radius, monotone in accuracy
  colour efficiency frontier membership (3-objective dominance)

Artefacts written into ``--out``:

* ``index.html``   — self-contained page: inline accessible SVG, per-point
  keyboard focus + tooltip, arrow-key roving focus, tier filter checkboxes that
  recompute the frontier over the VISIBLE subset. Zero external resources
  (no CDN, no ``src=``, no ``@import``).
* ``chart.svg``    — the same SVG, standalone.
* ``results.json`` — the census, the derived frontier/dominated split and the
  anchors.

The numbers are SYNTHETIC: a disclosed fixed table, not a measurement. They
exist so the SHAPE of the latency/cost/accuracy trade is felt before the
measured runs. Determinism law: nothing depends on clock, hostname or run
order — two generations are byte-identical.

CLI::

    python3 tools/latency_cost_scatter.py --out runs/latency-cost-scatter
    python3 tools/latency_cost_scatter.py --check runs/latency-cost-scatter
    python3 tools/latency_cost_scatter.py --out DIR --json

Exit codes: ``0`` clean, ``1`` --check mismatch, ``2`` usage/environment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

SCHEMA = "l3-portfolio/latency-cost-scatter/v1"
DEFAULT_OUT = Path("runs/latency-cost-scatter")

# --------------------------------------------------------------------------
# The disclosed synthetic census: (name, tier, tok/s, USD/1M tok, accuracy %)
# --------------------------------------------------------------------------
MODELS: tuple[tuple[str, str, float, float, float], ...] = (
    ("reasoning-slow", "frontier", 24.0, 22.00, 93.0),
    ("frontier-xl", "frontier", 42.0, 18.00, 91.5),
    ("frontier-pro", "frontier", 58.0, 12.50, 89.0),
    ("frontier-fast", "frontier", 96.0, 5.00, 86.5),
    ("speculative-xl", "frontier", 140.0, 9.00, 90.5),
    ("legacy-xl", "frontier", 30.0, 25.00, 88.0),
    ("mid-balanced", "mid", 120.0, 2.20, 82.0),
    ("mid-cheap", "mid", 165.0, 0.90, 78.5),
    ("mid-premium", "mid", 80.0, 3.40, 79.0),
    ("open-dense-32b", "open", 88.0, 0.55, 80.5),
    ("open-moe-35b-a3b", "open", 240.0, 0.35, 79.5),
    ("long-ctx-70b", "open", 60.0, 1.20, 84.0),
    ("batch-econ", "open", 45.0, 0.12, 72.0),
    ("distilled-14b", "open", 190.0, 0.25, 74.0),
    ("open-dense-13b", "open", 150.0, 0.30, 70.0),
    ("small-instruct-8b", "open", 310.0, 0.18, 71.0),
    ("chat-tuned-7b", "open", 210.0, 0.20, 68.0),
    ("small-instruct-3b", "open", 520.0, 0.08, 63.5),
    ("edge-3b-q4", "edge", 400.0, 0.10, 55.0),
    ("edge-1b", "edge", 780.0, 0.04, 52.0),
)
TIERS: tuple[str, ...] = ("frontier", "mid", "open", "edge")

CITATIONS = (
    ("Best LLMs in 2026: full model comparison, pricing and cost calculator "
     "(blended $/1M tokens, ~100x price spread)",
     "https://santageai.com/learn/research/llm-comparison"),
    ("Best LLMs March 2026 — benchmark quality vs inference cost scatter",
     "https://futureagi.com/blog/best-llms-march-2026/"),
    ("Pareto efficiency (dominance definition)",
     "https://en.wikipedia.org/wiki/Pareto_efficiency"),
)

# --------------------------------------------------------------------------
# Geometry / palette
# --------------------------------------------------------------------------
W, H = 880, 520
ML, MT, MB, MR = 78, 28, 62, 28
BG = "#101418"
PANEL = "#161b22"
TEXT = "#e5e7eb"
MUTED = "#94a3b8"
GRID = "#374151"
ACCENT = "#4ade80"
TIER_FILL = {
    "frontier": "#f472b6",
    "mid": "#60a5fa",
    "open": "#fbbf24",
    "edge": "#a78bfa",
}


# --------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------
def census() -> list[dict]:
    """The census as records, in table order (deterministic)."""
    return [
        {
            "name": name,
            "tier": tier,
            "throughput_tok_per_s": thr,
            "cost_usd_per_mtok": cost,
            "accuracy_pct": acc,
            "acc_per_usd": round(acc / cost, 4),
        }
        for name, tier, thr, cost, acc in MODELS
    ]


def dominates(a: dict, b: dict) -> bool:
    """3-objective dominance: faster-or-equal, cheaper-or-equal, at least as
    accurate, with at least one strict."""
    return (
        a["throughput_tok_per_s"] >= b["throughput_tok_per_s"]
        and a["cost_usd_per_mtok"] <= b["cost_usd_per_mtok"]
        and a["accuracy_pct"] >= b["accuracy_pct"]
        and (
            a["throughput_tok_per_s"] > b["throughput_tok_per_s"]
            or a["cost_usd_per_mtok"] < b["cost_usd_per_mtok"]
            or a["accuracy_pct"] > b["accuracy_pct"]
        )
    )


def frontier(records: list[dict]) -> list[int]:
    """Indices of non-dominated records, ordered (cost asc, name asc)."""
    n = len(records)
    keep = [
        i
        for i in range(n)
        if not any(dominates(records[j], records[i]) for j in range(n) if j != i)
    ]
    keep.sort(key=lambda i: (records[i]["cost_usd_per_mtok"], records[i]["name"]))
    return keep


def build_results() -> dict:
    recs = census()
    front = frontier(recs)
    front_set = set(front)
    for i, r in enumerate(recs):
        r["frontier"] = i in front_set
    cheapest = min(recs, key=lambda r: r["cost_usd_per_mtok"])
    fastest = max(recs, key=lambda r: r["throughput_tok_per_s"])
    best_acc = max(recs, key=lambda r: r["accuracy_pct"])
    best_value = max(recs, key=lambda r: r["acc_per_usd"])
    return {
        "schema": SCHEMA,
        "synthetic": True,
        "axes": {
            "x": "throughput_tok_per_s (linear)",
            "y": "cost_usd_per_mtok (log10)",
            "size": "accuracy_pct (radius, monotone)",
            "colour": "efficiency frontier membership (3-objective dominance)",
        },
        "tiers": list(TIERS),
        "models": recs,
        "frontier": [recs[i]["name"] for i in front],
        "dominated": sorted(r["name"] for i, r in enumerate(recs) if i not in front_set),
        "anchors": {
            "n_models": len(recs),
            "n_frontier": len(front),
            "cheapest": cheapest["name"],
            "fastest": fastest["name"],
            "most_accurate": best_acc["name"],
            "best_acc_per_usd": best_value["name"],
            "cost_spread_x": round(
                max(r["cost_usd_per_mtok"] for r in recs)
                / min(r["cost_usd_per_mtok"] for r in recs),
                2,
            ),
            "throughput_spread_x": round(
                max(r["throughput_tok_per_s"] for r in recs)
                / min(r["throughput_tok_per_s"] for r in recs),
                2,
            ),
        },
    }


# --------------------------------------------------------------------------
# SVG
# --------------------------------------------------------------------------
def _esc(s: object) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _span(vals: list[float], floor: float | None = None) -> tuple[float, float]:
    """Padded span; ``floor`` clamps the low end (throughput cannot be < 0,
    so a padded axis must never render a negative tick)."""
    lo, hi = min(vals), max(vals)
    r = hi - lo
    if r <= 0:
        lo, hi, r = lo - 0.5, hi + 0.5, 1.0
    low = lo - 0.05 * r
    if floor is not None and lo >= floor:
        low = max(low, floor)
    return low, hi + 0.05 * r


def _log_span(vals: list[float]) -> tuple[float, float]:
    return math.log10(min(vals)) - 0.1, math.log10(max(vals)) + 0.1


def _nice_ticks(lo: float, hi: float, target: int = 5) -> list[float]:
    """1-2-5 nice ticks inside [lo, hi]; never an axis tick outside the data."""
    span = hi - lo
    if span <= 0:
        return [lo]
    raw = span / max(target - 1, 1)
    mag = 10.0 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1.0, 2.0, 2.5, 5.0, 10.0) if m * mag >= raw)
    first = math.ceil(lo / step - 1e-9) * step
    out: list[float] = []
    v = first
    while v <= hi + 1e-9:
        out.append(round(v, 10))
        v += step
    return out or [lo, hi]


def _log_ticks(lo: float, hi: float) -> list[float]:
    """Whole decades 10**d inside the log span (d integer)."""
    out: list[float] = []
    d = math.ceil(math.log10(lo) - 1e-9)
    while 10.0**d <= hi + 1e-9:
        out.append(10.0**d)
        d += 1
    return out or [lo, hi]


def _point_label(r: dict) -> str:
    return (
        "%s (%s): %.0f tok/s, $%.2f per 1M tokens, %.1f%% accuracy, "
        "%.1f accuracy points per USD, %s"
        % (
            r["name"],
            r["tier"],
            r["throughput_tok_per_s"],
            r["cost_usd_per_mtok"],
            r["accuracy_pct"],
            r["acc_per_usd"],
            "on the efficiency frontier" if r["frontier"] else "dominated",
        )
    )


def build_svg(res: dict) -> str:
    recs = res["models"]
    plot_w = W - ML - MR
    plot_h = H - MT - MB
    xlo, xhi = _span([r["throughput_tok_per_s"] for r in recs], floor=0.0)
    ylo, yhi = _log_span([r["cost_usd_per_mtok"] for r in recs])
    xticks = _nice_ticks(xlo, xhi)
    yticks = _log_ticks(10.0**ylo, 10.0**yhi)
    amin = min(r["accuracy_pct"] for r in recs)
    amax = max(r["accuracy_pct"] for r in recs)
    arange = (amax - amin) or 1.0

    def px(v: float) -> float:
        return ML + (v - xlo) / (xhi - xlo) * plot_w

    def py(v: float) -> float:
        return MT + plot_h * (1 - (math.log10(v) - ylo) / (yhi - ylo))

    def radius(acc: float) -> float:
        return 5.0 + 11.0 * (acc - amin) / arange

    title = "Model latency vs cost scatter — %d synthetic models" % len(recs)
    p: list[str] = ['<?xml version="1.0" encoding="UTF-8"?>']
    p.append(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" '
        'height="%d" role="img" aria-labelledby="lcs-title lcs-desc" '
        'class="lcs-svg">' % (W, H, W, H)
    )
    p.append('<title id="lcs-title">%s</title>' % _esc(title))
    p.append(
        '<desc id="lcs-desc">Scatter of %d synthetic models. x axis: output '
        "throughput in tokens per second (linear). y axis: cost in USD per 1M "
        "tokens (log scale). Marker radius encodes accuracy. Markers ringed in "
        "green are on the three-objective efficiency frontier; %d of %d models "
        "are. Every marker is focusable and carries its own title.</desc>"
        % (len(recs), res["anchors"]["n_frontier"], len(recs))
    )
    p.append('<rect width="100%%" height="100%%" fill="%s"/>' % BG)

    # gridlines + ticks: x block first, then y block (document-order law)
    for v in xticks:
        x = px(v)
        p.append(
            '<line x1="%.2f" y1="%d" x2="%.2f" y2="%d" stroke="%s" '
            'stroke-width="1"/>' % (x, MT, x, MT + plot_h, GRID)
        )
        p.append(
            '<text class="tick" x="%.2f" y="%d" fill="%s" font-size="11" '
            'text-anchor="middle">%g</text>' % (x, MT + plot_h + 18, MUTED, v)
        )
    for v in yticks:
        y = py(v)
        p.append(
            '<line x1="%d" y1="%.2f" x2="%d" y2="%.2f" stroke="%s" '
            'stroke-width="1"/>' % (ML, y, ML + plot_w, y, GRID)
        )
        p.append(
            '<text class="tick" x="%d" y="%.2f" fill="%s" font-size="11" '
            'text-anchor="end">$%g</text>' % (ML - 8, y + 4, MUTED, v)
        )
    # axis frame
    p.append(
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.5"/>'
        % (ML, MT + plot_h, ML + plot_w, MT + plot_h, MUTED)
    )
    p.append(
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.5"/>'
        % (ML, MT, ML, MT + plot_h, MUTED)
    )
    p.append(
        '<text x="%d" y="%d" fill="%s" font-size="12" text-anchor="middle">'
        "throughput (output tokens / second, higher is faster)</text>"
        % (ML + plot_w // 2, H - 16, TEXT)
    )
    p.append(
        '<text x="18" y="%d" fill="%s" font-size="12" text-anchor="middle" '
        'transform="rotate(-90 18 %d)">cost (USD / 1M tokens, log scale)</text>'
        % (MT + plot_h // 2, TEXT, MT + plot_h // 2)
    )

    # legend, ABOVE the plot so it never sits on top of the frontier cluster
    lx = ML
    ly = MT - 16
    for tier in TIERS:
        p.append(
            '<circle cx="%.1f" cy="%d" r="5" fill="%s"/>' % (lx, ly, TIER_FILL[tier])
        )
        p.append(
            '<text x="%.1f" y="%d" fill="%s" font-size="11">%s</text>'
            % (lx + 9, ly + 4, TEXT, _esc(tier))
        )
        lx += 26 + 7 * len(tier)
    p.append(
        '<circle cx="%.1f" cy="%d" r="6" fill="none" stroke="%s" '
        'stroke-width="2.5"/>' % (lx + 4, ly, ACCENT)
    )
    p.append(
        '<text x="%.1f" y="%d" fill="%s" font-size="11">efficiency frontier</text>'
        % (lx + 14, ly + 4, ACCENT)
    )

    # points: dominated first, frontier on top; each focusable with its own title
    order = [i for i, r in enumerate(recs) if not r["frontier"]] + [
        i for i, r in enumerate(recs) if r["frontier"]
    ]
    for i in order:
        r = recs[i]
        label = _point_label(r)
        p.append(
            '<g class="pt%s" data-i="%d" data-tier="%s" tabindex="0" '
            'role="button" aria-label="%s">'
            % (" is-frontier" if r["frontier"] else "", i, _esc(r["tier"]), _esc(label))
        )
        p.append(
            '<circle class="dot" cx="%.2f" cy="%.2f" r="%.2f" fill="%s" '
            'stroke="%s" stroke-width="%.1f"/>'
            % (
                px(r["throughput_tok_per_s"]),
                py(r["cost_usd_per_mtok"]),
                radius(r["accuracy_pct"]),
                TIER_FILL[r["tier"]],
                ACCENT if r["frontier"] else BG,
                2.5 if r["frontier"] else 1.0,
            )
        )
        p.append("<title>%s</title>" % _esc(label))
        p.append("</g>")
    p.append("</svg>")
    return "\n".join(p)


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------
HTML_CSS = """
:root{color-scheme:dark}
body{margin:0;background:#0b0f13;color:#e5e7eb;
font:15px/1.55 ui-sans-serif,system-ui,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:960px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:1.6rem;margin:.2em 0 .4em}
h2{font-size:1.15rem;margin:1.8em 0 .5em}
.lede{color:#94a3b8;max-width:74ch}
.panel{background:#161b22;border:1px solid #263040;border-radius:10px;
padding:14px 16px;margin:14px 0}
fieldset{border:0;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:14px;
align-items:center}
legend{font-weight:600;padding:0 0 6px}
label{display:inline-flex;align-items:center;gap:6px;min-height:32px}
input[type=checkbox]{width:18px;height:18px;accent-color:#4ade80}
.count{color:#94a3b8;font-variant-numeric:tabular-nums}
.lcs-svg{display:block;width:100%;height:auto;max-width:100%}
.pt{cursor:pointer;outline:none}
.pt[hidden]{display:none}
.pt:focus .dot,.pt:hover .dot{stroke:#ffffff;stroke-width:3}
#lcs-tip{position:absolute;z-index:5;max-width:300px;background:#0b0f13;
border:1px solid #4ade80;border-radius:8px;padding:8px 10px;font-size:13px;
line-height:1.4;pointer-events:none;box-shadow:0 6px 20px rgba(0,0,0,.6)}
#lcs-tip[hidden]{display:none}
#lcs-tip b{color:#4ade80}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border-bottom:1px solid #263040;padding:6px 8px;text-align:right}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
th{color:#94a3b8;font-weight:600}
code{background:#0b0f13;border:1px solid #263040;border-radius:4px;padding:1px 4px}
a{color:#7dd3fc}
footer{color:#94a3b8;font-size:13px;margin-top:28px}
"""

HTML_JS = """
(function () {
  var model = JSON.parse(document.getElementById("lcs-model").textContent);
  var recs = model.models;
  var pts = Array.prototype.slice.call(document.querySelectorAll(".pt"));
  var tip = document.getElementById("lcs-tip");
  var count = document.getElementById("lcs-count");
  var boxes = Array.prototype.slice.call(
    document.querySelectorAll("input[data-tier]"));

  function dominates(a, b) {
    return a.throughput_tok_per_s >= b.throughput_tok_per_s &&
      a.cost_usd_per_mtok <= b.cost_usd_per_mtok &&
      a.accuracy_pct >= b.accuracy_pct &&
      (a.throughput_tok_per_s > b.throughput_tok_per_s ||
       a.cost_usd_per_mtok < b.cost_usd_per_mtok ||
       a.accuracy_pct > b.accuracy_pct);
  }

  function show(g) {
    var r = recs[parseInt(g.getAttribute("data-i"), 10)];
    tip.innerHTML = "<b>" + r.name + "</b> (" + r.tier + ")<br>" +
      r.throughput_tok_per_s.toFixed(0) + " tok/s &middot; $" +
      r.cost_usd_per_mtok.toFixed(2) + " / 1M tok<br>" +
      r.accuracy_pct.toFixed(1) + "% accuracy &middot; " +
      r.acc_per_usd.toFixed(1) + " acc pts / USD<br>" +
      (g.classList.contains("is-frontier") ? "efficiency frontier"
                                           : "dominated");
    var box = g.getBoundingClientRect();
    tip.hidden = false;
    var left = window.scrollX + box.right + 10;
    var top = window.scrollY + box.top - 8;
    if (left + tip.offsetWidth > window.scrollX + document.documentElement.clientWidth) {
      left = window.scrollX + box.left - tip.offsetWidth - 10;
    }
    tip.style.left = Math.max(8, left) + "px";
    tip.style.top = Math.max(8, top) + "px";
  }
  function hide() { tip.hidden = true; }

  function visible() {
    return pts.filter(function (g) { return !g.hasAttribute("hidden"); });
  }

  function applyFilter() {
    var on = {};
    boxes.forEach(function (b) { on[b.getAttribute("data-tier")] = b.checked; });
    var shown = pts.filter(function (g) {
      var keep = on[g.getAttribute("data-tier")];
      if (keep) { g.removeAttribute("hidden"); } else { g.setAttribute("hidden", "hidden"); }
      return keep;
    });
    // frontier recomputed over the VISIBLE subset only
    var vis = shown.map(function (g) {
      return recs[parseInt(g.getAttribute("data-i"), 10)];
    });
    var nFront = 0;
    shown.forEach(function (g, i) {
      var dom = vis.some(function (o, j) { return j !== i && dominates(o, vis[i]); });
      if (!dom) { nFront += 1; }
      g.classList.toggle("is-frontier", !dom);
      var dot = g.querySelector(".dot");
      dot.setAttribute("stroke", dom ? "#101418" : "#4ade80");
      dot.setAttribute("stroke-width", dom ? "1" : "2.5");
      // keep the accessible name + <title> in step with the live verdict
      var t = g.querySelector("title");
      var cut = t.textContent.lastIndexOf(", ");
      t.textContent = t.textContent.slice(0, cut + 2) +
        (dom ? "dominated" : "on the efficiency frontier");
      g.setAttribute("aria-label", t.textContent);
    });
    count.textContent = shown.length + " of " + recs.length +
      " models shown, " + nFront + " on the frontier";
    hide();
  }

  pts.forEach(function (g) {
    g.addEventListener("focus", function () { show(g); });
    g.addEventListener("blur", hide);
    g.addEventListener("mouseenter", function () { show(g); });
    g.addEventListener("mouseleave", hide);
    g.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") { hide(); return; }
      var vis = visible();
      var at = vis.indexOf(g);
      if (at < 0) { return; }
      var next = -1;
      if (ev.key === "ArrowRight" || ev.key === "ArrowDown") { next = at + 1; }
      else if (ev.key === "ArrowLeft" || ev.key === "ArrowUp") { next = at - 1; }
      else if (ev.key === "Home") { next = 0; }
      else if (ev.key === "End") { next = vis.length - 1; }
      if (next < 0 || next >= vis.length) { return; }
      ev.preventDefault();
      vis[next].focus();
    });
  });
  boxes.forEach(function (b) { b.addEventListener("change", applyFilter); });
  applyFilter();
})();
"""


def _rows_html(res: dict) -> str:
    rows = []
    for r in res["models"]:
        rows.append(
            "<tr><td>%s</td><td>%s</td><td>%.0f</td><td>$%.2f</td><td>%.1f</td>"
            "<td>%.1f</td><td>%s</td></tr>"
            % (
                _esc(r["name"]),
                _esc(r["tier"]),
                r["throughput_tok_per_s"],
                r["cost_usd_per_mtok"],
                r["accuracy_pct"],
                r["acc_per_usd"],
                "frontier" if r["frontier"] else "dominated",
            )
        )
    return "\n".join(rows)


def build_html(res: dict, svg: str) -> str:
    a = res["anchors"]
    boxes = "\n".join(
        '<label><input type="checkbox" data-tier="%s" checked> %s</label>'
        % (_esc(t), _esc(t))
        for t in TIERS
    )
    cites = "\n".join(
        '<li><a href="%s">%s</a></li>' % (u, _esc(t)) for t, u in CITATIONS
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Model latency vs cost scatter - AI-eval portfolio</title>
<meta name="description" content="Interactive dark-theme scatter of a disclosed synthetic model census: throughput, cost per 1M tokens (log scale) and accuracy, with a three-objective efficiency frontier. Keyboard navigable, zero dependencies, fully offline.">
<style>{HTML_CSS}</style>
</head>
<body>
<main>
<h1>Model latency vs cost scatter</h1>
<p class="lede">Where does a model sit once latency, price and accuracy are
read together? Tab into the chart: every marker is focusable, arrow keys move
between markers, and unchecking a tier recomputes the efficiency frontier over
what is left. The {a["n_models"]} models are a <strong>synthetic, disclosed
census</strong> - not a measurement - so the SHAPE of the trade is felt before
the measured runs. Schema <code>{SCHEMA}</code>.</p>

<div class="panel">
<fieldset>
<legend>Filter tiers (frontier recomputes over the visible set)</legend>
{boxes}
<span class="count" id="lcs-count" role="status" aria-live="polite">{a["n_models"]} of {a["n_models"]} models shown, {a["n_frontier"]} on the frontier</span>
</fieldset>
</div>

<div class="panel" id="lcs-chart">
{svg}
</div>

<h2>Disclosed synthetic census</h2>
<div class="panel">
<table>
<thead><tr><th>model</th><th>tier</th><th>tok/s</th><th>$/1M tok</th>
<th>accuracy %</th><th>acc pts / USD</th><th>frontier</th></tr></thead>
<tbody>
{_rows_html(res)}
</tbody>
</table>
<p class="lede">Anchors: cheapest <strong>{_esc(a["cheapest"])}</strong>,
fastest <strong>{_esc(a["fastest"])}</strong>, most accurate
<strong>{_esc(a["most_accurate"])}</strong>, best accuracy per dollar
<strong>{_esc(a["best_acc_per_usd"])}</strong>. Price spread
<strong>{a["cost_spread_x"]}x</strong>, throughput spread
<strong>{a["throughput_spread_x"]}x</strong>.</p>
</div>

<h2>How the frontier is defined</h2>
<div class="panel">
<p>Model A <em>dominates</em> model B when A is at least as fast
(throughput &ge;), at least as cheap (cost &le;) and at least as accurate
(&ge;), with at least one of the three strict. The frontier is the set of
models no other model dominates; {a["n_frontier"]} of {a["n_models"]} qualify
in the full census. Because the y axis is log-scaled, equal vertical distance
means equal price <em>ratio</em>, not equal price difference.</p>
</div>

<h2>What this does NOT claim</h2>
<div class="panel">
<ul>
<li>No model was benchmarked for this page: the census is a fixed table,
byte-reproducible (two generations are sha256-identical).</li>
<li>Throughput is output tokens per second for a single stream; it is not
time-to-first-token and it is not a batched-serving number.</li>
<li>Accuracy is a single synthetic percentage, not a per-task score, and the
tiers are labels, not vendor quotes.</li>
</ul>
</div>

<h2>Citations (live URLs, fetched via search_hub at authoring time)</h2>
<ul>
{cites}
</ul>

<footer>Generated by <code>tools/latency_cost_scatter.py</code> - deterministic,
offline, zero dependencies, no external resources. Schema
<code>{SCHEMA}</code>.</footer>
</main>
<div id="lcs-tip" role="status" aria-live="polite" hidden></div>
<script type="application/json" id="lcs-model">{json.dumps(res, separators=(",", ":"))}</script>
<script>{HTML_JS}</script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def render_all() -> dict[str, str]:
    res = build_results()
    svg = build_svg(res)
    return {
        "chart.svg": svg + "\n",
        "index.html": build_html(res, svg),
        "results.json": json.dumps(res, indent=1) + "\n",
    }


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="latency_cost_scatter",
        description="Interactive latency-vs-cost scatter generator (offline, "
        "stdlib only). rc 0 clean / 1 --check mismatch / 2 usage.",
    )
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help=f"output directory (default {DEFAULT_OUT})")
    ap.add_argument("--check", type=Path, default=None, metavar="DIR",
                    help="regenerate into a temp dir and compare sha256 of all "
                         "three artefacts against DIR; rc 0 match, 1 mismatch")
    ap.add_argument("--json", action="store_true",
                    help="print the anchors + frontier as JSON")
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

    try:
        args.out.mkdir(parents=True, exist_ok=True)
        for name, text in rendered.items():
            (args.out / name).write_text(text, encoding="utf-8")
    except OSError as exc:
        print(f"write error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        res = build_results()
        print(json.dumps({
            "schema": SCHEMA,
            "out": str(args.out),
            "files": {n: len(t.encode("utf-8")) for n, t in rendered.items()},
            "frontier": res["frontier"],
            "anchors": res["anchors"],
        }, indent=1))
    else:
        print(f"wrote {len(rendered)} artefacts to {args.out}: "
              + ", ".join(sorted(rendered)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
