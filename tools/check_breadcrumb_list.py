#!/usr/bin/env python3
"""FT5 W362 — portfolio structured-data BreadcrumbList validator CLI (JSON -> MD).

Laws (schema l3-portfolio/breadcrumb-list/v1):
  M1 breadcrumb_missing          — the document carries no BreadcrumbList
                                  node; rich results cannot render a trail.
  M2 breadcrumb_multiple         — a second-or-later BreadcrumbList in one
                                  document; a page exposes one trail.
  P1 position_not_contiguous     — a ListItem's position != its document
                                  index + 1; Google reconstructs the order
                                  from position and drops gaps/duplicates.
  P2 position_missing            — a ListItem without a position.
  U1 item_url_not_https          — an item URL that does not start with
                                  https://; rich results want absolute
                                  https URLs.
  N1 name_missing                — a ListItem without a non-empty name;
                                  the trail segment is invisible.
Advisories (rc-neutral):
  A1 first_item_missing_url      — the first breadcrumb carries no item URL
                                  (a plain-text home is common but unlinked).
Census: breadcrumb_lists / elements / positions_present / https_items /
        names_present.
Exit codes: 0 clean (advisories allowed), 1 findings, 2 unreadable source.
Flags: --json (full result on stdout), --md (write
       reports/breadcrumb-list-audit.{md,json}), --quiet (suppress summary).
NO CLOCK — no timestamps in the output.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/breadcrumb-list/v1"


def _line_of_nth(text: str, needle: str, n: int) -> int:
    """1-based line holding the n-th (1-based) occurrence of needle; 0 if none."""
    count = 0
    for i, ln in enumerate(text.splitlines(), 1):
        count += ln.count(needle)
        if count >= n:
            return i
    return 0


def _find_lists(node, found):
    """Collect every dict whose @type (str or list) contains BreadcrumbList,
    in document order (dicts walked depth-first, values in insertion order)."""
    if isinstance(node, dict):
        t = node.get("@type")
        types = t if isinstance(t, list) else [t]
        if "BreadcrumbList" in types:
            found.append(node)
        for v in node.values():
            _find_lists(v, found)
    elif isinstance(node, list):
        for v in node:
            _find_lists(v, found)


def _item_url(el) -> str:
    """Item URL of a ListItem: str item, or dict item's @id/url."""
    item = el.get("item")
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        v = item.get("@id") or item.get("url")
        if isinstance(v, str):
            return v
    return ""


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in items:
        k = (it["law"], it["line"], it["detail"])
        if k not in seen:
            seen.add(k)
            out.append(it)
    out.sort(key=lambda it: (it["law"], it["line"], it["list"],
                             it["element"], it["detail"]))
    return out


def check(text: str) -> dict:
    doc = json.loads(text)

    lists = []
    _find_lists(doc, lists)

    findings = []
    advisories = []

    # --- M1 / M2: list presence -------------------------------------------
    if not lists:
        findings.append({
            "law": "breadcrumb_missing",
            "line": 0,
            "list": 0,
            "element": 0,
            "detail": ("document carries no BreadcrumbList node; rich "
                       "results cannot render a trail"),
        })
    for idx, _lst in enumerate(lists):
        if idx > 0:
            findings.append({
                "law": "breadcrumb_multiple",
                "line": _line_of_nth(text, '"BreadcrumbList"', idx + 1),
                "list": idx + 1,
                "element": 0,
                "detail": ("second-or-later BreadcrumbList; a page exposes "
                           "one trail"),
            })

    # --- P1 / P2 / U1 / N1 / A1: elements ----------------------------------
    positions_present = 0
    https_items = 0
    names_present = 0
    elements = 0
    for li, lst in enumerate(lists, 1):
        items = lst.get("itemListElement")
        if not isinstance(items, list):
            items = []
        for ei, el in enumerate(items, 1):
            if not isinstance(el, dict):
                continue
            elements += 1
            line = _line_of_nth(text, '"ListItem"', elements)

            pos = el.get("position")
            if pos is None:
                findings.append({
                    "law": "position_missing",
                    "line": line,
                    "list": li,
                    "element": ei,
                    "detail": ("ListItem has no position; expected %d for "
                               "its document order" % ei),
                })
            else:
                positions_present += 1
                if pos != ei:
                    findings.append({
                        "law": "position_not_contiguous",
                        "line": line,
                        "list": li,
                        "element": ei,
                        "detail": ("position %r at document index %d; "
                                   "positions must run 1..N contiguously"
                                   % (pos, ei)),
                    })

            url = _item_url(el)
            if url:
                if url.startswith("https://"):
                    https_items += 1
                else:
                    findings.append({
                        "law": "item_url_not_https",
                        "line": line,
                        "list": li,
                        "element": ei,
                        "detail": ('item URL "%s" does not start with '
                                   "https://; rich results want absolute "
                                   "https URLs" % url),
                    })

            name = el.get("name")
            if isinstance(name, str) and name.strip():
                names_present += 1
            else:
                findings.append({
                    "law": "name_missing",
                    "line": line,
                    "list": li,
                    "element": ei,
                    "detail": ("ListItem has no non-empty name; the trail "
                               "segment is invisible to users"),
                })

            if ei == 1 and not url:
                advisories.append({
                    "law": "first_item_missing_url",
                    "line": line,
                    "list": li,
                    "element": ei,
                    "detail": ("first breadcrumb carries no item URL; a "
                               "plain-text home is common but unlinked"),
                })

    findings = _dedup_sorted(findings)
    advisories = _dedup_sorted(advisories)

    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_code = {}
    for a in advisories:
        by_code[a["law"]] = by_code.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "census": {
            "breadcrumb_lists": len(lists),
            "elements": elements,
            "positions_present": positions_present,
            "https_items": https_items,
            "names_present": names_present,
        },
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_code": by_code,
        "rc": 1 if findings else 0,
    }


def render_md(result: dict, source: str) -> str:
    c = result["census"]
    out = [
        "# BreadcrumbList audit",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: breadcrumb_lists=%d, elements=%d, positions_present=%d, "
        "https_items=%d, names_present=%d"
        % (c["breadcrumb_lists"], c["elements"], c["positions_present"],
           c["https_items"], c["names_present"]),
        "",
        "## Findings (laws)",
        "",
    ]
    if result["findings"]:
        out.extend("- %s @ L%d list %d element %d: %s"
                   % (f["law"], f["line"], f["list"], f["element"],
                      f["detail"])
                   for f in result["findings"])
    else:
        out.append("- none")
    out.extend(["", "## Advisories (rc-neutral)", ""])
    if result["advisories"]:
        out.extend("- %s @ L%d list %d element %d: %s"
                   % (a["law"], a["line"], a["list"], a["element"],
                      a["detail"])
                   for a in result["advisories"])
    else:
        out.append("- none")
    out.append("")
    out.append("Verdict: %d finding(s), %d advisory(ies) - rc %d"
               % (len(result["findings"]), len(result["advisories"]),
                  result["rc"]))
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_breadcrumb_list.py",
        description="Validate BreadcrumbList JSON-LD: contiguous positions "
                    "and HTTPS item URLs (JSON -> MD).")
    ap.add_argument("json_file", help="JSON(-LD) document to audit")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/breadcrumb-list-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        text = Path(args.json_file).read_text(encoding="utf-8")
    except OSError as exc:
        print("check_breadcrumb_list: %s" % exc, file=sys.stderr)
        return 2
    try:
        json.loads(text)
    except ValueError as exc:
        print("check_breadcrumb_list: malformed JSON: %s" % exc,
              file=sys.stderr)
        return 2

    result = check(text)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "breadcrumb-list-audit.md").write_text(
            render_md(result, args.json_file), encoding="utf-8")
        (REPORTS_DIR / "breadcrumb-list-audit.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif not args.quiet:
        c = result["census"]
        print("lists=%d elements=%d positions=%d https=%d names=%d "
              "findings=%d advisories=%d"
              % (c["breadcrumb_lists"], c["elements"],
                 c["positions_present"], c["https_items"],
                 c["names_present"], len(result["findings"]),
                 len(result["advisories"])))
        for f in result["findings"][:40]:
            print("  %s @ L%d list %d element %d: %s"
                  % (f["law"], f["line"], f["list"], f["element"],
                     f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d list %d element %d: %s"
                  % (a["law"], a["line"], a["list"], a["element"],
                     a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
