#!/usr/bin/env python3
"""Wave 451 — read-only target=_blank / rel=noopener checker.

Pure stdlib (html.parser). Every <a> / <area> with target="_blank"
(case-insensitive) must carry rel="noopener" or rel="noreferrer"
(noreferrer implies noopener, plus suppresses the Referer header).
A rel carrying both noopener and opener is a conflict: opener
re-creates the window.opener the noopener just severed.

Why: a new tab gets a live window.opener back to the origin page, so
the destination can navigate the originating tab (reverse tabnabbing).
Chrome 88+ implies noopener for _blank, but that default is not
universal — crawlers, older engines, and assistive tech read the
explicit rel. See WHATWG HTML, link type noopener:
https://html.spec.whatwg.org/multipage/links.html#link-type-noopener

Exit 0 clean / 1 findings / 2 read error.

  python3 tools/check_blank_rel_noopener.py [site_dir] [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path


class _BlankLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.issues: list[dict] = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("a", "area"):
            return
        d = dict(attrs)
        if (d.get("target") or "").strip().lower() != "_blank":
            return
        rel = set((d.get("rel") or "").lower().split())
        line = self.getpos()[0]
        if "noopener" in rel and "opener" in rel:
            self.issues.append({
                "line": line, "href": d.get("href", ""), "rel": d.get("rel", ""),
                "reason": "rel has both noopener and opener",
            })
        elif not rel & {"noopener", "noreferrer"}:
            self.issues.append({
                "line": line, "href": d.get("href", ""), "rel": d.get("rel", ""),
                "reason": "target=_blank without noopener or noreferrer",
            })


def check_text(text: str) -> list[dict]:
    """Issues for one HTML document, in document order."""
    parser = _BlankLinks()
    parser.feed(text)
    return parser.issues


def check_file(path: Path) -> list[dict]:
    issues = check_text(path.read_text(encoding="utf-8", errors="ignore"))
    return [{"file": path.name, **issue} for issue in issues]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("site_dir", nargs="?", default="site")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.site_dir)
    if not root.is_dir():
        print(f"read error: {root} is not a directory", file=sys.stderr)
        return 2
    pages = sorted(root.rglob("*.html"))
    if not pages:
        print(f"read error: no .html files under {root}", file=sys.stderr)
        return 2
    results: dict[str, list[dict]] = {}
    for page in pages:
        issues = check_file(page)
        if issues:
            results[page.relative_to(root).as_posix()] = issues
    if args.json:
        print(json.dumps(results, indent=1))
    else:
        for name, issues in results.items():
            for issue in issues:
                print(f"{name}:{issue['line']}: {issue['reason']} "
                      f"(href={issue['href']!r} rel={issue['rel']!r})")
        print(f"checked {len(pages)} page(s), {len(results)} with blank-rel issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
