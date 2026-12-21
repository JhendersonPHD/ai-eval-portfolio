#!/usr/bin/env python3
"""rubric_diff_html.py — synthetic v1 vs v2 eval-rubric criteria JSON →
accessible dark-theme HTML diff table (zero external CDN).

Wave 93 (neon_1_ci_portfolio, 2026-12-21): pure-Python stdlib
(argparse/json/html/sys + pathlib), zero deps, offline — compares two
rubric-criteria JSON files and renders ONE self-contained HTML document:
inline <style> only, no <script>, no <link>, no external URLs. Research
anchor: w3.org "Understanding WCAG — Diff-marked Version" (diff semantics;
status never color-only → text badges), 2026-12-21 search_hub --mode web.

Rubric input law (both files):
  {"rubric_name": str?, "version": str?,
   "criteria": [{"id": str, "criterion": str, "weight": number in [0,1],
                 "tags": [str]?}, ...]}
  * "criteria" REQUIRED and a list; every item a dict with str id, str
    criterion, numeric (non-bool) weight 0 <= w <= 1; tags optional
    list[str]. Duplicate id within one file → error. Missing/unreadable
    file, bad JSON, non-UTF-8, or shape violation → rc 1 with a stderr
    reason. rubric_name/version default to the file stem.

Diff laws (pinned by test_rubric_diff_html.py):
  * classification law — keyed by id: in v2 only → ADDED; in v1 only →
    REMOVED; in both with criterion/weight/tags differing → CHANGED
    (tags compared as ORDER-SENSITIVE lists); identical → UNCHANGED.
  * order law — rows sorted by (STATUS_RANK, id) with
    CHANGED=0, ADDED=1, REMOVED=2, UNCHANGED=3, then id ascending.
  * delta law — ADDED: +weight_v2; REMOVED: -weight_v1; CHANGED:
    v2-v1; UNCHANGED: em-dash "—". Numeric cells rendered "%+.6g" /
    "%g" (no float noise); sign carried by the text, never color alone.
  * tags cell law — equal tags → joined v2 tags or "—"; differing →
    "v1tags → v2tags"; missing side → "—".
  * cell law — absent criterion/weight side → "—"; unchanged rows show
    the identical text/weight in both v1 and v2 cells.
  * document law — <!DOCTYPE html> + lang="en" + meta charset + inline
    <style> dark theme (#0d1117 bg / #e6edf3 fg, WCAG-ish AA), <main>,
    H1 (--title override, default "{rubric_name} rubric diff —
    {v1.version} → {v2.version}"), meta line (rubric_name, version pair,
    criterion counts), role="status" summary counts line, <table> with
    <caption> + th scope="col"/scope="row" + text badges (ADDED green
    #3fb950, REMOVED red #f85149, CHANGED amber #d29922, UNCHANGED gray
    #8b949e, dark text on badge), footer "Generated offline by
    tools/rubric_diff_html.py — no external CDN." No clock, no hostname
    → byte-identical reruns.
  * rc law — 0 rendered / 1 usage-IO (files, JSON, shape) / argparse 2.
  * --json payload {v1:{path,rubric_name,version,n_criteria},
    v2:{...}, counts:{changed,added,removed,unchanged}, rows:[...]};
    --json suppresses the HTML stdout dump.

CLI::

    python3 tools/rubric_diff_html.py v1.json v2.json --out diff.html
    python3 tools/rubric_diff_html.py tools/rubric_diff_example_v1.json \\
        tools/rubric_diff_example_v2.json --json
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

STATUS_RANK = {"CHANGED": 0, "ADDED": 1, "REMOVED": 2, "UNCHANGED": 3}
BADGE_COLORS = {"ADDED": "#3fb950", "REMOVED": "#f85149",
                "CHANGED": "#d29922", "UNCHANGED": "#8b949e"}
EM_DASH = "\u2014"

_CSS = """
:root { color-scheme: dark; }
body { background:#0d1117; color:#e6edf3; margin:2rem auto; max-width:64rem;
       padding:0 1rem; line-height:1.5;
       font-family:system-ui,-apple-system,"Segoe UI",sans-serif; }
h1 { font-size:1.35rem; }
.meta,.foot { color:#8b949e; font-size:0.85rem; }
.summary { font-weight:600; }
table { border-collapse:collapse; width:100%; margin-top:1rem;
        font-size:0.9rem; }
caption { caption-side:top; text-align:left; color:#8b949e;
          padding-bottom:0.5rem; }
th,td { border:1px solid #30363d; padding:0.4rem 0.6rem; text-align:left;
        vertical-align:top; }
thead th { background:#161b22; }
tbody th[scope="row"] { background:#161b22;
        font-family:ui-monospace,SFMono-Regular,monospace; }
.badge { display:inline-block; padding:0.1rem 0.45rem; border-radius:9999px;
         font-size:0.75rem; font-weight:700; color:#0d1117; }
.delta-pos { color:#3fb950; } .delta-neg { color:#f85149; }
"""


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _fmt(x: float) -> str:
    return "%g" % x


def _fmt_delta(d: float) -> str:
    return "%+.6g" % round(d, 6)


def load_rubric(path: Path) -> Dict[str, Any]:
    """Parse + validate one rubric JSON file (input law above)."""
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise ValueError("%s: %s" % (path.name, e)) from e
    try:
        data = json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError as e:
        raise ValueError("%s: not valid UTF-8" % path.name) from e
    except json.JSONDecodeError as e:
        raise ValueError("%s: bad JSON (%s)" % (path.name, e.msg)) from e
    if not isinstance(data, dict):
        raise ValueError("%s: top level must be an object" % path.name)
    if "criteria" not in data:
        raise ValueError("%s: missing required 'criteria' key" % path.name)
    crit = data["criteria"]
    if not isinstance(crit, list):
        raise ValueError("%s: 'criteria' must be a list" % path.name)
    out: Dict[str, Dict[str, Any]] = {}
    for i, item in enumerate(crit):
        if not isinstance(item, dict):
            raise ValueError("%s: criteria[%d] must be an object" % (path.name, i))
        cid = item.get("id")
        if not isinstance(cid, str) or not cid:
            raise ValueError("%s: criteria[%d] needs a non-empty str id"
                             % (path.name, i))
        if cid in out:
            raise ValueError("%s: duplicate id %r" % (path.name, cid))
        text = item.get("criterion")
        if not isinstance(text, str):
            raise ValueError("%s: criteria %r needs str criterion"
                             % (path.name, cid))
        w = item.get("weight")
        if not _num(w) or not (0.0 <= float(w) <= 1.0):
            raise ValueError("%s: criteria %r needs numeric weight in [0,1]"
                             % (path.name, cid))
        tags = item.get("tags")
        if tags is not None and not (isinstance(tags, list)
                                     and all(isinstance(t, str) for t in tags)):
            raise ValueError("%s: criteria %r tags must be list[str]"
                             % (path.name, cid))
        out[cid] = {"id": cid, "criterion": text, "weight": float(w),
                    "tags": list(tags or [])}
    return {"path": path.name,
            "rubric_name": data.get("rubric_name") or path.stem,
            "version": data.get("version") or path.stem,
            "criteria": out}


def diff_rubrics(v1: Dict[str, Any], v2: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Classify + order the union of ids (diff/order/delta laws)."""
    rows: List[Dict[str, Any]] = []
    for cid in sorted(set(v1["criteria"]) | set(v2["criteria"])):
        a = v1["criteria"].get(cid)
        b = v2["criteria"].get(cid)
        if a is None:
            status, delta = "ADDED", float(b["weight"])
        elif b is None:
            status, delta = "REMOVED", -float(a["weight"])
        elif (a["criterion"] != b["criterion"]
              or a["weight"] != b["weight"] or a["tags"] != b["tags"]):
            status = "CHANGED"
            delta = b["weight"] - a["weight"]
        else:
            status, delta = "UNCHANGED", None
        rows.append({"id": cid, "status": status,
                     "criterion_v1": a["criterion"] if a else None,
                     "criterion_v2": b["criterion"] if b else None,
                     "weight_v1": a["weight"] if a else None,
                     "weight_v2": b["weight"] if b else None,
                     "delta": delta,
                     "tags_v1": a["tags"] if a else None,
                     "tags_v2": b["tags"] if b else None})
    rows.sort(key=lambda r: (STATUS_RANK[r["status"]], r["id"]))
    return rows


def _cell(text: str | None) -> str:
    return html.escape(text) if text is not None else EM_DASH


def _tags_cell(row: Dict[str, Any]) -> str:
    t1, t2 = row["tags_v1"], row["tags_v2"]
    if t1 is None and t2 is None:
        return EM_DASH
    if t1 == t2:
        return html.escape(", ".join(t2)) if t2 else EM_DASH
    left = html.escape(", ".join(t1)) if t1 else EM_DASH
    right = html.escape(", ".join(t2)) if t2 else EM_DASH
    return "%s \u2192 %s" % (left, right)


def _delta_cell(row: Dict[str, Any]) -> str:
    d = row["delta"]
    if d is None:
        return EM_DASH
    cls = "delta-pos" if d > 0 else ("delta-neg" if d < 0 else "")
    body = html.escape(_fmt_delta(d))
    return '<span class="%s">%s</span>' % (cls, body) if cls else body


def render_html(rows: List[Dict[str, Any]], v1: Dict[str, Any],
                v2: Dict[str, Any], title: str | None = None) -> str:
    counts = {s: sum(1 for r in rows if r["status"] == s)
              for s in ("CHANGED", "ADDED", "REMOVED", "UNCHANGED")}
    head_title = title or ("%s rubric diff \u2014 %s \u2192 %s"
                           % (v1["rubric_name"], v1["version"], v2["version"]))
    e = html.escape
    tr: List[str] = []
    for r in rows:
        badge = ('<span class="badge" style="background:%s">%s</span>'
                 % (BADGE_COLORS[r["status"]], r["status"]))
        tr.append(
            "<tr><td>%s</td><th scope=\"row\">%s</th><td>%s</td><td>%s</td>"
            "<td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
            % (badge, e(r["id"]),
               _cell(r["criterion_v1"]), _cell(r["criterion_v2"]),
               _fmt(r["weight_v1"]) if r["weight_v1"] is not None else EM_DASH,
               _fmt(r["weight_v2"]) if r["weight_v2"] is not None else EM_DASH,
               _delta_cell(r), _tags_cell(r)))
    summary = ("%d changed \u00b7 %d added \u00b7 %d removed \u00b7 "
               "%d unchanged" % (counts["CHANGED"], counts["ADDED"],
                                 counts["REMOVED"], counts["UNCHANGED"]))
    meta = ("%s \u2014 %s \u2192 %s \u00b7 v1 has %d criteria, v2 has %d"
            % (e(v1["rubric_name"]), e(v1["version"]), e(v2["version"]),
               len(v1["criteria"]), len(v2["criteria"])))
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, "
        "initial-scale=1\">\n"
        "<title>%s</title>\n"
        "<style>%s</style>\n"
        "</head>\n"
        "<body>\n"
        "<main>\n"
        "<h1>%s</h1>\n"
        "<p class=\"meta\">%s</p>\n"
        "<p class=\"summary\" role=\"status\">%s</p>\n"
        "<table>\n"
        "<caption>Eval-rubric criteria diff \u2014 %s \u2192 %s "
        "(status, id, criterion, weight, delta, tags)</caption>\n"
        "<thead>\n"
        "<tr><th scope=\"col\">Status</th><th scope=\"col\">ID</th>"
        "<th scope=\"col\">Criterion (v1)</th>"
        "<th scope=\"col\">Criterion (v2)</th>"
        "<th scope=\"col\">Weight (v1)</th>"
        "<th scope=\"col\">Weight (v2)</th>"
        "<th scope=\"col\">\u0394</th>"
        "<th scope=\"col\">Tags</th></tr>\n"
        "</thead>\n"
        "<tbody>\n%s\n</tbody>\n"
        "</table>\n"
        "<p class=\"foot\">Generated offline by tools/rubric_diff_html.py "
        "\u2014 no external CDN.</p>\n"
        "</main>\n"
        "</body>\n"
        "</html>\n"
        % (e(head_title), _CSS, e(head_title), meta, summary,
           e(v1["version"]), e(v2["version"]),
           "\n".join(tr)))


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="rubric_diff_html",
        description="Compare two eval-rubric criteria JSON files (v1 vs v2) "
                    "and render an accessible dark-theme HTML diff table. "
                    "rc 0/1 (+ argparse 2).")
    ap.add_argument("v1", help="v1 rubric JSON")
    ap.add_argument("v2", help="v2 rubric JSON")
    ap.add_argument("--out", help="write the HTML here (default: stdout)")
    ap.add_argument("--title", help="H1/title override")
    ap.add_argument("--json", action="store_true",
                    help="print the {v1,v2,counts,rows} payload "
                         "(suppresses the HTML stdout dump)")
    args = ap.parse_args(argv)

    try:
        r1 = load_rubric(Path(args.v1))
        r2 = load_rubric(Path(args.v2))
    except ValueError as e:
        print("rubric_diff_html: %s" % e, file=sys.stderr)
        return 1

    rows = diff_rubrics(r1, r2)
    doc = render_html(rows, r1, r2, args.title)
    counts = {s.lower(): sum(1 for r in rows if r["status"] == s)
              for s in STATUS_RANK}

    wrote = False
    if args.out:
        try:
            Path(args.out).write_text(doc, encoding="utf-8")
            wrote = True
        except OSError as e:
            print("rubric_diff_html: %s" % e, file=sys.stderr)
            return 1
    if args.json:
        payload = {
            "v1": {"path": r1["path"], "rubric_name": r1["rubric_name"],
                   "version": r1["version"], "n_criteria": len(r1["criteria"])},
            "v2": {"path": r2["path"], "rubric_name": r2["rubric_name"],
                   "version": r2["version"], "n_criteria": len(r2["criteria"])},
            "counts": counts, "rows": rows,
        }
        print(json.dumps(payload, ensure_ascii=False))
    elif not wrote:
        print(doc, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())