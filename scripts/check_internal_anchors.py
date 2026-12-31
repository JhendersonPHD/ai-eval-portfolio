#!/usr/bin/env python3
"""Broken internal anchor check (Wave 384).

Every `href="#frag"` and `href="page.html[?query]#frag"` in site/**/*.html
must resolve to an `id` (or legacy `<a name>`) on the target page.
Query strings are stripped before file lookup; fragments are
percent-decoded. External / mailto: / tel: / data: hrefs are skipped.
Exit 0 clean, 1 broken, 2 usage. `--json` prints the report.
"""
from __future__ import annotations

import argparse, json, os, sys, urllib.parse
from html.parser import HTMLParser
from pathlib import Path

SKIP_SCHEMES = ("http://", "https://", "mailto:", "tel:", "data:", "//")


class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids: set[str] = set()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            self.ids.add(d["id"])
        if tag == "a" and "name" in d:
            self.ids.add(d["name"])
        if tag == "a" and d.get("href"):
            self.hrefs.append(d["href"])


def audit_site(site: Path) -> dict:
    pages: dict[Path, _Page] = {}
    for p in sorted(site.rglob("*.html")):
        parser = _Page()
        parser.feed(p.read_text(encoding="utf-8", errors="ignore"))
        pages[p] = parser
    broken = []
    for p, parser in pages.items():
        for href in parser.hrefs:
            if "#" not in href or href.startswith(SKIP_SCHEMES):
                continue
            target, frag = href.split("#", 1)
            if not frag:
                continue
            frag = urllib.parse.unquote(frag)
            target = target.split("?", 1)[0]
            tp = Path(os.path.normpath(p.parent / target)) if target else p
            if target and tp not in pages:
                broken.append({"page": str(p.relative_to(site)), "href": href,
                               "reason": "missing-file"})
            elif frag not in pages[tp].ids:
                broken.append({"page": str(p.relative_to(site)), "href": href,
                               "reason": "missing-id"})
    return {"pages": len(pages), "broken": broken, "clean": not broken}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    site = Path(args.root) / "site"
    if not site.is_dir():
        print(f"no site/ under {args.root}", file=sys.stderr)
        return 2
    report = audit_site(site)
    if args.json:
        print(json.dumps(report, indent=1))
    else:
        for b in report["broken"]:
            print(f"{b['page']}: {b['href']} ({b['reason']})")
        print(f"{report['pages']} pages, {len(report['broken'])} broken")
    return 0 if report["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
