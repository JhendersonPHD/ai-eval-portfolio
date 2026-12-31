#!/usr/bin/env python3
"""W960: every <table> must sit inside an overflow-x scroll ancestor.

Structural (html.parser stack), not regex: a table is scroll-safe if
any open ancestor carries class `tw` or a *-wrap / *-scroll class, or
an inline style with overflow-x. A bare table overflows the viewport
on phones. Stdlib only. Exit 0 = all tables scroll-safe, 1 = drift.
"""
import argparse, sys
from html.parser import HTMLParser
from pathlib import Path

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}


def _scroll_safe(attrs):
    cls = dict(attrs).get("class", "")
    if "tw" in cls.split() or any("wrap" in c or "scroll" in c for c in cls.split()):
        return True
    return "overflow-x" in dict(attrs).get("style", "")


class _Scanner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []  # (tag, scroll_safe)
        self.bare = 0

    def handle_starttag(self, tag, attrs):
        if tag == "table" and not any(safe for _, safe in self.stack):
            self.bare += 1
        if tag not in VOID:
            self.stack.append((tag, _scroll_safe(attrs)))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


def check_page(text):
    """Return issue list: count of tables without a scroll ancestor."""
    scanner = _Scanner()
    scanner.feed(text)
    return [f"{scanner.bare} table(s) without overflow-x scroll ancestor"] if scanner.bare else []


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root) / "site"
    rc = 0
    for p in sorted(root.rglob("*.html")):
        issues = check_page(p.read_text(encoding="utf-8", errors="ignore"))
        if issues:
            print("DRIFT " + str(p.relative_to(root)) + ": " + "; ".join(issues))
            rc = 1
    print("checked", len(list(root.rglob("*.html"))), "pages")
    return rc


if __name__ == "__main__":
    sys.exit(main())
