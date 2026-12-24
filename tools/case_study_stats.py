#!/usr/bin/env python3
"""Fast stdlib CLI: word counts, headings, and link counts per case-study page.

Scans Markdown and HTML case-study pages and reports per page:
  - words        : visible text word count (HTML tags stripped)
  - headings     : h1-h6 (HTML) or # ATX headings (MD), with levels
  - outbound     : links to other hosts (http(s):// with different host,
                   mailto:, tel:)
  - internal     : same-site relative links, root-absolute links, and
                   pure fragment (#...) links

Usage:
  python3 tools/case_study_stats.py [--dir DIR ...] [--json] [--min-words N]

Defaults scan both ``case-studies/`` and ``site/case-studies/`` relative to
the repo root. Zero third-party dependencies.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DIRS = ("case-studies", "site/case-studies")

MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
MD_CODE_FENCE_RE = re.compile(r"^(```|~~~)")

EXTERNAL_SCHEME_RE = re.compile(r"^(https?|mailto|tel):", re.IGNORECASE)


class _LinkCollector(HTMLParser):
    """Collect <a href> values and heading structure from HTML."""

    HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.headings: list[tuple[int, str]] = []
        self.words: list[str] = []
        self._stack: list[tuple[int, list[str]]] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        elif tag in self.HEADINGS:
            self._stack.append((int(tag[1]), []))
        elif tag in ("p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5",
                     "h6", "section", "article", "blockquote"):
            self.words.append(" ")

    def handle_endtag(self, tag):
        if tag in self.HEADINGS and self._stack and self._stack[-1][0] == int(tag[1]):
            level, parts = self._stack.pop()
            text = " ".join("".join(parts).split())
            if text:
                self.headings.append((level, text))
        elif tag in ("p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6",
                     "section", "article", "blockquote"):
            self.words.append(" ")

    def handle_data(self, data):
        self.words.append(data)
        for level, parts in self._stack:
            parts.append(data)

    def word_count(self) -> int:
        return len("".join(self.words).split())


def analyze_html(text: str) -> dict:
    parser = _LinkCollector()
    parser.feed(text)
    return {
        "words": parser.word_count(),
        "headings": parser.headings,
        "links": parser.links,
    }


def analyze_markdown(text: str) -> dict:
    headings: list[tuple[int, str]] = []
    links: list[str] = []
    in_fence = False
    prose: list[str] = []
    for line in text.splitlines():
        if MD_CODE_FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = MD_HEADING_RE.match(line)
        if m:
            headings.append((len(m.group(1)), m.group(2)))
            prose.append(re.sub(r"^\s*#{1,6}\s+", "", line))
            continue
        prose.append(line)
    body = "\n".join(prose)
    body = re.sub(r"`[^`]*`", " ", body)  # strip inline code
    for m in MD_LINK_RE.finditer(body):
        links.append(m.group(1))
    # simpler: replace [text](url) with text, ![alt](url) with nothing
    visible = re.sub(r"!\[([^\]]*)\]\([^)]*\)", " ", body)
    visible = re.sub(r"\[([^\]]*)\]\([^)]*\)", r" \1 ", visible)
    return {"words": len(visible.split()), "headings": headings, "links": links}


def classify_links(links, current: Path) -> dict:
    """Split links into outbound (other host / mailto / tel) and internal."""
    outbound = internal = 0
    for href in links:
        href = href.strip()
        if not href:
            continue
        if href.startswith("#"):
            internal += 1
            continue
        if EXTERNAL_SCHEME_RE.match(href):
            if re.match(r"^https?://", href, re.IGNORECASE):
                host = re.sub(r"^https?://([^/@]*@)?", "", href, flags=re.IGNORECASE)
                host = re.split(r"[/?#]", host, 1)[0].lower()
                if host and host != "localhost":
                    outbound += 1
                    continue
            else:  # mailto:, tel:
                outbound += 1
                continue
        internal += 1  # relative or root-absolute same-site link
    return {"outbound": outbound, "internal": internal}


def analyze_file(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".html":
        result = analyze_html(text)
    else:
        result = analyze_markdown(text)
    counts = classify_links(result["links"], path)
    return {
        "file": str(path),
        "name": path.name,
        "words": result["words"],
        "heading_count": len(result["headings"]),
        "headings": [{"level": lvl, "text": txt} for lvl, txt in result["headings"]],
        "outbound_links": counts["outbound"],
        "internal_links": counts["internal"],
    }


def collect_pages(dirs) -> list[Path]:
    pages = []
    for d in dirs:
        root = Path(d)
        if not root.is_absolute():
            root = REPO_ROOT / root
        if not root.is_dir():
            print(f"warning: missing dir {root}", file=sys.stderr)
            continue
        pages.extend(sorted(p for p in root.rglob("*")
                            if p.suffix.lower() in (".md", ".html")))
    return pages


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", action="append", default=None,
                    help="directory to scan (repeatable; default: " +
                    ", ".join(DEFAULT_DIRS) + ")")
    ap.add_argument("--json", action="store_true", help="emit JSON array")
    ap.add_argument("--min-words", type=int, default=0,
                    help="skip pages with fewer than N words")
    args = ap.parse_args(argv)

    dirs = args.dir or DEFAULT_DIRS
    pages = collect_pages(dirs)
    rows = [analyze_file(p) for p in pages]
    if args.min_words:
        rows = [r for r in rows if r["words"] >= args.min_words]

    if args.json:
        json.dump(rows, sys.stdout, indent=1)
        sys.stdout.write("\n")
    else:
        print(f"{'page':<62} {'words':>6} {'head':>4} {'out':>4} {'int':>4}")
        for r in rows:
            print(f"{r['name']:<62} {r['words']:>6} {r['heading_count']:>4} "
                  f"{r['outbound_links']:>4} {r['internal_links']:>4}")
        tot_w = sum(r["words"] for r in rows)
        tot_h = sum(r["heading_count"] for r in rows)
        tot_o = sum(r["outbound_links"] for r in rows)
        tot_i = sum(r["internal_links"] for r in rows)
        print(f"{'TOTAL (' + str(len(rows)) + ' pages)':<62} "
              f"{tot_w:>6} {tot_h:>4} {tot_o:>4} {tot_i:>4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())