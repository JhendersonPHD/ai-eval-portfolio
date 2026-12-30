#!/usr/bin/env python3
"""check_long_table_scrollport_site_wide.py — W567 gate for the long-table
scrollport law across the WHOLE site: top-level pages, case-studies, lab pages.

Background. A `.tw` wrapper makes a wide table scroll sideways, and the sheets
pair it with `thead th{position:sticky;top:0}`. Sticky headers are inert until
the header has a box to stick INSIDE: on a phone a 16-row table just grows the
page, so the columns scroll off-screen and the header scrolls away with them.
W559 fixed the case-studies (`style.css:460` caps `.tw.max-h,.tw[data-long-table]`
at `max-height:min(480px,70vh)` with `overflow-y:auto`) and W560 extended the
tag sweep to style.css-linked top-level pages, explicitly deferring the eight
`*-lab.html` pages because "they ship their own stylesheet and never link
style.css" — capped "once those sheets gain a cap of their own".

W567 closes both halves of that deferral:

1. Each of the eight lab sheets now re-declares the law (`@media screen` cap +
   `@media print` uncap, appended after the sheet's existing print block so the
   uncap wins the cascade). Paper has no scrollbar: a capped overflow box
   prints its first screenful and silently drops the rest, so the print half is
   mandatory, not decorative.
   https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/overflow_value
   https://developer.mozilla.org/en-US/docs/Web/CSS/max-height
2. This gate enforces the pairing site-wide: every literal <table> with
   >= --min-rows (default 11) rows inside a `class="tw"` wrapper must carry
   `data-long-table="1"` on that wrapper, AND one stylesheet the page actually
   loads must define both the capped scrollport and its print uncap. A tag with
   no rule, or a rule with no tag, is a silent one-page regression.

Bare <table>s with no `.tw` wrapper are OUT of scope: they fall under the
`@media (max-width:640px){main table:not(.tw table){display:block;overflow-x:
auto;...}}` mobile fallback (style.css W218/W404 lineage) — a different defect
class, deliberately not a vertical scrollport.

Stdlib only. Exit 0 clean, 1 on violations, 2 on bad usage.

  python3 scripts/check_long_table_scrollport_site_wide.py [--root site]
      [--min-rows 11] [--json-out PATH]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

OPEN_TAG = re.compile(r'<div\b[^>]*\bclass="[^"]*\btw\b[^"]*"[^>]*>')
CAP_RE = re.compile(
    r"\.tw[^{}]*\[data-long-table\][^{}]*\{"
    r"[^}]*max-height:min\(480px,70vh\)[^}]*overflow-y:auto[^}]*\}")
UNCAP_RE = re.compile(
    r"\.tw[^{}]*\[data-long-table\][^{}]*\{"
    r"[^}]*max-height:none[^}]*overflow:visible[^}]*\}")
CSS_LINK = re.compile(r'<link\b[^>]*href="([^"]+\.css)"[^>]*>')
SCREEN_BLOCK = re.compile(r"@media screen\s*\{(.*?)\n?\}", re.S)
PRINT_BLOCK = re.compile(r"@media print\s*\{", re.S)


def wrappers_with_rows(html: str):
    """(open_tag, rows) for every .tw wrapper around a literal table."""
    out = []
    for m in OPEN_TAG.finditer(html):
        tbl = html.find("<table", m.end())
        if tbl == -1:
            continue
        end = html.find("</table>", tbl)
        if end == -1:
            continue
        rows = len(re.findall(r"<tr\b", html[tbl:end]))
        out.append((m.group(0), rows))
    return out


def sheet_bodies(css_text: str):
    """Bodies of every @media screen / @media print block (brace-balanced),
    plus the top-level text: a bare top-level cap rule is still a cap rule."""
    bodies = [css_text]
    depth = 0
    start = 0
    i = 0
    while i < len(css_text):
        ch = css_text[i]
        if ch == "{":
            if depth == 0:
                start = i + 1
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                bodies.append(css_text[start:i])
        i += 1
    return bodies


def sheet_has_law(css_text: str) -> bool:
    bodies = sheet_bodies(css_text)
    capped = any(CAP_RE.search(b) for b in bodies)
    # the uncap must live inside SOME @media print block, after the cap textually
    uncapped = False
    for m in PRINT_BLOCK.finditer(css_text):
        seg = css_text[m.end():]
        if UNCAP_RE.search(seg[:4000]):
            uncapped = True
    return capped and uncapped


def css_carriers(page: Path, site: Path):
    """(href, text) for every stylesheet the page actually loads. Hrefs are
    page-relative (case-studies pages use ../style.css); resolve against the
    page directory and refuse anything escaping the site root."""
    out = []
    for href in CSS_LINK.findall(page.read_text(encoding="utf-8")):
        target = (page.parent / href).resolve()
        try:
            target.relative_to(site.resolve())
        except ValueError:
            continue
        if target.is_file():
            out.append((href, target.read_text(encoding="utf-8")))
    return out


def scan(site: Path, min_rows: int):
    violations = []
    stats = {"pages": 0, "wrappers": 0, "long_wrappers": 0, "capped": 0,
             "pages_with_law": 0}
    law_cache = {}
    for page in sorted(site.rglob("*.html")):
        html = page.read_text(encoding="utf-8")
        stats["pages"] += 1
        ws = wrappers_with_rows(html)
        stats["wrappers"] += len(ws)
        longs = [(t, r) for t, r in ws if r >= min_rows]
        stats["long_wrappers"] += len(longs)
        if not longs:
            continue
        sheets = css_carriers(page, site)
        capped_here = False
        for href, text in sheets:
            if href not in law_cache:
                law_cache[href] = sheet_has_law(text)
            capped_here = capped_here or law_cache[href]
        if capped_here:
            stats["pages_with_law"] += 1
        for tag, rows in longs:
            if 'data-long-table="1"' not in tag:
                violations.append({
                    "page": str(page.relative_to(site)), "kind": "uncapped_wrapper",
                    "rows": rows, "detail": tag[:90]})
            elif not capped_here:
                violations.append({
                    "page": str(page.relative_to(site)),
                    "kind": "tag_without_rule", "rows": rows,
                    "detail": "no .tw[data-long-table] cap+print-uncap in: "
                              + ", ".join(h for h, _ in sheets)})
            else:
                stats["capped"] += 1
    return stats, violations


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default="site")
    ap.add_argument("--min-rows", type=int, default=11)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    site = Path(args.root)
    if not site.is_dir():
        print(f"not a directory: {site}", file=sys.stderr)
        return 2
    stats, violations = scan(site, args.min_rows)
    report = {"schema": "l3-portfolio/long-table-scrollport/v1",
              "min_rows": args.min_rows, "stats": stats,
              "violations": violations}
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n",
                                       encoding="utf-8")
    for v in violations:
        print(f"{v['kind']}: {v['page']} ({v['rows']} rows) {v['detail']}")
    print(f"long-table scrollport: pages={stats['pages']} "
          f"wrappers={stats['wrappers']} long={stats['long_wrappers']} "
          f"capped_ok={stats['capped']} pages_with_law={stats['pages_with_law']} "
          f"violations={len(violations)}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
