#!/usr/bin/env python3
"""Case link graph: internal cross-link adjacency over MD/HTML pages.

Scans a directory for ``.md``/``.html``/``.htm`` pages, extracts internal
links (Markdown ``[text](target)`` and HTML ``href``), resolves them relative
to each source page, and builds the adjacency graph. Findings: ``broken``
(target page not in the scanned set), ``orphan`` (page with no inbound links
from another page; ``--root`` pages, default ``index.html``/``index.md``,
are exempt). External, ``mailto:``/``tel:``/``data:`` and bare ``#fragment``
links are skipped; self-links do not count as inbound. ``--json`` prints
findings + adjacency + summary. Exit 0 clean, 1 findings, 2 bad input.
Stdlib only.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/case-link-graph/v1"
_PAGE_SUFFIXES = {".md", ".markdown", ".html", ".htm"}
_MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_SKIP_SCHEMES = ("http", "https", "mailto", "tel", "data", "javascript", "ftp")


class InputError(ValueError):
    pass


class _HrefParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href")
        if href:
            self.hrefs.append(href)


def _extract_links(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".html", ".htm"):
        parser = _HrefParser()
        parser.feed(text)
        return parser.hrefs
    return _MD_LINK.findall(text)


def _resolve(source, href):
    """Normalized target path relative to the scan root, or None if external."""
    href = href.strip()
    if not href or href.startswith("#"):
        return None
    parts = urlsplit(href)
    if parts.scheme.lower() in _SKIP_SCHEMES or href.startswith("//"):
        return None
    target = unquote(parts.path)
    if not target:
        return None
    resolved = (source.parent / target).resolve()
    try:
        return resolved.relative_to(_ROOT).as_posix()
    except ValueError:
        return None


_ROOT = None


def build_graph(root, roots=("index.html", "index.md")):
    """Return (findings, adjacency, summary) for the page set under root."""
    global _ROOT
    _ROOT = root.resolve()
    pages = sorted(p for p in _ROOT.rglob("*")
                   if p.is_file() and p.suffix.lower() in _PAGE_SUFFIXES
                   and ".git" not in p.parts)
    if not pages:
        raise InputError(f"no .md/.html pages under {root}")
    page_set = {p.relative_to(_ROOT).as_posix() for p in pages}
    adjacency = {name: set() for name in page_set}
    findings = []
    for page in pages:
        name = page.relative_to(_ROOT).as_posix()
        for href in _extract_links(page):
            target = _resolve(page, href)
            if target is None or target == name:
                continue
            if target not in page_set:
                findings.append({"page": name, "kind": "broken", "target": target,
                                 "detail": f"links to missing page {target}"})
            else:
                adjacency[name].add(target)
    indegree = {name: 0 for name in page_set}
    for targets in adjacency.values():
        for target in targets:
            indegree[target] += 1
    root_names = {r for r in roots if r in page_set}
    for name in sorted(page_set):
        if indegree[name] == 0 and name not in root_names:
            findings.append({"page": name, "kind": "orphan", "target": None,
                             "detail": "no inbound links from other pages"})
    findings.sort(key=lambda f: (f["page"], f["kind"], f["target"] or ""))
    summary = {"schema": SCHEMA, "pages": len(page_set), "edges": sum(len(v) for v in adjacency.values()),
               "findings": len(findings), "clean": not findings}
    return findings, {k: sorted(v) for k, v in sorted(adjacency.items())}, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="directory of .md/.html pages")
    ap.add_argument("--root", action="append", default=None,
                    help="orphan-exempt page (repeatable; default index.html, index.md)")
    ap.add_argument("--json", action="store_true", help="print findings + adjacency + summary as JSON")
    ap.add_argument("--out", help="write output to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        root = Path(args.input)
        if not root.is_dir():
            raise InputError(f"not a directory: {args.input}")
        findings, adjacency, summary = build_graph(root, roots=tuple(args.root or ("index.html", "index.md")))
    except (InputError, OSError) as exc:
        print(f"case_link_graph: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"findings": findings, "adjacency": adjacency, **summary}, indent=2) + "\n"
    else:
        lines = [f"{f['page']}: [{f['kind']}] {f['detail']}" for f in findings]
        lines.append(f"{summary['findings']} findings over {summary['pages']} pages, "
                     f"{summary['edges']} edges")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
