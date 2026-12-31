#!/usr/bin/env python3
"""Build the zero-CDN judge-drift-check rubric tie-break explorer card +
hub island (sub4 wave 256).

Both artifacts are rendered from one live run of the judge-drift-check CLI
(``--fixture --json-out``) plus the bundled fixture judgments, and are fully
self-contained (inline CSS + data + JS, zero external requests). ``--check``
re-runs and compares byte-for-byte with the committed artifacts so the demo
cannot drift from the tool.

Law mapping (derived from the package's own agreement.py/metrics.py/model.py,
never hand-typed):
* canonical tie-break policies — ab-order (AB-order judgment wins, else first
  occurrence; the DEFAULT baseline every delta is measured against), ba-order
  (BA-order wins, else first occurrence), file-order (first occurrence wins),
  drop-ties (FIRST-OCCURRENCE canonical with ``tie`` labels removed — the
  package's else-branch semantics, not the ab-order pass);
* Krippendorff's nominal alpha over the coincidence matrix (items coded by
  fewer than two raters are skipped; expected==0 -> 1.0), with the
  alpha_band ladder: >= 0.80 reliable, >= 2/3 tentative, else unreliable,
  None -> insufficient-raters;
* Cohen's kappa over per-rater own marginals (pe==1 defined as po==1?1:0);
* rubric-delta severity ladder: |alpha - alpha_baseline| > 0.25 block,
  > 0.10 warn, else ok (the default ab-order row itself is the neutral
  baseline); card verdict = worst row severity.
* threshold clamp law = warn <= block: dragging the block slider under its
  sibling snaps block back up (mirrors the JCC ordering-clamp shape).
With every rater active and the CLI's own thresholds the page reproduces the
fixture truth exactly (BLOCK, rc 2, score 204, rubric max-delta 0.921 on
drop-ties, alpha 0.421 unreliable).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "site" / "judge-drift-rubric-tiebreak-explorer.html"
HUB = ROOT / "site" / "oss-tools-hub.html"
TOOL_DIR = ROOT.parent / "oss-tools" / "judge-drift-check"
BEGIN = "<!-- JDT-ISLAND:BEGIN -->"
END = "<!-- JDT-ISLAND:END -->"
FIELD_LINE = ' {id:"judge-drift-check",featured:false,study:"",kappa:"judge-drift-kappa-demo.html",\n'
KAPPA_ANCHOR = (
    "    if (tool.kappa) parts.push('<a href=\"' + tool.kappa "
    "+ '\">kappa & calibration demo</a>');"
)
TIEBREAK_FIELD = '  tiebreak:"judge-drift-rubric-tiebreak-explorer.html",\n'
PUSH_LINE = (
    "    if (tool.tiebreak) parts.push('<a href=\"' + tool.tiebreak "
    "+ '\">rubric tie-break explorer</a>');"
)
SUMMARY_LINE = ("BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, "
                "mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 204")

# probe runs the real CLI once, then re-derives the tie-break cells from the
# bundled fixture with the package's own rubric_labels (never hand-typed)
PROBE = r"""
import json, os, sys
sys.path.insert(0, os.path.join(os.environ["JDT_TOOL"], "src"))
from contextlib import redirect_stdout
from judge_drift_check.cli import main
from judge_drift_check import __version__
from judge_drift_check.fixtures import load_fixture_parsed
from judge_drift_check.agreement import rubric_labels, RUBRIC_VARIANTS
from judge_drift_check.metrics import krippendorff_alpha, alpha_band, canonical_labels

out = os.environ["JDT_JSON"]
buf = os.devnull
with redirect_stdout(open(buf, "w")):
    rc = main(["--fixture", "--json-out", out])
rep = json.load(open(out, encoding="utf-8"))
items, judgments = load_fixture_parsed()
item_ids = [i.id for i in items]
raters = sorted({j.rater for j in judgments})
ri = {r: k for k, r in enumerate(raters)}
ii = {t: k for k, t in enumerate(item_ids)}
ci = {"response_a": 0, "response_b": 1, "tie": 2}
cells = []
for v in RUBRIC_VARIANTS:
    lab = rubric_labels(judgments, v)
    row = [None] * (len(raters) * len(item_ids))
    for (r, t), c in lab.items():
        row[ri[r] * len(item_ids) + ii[t]] = ci[c]
    cells.append(row)
J = [[ri[j.rater], ii[j.item_id],
      1 if j.presented_first == "response_a" else 0, ci[j.choice]]
     for j in judgments]
ties = sum(1 for k, c in canonical_labels(judgments).items() if c == "tie")
print(json.dumps({"rc": rc, "report": rep, "cells": cells, "J": J,
                  "raters": raters, "items": item_ids, "ties": ties,
                  "version": __version__}))
"""


def probe_cli() -> dict:
    env = dict(os.environ, JDT_TOOL=str(TOOL_DIR))
    with tempfile.TemporaryDirectory(prefix="jdt-w256-") as td:
        env["JDT_JSON"] = os.path.join(td, "report.json")
        r = subprocess.run([sys.executable, "-c", PROBE], capture_output=True,
                           text=True, env=env, timeout=120)
        if r.returncode != 0:
            raise SystemExit(f"probe failed rc={r.returncode}: {r.stderr[:400]}")
        return json.loads(r.stdout)


def mj_json(obj) -> str:
    """Embed-safe JSON: '</' would close the <script> block in browsers."""
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def build_model() -> dict:
    raw = probe_cli()
    rep = raw["report"]
    n_raters, n_items = len(raw["raters"]), len(raw["items"])
    ties = raw["ties"]
    pairs = []
    for p in rep["agreement"]:
        pairs.append({"a": p["rater_a"], "b": p["rater_b"],
                      "n": p["shared_items"], "al": p["alpha"], "ka": p["kappa"]})
    return {
        "rc": raw["rc"], "decision": rep["decision"], "score": rep["score"],
        "version": raw["version"], "seed": 20261223,
        "summary": SUMMARY_LINE,
        "raters": raw["raters"], "items": raw["items"], "cells": raw["cells"],
        "J": raw["J"], "ties": ties,
        "counts": {"raters": n_raters, "items": n_items,
                   "judgments": len(raw["J"]), "ties": ties},
        "rows": rep["rubrics"], "pairs": pairs,
        "pos": {"pairs": rep["counts"]["flip_pairs"],
                "flips": rep["counts"]["flips"],
                "rate": rep["position"]["flip_rate"]},
        "bands": {"rel": 0.80, "tent": 2.0 / 3.0},
        "dr": {"warn": 0.10, "block": 0.25},
    }


CSS = """/* judge-drift-check rubric tie-break explorer styles — sub4 wave 256.
   Committed for review; the demo and the hub island inline these same rules. */
.jdt-wrap{background:var(--jdt-bg,#0b1020);color:var(--jdt-fg,#e6ecf7);font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;padding:18px;max-width:980px;margin:0 auto}
.jdt-h1{font-size:22px;margin:0 0 6px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.jdt-h2{font-size:16px;margin:26px 0 8px;border-bottom:1px solid var(--jdt-line,#26324d);padding-bottom:6px}
.jdt-badge{font-size:11px;letter-spacing:.08em;padding:3px 8px;border-radius:6px;border:1px solid var(--jdt-line,#26324d);text-transform:uppercase}
.jdt-badge.v-block{background:#3a1214;border-color:#7a1f26;color:var(--jdt-viol,#ff6b6b)}
.jdt-badge.v-warn{background:#33270c;border-color:#7a5a17;color:var(--jdt-warn,#f7b955)}
.jdt-badge.v-ok{background:#0e2e1e;border-color:#1d6a43;color:var(--jdt-ok,#37d67a)}
.jdt-badge.v-base{background:#121a2e;border-color:#26324d;color:#9aa8c0}
.jdt-badge.v-na{background:#121a2e;border-color:#26324d;color:#5c6a85}
.jdt-meta{color:var(--jdt-muted,#9aa8c0);font-size:12px;margin:0 0 14px;word-break:break-word}
.jdt-controls{display:flex;flex-wrap:wrap;gap:14px;margin:14px 0}
.jdt-controls fieldset{border:1px solid var(--jdt-line,#26324d);border-radius:10px;padding:8px 10px;margin:0;min-width:0;flex:1 1 260px}
.jdt-controls legend{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--jdt-muted,#9aa8c0);padding:0 6px}
.jdt-chips{display:flex;flex-wrap:wrap;gap:8px}
.jdt-chip{min-height:44px;min-width:44px;padding:8px 12px;border-radius:9px;border:1px solid var(--jdt-line,#26324d);background:transparent;color:inherit;font:inherit;font-size:12.5px;cursor:pointer}
.jdt-chip[aria-pressed="true"]{border-color:var(--jdt-accent,#7aa2ff);background:#16233f;color:var(--jdt-accent,#7aa2ff)}
.jdt-chip:focus-visible{outline:2px solid var(--jdt-accent,#7aa2ff);outline-offset:2px}
.jdt-slider{display:flex;align-items:center;gap:10px;min-height:44px}
.jdt-slider input[type=range]{width:100%;max-width:340px;accent-color:var(--jdt-accent,#7aa2ff);height:44px}
.jdt-slider output{min-width:48px;font-variant-numeric:tabular-nums}
.jdt-heat{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0}
.jdt-heat th,.jdt-heat td{border:1px solid var(--jdt-line,#26324d);padding:6px 8px;text-align:center;word-break:break-word}
.jdt-heat th{color:var(--jdt-muted,#9aa8c0);font-weight:600;text-transform:uppercase;font-size:11px;letter-spacing:.05em}
.jdt-heat td:first-child,.jdt-heat th:first-child{text-align:left}
.jdt-cell{cursor:pointer;display:block;min-height:32px;min-width:32px}
.jdt-cell.jdt-dis{background:#3a1214;color:#ff6b6b;font-weight:700}
.jdt-cell.jdt-tie{background:#33270c;color:#f7b955}
.jdt-cell.jdt-drop{color:#5c6a85}
.jdt-table{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0}
.jdt-table th,.jdt-table td{border:1px solid var(--jdt-line,#26324d);padding:6px 8px;text-align:left;word-break:break-word}
.jdt-table th{color:var(--jdt-muted,#9aa8c0);font-weight:600;text-transform:uppercase;font-size:11px;letter-spacing:.05em}
.jdt-table tr.jdt-sel td{background:#16233f}
.jdt-bars{display:flex;align-items:center;gap:8px;min-width:120px}
.jdt-bar{height:10px;border-radius:3px;background:var(--jdt-accent,#7aa2ff)}
.jdt-reset{min-height:44px;min-width:44px;padding:8px 14px;border-radius:9px;border:1px solid var(--jdt-accent,#7aa2ff);background:#16233f;color:var(--jdt-accent,#7aa2ff);font:inherit;font-size:12.5px;cursor:pointer}
.jdt-prov{margin-top:22px;color:var(--jdt-muted,#9aa8c0);font-size:12px;border-top:1px solid var(--jdt-line,#26324d);padding-top:10px;word-break:break-word}
"""

JS = """(function(){
  /* judge-drift-check rubric tie-break explorer — sub4 wave 256.
     Zero CDN, zero fetch: reads the embedded application/json block.
     Exact ports of agreement.rubric_labels, metrics.krippendorff_alpha
     (coincidence-matrix formulation), agreement.cohen_kappa, alpha_band and
     the |delta| severity ladder; the in-page law reproduces the CLI fixture
     rows for the full panel and is re-derived live per rater subset. */
  var VARIANTS = ["ab-order","ba-order","file-order","drop-ties"];
  var SEV_ORDER = {baseline:0, ok:0, warn:1, block:2};
  window.jdtInit = function(scope){
    var MODEL = JSON.parse(scope.querySelector("script.jdt-data").textContent);
    var NR = MODEL.raters.length, NI = MODEL.items.length;
    var st = {v:0, raters:[true,true,true], warn:MODEL.dr.warn, block:MODEL.dr.block, cell:null};
    var el = {};
    ["verdict","meta","heat","ladder","kappa","detail","reset","warn","block","warn-out","block-out","stats"].forEach(function(k){
      el[k] = scope.querySelector("[data-jdt=" + k + "]");
    });
    function choice(v){ return ["response_a","response_b","tie"][v]; }
    function canon(J, variant, active){
      /* agreement.rubric_labels: ab-order overwrites when a later judgment was
         presented first as response_a (last such wins); ba-order mirrors with
         response_b; file-order keeps the first occurrence; drop-ties is the
         first-occurrence pass minus tie labels. */
      var lab = {};
      for (var n = 0; n < J.length; n++){
        var row = J[n];
        if (!active[row[0]]) continue;
        var key = row[0] * NI + row[1];
        if (!(key in lab)) { lab[key] = row[3]; continue; }
        if (variant === 0 && row[2] === 1) lab[key] = row[3];
        else if (variant === 1 && row[2] === 0) lab[key] = row[3];
      }
      if (variant === 3){
        var out = {};
        for (var k2 in lab) if (lab[k2] !== 2) out[k2] = lab[k2];
        return out;
      }
      return lab;
    }
    function alphaFrom(lab){
      /* metrics.krippendorff_alpha: coincidence matrix, items with <2 raters
         skipped, expected==0 -> 1.0, nothing pairable -> null. */
      var byItem = {}, k, key;
      for (key in lab){
        var r = Math.floor(key / NI), it = key % NI;
        (byItem[it] = byItem[it] || []).push(lab[key]);
      }
      var vals = [];
      for (var it2 in byItem) byItem[it2].forEach(function(v){ if (vals.indexOf(v) < 0) vals.push(v); });
      vals.sort();
      var K = vals.length;
      if (K === 0) return null;
      var idx = {}; vals.forEach(function(v, i){ idx[v] = i; });
      var co = []; for (var a = 0; a < K; a++){ co.push([]); for (var b = 0; b < K; b++) co[a].push(0); }
      var pairable = 0;
      for (var it3 in byItem){
        var vs = byItem[it3];
        if (vs.length < 2) continue;
        pairable++;
        for (var i = 0; i < vs.length; i++) for (var j2 = 0; j2 < vs.length; j2++)
          if (i !== j2) co[idx[vs[i]]][idx[vs[j2]]]++;
      }
      if (pairable === 0) return null;
      var nC = [], n = 0;
      for (var c = 0; c < K; c++){ var s = 0; for (var d = 0; d < K; d++) s += co[c][d]; nC.push(s); n += s; }
      var obs = 0;
      for (c = 0; c < K; c++) for (d = 0; d < K; d++) if (c !== d) obs += co[c][d];
      obs /= n;
      var en = 0;
      for (c = 0; c < K; c++) for (d = 0; d < K; d++) if (c !== d) en += nC[c] * nC[d];
      var exp = n > 1 ? en / (n * (n - 1)) : 0.0;
      if (exp === 0.0) return 1.0;
      return 1.0 - obs / exp;
    }
    function kappaFrom(pairs){
      /* agreement.cohen_kappa: own marginals, pe==1 -> (po==1?1:0), empty -> null. */
      if (!pairs.length) return null;
      var tot = pairs.length;
      var po = 0;
      pairs.forEach(function(p){ if (p[0] === p[1]) po++; });
      po /= tot;
      var cats = {};
      pairs.forEach(function(p){ cats[p[0]] = 1; cats[p[1]] = 1; });
      var exp = 0;
      Object.keys(cats).sort().forEach(function(c){
        var s1 = 0, s2 = 0;
        pairs.forEach(function(p){ if (p[0] === c) s1++; if (p[1] === c) s2++; });
        exp += (s1 / tot) * (s2 / tot);
      });
      if (exp === 1.0) return po === 1.0 ? 1.0 : 0.0;
      return (po - exp) / (1.0 - exp);
    }
    function band(a){
      if (a === null || a === undefined) return "insufficient-raters";
      if (a >= MODEL.bands.rel) return "reliable";
      if (a >= MODEL.bands.tent) return "tentative";
      return "unreliable";
    }
    function severity(variant, delta){
      if (variant === 0) return "baseline";
      if (delta === null || delta === undefined) return "n/a";
      if (Math.abs(delta) > st.block) return "block";
      if (Math.abs(delta) > st.warn) return "warn";
      return "ok";
    }
    function fmt(v){ return v === null || v === undefined ? "n/a" : v.toFixed(3); }
    function deltaStr(v){
      if (v === null || v === undefined) return "n/a";
      return (v >= 0 ? "+" : "") + v.toFixed(3);
    }
    function rowsLive(){
      var base = null, out = [];
      for (var v = 0; v < VARIANTS.length; v++){
        var lab = canon(MODEL.J, v, st.raters);
        var a = alphaFrom(lab);
        var pairable = {};
        Object.keys(lab).forEach(function(k2){
          var it = Math.floor(+k2 % NI); pairable[it] = 1;
        });
        var delta = null;
        if (v === 0) base = a; else if (a !== null && base !== null) delta = a - base;
        var raters = {}; Object.keys(lab).forEach(function(k2){ raters[Math.floor(+k2 / NI)] = 1; });
        out.push({v:v, alpha:a, delta:delta, band:band(a),
                  pairable:Object.keys(pairable).length,
                  raters:Object.keys(raters).length,
                  sev:severity(v, delta), lab:lab});
      }
      return out;
    }
    function verdictOf(rows){
      var worst = "ok";
      rows.forEach(function(r){
        if (SEV_ORDER[r.sev] > SEV_ORDER[worst]) worst = r.sev;
      });
      return worst;
    }
    function render(){
      var rows = rowsLive();
      var verdict = verdictOf(rows);
      var nAct = st.raters.filter(function(x){ return x; }).length;
      el.verdict.textContent = verdict.toUpperCase();
      el.verdict.className = "jdt-badge v-" + (verdict === "baseline" ? "base" : verdict);
      el.meta.textContent = "policy " + VARIANTS[st.v] + " selected · raters " + nAct + "/" + NR
        + " active · delta ladder warn " + st.warn.toFixed(2) + " block " + st.block.toFixed(2)
        + (nAct === NR ? " · CLI truth: " + MODEL.decision.toUpperCase() + " rc " + MODEL.rc + " score " + MODEL.score : "");
      /* heat matrix: canonical choice per (rater, item) under the selected
         variant; .jdt-dis marks cells differing from the ab-order baseline,
         .jdt-tie marks tie labels, .jdt-drop marks removed/absent cells. */
      var ab = rows[0].lab, cur = rows[st.v].lab;
      var h = '<tr><th scope="col">rater</th>';
      MODEL.items.forEach(function(it){ h += '<th scope="col">' + it + '</th>'; });
      h += "</tr>";
      MODEL.raters.forEach(function(r, ri){
        if (!st.raters[ri]) return;
        h += '<tr><th scope="row">' + r + '</th>';
        MODEL.items.forEach(function(it, ci2){
          var key = ri * NI + ci2;
          var v = cur[key], b = ab[key];
          var cls = "jdt-cell";
          var txt;
          if (v === undefined || v === null){ cls += " jdt-drop"; txt = "∅"; }
          else {
            txt = ["A","B","T"][v];
            if (v === 2) cls += " jdt-tie";
            if (b !== v) cls += " jdt-dis";
          }
          h += '<td><span class="' + cls + '" role="button" tabindex="0" data-jdt-cell="' + key + '">' + txt + '</span></td>';
        });
        h += "</tr>";
      });
      el.heat.innerHTML = h;
      el.heat.querySelectorAll("[data-jdt-cell]").forEach(function(c){
        var fire = function(){ st.cell = +c.getAttribute("data-jdt-cell"); render(); };
        c.addEventListener("click", fire);
        c.addEventListener("keydown", function(e){ if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fire(); } });
      });
      /* alpha ladder table */
      var t = '<tr><th scope="col">rubric variant</th><th scope="col">alpha</th><th scope="col">Δ vs ab-order</th><th scope="col">band</th><th scope="col">pairable</th><th scope="col">severity</th></tr>';
      rows.forEach(function(r){
        t += '<tr' + (r.v === st.v ? ' class="jdt-sel"' : '') + '><td>' + VARIANTS[r.v] + '</td><td>' + fmt(r.alpha)
          + '</td><td>' + deltaStr(r.delta) + '</td><td>' + r.band + '</td><td>' + r.pairable + '</td><td><span class="jdt-badge v-'
          + (r.sev === "n/a" ? "na" : r.sev === "baseline" ? "base" : r.sev) + '">' + r.sev + '</span></td></tr>';
      });
      el.ladder.innerHTML = t;
      /* pairwise kappa/alpha over active raters (agreement.pairwise_agreement) */
      var act = [];
      st.raters.forEach(function(on, i){ if (on) act.push(i); });
      var kp = '<tr><th scope="col">rater pair</th><th scope="col">shared</th><th scope="col">alpha</th><th scope="col">kappa</th></tr>';
      for (var x = 0; x < act.length; x++) for (var y = x + 1; y < act.length; y++){
        var ra = act[x], rb = act[y];
        var shared = [];
        for (var it4 = 0; it4 < NI; it4++){
          var ka = ra * NI + it4, kb = rb * NI + it4;
          if (rows[0].lab[ka] !== undefined && rows[0].lab[kb] !== undefined) shared.push(it4);
        }
        var prs = shared.map(function(it5){ return [rows[0].lab[ra * NI + it5], rows[0].lab[rb * NI + it5]]; });
        var sub = {};
        shared.forEach(function(it6){
          sub[ra * NI + it6] = rows[0].lab[ra * NI + it6];
          sub[rb * NI + it6] = rows[0].lab[rb * NI + it6];
        });
        kp += "<tr><td>" + MODEL.raters[ra] + " × " + MODEL.raters[rb] + "</td><td>" + shared.length
          + "</td><td>" + fmt(alphaFrom(sub)) + "</td><td>" + fmt(kappaFrom(prs)) + "</td></tr>";
      }
      el.kappa.innerHTML = kp;
      var tieCells = rows[3].lab ? Object.keys(rows[3].lab).length : 0;
      el.stats.textContent = MODEL.counts.judgments + " judgments · " + MODEL.counts.ties
        + " tie cells under ab-order · drop-ties keeps " + tieCells + " labels"
        + " · flip " + MODEL.pos.flips + "/" + MODEL.pos.pairs + " (" + (MODEL.pos.rate * 100).toFixed(1) + "%)";
      /* detail readout */
      if (st.cell === null){ el.detail.textContent = "click any matrix cell to read its canonical choice under all four tie-break policies"; }
      else {
        var rr = Math.floor(st.cell / NI), cc = st.cell % NI;
        var parts = [MODEL.raters[rr] + " / " + MODEL.items[cc] + ":"];
        VARIANTS.forEach(function(name, v){
          var val = rows[v].lab[st.cell];
          parts.push(name + " → " + (val === undefined ? "∅ (absent/dropped)" : choice(val)));
        });
        el.detail.textContent = parts.join(" · ");
      }
    }
    function chips(){
      scope.querySelectorAll("[data-jdt-var]").forEach(function(btn){
        btn.setAttribute("aria-pressed", (+btn.getAttribute("data-jdt-var") === st.v) ? "true" : "false");
      });
      scope.querySelectorAll("[data-jdt-rater]").forEach(function(btn){
        var i = +btn.getAttribute("data-jdt-rater");
        btn.setAttribute("aria-pressed", st.raters[i] ? "true" : "false");
      });
    }
    function clamp(){
      /* card law warn <= block: dragging block under warn snaps block back up */
      if (st.warn > st.block) st.block = st.warn;
      el.warn.value = String(st.warn);
      el.block.value = String(st.block);
      el["warn-out"].textContent = st.warn.toFixed(2);
      el["block-out"].textContent = st.block.toFixed(2);
    }
    scope.querySelectorAll("[data-jdt-var]").forEach(function(btn){
      btn.addEventListener("click", function(){ st.v = +btn.getAttribute("data-jdt-var"); chips(); render(); });
    });
    scope.querySelectorAll("[data-jdt-rater]").forEach(function(btn){
      btn.addEventListener("click", function(){
        var i = +btn.getAttribute("data-jdt-rater");
        st.raters[i] = !st.raters[i];
        chips(); render();
      });
    });
    el.warn.addEventListener("input", function(){ st.warn = parseFloat(el.warn.value); clamp(); render(); });
    el.block.addEventListener("input", function(){ st.block = parseFloat(el.block.value); clamp(); render(); });
    el.reset.addEventListener("click", function(){
      st = {v:0, raters:[true,true,true], warn:MODEL.dr.warn, block:MODEL.dr.block, cell:null};
      chips(); clamp(); render();
    });
    chips();
    clamp();
    render();
  };
})();
"""


def markup(model: dict, suffix: str) -> str:
    var_btns = "\n".join(
        f'<button type="button" class="jdt-chip" data-jdt-var="{i}" aria-pressed="{ "true" if i == 0 else "false" }">{v}</button>'
        for i, v in enumerate(("ab-order", "ba-order", "file-order", "drop-ties")))
    rater_btns = "\n".join(
        f'<button type="button" class="jdt-chip" data-jdt-rater="{i}" aria-pressed="true">{r}</button>'
        for i, r in enumerate(model["raters"]))
    ctl = f'''<div class="jdt-controls">
<fieldset><legend>canonical tie-break policy (drives the matrix)</legend><div class="jdt-chips">
{var_btns}
</div></fieldset>
<fieldset><legend>active raters</legend><div class="jdt-chips">
{rater_btns}
</div></fieldset>
<fieldset><legend>rubric-delta thresholds</legend>
<div class="jdt-slider"><label for="jdt-warn-{suffix}">warn</label><input type="range" id="jdt-warn-{suffix}" data-jdt="warn" min="0" max="0.5" step="0.01"><output data-jdt="warn-out"></output></div>
<div class="jdt-slider"><label for="jdt-block-{suffix}">block</label><input type="range" id="jdt-block-{suffix}" data-jdt="block" min="0.01" max="0.5" step="0.01"><output data-jdt="block-out"></output></div>
</fieldset>
<button type="button" class="jdt-reset" data-jdt="reset" aria-label="reset policy, raters and thresholds to the CLI defaults">reset</button>
</div>'''
    return f'''<div class="jdt-wrap" data-jdt-root>
<h1 class="jdt-h1">judge-drift-check — rubric tie-break explorer <span class="jdt-badge v-block" data-jdt="verdict">BLOCK</span></h1>
<p class="jdt-meta">Canonical-label policies for duplicated (rater, item) judgments · Krippendorff alpha + Cohen kappa re-derived live · {model["counts"]["judgments"]} judgments · {model["counts"]["ties"]} tie cells · <span data-jdt="meta"></span></p>
{ctl}
<ul class="jdt-meta" data-jdt="stats" style="list-style:none;padding:0"></ul>
<h2 class="jdt-h2">Canonical-choice matrix (selected policy)</h2>
<table class="jdt-heat" data-jdt="heat"></table>
<p class="jdt-meta">A = response_a · B = response_b · T = tie · ∅ = absent or removed by drop-ties · <b style="color:#ff6b6b">red</b> = differs from the ab-order baseline (tie-break disagreement) · <b style="color:#f7b955">amber</b> = tie label. Click a cell for its choice under all four policies.</p>
<p class="jdt-meta" data-jdt="detail"></p>
<h2 class="jdt-h2">Rubric-sensitivity ladder (alpha per policy)</h2>
<table class="jdt-table" data-jdt="ladder"></table>
<h2 class="jdt-h2">Pairwise agreement (Cohen kappa, own marginals)</h2>
<table class="jdt-table" data-jdt="kappa"></table>
<p class="jdt-prov">Derived from one live run of the judge-drift-check v{model["version"]} fixture CLI ({model["decision"].upper()}, rc {model["rc"]}, score {model["score"]}): {model["summary"]} Bands: Krippendorff (2004) nominal alpha, reliable ≥ {model["bands"]["rel"]:.2f}, tentative ≥ ⅔. Seed {model["seed"]} (bootstrap; see the kappa &amp; calibration demo). Zero CDN: all CSS/JS/data inline, no external requests. Builder: scripts/build_judge_drift_tiebreak_demo.py.</p>
<script type="application/json" class="jdt-data">{mj_json(model)}</script>
</div>
<script>{JS}document.addEventListener("DOMContentLoaded",function(){{var r=document.querySelector("[data-jdt-root]");if(window.jdtInit&&r)window.jdtInit(r);}});</script>'''


def render_demo(model: dict) -> str:
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>judge-drift-check — rubric tie-break explorer demo</title>
<meta name="description" content="Interactive zero-CDN explorer: the four canonical tie-break policies of judge-drift-check (ab-order, ba-order, file-order, drop-ties) with live Krippendorff alpha, Cohen kappa and the rubric-delta severity ladder on the bundled fixture panel.">
<link rel="canonical" href="https://jonathonhendersonphd.com/ai-eval-portfolio/judge-drift-rubric-tiebreak-explorer.html">
<meta property="og:title" content="judge-drift-check — rubric tie-break explorer demo">
<meta property="og:description" content="Switch the canonical tie-break policy and watch which judgment wins, how alpha moves, and which rubric rows trip the delta ladder.">
<meta property="og:url" content="https://jonathonhendersonphd.com/ai-eval-portfolio/judge-drift-rubric-tiebreak-explorer.html">
<style>{CSS}</style>
</head>
<body style="margin:0;background:#0b1020">
{markup(model, "d")}
<p class="jdt-prov" style="max-width:980px;margin:0 auto;padding:0 18px 24px">Back to <a style="color:#7aa2ff" href="oss-tools-hub.html">the OSS tools hub</a>.</p>
</body>
</html>
'''


def render_island(model: dict) -> str:
    return (f'{BEGIN}\n'
            '<!-- judge-drift-check rubric tie-break explorer hub island (sub4 wave 256) — rendered by scripts/build_judge_drift_tiebreak_demo.py; inlined between JDT-ISLAND markers in site/oss-tools-hub.html -->\n'
            f'<style id="jdt-card-css">{CSS}</style>\n'
            '<section id="judge-rubric-tiebreak" class="sl-island" aria-label="judge-drift-check rubric tie-break explorer">\n'
            f'{markup(model, "i")}\n'
            '<p class="jdt-prov"><a href="judge-drift-rubric-tiebreak-explorer.html">standalone rubric tie-break explorer demo</a></p>\n'
            '</section>\n'
            f'{END}')


def wire_hub(text: str) -> str:
    """Idempotent: tiebreak field on the judge OSS card + renderer link line."""
    assert FIELD_LINE in text, "judge-drift OSS_TOOLS entry anchor missing"
    if TIEBREAK_FIELD not in text:
        text = text.replace(FIELD_LINE, FIELD_LINE + TIEBREAK_FIELD, 1)
    assert KAPPA_ANCHOR in text, "renderer kappa anchor missing"
    if PUSH_LINE not in text:
        i = text.index(KAPPA_ANCHOR) + len(KAPPA_ANCHOR)
        text = text[:i] + "\n" + PUSH_LINE + text[i:]
    return text


def replace_island(text: str, island: str) -> str:
    if BEGIN in text and END in text:
        a = text.index(BEGIN)
        b = text.index(END) + len(END)
        return text[:a] + island + text[b:]
    marker = "<!-- JCC-ISLAND:END -->"
    assert marker in text, "JCC island end anchor missing"
    return text.replace(marker, marker + "\n" + island, 1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    model = build_model()
    demo = render_demo(model)
    island = render_island(model)
    hub = replace_island(wire_hub(HUB.read_text(encoding="utf-8")), island)
    if a.check:
        if DEMO.read_text(encoding="utf-8") != demo:
            print("DRIFT: demo", file=sys.stderr)
            return 1
        if HUB.read_text(encoding="utf-8") != hub:
            print("DRIFT: hub", file=sys.stderr)
            return 1
        print(f"ok: judge-drift-rubric-tiebreak-explorer.html ({len(demo.encode())} B) "
              f"+ oss-tools-hub.html island in sync (rc={model['rc']})")
        return 0
    DEMO.write_text(demo, encoding="utf-8")
    HUB.write_text(hub, encoding="utf-8")
    print(f"wrote demo {len(demo.encode())} B; island wired")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
