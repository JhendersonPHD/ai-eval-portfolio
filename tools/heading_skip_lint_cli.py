#!/usr/bin/env python3
"""Heading hierarchy lint: single-file Markdown/HTML showcase pages.

Laws: exactly one h1, the first heading is that h1, no level skips
(``h1 -> h3``), no empty headings, and the h1 is descriptive (not empty,
not a placeholder such as ``Untitled``/``TODO``/``Heading``/``Lorem ipsum``).
Markdown: ATX headings only, fenced code skipped. HTML: ``html.parser``
h1-h6 capture (script/style excluded, ``aria-label`` counts as a name).
``--json`` prints findings + summary. Exit 0 clean, 1 findings, 2 bad
input. Stdlib only.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/heading-skip-lint/v1"
_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_PLACEHOLDERS = {"untitled", "todo", "heading", "title", "document",
                 "placeholder", "lorem ipsum", "tbd", "n/a", "none"}


class InputError(ValueError):
    pass


def _md_headings(text):
    """Yield (lineno, level, text) for ATX headings outside fenced code."""
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _ATX.match(line)
        if match:
            yield lineno, len(match.group(1)), (match.group(2) or "").strip()


class _HtmlHeadings(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self._open = None  # [level, lineno, parts, aria_label]

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._depth = getattr(self, "_depth", 0) + 1
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            if self._open:
                self._flush()
            self._open = [int(tag[1]), self.getpos()[0], [],
                          dict(attrs).get("aria-label", "")]

    def handle_endtag(self, tag):
        if tag in ("script", "style") and getattr(self, "_depth", 0):
            self._depth -= 1
        if self._open and tag == f"h{self._open[0]}":
            self._flush()

    def handle_data(self, data):
        if self._open and not getattr(self, "_depth", 0):
            self._open[2].append(data)

    def _flush(self):
        level, lineno, parts, aria = self._open
        text = " ".join("".join(parts).split()) or " ".join(aria.split())
        self.headings.append((lineno, level, text))
        self._open = None

    def close(self):
        super().close()
        if self._open:
            self._flush()


def _html_headings(text):
    parser = _HtmlHeadings()
    parser.feed(text)
    parser.close()
    return parser.headings


def _is_html(source, text):
    if source.endswith((".html", ".htm")):
        return True
    if source.endswith((".md", ".markdown")):
        return False
    return text.lstrip().startswith("<")

def lint_text(text, source="<input>", min_h1_chars=3):
    """Return (findings, headings) for one Markdown or HTML document."""
    headings = list(_html_headings(text) if _is_html(source, text)
                    else _md_headings(text))
    findings = []
    if not headings:
        findings.append({"line": None, "kind": "no-headings",
                         "detail": "document has no headings"})
    if sum(1 for _, level, _ in headings if level == 1) != 1:
        findings.append({"line": None, "kind": "h1-count",
                         "detail": f"expected exactly one h1, found "
                                   f"{sum(1 for _, level, _ in headings if level == 1)}"})
    prev_level = None
    for lineno, level, heading_text in headings:
        if prev_level is None and level != 1:
            findings.append({"line": lineno, "kind": "first-not-h1",
                             "detail": f"first heading is h{level}, expected h1"})
        if prev_level is not None and level > prev_level + 1:
            findings.append({"line": lineno, "kind": "level-skip",
                             "detail": f"h{prev_level} -> h{level} skips a level"})
        if not heading_text:
            findings.append({"line": lineno, "kind": "empty-heading",
                             "detail": f"h{level} has no text"})
        if level == 1 and (len(heading_text) < min_h1_chars
                             or heading_text.strip().lower() in _PLACEHOLDERS):
            findings.append({"line": lineno, "kind": "generic-h1",
                             "detail": f"h1 {heading_text!r} is not descriptive"})
        prev_level = level
    return findings, headings


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="Markdown or HTML file, or - for stdin")
    ap.add_argument("--min-h1-chars", type=int, default=3,
                    help="minimum h1 text length (default 3)")
    ap.add_argument("--json", action="store_true", help="print findings + summary as JSON")
    ap.add_argument("--out", help="write output to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        if args.min_h1_chars < 1:
            raise InputError("--min-h1-chars must be >= 1")
    except (InputError, OSError) as exc:
        print(f"heading_skip_lint: {exc}", file=sys.stderr)
        return 2
    findings, headings = lint_text(text, source=args.input,
                                   min_h1_chars=args.min_h1_chars)
    summary = {"schema": SCHEMA, "headings": len(headings),
               "findings": len(findings), "clean": not findings}
    if args.json:
        payload = json.dumps({"findings": findings, **summary}, indent=2) + "\n"
    else:
        lines = [f"{f['line'] or '-'}: [{f['kind']}] {f['detail']}" for f in findings]
        lines.append(f"{summary['findings']} findings over {summary['headings']} headings")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
