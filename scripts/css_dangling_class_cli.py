#!/usr/bin/env python3
"""css_dangling_class_cli.py — REVERSE unused-CSS reporter: markup classes that
NO stylesheet defines (W486). Schema: l3-portfolio/css-dangling-class/v1.

THE GAP (measured, not implied): scripts/css_unused_selector_cli.py (W478)
owns forward dead weight — for every DEFINED class, what evidence keeps it
alive (U1-U6). Its main loop is ``for cls in sorted(defs)`` so a class that
markup USES but nothing DEFINES never enters the loop: structurally invisible.
check_css_usage.py is the same corpus, forward only. The reverse axis
(undefined/typo'd class tokens in HTML) is what editor tooling surfaces
(ultimate-css, aidp-style-analyzer, Eclipse CSS validator) and this lane's
130 scripts did not: live on site/ there are 38 used-undefined tokens,
including `rifpm-celltd` used 112 times while `.rifpm-cell` IS defined — a
typo no forward tool can ever see.

SCAN MODEL: usage = ``class="..."`` tokens in page markup, <script> bodies
excluded (JS template strings are not markup evidence). definitions = every
``.cls`` in every ``*.css`` under the roots (comments stripped), plus
per-page inline ``<style>`` blocks — an inline style applies ONLY to its own
page, and that scoping is exactly what D3 catches.

LAWS (advisories never change rc unless --strict-advisories):
  D1 dangling_class   ERROR     used, defined nowhere, no JS-literal evidence,
                                no --allow regex match.
  D2 js_hook_only     ADVISORY  not in CSS but present in a JS string literal
                                -> behavioural hook, usually intentional.
  D3 cross_page_inline ADVISORY defined ONLY in another page's inline
                                <style> -> leaks by accident; a missing <link>.
  near_miss           INFO      every row carries the closest defined class
                                (bounded levenshtein <=2) — typo attribution.

Exit: 0 clean, 1 errors (or advisories with --strict-advisories), 2 InputLaw
(bad root / zero pages / bad --allow regex). Deterministic: sorted roots/
pages/tokens, zero clock, zero RNG. stdlib html.parser for <script>/<style>
boundaries (plain subclass + super().__init__, per the W484 lesson).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/css-dangling-class/v1"
CLS_DEF = re.compile(r"\.(-?[A-Za-z_][-\w]*)")
COMMENT = re.compile(r"/\*.*?\*/", re.S)


def lev(a: str, b: str, cap: int = 2) -> int:
    """Bounded Levenshtein; returns cap+1 once proven farther than cap."""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        best = cur[0]
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            best = min(best, cur[j])
        if best > cap:
            return cap + 1
        prev = cur
    return prev[len(b)]


def near_miss(cls: str, defined: set) -> str | None:
    """Closest defined class within edit distance 2 (ties broken by longest
    shared prefix, then lexicographic) — the actionable typo hint."""
    cands = [d for d in sorted(defined) if lev(cls, d) <= 2]
    if not cands:
        return None
    bestd = min(lev(cls, d) for d in cands)
    tied = sorted((d for d in cands if lev(cls, d) == bestd),
                  key=lambda d: (-_prefix_len(cls, d), d))
    return tied[0]


def _prefix_len(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


class _Blocks(HTMLParser):
    """One pass: markup class= tokens (outside <script>) + inline style defs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.used: list[str] = []
        self.style_defs: set[str] = set()
        self.js_blocks: list[str] = []
        self._script = 0
        self._style = 0
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and not a.get("src"):
            self._script += 1
        elif tag == "style":
            self._style += 1
            self._buf = []
        if not self._script and a.get("class"):
            self.used.extend(a["class"].split())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)   # self-closing <style/> defines nothing open
        if tag == "style" and self._style:
            self._style -= 1
            self.style_defs |= set(CLS_DEF.findall(COMMENT.sub("", "".join(self._buf))))

    def handle_endtag(self, tag):
        if tag == "script" and self._script:
            self._script -= 1
        elif tag == "style" and self._style:
            self._style -= 1
            self.style_defs |= set(CLS_DEF.findall(COMMENT.sub("", "".join(self._buf))))

    def handle_data(self, data):
        if self._script:
            self.js_blocks.append(data)
        elif self._style:
            self._buf.append(data)


def js_literal_classes(blocks) -> set:
    """Evidence: `.cls` selector strings in a literal, plus bare tokens inside
    class-mutating calls (classList.add/remove/toggle/contains, className =/+=,
    setAttribute('class', …)) — the W478 context law, inverted."""
    out: set[str] = set()
    ctx = (r"classList\s*\.\s*(?:add|remove|toggle|contains)\s*\(([^)]{1,300})\)"
           r"|className\s*\+?=\s*([^;\n]{1,300})"
           r"|setAttribute\s*\(\s*['\"]class['\"]\s*,\s*([^)]{1,300})\)")
    for blk in blocks:
        for lit in re.finditer(r"['\"`]([^'\"`\n]{1,200})['\"`]", blk):
            out.update(CLS_DEF.findall(lit.group(1)))
        for c in re.finditer(ctx, blk):
            for lit in re.finditer(r"['\"`]([^'\"`\n]{1,200})['\"`]",
                                   c.group(1) or c.group(2) or c.group(3) or ""):
                out.update(lit.group(1).split())
    return out


def audit(roots: list[str], base: Path, allows: list) -> dict:
    css_defs: set[str] = set()
    pages: list[tuple[str, Path]] = []
    for root in roots:
        d = base / root
        if not d.is_dir():
            raise InputLaw(f"root is not a directory: {root}")
        for f in sorted(d.rglob("*.css")):
            css_defs |= set(CLS_DEF.findall(
                COMMENT.sub("", f.read_text(encoding="utf-8", errors="replace"))))
        pages += [(f.relative_to(base).as_posix(), f)
                  for f in sorted(d.rglob("*.html"))]
    if not pages:
        raise InputLaw("zero .html pages under the given roots")

    inline_defs: dict[str, set] = {}
    used_by_page: dict[str, dict] = {}
    js_all: set[str] = set()
    for page, f in pages:
        b = _Blocks()
        b.feed(f.read_text(encoding="utf-8", errors="replace"))
        b.close()
        inline_defs[page] = b.style_defs
        counts: dict[str, int] = {}
        for cls in b.used:
            counts[cls] = counts.get(cls, 0) + 1
        used_by_page[page] = counts
        js_all |= js_literal_classes(b.js_blocks)

    findings: list[dict] = []
    law_counts: dict[str, int] = {}
    fail_pages = 0
    used_total = set()
    all_defs = css_defs | set().union(*inline_defs.values())
    for page in sorted(used_by_page):
        counts = used_by_page[page]
        page_bad = False
        for cls in sorted(counts):
            used_total.add(cls)
            if any(p.search(cls) for p in allows):
                continue
            if cls in css_defs or cls in inline_defs[page]:
                continue
            other = [o for o in inline_defs if cls in inline_defs[o] and o != page]
            if cls in js_all:
                law = "D2"
            elif other:
                law = "D3"
            else:
                law = "D1"
                page_bad = True
            law_counts[law] = law_counts.get(law, 0) + 1
            if law == "D1":
                detail = ("no .css, no inline <style> on this page, and no "
                          "JS string literal references it")
            elif law == "D2":
                detail = ("defined in CSS nowhere but a JS string literal "
                          "uses it — behavioural hook, not styling")
            else:
                detail = ("defined only in another page's inline <style> "
                          f"({other[0]})")
            findings.append({
                "law": law,
                "kind": "error" if law == "D1" else "advisory",
                "page": page, "count": counts[cls], "class": cls,
                "near_miss": near_miss(cls, all_defs),
                "cross_page": (other[0] if law == "D3" else None),
                "detail": detail})
        if page_bad:
            fail_pages += 1
    return {
        "schema": SCHEMA,
        "summary": {
            "pages": len(pages), "fail": fail_pages,
            "pass": len(pages) - fail_pages,
            "css_defined_classes": len(css_defs),
            "used_classes": len(used_total),
            "undefined_classes": len({r["class"] for r in findings}),
            "counts": law_counts,
        },
        "findings": findings,
    }


class InputLaw(Exception):
    pass


def to_md(rep: dict) -> str:
    s = rep["summary"]
    out = ["# Dangling CSS class audit", "",
           f"pages {s['pages']} · fail {s['fail']} · pass {s['pass']} · "
           f"css-defined {s['css_defined_classes']} · used {s['used_classes']} · "
           + " ".join(f"{k}={v}" for k, v in sorted(s["counts"].items())), "",
           "| law | class | uses | page | near miss |",
           "|---|---|---:|---|---|"]
    for r in rep["findings"]:
        nm = f".{r['near_miss']}" if r["near_miss"] else "—"
        out.append(f"| {r['law']} | `{r['class']}` | {r['count']} | "
                   f"{r['page']} | {nm} |")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="dangling CSS class reporter")
    ap.add_argument("--repo", default=".", type=Path)
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--allow", action="append", default=[],
                    help="regex safelist for known dynamic/utility classes")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--md-out", type=Path, default=None)
    args = ap.parse_args(argv)
    try:
        allows = [re.compile(p) for p in args.allow]
    except re.error as e:
        print(f"InputLaw: bad --allow regex: {e}", file=sys.stderr)
        return 2
    try:
        rep = audit(args.root or ["site"], args.repo, allows)
    except InputLaw as e:
        print(f"InputLaw: {e}", file=sys.stderr)
        return 2
    errs = [r for r in rep["findings"] if r["kind"] == "error"]
    advs = [r for r in rep["findings"] if r["kind"] == "advisory"]
    rc = 1 if errs or (args.strict_advisories and advs) else 0
    if args.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    else:
        s = rep["summary"]
        print(f"css-dangling-class: {s['pages']} page(s), {len(errs)} D1, "
              f"{len(advs)} advisory, rc={rc}")
    if args.json_out:
        args.json_out.write_text(json.dumps(rep, indent=1, sort_keys=True),
                                 encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(to_md(rep), encoding="utf-8")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
