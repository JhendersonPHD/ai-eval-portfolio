#!/usr/bin/env python3
"""Every exec summary carries a Next link (Wave 1011).

Distinct from W1008 (digit in first sentence) and W238 (link presence
on a subset): site-wide, every <section class="exec-summary"> must
contain an <a href> whose target exists relative to the page.
Stdlib only. Exit 0 clean, 1 issues.
"""
import argparse, re, sys
from pathlib import Path

EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)
HREF_RE = re.compile(r'<a\s+href="([^"]+)"', re.I)


def exec_link_issues(text: str, page: Path, root: Path) -> list[str]:
    out = []
    for m in EXEC_RE.finditer(text):
        hrefs = HREF_RE.findall(m.group(0))
        if not hrefs:
            out.append(f"{page}: exec summary has no link")
        for href in hrefs:
            if href.startswith(("#", "http://", "https://", "mailto:")):
                continue
            href = href.split("#", 1)[0]
            if not href:
                continue
            if not (page.parent / href).exists():
                out.append(f"{page}: exec link target missing: {href}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site")
    args = ap.parse_args(argv)
    root = Path(args.root)
    bad = 0
    for p in sorted(root.rglob("*.html")):
        for issue in exec_link_issues(p.read_text(encoding="utf-8", errors="ignore"), p, root):
            print(issue); bad += 1
    print(f"checked {len(list(root.rglob('*.html')))} file(s), {bad} issue(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
