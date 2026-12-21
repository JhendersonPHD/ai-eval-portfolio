#!/usr/bin/env python3
"""Citation & external-link extractor CLI — HTML pages -> Markdown grouped by domain.

Wave 311 (et6_l7_repo_hygiene_and_tests). Pure stdlib (html.parser,
urllib.parse, argparse, hashlib, glob). Collects external HTTPS citation
URLs from <a href> across target HTML pages and groups them by domain in
deterministic Markdown.

Search citation (search_hub --mode web, 2026-12-21, wall 6.16s):
- https://stackoverflow.com/questions/9694769/how-to-use-pythons-htmlparser-to-extract-specific-links
  (HTMLParser handle_starttag attrs pattern for link extraction)

Contract (SCHEMA = "l3-portfolio/citation-links-md/v1"):

  extract(html) -> list[str]
    <a href> values only (tag+attr names case-insensitive via HTMLParser);
    value stripped; kept iff it startswith "https://" (case-insensitive);
    http/mailto/relative/#/javascript skipped; entity-unescaped by parser.

  compute(pages: dict[str, str]) -> dict
    pages: {page_name: html_text}. domain = urlsplit(url).hostname
    (lowercased, port + userinfo stripped; None-host skipped). Per-domain
    sorted unique URLs (first-wins dedupe ACROSS pages). Result:
    {"domains": {dom: [urls]}, "n_pages", "n_domains", "n_urls",
     "violations": []}. Domain display order: (-unique-url-count, name).

  render_md(result, title=None) -> str
    title law: default "Citation Links". H1 = "# <title> — <n> page(s)"
    (singular law). Sections "## <domain> (<count>)" + "- <url>" bullets in
    display order. Footer "_Total: <D> domains, <U> URLs across <P>
    page(s)._". Zero URLs -> "_No external citations found._" (no sections).

  main(argv) -> int: 0 ok, 1 zero readable pages, 2 zero external URLs.
    Inputs: positional HTML files + --root DIR (adds sorted DIR/*.html,
    top-level only, w305 convention); pages ALWAYS sorted by page name.
    Unreadable file -> violation {page, kind: "unreadable", detail} and
    skip (rc 1 only when no page survives).
    Flags: --title STR, --out PATH (md to file; stdout empty),
    --report (stderr JSON {schema, n_pages, n_domains, n_urls,
    violations, md_sha256}). Bytes deterministic.
"""
import argparse
import hashlib
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/citation-links-md/v1"
DEFAULT_TITLE = "Citation Links"


class _LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        for key, val in attrs:
            if key == "href" and val:
                s = val.strip()
                if s.lower().startswith("https://"):
                    self.urls.append(s)


def extract(html):
    """External https <a href> values, in document order (dupes kept)."""
    p = _LinkParser()
    p.feed(html)
    p.close()
    return p.urls


def compute(pages):
    """Group external https URLs by domain; sorted, deduped across pages."""
    domains = {}
    for _name in sorted(pages):
        for url in extract(pages[_name]):
            host = urlsplit(url).hostname
            if not host:
                continue
            bucket = domains.setdefault(host, [])
            if url not in bucket:
                bucket.append(url)
    for bucket in domains.values():
        bucket.sort()
    n_urls = sum(len(b) for b in domains.values())
    return {"domains": domains,
            "n_pages": len(pages),
            "n_domains": len(domains),
            "n_urls": n_urls,
            "violations": []}


def _domain_order(domains):
    return sorted(domains.items(), key=lambda kv: (-len(kv[1]), kv[0]))


def _plural(n, word):
    return f"{n} {word}" + ("s" if n != 1 else "")


def render_md(result, title=None):
    """Deterministic Markdown citation report."""
    title = title or DEFAULT_TITLE
    lines = [f"# {title} — {_plural(result['n_pages'], 'page')}", ""]
    if result["n_urls"] == 0:
        lines.append("_No external citations found._")
        return "\n".join(lines) + "\n"
    for dom, urls in _domain_order(result["domains"]):
        lines.append(f"## {dom} ({len(urls)})")
        lines.append("")
        for url in urls:
            lines.append(f"- {url}")
        lines.append("")
    lines.append(f"_Total: {result['n_domains']} domains, "
                 f"{result['n_urls']} URLs across "
                 f"{_plural(result['n_pages'], 'page')}._")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", metavar="HTML",
                    help="HTML pages to scan")
    ap.add_argument("--root", metavar="DIR",
                    help="also scan sorted DIR/*.html (top-level only)")
    ap.add_argument("--title", metavar="STR", help="report title override")
    ap.add_argument("--out", metavar="PATH", help="write Markdown to file")
    ap.add_argument("--report", action="store_true",
                    help="stderr JSON {schema, n_pages, n_domains, n_urls, "
                         "violations, md_sha256}")
    args = ap.parse_args(argv)

    paths = []
    if args.root:
        root = Path(args.root)
        if not root.is_dir():
            print(f"bad input: --root not a directory: {args.root}",
                  file=sys.stderr)
            return 1
        paths.extend(sorted(root.glob("*.html")))
    paths.extend(Path(f) for f in args.files)

    pages = {}
    violations = []
    for p in paths:
        try:
            pages[p.name] = p.read_text(encoding="utf-8")
        except OSError as exc:
            violations.append({"page": p.name, "kind": "unreadable",
                               "detail": str(exc)})
    if not pages:
        print("bad input: zero readable HTML pages", file=sys.stderr)
        return 1

    result = compute(pages)
    result["violations"] = violations
    md = render_md(result, args.title)

    if args.report:
        report = {"schema": SCHEMA,
                  "n_pages": result["n_pages"],
                  "n_domains": result["n_domains"],
                  "n_urls": result["n_urls"],
                  "violations": len(violations),
                  "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest()}
        print(json.dumps(report, sort_keys=True), file=sys.stderr)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    else:
        sys.stdout.write(md)
    return 2 if result["n_urls"] == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
