#!/usr/bin/env python3
"""eval_failure_trend_explorer.py — interactive eval-failure TREND explorer CLI (JSON -> HTML).

Compiles synthetic grounding failure records grouped by ``run`` into a
self-contained FILTERABLE HTML explorer: a per-run failure-class trend matrix
(rows = failure classes, columns = runs), a first-vs-last delta verdict law,
and a record table with run/class/search facets (zero external CDN, inline
CSS + inline vanilla JS, dark theme + prefers-color-scheme:light inversion).

Input (stdout or --in FILE), schema l3-portfolio/eval-failure-trend-explorer/v1::

  {"schema": "l3-portfolio/eval-failure-trend-explorer/v1",
   "title": "grounding failure trend",            # optional
   "records": [{"id": "t_001", "task": "task_03", "model": "toad-a",
                "failure_class": "hallucinated_total", "severity": "high",
                "detail": "...", "cue": "...", "run": "r0"}, ...],
   # OR synthetic:
   "seed": 11, "n_records": 24, "n_runs": 4}

MODES (exclusive)::

  explicit records  — every record needs id/task/model/failure_class/severity/
                      detail; cue defaults "" (EMPTY-allowed, disclosed); run
                      defaults "r0".
  synthetic         — {"seed": int, "n_records": >=1, "n_runs": >=1};
                      deterministic et_%03d ids; runs are r0..r{n_runs-1}
                      assigned round-robin by record index; one-of-gate
                      kind ``synthetic_incomplete`` when any is missing.

AXES (w179 first-appearance law)::

  runs    — first appearance of each ``run`` value, in record order.
  classes — first appearance of each ``failure_class`` value, in record order.

VALIDATION (kind on stderr, rc 2)::

  not_object · bad_schema · empty_records · dup_id · bad_id · bad_task ·
  bad_model · bad_class · bad_severity · bad_detail · bad_cue · bad_run ·
  bad_seed · bad_n_records · bad_n_runs · mode_exclusive ·
  synthetic_incomplete · bad_title · io · bad_json

Laws (pinned)::

  TREND    — matrix counts[cls][run]; per-class delta =
             count[last run] - count[first run] (EXACT ints). Verdict:
             delta < 0 -> IMPROVED (fewer failures), delta > 0 -> REGRESSED,
             delta == 0 -> FLAT (exact boundary; a single run makes EVERY
             class FLAT). Verdict is TEXT in the cell, never color-only.
  CENSUS   — per-run record counts; sum over runs == n_records; matrix row
             sums == class totals; class totals sum == n_records.
  FILTER   — <select id="efx-run"> (options: all + every run, default "all")
             AND class checkboxes (.efx-fac, ALL checked by default,
             first-appearance order) AND case-insensitive substring search
             (#efx-q over id/task/model/failure_class/severity/detail/cue).
             Zero checked boxes = NO class filter (all classes pass).
             Status <p id="efx-status" role="status" aria-live="polite">
             renders EXACTLY "<N> of <M> records shown"; JS apply() rewrites
             it on every facet change. The trend matrix + census are STATIC
             (never filtered) — disclosed.
  DATA     — records embedded as <script type="application/json"
             id="efx-data"> with every "</" escaped to "<\\/" so "</script>"
             inside a detail cannot close the element early; JS
             JSON.parse(textContent) round-trips to the exact record list.
  A11Y     — <html lang> / <meta charset> / viewport; both tables have
             <caption>; matrix scope="col" x (n_runs + 3) and scope="row"
             per class; record table scope="col" x8 and scope="row" per
             record id; fieldset+legend groups the class checkboxes.
  DARK     — <style> color-scheme: dark, bg #0d1117, plus a
             prefers-color-scheme: light inversion block.
  ZERO-CDN — no <link>, no src=, no @import, no "http" anywhere.
  OUTPUT   — --out DIR writes explorer.html atomically (.tmp-efx then rename)
             and prints a "wrote" receipt; --json prints the envelope-only
             JSON (html_bytes == len of the stdout bytes); combinable with
             --out; --quiet suppresses the stdout HTML.
  rc       — 0 ok; 2 = named validation kind.
  DETERMINISM — no clock, no /home; identical input -> identical HTML.

Grounding: search_hub --mode web 2026-12-21 (htmlpath.com/04-tables/
chapter-19/filterable-tables.html — filterable tables are the static-HTML
interaction law; changelog.shopify.com filterable logs & health metrics —
zero-dependency filterable surfaces for ops data). Sister tool of w200
eval_failure_cluster_browser.py (single-run census); THIS tool adds the
run-over-run trend axis + delta verdict law.

Usage::

  python3 tools/eval_failure_trend_explorer.py --in records.json --out runs/
  cat records.json | python3 tools/eval_failure_trend_explorer.py --json
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/eval-failure-trend-explorer/v1"

SEVERITIES = ("high", "med", "low")
SYN_CLASSES = ("hallucinated_total", "missed_cue", "bbox_drift",
               "over_confident")
SYN_MODELS = ("toad-a", "toad-b", "toad-c")
DEFAULT_TITLE = "eval failure trend explorer"

VERDICT_LAW = ("delta = count(last run) - count(first run); "
               "<0 IMPROVED (fewer failures), >0 REGRESSED, ==0 FLAT")

_CSS = """
:root { color-scheme: dark; }
body { background:#0d1117; color:#e6edf3; font:14px/1.5 system-ui,sans-serif;
       margin:0; padding:1.5rem; }
h1 { font-size:1.3rem; margin:0 0 .25rem; }
h2 { font-size:1.05rem; margin:1.4rem 0 .4rem; color:#79c0ff; }
.sub { color:#8b949e; margin:0 0 .8rem; }
.legend { border:1px solid #30363d; border-radius:8px; padding:.5rem .75rem;
          color:#8b949e; font-size:.85rem; margin:0 0 1rem; }
table { border-collapse:collapse; margin:.4rem 0 1rem; }
caption { caption-side:top; text-align:left; color:#8b949e; font-size:.8rem;
          padding-bottom:.3rem; }
th,td { border:1px solid #30363d; padding:.28rem .55rem; text-align:left;
        font-size:.85rem; }
th { background:#161b22; }
td.num { text-align:right; font-variant-numeric:tabular-nums; }
.efx-high { color:#f78166; } .efx-med { color:#d29922; } .efx-low { color:#3fb950; }
.efx-imp { color:#3fb950; font-weight:600; }
.efx-reg { color:#f78166; font-weight:600; }
.efx-flat { color:#8b949e; }
.controls { border:1px solid #30363d; border-radius:8px; padding:.6rem .75rem;
            margin:0 0 .8rem; display:flex; gap:1.2rem; flex-wrap:wrap;
            align-items:center; }
.controls label { font-size:.8rem; color:#8b949e; margin-right:.35rem; }
.controls select,.controls input { background:#161b22; color:#e6edf3;
  border:1px solid #30363d; border-radius:6px; padding:.25rem .4rem;
  font:inherit; }
.controls fieldset { border:1px solid #30363d; border-radius:6px;
  display:flex; gap:.6rem; padding:.3rem .6rem; }
.controls legend { font-size:.8rem; color:#8b949e; padding:0 .3rem; }
.controls .fac { font-size:.85rem; }
.controls .fac input { vertical-align:middle; margin-right:.25rem; }
tr[hidden] { display:none; }
footer { color:#8b949e; font-size:.75rem; margin-top:1.2rem;
  border-top:1px solid #30363d; padding-top:.5rem; }
@media (prefers-color-scheme: light) {
  body { background:#ffffff; color:#1f2328; }
  th { background:#f6f8fa; }
  th,td,.controls select,.controls input { border-color:#d0d7de; }
  .legend,.controls,.controls label,.controls legend,footer { border-color:#d0d7de;
    color:#59636e; }
  h2 { color:#0969da; }
  .efx-imp,.efx-low { color:#1a7f37; } .efx-reg,.efx-high { color:#cf222e; }
  .efx-med { color:#9a6700; } .efx-flat { color:#59636e; }
}
"""

_JS = """
(function () {
  var data = JSON.parse(document.getElementById('efx-data').textContent);
  var runSel = document.getElementById('efx-run');
  var q = document.getElementById('efx-q');
  var boxes = Array.prototype.slice.call(document.querySelectorAll('.efx-fac'));
  function apply() {
    var run = runSel.value;
    var ql = q.value.toLowerCase();
    var cls = {}; var any = false;
    boxes.forEach(function (b) { if (b.checked) { cls[b.value] = 1; any = true; } });
    var n = 0, m = data.length;
    data.forEach(function (r, i) {
      var hay = (r.id + ' ' + r.task + ' ' + r.model + ' ' + r.failure_class +
                 ' ' + r.severity + ' ' + r.detail + ' ' + r.cue).toLowerCase();
      var ok = (run === 'all' || r.run === run) &&
               (!any || cls[r.failure_class] === 1) &&
               (!ql || hay.indexOf(ql) !== -1);
      document.getElementById('efx-r-' + i).hidden = !ok;
      if (ok) { n++; }
    });
    document.getElementById('efx-status').textContent =
      n + ' of ' + m + ' records shown';
  }
  runSel.addEventListener('change', apply);
  q.addEventListener('input', apply);
  boxes.forEach(function (b) { b.addEventListener('change', apply); });
  apply();
})();
"""


def _esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _die(kind: str, msg: str):
    print(f"eval_failure_trend_explorer[{kind}]: {msg}", file=sys.stderr)
    raise SystemExit(2)


def _synth(seed: int, n: int, n_runs: int) -> list[dict]:
    rng = random.Random(seed)
    recs = []
    for i in range(n):
        recs.append({
            "id": f"et_{i:03d}",
            "task": f"task_{rng.randint(0, 5):02d}",
            "model": SYN_MODELS[i % len(SYN_MODELS)],
            "failure_class": SYN_CLASSES[rng.randrange(len(SYN_CLASSES))],
            "severity": SEVERITIES[rng.randrange(len(SEVERITIES))],
            "detail": f"synthetic grounding failure {i}",
            "cue": "" if rng.random() < 0.2 else f"cue-{i:03d}",
            "run": f"r{i % n_runs}",
        })
    return recs


def _validate(records):
    if not isinstance(records, list):
        _die("bad_records", "records must be a list")
    if not records:
        _die("empty_records", "records list is empty")
    seen = set()
    norm = []
    for i, r in enumerate(records):
        if not isinstance(r, dict):
            _die("bad_record", f"record {i} is not an object")
        rid = r.get("id")
        if not isinstance(rid, str) or not rid:
            _die("bad_id", f"record {i} id must be a non-empty string")
        if rid in seen:
            _die("dup_id", f"duplicate id {rid!r}")
        seen.add(rid)
        for key, kind in (("task", "bad_task"), ("model", "bad_model"),
                          ("failure_class", "bad_class"),
                          ("detail", "bad_detail")):
            v = r.get(key)
            if not isinstance(v, str) or not v:
                _die(kind, f"record {rid} {key} must be a non-empty string")
        sev = r.get("severity")
        if sev not in SEVERITIES:
            _die("bad_severity",
                 f"record {rid} severity must be one of {SEVERITIES}")
        cue = r.get("cue", "")
        if not isinstance(cue, str):
            _die("bad_cue", f"record {rid} cue must be a string (may be empty)")
        run = r.get("run", "r0")
        if not isinstance(run, str) or not run:
            _die("bad_run", f"record {rid} run must be a non-empty string")
        norm.append({"id": rid, "task": r["task"], "model": r["model"],
                     "failure_class": r["failure_class"], "severity": sev,
                     "detail": r["detail"], "cue": cue, "run": run})
    return norm


def _first_appearance(values) -> list:
    out = []
    seen = set()
    for v in values:
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


def _compile(doc: dict) -> dict:
    if not isinstance(doc, dict):
        _die("not_object", "top level must be a JSON object")
    schema = doc.get("schema")
    if schema != SCHEMA:
        _die("bad_schema", f"schema must be {SCHEMA!r}, got {schema!r}")
    title = doc.get("title", DEFAULT_TITLE)
    if not isinstance(title, str) or not title:
        _die("bad_title", "title must be a non-empty string")

    has_recs = "records" in doc
    has_syn = any(k in doc for k in ("seed", "n_records", "n_runs"))
    if has_recs == has_syn:
        _die("mode_exclusive",
             "provide exactly one of records / seed+n_records+n_runs")
    if has_syn:
        seed = doc.get("seed")
        n = doc.get("n_records")
        n_runs = doc.get("n_runs")
        if seed is None or n is None or n_runs is None:
            _die("synthetic_incomplete",
                 "synthetic mode needs seed + n_records + n_runs")
        if not isinstance(seed, int) or isinstance(seed, bool):
            _die("bad_seed", "seed must be an int")
        if not _is_int(n) or n < 1:
            _die("bad_n_records", "n_records must be an int >= 1")
        if not _is_int(n_runs) or n_runs < 1:
            _die("bad_n_runs", "n_runs must be an int >= 1")
        records = _validate(_synth(seed, n, n_runs))
        mode = "synthetic"
    else:
        records = _validate(doc["records"])
        mode = "explicit"

    runs = _first_appearance(r["run"] for r in records)
    classes = _first_appearance(r["failure_class"] for r in records)

    matrix = {c: {r: 0 for r in runs} for c in classes}
    for rec in records:
        matrix[rec["failure_class"]][rec["run"]] += 1
    deltas = {}
    for c in classes:
        first, last = matrix[c][runs[0]], matrix[c][runs[-1]]
        d = last - first
        verdict = "IMPROVED" if d < 0 else ("REGRESSED" if d > 0 else "FLAT")
        deltas[c] = {"first": first, "last": last, "delta": d,
                     "verdict": verdict}

    run_totals = {r: 0 for r in runs}
    for rec in records:
        run_totals[rec["run"]] += 1

    return {"schema": SCHEMA, "title": title, "mode": mode,
            "n_records": len(records), "n_runs": len(runs),
            "n_classes": len(classes), "runs": runs, "classes": classes,
            "matrix": matrix, "deltas": deltas, "run_totals": run_totals,
            "records": records}


def _render_html(env: dict) -> str:
    records = env["records"]
    runs = env["runs"]
    classes = env["classes"]
    matrix = env["matrix"]
    deltas = env["deltas"]
    run_totals = env["run_totals"]
    title = _esc(env["title"])

    head = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, "
        "initial-scale=1\">\n"
        f"<title>{title}</title>\n<style>{_CSS}</style>\n</head>\n<body>\n"
    )
    sub = (f"{env['n_records']} records &middot; {env['n_runs']} runs &middot; "
           f"{env['n_classes']} failure classes &middot; {env['mode']} mode")

    # ---- trend matrix ----------------------------------------------------
    rows = []
    for c in classes:
        d = deltas[c]
        vcls = {"IMPROVED": "efx-imp", "REGRESSED": "efx-reg",
                "FLAT": "efx-flat"}[d["verdict"]]
        cells = "".join(
            f'<td class="num">{matrix[c][r]}</td>' for r in runs)
        rows.append(
            f'<tr><th scope="row">{_esc(c)}</th>{cells}'
            f'<td class="num">{d["delta"]:+d}</td>'
            f'<td><span class="{vcls}">{d["verdict"]}</span></td></tr>')
    run_heads = "".join(f'<th scope="col">{_esc(r)}</th>' for r in runs)
    matrix_html = (
        "<h2>Failure-class trend matrix</h2>\n"
        '<table><caption>Trend matrix: counts of each failure class per run '
        f'with first-to-last delta ({_esc(VERDICT_LAW)}).</caption>\n'
        "<thead><tr><th scope=\"col\">Failure class</th>"
        f"{run_heads}<th scope=\"col\">Delta</th>"
        '<th scope="col">Verdict</th></tr></thead>\n'
        f"<tbody>{''.join(rows)}</tbody></table>\n")
    census_html = (
        "<h2>Run census</h2>\n"
        '<table><caption>Record counts per run (static; never filtered). '
        "Sum equals the record total.</caption>\n"
        "<thead><tr><th scope=\"col\">Run</th>"
        '<th scope="col">Records</th></tr></thead>\n<tbody>'
        + "".join(f'<tr><th scope="row">{_esc(r)}</th>'
                  f'<td class="num">{run_totals[r]}</td></tr>'
                  for r in runs)
        + "</tbody></table>\n")

    # ---- filter controls --------------------------------------------------
    opts = '<option value="all" selected>all runs</option>' + "".join(
        f'<option value="{_esc(r)}">{_esc(r)}</option>' for r in runs)
    facs = "".join(
        f'<label class="fac"><input type="checkbox" class="efx-fac" '
        f'value="{_esc(c)}" checked> {_esc(c)}</label>' for c in classes)
    controls_html = (
        '<div class="controls">\n'
        f'<label for="efx-run">Run</label><select id="efx-run">{opts}</select>\n'
        f'<fieldset><legend>Failure classes</legend>{facs}</fieldset>\n'
        '<label for="efx-q">Search</label>'
        '<input id="efx-q" type="search" placeholder="id, task, model, '
        'class, detail, cue">\n'
        f'<p id="efx-status" role="status" aria-live="polite">'
        f'{len(records)} of {len(records)} records shown</p>\n'
        "</div>\n")

    # ---- record table ------------------------------------------------------
    trows = []
    for i, rec in enumerate(records):
        trows.append(
            f'<tr id="efx-r-{i}"><th scope="row">{_esc(rec["id"])}</th>'
            f'<td>{_esc(rec["task"])}</td><td>{_esc(rec["model"])}</td>'
            f'<td>{_esc(rec["failure_class"])}</td>'
            f'<td><span class="efx-{rec["severity"]}">'
            f'{_esc(rec["severity"])}</span></td>'
            f'<td>{_esc(rec["detail"])}</td>'
            f'<td>{_esc(rec["cue"]) or "&mdash;"}</td>'
            f'<td>{_esc(rec["run"])}</td></tr>')
    table_html = (
        '<table><caption>Failure records — every record stays in the DOM; '
        "facets hide rows.</caption>\n"
        "<thead><tr><th scope=\"col\">Id</th><th scope=\"col\">Task</th>"
        '<th scope="col">Model</th><th scope="col">Failure class</th>'
        '<th scope="col">Severity</th><th scope="col">Detail</th>'
        '<th scope="col">Cue</th><th scope="col">Run</th></tr></thead>\n'
        f"<tbody>{''.join(trows)}</tbody></table>\n")

    data = json.dumps(records, ensure_ascii=False).replace("</", "<\\/")
    tail = (
        f'<script type="application/json" id="efx-data">{data}</script>\n'
        f"<script>{_JS}</script>\n"
        f"<footer>schema {SCHEMA} &middot; {env['mode']} mode &middot; "
        f"{env['n_records']} records &middot; zero-CDN &middot; "
        "trend law: " + _esc(VERDICT_LAW) + "</footer>\n"
        "</body>\n</html>\n")
    return head + (
        f"<h1>{title}</h1>\n"
        f'<p class="sub">{sub}</p>\n'
        f'<p class="legend">Trend law: {_esc(VERDICT_LAW)}</p>\n'
        + matrix_html + census_html + controls_html
        + '<h2>Records</h2>\n' + table_html + tail)


def _envelope(env: dict, html: str) -> dict:
    out = {k: v for k, v in env.items() if k != "records"}
    out["html_bytes"] = len(html.encode("utf-8"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Interactive eval-failure trend explorer (JSON -> HTML).")
    ap.add_argument("--in", dest="infile", default=None,
                    help="input JSON file (default: stdin)")
    ap.add_argument("--out", default=None,
                    help="directory for explorer.html (atomic .tmp-efx)")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of the HTML")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the stdout HTML")
    args = ap.parse_args(argv)

    if args.infile:
        try:
            raw = Path(args.infile).read_text(encoding="utf-8")
        except OSError as exc:
            _die("io", f"cannot read {args.infile}: {exc}")
    else:
        raw = sys.stdin.read()
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        _die("bad_json", f"invalid JSON: {exc}")

    env = _compile(doc)
    html = _render_html(env)

    if args.out:
        outdir = Path(args.out)
        try:
            outdir.mkdir(parents=True, exist_ok=True)
            tmp = outdir / ".tmp-efx"
            tmp.write_text(html, encoding="utf-8")
            tmp.rename(outdir / "explorer.html")
        except OSError as exc:
            _die("io", f"cannot write {args.out}: {exc}")
        print(f"wrote {outdir / 'explorer.html'} "
              f"({len(html.encode('utf-8'))} bytes)")
    if args.json:
        print(json.dumps(_envelope(env, html), ensure_ascii=False))
    elif not args.quiet:
        sys.stdout.write(html)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())