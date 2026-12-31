#!/usr/bin/env python3
"""DOM action-sequence diff viewer (JSON -> single-file HTML).

Wave 210 (l3-portfolio/ai-eval-portfolio): baseline vs candidate
synthetic browser-agent action traces in, ONE accessible single-file
side-by-side HTML diff report out (zero external CDN).

LAWS (pinned by test_dom_action_diff_viewer_pins.py):
- SCHEMA: l3-portfolio/dom-action-diff/v1; doc = {title, baseline,
  candidate}; each trace = {trace_id, actions}; each action =
  {step_id, kind, target, url, text?}; kind in navigate|click|type|
  scroll|wait; order = INPUT order per trace (no clock, deterministic).
- VALIDATION: errors bad_schema (doc/trace/action shape, empty or
  non-str trace_id, empty step_id, dup step_id WITHIN a trace),
  no_actions (empty actions list on either trace), bad_kind, bad_target
  (non-str), bad_url (non-str), bad_text (non-str) -> rc 3.
- ALIGNMENT LAW: POSITIONAL. n_pairs = min(len(baseline), len(candidate));
  pair i aligns baseline[i] with candidate[i] (1-based row numbers);
  leftover baseline actions -> BASELINE_ONLY rows (baseline order);
  leftover candidate actions -> CANDIDATE_ONLY rows (candidate order).
  Row order: all pairs first, then BASELINE_ONLY, then CANDIDATE_ONLY.
- VERDICT LAW: pair verdict SAME iff (kind,target,url,text) tuples are
  equal on both sides, else CHANGED. step_id is trace-local and is
  NEVER compared. Field-diff order is FIXED (kind,target,url,text)
  regardless of dict key order.
- FIELD TEXT LAW: every action cell renders kind (text badge),
  target, url and text as TEXT; empty strings render "(empty)".
- DIFF DETAIL LAW: CHANGED rows carry a detail div listing ONLY the
  differing fields as "field: base -> cand" joined by " \u00b7 ", in
  fixed field order; empty renders "(empty)".
- SUMMARY LAW: "<title>" \u2014 baseline B steps vs candidate C steps:
  S same, D changed, X baseline-only, Y candidate-only. Match rate
  M%.  M = round(S*100/n_pairs, 1); n_pairs >= 1 always (no_actions).
- MIRROR-TABLE LAW: a tally table lists ALL FOUR verdicts (zeros
  included) with counts \u2014 the text mirror of the badges.
- A11Y LAW: diff table has aria-label + aria-describedby pointing at a
  hidden description <p id="dad-d-0">; table id "dad-t-0"; verdict
  badges are TEXT (color never the sole carrier); rows id dad-r-N.
- ESC LAW: title/trace_id/step_id/kind/target/url/text all escaped.
- PRINT LAW: @media print flips body/cards to background:#fff.
- ZERO-CDN/OFFLINE LAW: no <link>, no src=, no @import, no <img>, no
  url(, no xmlns \u2014 every visual is inline HTML/CSS (the word http may
  appear only as escaped cell text).
- ENVELOPE: schema, title, baseline_trace_id, candidate_trace_id,
  n_baseline, n_candidate, n_pairs, n_same, n_changed, n_base_only,
  n_cand_only, match_rate_pct, rows [{row, verdict, diffs}],
  html_bytes, html_sha256. Invariants: n_pairs+n_base_only ==
  n_baseline; n_pairs+n_cand_only == n_candidate;
  n_same+n_changed == n_pairs; n_same+n_changed+n_base_only+n_cand_only
  == number of rows.
- CLI: prefix "dad:"; --in DOC.json --out DIFF.html [--json] [--quiet];
  rc 0 ok, 2 bad args/IO/json, 3 bad doc; stderr receipt line.

stdlib only. Deterministic: same bytes every run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/dom-action-diff/v1"
KINDS = ("navigate", "click", "type", "scroll", "wait")
FIELDS = ("kind", "target", "url", "text")
VERDICTS = ("SAME", "CHANGED", "BASELINE_ONLY", "CANDIDATE_ONLY")
VERDICT_COLOR = {
    "SAME": "#3fb950",
    "CHANGED": "#d29922",
    "BASELINE_ONLY": "#58a6ff",
    "CANDIDATE_ONLY": "#d2a8ff",
}

USAGE = (
    "usage: dom_action_diff_viewer.py --in DOC.json --out DIFF.html "
    "[--json] [--quiet]\n"
    "schema: " + SCHEMA
)


class DocError(Exception):
    """Raised for any law violation (rc 3)."""


def esc(s):
    """HTML-escape user strings (ESC law)."""
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def parse_trace(name, t):
    """Validate one trace; return actions list. Raises DocError."""
    if not isinstance(t, dict):
        raise DocError("bad_schema")
    tid = t.get("trace_id")
    acts = t.get("actions")
    if not isinstance(tid, str) or not tid:
        raise DocError("bad_schema")
    if not isinstance(acts, list):
        raise DocError("bad_schema")
    if not acts:
        raise DocError("no_actions")
    seen = set()
    for a in acts:
        if not isinstance(a, dict):
            raise DocError("bad_schema")
        sid = a.get("step_id")
        if not isinstance(sid, str) or not sid:
            raise DocError("bad_schema")
        if sid in seen:
            raise DocError("dup_action_id")
        seen.add(sid)
        if a.get("kind") not in KINDS:
            raise DocError("bad_kind")
        if not isinstance(a.get("target"), str):
            raise DocError("bad_target")
        if not isinstance(a.get("url", ""), str):
            raise DocError("bad_url")
        if not isinstance(a.get("text", ""), str):
            raise DocError("bad_text")
    return acts


def parse_doc(doc):
    """Validate the whole doc. Raises DocError."""
    if not isinstance(doc, dict):
        raise DocError("bad_schema")
    title = doc.get("title")
    if not isinstance(title, str) or not title:
        raise DocError("bad_schema")
    base = parse_trace("baseline", doc.get("baseline"))
    cand = parse_trace("candidate", doc.get("candidate"))
    return title, doc["baseline"]["trace_id"], base, doc["candidate"]["trace_id"], cand


def align(base, cand):
    """POSITIONAL ALIGNMENT LAW. Returns rows list (see module docstring)."""
    rows = []
    n = min(len(base), len(cand))
    for i in range(n):
        b, c = base[i], cand[i]
        diffs = [f for f in FIELDS if _field(b, f) != _field(c, f)]
        rows.append({
            "row": i + 1,
            "side": "pair",
            "verdict": "SAME" if not diffs else "CHANGED",
            "diffs": diffs,
            "b": b,
            "c": c,
        })
    for j, b in enumerate(base[n:]):
        rows.append({
            "row": n + 1 + j,
            "side": "base_only",
            "verdict": "BASELINE_ONLY",
            "diffs": [],
            "b": b,
            "c": None,
        })
    for j, c in enumerate(cand[n:]):
        rows.append({
            "row": n + 1 + j,
            "side": "cand_only",
            "verdict": "CANDIDATE_ONLY",
            "diffs": [],
            "b": None,
            "c": c,
        })
    return rows


def _field(a, f):
    return a.get(f, "")


def summarize(rows, n_base, n_cand):
    """Stats + invariants. Returns (stats dict)."""
    n_pairs = sum(1 for r in rows if r["side"] == "pair")
    stats = {
        "n_baseline": n_base,
        "n_candidate": n_cand,
        "n_pairs": n_pairs,
        "n_same": sum(1 for r in rows if r["verdict"] == "SAME"),
        "n_changed": sum(1 for r in rows if r["verdict"] == "CHANGED"),
        "n_base_only": sum(1 for r in rows if r["verdict"] == "BASELINE_ONLY"),
        "n_cand_only": sum(1 for r in rows if r["verdict"] == "CANDIDATE_ONLY"),
    }
    stats["match_rate_pct"] = round(stats["n_same"] * 100.0 / n_pairs, 1)
    return stats


def action_cell(a):
    """FIELD TEXT LAW: one action as escaped text (kind/target/url/text)."""
    if a is None:
        return '<span class="dad-none" aria-hidden="true">\u2014</span> <em>absent</em>'
    parts = [
        '<span class="dad-kd">kind</span> ' + esc(a["kind"]),
        '<span class="dad-kd">target</span> <code>' + (esc(a["target"]) or "(empty)") + "</code>",
        '<span class="dad-kd">url</span> ' + (esc(a.get("url", "")) or "(empty)"),
    ]
    if a.get("text"):
        parts.append('<span class="dad-kd">text</span> &quot;' + esc(a["text"]) + "&quot;")
    return "<br>".join(parts)


def diff_detail(r):
    """DIFF DETAIL LAW: only differing fields, fixed order, ' \u00b7 ' joined."""
    if r["verdict"] != "CHANGED":
        return ""
    bits = []
    for f in r["diffs"]:
        bv = _field(r["b"], f) or "(empty)"
        cv = _field(r["c"], f) or "(empty)"
        bits.append(esc(f) + ": " + esc(bv) + " \u2192 " + esc(cv))
    return '<div class="dad-df">' + " \u00b7 ".join(bits) + "</div>"


def render_page(title, base_tid, cand_tid, rows, stats):
    """Single-file dark-theme HTML report (A11Y/MIRROR/PRINT/ZERO-CDN laws)."""
    mr = stats["match_rate_pct"]
    summary = (
        "&quot;" + esc(title) + "&quot; \u2014 baseline " + str(stats["n_baseline"])
        + " steps vs candidate " + str(stats["n_candidate"]) + " steps: "
        + str(stats["n_same"]) + " same, " + str(stats["n_changed"]) + " changed, "
        + str(stats["n_base_only"]) + " baseline-only, " + str(stats["n_cand_only"])
        + " candidate-only. Match rate " + repr(mr) + "%."
    )
    desc = (
        "Side-by-side positional comparison of " + esc(base_tid) + " ("
        + str(stats["n_baseline"]) + " actions) and " + esc(cand_tid) + " ("
        + str(stats["n_candidate"]) + " actions). Row numbers are 1-based; "
        "verdicts are SAME, CHANGED, BASELINE_ONLY or CANDIDATE_ONLY."
    )
    body_rows = []
    for r in rows:
        badge = (
            '<span class="dad-bd" style="background:' + VERDICT_COLOR[r["verdict"]]
            + '">' + r["verdict"] + "</span>"
        )
        body_rows.append(
            '<tr class="dad-tr" id="dad-r-' + str(r["row"]) + '">'
            + "<td>" + str(r["row"]) + "</td>"
            + "<td>" + badge + diff_detail(r) + "</td>"
            + "<td>" + action_cell(r["b"]) + "</td>"
            + "<td>" + action_cell(r["c"]) + "</td>"
            + "</tr>"
        )
    tally = []
    for v in VERDICTS:
        tally.append(
            '<tr><td><span class="dad-bd" style="background:' + VERDICT_COLOR[v]
            + '">' + v + "</span></td><td>" + str(stats["n_" + _tally_key(v)]) + "</td></tr>"
        )
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DOM action diff \u00b7 """ + esc(title) + """</title>
<style>
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;padding:24px;background:#0d1117;color:#c9d1d9;
font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.dad-card{background:#161b22;border:1px solid #30363d;border-radius:8px;
padding:16px 20px;margin:0 0 20px}
h1{font-size:18px;margin:0 0 8px;color:#e6edf3}
.dad-sum{margin:0;color:#8b949e}
.dad-vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
table{border-collapse:collapse;width:100%}
.dad-dt th,.dad-dt td{border:1px solid #30363d;padding:6px 8px;
text-align:left;vertical-align:top;word-break:break-word}
.dad-dt th{background:#21262d;color:#e6edf3}
.dad-tr:nth-child(even){background:#12161d}
.dad-bd{display:inline-block;padding:1px 7px;border-radius:10px;
color:#0d1117;font-weight:700;font-size:12px}
.dad-kd{color:#8b949e;font-size:11px;text-transform:uppercase}
code{background:#21262d;padding:0 4px;border-radius:4px;color:#79c0ff}
.dad-df{margin-top:6px;color:#d29922;font-size:12px}
.dad-none{color:#484f58}
.dad-tl th,.dad-tl td{border:1px solid #30363d;padding:5px 8px;text-align:left}
.dad-tl th{background:#21262d;color:#e6edf3}
footer{color:#484f58;margin-top:24px;font-size:12px}
@media print{
:root{color-scheme:light}
body{background:#fff;color:#111}
.dad-card{background:#fff;border-color:#ccc}
h1,.dad-dt th,.dad-tl th{color:#111}
.dad-dt th,.dad-tl th{background:#eee}
.dad-dt th,.dad-dt td,.dad-tl th,.dad-tl td{border-color:#ccc}
.dad-tr:nth-child(even){background:#f6f8fa}
code{background:#eee;color:#0550ae}
.dad-sum,footer,.dad-kd{color:#57606a}
}
</style>
</head>
<body>
<div class="dad-card">
<h1>DOM action-sequence diff \u00b7 """ + esc(title) + """</h1>
<p class="dad-sum">""" + summary + """</p>
</div>
<div class="dad-card">
<p id="dad-d-0" class="dad-vh">""" + desc + """</p>
<table class="dad-dt" id="dad-t-0" aria-label="Baseline vs candidate action diff"
aria-describedby="dad-d-0">
<thead><tr><th>#</th><th>Verdict</th><th>Baseline (""" + esc(base_tid) + """)</th>
<th>Candidate (""" + esc(cand_tid) + """)</th></tr></thead>
<tbody>
""" + "\n".join(body_rows) + """
</tbody>
</table>
</div>
<div class="dad-card">
<h2>Verdict tally</h2>
<table class="dad-tl" aria-label="Verdict tally">
<thead><tr><th>Verdict</th><th>Count</th></tr></thead>
<tbody>
""" + "\n".join(tally) + """
</tbody>
</table>
</div>
<footer>dom-action-diff-viewer v1 \u00b7 deterministic \u00b7 zero-CDN</footer>
</body>
</html>
"""


def _tally_key(v):
    return {"SAME": "same", "CHANGED": "changed",
            "BASELINE_ONLY": "base_only", "CANDIDATE_ONLY": "cand_only"}[v]


def envelope(title, base_tid, cand_tid, rows, stats, html):
    return {
        "schema": SCHEMA,
        "title": title,
        "baseline_trace_id": base_tid,
        "candidate_trace_id": cand_tid,
        "n_baseline": stats["n_baseline"],
        "n_candidate": stats["n_candidate"],
        "n_pairs": stats["n_pairs"],
        "n_same": stats["n_same"],
        "n_changed": stats["n_changed"],
        "n_base_only": stats["n_base_only"],
        "n_cand_only": stats["n_cand_only"],
        "match_rate_pct": stats["match_rate_pct"],
        "rows": [{"row": r["row"], "verdict": r["verdict"], "diffs": r["diffs"]}
                 for r in rows],
        "html_bytes": len(html.encode("utf-8")),
        "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dom_action_diff_viewer.py",
                                 description=USAGE)
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", dest="out", required=True)
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON on stdout")
    ap.add_argument("--quiet", action="store_true", help="no stderr receipt")
    args = ap.parse_args(argv)
    try:
        with open(args.inp, "r", encoding="utf-8") as fh:
            raw = fh.read()
    except OSError as exc:
        print("dad: unreadable input: %s" % exc, file=sys.stderr)
        return 2
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        print("dad: json_error: %s" % exc, file=sys.stderr)
        return 2
    try:
        title, base_tid, base, cand_tid, cand = parse_doc(doc)
    except DocError as exc:
        print("dad: %s" % exc, file=sys.stderr)
        return 3
    rows = align(base, cand)
    stats = summarize(rows, len(base), len(cand))
    html = render_page(title, base_tid, cand_tid, rows, stats)
    env = envelope(title, base_tid, cand_tid, rows, stats, html)
    try:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    except OSError as exc:
        print("dad: unwritable output: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(env, indent=2, ensure_ascii=False))
    if not args.quiet:
        print("dad: wrote %s (%d B) match %s%% rows %d"
              % (args.out, env["html_bytes"], env["match_rate_pct"],
                 len(rows)), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())