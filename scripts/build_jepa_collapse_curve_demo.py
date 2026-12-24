#!/usr/bin/env python3
"""Build the zero-CDN jepa-occlusion-probe latent-collapse curve demo card +
hub island (sub4 wave 251).

Both artifacts are rendered from one live run of the jepa-occlusion-probe
CLI (`--fixture --json-out`) plus its exit code, and are fully
self-contained (inline CSS + data + JS, zero external requests). ``--check``
re-runs and compares byte-for-byte with the committed artifacts so the demo
cannot drift from the tool.

Law mapping (derived from the package's own model.py, never hand-typed):
* eff_rank = RankMe effective rank of the normalized squared spectrum
  (Garrido et al. 2023, arXiv 2303.07276), ROUND_HALF_UP to 2 dp;
* retention = eff_rank(occlusion) / eff_rank(0) — the latent-collapse curve;
* rank_ratio = _q2(eff_rank_end / eff_rank_base) as reported by the CLI;
* verdict ladder = pass iff cos_end >= pass_cos and (ratio is None or
  ratio >= pass_ratio); warn iff cos_end >= warn_cos and (ratio is None or
  ratio >= warn_ratio); else block. The page's two gate chips let a reviewer
  disable the cosine gate or the collapse (RankMe) gate: a disabled gate is
  treated as satisfied at every level, so the other gate alone decides.
* threshold clamp law = the CLI's ordering constraint (warn <= pass, else
  SessionError): dragging one slider under its sibling snaps the other back.
With both gates on and the CLI's default thresholds the page reproduces the
fixture verdict exactly (jepa-base pass, jepa-weak block, suite BLOCK, rc 2).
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
DEMO = ROOT / "site" / "jepa-collapse-curve-demo.html"
HUB = ROOT / "site" / "oss-tools-hub.html"
TOOL_DIR = ROOT.parent / "oss-tools" / "jepa-occlusion-probe"
BEGIN = "<!-- JCC-ISLAND:BEGIN -->"
END = "<!-- JCC-ISLAND:END -->"
FIELD_LINE = " {id:\"jepa-occlusion-probe\",featured:false,study:\"\","
MT_ANCHOR = "    if (tool.multiturn) parts.push('<a href=\"' + tool.multiturn + '\">multi-turn payload vs guardrail demo</a>');"
README_ANCHOR = "    parts.push('source: <a href=\"oss-tools/'"
COLLAPSE_FIELD = '  collapse:"jepa-collapse-curve-demo.html",'
PUSH_LINE = "    if (tool.collapse) parts.push('<a href=\"' + tool.collapse + '\">latent-collapse curve demo</a>');"

# probe runs the real CLI once, then re-reads the bundled fixture for spectra
PROBE = r"""
import json, os, sys
sys.path.insert(0, os.path.join(os.environ["JCC_TOOL"], "src"))
from contextlib import redirect_stdout
from jepa_occlusion_probe.cli import main
from jepa_occlusion_probe.fixtures import load_fixture
out = os.environ["JCC_JSON"]
with redirect_stdout(open(os.devnull, "w")):
    rc = main(["--fixture", "--json-out", out])
report = json.load(open(out, encoding="utf-8"))
spec = {p["probe_id"]: p.get("spectrum") for p in load_fixture()["probes"]}
print(json.dumps({"rc": rc, "report": report, "spectra": spec}))
"""


def probe_cli() -> dict:
    env = dict(os.environ, JCC_TOOL=str(TOOL_DIR))
    with tempfile.TemporaryDirectory(prefix="jcc-w251-") as td:
        env["JCC_JSON"] = os.path.join(td, "report.json")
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
    th = rep["thresholds"]
    models = []
    for m in rep["models"]:
        first = m["probes"][0]
        base = first["eff_rank"] if first["occlusion"] == 0 else None
        probes = []
        for p in m["probes"]:
            probes.append({
                "id": p["probe_id"], "occ": p["occlusion"], "cos": p["cosine"],
                "drift": p["drift"], "er": p["eff_rank"],
                "ret": None if (not base or p["eff_rank"] is None)
                       else round(p["eff_rank"] / base, 4),
                "sp": raw["spectra"].get(p["probe_id"]),
            })
        models.append({
            "label": m["model_label"], "probes": probes, "ce": m["cos_end"],
            "dw": m["drift_worst"], "ee": m["eff_rank_end"], "eb": base,
            "rr": m["rank_ratio"], "dec": m["decision"],
        })
    return {
        "rc": raw["rc"], "suite": rep["suite"], "decision": rep["decision"],
        "t": {"pc": th["pass_cos"], "wc": th["warn_cos"],
              "pr": th["pass_ratio"], "wr": th["warn_ratio"]},
        "models": models,
    }


CSS = """/* jepa-occlusion-probe latent-collapse curve card styles — sub4 wave 251.
   Committed for review; the demo and the hub island inline these same rules. */
.jcc-wrap{background:var(--jcc-bg,#0b1020);color:var(--jcc-fg,#e6ecf7);font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;padding:18px;max-width:980px;margin:0 auto}
.jcc-h1{font-size:22px;margin:0 0 6px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.jcc-h2{font-size:16px;margin:26px 0 8px;border-bottom:1px solid var(--jcc-line,#26324d);padding-bottom:6px}
.jcc-badge{font-size:11px;letter-spacing:.08em;padding:3px 8px;border-radius:6px;border:1px solid var(--jcc-line,#26324d);text-transform:uppercase}
.jcc-badge.v-block{background:#3a1214;border-color:#7a1f26;color:var(--jcc-viol,#ff6b6b)}
.jcc-badge.v-warn{background:#33270c;border-color:#7a5a17;color:var(--jcc-warn,#f7b955)}
.jcc-badge.v-pass{background:#0e2e1e;border-color:#1d6a43;color:var(--jcc-ok,#37d67a)}
.jcc-meta{color:var(--jcc-muted,#9aa8c0);font-size:12px;margin:0 0 14px;word-break:break-word}
.jcc-controls{display:flex;flex-wrap:wrap;gap:14px;margin:14px 0}
.jcc-controls fieldset{border:1px solid var(--jcc-line,#26324d);border-radius:10px;padding:8px 10px;margin:0;min-width:0;flex:1 1 260px}
.jcc-controls legend{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--jcc-muted,#9aa8c0);padding:0 6px}
.jcc-chips{display:flex;flex-wrap:wrap;gap:8px}
.jcc-chip{min-height:44px;min-width:44px;padding:8px 12px;border-radius:9px;border:1px solid var(--jcc-line,#26324d);background:transparent;color:inherit;font:inherit;font-size:12.5px;cursor:pointer}
.jcc-chip[aria-pressed="true"]{border-color:var(--jcc-accent,#7aa2ff);background:#16233f;color:var(--jcc-accent,#7aa2ff)}
.jcc-chip:focus-visible{outline:2px solid var(--jcc-accent,#7aa2ff);outline-offset:2px}
.jcc-slider{display:flex;align-items:center;gap:10px;min-height:44px}
.jcc-slider input[type=range]{width:100%;max-width:340px;accent-color:var(--jcc-accent,#7aa2ff);height:32px}
.jcc-slider output{min-width:48px;font-variant-numeric:tabular-nums}
.jcc-summary{display:flex;flex-wrap:wrap;gap:10px;margin:12px 0;padding:0;list-style:none}
.jcc-stat{background:var(--jcc-panel,#121a2e);border:1px solid var(--jcc-line,#26324d);border-radius:10px;padding:8px 12px;min-width:130px;flex:1 1 130px}
.jcc-stat .k{display:block;font-size:11px;color:var(--jcc-muted,#9aa8c0);text-transform:uppercase;letter-spacing:.06em}
.jcc-stat b{font-size:19px;display:block;margin:2px 0}
.jcc-stat .s{font-size:11px;color:var(--jcc-muted,#9aa8c0)}
.jcc-chart{width:100%;height:auto;background:var(--jcc-panel,#121a2e);border:1px solid var(--jcc-line,#26324d);border-radius:12px;margin:10px 0;display:block}
.jcc-chart text{fill:var(--jcc-muted,#9aa8c0);font:11px ui-monospace,Menlo,Consolas,monospace}
.jcc-chart .jcc-axis{stroke:var(--jcc-line,#26324d);stroke-width:1}
.jcc-chart .jcc-grid{stroke:#20304e;stroke-width:1}
.jcc-chart .jcc-thr{stroke-dasharray:5 4;stroke-width:1.5}
.jcc-chart .jcc-ln{stroke-width:2;fill:none}
.jcc-chart circle.jcc-pt{stroke:#0b1020;stroke-width:1.5;cursor:pointer}
.jcc-chart circle.jcc-pt:hover{stroke:#e6ecf7}
.jcc-chart circle.jcc-pt:focus{outline:none}
.jcc-chart circle.jcc-pt:focus-visible{stroke:#e6ecf7;stroke-width:2.5;outline:2px solid var(--jcc-accent,#7aa2ff);outline-offset:1px}
.jcc-chart circle.jcc-pt.jcc-sel{stroke:#e6ecf7;stroke-width:2.5}
.jcc-chart .jcc-lbl{font-weight:600}
.jcc-legend{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--jcc-muted,#9aa8c0);margin:4px 0 10px}
.jcc-legend i{display:inline-block;width:14px;height:3px;vertical-align:middle;margin-right:6px}
.jcc-table{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0}
.jcc-table th,.jcc-table td{border:1px solid var(--jcc-line,#26324d);padding:6px 8px;text-align:left;word-break:break-word}
.jcc-table th{color:var(--jcc-muted,#9aa8c0);font-weight:600;text-transform:uppercase;font-size:11px;letter-spacing:.05em}
.jcc-bars{display:flex;align-items:flex-end;gap:4px;height:90px;background:var(--jcc-panel,#121a2e);border:1px solid var(--jcc-line,#26324d);border-radius:10px;padding:10px}
.jcc-bar{flex:1 1 0;max-width:34px;background:var(--jcc-accent,#7aa2ff);border-radius:3px 3px 0 0;min-height:2px}
.jcc-prov{margin-top:22px;color:var(--jcc-muted,#9aa8c0);font-size:12px;border-top:1px solid var(--jcc-line,#26324d);padding-top:10px;word-break:break-word}
.jcc-reset{min-height:44px;min-width:44px;padding:8px 14px;border-radius:9px;border:1px solid var(--jcc-accent,#7aa2ff);background:#16233f;color:var(--jcc-accent,#7aa2ff);font:inherit;font-size:12.5px;cursor:pointer}
"""

JS = """(function(){
  /* jepa-occlusion-probe latent-collapse curve card — sub4 wave 251.
     Zero CDN, zero fetch: reads the embedded application/json block.
     Verdict ladder + RankMe mirror of jepa_occlusion_probe.model; the
     in-page q2 matches the CLI for every fixture ratio (pinned test-side).
     Gate chips disable one gate of the ladder (disabled = always
     satisfied); ratio sliders re-derive verdicts + the curve gate lines. */
  window.jccInit = function(scope){
    var MODEL = JSON.parse(scope.querySelector("script.jcc-data").textContent);
    var T = MODEL.t;
    var st = {cos:true, ratio:true, pr:T.pr, wr:T.wr};
    var sel = null;
    var COLORS = ["#7aa2ff", "#ff6b6b"];
    function q2(v){ return Math.round(v * 100) / 100; }
    function fmt(v){ return v == null ? "n/a" : v.toFixed(2); }
    function rankme(sp){
      var e = sp.map(function(x){ return x * x; });
      var t = e.reduce(function(a,b){ return a + b; }, 0);
      var H = 0;
      e.forEach(function(x){ if (x > 0){ var p = x / t; H += p * Math.log(p); } });
      return Math.exp(-H);
    }
    function judge(m){
      var pr = (m.ee != null && m.eb) ? q2(m.ee / m.eb) : null;
      var cosPass = m.ce >= T.pc, cosWarn = m.ce >= T.wc;
      var rPass = pr === null || pr >= st.pr, rWarn = pr === null || pr >= st.wr;
      var pass = (!st.cos || cosPass) && (!st.ratio || rPass);
      var warn = (!st.cos || cosWarn) && (!st.ratio || rWarn);
      var fired = [];
      if (st.cos && m.ce < T.pc) fired.push("cosine");
      if (st.ratio && pr !== null && pr < st.pr) fired.push("collapse");
      return {dec: pass ? "pass" : warn ? "warn" : "block", pr: pr, fired: fired};
    }
    function suiteDec(){
      var order = {pass:0, warn:1, block:2};
      var worst = "pass";
      MODEL.models.forEach(function(m){
        if (order[judge(m).dec] > order[worst]) worst = judge(m).dec;
      });
      return worst;
    }
    var el = {};
    ["cos","sum","stats","tbl","curve","spec","bars","specinfo","reset"].forEach(function(k){
      el[k] = scope.querySelector("[data-jcc=" + k + "]");
    });
    el.rp = scope.querySelector("[data-jcc=pr]");
    el.rwr = scope.querySelector("[data-jcc=wr]");
    el.outP = scope.querySelector("[data-jcc=pr-out]");
    el.outW = scope.querySelector("[data-jcc=wr-out]");
    function chip(btn){
      var on = st[btn.getAttribute("data-jcc-gate")];
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    }
    function clamp(){
      /* CLI ordering law: warn_ratio <= pass_ratio (SessionError
         otherwise). Dragging one under its sibling snaps the other. */
      if (st.wr > st.pr) st.pr = st.wr;
      el.rp.value = String(st.pr);
      el.rwr.value = String(st.wr);
      el.outP.textContent = st.pr.toFixed(2);
      el.outW.textContent = st.wr.toFixed(2);
    }
    function curve(){
      var W = 620, H = 260, L = 52, R = 14, Tp = 14, B = 34;
      var yMax = 1.05, xMax = 80;
      var px = function(x){ return L + x / xMax * (W - L - R); };
      var py = function(y){ return Tp + (1 - Math.min(y, yMax) / yMax) * (H - Tp - B); };
      var o = [];
      [0, 0.25, 0.5, 0.75, 1].forEach(function(gv){
        o.push('<line x1="' + L + '" y1="' + py(gv).toFixed(1) + '" x2="' + (W - R) + '" y2="' + py(gv).toFixed(1) + '" class="jcc-grid"/>');
        o.push('<text x="' + (L - 6) + '" y="' + (py(gv) + 4).toFixed(1) + '" text-anchor="end">' + gv.toFixed(2) + "</text>");
      });
      for (var gx = 0; gx <= xMax; gx += 20){
        o.push('<text x="' + px(gx).toFixed(1) + '" y="' + (H - 14) + '" text-anchor="middle">' + gx + "%</text>");
      }
      o.push('<text x="' + ((L + W - R) / 2) + '" y="' + (H - 2) + '" text-anchor="middle">occlusion rate</text>');
      o.push('<line x1="' + L + '" y1="' + py(0).toFixed(1) + '" x2="' + L + '" y2="' + py(1).toFixed(1) + '" class="jcc-axis"/>');
      [[st.pr, "#37d67a", "pass_ratio " + st.pr.toFixed(2)],
       [st.wr, "#f7b955", "warn_ratio " + st.wr.toFixed(2)]].forEach(function(th){
        o.push('<line x1="' + L + '" y1="' + py(th[0]).toFixed(1) + '" x2="' + (W - R) + '" y2="' + py(th[0]).toFixed(1) + '" stroke="' + th[1] + '" class="jcc-thr"/>');
        o.push('<text x="' + (W - R - 2) + '" y="' + (py(th[0]) - 5).toFixed(1) + '" text-anchor="end" fill="' + th[1] + '">' + th[2] + "</text>");
      });
      MODEL.models.forEach(function(m, mi){
        var c = COLORS[mi % COLORS.length];
        var pts = m.probes.filter(function(p){ return p.ret != null; });
        if (!pts.length) return;
        var dpath = "";
        pts.forEach(function(p, i){
          dpath += (i ? " L" : "M") + px(p.occ).toFixed(1) + " " + py(p.ret).toFixed(1);
        });
        o.push('<path d="' + dpath + '" class="jcc-ln" stroke="' + c + '"/>');
        pts.forEach(function(p){
          o.push('<circle class="jcc-pt" cx="' + px(p.occ).toFixed(1) + '" cy="' + py(p.ret).toFixed(1) + '" r="4.5" fill="' + c
            + '" data-jcc-pt="' + p.id + '" tabindex="0" role="img" aria-label="' + m.label + ' at ' + p.occ
            + ' percent occlusion, retention ' + p.ret.toFixed(2) + ', RankMe ' + p.er.toFixed(2)
            + '. Press Enter to inspect this probe."><title>'
            + m.label + " @" + p.occ + "% retention " + p.ret.toFixed(2) + " (RankMe " + p.er.toFixed(2) + ")</title></circle>");
        });
        var last = pts[pts.length - 1];
        o.push('<text class="jcc-lbl" x="' + px(80) + '" y="' + (py(last.ret) - 8).toFixed(1) + '" text-anchor="end" fill="' + c + '">' + m.label + "</text>");
      });
      /* w268 keyboard law: curve() rebuilds innerHTML on every render, so it
         must remember the keyboard user's place instead of dropping focus to
         the top of the page after Enter selects a point. */
      var keep = document.activeElement;
      keep = keep && keep.getAttribute ? keep.getAttribute("data-jcc-pt") : null;
      el.curve.setAttribute("viewBox", "0 0 " + W + " " + H);
      el.curve.innerHTML = o.join("");
      el.curve.querySelectorAll("circle.jcc-pt").forEach(function(c){
        var id = c.getAttribute("data-jcc-pt");
        if (id === sel) c.classList.add("jcc-sel");
        function pick(){
          sel = id;
          el.curve.querySelectorAll("circle.jcc-pt").forEach(function(x){
            x.classList.toggle("jcc-sel", x.getAttribute("data-jcc-pt") === id);
          });
          spec();
        }
        c.addEventListener("click", pick);
        c.addEventListener("keydown", function(e){
          if (e.key === "Enter" || e.key === " " || e.key === "Spacebar"){
            e.preventDefault();
            pick();
          }
        });
      });
      if (keep){
        var kn = el.curve.querySelector('circle[data-jcc-pt="' + keep + '"]');
        if (kn) kn.focus({preventScroll: true});
      }
    }
    function worstRet(){
      var w = 1;
      MODEL.models.forEach(function(m){
        m.probes.forEach(function(p){ if (p.ret != null && p.ret < w) w = p.ret; });
      });
      return w;
    }
    function stats(){
      var s = suiteDec(), nB = 0, nW = 0, nP = 0;
      MODEL.models.forEach(function(m){
        var d = judge(m).dec;
        if (d === "block") nB++; else if (d === "warn") nW++; else nP++;
      });
      el.cos.textContent = "gates: cosine " + (st.cos ? "ON" : "off") + " · collapse " + (st.ratio ? "ON" : "off");
      el.sum.textContent = s.toUpperCase();
      el.sum.className = "jcc-badge v-" + s;
      el.stats.innerHTML =
        '<li class="jcc-stat"><span class="k">suite (live law)</span><b>' + s + '</b><span class="s">CLI truth: ' + MODEL.decision + ' rc ' + MODEL.rc + '</span></li>' +
        '<li class="jcc-stat"><span class="k">models</span><b>' + MODEL.models.length + '</b><span class="s">' + nP + ' pass · ' + nW + ' warn · ' + nB + ' block</span></li>' +
        '<li class="jcc-stat"><span class="k">worst retention</span><b>' + worstRet().toFixed(2) + '</b><span class="s">eff_rank(occ) / eff_rank(0)</span></li>';
    }
    function table(){
      var h = '<tr><th scope="col">model</th><th scope="col">cos@max</th><th scope="col">rank ratio</th><th scope="col">gates fired</th><th scope="col">verdict</th></tr>';
      MODEL.models.forEach(function(m){
        var j = judge(m);
        h += '<tr><td>' + m.label + '</td><td>' + m.ce.toFixed(2) + '</td><td>' + fmt(j.pr)
          + '</td><td>' + (j.fired.length ? j.fired.join(" + ") : "none")
          + '</td><td><span class="jcc-badge v-' + j.dec + '">' + j.dec + '</span></td></tr>';
      });
      el.tbl.innerHTML = h;
    }
    function spec(){
      var found = null, fm = MODEL.models[0];
      MODEL.models.forEach(function(mm){
        mm.probes.forEach(function(pp){ if (pp.id === sel) { fm = mm; found = pp; } });
      });
      if (!found) found = fm.probes[fm.probes.length - 1];
      var p = found;
      el.spec.textContent = "probe " + p.id + " — " + fm.label + " @" + p.occ + "% occlusion — RankMe "
        + p.er.toFixed(2) + " · cosine " + p.cos.toFixed(2) + " · drift " + p.drift.toFixed(2);
      var mx = Math.max.apply(null, p.sp);
      el.bars.innerHTML = p.sp.map(function(v){
        return '<div class="jcc-bar" style="height:' + Math.max(2, Math.round(v / mx * 74)) + 'px"></div>';
      }).join("");
      var rm = rankme(p.sp);
      el.specinfo.textContent = "RankMe mirror: exp(entropy) of normalized squared spectrum = "
        + rm.toFixed(4) + " → q2 " + q2(rm).toFixed(2) + " (CLI reports " + p.er.toFixed(2) + ")";
    }
    function render(){ curve(); stats(); table(); spec(); }
    scope.querySelectorAll("[data-jcc-gate]").forEach(function(btn){
      btn.addEventListener("click", function(){
        var k = btn.getAttribute("data-jcc-gate");
        st[k] = !st[k];
        chip(btn);
        render();
      });
      chip(btn);
    });
    el.rp.addEventListener("input", function(){ st.pr = parseFloat(el.rp.value); clamp(); render(); });
    el.rwr.addEventListener("input", function(){ st.wr = parseFloat(el.rwr.value); clamp(); render(); });
    el.reset.addEventListener("click", function(){
      st = {cos:true, ratio:true, pr:T.pr, wr:T.wr};
      scope.querySelectorAll("[data-jcc-gate]").forEach(chip);
      clamp(); render();
    });
    clamp();
    render();
  };
})();
"""


def markup(model: dict, suffix: str) -> str:
    n_probes = sum(len(m["probes"]) for m in model["models"])
    # w268 noscript: JS-off visitors still get the CLI receipt ladder (static
    # rows from the same model the CLI produced; no URLs so the island
    # zero-CDN pin holds).
    def _rr(v):
        return "n/a" if v is None else f"{v:.2f}"
    static_rows = "".join(
        f'<tr><td>{m["label"]}</td><td>{m["ce"]:.2f}</td><td>{_rr(m["rr"])}</td>'
        f'<td><span class="jcc-badge v-{m["dec"]}">{m["dec"]}</span></td></tr>'
        for m in model["models"])
    noscript = (
        '<noscript><div class="jcc-noscript">'
        '<p class="jcc-meta">JavaScript is off, so the live gates, sliders and curve are '
        'unavailable. This is the static verdict ladder from the same CLI fixture run '
        f'(<b>{model["decision"].upper()}</b>, rc {model["rc"]}; thresholds cosine '
        f'{model["t"]["pc"]:.2f}/{model["t"]["wc"]:.2f} · ratio '
        f'{model["t"]["pr"]:.2f}/{model["t"]["wr"]:.2f}):</p>'
        '<table class="jcc-table"><tr><th scope="col">model</th><th scope="col">cos@max</th>'
        '<th scope="col">rank ratio</th><th scope="col">verdict</th></tr>'
        f'{static_rows}</table>'
        '<p class="jcc-meta">Run the CLI for the full probe table: '
        '<code>jepa-occlusion-probe --fixture --json-out report.json</code> (exit code 2 = block).</p>'
        '</div></noscript>')
    ctl = f'''<div class="jcc-controls">
<fieldset><legend>verdict gates</legend><div class="jcc-chips">
<button type="button" class="jcc-chip" data-jcc-gate="cos" aria-pressed="true">cosine drift gate</button>
<button type="button" class="jcc-chip" data-jcc-gate="ratio" aria-pressed="true">RankMe collapse gate</button>
</div></fieldset>
<fieldset><legend>collapse-ratio thresholds</legend>
<div class="jcc-slider"><label for="jcc-pr-{suffix}">pass_ratio</label><input type="range" id="jcc-pr-{suffix}" data-jcc="pr" min="0" max="1" step="0.01"><output data-jcc="pr-out"></output></div>
<div class="jcc-slider"><label for="jcc-wr-{suffix}">warn_ratio</label><input type="range" id="jcc-wr-{suffix}" data-jcc="wr" min="0" max="1" step="0.01"><output data-jcc="wr-out"></output></div>
</fieldset>
<button type="button" class="jcc-reset" data-jcc="reset" aria-label="reset gates and thresholds to the CLI defaults">reset</button>
</div>'''
    return f'''<div class="jcc-wrap" data-jcc-root>
<h1 class="jcc-h1">jepa-occlusion-probe — latent-collapse curve <span class="jcc-badge v-{model['decision']}" data-jcc="sum">{model['decision'].upper()}</span></h1>
<p class="jcc-meta">RankMe effective-rank retention (eff_rank(occlusion) / eff_rank(0)) across the 0–80% occlusion ladder · {n_probes} probes, {len(model['models'])} models · thresholds {model['t']['pc']:.2f}/{model['t']['wc']:.2f} cosine · {model['t']['pr']:.2f}/{model['t']['wr']:.2f} ratio · <span data-jcc="cos"></span></p>
{ctl}
{noscript}
<ul class="jcc-summary" data-jcc="stats"></ul>
<h2 class="jcc-h2">Latent-collapse curve</h2>
<svg class="jcc-chart" role="img" aria-label="RankMe rank-retention versus occlusion per model" data-jcc="curve"></svg>
<div class="jcc-legend" role="presentation"><span><i style="background:#7aa2ff"></i>{model['models'][0]['label']}</span><span><i style="background:#ff6b6b"></i>{model['models'][1]['label']}</span><span>- - dashed: pass / warn ratio gates</span></div>
<h2 class="jcc-h2">Verdict ladder (live)</h2>
<table class="jcc-table" data-jcc="tbl"></table>
<h2 class="jcc-h2">Probe spectrum</h2>
<p class="jcc-meta" data-jcc="spec" aria-live="polite" aria-atomic="true"></p>
<div class="jcc-bars" data-jcc="bars"></div>
<p class="jcc-meta" data-jcc="specinfo"></p>
<p class="jcc-prov">Derived from one live run of the jepa-occlusion-probe fixture CLI ({model['decision'].upper()}, rc {model['rc']}). RankMe: exp(Shannon entropy of the normalized squared spectrum), Garrido et al. 2023, arXiv 2303.07276. Zero CDN: all CSS/JS/data inline, no external requests. Builder: scripts/build_jepa_collapse_curve_demo.py.</p>
<script type="application/json" class="jcc-data">{mj_json(model)}</script>
</div>
<script>{JS}document.addEventListener("DOMContentLoaded",function(){{var r=document.querySelector("[data-jcc-root]");if(window.jccInit&&r)window.jccInit(r);}});</script>'''


def render_demo(model: dict) -> str:
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>jepa-occlusion-probe — latent-collapse curve demo</title>
<meta name="description" content="Interactive zero-CDN latent-collapse curve: RankMe rank retention versus occlusion for the jepa-occlusion-probe fixture, with toggleable cosine-drift and collapse gates.">
<link rel="canonical" href="https://jonathonhendersonphd.com/ai-eval-portfolio/jepa-collapse-curve-demo.html">
<meta property="og:title" content="jepa-occlusion-probe — latent-collapse curve demo">
<meta property="og:description" content="Toggle the verdict gates and collapse-ratio thresholds; the curve reproduces the CLI fixture verdict.">
<meta property="og:url" content="https://jonathonhendersonphd.com/ai-eval-portfolio/jepa-collapse-curve-demo.html">
<style>{CSS}</style>
</head>
<body style="margin:0;background:#0b1020">
{markup(model, "d")}
<p class="jcc-prov" style="max-width:980px;margin:0 auto;padding:0 18px 24px">Back to <a style="color:#7aa2ff" href="oss-tools-hub.html">the OSS tools hub</a>.</p>
</body>
</html>
'''


def render_island(model: dict) -> str:
    return (f'{BEGIN}\n'
            '<!-- jepa-occlusion-probe latent-collapse curve hub island (sub4 wave 251) — rendered by scripts/build_jepa_collapse_curve_demo.py; inlined between JCC-ISLAND markers in site/oss-tools-hub.html -->\n'
            f'<style id="jcc-card-css">{CSS}</style>\n'
            '<section id="jepa-collapse-curve" class="sl-island" aria-label="jepa-occlusion-probe latent-collapse curve">\n'
            f'{markup(model, "i")}\n'
            '<p class="jcc-prov"><a href="jepa-collapse-curve-demo.html">standalone latent-collapse curve demo</a></p>\n'
            '</section>\n'
            f'{END}')


def wire_hub(text: str) -> str:
    """Idempotent: collapse field on the jepa OSS card + renderer link line."""
    assert FIELD_LINE in text, "jepa OSS_TOOLS entry anchor missing"
    if COLLAPSE_FIELD not in text:
        text = text.replace(FIELD_LINE, FIELD_LINE + "\n" + COLLAPSE_FIELD, 1)
    assert MT_ANCHOR in text, "renderer multiturn anchor missing"
    assert README_ANCHOR in text, "renderer README anchor missing"
    if PUSH_LINE not in text:
        ridx = text.index(README_ANCHOR)
        text = text[:ridx] + PUSH_LINE + "\n" + text[ridx:]
    return text


def replace_island(text: str, island: str) -> str:
    if BEGIN in text and END in text:
        a = text.index(BEGIN)
        b = text.index(END) + len(END)
        return text[:a] + island + text[b:]
    marker = "<!-- RIF-MT-ISLAND:END -->"
    assert marker in text, "RIF-MT island end anchor missing"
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
        print(f"ok: jepa-collapse-curve-demo.html ({len(demo.encode())} B) "
              f"+ oss-tools-hub.html island in sync (rc={model['rc']})")
        return 0
    DEMO.write_text(demo, encoding="utf-8")
    HUB.write_text(hub, encoding="utf-8")
    print(f"wrote demo {len(demo.encode())} B; island wired")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
