#!/usr/bin/env python3
"""build_toc_nav.py — accessible HTML table-of-contents sidebar snippet builder CLI (HTML -> HTML).

Extracts H2/H3 headings from an article HTML file and renders a WCAG nav
landmark snippet: ``<nav aria-labelledby=…>`` naming a visible ``Contents``
heading + a nested ``<ul>/<li>`` tree (et6 wave 314; WebAIM labelledby
pattern + nvaccess/nvda#7823 cited via search_hub).

Laws:
- Extraction law: stdlib ``html.parser.HTMLParser``; ONLY ``<h2>``/``<h3>``
  start/end tags produce entries (tag case-insensitive); ``<h1>``/``<h4>``+
  ignored; heading ATTRIBUTES ignored (slug derives from TEXT); inline/void
  tags inside a heading contribute their text
  (``<h3>Dataset <code>GSM8K</code></h3>`` -> ``Dataset GSM8K``); entities
  decoded by the parser, re-escaped on render.
- Slug law: ``re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')``; empty
  result -> violation ``empty_slug`` + fallback ``section-<1-based index>``;
  collisions get ``-2``/``-3`` suffixes (first-wins, w307 law).
- Hierarchy law: an ``<h3>`` nests under the most recent ``<h2>`` (consecutive
  h3s share ONE nested ``<ul>``); an h3 with no preceding rendered ``<h2>``
  entry (an empty, skipped h2 does NOT count as a parent) is ``orphan_h3``
  (violation) and renders top-level.
- Landmark law: line 1 ``<nav class="toc" aria-labelledby="toc-heading">``
  naming ``<h2 class="toc-heading" id="toc-heading">Contents</h2>``; element
  order nav > h2 > ul > li; 2-space indent per depth; a childless h2
  ``<li>`` is ONE self-closed line; a parent ``<li>`` with children stays
  open across its nested ``<ul>``; trailing newline.
- Escape law: ``html.escape(value, quote=True)`` on title + heading text.
- rc laws: 0 clean; 1 unreadable article; 2 missing arg or no H2/H3 found.
- ``--out FILE`` writes the snippet (else stdout); ``--title`` overrides the
  nav heading text; ``--report`` prints a stderr JSON
  ``{schema: l3-portfolio/toc-nav-html/v1, n_headings, n_h2, n_h3,
  violations, html_sha256}`` (sort_keys).
- Deterministic: document order, byte-identical output for identical input.
- Importable: compute/render/main.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

_SLUG_RE = re.compile(r"[^a-z0-9]+")
_HEADING_TAGS = {"h2", "h3"}


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


class _HeadingParser(HTMLParser):
    """Collect {level, text} for h2/h3; attrs ignored; inline tags feed text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[dict] = []
        self._level: int | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in _HEADING_TAGS:
            self._level = int(tag[1])
            self._buf = []

    def handle_data(self, data):
        if self._level is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag in _HEADING_TAGS and self._level is not None:
            self.headings.append({"level": self._level,
                                  "text": "".join(self._buf).strip()})
            self._level = None
            self._buf = []


def compute(html_text: str) -> tuple[list[dict], list[dict]]:
    """Return (entries in document order, violations sorted by (kind, detail)).

    Each entry: {"level": 2|3, "text": str, "slug": str, "orphan": bool}.
    ``orphan`` = an h3 with no rendered entry before it (renders top-level).
    """
    parser = _HeadingParser()
    parser.feed(html_text)
    parser.close()
    entries: list[dict] = []
    violations: list[dict] = []
    seen: dict[str, int] = {}
    index = 0
    for raw in parser.headings:
        index += 1
        text = raw["text"]
        if not text:
            violations.append({"kind": "empty_heading",
                               "detail": f"h{raw['level']}"})
            continue
        slug = _SLUG_RE.sub("-", text.lower()).strip("-")
        if not slug:
            violations.append({"kind": "empty_slug", "detail": text})
            slug = f"section-{index}"
        seen[slug] = seen.get(slug, 0) + 1
        if seen[slug] > 1:
            slug = f"{slug}-{seen[slug]}"
        orphan = (raw["level"] == 3
                  and not any(prior["level"] == 2 for prior in entries))
        if orphan:
            violations.append({"kind": "orphan_h3", "detail": text})
        entries.append({"level": raw["level"], "text": text, "slug": slug,
                        "orphan": orphan})
    violations.sort(key=lambda item: (item["kind"], item["detail"]))
    return entries, violations


def render(entries: list[dict], title: str = "Contents") -> str:
    """Full nav snippet; element order nav > h2 > ul > li; trailing newline."""
    lines = [
        '<nav class="toc" aria-labelledby="toc-heading">',
        f'  <h2 class="toc-heading" id="toc-heading">{_esc(title)}</h2>',
        "  <ul>",
    ]
    index = 0
    total = len(entries)
    while index < total:
        entry = entries[index]
        if entry["level"] == 2:
            children: list[dict] = []
            cursor = index + 1
            while (cursor < total and entries[cursor]["level"] == 3
                   and not entries[cursor]["orphan"]):
                children.append(entries[cursor])
                cursor += 1
            if children:
                lines.append(f'    <li><a href="#{entry["slug"]}">{_esc(entry["text"])}</a>')
                lines.append("      <ul>")
                for child in children:
                    lines.append(f'        <li><a href="#{child["slug"]}">'
                                 f'{_esc(child["text"])}</a></li>')
                lines.append("      </ul>")
                lines.append("    </li>")
            else:
                lines.append(f'    <li><a href="#{entry["slug"]}">{_esc(entry["text"])}</a></li>')
            index = cursor
        else:  # orphan h3 renders top-level
            lines.append(f'    <li><a href="#{entry["slug"]}">{_esc(entry["text"])}</a></li>')
            index += 1
    lines.append("  </ul>")
    lines.append("</nav>")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("article", nargs="?", default=None,
                    help="article HTML path to extract H2/H3 headings from")
    ap.add_argument("--out", default=None, help="write snippet to FILE")
    ap.add_argument("--title", default="Contents",
                    help="nav heading text (default: Contents)")
    ap.add_argument("--report", action="store_true",
                    help="print stderr JSON summary")
    args = ap.parse_args(argv)

    if args.article is None:
        print("usage: build_toc_nav.py ARTICLE.html", file=sys.stderr)
        return 2
    try:
        html_text = Path(args.article).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"unreadable article: {exc}", file=sys.stderr)
        return 1

    entries, violations = compute(html_text)
    if not entries:
        print("no H2/H3 headings found", file=sys.stderr)
        return 2
    body = render(entries, title=args.title)

    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    else:
        sys.stdout.write(body)

    if args.report:
        payload = {
            "schema": "l3-portfolio/toc-nav-html/v1",
            "n_headings": len(entries),
            "n_h2": sum(1 for entry in entries if entry["level"] == 2),
            "n_h3": sum(1 for entry in entries if entry["level"] == 3),
            "violations": violations,
            "html_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        }
        print(json.dumps(payload, sort_keys=True), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
