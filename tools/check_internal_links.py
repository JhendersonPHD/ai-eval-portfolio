#!/usr/bin/env python3
"""W1588 — read-only internal-link checker for site/*.html.

Pure stdlib (html.parser). For every href/src in every top-level
site/*.html page, relative targets must resolve to an existing file
under site/, and `#fragment` targets must name an id in the target
page. External (http/https), mailto:, tel:, data:, protocol-relative
and bare `#` links are skipped — no network, no clock.

Exit 0 clean / 1 findings / 2 read error.

  python3 tools/check_internal_links.py [site_dir] [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SKIP_SCHEMES = ("http", "https", "mailto", "tel", "data", "javascript")


class _Refs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if d.get("id"):
            self.ids.add(d["id"])
        for key in ("href", "src"):
            if d.get(key):
                self.refs.append(d[key])


def _parse(path: Path) -> _Refs:
    parser = _Refs()
    parser.feed(path.read_text(encoding="utf-8", errors="ignore"))
    return parser


def check(site_dir: Path) -> list[dict]:
    pages = sorted(site_dir.glob("*.html"))
    if not pages:
        raise FileNotFoundError(f"no *.html under {site_dir}")
    parsed: dict[Path, _Refs] = {}
    findings: list[dict] = []
    for page in pages:
        parsed[page] = _parse(page)
        for ref in parsed[page].refs:
            split = urlsplit(ref)
            if split.scheme in SKIP_SCHEMES or ref.startswith("//") or not split.path:
                continue
            target = (page.parent / unquote(split.path)).resolve()
            if target.is_dir():
                continue
            if not target.is_file():
                findings.append({"page": page.name, "ref": ref, "kind": "missing-file"})
            elif split.fragment and target.suffix == ".html" and split.fragment not in _parse(target).ids:
                findings.append({"page": page.name, "ref": ref, "kind": "missing-anchor"})
    return sorted(findings, key=lambda f: (f["page"], f["ref"], f["kind"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("site_dir", nargs="?", default="site",
                    help="directory of HTML pages (default: site)")
    ap.add_argument("--json", action="store_true", help="emit JSON report")
    args = ap.parse_args(argv)
    try:
        findings = check(Path(args.site_dir))
    except OSError as exc:
        print(f"check_internal_links: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"site_dir": str(args.site_dir),
                          "findings": findings}, indent=2))
    else:
        for f in findings:
            print(f"{f['page']}: {f['kind']}: {f['ref']}")
        print(f"{len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
