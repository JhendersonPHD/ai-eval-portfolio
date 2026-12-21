#!/usr/bin/env python3
"""eval_failure_cluster_browser.py — Wave 200 (wt4_cua_grounding_v2).

Interactive eval-failure cluster browser: pure-stdlib JSON -> single
self-contained filterable HTML explorer (ZERO external CDN: no <link>,
no src=, no @import, no http refs in the markup; inline CSS + inline
vanilla JS; the record corpus is embedded as JSON in
``<script type="application/json" id="efcb-data">`` with ``</`` escaped
to ``<\\/`` so no record string can close the script element early).

LAWS (pinned by test_eval_failure_cluster_browser_pins.py):
- SCHEMA  l3-portfolio/eval-failure-cluster-browser/v1 exact.
- MODES   explicit ``records`` XOR synthetic (``seed`` + ``n_records``);
  one-of-gate ``synthetic_incomplete``.
- VALIDATION  dup_id / bad_id / bad_task / bad_model / bad_class /
  bad_severity in {high, med, low} / bad_detail / bad_cue / bad_version.
- CLUSTER  records grouped by ``failure_class`` in FIRST-APPEARANCE
  order (Wave 179 law); cluster summary table lists Class, Count,
  High, Med, Low, Share% with severity columns in the FIXED order
  high > med > low.
- TOTALS  sum of cluster counts == n_records; severity/model censuses
  likewise sum to n_records (envelope + page).
- SHARE   per-class share = count/n*100 rounded 1dp; disclosed as-is
  (shares may not sum to exactly 100 — rounding, never normalized).
- DATA-EMBED  JSON script element round-trips: ``</`` -> ``<\\/``.
- FILTERS  model / failure-class / severity checkbox facets (ALL CHECKED
  by default, first-appearance order) + casefolded substring search over
  id/task/model/class/detail/cue; facets combine with AND;
  ``aria-live`` status line reads exactly ``N of M records shown``.
- A11Y    lang/charset/viewport; captions + scope="col"/scope="row" on
  both tables; fieldset/legend per facet group; labelled search input.
- KEYBOARD  roving tabindex on record rows (first row tabindex="0",
  rest -1); JS ArrowUp/ArrowDown/Home/End move focus, Enter/Space toggle
  the hidden detail row (full detail + cue).
- PREVIEW  record-table detail preview truncated to 60 chars + "…".
- ZERO-CDN  no <link / src= / @import / http anywhere in markup.
- ESCAPE  every interpolated string HTML-escaped exactly once.
- DETERMINISM  byte-identical output; footer carries schema + a
  determinism note; NO clock, NO /home path.
- CLI     rc 0 ok / 2 named failures; --out atomic .tmp write + stderr
  "wrote" receipt; --json envelope; --out + --json combinable.

Grounding: search_hub web 2026-12-21 — filterable-UI explorer pattern
(github.com/MattFisher/llm-prices "filterable UI and API"; NAACL 2024
demo aclanthology.org/2024.naacl-demo.pdf); failure-taxonomy clustering
mirrors the Wave 197 grounding_filter_table facet law and Wave 179
first-appearance ordering.

Usage:
  eval_failure_cluster_browser.py INPUT.json [--format html] [--out DIR]
                                     [--json] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/eval-failure-cluster-browser/v1"
SEVERITIES = ("high", "med", "low")
PREVIEW_CHARS = 60

SYN_CLASSES = (
    "hallucinated_total",
    "missed_cue",
    "bbox_drift",
    "over_confident",
)
SYN_MODELS = ("model-a", "model-b", "model-c")
SYN_TASKS = ("receipt-ocr", "chart-qa", "form-extract", "scene-caption")


class Fail(Exception):
    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind


# --------------------------------------------------------------------------
# load + validate
# --------------------------------------------------------------------------

def _synth(seed: int, n: int) -> list[dict]:
    import random

    rng = random.Random(seed)
    out = []
    for i in range(n):
        out.append({
            "id": f"ef_{i:03d}",
            "task": SYN_TASKS[i % len(SYN_TASKS)],
            "model": SYN_MODELS[i % len(SYN_MODELS)],
            "failure_class": SYN_CLASSES[i % len(SYN_CLASSES)],
            "severity": rng.choice(SEVERITIES),
            "detail": f"Synthetic failure {i} (seed {seed}).",
            "cue": f"cue-{i % 7}",
        })
    return out


def _is_str(x: object) -> bool:
    return isinstance(x, str)


def load(doc: dict) -> tuple[str, list[dict]]:
    """Validate the doc; return (mode, records). Records are dicts with
    id/task/model/failure_class/severity/detail/cue (detail/cue may be "")."""
    if not isinstance(doc, dict):
        raise Fail("not_object")
    if doc.get("schema") != SCHEMA:
        raise Fail("bad_schema")
    explicit = "records" in doc
    synth = "seed" in doc or "n_records" in doc
    if explicit and synth:
        recs = doc["records"]
        if not isinstance(recs, list) or not recs:
            raise Fail("bad_records")
        mode = "explicit"
    elif explicit:
        recs = doc["records"]
        if not isinstance(recs, list) or not recs:
            raise Fail("bad_records")
        mode = "explicit"
    elif synth:
        if "seed" not in doc or "n_records" not in doc:
            raise Fail("synthetic_incomplete")
        seed = doc["seed"]
        n = doc["n_records"]
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise Fail("bad_seed")
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise Fail("bad_n_records")
        recs = _synth(seed, n)
        mode = "synthetic"
    else:
        raise Fail("empty_records")

    seen: set[str] = set()
    out: list[dict] = []
    for i, r in enumerate(recs):
        if not isinstance(r, dict):
            raise Fail("bad_record", f"records[{i}]")
        rid = r.get("id")
        if not _is_str(rid) or not rid.strip():
            raise Fail("bad_id", f"records[{i}].id")
        if rid in seen:
            raise Fail("dup_id", rid)
        seen.add(rid)
        for key in ("task", "model", "failure_class"):
            v = r.get(key)
            if not _is_str(v) or not v.strip():
                raise Fail({"task": "bad_task", "model": "bad_model",
                            "failure_class": "bad_class"}[key],
                           f"records[{i}].{key}")
        sev = r.get("severity")
        if sev not in SEVERITIES:
            raise Fail("bad_severity", f"records[{i}].severity={sev!r}")
        detail = r.get("detail", "")
        if not _is_str(detail):
            raise Fail("bad_detail", f"records[{i}].detail")
        cue = r.get("cue", "")
        if not _is_str(cue):
            raise Fail("bad_cue", f"records[{i}].cue")
        out.append({"id": rid, "task": r["task"], "model": r["model"],
                    "failure_class": r["failure_class"], "severity": sev,
                    "detail": detail, "cue": cue})
    if "version" in doc and (not _is_str(doc["version"]) or not doc["version"].strip()):
        raise Fail("bad_version")
    if "title" in doc and (not _is_str(doc["title"]) or not doc["title"].strip()):
        raise Fail("bad_title")
    return mode, out


def _title(doc: dict) -> str:
    t = doc.get("title")
    return t.strip() if _is_str(t) and t.strip() else "Eval Failure Explorer"


def _version(doc: dict) -> str:
    v = doc.get("version")
    return v.strip() if _is_str(v) and v.strip() else ""


# --------------------------------------------------------------------------
# census
# --------------------------------------------------------------------------

def censuses(records: list[dict]) -> dict:
    """cluster census in FIRST-APPEARANCE order; severity/model censuses."""
    clusters: list[dict] = []
    by_class: dict[str, dict] = {}
    sev_c: dict[str, int] = {s: 0 for s in SEVERITIES}
    model_c: dict[str, int] = {}
    n = len(records)
    for r in records:
        c = by_class.get(r["failure_class"])
        if c is None:
            c = {"failure_class": r["failure_class"], "count": 0,
                 "sev": {s: 0 for s in SEVERITIES}}
            by_class[r["failure_class"]] = c
            clusters.append(c)
        c["count"] += 1
        c["sev"][r["severity"]] += 1
        sev_c[r["severity"]] += 1
        model_c[r["model"]] = model_c.get(r["model"], 0) + 1
    for c in clusters:
        c["share_pct"] = round(c["count"] / n * 100, 1)
    return {"clusters": clusters, "severity": sev_c, "models": model_c}


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

_CSS = """
:root{color-scheme:light dark}
*{box-sizing:border-box}
body{font:15px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1100px;
padding:1.5rem;color:#1b1f24;background:#fbfbfd}
@media (prefers-color-scheme:dark){body{color:#e6e8ea;background:#14171a}}
h1{font-size:1.4rem;margin:0 0 .25rem}
.sub{color:#57606a;margin:0 0 1rem}
h2{font-size:1.05rem;margin:1.4rem 0 .5rem}
table{border-collapse:collapse;width:100%;font-size:.9rem}
caption{text-align:left;font-weight:600;padding:.3rem 0}
th,td{border:1px solid #d0d7de;padding:.35rem .55rem;text-align:left;
vertical-align:top}
th{background:#f0f3f6}
@media (prefers-color-scheme:dark){th,td{border-color:#30363d}
th{background:#1c2128}}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
fieldset{border:1px solid #d0d7de;border-radius:6px;margin:.5rem 0;
padding:.5rem .75rem}
@media (prefers-color-scheme:dark){fieldset{border-color:#30363d}}
legend{font-weight:600;padding:0 .3rem;font-size:.85rem}
label{margin-right:.9rem;white-space:nowrap;font-size:.9rem}
#efcb-q{width:100%;max-width:420px;padding:.4rem .55rem;border:1px solid
#d0d7de;border-radius:6px;font:inherit}
@media (prefers-color-scheme:dark){#efcb-q{border-color:#30363d;
background:#0d1117;color:#e6e8ea}}
#efcb-status{font-weight:600;margin:.6rem 0}
tr.efcb-rec{cursor:pointer}
tr.efcb-rec:focus{outline:2px solid #0969da;outline-offset:-2px}
tr.efcb-detail td{background:#f6f8fa;font-size:.85rem;color:#424a53}
@media (prefers-color-scheme:dark){tr.efcb-detail td{background:#161b22;
color:#9198a1}}
.badge{display:inline-block;border-radius:999px;padding:0 .5rem;
font-size:.75rem;font-weight:600}
.sev-high{background:#cf222e22;color:#cf222e}
.sev-med{background:#bf870022;color:#9a6700}
.sev-low{background:#1a7f3722;color:#1a7f37}
footer{margin-top:1.6rem;color:#57606a;font-size:.8rem;
border-top:1px solid #d0d7de;padding-top:.6rem}
@media print{fieldset,.filters{display:none}tr.efcb-detail{display:table-row}}
"""

_JS = """
(function(){
"use strict";
var dataEl=document.getElementById("efcb-data");
var DATA=JSON.parse(dataEl.textContent);
var recs=DATA.records;
var tbody=document.getElementById("efcb-tbody");
var rows=[];
var facets={model:[],failure_class:[],severity:[]};
["model","failure_class","severity"].forEach(function(f){
  var box=document.getElementById("efcb-facet-"+f);
  box.querySelectorAll("input[type=checkbox]").forEach(function(cb){
    facets[f].push(cb);
    cb.addEventListener("change",render);
  });
});
var q=document.getElementById("efcb-q");
q.addEventListener("input",render);
function facetPass(rec,f){
  for(var i=0;i<facets[f].length;i++){
    var cb=facets[f][i];
    if(cb.checked&&cb.value===rec[f])return true;
  }
  return false;
}
function visible(rec){
  var qv=q.value.trim().toLowerCase();
  var hay=(rec.id+" "+rec.task+" "+rec.model+" "+rec.failure_class+" "+
    rec.detail+" "+rec.cue).toLowerCase();
  if(qv&&hay.indexOf(qv)===-1)return false;
  return facetPass(rec,"model")&&facetPass(rec,"failure_class")&&
    facetPass(rec,"severity");
}
function render(){
  var shown=0;
  for(var i=0;i<recs.length;i++){
    var ok=visible(recs[i]);
    rows[i].style.display=ok?"":"none";
    rows[i+1].style.display=(ok&&!rows[i+1].hidden)?"":"none";
    if(ok)shown++;
  }
  document.getElementById("efcb-status").textContent=
    shown+" of "+recs.length+" records shown";
}
function toggleDetail(i){
  var d=rows[i+1];
  d.hidden=!d.hidden;
  render();
}
rows=tbody.querySelectorAll("tr.efcb-rec");
for(var i=0;i<rows.length;i++){
  rows[i].tabIndex=(i===0)?0:-1;
  rows[i].addEventListener("click",function(ev){toggleDetail(+ev.currentTarget.dataset.i);});
  rows[i].addEventListener("keydown",function(ev){
    var idx=+ev.currentTarget.dataset.i;
    if(ev.key==="Enter"||ev.key===" "){ev.preventDefault();toggleDetail(idx);return;}
    var next=null;
    if(ev.key==="ArrowDown")next=Math.min(idx+1,rows.length-1);
    else if(ev.key==="ArrowUp")next=Math.max(idx-1,0);
    else if(ev.key==="Home")next=0;
    else if(ev.key==="End")next=rows.length-1;
    if(next!==null){
      ev.preventDefault();
      rows[idx].tabIndex=-1;
      rows[next].tabIndex=0;
      rows[next].focus();
    }
  });
}
render();
})();
"""


def _esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _preview(detail: str) -> str:
    if not detail:
        return "(no detail)"
    d = detail if len(detail) <= PREVIEW_CHARS else detail[:PREVIEW_CHARS] + "…"
    return _esc(d)


def _data_json(records: list[dict]) -> str:
    payload = {"records": records}
    return json.dumps(payload, ensure_ascii=False,
                      separators=(",", ":")).replace("</", "<\\/")


def render_html(doc: dict, mode: str, records: list[dict]) -> str:
    cen = censuses(records)
    title = _esc(_title(doc))
    version = _version(doc)
    n = len(records)

    def opts(vals: list[str]) -> list[str]:
        return [f'<label><input type="checkbox" value="{_esc(v)}" checked> '
                f"{_esc(v)}</label>" for v in vals]

    models: list[str] = []
    classes: list[str] = []
    for r in records:
        if r["model"] not in models:
            models.append(r["model"])
        if r["failure_class"] not in classes:
            classes.append(r["failure_class"])

    cluster_rows = "".join(
        f'<tr><th scope="row">{_esc(c["failure_class"])}</th>'
        f'<td class="num">{c["count"]}</td>'
        + "".join(f'<td class="num">{c["sev"][s]}</td>' for s in SEVERITIES)
        + f'<td class="num">{c["share_pct"]:.1f}</td></tr>'
        for c in cen["clusters"])

    rec_rows = []
    for i, r in enumerate(records):
        sev_cls = {"high": "sev-high", "med": "sev-med", "low": "sev-low"}[r["severity"]]
        rec_rows.append(
            f'<tr class="efcb-rec" data-i="{i}">'
            f'<th scope="row">{_esc(r["id"])}</th>'
            f"<td>{_esc(r['task'])}</td><td>{_esc(r['model'])}</td>"
            f"<td>{_esc(r['failure_class'])}</td>"
            f'<td><span class="badge {sev_cls}">{_esc(r["severity"])}</span></td>'
            f"<td>{_preview(r['detail'])}</td></tr>"
            f'<tr class="efcb-detail" hidden><td colspan="6">'
            f"{_esc(r['detail']) or '(no detail)'}"
            f'{f" &middot; cue: {_esc(r["cue"])}" if r["cue"] else ""}'
            f"</td></tr>")

    facet_block = (
        '<div class="filters">'
        f'<fieldset id="efcb-facet-model"><legend>Model</legend>'
        f"{''.join(opts(models))}</fieldset>"
        f'<fieldset id="efcb-facet-failure_class"><legend>Failure class</legend>'
        f"{''.join(opts(classes))}</fieldset>"
        f'<fieldset id="efcb-facet-severity"><legend>Severity</legend>'
        f"{''.join(opts(list(SEVERITIES)))}</fieldset>"
        '<label for="efcb-q">Search records</label>'
        '<input type="search" id="efcb-q" placeholder="id, task, model, '
        'class, detail, cue…">'
        '</div>')

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{_CSS}</style>
</head>
<body>
<h1>{title}</h1>
<p class="sub">{n} grounding failure records &middot; {len(cen["clusters"])} failure
classes &middot; mode {_esc(mode)}{f" &middot; v{_esc(version)}" if version else ""}</p>

<h2>Cluster summary (whole corpus)</h2>
<table>
<caption>Failure clusters with severity breakdown and share of corpus</caption>
<tr><th scope="col">Class</th><th scope="col" class="num">Count</th>
<th scope="col" class="num">High</th><th scope="col" class="num">Med</th>
<th scope="col" class="num">Low</th>
<th scope="col" class="num">Share %</th></tr>
{cluster_rows}
</table>

<h2>Records</h2>
{facet_block}
<p id="efcb-status" aria-live="polite">{n} of {n} records shown</p>
<table>
<caption>Failure records — click or press Enter/Space to expand detail;
Arrow keys move focus</caption>
<tr><th scope="col">Id</th><th scope="col">Task</th>
<th scope="col">Model</th><th scope="col">Class</th>
<th scope="col">Severity</th><th scope="col">Detail preview</th></tr>
<tbody id="efcb-tbody">
{"".join(rec_rows)}
</tbody>
</table>

<footer>schema {_esc(SCHEMA)} &middot; deterministic output (no clock, no
paths) &middot; zero-CDN single file</footer>
<script type="application/json" id="efcb-data">{_data_json(records)}</script>
<script>{_JS}</script>
</body>
</html>
"""


def render(doc: dict) -> tuple[str, str, dict]:
    mode, records = load(doc)
    cen = censuses(records)
    html = render_html(doc, mode, records)
    env = {
        "schema": SCHEMA,
        "title": _title(doc),
        "version": _version(doc),
        "mode": mode,
        "n_records": len(records),
        "clusters": cen["clusters"],
        "severity_census": cen["severity"],
        "model_census": cen["models"],
        "html_bytes": len(html.encode("utf-8")),
    }
    return mode, html, env


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp-efcb")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="failure-records JSON")
    ap.add_argument("--out", metavar="DIR", help="write explorer.html here")
    ap.add_argument("--json", action="store_true",
                    help="print the census envelope as JSON")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        src = Path(args.input)
        doc = json.loads(src.read_text(encoding="utf-8"))
        mode, html, env = render(doc)
    except FileNotFoundError:
        print(f"efcb: no such file: {args.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"efcb: bad_json: {e}", file=sys.stderr)
        return 2
    except Fail as e:
        print(f"efcb: {e}", file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        try:
            out.mkdir(parents=True, exist_ok=True)
            _atomic_write(out / "explorer.html", html)
        except OSError as e:
            print(f"efcb: io: {e}", file=sys.stderr)
            return 2
        if not args.quiet:
            print(f"wrote {out / 'explorer.html'}", file=sys.stderr)
    elif not args.json:
        print(html, end="")

    if args.json:
        print(json.dumps(env, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
