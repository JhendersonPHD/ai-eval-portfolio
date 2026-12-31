#!/usr/bin/env python3
"""Wave 452 — JSON-LD required-key checker for core showcase pages.

Pure stdlib. Every <script type="application/ld+json"> block must parse,
carry @context, and every typed node must carry its type's required
keys with non-empty values. Distinct from tools/check_jsonld_required_keys.py
(W362: software-family + graph-reference laws) and tools/check_jsonld.py
(W263: block syntax) — this one is the per-type required-key census
across all types the site actually uses.

REQUIRED_KEYS (schema.org / Google rich-result requirements, only keys
the site's corpus can honestly satisfy — recommended keys stay advisory
in the W362 checker):
  Person/Organization/CollegeOrUniversity/CreativeWork/
  EducationalOccupationalCredential/SoftwareSourceCode: name
  WebSite: name, url
  WebApplication/SoftwareApplication/MobileApplication/
  DesktopApplication: name, applicationCategory
  VideoObject: name, uploadDate, contentUrl, thumbnailUrl, duration
  TechArticle/Article: headline, author
  FAQPage: mainEntity; Question: name, acceptedAnswer; Answer: text
  ItemList/BreadcrumbList: itemListElement; ListItem: position
  Offer: price, priceCurrency; AggregateRating: ratingValue, ratingCount

Exit 0 clean / 1 issues / 2 read error.

  python3 tools/check_jsonld_schema_keys.py site/index.html ...
  python3 tools/check_jsonld_schema_keys.py --root site [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

REQUIRED_KEYS = {
    "Person": ["name"],
    "Organization": ["name"],
    "CollegeOrUniversity": ["name"],
    "CreativeWork": ["name"],
    "EducationalOccupationalCredential": ["name"],
    "SoftwareSourceCode": ["name"],
    "WebSite": ["name", "url"],
    "WebApplication": ["name", "applicationCategory"],
    "SoftwareApplication": ["name", "applicationCategory"],
    "MobileApplication": ["name", "applicationCategory"],
    "DesktopApplication": ["name", "applicationCategory"],
    "VideoObject": ["name", "uploadDate", "contentUrl", "thumbnailUrl", "duration"],
    "TechArticle": ["headline", "author"],
    "Article": ["headline", "author"],
    "FAQPage": ["mainEntity"],
    "Question": ["name", "acceptedAnswer"],
    "Answer": ["text"],
    "ItemList": ["itemListElement"],
    "BreadcrumbList": ["itemListElement"],
    "ListItem": ["position"],
    "Offer": ["price", "priceCurrency"],
    "AggregateRating": ["ratingValue", "ratingCount"],
}


class _LdCollector(HTMLParser):
    """Collect (line, body) for each application/ld+json script block."""

    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[tuple[int, str]] = []
        self._capturing = False
        self._buf: list[str] = []
        self._line = 0

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type", "").lower() == "application/ld+json":
            self._capturing = True
            self._buf = []
            self._line = self.getpos()[0]

    def handle_data(self, data):
        if self._capturing:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._capturing:
            self.blocks.append((self._line, "".join(self._buf)))
            self._capturing = False


def _nonempty(v) -> bool:
    return v not in (None, "", [], {})


def _types_of(node):
    t = node.get("@type")
    if isinstance(t, str):
        return [t]
    if isinstance(t, list):
        return [x for x in t if isinstance(x, str)]
    return []


def _check_node(node, line, issues):
    for ty in _types_of(node):
        for key in REQUIRED_KEYS.get(ty, []):
            if not _nonempty(node.get(key)):
                issues.append({
                    "line": line, "type": ty, "key": key,
                    "reason": f"{ty} missing non-empty '{key}'",
                })


def _walk(node, line, issues):
    if isinstance(node, dict):
        if "@type" in node:
            _check_node(node, line, issues)
        for v in node.values():
            _walk(v, line, issues)
    elif isinstance(node, list):
        for v in node:
            _walk(v, line, issues)


def check_text(text: str) -> list[dict]:
    """Issues for one HTML document, in document order."""
    collector = _LdCollector()
    collector.feed(text)
    issues: list[dict] = []
    for line, body in collector.blocks:
        try:
            data = json.loads(body)
        except json.JSONDecodeError as exc:
            issues.append({"line": line, "type": "", "key": "",
                           "reason": f"invalid JSON: {exc.msg}"})
            continue
        roots = data if isinstance(data, list) else [data]
        for root in roots:
            if isinstance(root, dict) and "@context" not in root:
                issues.append({"line": line, "type": "", "key": "@context",
                               "reason": "block missing @context"})
            if isinstance(root, dict) and "@type" not in root and "@graph" not in root:
                issues.append({"line": line, "type": "", "key": "@type",
                               "reason": "top-level node missing @type"})
        _walk(data, line, issues)
    return issues


def check_file(path: Path) -> list[dict]:
    return [{"file": path.name, **issue}
            for issue in check_text(path.read_text(encoding="utf-8", errors="ignore"))]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", default=None, help="scan *.html recursively under this dir")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.root:
        root = Path(args.root)
        if not root.is_dir():
            print(f"read error: {root} is not a directory", file=sys.stderr)
            return 2
        pages = sorted(root.rglob("*.html"))
    else:
        pages = [Path(p) for p in args.paths]
    if not pages:
        print("read error: no pages given", file=sys.stderr)
        return 2
    results: dict[str, list[dict]] = {}
    for page in pages:
        if not page.is_file():
            print(f"read error: {page} not a file", file=sys.stderr)
            return 2
        issues = check_file(page)
        if issues:
            results[page.as_posix()] = issues
    if args.json:
        print(json.dumps(results, indent=1))
    else:
        for name, issues in results.items():
            for issue in issues:
                print(f"{name}:{issue['line']}: {issue['reason']}")
        print(f"checked {len(pages)} page(s), {len(results)} with JSON-LD key issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
