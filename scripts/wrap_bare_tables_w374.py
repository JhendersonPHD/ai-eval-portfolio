#!/usr/bin/env python3
"""Wave 374: wrap every outermost <table> in site/*.html in a .tw
scroll region (overflow-x:auto, keyboard-focusable) unless already
inside one. Depth guard skips inner tables. Stdlib only."""
import re, sys
from pathlib import Path

OPEN = '<div class="tw" tabindex="0" role="region" aria-label="Table, scroll horizontally on small screens">'
TABLE_RE = re.compile(r"<table[\s>]|</table>")


def wrap(text):
    out, pos, depth, opened, changed = [], 0, 0, False, 0
    for m in TABLE_RE.finditer(text):
        if m.group(0).startswith("</"):
            depth -= 1
            if depth == 0 and opened:
                out.append(text[pos:m.end()])
                out.append("</div>")
                pos = m.end()
                opened = False
            continue
        if depth > 0:
            depth += 1
            continue
        depth = 1
        pre = text[pos:m.start()].rstrip()
        if 'class="tw"' in pre.rsplit("<", 1)[-1] and 'role="region"' in pre.rsplit("<", 1)[-1]:
            continue
        out.append(text[pos:m.start()])
        out.append(OPEN)
        pos = m.start()
        opened = True
        changed += 1
    out.append(text[pos:])
    return "".join(out), changed


def main(argv=None):
    root = Path(argv[1]) if argv and len(argv) > 1 else Path(__file__).resolve().parents[1] / "site"
    total = 0
    for p in sorted(Path(root).glob("*.html")):
        text = p.read_text(encoding="utf-8")
        new, n = wrap(text)
        if n:
            p.write_text(new, encoding="utf-8")
            total += n
            print(f"wrapped {n} in {p.name}")
    print(f"TOTAL wrapped {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
