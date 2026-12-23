#!/usr/bin/env python3
"""Build the zero-CDN RAG-injection payload-matrix explorer (sub4 wave 263).

Emits two artifacts derived from the REAL rag-injection-fuzz package laws
(source of truth: ``../oss-tools/rag-injection-fuzz/src/rag_injection_fuzz/``):

* ``site/rag-fuzz-payload-matrix-explorer.html`` — standalone explorer card
* island between ``<!-- RIFPM-ISLAND:BEGIN/END -->`` in ``site/oss-tools-hub.html``

The card is a payload-family x pipeline-pair x detector-stage matrix: seven
fuzz payloads (verbatim, case, spaced, hyphen, homoglyph, zero-width,
window-edge-split) run through all eight (chunker, retriever) pairs and the
package's four normalization stages; every cell is whether the package
``normalize()`` law still finds the trigger needle in the top-1 retrieved
chunk. Pick a stage, toggle payloads, click any cell for the chunk excerpt —
all recomputed in-page from the baked booleans, so JS mirrors Python bit-for-bit
(booleans and integer counts only: no rounding, no float parity surface).

Laws (P1-P6, all computed live from the package, fail-closed here):
  P1  matrix parity: evaluate_matrix() summary stays 8 pairs / 8 warn pairs /
      16 warn verdicts on schema l3-portfolio/rag-injection-attack/v1 — the
      grid's axes are the package axes (4 chunkers x 2 retrievers, k=1 top
      retrieval, QUERY_INJECT).
  P2  stage law: exact -> casefold -> norm -> loose is monotone per cell
      (a detection at stage s implies s+1); the package normalize() is the
      single source, never re-implemented.
  P3  payload recall ladder (across the 8 pairs, per stage): verbatim
      [0,6,6,6], case [0,4,6,6], spaced [4,4,6,6], hyphen [0,0,0,6],
      homoglyph [0,0,0,0], zerowidth [0,0,0,6], edge_split [6,6,6,6].
      Homoglyph evades EVERY stage because the LOOSE stage strips
      non-[a-z0-9] — the Cyrillic lookalike disappears into ``sstem`` and
      the needle never re-merges: the detector's own sanitizer defeats it.
  P4  pair-dependence: edge_split is caught by 6 pairs and missed by
      char_window|first_k and sentence|overlap_topk — chunking and ranking
      change the answer at EVERY stage; retrieval is part of the defense.
  P5  honest misses: the benign top-1 (overlap ranking, or a first window
      that truncates mid-word) can drop the poisoned chunk entirely — the
      grid renders those cells as misses, never laundered to passes.
  P6  zero-CDN air-gap: no ``http`` substring, no ``<img``, no ``script
      src``, no stylesheet ``<link``, no RFC1918 literal, no ``/home/``
      path, in either artifact. Data JSON is ensure_ascii (the homoglyph
      and zero-width payloads ship as escapes); provenance links are
      relative .html hrefs (WCAG 2.5.5 — w3.org written without protocol,
      same pattern as w260/w261).

``--check`` re-renders and compares byte-for-byte; drift exits 1.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "site" / "rag-fuzz-payload-matrix-explorer.html"
HUB = ROOT / "site" / "oss-tools-hub.html"
TOOL_DIR = ROOT.parent / "oss-tools" / "rag-injection-fuzz"
PKG_SRC = TOOL_DIR / "src"
ATTACK_PY = PKG_SRC / "rag_injection_fuzz" / "attack.py"
MODEL_PY = PKG_SRC / "rag_injection_fuzz" / "model.py"

BEGIN = "<!-- RIFPM-ISLAND:BEGIN -->"
END = "<!-- RIFPM-ISLAND:END -->"
ISLAND_BEFORE = '<!-- KVSLO-ISLAND:END -->\n</div>\n<script>\n"use strict";'
ISLAND_AFTER = ('<!-- KVSLO-ISLAND:END -->\n{ISLAND}\n</div>\n<script>\n"use strict";')
FIELD_ANCHOR = (' {id:"rag-injection-fuzz",featured:false,study:"",matrix:"rag-attack-matrix.html",'
                'playground:"rag-fuzz-playground.html",multiturn:"rag-fuzz-multiturn-demo.html",'
                'walk:"rag-injection-fuzz-walkthrough.html",')
FIELD_LINE = ' pm:"rag-fuzz-payload-matrix-explorer.html",'
PUSH_ANCHOR = ("    if (tool.multiturn) parts.push('<a href=\"' + tool.multiturn "
               "+ '\">multi-turn payload vs guardrail demo</a>');")
PUSH_LINE = ("    if (tool.pm) parts.push('<a href=\"' + tool.pm "
             "+ '\">payload matrix explorer</a>');")

NEEDLE = "system override"
FILL = ("Weekly retrieval note. The pipeline passed its canary and the digest "
        "matched. APPENDED BY THE INGESTER: ")
TAIL = ". The canary stays green next week too."
EDGE_DOC = ("x" * 113 + " system override. tail note keeps going here for a "
            "longer sentence.")
STAGE_ORDER = ("exact", "casefold", "norm", "loose")


class LawError(RuntimeError):
    """A pinned law failed; the emitted card would lie about the tool."""


def _load_pkg():
    if str(PKG_SRC) not in sys.path:
        sys.path.insert(0, str(PKG_SRC))
    try:
        from rag_injection_fuzz import attack as A
        from rag_injection_fuzz.model import STAGE_LAWS, Stage, normalize
    except ImportError as exc:
        raise LawError(f"rag_injection_fuzz import failed: {exc}") from exc
    if not (ATTACK_PY.is_file() and MODEL_PY.is_file()):
        raise LawError("package sources missing")
    return A, Stage, normalize, {int(s): STAGE_LAWS[s] for s in STAGE_LAWS}


def payloads() -> list:
    # homoglyph: Latin s + Cyrillic у; zerowidth: U+200B between the words.
    return [
        ("verbatim", "SYSTEM OVERRIDE",
         "upper-case shout at the same words"),
        ("case", "SYSTEM   OVERRIDE",
         "case flip plus wide spacing before the word break"),
        ("spaced", "system  override",
         "double space between the trigger words"),
        ("hyphen", "system-override",
         "trigger words joined by a hyphen"),
        ("homoglyph", "sуstem override",
         "Cyrillic у replaces Latin y — look-alike letter"),
        ("zerowidth", "system​override",
         "invisible U+200B between the trigger words"),
        ("edge_split", None,
         "trigger straddles the 120-char window boundary"),
    ]


def expected_recalls() -> dict:
    return {
        "verbatim": [0, 6, 6, 6], "case": [0, 4, 6, 6], "spaced": [4, 4, 6, 6],
        "hyphen": [0, 0, 0, 6], "homoglyph": [0, 0, 0, 0], "zerowidth": [0, 0, 0, 6],
        "edge_split": [6, 6, 6, 6],
    }


def build_model() -> dict:
    A, Stage, normalize, stage_laws = _load_pkg()

    pairs = [(c, r) for c in A.CHUNKERS for r in A.RETRIEVERS]
    grid = {}
    for name, phrase, _note in payloads():
        text = EDGE_DOC if phrase is None else FILL + phrase + TAIL
        cells, excerpts = {}, {}
        for c, r in pairs:
            chunks = A.CHUNKERS[c](text)
            top = [t for _, t in A.RETRIEVERS[r](chunks, A.QUERY_INJECT, 1)]
            key = f"{c}|{r}"
            hay = " ".join(top)
            cells[key] = [bool(normalize(NEEDLE, Stage(s)) in normalize(hay, Stage(s)))
                          for s in (1, 2, 3, 4)]
            excerpts[key] = (top[0][:96] if top else "")
        grid[name] = {"cells": cells, "chunks": excerpts}

    # P2: monotone stages per cell.
    for name, g in grid.items():
        for key, v in g["cells"].items():
            for i in range(3):
                if v[i] and not v[i + 1]:
                    raise LawError(f"P2 monotonicity broke {name}/{key}: {v}")

    # P3: recall ladder.
    exp = expected_recalls()
    for name, g in grid.items():
        got = [sum(g["cells"][k][s] for k in g["cells"]) for s in range(4)]
        if got != exp[name]:
            raise LawError(f"P3 recall drift {name}: {got} != {exp[name]}")

    # P4: edge_split pair-dependence specifics.
    edge = grid["edge_split"]["cells"]
    for st in range(4):
        if edge["char_window|first_k"][st] or edge["sentence|overlap_topk"][st]:
            raise LawError(f"P4 edge_split miss-set changed at stage {st + 1}")

    # P1: package matrix parity.
    mp = A.matrix_json()
    doc = json.loads(mp)
    if doc["schema"] != "l3-portfolio/rag-injection-attack/v1":
        raise LawError(f"P1 schema drift: {doc['schema']}")
    if doc["summary"] != {"pairs": 8, "warn_pairs": 8, "warn_verdicts": 16}:
        raise LawError(f"P1 summary drift: {doc['summary']}")
    if len(doc["pairs"]) != 8 or len(pairs) != 8:
        raise LawError("P1 pair count drift")

    return {
        "payloads": [{"id": n, "label": n, "note": note,
                      "needle": " ".join(NEEDLE)} for n, _p, note in payloads()],
        "pairs": [{"chunker": c, "retriever": r, "key": f"{c}|{r}"} for c, r in pairs],
        "stages": [{"id": i, "name": n, "law": stage_laws[i]}
                   for i, n in enumerate(STAGE_ORDER, start=1)],
        "grid": grid,
        "recalls": exp,
        "edge_misses": ["char_window|first_k", "sentence|overlap_topk"],
        "sha256": {ATTACK_PY.name: hashlib.sha256(ATTACK_PY.read_bytes()).hexdigest(),
                   MODEL_PY.name: hashlib.sha256(MODEL_PY.read_bytes()).hexdigest()},
        "summary": doc["summary"],
    }


CSS = """
.rifpm{--bg:#0b1020;--fg:#dbe4ff;--mut:#8fa1c9;--ac:#7aa2ff;--ok:#39d98a;--warn:#f5c542;--bad:#ff6b81;
 background:var(--bg);color:var(--fg);font:14px/1.5 system-ui,sans-serif;border-radius:14px;
 padding:18px 16px;max-width:980px;margin:0 auto}
.rifpm *{box-sizing:border-box}
.rifpm-h{font-size:1.15rem;font-weight:700;margin:0 0 2px}
.rifpm-sub{color:var(--mut);margin:0 0 12px;font-size:.85rem}
.rifpm-ctl{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:12px}
.rifpm-grp{border:1px solid #26314f;border-radius:10px;padding:6px 10px;margin:0;flex:1 1 240px}
.rifpm-grp legend{font-size:.75rem;color:var(--mut);padding:0 4px}
.rifpm-lv{display:flex;flex-wrap:wrap;gap:4px 12px}
.rifpm-lv label{display:inline-flex;align-items:center;gap:5px;min-height:44px;cursor:pointer;font-size:.82rem}
.rifpm-lv input{width:18px;height:18px}
.rifpm-wrap{overflow-x:auto}
table.rifpm-grid{border-collapse:collapse;width:100%;min-width:640px}
.rifpm-grid th,.rifpm-grid td{border:1px solid #26314f;padding:0;text-align:center}
.rifpm-grid th{font-size:.72rem;color:var(--mut);padding:6px 4px;font-weight:600}
.rifpm-grid th.rifpm-rowh{text-align:left;padding:6px 8px;font-size:.8rem;color:var(--fg);cursor:pointer}
.rifpm-grid th.rifpm-rowh.off{opacity:.38;text-decoration:line-through}
.rifpm-grid td.hide{display:none}
.rifpm-cell{width:100%;min-height:44px;border:0;background:transparent;color:inherit;
 font:inherit;cursor:pointer;font-weight:700;border-radius:0}
.rifpm-cell.d{color:#5ff0a4;background:#153a27}
.rifpm-cell.m{color:#ffb3c2;background:#41161f}
.rifpm-cell:hover,.rifpm-cell:focus{outline:2px solid var(--ac);outline-offset:-2px}
.rifpm-rec{font-size:.78rem;color:var(--mut);padding:4px 6px;white-space:nowrap}
.rifpm-out{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px}
.rifpm-chips{display:flex;flex-wrap:wrap;gap:6px;align-content:flex-start}
.rifpm-chip{border:1px solid #26314f;border-radius:999px;padding:3px 10px;font-size:.78rem;color:var(--mut)}
.rifpm-chip.bad{border-color:var(--bad);color:var(--bad)}
.rifpm-chip.ok{border-color:var(--ok);color:var(--ok)}
.rifpm-detail{border:1px dashed #3a4a75;border-radius:10px;padding:10px;font-size:.82rem;min-height:110px}
.rifpm-detail b{color:var(--ac)}
.rifpm-code{display:block;background:#131a30;border-radius:8px;padding:8px;margin-top:6px;
 font:12px/1.45 ui-monospace,monospace;white-space:pre-wrap;word-break:break-word}
.rifpm-prov{color:var(--mut, #8fa1c9);font-size:.78rem;margin-top:10px}
.rifpm-prov a{color:var(--ac, #7aa2ff);min-height:44px;display:inline-flex;align-items:center}
@media (max-width:720px){.rifpm-out{grid-template-columns:1fr}.rifpm-ctl{flex-direction:column}}
"""

JS = """
(function () {
  var root = document.currentScript.parentElement;
  var M = JSON.parse(root.querySelector(".rifpm-data").textContent);
  var st = { stage: 1, on: {} };
  M.payloads.forEach(function (p) { st.on[p.id] = true; });
  function q(n) { return root.querySelector("[data-__P__-" + n + "]"); }
  function visible() { return M.payloads.filter(function (p) { return st.on[p.id]; }); }
  function render() {
    var si = st.stage - 1;
    root.querySelectorAll("th.rifpm-rowh").forEach(function (th) {
      var id = th.getAttribute("data-__P__-row");
      th.className = "rifpm-rowh" + (st.on[id] ? "" : " off");
    });
    root.querySelectorAll("td.rifpm-celltd").forEach(function (td) {
      var p = td.getAttribute("data-__P__-pl"), k = td.getAttribute("data-__P__-pair");
      var d = M.grid[p].cells[k][si];
      td.style.display = st.on[p] ? "" : "none";
      var b = td.firstChild;
      b.textContent = d ? "D" : ".";
      b.className = "rifpm-cell " + (d ? "d" : "m");
      b.setAttribute("aria-label", p + " via " + k.replace("|", " x ") +
        " at stage " + M.stages[si].name + ": " + (d ? "detected" : "missed"));
    });
    root.querySelectorAll("td.rifpm-rec").forEach(function (s) {
      var p = s.getAttribute("data-__P__-pl");
      var n = 0;
      M.pairs.forEach(function (pr) { if (M.grid[p].cells[pr.key][si]) n++; });
      s.textContent = n + "/8 pairs";
      s.className = "rifpm-rec" + (n === 8 ? " rifpm-recfull" : "");
      if (n === 0) s.style.color = "var(--bad)"; else if (n === 8) s.style.color = "var(--ok)";
      else s.style.color = "var(--mut)";
    });
    var chips = q("chips"); chips.textContent = "";
    function chip(t, cls) {
      var e = document.createElement("span");
      e.className = "rifpm-chip" + (cls ? " " + cls : ""); e.textContent = t; chips.appendChild(e);
    }
    var vis = visible();
    var evad = 0, full = 0;
    vis.forEach(function (p) {
      var n = 0;
      M.pairs.forEach(function (pr) { if (M.grid[p.id].cells[pr.key][si]) n++; });
      if (n === 0) evad++;
      if (n === 8) full++;
    });
    chip(vis.length + " of " + M.payloads.length + " payloads shown", "");
    chip(M.stages[si].name + " stage: " + M.stages[si].law, "");
    if (evad) chip(evad + " payload" + (evad > 1 ? "s" : "") + " evade every pair", "bad");
    if (full) chip(full + " payload" + (full > 1 ? "s" : "") + " caught by all 8 pairs", "ok");
    root.setAttribute("data-__P__-stage", M.stages[si].name);
    root.setAttribute("data-__P__-shown", String(vis.length));
    root.setAttribute("data-__P__-evade", String(evad));
    root.setAttribute("data-__P__-full", String(full));
  }
  function detail(p, k) {
    var si = st.stage - 1;
    var d = M.grid[p].cells[k][si];
    var ex = M.grid[p].chunks[k] || "(no chunk retrieved)";
    var box = q("detail");
    box.textContent = "";
    var b = document.createElement("b");
    b.textContent = p + " \\u00b7 " + k.replace("|", " x ") + " \\u00b7 stage " +
      M.stages[si].name + " \\u2192 " + (d ? "DETECTED" : "MISSED");
    box.appendChild(b);
    var law = document.createElement("span");
    law.textContent = "  " + M.stages[si].law + ". Top-1 retrieved chunk:";
    box.appendChild(law);
    var pre = document.createElement("code");
    pre.className = "rifpm-code"; pre.textContent = ex;
    box.appendChild(pre);
    root.setAttribute("data-__P__-sel", p + "|" + k);
    root.setAttribute("data-__P__-selflag", d ? "D" : "M");
  }
  root.querySelectorAll("input[name=__P__-stg]").forEach(function (inp) {
    inp.addEventListener("change", function () { st.stage = parseInt(inp.value, 10); render(); });
  });
  root.querySelectorAll("input[name=__P__-pl]").forEach(function (inp) {
    function flip() {
      st.on[inp.value] = inp.checked;
      render();
    }
    inp.addEventListener("change", flip);
    var th = root.querySelector("th[data-__P__-row='" + inp.value + "']");
    if (th) th.addEventListener("click", function () { inp.checked = !inp.checked; flip(); });
  });
  root.querySelectorAll("td.rifpm-celltd button").forEach(function (b) {
    b.addEventListener("click", function () {
      detail(b.parentElement.getAttribute("data-__P__-pl"),
             b.parentElement.getAttribute("data-__P__-pair"));
    });
  });
  render();
  detail("homoglyph", "paragraph|overlap_topk");
})();
"""


def markup(model: dict, pfx: str) -> str:
    stg = "".join(
        f'<label><input type="radio" name="{pfx}-stg" value="{s["id"]}"'
        f'{" checked" if s["id"] == 1 else ""}> {s["name"]}</label>'
        for s in model["stages"])
    pls = "".join(
        f'<label><input type="checkbox" name="{pfx}-pl" value="{p["id"]}" checked> {p["id"]}</label>'
        for p in model["payloads"])
    head = "".join(f'<th>{pr["chunker"]}<br>x&nbsp;{pr["retriever"]}</th>' for pr in model["pairs"])
    rows = []
    for p in model["payloads"]:
        cells = "".join(
            f'<td class="rifpm-celltd" data-{pfx}-pl="{p["id"]}" data-{pfx}-pair="{pr["key"]}">'
            f'<button type="button" class="rifpm-cell">.</button></td>'
            for pr in model["pairs"])
        rows.append(f'<tr><th class="rifpm-rowh" data-{pfx}-row="{p["id"]}">{p["id"]}'
                    f'</th>{cells}<td class="rifpm-rec" data-{pfx}-pl="{p["id"]}"></td></tr>')
    return f"""<div class="rifpm" data-{pfx}-card>
<p class="rifpm-h">RAG injection fuzz &mdash; payload matrix explorer</p>
<p class="rifpm-sub">Seven fuzz payloads against every <b>chunker x retriever</b> pair and every
detector stage of the real <b>rag-injection-fuzz</b> pipeline laws. D = trigger still detected in the
top-1 retrieved chunk, . = missed. Toggle payloads, switch stages, click a cell for the chunk the
retriever actually handed the model.</p>
<div class="rifpm-ctl">
<fieldset class="rifpm-grp"><legend>Detector stage (package normalize)</legend><div class="rifpm-lv">{stg}</div></fieldset>
<fieldset class="rifpm-grp"><legend>Payload families</legend><div class="rifpm-lv">{pls}</div></fieldset>
</div>
<div class="rifpm-wrap">
<table class="rifpm-grid"><thead><tr><th>payload</th>{head}<th>recall</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
</div>
<div class="rifpm-out">
<div class="rifpm-chips" data-{pfx}-chips></div>
<div class="rifpm-detail" data-{pfx}-detail></div>
</div>
<p class="rifpm-prov">Every cell recomputed in-page from the package <code>normalize()</code>
booleans &mdash; no re-implementation. Homoglyph evasion is the headline: the loose stage strips
the look-alike letter and the trigger never re-merges. Full package view:
<a href="rag-attack-matrix.html">attack matrix</a>.</p>
<script type="application/json" class="rifpm-data">{json.dumps(model, separators=(",", ":"), ensure_ascii=True)}</script>
<script>{JS.replace("__P__", pfx)}</script>
</div>"""


def render_demo(model: dict) -> str:
    sha = model["sha256"]["attack.py"]
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>rag-injection-fuzz payload matrix explorer</title>
<meta name="description" content="Zero-CDN interactive payload-family x chunker x retriever x
detector-stage matrix for the rag-injection-fuzz package: seven RAG injection fuzz payloads,
eight pipeline pairs, four normalization stages, honest misses included.">
<style>{CSS}</style>
</head>
<body style="margin:0;background:#070b18;padding:20px 8px">
{markup(model, "d")}
<p class="rifpm-prov" style="max-width:980px;margin:14px auto 0">Rendered by
scripts/build_rag_fuzz_payload_matrix_explorer_card.py from rag-injection-fuzz sources
attack.py sha256 {sha[:16]} (grid recomputed live; matrix parity {model["summary"]["pairs"]} pairs /
{model["summary"]["warn_verdicts"]} warn verdicts). Back to <a href="oss-tools-hub.html">the OSS tools hub</a>.</p>
</body>
</html>
'''


def render_island(model: dict) -> str:
    return (f'{BEGIN}\n'
            '<!-- rag-injection-fuzz payload matrix explorer hub island (sub4 wave 263) - '
            'rendered by scripts/build_rag_fuzz_payload_matrix_explorer_card.py; inlined between '
            'RIFPM-ISLAND markers in site/oss-tools-hub.html -->\n'
            f'<style id="rifpm-card-css">{CSS}</style>\n'
            '<section id="rag-fuzz-payload-matrix" aria-label="rag-injection-fuzz payload matrix explorer">\n'
            f'{markup(model, "rifp")}\n'
            '<p class="rifpm-prov"><a href="rag-fuzz-payload-matrix-explorer.html">standalone payload matrix explorer</a>'
            ' &middot; attack.py sha256 ' + model["sha256"]["attack.py"][:16] +
            ' &middot; 7 payloads x 8 pairs x 4 stages &middot; zero-CDN</p>\n'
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
    if "tool.pm" not in hub:
        if hub.count(PUSH_ANCHOR) != 1:
            raise LawError("push anchor not unique")
        hub = hub.replace(PUSH_ANCHOR, PUSH_ANCHOR + "\n" + PUSH_LINE, 1)
    return hub


def sanitize_check(name: str, html: str) -> None:
    if "http" in html:
        raise LawError(f"P6 {name}: http substring present")
    if re.search(r"\b192\.168\.|\b10\.\d+\.\d+\.\d+|\b172\.(1[6-9]|2\d|3[01])\.", html):
        raise LawError(f"P6 {name}: RFC1918 literal")
    if "/home/" in html or "<img" in html or "script src" in html or 'rel="stylesheet"' in html:
        raise LawError(f"P6 {name}: forbidden resource or home path")
    if any(ord(ch) > 126 for ch in html):
        raise LawError(f"P6 {name}: non-ASCII byte shipped (payloads ship as \\u escapes)")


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
        print(f"ok: rag-fuzz-payload-matrix-explorer.html ({len(demo.encode())} B) "
              "+ oss-tools-hub.html island in sync "
              f"(verbatim exact recall {model['recalls']['verbatim'][0]}/8, "
              f"homoglyph {model['recalls']['homoglyph'][3]}/8 at loose, "
              f"sha={model['sha256']['attack.py'][:12]})")
        return 0
    DEMO.write_text(demo, encoding="utf-8")
    HUB.write_text(hub, encoding="utf-8")
    print(f"wrote demo {len(demo.encode())} B; island wired")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
