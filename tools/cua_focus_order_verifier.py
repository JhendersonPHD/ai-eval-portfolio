#!/usr/bin/env python3
"""Accessibility focus-order path verifier CLI (JSON -> MD).

Prefix fov:. Schema l3-portfolio/cua-focus-order-verifier/v1.

Reads a synthetic DOM JSON (flat node list in document order + a
tab-order sequence of node ids) and reports, in Markdown:

  * FOCUS TRAPS: repeated-id cycles in the tab order whose members
    carry no trap escape hatch (modal focus-trap law), and
  * SKIPPED HEADINGS: heading levels that jump more than one step in
    document order (axe heading-order law).

Laws (grounded 2026-12-22 via search_hub: axe heading-order "heading
levels should only increase by one" - dequeuniversity.com/rules/axe/
3.5/heading-order, wcagdesk.eu/wcag/heading-order, accessibilitypro.app/
guides/heading-order, WCAG 1.3.1; focus order and traps - qaskills.sh
focus-order guide + modal focus-trap testing, govtnz.github.io
keyboard-focus guide, devies.se keyboard traps):
  * HEADING-SKIP law: headings are role == "heading" nodes in DOCUMENT
    order (nodes list order). A consecutive pair (a, b) SKIPS when
    b.level > a.level + 1; skipped_levels = a.level+1 .. b.level-1.
    Descents (b.level <= a.level) never violate. Rows in document order.
  * FOCUS-TRAP law: linear scan of tab_order with a first-seen map. A
    repeat of an id first seen at position q, closing at position p,
    forms a CYCLE tab_order[q..p] inclusive (the walk that returns to
    its start). A cycle is a TRAP iff no member node has
    "trap_escape": true. Rows ordered by (start_pos, end_pos) asc,
    which the linear scan produces naturally. first_seen is never
    updated after a cycle closes, so [a,b,a,b] yields two cycles.
  * UNREACHED law (census only): focusable nodes absent from the tab
    order are counted in the census and never affect the verdict.
  * VERDICT law: PASS iff traps == 0 AND heading_skips == 0.
  * Determinism: no timestamps; node order and tab order ARE the data.
rc: 0 PASS / 3 FAIL / 4 --fail-on-verdict on FAIL / 2 parse-or-io error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

PREFIX = "fov:"
SCHEMA = "l3-portfolio/cua-focus-order-verifier/v1"
DEFAULT_TITLE = "CUA focus-order path verifier"


class FovError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(payload):
    """Strict parse -> (nodes, tab_order). Raises FovError on first fault."""
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            raise FovError("bad_json")
    if not isinstance(payload, dict):
        raise FovError("bad_record")
    doc = payload.get("document")
    if not isinstance(doc, dict):
        raise FovError("bad_record")
    nodes_raw = doc.get("nodes")
    if not isinstance(nodes_raw, list):
        raise FovError("bad_nodes")
    nodes = []
    seen = set()
    for rec in nodes_raw:
        if not isinstance(rec, dict):
            raise FovError("bad_record")
        nid = rec.get("id")
        if not isinstance(nid, str) or not nid:
            raise FovError("missing_id")
        if nid in seen:
            raise FovError("duplicate_id")
        seen.add(nid)
        role = rec.get("role", "")
        if not isinstance(role, str):
            raise FovError("bad_role")
        name = rec.get("name", "")
        if not isinstance(name, str):
            raise FovError("bad_name")
        focusable = rec.get("focusable", False)
        if not isinstance(focusable, bool):
            raise FovError("bad_focusable")
        escape = rec.get("trap_escape", False)
        if not isinstance(escape, bool):
            raise FovError("bad_escape")
        level = rec.get("level")
        if level is not None:
            if not _is_int(level) or level < 1 or level > 6:
                raise FovError("bad_level")
        elif role == "heading":
            raise FovError("bad_level")
        nodes.append({"id": nid, "role": role, "name": name,
                      "focusable": focusable, "trap_escape": escape,
                      "level": level, "is_heading": role == "heading"})
    if not nodes:
        raise FovError("empty_nodes")
    tab_raw = doc.get("tab_order")
    if not isinstance(tab_raw, list):
        raise FovError("bad_tab_order")
    tab = []
    for entry in tab_raw:
        if not isinstance(entry, str) or not entry:
            raise FovError("bad_tab_entry")
        if entry not in seen:
            raise FovError("bad_tab_ref")
        tab.append(entry)
    return nodes, tab


def _heading_skips(nodes):
    """Skipped-heading rows over heading nodes in document order."""
    heads = [n for n in nodes if n["is_heading"]]
    rows = []
    for a, b in zip(heads, heads[1:]):
        if b["level"] > a["level"] + 1:
            rows.append({
                "from_id": a["id"], "from_level": a["level"],
                "to_id": b["id"], "to_level": b["level"],
                "skipped_levels": list(range(a["level"] + 1, b["level"])),
            })
    return rows


def _traps(nodes, tab):
    """Cycle rows for every repeated tab-order id; trap = no escape."""
    by_id = {n["id"]: n for n in nodes}
    first_seen = {}
    rows = []
    for p, nid in enumerate(tab):
        q = first_seen.get(nid)
        if q is None:
            first_seen[nid] = p
            continue
        cycle = tab[q:p + 1]
        escaped = any(by_id[c]["trap_escape"] for c in cycle)
        rows.append({
            "start_pos": q, "end_pos": p, "length": len(cycle),
            "ids": list(cycle), "escaped": escaped, "trap": not escaped,
        })
    return rows


def _md_esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace("|", "&#124;"))


def _md(title, traps, skips, census, verdict):
    L = ["# %s" % _md_esc(title), ""]
    L.append("census: nodes %d \u00b7 headings %d \u00b7 focusable %d"
             " \u00b7 tab stops %d (unique %d) \u00b7 cycles %d \u00b7 traps"
             " %d \u00b7 heading skips %d \u00b7 unreached focusable %d"
             " \u00b7 escape hatches %d \u00b7 verdict **%s**"
             % (census["nodes"], census["headings"], census["focusable"],
                census["tab_stops"], census["unique_tab_stops"],
                census["cycles"], census["traps"], census["heading_skips"],
                census["unreached_focusable"], census["escape_hatches"],
                verdict))
    L += ["", "## Focus traps", ""]
    if traps:
        L.append("| rank | start_pos | end_pos | length | cycle |")
        L.append("|---|---|---|---|---|")
        for i, r in enumerate(traps, 1):
            L.append("| %d | %d | %d | %d | %s |"
                     % (i, r["start_pos"], r["end_pos"], r["length"],
                        _md_esc(" > ".join(r["ids"]))))
    else:
        L.append("_none_")
    L += ["", "## Skipped headings", ""]
    if skips:
        L.append("| rank | from_id | from_level | to_id | to_level"
                 " | skipped_levels |")
        L.append("|---|---|---|---|---|---|")
        for i, r in enumerate(skips, 1):
            L.append("| %d | %s | %d | %s | %d | %s |"
                     % (i, _md_esc(r["from_id"]), r["from_level"],
                        _md_esc(r["to_id"]), r["to_level"],
                        ", ".join(str(x) for x in r["skipped_levels"])))
    else:
        L.append("_none_")
    L += ["", "schema %s \u00b7 %d node rows" % (SCHEMA, census["nodes"])]
    return "\n".join(L) + "\n"


def run(payload, title=None):
    """Parse + verify; returns (envelope, markdown)."""
    title = title or DEFAULT_TITLE
    nodes, tab = _parse(payload)
    skips = _heading_skips(nodes)
    cycles = _traps(nodes, tab)
    traps = [r for r in cycles if r["trap"]]
    tab_set = set(tab)
    unreached = [n["id"] for n in nodes
                 if n["focusable"] and n["id"] not in tab_set]
    verdict = "PASS" if not traps and not skips else "FAIL"
    census = {
        "nodes": len(nodes),
        "headings": sum(1 for n in nodes if n["is_heading"]),
        "focusable": sum(1 for n in nodes if n["focusable"]),
        "tab_stops": len(tab),
        "unique_tab_stops": len(tab_set),
        "cycles": len(cycles),
        "traps": len(traps),
        "heading_skips": len(skips),
        "unreached_focusable": len(unreached),
        "escape_hatches": sum(1 for n in nodes if n["trap_escape"]),
    }
    md = _md(title, traps, skips, census, verdict)
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": census,
        "cycles": cycles,
        "traps": traps,
        "heading_skips": skips,
        "verdict": verdict,
        "markdown_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
    }
    return env, md


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="cua_focus_order_verifier.py",
        description="Focus-order path verifier (JSON->MD).")
    ap.add_argument("input", help="DOM tab-order JSON")
    ap.add_argument("--out", help="also write the MD report to this path")
    ap.add_argument("--json", action="store_true",
                    help="emit the JSON envelope instead of MD")
    ap.add_argument("--title", help="override the report title")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 on FAIL instead of 3")
    a = ap.parse_args(argv)
    try:
        with open(a.input, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        print("%s: bad_input" % PREFIX, file=sys.stderr)
        return 2
    try:
        env, md = run(text, title=a.title)
    except FovError as e:
        print("%s: %s" % (PREFIX, e.code), file=sys.stderr)
        return 2
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(md)
        print("%s: wrote %s (sha256 %s) verdict %s"
              % (PREFIX, a.out, env["markdown_sha256"][:12],
                 env["verdict"]), file=sys.stderr)
    if a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        sys.stdout.write(md)
    if a.fail_on_verdict and env["verdict"] == "FAIL":
        return 4
    return 0 if env["verdict"] == "PASS" else 3


if __name__ == "__main__":
    sys.exit(main())
