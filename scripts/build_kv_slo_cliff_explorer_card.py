#!/usr/bin/env python3
"""Build the zero-CDN kv-slo-bench latency-cliff explorer (sub4 wave 261).

Emits two artifacts from the REAL kv-slo-bench package laws over its bundled
``fixtures/toad_concurrency_sweep_trace.jsonl`` (source of truth:
``../oss-tools/kv-slo-bench/src/kv_slo_bench/``):

* ``site/kv-slo-cliff-explorer.html``  — standalone card
* island between ``<!-- KVSLO-ISLAND:BEGIN/END -->`` in ``site/oss-tools-hub.html``

The card plots the measured c01..c16 concurrency sweep, lets you drag the
three SLO thresholds (TTFT / TPOT / KV-pressure-warn) and re-derives the
per-level and per-request verdicts live, mirroring the package 1:1:

  K1 percentile = nearest rank ``idx = ceil(q/100*n) - 1`` clamped to
     ``[0, n-1]`` over sorted values; summary rounds to 1 decimal (the c16
     tpot p95 57.3 is a rank jump, not an average).
  K2 tpot = (latency - ttft) / (output_tokens - 1), 2 decimals, null when
     output_tokens < 2; SLO violation is STRICT ``>`` (c16-r05 at 57.3 vs 50).
  K3 kv pressure = 100 * used / total, 1 decimal; warning is INCLUSIVE
     ``>=`` (c08 fires 4 pressure warns at 80 before ANY strict violation).
  K4 verdict ladder per report.py: VIOLATED on any TTFT/TPOT breach, else
     DEGRADED on any pressure warn or prefix degradation (rank-quartile
     means, last strictly below first), else OK. Defaults: c01 DEGRADED
     (prefix quartiles), c02/c04 OK, c08 DEGRADED, c16 VIOLATED.
  K5 rounding parity: Python ``round`` vs JS half-up diverge only on exact
     .x5 percentile values; the builder scans every emitted percentile and
     fails closed if a midpoint would round differently, so the JS mirrors
     the package bit-for-bit on this fixture.
  K6 zero-CDN air-gap: no ``<script src``, no stylesheet ``<link``, no
     ``<img>``, no RFC1918 literals, no ``/home/`` paths, and NO ``http``
     substring anywhere (the hub wave374 law strips only relative
     ``href="*.html"``, so the island must be http-free outright — SVG is
     string-built into innerHTML, never createElementNS). Provenance links
     are relative ``.html`` hrefs sized per WCAG 2.5.5
     (w3.org slash WAI slash WCAG21 slash Understanding slash target-size,
     written without the protocol so the law holds), same pattern as w260.

The island is injected AFTER the ``w90-tap44-css`` block, inside the card
container but OUTSIDE every sibling island marker (island byte-parity pins
and the wave260 ordering pin hold). The hub ``kv-slo-bench`` card gains a
``cliff:`` field plus a renderer link push, so the deep link ships even if
the renderer never re-runs. ``--check`` re-renders and compares
byte-for-byte; drift exits 1.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "site" / "kv-slo-cliff-explorer.html"
HUB = ROOT / "site" / "oss-tools-hub.html"
TOOL_DIR = ROOT.parent / "oss-tools" / "kv-slo-bench"
FIXTURE = TOOL_DIR / "src" / "kv_slo_bench" / "fixtures" / "toad_concurrency_sweep_trace.jsonl"

BEGIN = "<!-- KVSLO-ISLAND:BEGIN -->"
END = "<!-- KVSLO-ISLAND:END -->"
ISLAND_BEFORE = '</style>\n\n\n</div>\n<script>\n"use strict";'
ISLAND_AFTER = '</style>\n\n\n{ISLAND}\n</div>\n<script>\n"use strict";'
FIELD_ANCHOR = (' {id:"kv-slo-bench",featured:false,study:"live-3toad-moe-kv-slo.html",'
                'envelope:"kv-slo-envelope-demo.html",sim:"kv-slo-simulator.html",')
FIELD_LINE = ' cliff:"kv-slo-cliff-explorer.html",'
PUSH_ANCHOR = ("    if (tool.sim) parts.push('<a href=\"' + tool.sim "
               "+ '\">KV pressure simulator</a>');")
PUSH_LINE = ("    if (tool.cliff) parts.push('<a href=\"' + tool.cliff "
             "+ '\">latency-cliff explorer</a>');")
LEVELS = (1, 2, 4, 8, 16)


class LawError(RuntimeError):
    """A pinned law failed; the emitted card would lie about the tool."""


def _load_pkg():
    src = TOOL_DIR / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    try:
        from kv_slo_bench import metrics, model
        from kv_slo_bench.trace import load_trace
    except ImportError as exc:
        raise LawError(f"kv_slo_bench import failed: {exc}") from exc
    return metrics, model, load_trace


def _half_up(v: float, d: int) -> float:
    return float(Decimal(repr(v)).quantize(Decimal("1." + "0" * d), rounding=ROUND_HALF_UP))


def build_model() -> dict:
    metrics, model, load_trace = _load_pkg()
    if not FIXTURE.is_file():
        raise LawError("fixture_missing")
    parsed = load_trace(FIXTURE)
    cfg = model.SloConfig()
    sha = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()

    levels = []
    for lv in LEVELS:
        rs = [r for r in parsed.rows if re.match(rf"s356-c{lv:02d}-", r.request_id)]
        if len(rs) != 6:
            raise LawError(f"K1 c{lv:02d} has {len(rs)} rows, expected 6")
        rows = []
        for r in sorted(rs, key=lambda r: r.request_id):
            e = metrics.enrich(r, cfg)
            rows.append({"rid": e["request_id"], "host": e["host"],
                         "ttft": e["ttft_ms"], "tpot": e["tpot_ms"],
                         "press": e["kv_pressure_pct"], "hit": e["prefix_hit_rate"],
                         "out": e["output_tokens"]})
        tt = [row["ttft"] for row in rows]
        tp = [row["tpot"] for row in rows if row["tpot"] is not None]
        st_tt = metrics.summarize(tt)
        st_tp = metrics.summarize(tp)
        # K5: JS mirrors Python half-up; any exact .x5 percentile where
        # Python's round() would disagree must never reach the screen.
        for q in (50.0, 95.0, 99.0):
            for name, vals in (("ttft", tt), ("tpot", tp)):
                raw = metrics.percentile(vals, q)
                if raw is not None and round(raw, 1) != _half_up(raw, 1):
                    raise LawError(f"K5 midpoint divergence {name} p{q:g}={raw}")
        buck = metrics.prefix_buckets(rs, 4)
        deg = metrics.prefix_degraded(buck)
        tvc = sum(1 for row in rows if row["ttft"] > cfg.ttft_slo_ms)
        pvc = sum(1 for row in rows if row["tpot"] is not None and row["tpot"] > cfg.tpot_slo_ms)
        pwc = sum(1 for row in rows if row["press"] >= cfg.pressure_warn_pct)
        levels.append({"level": lv, "rows": rows, "ttft": st_tt, "tpot": st_tp,
                       "deg": deg, "buckets": buck,
                       "verdict_default": ("VIOLATED" if (tvc or pvc)
                                           else "DEGRADED" if (pwc or deg) else "OK")})

    # Fail-closed spot checks: the cliff story must actually be in the data.
    ladder = [x["verdict_default"] for x in levels]
    if ladder != ["DEGRADED", "OK", "OK", "DEGRADED", "VIOLATED"]:
        raise LawError(f"K4 default ladder changed: {ladder}")
    l16, l08 = levels[4], levels[3]
    if l16["tpot"]["p95"] != 57.3 or l16["tpot"]["n"] != 5:
        raise LawError(f"K1/K2 c16 drift: {l16['tpot']}")
    viol16 = [x["rid"] for x in l16["rows"] if x["tpot"] is not None and x["tpot"] > cfg.tpot_slo_ms]
    if viol16 != ["s356-c16-r05"]:
        raise LawError(f"K2 strict violator set changed: {viol16}")
    if sum(1 for x in l08["rows"] if x["press"] >= cfg.pressure_warn_pct) != 4:
        raise LawError("K3 c08 pressure count broke")
    if any(x["ttft"] > cfg.ttft_slo_ms or (x["tpot"] is not None and x["tpot"] > cfg.tpot_slo_ms)
           for x in l08["rows"]):
        raise LawError("K3 c08 must hold zero strict violations (pressure-first)")
    if len(parsed.zoo) != 1 or parsed.zoo[0][1] != "bad_cached":
        raise LawError(f"zoo changed: {parsed.zoo}")
    if parsed.blank_lines != 1:
        raise LawError(f"blank census changed: {parsed.blank_lines}")

    return {"sha256": sha,
            "slo": {"ttft": cfg.ttft_slo_ms, "tpot": cfg.tpot_slo_ms, "warn": cfg.pressure_warn_pct},
            "levels": levels, "zoo": len(parsed.zoo), "blank": parsed.blank_lines}


CSS = """
.kvsl{--bg:#0b1020;--fg:#dbe4ff;--mut:#8fa1c9;--ac:#7aa2ff;--ok:#39d98a;--warn:#f5c542;--bad:#ff6b81;
 background:var(--bg);color:var(--fg);border:1px solid #1d2a4d;border-radius:14px;padding:16px;
 max-width:980px;margin:0 auto;font:15px/1.45 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.kvsl *{box-sizing:border-box}
.kvsl-h{margin:0 0 2px;font-size:1.14rem}
.kvsl-sub{margin:0 0 12px;color:var(--mut);font-size:.85rem;max-width:70ch}
.kvsl-grid{display:grid;grid-template-columns:224px 1fr;gap:14px;align-items:start}
.kvsl-ctl{display:flex;flex-direction:column;gap:10px}
.kvsl-grp{border:1px solid #1d2a4d;border-radius:10px;padding:8px 10px 10px;margin:0}
.kvsl-grp legend{color:var(--mut);font-size:.72rem;text-transform:uppercase;letter-spacing:.06em;padding:0 4px}
.kvsl-lv{display:flex;flex-wrap:wrap;gap:2px}
.kvsl-lv label{display:inline-flex;align-items:center;gap:6px;padding:5px 8px;min-height:34px;font-size:.85rem;cursor:pointer;border-radius:8px}
.kvsl-lv label:has(input:checked){background:#1b2a52}
.kvsl-lv input{width:17px;height:17px;accent-color:var(--ac)}
.kvsl-slab{display:flex;justify-content:space-between;font-size:.8rem;color:var(--mut);margin-top:6px}
.kvsl-slab b{color:var(--fg);font-variant-numeric:tabular-nums}
.kvsl input[type=range]{width:100%;accent-color:var(--ac);min-height:28px}
.kvsl-out{display:flex;flex-direction:column;gap:10px;min-width:0}
.kvsl-top{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.kvsl-verdict{font-weight:700;font-size:.82rem;border-radius:999px;padding:4px 14px;border:1px solid var(--ok);color:var(--ok)}
.kvsl-verdict.warn{border-color:var(--warn);color:var(--warn)}
.kvsl-verdict.bad{border-color:var(--bad);color:var(--bad)}
.kvsl-chip{font-size:.74rem;color:var(--mut);border:1px solid #1d2a4d;border-radius:999px;padding:3px 10px}
.kvsl-chip.bad{color:var(--bad);border-color:var(--bad)}
.kvsl-chip.warn{color:var(--warn);border-color:var(--warn)}
.kvsl-stats{list-style:none;display:flex;flex-wrap:wrap;gap:8px;margin:0;padding:0}
.kvsl-stats li{background:#111a33;border:1px solid #1d2a4d;border-radius:10px;padding:6px 10px;font-size:.78rem;color:var(--mut)}
.kvsl-stats b{display:block;font-size:1rem;color:var(--fg);font-variant-numeric:tabular-nums}
.kvsl-chart{background:#111a33;border:1px solid #1d2a4d;border-radius:10px;padding:6px}
.kvsl-chart svg{display:block;width:100%;height:auto}
.kvsl-chart text{fill:var(--mut);font-size:11px}
.kvsl-chart .kvsl-note{fill:var(--bad);font-size:11.5px;font-weight:700}
.kvsl-chart .kvsl-ax{stroke:#2a3c68;stroke-width:1}
.kvsl-chart .kvsl-slo{stroke:var(--warn);stroke-dasharray:5 4;stroke-width:1.5}
.kvsl-chart .kvsl-band{fill:rgba(255,107,129,.12)}
.kvsl-chart .kvsl-l-tpot{fill:none;stroke:var(--ac);stroke-width:2.5}
.kvsl-chart .kvsl-l-ttft{fill:none;stroke:#4d6bb5;stroke-width:1.6;stroke-dasharray:2 3}
.kvsl-chart circle.kvsl-pt{cursor:pointer;stroke:none}
.kvsl-chart circle.kvsl-pt.sel{stroke:var(--fg);stroke-width:2}
.kvsl-legend{display:flex;flex-wrap:wrap;gap:14px;font-size:.72rem;color:var(--mut);align-items:center}
.kvsw{display:inline-block;width:18px;height:3px;background:var(--ac);vertical-align:middle;margin-right:4px}
.kvsw.ttft{background:#4d6bb5}
.kvsw.slo{background:repeating-linear-gradient(90deg,var(--warn) 0 5px,transparent 5px 9px)}
.kvsl-bars{display:flex;flex-direction:column;gap:9px}
.kvsl-g h4{margin:2px 0 4px;font-size:.76rem;color:var(--mut);text-transform:uppercase;letter-spacing:.05em;font-weight:600}
.kvsl-bar{display:grid;grid-template-columns:96px 1fr 74px;gap:8px;align-items:center;font-size:.76rem}
.kvsl-bk{color:var(--mut);font-variant-numeric:tabular-nums;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.kvsl-btrack{position:relative;background:#111a33;border:1px solid #1d2a4d;border-radius:6px;height:18px}
.kvsl-bfill{position:absolute;left:1px;top:1px;bottom:1px;border-radius:5px;background:var(--ok);transition:width .15s}
.kvsl-bfill.warn{background:var(--warn)}.kvsl-bfill.bad{background:var(--bad)}
.kvsl-bmark{position:absolute;top:-3px;bottom:-3px;width:2px;background:var(--fg);opacity:.8}
.kvsl-bval{font-variant-numeric:tabular-nums;color:var(--mut);text-align:right}
.kvsl-bval.bad{color:var(--bad)}.kvsl-bval.warn{color:var(--warn)}
.kvsl-prov{margin:12px 0 0;font-size:.74rem;color:var(--mut)}
.kvsl-prov a{color:var(--ac);display:inline-flex;align-items:center;min-height:44px;min-width:44px}
@media (max-width:720px){.kvsl-grid{grid-template-columns:1fr}.kvsl-bar{grid-template-columns:88px 1fr 66px}}
"""

JS = """
(function () {
  var root = document.currentScript.parentElement;
  var M = JSON.parse(root.querySelector(".kvsl-data").textContent);
  var S = M.slo;
  var st = { level: 16, stat: "p95", ttft: S.ttft, tpot: S.tpot, warn: S.warn };
  function q(n) { return root.querySelector("[data-__P__-" + n + "]"); }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function lvl() {
    for (var i = 0; i < M.levels.length; i++) if (M.levels[i].level === st.level) return M.levels[i];
    return M.levels[M.levels.length - 1];
  }
  function flags(row) {
    return { tv: row.ttft > st.ttft,
             pv: row.tpot !== null && row.tpot > st.tpot,
             pw: row.press >= st.warn };
  }
  function verdict(L) {
    var tvc = 0, pvc = 0, pwc = 0;
    L.rows.forEach(function (r) { var f = flags(r); if (f.tv) tvc++; if (f.pv) pvc++; if (f.pw) pwc++; });
    return { v: (tvc + pvc) ? "VIOLATED" : ((pwc || L.deg) ? "DEGRADED" : "OK"), tvc: tvc, pvc: pvc, pwc: pwc };
  }
  function renderChart() {
    var W = 760, H = 300, ML = 54, MR = 16, MT = 16, MB = 36;
    var stats = M.levels.map(function (x) { return x.tpot[st.stat]; });
    var ttfts = M.levels.map(function (x) { return x.ttft[st.stat]; });
    var ymax = Math.max.apply(null, ttfts.concat(stats, [st.tpot, 10])) * 1.12;
    function px(lv) { return ML + (Math.log2(lv) / 4) * (W - ML - MR); }
    function py(v) { return (MT + (1 - v / ymax) * (H - MT - MB)).toFixed(1); }
    var s = ['<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Latency percentile versus concurrency with the TPOT budget crossing">'];
    s.push('<rect class="kvsl-band" x="' + ML + '" y="' + MT + '" width="' + (W - ML - MR) + '" height="' + Math.max(0, py(st.tpot) - MT).toFixed(1) + '"/>');
    [0, 0.25, 0.5, 0.75, 1].forEach(function (f) {
      var v = ymax * f;
      s.push('<line class="kvsl-ax" x1="' + ML + '" y1="' + py(v) + '" x2="' + (W - MR) + '" y2="' + py(v) + '" opacity="0.35"/>');
      s.push('<text x="' + (ML - 6) + '" y="' + (parseFloat(py(v)) + 4).toFixed(1) + '" text-anchor="end">' + Math.round(v) + '</text>');
    });
    s.push('<line class="kvsl-ax" x1="' + ML + '" y1="' + MT + '" x2="' + ML + '" y2="' + (H - MB) + '"/>');
    s.push('<line class="kvsl-ax" x1="' + ML + '" y1="' + (H - MB) + '" x2="' + (W - MR) + '" y2="' + (H - MB) + '"/>');
    s.push('<line class="kvsl-slo" x1="' + ML + '" y1="' + py(st.tpot) + '" x2="' + (W - MR) + '" y2="' + py(st.tpot) + '"/>');
    s.push('<text x="' + (W - MR - 4) + '" y="' + (parseFloat(py(st.tpot)) - 6).toFixed(1) + '" text-anchor="end">TPOT budget ' + st.tpot + ' ms</text>');
    s.push('<polyline class="kvsl-l-ttft" points="' + ttfts.map(function (v, i) { return px(M.levels[i].level) + "," + py(v); }).join(" ") + '"/>');
    s.push('<polyline class="kvsl-l-tpot" points="' + stats.map(function (v, i) { return px(M.levels[i].level) + "," + py(v); }).join(" ") + '"/>');
    M.levels.forEach(function (lp, i) {
      var vv = verdict(lp);
      var col = vv.v === "VIOLATED" ? "bad" : vv.v === "DEGRADED" ? "warn" : "ok";
      s.push('<circle class="kvsl-pt' + (lp.level === st.level ? " sel" : "") + '" cx="' + px(lp.level).toFixed(1) + '" cy="' + py(stats[i]) + '" r="' + (lp.level === st.level ? 7 : 5) + '" fill="var(--' + col + ')" data-__P__-click="' + lp.level + '" tabindex="0" role="img" aria-label="concurrency ' + lp.level + ', ' + st.stat + ' TPOT ' + stats[i] + ' ms, verdict ' + vv.v + '"/>');
    });
    M.levels.forEach(function (lp) {
      s.push('<text x="' + px(lp.level).toFixed(1) + '" y="' + (H - MB + 18) + '" text-anchor="middle">c' + (lp.level < 10 ? "0" + lp.level : lp.level) + '</text>');
    });
    for (var i = 0; i < stats.length; i++) {
      if (stats[i] > st.tpot) {
        var nx = px(M.levels[i].level) + 10;
        var na = "start";
        if (nx + 210 > W - MR) { na = "end"; nx = W - MR - 4; }
        s.push('<text class="kvsl-note" x="' + nx.toFixed(1) + '" y="' + py(stats[i]) + '" text-anchor="' + na + '">cliff: ' + st.stat + ' crosses budget at c' + (M.levels[i].level < 10 ? "0" + M.levels[i].level : M.levels[i].level) + '</text>');
        break;
      }
    }
    s.push('</svg>');
    var holder = q("chart");
    holder.innerHTML = s.join("");
    holder.querySelectorAll("[data-__P__-click]").forEach(function (c) {
      function pick() { st.level = parseInt(c.getAttribute("data-__P__-click"), 10); sync(); render(); }
      c.addEventListener("click", pick);
      c.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
    });
  }
  function paint(sel, rows, field, thr, isPct, dp) {
    var group = q(sel);
    var vals = rows.map(function (r) { return r[field]; });
    var maxv = Math.max.apply(null, vals.map(function (v) { return v === null ? 0 : v; }).concat([thr, 1]));
    var mx = maxv * 1.18;
    group.querySelectorAll(".kvsl-bar").forEach(function (bar, i) {
      var v = vals[i];
      var bad = v !== null && (isPct ? v >= thr : v > thr);
      var f = bar.querySelector(".kvsl-bfill"), mk = bar.querySelector(".kvsl-bmark"), bv = bar.querySelector(".kvsl-bval");
      f.style.width = (v === null ? 0 : clamp(v / mx * 100, 0, 100)) + "%";
      f.className = "kvsl-bfill" + (bad ? (isPct ? " warn" : " bad") : "");
      mk.style.left = clamp(thr / mx * 100, 0, 100) + "%";
      bv.textContent = v === null ? "n/a" : v.toFixed(dp) + (isPct ? "%" : "");
      bv.className = "kvsl-bval" + (bad ? (isPct ? " warn" : " bad") : "");
    });
  }
  function render() {
    var L = lvl();
    var vv = verdict(L);
    var sel = L.tpot[st.stat];
    root.setAttribute("data-__P__-verdict", vv.v);
    root.setAttribute("data-__P__-level", String(st.level));
    root.setAttribute("data-__P__-viol", String(vv.tvc + vv.pvc));
    root.setAttribute("data-__P__-warns", String(vv.pwc));
    root.setAttribute("data-__P__-deg", L.deg ? "1" : "0");
    root.setAttribute("data-__P__-p95", String(sel));
    var chips = q("chips"); chips.textContent = "";
    function chip(txt, cls) { var e = document.createElement("span"); e.className = "kvsl-chip" + (cls ? " " + cls : ""); e.textContent = txt; chips.appendChild(e); return e; }
    chip((vv.tvc + vv.pvc) + " strict SLO breaches", vv.tvc + vv.pvc ? "bad" : "");
    chip(vv.pwc + " pressure warns (>= " + st.warn + "%)", vv.pwc ? "warn" : "");
    chip("prefix quartiles " + (L.deg ? "degraded" : "stable"), L.deg ? "warn" : "");
    var tpnull = L.rows.filter(function (r) { return r.tpot === null; }).length;
    chip(st.stat + " TPOT " + sel + " ms" + (tpnull ? " (" + tpnull + " single-token rows n/a)" : ""), sel > st.tpot ? "bad" : "");
    var statList = q("stats"); statList.textContent = "";
    [[L.ttft.p50, "TTFT p50 ms"], [L.ttft.p95, "TTFT p95 ms"],
     [L.tpot.p50, "TPOT p50 ms"], [L.tpot.p95, "TPOT p95 ms"],
     [Math.max.apply(null, L.rows.map(function (r) { return r.press; })), "KV max %"]].forEach(function (p) {
      var li = document.createElement("li");
      var b = document.createElement("b"); b.textContent = String(p[0]);
      li.appendChild(b); li.appendChild(document.createTextNode(p[1]));
      statList.appendChild(li);
    });
    renderChart();
    [["g-ttft", "ttft", st.ttft, false, 1], ["g-tpot", "tpot", st.tpot, false, 2],
     ["g-press", "press", st.warn, true, 1]].forEach(function (g) {
      paint(g[0], L.rows, g[1], g[2], g[3], g[4]);
    });
    q("v-ttft").textContent = st.ttft + " ms";
    q("v-tpot").textContent = st.tpot + " ms";
    q("v-press").textContent = st.warn + "%";
  }
  function sync() {
    var radio = root.querySelector("input[name=__P__-lvl][value='" + st.level + "']");
    if (radio) radio.checked = true;
  }
  root.querySelectorAll("input[name=__P__-lvl]").forEach(function (inp) {
    inp.addEventListener("change", function () { st.level = parseInt(inp.value, 10); render(); });
  });
  root.querySelectorAll("input[name=__P__-stat]").forEach(function (inp) {
    inp.addEventListener("change", function () { st.stat = inp.value; render(); });
  });
  [["ttft", function (v) { st.ttft = clamp(Math.round(v), 50, 600); }],
   ["tpot", function (v) { st.tpot = clamp(Math.round(v), 10, 70); }],
   ["warn", function (v) { st.warn = clamp(Math.round(v), 50, 100); }]].forEach(function (pair) {
    var inp = root.querySelector("[data-__P__-" + pair[0] + "]");
    inp.addEventListener("input", function () { pair[1](parseFloat(inp.value)); render(); });
  });
  sync();
  render();
})();
"""


def markup(model: dict, pfx: str) -> str:
    def lvradio(lv, checked):
        return (f'<label><input type="radio" name="{pfx}-lvl" value="{lv}"'
                f'{" checked" if checked else ""}> c{lv:02d}</label>')

    def statradio(key, checked):
        return (f'<label><input type="radio" name="{pfx}-stat" value="{key}"'
                f'{" checked" if checked else ""}> {key}</label>')

    levels_html = "".join(lvradio(x["level"], x["level"] == 16) for x in model["levels"])
    stats_html = "".join(statradio(k, k == "p95") for k in ("p50", "p95", "p99"))

    def rowbars(rows, field, unit):
        out = []
        for r in rows:
            out.append(f'<div class="kvsl-bar"><span class="kvsl-bk">{r["rid"][-8:]}</span>'
                       f'<span class="kvsl-btrack"><i class="kvsl-bfill"></i>'
                       f'<i class="kvsl-bmark"></i></span>'
                       f'<span class="kvsl-bval">{unit}</span></div>')
        return "".join(out)

    l16rows = model["levels"][-1]["rows"]
    return f"""<div class="kvsl" data-{pfx}-card>
<p class="kvsl-h">KV latency cliff explorer — three-toad MoE concurrency sweep</p>
<p class="kvsl-sub">Six requests at each of five concurrency levels (c01&#8230;c16) on the local
Qwen3.8-27B pool, measured through the real <b>kv-slo-bench</b> percentile, TPOT and KV-pressure
laws. Pick a level, switch the percentile, and drag the three SLO thresholds to see exactly where
the decode-latency cliff crosses the budget — pressure warnings (inclusive <code>&ge;</code>)
fire a whole level before the first strict violation (<code>&gt;</code>).</p>
<div class="kvsl-grid">
<div class="kvsl-ctl">
<fieldset class="kvsl-grp"><legend>Concurrency level</legend><div class="kvsl-lv">{levels_html}</div></fieldset>
<fieldset class="kvsl-grp"><legend>Percentile (nearest rank)</legend><div class="kvsl-lv">{stats_html}</div></fieldset>
<fieldset class="kvsl-grp"><legend>SLO thresholds</legend>
<div class="kvsl-slab"><span>TTFT budget</span><b data-{pfx}-v-ttft>500 ms</b></div>
<input type="range" min="50" max="600" step="5" value="500" data-{pfx}-ttft aria-label="TTFT SLO milliseconds">
<div class="kvsl-slab"><span>TPOT budget</span><b data-{pfx}-v-tpot>50 ms</b></div>
<input type="range" min="10" max="70" step="1" value="50" data-{pfx}-tpot aria-label="TPOT SLO milliseconds">
<div class="kvsl-slab"><span>Pressure warn</span><b data-{pfx}-v-press>80%</b></div>
<input type="range" min="50" max="100" step="1" value="80" data-{pfx}-warn aria-label="KV pressure warning percent">
</fieldset>
</div>
<div class="kvsl-out">
<div class="kvsl-top"><span class="kvsl-verdict" data-{pfx}-verdict>VIOLATED</span><span data-{pfx}-chips></span></div>
<ul class="kvsl-stats" data-{pfx}-stats></ul>
<div class="kvsl-chart" data-{pfx}-chart></div>
<div class="kvsl-legend"><span><i class="kvsw"></i>TPOT percentile</span><span><i class="kvsw ttft"></i>TTFT percentile</span>
<span><i class="kvsw slo"></i>TPOT budget</span><span>shaded = above budget</span><span>dot colour = level verdict</span></div>
<div class="kvsl-bars">
<div class="kvsl-g"><h4>TTFT per request (vs budget)</h4><div data-{pfx}-g-ttft>{rowbars(l16rows, "ttft", "")}</div></div>
<div class="kvsl-g"><h4>TPOT per output token (null = single-token request)</h4><div data-{pfx}-g-tpot>{rowbars(l16rows, "tpot", "")}</div></div>
<div class="kvsl-g"><h4>KV-cache pressure (inclusive warn)</h4><div data-{pfx}-g-press>{rowbars(l16rows, "press", "%")}</div></div>
</div>
</div>
</div>
<script type="application/json" class="kvsl-data">{json.dumps(model, separators=(",", ":"), ensure_ascii=False)}</script>
<script>{JS.replace("__P__", pfx)}</script>
</div>"""


def render_demo(model: dict) -> str:
    card = markup(model, "d")
    # W399: the provenance line lives INSIDE the .kvsl card — an
    # out-of-card prov could not resolve the card-scoped palette and
    # computed black-on-dark (1.07:1, the only contrast defect the
    # W399 pageset addition surfaced).
    prov = ('<p class="kvsl-prov">Rendered by\n'
            'scripts/build_kv_slo_cliff_explorer_card.py from the\n'
            'kv-slo-bench fixture trace\n'
            f'sha256 {model["sha256"][:16]} (30 rows, {model["zoo"]} rejection, '
            f'{model["blank"]} blank line).\n'
            'Back to <a href="oss-tools-hub.html">the OSS tools hub</a>.</p>')
    idx = card.rindex("</div>")  # the card's own closing tag
    card = card[:idx] + prov + "\n" + card[idx:]
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>kv-slo-bench latency cliff explorer</title>
<meta name="description" content="Zero-CDN interactive explorer for the kv-slo-bench
concurrency sweep: nearest-rank percentiles, strict TPOT/TTFT violation gates, inclusive
KV-pressure warnings and the report verdict ladder, driven by the real package laws.">
<style>{CSS}</style>
</head>
<body style="margin:0;background:#070b18;padding:20px 8px">
{card}
</body>
</html>
'''


def render_island(model: dict) -> str:
    return (f'{BEGIN}\n'
            '<!-- kv-slo-bench latency-cliff explorer hub island (sub4 wave 261) — '
            'rendered by scripts/build_kv_slo_cliff_explorer_card.py; inlined between '
            'KVSLO-ISLAND markers in site/oss-tools-hub.html -->\n'
            f'<style id="kvsl-card-css">{CSS}</style>\n'
            '<section id="kv-slo-cliff" aria-label="kv-slo-bench latency cliff explorer">\n'
            f'{markup(model, "kvs")}\n'
            '<p class="kvsl-prov"><a href="kv-slo-cliff-explorer.html">standalone cliff explorer</a>'
            ' · trace sha256 ' + model["sha256"][:16] + ' · 30 fixture rows · zero-CDN</p>\n'
            '</section>\n'
            f'{END}')


def wire_hub(hub: str, island: str) -> str:
    if BEGIN in hub and END in hub:
        i, j = hub.index(BEGIN), hub.index(END) + len(END)
        hub = hub[:i] + island + hub[j:]
    else:
        if hub.count(ISLAND_BEFORE) != 1:
            raise LawError(f"island anchor count {hub.count(ISLAND_BEFORE)}")
        hub = hub.replace(ISLAND_BEFORE, ISLAND_AFTER.replace("{ISLAND}", island), 1)
    if FIELD_LINE not in hub:
        if hub.count(FIELD_ANCHOR) != 1:
            raise LawError("card field anchor not unique")
        hub = hub.replace(FIELD_ANCHOR, FIELD_ANCHOR + FIELD_LINE, 1)
    if "tool.cliff" not in hub:
        if hub.count(PUSH_ANCHOR) != 1:
            raise LawError("push anchor not unique")
        hub = hub.replace(PUSH_ANCHOR, PUSH_ANCHOR + "\n" + PUSH_LINE, 1)
    return hub


def sanitize_check(name: str, html: str) -> None:
    if "http" in html:
        raise LawError(f"K6 {name}: http substring present")
    if re.search(r"\b192\.168\.|\b10\.\d+\.\d+\.\d+|\b172\.(1[6-9]|2\d|3[01])\.", html):
        raise LawError(f"K6 {name}: RFC1918 literal")
    if "/home/" in html or "<img" in html or "script src" in html or 'rel="stylesheet"' in html:
        raise LawError(f"K6 {name}: forbidden resource or home path")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    model = build_model()
    demo = render_demo(model)
    island = render_island(model)
    hub = wire_hub(HUB.read_text(encoding="utf-8"), island)
    sanitize_check("demo", demo)
    sanitize_check("island", island)
    if a.check:
        if not DEMO.is_file() or DEMO.read_text(encoding="utf-8") != demo:
            print("DRIFT: demo", file=sys.stderr)
            return 1
        if HUB.read_text(encoding="utf-8") != hub:
            print("DRIFT: hub", file=sys.stderr)
            return 1
        print(f"ok: kv-slo-cliff-explorer.html ({len(demo.encode())} B) "
              "+ oss-tools-hub.html island in sync "
              f"(default c16 tpot p95={model['levels'][4]['tpot']['p95']}ms "
              f"sha={model['sha256'][:12]})")
        return 0
    DEMO.write_text(demo, encoding="utf-8")
    HUB.write_text(hub, encoding="utf-8")
    print(f"wrote demo {len(demo.encode())} B; island wired")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
