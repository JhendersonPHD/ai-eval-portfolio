#!/usr/bin/env python3
"""ft7 Wave 396 — exec-summary evidence link + no bare tables.

Distinct from W394 (Bottom-line digit lead) and W387/W391 (scroll
wrapper attributes): on the 5 audit-90s pages, (1) every
exec-summary must link to at least one relative .html evidence page
(the claim is one click from its proof, not just asserted), and
(2) every <table> must be nested inside a scroll wrapper (class
containing ``tw`` or ending ``-table-wrap``/``-table-scroll``), so
mobile scroll is structural, not CSS-hope. Stdlib only.
Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
EXEC_RE = re.compile(r'<section class="exec-summary"[^>]*>(.*?)</section>', re.S)
LINK_RE = re.compile(r'href="([^"#][^"]*\.html)"')


class _TableNesting(HTMLParser):
    def __init__(self):
        super().__init__()
        self._div_stack = []
        self.bare = 0
        self.tables = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "div":
            cls = d.get("class", "")
            self._div_stack.append(
                "tw" in cls or cls.endswith(("-table-wrap", "-table-scroll")))
        elif tag == "table":
            self.tables += 1
            if not any(self._div_stack):
                self.bare += 1

    def handle_endtag(self, tag):
        if tag == "div" and self._div_stack:
            self._div_stack.pop()


def check_page(text: str) -> list[str]:
    issues = []
    m = EXEC_RE.search(text)
    if not m:
        issues.append("no <section class=exec-summary>")
    elif not LINK_RE.findall(m.group(1)):
        issues.append("exec-summary has no relative .html evidence link")
    parser = _TableNesting()
    parser.feed(text)
    if parser.bare:
        issues.append(f"{parser.bare} bare <table> outside a scroll wrapper")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"no such root: {root}", file=sys.stderr)
        return 2
    rc = 0
    for name in PAGES:
        p = root / "site" / name
        issues = check_page(p.read_text(encoding="utf-8")) if p.is_file() else ["page missing"]
        print(("OK  " if not issues else "DRIFT ") + f"site/{name}")
        for i in issues:
            print(f"  - {i}")
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
