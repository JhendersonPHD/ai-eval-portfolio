#!/usr/bin/env python3
"""Wave 296: every <table> must sit inside a horizontally scrollable
wrapper (div.tw / div.table-wrap / inline overflow-x) so wide tables
scroll on mobile instead of overflowing the viewport. Parser-based:
minified single-line pages defeat line-based checks."""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

WRAP_CLASS = re.compile(r"\b(tw|table-wrap|scroll-x)\b|scroll|wrap")

class _Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []  # (tag, is_wrap)
        self.bare = []   # line numbers of unwrapped <table>

    def _is_wrap(self, attrs):
        d = dict(attrs)
        cls = d.get("class", "")
        return bool(WRAP_CLASS.search(cls)) or "overflow-x" in d.get("style", "")

    def handle_starttag(self, tag, attrs):
        if tag == "table" and not any(w for _, w in self.stack):
            self.bare.append(self.getpos()[0])
        if tag not in ("meta", "link", "br", "hr", "img", "input"):
            self.stack.append((tag, self._is_wrap(attrs)))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


def check_page(text):
    p = _Tables()
    p.feed(text)
    return p.bare


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=Path(__file__).resolve().parents[1] / "site")
    ap.add_argument("--pages", nargs="*", default=None,
                    help="limit to these filenames (default: all *.html)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    files = sorted(root.glob("*.html"))
    if args.pages:
        files = [root / p for p in args.pages]
    results = {}
    for f in files:
        if f.exists():
            bare = check_page(f.read_text(encoding="utf-8", errors="ignore"))
            if bare:
                results[f.name] = bare
    if args.json:
        print(json.dumps(results, indent=1))
    else:
        for name, lines in results.items():
            print(f"BARE {name}: {len(lines)} table(s) at line(s) {lines}")
        print(f"checked {len(files)} page(s), {len(results)} with bare tables")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
