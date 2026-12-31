#!/usr/bin/env python3
"""Wave 374: every outermost <table> in site/*.html must sit inside a
.tw scroll region (tabindex=0, role=region) so mobile tables scroll
horizontally instead of overflowing the viewport. Stdlib only."""
import re, sys
from pathlib import Path

TABLE_RE = re.compile(r"<table[\s>]|</table>")


ATTR = re.compile(r"""([\w-]+)\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""")


def _is_tw_region(tag):
    """True when the open tag is a `.tw` scroll region.

    The `tw` class is matched as a class *token*, not the literal substring
    `class="tw"`: a capped scrollport is written `class="tw max-h"` (W588),
    and the substring form reported every such table as bare even though it
    is wrapped. Same contract as the docstring: `.tw` + tabindex=0 +
    role=region.
    """
    attrs = {k: (a or b or c) for k, _q, a, b, c in ATTR.findall(tag)}
    classes = attrs.get("class", "").split()
    return ("tw" in classes and attrs.get("tabindex") == "0"
            and attrs.get("role") == "region")


def check(text):
    issues, depth = [], 0
    for m in TABLE_RE.finditer(text):
        if m.group(0).startswith("</"):
            depth -= 1
            continue
        if depth > 0:
            depth += 1
            continue
        depth = 1
        pre = text[max(0, m.start() - 400):m.start()].rstrip()
        last_tag = pre.rsplit("<", 1)[-1]
        if not _is_tw_region(last_tag):
            issues.append(f"bare <table> at offset {m.start()}")
    return issues


def main(argv=None):
    root = Path(argv[1]) if argv and len(argv) > 1 else Path(__file__).resolve().parents[1] / "site"
    bad = 0
    for p in sorted(Path(root).glob("*.html")):
        for i in check(p.read_text(encoding="utf-8")):
            print("DRIFT", p.name, i); bad += 1
    print("TABLE_SCROLL_OK" if not bad else f"TABLE_SCROLL_DRIFT {bad}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
