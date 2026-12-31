#!/usr/bin/env python3
"""W811: exec-summary class + keyboard-focusable .tw wrappers + wrap bare tables.

Idempotent. Only touches pages linking style.css. Bare tables = no <div>
ancestor (parent is main/section/article/body). .tw wrappers gain
tabindex/role/aria-label so keyboard users can scroll wide tables.
"""
import glob, re, sys
from html.parser import HTMLParser
from pathlib import Path

VOID = {"br", "img", "hr", "input", "meta", "link", "source", "col", "wbr"}

class Bare(HTMLParser):
    def __init__(self, text):
        super().__init__(); self.text = text; self.stack = []; self.ranges = []
    def handle_starttag(self, tag, attrs):
        if tag == "table" and not any(s == "div" for s, _ in self.stack):
            line, col = self.getpos()
            self.ranges.append((self.text.rfind("\n", 0, self._abs(line, col)) + 1, self._abs(line, col)))
        if tag not in VOID: self.stack.append((tag, dict(attrs)))
    def handle_startendtag(self, tag, attrs): pass
    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag: del self.stack[i:]; break
    def _abs(self, line, col):
        lines = self.text.splitlines(keepends=True)
        return sum(len(l) for l in lines[:line - 1]) + col

TW_RULES = (".tw{overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:thin;"
            "overscroll-behavior-x:contain;margin:16px 0}"
            ".tw:focus-visible{outline:2px solid #58a6ff;outline-offset:2px}"
            ".tw table{min-width:min(480px,100%)}.tw thead th{position:sticky;top:0;z-index:1}")

def transform(path: Path) -> int:
    t = path.read_text(encoding="utf-8", errors="ignore")
    if "<table" not in t and 'aria-labelledby="exec"' not in t: return 0
    orig = t
    # 1. exec-summary class on <section aria-labelledby="exec">
    t = re.sub(r'<section aria-labelledby="exec"(?![^>]*class=)',
               '<section class="exec-summary" aria-labelledby="exec"', t)
    # 2. focusable .tw wrappers
    t = re.sub(r'<div class="tw"(?![^>]*tabindex=)',
               '<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table"', t)
    # 3. wrap bare tables (no div ancestor) — recompute after edits 1-2 (offsets shift only if added attrs before table; recompute on current t)
    p = Bare(t); p.feed(t)
    for start, _pos in reversed(p.ranges):
        # find matching </table> from start
        end = t.find("</table>", start)
        if end == -1: continue
        end += len("</table>")
        t = t[:start] + '<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table">' + t[start:end] + "</div>" + t[end:]
    # 4. W813: inline-<style> pages get the same .tw scroll rules (style.css
    #    pages already carry them). Insert before the first </style>.
    if "<style>" in t and ".tw{" not in t:
        t = t.replace("</style>", TW_RULES + "</style>", 1)
    if t != orig:
        path.write_text(t, encoding="utf-8"); return 1
    return 0

def main():
    site = Path(__file__).resolve().parent.parent / "site"
    changed = [str(p) for p in sorted(glob.glob(str(site / "*.html"))) if transform(Path(p))]
    print(f"changed={len(changed)}")
    for c in changed: print(c)
    return 0

if __name__ == "__main__":
    sys.exit(main())
