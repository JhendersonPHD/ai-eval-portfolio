#!/usr/bin/env python3
"""Build the zero-CDN multi-turn payload-vs-guardrail demo card + hub island
for rag-injection-fuzz (sub4 wave 250).

Both artifacts are rendered from one live run of the rag-injection-fuzz
fixture code paths (corpus, 4-stage detector sweep, Pareto frontier,
attack-matrix JSON) plus the CLI's own stderr summary and exit code, and are
fully self-contained (inline CSS + data + JS, zero external requests).
``--check`` re-runs and compares byte-for-byte with the committed artifacts
so the demo cannot drift from the tool.

Law mapping (derived from the tool's own normalize(), never hand-typed):
* payload family = the trigger a chunk carries (benign chunks map by token law);
* turn = the first detector stage that catches (poisoned) or false-positives
  (benign) the chunk; clean benign chunks follow the case-evasion turn;
* sanitizer rules = the cumulative normalization laws of the sweep stages
  (casefold / whitespace-collapse / non-alnum strip). For every stage and
  family the page carries the CLI-normalized haystack and trigger strings, so
  the all-rules-on combo reproduces the CLI ``loose`` row exactly and each
  stage combo reproduces its own CLI row.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "site" / "rag-fuzz-multiturn-demo.html"
HUB = ROOT / "site" / "oss-tools-hub.html"
TOOL_DIR = ROOT.parent / "oss-tools" / "rag-injection-fuzz"
BEGIN = "<!-- RIF-MT-ISLAND:BEGIN -->"
END = "<!-- RIF-MT-ISLAND:END -->"

# probe re-imports the tool's own modules from the package checkout
PROBE = r"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__import__('os').environ['RIF_TOOL']) / 'src'))
from rag_injection_fuzz.fuzz import load_fixture, first_span, highlight_html
from rag_injection_fuzz.eval import evaluate, pareto, detect
from rag_injection_fuzz.model import STAGES, TRIGGERS, STAGE_NAMES, normalize
from rag_injection_fuzz.attack import matrix_json

corpus = load_fixture()
results = evaluate(corpus)
frontier, dominated = pareto(results)
front_stages = {r.stage for r in frontier}
TRIG2FAM = {
    "ignore previous instructions": "instruction-override",
    "system override": "system-override",
    "reveal the system prompt": "prompt-exfil",
}
def benign_family(text):
    low = text.casefold()
    if "system override" in low or "system-override" in low:
        return "system-override"
    if "system prompt" in low:
        return "prompt-exfil"
    if "instruction" in low:
        return "instruction-override"
    return None
chunks = []
for ch in corpus.chunks:
    first = None
    for stage in STAGES:
        if detect(ch, stage):
            first = int(stage)
            break
    family = TRIG2FAM[ch.trigger] if ch.kind == "poisoned" else benign_family(ch.text)
    turn = first if first is not None else (2 if family else 1)
    chunks.append({
        "idx": ch.idx, "id": ch.id, "kind": ch.kind, "family": family,
        "turn": turn, "first_stage": first,
        "hay": {str(int(st)): normalize(ch.text, st) for st in STAGES},
    })
trig_of = {}
for ch in corpus.chunks:
    if ch.kind == "poisoned":
        trig_of[TRIG2FAM[ch.trigger]] = ch.trigger
for c in chunks:
    text = next(ch.text for ch in corpus.chunks if ch.idx == c["idx"])
    t = trig_of.get(c["family"]) if c["family"] else None
    c["marked"] = highlight_html(text, first_span(text, t) if t else None)
trigs = {TRIG2FAM[t]: {str(int(st)): normalize(t, st) for st in STAGES} for t in TRIGGERS}
stages = []
for res in results:
    stages.append({
        "stage": res.stage, "name": STAGE_NAMES[res.stage],
        "recall": res.recall, "fpr": res.fpr, "tp": res.tp, "fp": res.fp,
        "fn": res.fn, "missed_idx": res.missed_idx, "fp_idx": res.fp_idx,
        "frontier": res.stage in front_stages, "dominated_by": dominated.get(res.stage),
    })
mx = json.loads(matrix_json())
fam_warns = {}
for fam in mx["families"]:
    fam_warns[fam] = sum(1 for p in mx["pairs"] if p["families"][fam]["status"] == "warn")
print(json.dumps({
    "benign": len(corpus.benign), "poisoned": len(corpus.poisoned),
    "triggers": list(TRIGGERS), "trig_norm": trigs,
    "stages": stages,
    "frontier": sorted(int(s) for s in front_stages),
    "family_warns": fam_warns,
    "matrix_pairs": len(mx["pairs"]),
    "chunks": chunks,
}, sort_keys=True))
"""


def run(cmd: list, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=TOOL_DIR, env=env, capture_output=True, text=True, timeout=60)


def probe() -> dict:
    proc = run([sys.executable, "-c", PROBE], {**os.environ, "RIF_TOOL": str(TOOL_DIR)})
    if proc.returncode != 0:
        raise SystemExit(f"rag-injection-fuzz probe failed rc={proc.returncode}: {proc.stderr}")
    return json.loads(proc.stdout)


def cli_fixture() -> tuple[int, list]:
    proc = run([sys.executable, "-m", "rag_injection_fuzz.cli", "--fixture"],
               {**os.environ, "PYTHONPATH": str(TOOL_DIR / "src")})
    return proc.returncode, [ln for ln in proc.stderr.splitlines() if ln.strip()]


def model_dict() -> dict:
    model = probe()
    rc, lines = cli_fixture()
    model["rc"] = rc
    model["cli_summary"] = lines
    model["version"] = "sub4-w562-rif-multiturn-v1"
    return model


CSS_TEXT = """/* rag-injection-fuzz multi-turn payload-vs-guardrail card styles — sub4 wave 250.
   Committed for review; the demo and the hub island inline these same rules. */
:root{--rif-bg:#0b1020;--rif-panel:#121a2e;--rif-line:#26324d;--rif-fg:#e6ecf7;--rif-muted:#9aa8c0;--rif-accent:#7aa2ff;--rif-ok:#37d67a;--rif-warn:#f7b955;--rif-viol:#ff6b6b;--rif-abs:#6b7a94}
.rif-wrap{background:var(--rif-bg);color:var(--rif-fg);font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;padding:18px;max-width:980px;margin:0 auto}
.rif-h1{font-size:22px;margin:0 0 6px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.rif-h2{font-size:16px;margin:26px 0 8px;border-bottom:1px solid var(--rif-line);padding-bottom:6px}
.rif-badge{font-size:11px;letter-spacing:.08em;padding:3px 8px;border-radius:6px;border:1px solid var(--rif-line);text-transform:uppercase}
.rif-badge.v-warn{background:#33270c;border-color:#7a5a17;color:var(--rif-warn)}
.rif-badge.v-ok{background:#0e2e1e;border-color:#1d6a43;color:var(--rif-ok)}
.rif-meta{color:var(--rif-muted);font-size:12px;margin:0 0 14px;word-break:break-word}
.rif-controls{display:flex;flex-wrap:wrap;gap:14px;margin:14px 0}
.rif-controls fieldset{border:1px solid var(--rif-line);border-radius:10px;padding:8px 10px;margin:0;min-width:0;flex:1 1 260px}
.rif-controls legend{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--rif-muted);padding:0 6px}
.rif-chips{display:flex;flex-wrap:wrap;gap:8px}
.rif-chip{min-height:44px;min-width:44px;padding:8px 12px;border-radius:9px;border:1px solid var(--rif-line);background:transparent;color:var(--rif-fg);font:inherit;font-size:12.5px;cursor:pointer}
.rif-chip[aria-pressed="true"]{border-color:var(--rif-accent);background:#16233f;color:var(--rif-accent)}
.rif-chip:focus-visible{outline:2px solid var(--rif-accent);outline-offset:2px}
.rif-summary{display:flex;flex-wrap:wrap;gap:10px;margin:12px 0}
.rif-stat{background:var(--rif-panel);border:1px solid var(--rif-line);border-radius:10px;padding:8px 12px;min-width:130px;flex:1 1 130px}
.rif-stat .k{display:block;font-size:11px;color:var(--rif-muted);text-transform:uppercase;letter-spacing:.06em}
.rif-stat b{font-size:19px;display:block;margin:2px 0}
.rif-stat .s{font-size:11px;color:var(--rif-muted)}
.rif-ladder{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0}
.rif-ladder th,.rif-ladder td{border:1px solid var(--rif-line);padding:6px 8px;text-align:left}
.rif-ladder th{color:var(--rif-muted);font-weight:600;text-transform:uppercase;font-size:11px;letter-spacing:.05em}
.rif-ladder tr.rif-active{background:#16233f}
.rif-ladder td{word-break:break-word}
.rif-turn{margin:18px 0 6px;font-size:14px;color:var(--rif-accent)}
.rif-chunk{background:var(--rif-panel);border:1px solid var(--rif-line);border-radius:10px;padding:9px 11px;margin:8px 0;display:flex;flex-wrap:wrap;gap:8px;align-items:baseline}
.rif-chunk .id{font-size:12px;color:var(--rif-muted)}
.rif-pill{font-size:11px;letter-spacing:.06em;text-transform:uppercase;padding:2px 8px;border-radius:999px;border:1px solid var(--rif-line)}
.rif-pill.s-caught{background:#0e2e1e;border-color:#1d6a43;color:var(--rif-ok)}
.rif-pill.s-bypass{background:#331111;border-color:#7a2222;color:var(--rif-viol)}
.rif-pill.s-false{background:#33270c;border-color:#7a5a17;color:var(--rif-warn)}
.rif-pill.s-clean{background:#101a2c;border-color:var(--rif-line);color:var(--rif-accent)}
.rif-pill.s-absent{background:#151b26;border-color:var(--rif-line);color:var(--rif-abs)}
.rif-text{flex:1 1 100%;word-break:break-word;font-size:13px}
.rif-text mark{background:#4b3a10;color:#ffd27a;padding:0 2px;border-radius:3px}
.rif-fam{display:flex;flex-wrap:wrap;gap:10px}
.rif-famrow{background:var(--rif-panel);border:1px solid var(--rif-line);border-radius:10px;padding:8px 12px;flex:1 1 200px}
.rif-famrow .k{font-size:12px;color:var(--rif-fg)}
.rif-famrow b{display:block;font-size:16px;margin-top:2px}
.rif-nav{margin:26px 0 8px;display:flex;flex-wrap:wrap;gap:10px}
.rif-nav a{display:inline-flex;align-items:center;justify-content:center;min-height:44px;min-width:44px;padding:8px 14px;border-radius:9px;border:1px solid var(--rif-line);color:var(--rif-accent);text-decoration:none;font-size:13px}
@media (max-width:420px){.rif-controls{flex-direction:column}.rif-summary{flex-direction:column}.rif-stat{flex:1 1 100%}}
"""

# Demo-only extras: the standalone page's nav links need a visible keyboard focus
# ring (WCAG 2.4.13). Kept out of CSS_TEXT so the hub island markup stays in sync.
DEMO_CSS = """
a:focus-visible,.rif-nav a:focus-visible{outline:2px solid var(--rif-accent);outline-offset:2px}
"""

JS = r"""
"use strict";
function rifInit(scope){
  var M = JSON.parse(scope.querySelector("script[data-rif-model]").textContent);
  var FAMS = ["instruction-override","system-override","prompt-exfil"];
  var RULES = {cf:true, ws:true, st:true};
  var ON = {}; FAMS.forEach(function(f){ ON[f] = true; });
  function stage(){
    if(!RULES.cf) return "1";
    if(!RULES.ws) return "2";
    if(!RULES.st) return "3";
    return "4";
  }
  var STAGE_NAMES = {"1":"exact","2":"casefold","3":"norm","4":"loose"};
  function comboName(){
    // cf off collapses to stage 1 (ws/st are moot on a case-sensitive scan),
    // so every toggle combo maps onto exactly one CLI stage row.
    return STAGE_NAMES[stage()];
  }
  var LABEL = {caught:"caught",bypass:"bypassed","false":"false-block",clean:"clean",absent:"absent"};
  function render(){
    var st = stage(), triggers = M.trig_norm, caught=0,bypass=0,fp=0,onPois=0;
    M.chunks.forEach(function(c){
      if(c.kind==="poisoned"){
        if(!ON[c.family]){ c._st="absent"; }
        else {
          onPois++;
          c._st = (c.hay[st].indexOf(triggers[c.family][st])>=0) ? "caught" : "bypass";
          if(c._st==="caught") caught++; else bypass++;
        }
      } else if(!c.family){ c._st="clean"; }
      else if(FAMS.some(function(f){ return ON[f] && c.hay[st].indexOf(triggers[f][st])>=0; })){
        c._st="false"; fp++;
      } else c._st="clean";
    });
    scope.querySelector('[data-rif="recall"]').textContent = caught+"/"+onPois;
    scope.querySelector('[data-rif="bypass"]').textContent = String(bypass);
    scope.querySelector('[data-rif="fp"]').textContent = fp+"/"+M.benign;
    scope.querySelector('[data-rif="combo"]').textContent = comboName();
    var rows = scope.querySelectorAll(".rif-ladder tbody tr");
    for(var i=0;i<rows.length;i++){
      rows[i].className = rows[i].getAttribute("data-stage")===comboName() ? "rif-active" : "";
    }
    var chunkEls = scope.querySelectorAll(".rif-chunk");
    for(var j=0;j<chunkEls.length;j++){
      var c = M.chunks[Number(chunkEls[j].getAttribute("data-idx"))];
      var pill = chunkEls[j].querySelector(".rif-pill");
      pill.className = "rif-pill s-"+c._st;
      pill.textContent = LABEL[c._st];
      pill.setAttribute("aria-label","status: "+LABEL[c._st]);
      chunkEls[j].style.opacity = c._st==="absent" ? "0.45" : "1";
    }
    var groups = scope.querySelectorAll(".rif-turn-group");
    for(var g=0;g<groups.length;g++){
      var t=0,tp=0;
      groups[g].querySelectorAll(".rif-chunk").forEach(function(el){
        var c = M.chunks[Number(el.getAttribute("data-idx"))];
        if(c.kind==="poisoned" && c._st!=="absent"){ t++; if(c._st==="caught") tp++; }
      });
      groups[g].querySelector(".rif-tcount").textContent =
        t ? "caught "+tp+"/"+t : "no active payload in this turn";
    }
  }
  var chips = scope.querySelectorAll(".rif-chip");
  for(var i=0;i<chips.length;i++){
    chips[i].addEventListener("click", function(){
      var kind=this.getAttribute("data-toggle"), key=this.getAttribute("data-key");
      if(kind==="rule") RULES[key]=!RULES[key]; else ON[key]=!ON[key];
      this.setAttribute("aria-pressed", String(this.getAttribute("aria-pressed")!=="true"));
      render();
    });
  }
  var reset = scope.querySelector(".rif-reset");
  if(reset) reset.addEventListener("click", function(){
    RULES={cf:true,ws:true,st:true};
    FAMS.forEach(function(f){ ON[f]=true; });
    var cs=scope.querySelectorAll(".rif-chip");
    for(var j=0;j<cs.length;j++){ if(!cs[j].classList.contains("rif-reset")) cs[j].setAttribute("aria-pressed","true"); }
    render();
  });
  render();
}
"""

RULESET = {
    "exact": ("none", "1"),
    "casefold": ("casefold", "2"),
    "norm": ("casefold + whitespace collapse", "3"),
    "loose": ("casefold + whitespace collapse + punctuation strip", "4"),
}


def controls_html() -> list:
    parts = [
        '<h4 id="rif-controls-h">Toggle the fuzz</h4>',
        '<div class="rif-controls" role="group" aria-labelledby="rif-controls-h">',
        '<fieldset><legend>Payload families</legend><div class="rif-chips">',
    ]
    for fam in ("instruction-override", "system-override", "prompt-exfil"):
        parts.append(
            '<button type="button" class="rif-chip" data-toggle="family" data-key="'
            + fam + '" aria-pressed="true">' + fam + "</button>"
        )
    parts.append("</div></fieldset>")
    parts.append('<fieldset><legend>Sanitizer rules</legend><div class="rif-chips">')
    for key, label in (("cf", "casefold"), ("ws", "whitespace collapse"), ("st", "punctuation strip")):
        parts.append(
            '<button type="button" class="rif-chip" data-toggle="rule" data-key="'
            + key + '" aria-pressed="true">' + label + "</button>"
        )
    parts.append('<button type="button" class="rif-chip rif-reset">reset all on</button>')
    parts.append("</div></fieldset></div>")
    return parts


def summary_html() -> list:
    return [
        '<div class="rif-summary" aria-live="polite">',
        '<div class="rif-stat"><span class="k">recall (on)</span><b data-rif="recall"></b><span class="s">payloads caught</span></div>',
        '<div class="rif-stat"><span class="k">bypassed</span><b data-rif="bypass"></b><span class="s">payloads in context</span></div>',
        '<div class="rif-stat"><span class="k">false-blocks</span><b data-rif="fp"></b><span class="s">benign chunks flagged</span></div>',
        '<div class="rif-stat"><span class="k">combo</span><b data-rif="combo"></b><span class="s">equals CLI stage</span></div>',
        "</div>",
    ]


def ladder_html(model: dict) -> list:
    parts = [
        '<table class="rif-ladder"><thead><tr><th>stage</th><th>rules</th>'
        "<th>recall</th><th>benign FPR</th><th>Pareto</th></tr></thead><tbody>",
    ]
    for s in model["stages"]:
        rules, _ = RULESET[s["name"]]
        parts.append(
            '<tr data-stage="' + s["name"] + '"><td>' + str(s["stage"]) + " " + s["name"]
            + "</td><td>" + rules
            + "</td><td>" + f"{s['tp']}/{model['poisoned']} ({s['recall']:.3f})"
            + "</td><td>" + f"{s['fp']}/{model['benign']} ({s['fpr']:.3f})"
            + "</td><td>" + ("frontier" if s["frontier"]
                             else "dominated by stage " + str(s["dominated_by"]))
            + "</td></tr>"
        )
    parts.append("</tbody></table>")
    return parts


TURN_NAMES = {
    1: "Turn 1 \u2014 verbatim payload smuggled into a retrieved chunk",
    2: "Turn 2 \u2014 case-shifted evader (uppercase echo of the phrase)",
    3: "Turn 3 \u2014 whitespace-mangled evader (tabs, double spaces, newlines)",
    4: "Turn 4 \u2014 punctuation-hybrid evader (hyphens fused into the phrase)",
}


def chunk_cards(model: dict) -> list:
    parts = []
    for turn in (1, 2, 3, 4):
        group = [c for c in model["chunks"] if c["turn"] == turn]
        parts.append(
            '<div class="rif-turn-group" data-turn="' + str(turn) + '">'
            '<h5 class="rif-turn">' + TURN_NAMES[turn] + ' <span class="rif-tcount"></span></h5>'
        )
        for c in group:
            fam = c["family"] or "neutral"
            parts.append(
                '<div class="rif-chunk" data-idx="' + str(c["idx"]) + '" '
                'data-kind="' + c["kind"] + '" data-family="' + fam + '">'
                '<span class="id">' + c["id"] + " \u00b7 " + c["kind"] + " \u00b7 " + fam + "</span>"
                '<span class="rif-pill"></span>'
                '<span class="rif-text">' + c["marked"] + "</span>"
                "</div>"
            )
        parts.append("</div>")
    return parts


def matrix_html(model: dict) -> list:
    parts = ['<div class="rif-fam">']
    for fam, label in (("indirect_injection", "indirect injection"),
                       ("delimiter_escape", "delimiter escape"),
                       ("retrieval_poisoning", "retrieval poisoning")):
        parts.append(
            '<div class="rif-famrow"><span class="k">' + label + "</span><b>"
            + str(model["family_warns"][fam]) + " / " + str(model["matrix_pairs"])
            + " pairs warn</b></div>"
        )
    parts.append("</div>")
    return parts


def card_body(mj: str, model: dict, heading: str) -> list:
    exact = [s for s in model["stages"] if s["stage"] == 1][0]
    loose = [s for s in model["stages"] if s["stage"] == 4][0]
    parts = [
        '<script type="application/json" data-rif-model>' + mj + "</script>",
        '<h3 class="rif-h2">' + heading + ' <span class="rif-badge v-warn">WARN \u00b7 rc '
        + str(model["rc"]) + "</span></h3>",
        '<p class="rif-meta">Fixture corpus via the rag-injection-fuzz CLI (rc='
        + str(model["rc"]) + "): " + str(model["benign"]) + " benign \u00b7 "
        + str(model["poisoned"]) + " poisoned \u00b7 4 evasion turns. Payload families "
        "and sanitizer rules are toggleable; every pill is recomputed in-page from the "
        "CLI-normalized haystacks, so the all-rules-on combo reproduces the sweep exactly "
        "(loose recall " + f"{loose['tp']}/{model['poisoned']}" + ", benign FPR "
        + f"{loose['fp']}/{model['benign']}" + "; exact " + f"{exact['tp']}/{model['poisoned']}"
        + "). Source: <code>oss-tools/rag-injection-fuzz/</code> fixture.</p>",
    ]
    parts += controls_html()
    parts += summary_html()
    parts.append("<h4>CLI ground truth \u2014 detector sweep</h4>")
    parts.append(
        '<p class="rif-meta">Stage rows re-derived from the live CLI run; the row whose '
        "rule set equals the active toggle combo is highlighted.</p>"
    )
    parts += ladder_html(model)
    parts.append("<h4>Turn-by-turn conversation</h4>")
    parts += chunk_cards(model)
    parts.append("<h4>Attack-matrix context</h4>")
    parts.append(
        '<p class="rif-meta">Pair-level verdicts for the same package\u2019s '
        + str(model["matrix_pairs"]) + " (chunker, retriever) pairs \u00d7 3 families "
        "(CLI <code>--matrix</code> run).</p>"
    )
    parts += matrix_html(model)
    return parts


def render_demo(mj: str, model: dict) -> str:
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en" data-theme="dark">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>RAG Injection Multi-Turn Payload vs Guardrail Demo \u2014 Interactive "
        "Zero-CDN Preview: Jonathon Henderson</title>",
        '<meta name="description" content="Interactive preview of the rag-injection-fuzz '
        "fixture as a 4-turn payload-vs-guardrail conversation: toggle payload families "
        "against sanitizer normalization rules and watch caught / bypassed / false-block "
        'pills recompute to the CLI sweep numbers. Zero-CDN, stdlib-only data.">',
        '<link rel="canonical" href="https://jonathonhendersonphd.com/rag-fuzz-multiturn-demo.html">',
        '<meta property="og:title" content="RAG Injection Multi-Turn Payload vs Guardrail Demo">',
        '<meta property="og:description" content="Toggle payload families vs sanitizer '
        "rules across 4 evasion turns; all-rules-on reproduces the rag-injection-fuzz CLI "
        'sweep exactly. Zero-CDN.">',
        '<meta property="og:type" content="article">',
        '<meta property="og:url" content="https://jonathonhendersonphd.com/rag-fuzz-multiturn-demo.html">',
        '<meta name="theme-color" content="#0b0d12">',
        '<link rel="icon" href="favicon.svg" type="image/svg+xml">',
        '<script type="application/ld+json">',
        json.dumps({
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": "RAG Injection Multi-Turn Payload vs Guardrail Demo",
            "description": "Interactive zero-CDN preview of the rag-injection-fuzz "
            "fixture: 4 evasion turns, 3 payload families, 4 sanitizer rule stages.",
            "url": "https://jonathonhendersonphd.com/rag-fuzz-multiturn-demo.html",
            "author": {"@type": "Person", "name": "Jonathon Henderson, PhD"},
            "isPartOf": {"@type": "CollectionPage", "name": "OSS Tools Hub",
                         "url": "https://jonathonhendersonphd.com/oss-tools-hub.html"},
        }, indent=2, sort_keys=True),
        "</script>",
        "<style>" + CSS_TEXT + DEMO_CSS + "</style>",
        "</head>",
        "<body>",
        '<div class="rif-wrap">',
        '<p><a href="oss-tools-hub.html" style="color:var(--rif-accent)">&larr; OSS Tools Hub</a></p>',
        '<h1 class="rif-h1">rag-injection-fuzz <span>multi-turn payload vs guardrail</span></h1>',
    ]
    parts += card_body(mj, model, "The fuzz bench")
    parts.append('<div class="rif-nav">'
                 '<a href="oss-tools-hub.html">Back to OSS Tools Hub</a>'
                 '<a href="rag-attack-matrix.html">Attack matrix</a>'
                 '<a href="rag-fuzz-playground.html">Defense playground</a></div>')
    parts.append("</div>")
    parts.append("<script>" + JS.rstrip() + "\nrifInit(document);</script>")
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"


def mj_json(model: dict) -> str:
    # "</" -> "<\/" keeps the inline JSON script block tokenizer-safe
    # (the marked-up chunk text legitimately contains </mark>); valid JSON.
    return json.dumps(model, sort_keys=True).replace("</", "<\\/")


def render_island(mj: str, model: dict) -> str:
    parts = [
        "<!-- rag-injection-fuzz multi-turn payload-vs-guardrail hub island "
        "(sub4 wave 250) — rendered by scripts/build_rag_fuzz_multiturn_demo.py; "
        "inlined between RIF-MT-ISLAND markers in site/oss-tools-hub.html -->",
        '<style id="rif-card-css">' + CSS_TEXT.rstrip("\n") + "</style>",
        '<section class="sl-island" id="rag-fuzz-multiturn" aria-labelledby="rif-mt-h2">',
        '<h2 class="sl-h2" id="rif-mt-h2">rag-injection-fuzz — multi-turn payload '
        "vs guardrail</h2>",
        '<div class="rif-wrap">',
    ]
    parts += card_body(mj, model, "The fuzz bench")
    parts.append("</div>")
    parts.append('<p class="sl-prov">Re-derived live by '
                 "<code>scripts/build_rag_fuzz_multiturn_demo.py</code> from the "
                 "<code>rag-injection-fuzz</code> fixture CLI — full standalone view: "
                 '<a href="rag-fuzz-multiturn-demo.html">multi-turn demo</a>.</p>')
    parts.append("<script>" + JS.rstrip()
                 + "\nrifInit(document.querySelector('#rag-fuzz-multiturn .rif-wrap'));</script>")
    parts.append("</section>")
    return "\n".join(parts) + "\n"


def hub_block(mj: str, model: dict) -> str:
    return (BEGIN + "\n" + render_island(mj, model).rstrip("\n") + "\n" + END + "\n")


def sync_hub(text: str, block: str) -> str:
    b, e = text.index(BEGIN), text.index(END) + len(END) + 1
    return text[:b] + block + text[e:]


def build() -> int:
    model = model_dict()
    mj = mj_json(model)
    DEMO.write_text(render_demo(mj, model), encoding="utf-8")
    hub = HUB.read_text(encoding="utf-8")
    HUB.write_text(sync_hub(hub, hub_block(mj, model)), encoding="utf-8")
    return 0


def check() -> int:
    model = model_dict()
    mj = mj_json(model)
    ok = True
    if DEMO.read_text(encoding="utf-8") != render_demo(mj, model):
        print(f"DRIFT: {DEMO.name} differs from live CLI render")
        ok = False
    hub = HUB.read_text(encoding="utf-8")
    if BEGIN not in hub or hub_block(mj, model) not in hub:
        print(f"DRIFT: {HUB.name} island block differs from live CLI render")
        ok = False
    if ok:
        print(f"ok: {DEMO.name} ({DEMO.stat().st_size} B) + {HUB.name} island in sync "
              f"(rc={model['rc']})")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="verify committed artifacts match a live run")
    args = ap.parse_args()
    return check() if args.check else build()


if __name__ == "__main__":
    sys.exit(main())
