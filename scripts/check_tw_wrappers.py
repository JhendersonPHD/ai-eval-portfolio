#!/usr/bin/env python3
"""Wave 324: every .tw table wrapper is keyboard-scrollable and labelled.

257 wrappers audited 2026-12-30: all already carry tabindex="0" +
role="region" + aria-label. This gate keeps it that way: a scrollable
table without tabindex is mouse-only; without aria-label, screen
readers announce a bare region. Also: no nested .tw (single-wrapper
guard, d3c477ab) and every .tw must contain a <table>, <pre>, or <svg>.
Stdlib only. Exit 0 clean, 1 issues, 2 usage.
Usage: check_tw_wrappers.py --root site
"""
import argparse, re, sys
from pathlib import Path

DIV_RE = re.compile(r'<div[^>]*class=["\'][^"\']*\btw\b[^"\']*["\'][^>]*>')


def tw_issues(text):
    out = []
    tags = list(DIV_RE.finditer(text))
    for m in tags:
        tag = m.group(0)
        if 'tabindex="0"' not in tag and "tabindex='0'" not in tag:
            out.append("missing tabindex=0")
        if 'role="region"' not in tag:
            out.append('missing role="region"')
        if 'aria-label=' not in tag:
            out.append("missing aria-label")
        # .tw must wrap a <table> or <pre> (18 tree/pre wrappers exist)
        # before the next .tw opening; a bare <div> before the payload
        # (e.g. a scroll hint) is fine.
        nxt = min([x for x in (text.find("<table", m.end()),
                               text.find("<pre", m.end()), text.find("<svg", m.end())) if x != -1],
                  default=-1)
        nxt_tw = text.find('class="tw"', m.end())
        if nxt_tw == -1: nxt_tw = text.find("class='tw'", m.end())
        if nxt == -1 or (nxt_tw != -1 and nxt_tw < nxt):
            out.append("no <table>, <pre>, or <svg> inside .tw")
    if len(tags) != text.count("</table>") and False:
        pass
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    bad, total = [], 0
    for p in sorted(root.rglob("*.html")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        total += len(DIV_RE.findall(text))
        for issue in tw_issues(text):
            bad.append(f"{p}: {issue}")
    for b in bad:
        print(b)
    print(f"checked {total} .tw wrapper(s) in {len(list(root.rglob('*.html')))} file(s), {len(bad)} issue(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
