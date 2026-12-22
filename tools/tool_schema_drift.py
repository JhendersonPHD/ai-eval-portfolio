#!/usr/bin/env python3
"""Tool-schema drift diff summary (JSON -> single-file Markdown).

Wave 212 (l3-portfolio/ai-eval-portfolio): two synthetic MCP/browser tool
JSON schemas in, ONE actionable Markdown drift report out (zero CDN,
zero images — pure text tables).

LAWS (pinned by test_tool_schema_drift_pins.py):
- SCHEMA: l3-portfolio/tool-schema-drift/v1; doc = {title, baseline,
  candidate}; side = {name, properties, required}; property =
  {type, description?, enum?, default?} (extra keys ignored); order =
  INPUT order (baseline properties order first, candidate-only params
  appended in candidate order; no clock, deterministic).
- VALIDATION: errors bad_schema (doc/side/property shape, empty-or-non-
  str name/title/param-name/type), no_properties (either side's
  properties empty/absent), dup_required (same param twice in one
  required list), bad_required_ref (required names a param absent from
  that side's properties) -> rc 3.
- NAME LAW: baseline.name != candidate.name -> one NAME_CHANGED row
  (BREAKING, always first in the breaking table).
- VERDICT LAW (per param of the UNION, single source):
  * baseline-only            -> REMOVED          (BREAKING)
  * candidate-only           -> ADDED; BREAKING iff in candidate.required
                               else NON-BREAKING
  * both: type differs       -> TYPE_CHANGED     (BREAKING)
  * both: required in base,
    not in cand              -> REQUIRED_REMOVED (NON-BREAKING)
  * both: optional in base,
    required in cand         -> REQUIRED_ADDED   (BREAKING)
  * else                     -> UNCHANGED        (NON-BREAKING)
- DETAIL LAW: TYPE_CHANGED "old -> new" types; REQUIRED_ADDED/
  REMOVED "optional -> required" / "required -> optional"; ADDED "new
  param (required|optional)"; REMOVED "gone from candidate";
  UNCHANGED "(no drift)"; NAME_CHANGED "old -> new" names.
- BREAKING-ORDER LAW: breaking table sorted by FIXED verdict priority
  NAME_CHANGED, REMOVED, TYPE_CHANGED, REQUIRED_ADDED, ADDED(required),
  then param name asc; non-breaking table ADDED(optional),
  REQUIRED_REMOVED, then param name asc. UNCHANGED never in either
  failure table.
- PARAM-ORDER LAW: the full table lists the union in BASELINE property
  order first, then candidate-only params in candidate order.
- CENSUS LAW: counts {breaking, non_breaking, removed, type_changed,
  required_added, required_removed, added_required, added_optional,
  unchanged, name_changed}; breaking + non_breaking == n_params;
  per-verdict counts sum == n_params; name_changed is 0/1.
- MD ESCAPE LAW: pipe chars in names/details escape to backslash-pipe;
  newlines collapse to spaces.
- MIRROR LAW: the summary line
  "<n> parameters compared (name A -> B): <b> breaking, <nb>
  non-breaking." mirrors the census; the full table mirrors the
  per-param rows (verdict text, counts).
- FOOTER LAW: "tool-schema-drift v1 · deterministic · zero-CDN".
- ENVELOPE: schema, title, name_a, name_b, name_changed, n_params,
  counts, rows [{name, verdict, breaking, detail}] in PARAM-ORDER,
  md_bytes, md_sha256.
- CLI: prefix "tsd:"; --in DOC.json --out REPORT.md [--json] [--quiet];
  rc 0 ok, 2 bad args/IO/json, 3 bad doc; stderr receipt line.

stdlib only. Deterministic: same bytes every run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/tool-schema-drift/v1"

# FIXED breaking-priority order (BREAKING-ORDER LAW)
BREAKING_ORDER = ("NAME_CHANGED", "REMOVED", "TYPE_CHANGED",
                  "REQUIRED_ADDED", "ADDED")
NONBREAKING_ORDER = ("ADDED", "REQUIRED_REMOVED")
VERDICTS = BREAKING_ORDER + ("REQUIRED_REMOVED", "UNCHANGED",
                             "NAME_CHANGED")


class DocError(Exception):
    """Raised for any law violation (rc 3)."""


def esc_md(s):
    """MD ESCAPE LAW: pipes escaped, newlines collapsed."""
    return str(s).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def _side(doc, key):
    side = doc.get(key)
    if not isinstance(side, dict):
        raise DocError("bad_schema")
    name = side.get("name")
    if not isinstance(name, str) or not name:
        raise DocError("bad_schema")
    props = side.get("properties")
    if not isinstance(props, dict) or not props:
        raise DocError("no_properties")
    for pname, spec in props.items():
        if not isinstance(pname, str) or not pname:
            raise DocError("bad_schema")
        if not isinstance(spec, dict):
            raise DocError("bad_schema")
        t = spec.get("type")
        if not isinstance(t, str) or not t:
            raise DocError("bad_schema")
    req = side.get("required")
    if req is None:
        req = []
    if not isinstance(req, list):
        raise DocError("bad_schema")
    seen = set()
    for r in req:
        if not isinstance(r, str) or not r:
            raise DocError("bad_schema")
        if r in seen:
            raise DocError("dup_required")
        seen.add(r)
        if r not in props:
            raise DocError("bad_required_ref")
    return name, props, list(req)


def parse_doc(doc):
    """Validate + extract. Returns (title, base, cand). Raises DocError."""
    if not isinstance(doc, dict):
        raise DocError("bad_schema")
    title = doc.get("title")
    if not isinstance(title, str) or not title:
        raise DocError("bad_schema")
    base = _side(doc, "baseline")
    cand = _side(doc, "candidate")
    return title, base, cand


def union_order(base, cand):
    """PARAM-ORDER LAW: baseline order first, candidate-only appended."""
    _, bprops, _ = base
    _, cprops, _ = cand
    order = list(bprops.keys())
    order += [p for p in cprops if p not in bprops]
    return order


def classify(name, base, cand, order):
    """VERDICT LAW for every union param. Returns list of row dicts."""
    bn, bprops, breq = base
    cn, cprops, creq = cand
    rows = []
    for pname in order:
        in_b = pname in bprops
        in_c = pname in cprops
        if in_b and not in_c:
            rows.append({"name": pname, "verdict": "REMOVED",
                         "breaking": True,
                         "detail": "gone from candidate"})
        elif in_c and not in_b:
            req = pname in creq
            rows.append({"name": pname, "verdict": "ADDED",
                         "breaking": req,
                         "detail": "new param (%s)"
                         % ("required" if req else "optional")})
        else:
            tb = bprops[pname].get("type")
            tc = cprops[pname].get("type")
            if tb != tc:
                rows.append({"name": pname, "verdict": "TYPE_CHANGED",
                             "breaking": True,
                             "detail": "%s -> %s" % (tb, tc)})
            elif pname in breq and pname not in creq:
                rows.append({"name": pname, "verdict": "REQUIRED_REMOVED",
                             "breaking": False,
                             "detail": "required -> optional"})
            elif pname not in breq and pname in creq:
                rows.append({"name": pname, "verdict": "REQUIRED_ADDED",
                             "breaking": True,
                             "detail": "optional -> required"})
            else:
                rows.append({"name": pname, "verdict": "UNCHANGED",
                             "breaking": False, "detail": "(no drift)"})
    return rows


def build_report(title, base, cand, rows, name_changed):
    """Returns (markdown text, counts dict)."""
    bn = base[0]
    cn = cand[0]
    counts = {k: 0 for k in ("removed", "type_changed", "required_added",
                             "added_required", "added_optional",
                             "required_removed", "unchanged")}
    counts["name_changed"] = 1 if name_changed else 0
    key = {"REMOVED": "removed", "TYPE_CHANGED": "type_changed",
           "REQUIRED_ADDED": "required_added", "REQUIRED_REMOVED":
           "required_removed", "UNCHANGED": "unchanged"}
    for r in rows:
        if r["verdict"] == "ADDED":
            counts["added_required" if r["breaking"]
                   else "added_optional"] += 1
        else:
            counts[key[r["verdict"]]] += 1
    n_break = sum(1 for r in rows if r["breaking"]) + counts["name_changed"]
    n_params = len(rows) + counts["name_changed"]
    n_nonbreak = n_params - n_break

    def sort_break(r):
        return (BREAKING_ORDER.index(r["verdict"]), r["name"])

    def sort_non(r):
        return (NONBREAKING_ORDER.index(r["verdict"]), r["name"])

    breaks = [r for r in rows if r["breaking"]]
    breaks.sort(key=sort_break)
    nonbreaks = [r for r in rows if not r["breaking"]
                 and r["verdict"] != "UNCHANGED"]
    nonbreaks.sort(key=sort_non)

    lines = []
    lines.append("# Tool-schema drift · " + esc_md(title))
    lines.append("")
    if name_changed:
        lines.append("NAME_CHANGED: `%s` -> `%s` (breaking)."
                     % (esc_md(bn), esc_md(cn)))
        lines.append("")
    lines.append("%d parameters compared (name %s -> %s): %d breaking, "
                 "%d non-breaking." % (n_params, esc_md(bn), esc_md(cn),
                                       n_break, n_nonbreak))
    lines.append("")
    lines.append("## Breaking changes")
    lines.append("")
    if not breaks and not name_changed:
        lines.append("_None — candidate is backward compatible._")
    else:
        lines.append("| # | Parameter | Verdict | Detail |")
        lines.append("|---|---|---|---|")
        i = 1
        if name_changed:
            lines.append("| %d | _(tool name)_ | NAME_CHANGED | %s -> %s |"
                         % (i, esc_md(bn), esc_md(cn)))
            i += 1
        for r in breaks:
            lines.append("| %d | %s | %s | %s |"
                         % (i, esc_md(r["name"]), r["verdict"],
                            esc_md(r["detail"])))
            i += 1
    lines.append("")
    lines.append("## Non-breaking changes")
    lines.append("")
    if not nonbreaks:
        lines.append("_None._")
    else:
        lines.append("| # | Parameter | Verdict | Detail |")
        lines.append("|---|---|---|---|")
        for i, r in enumerate(nonbreaks, 1):
            lines.append("| %d | %s | %s | %s |"
                         % (i, esc_md(r["name"]), r["verdict"],
                            esc_md(r["detail"])))
    lines.append("")
    lines.append("## All parameters (baseline order first)")
    lines.append("")
    lines.append("| # | Parameter | Verdict | Breaking | Detail |")
    lines.append("|---|---|---|---|---|")
    for i, r in enumerate(rows, 1):
        lines.append("| %d | %s | %s | %s | %s |"
                     % (i, esc_md(r["name"]), r["verdict"],
                        "yes" if r["breaking"] else "no",
                        esc_md(r["detail"])))
    lines.append("")
    lines.append("tool-schema-drift v1 · deterministic · zero-CDN")
    return "\n".join(lines) + "\n", counts, n_break, n_nonbreak, n_params


def envelope(title, base, cand, rows, counts, n_break, n_nonbreak,
             n_params, md, name_changed):
    return {
        "schema": SCHEMA,
        "title": title,
        "name_a": base[0],
        "name_b": cand[0],
        "name_changed": name_changed,
        "n_params": n_params,
        "counts": counts,
        "rows": [{"name": r["name"], "verdict": r["verdict"],
                  "breaking": r["breaking"], "detail": r["detail"]}
                 for r in rows],
        "md_bytes": len(md.encode("utf-8")),
        "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tool_schema_drift.py",
                                 description=("usage: tool_schema_drift.py "
                                              "--in DOC.json --out REPORT.md "
                                              "[--json] [--quiet]\nschema: " + SCHEMA))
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
        print("tsd: unreadable input: %s" % exc, file=sys.stderr)
        return 2
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        print("tsd: json_error: %s" % exc, file=sys.stderr)
        return 2
    try:
        title, base, cand = parse_doc(doc)
    except DocError as exc:
        print("tsd: %s" % exc, file=sys.stderr)
        return 3
    order = union_order(base, cand)
    rows = classify(None, base, cand, order)
    name_changed = base[0] != cand[0]
    md, counts, n_break, n_nonbreak, n_params = build_report(
        title, base, cand, rows, name_changed)
    env = envelope(title, base, cand, rows, counts, n_break, n_nonbreak,
                   n_params, md, name_changed)
    try:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    except OSError as exc:
        print("tsd: unwritable output: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(env, indent=2, ensure_ascii=False))
    if not args.quiet:
        print("tsd: wrote %s (%d B) params %d breaking %d"
              % (args.out, env["md_bytes"], n_params, n_break),
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())