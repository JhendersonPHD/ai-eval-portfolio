#!/usr/bin/env python3
"""OpenGraph meta bundle audit: one HTML showcase header, complete + consistent.

Required: ``<title>``, meta ``description``, ``<link rel="canonical">``,
``og:title``, ``og:description``, ``og:image``, ``og:url``, and
``twitter:card``. Consistency: ``og:title`` matches ``<title>`` (whitespace
collapsed), ``og:url`` matches the canonical href, ``twitter:card`` is one of
summary / summary_large_image / app / player, ``summary_large_image`` needs
``og:image``, and no required tag appears twice. ``--json`` prints findings +
summary. Exit 0 clean, 1 findings, 2 bad input. Stdlib only.
"""
import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/og-meta-bundle/v1"
_CARDS = {"summary", "summary_large_image", "app", "player"}


class InputError(ValueError):
    pass


class _HeadParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self._in_title = False
        self.meta = {}  # key -> (content, line)
        self.duplicates = []
        self.canonical = None

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            attr = dict(attrs)
            key = (attr.get("property") or attr.get("name") or "").strip().lower()
            if key:
                if key in self.meta:
                    self.duplicates.append((self.getpos()[0], key))
                else:
                    self.meta[key] = (attr.get("content", ""), self.getpos()[0])
        elif tag == "link":
            attr = dict(attrs)
            if "canonical" in (attr.get("rel") or "").lower().split():
                self.canonical = (attr.get("href", ""), self.getpos()[0])

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title = (self.title or "") + data


def _norm(value):
    return " ".join((value or "").split())


def audit_html(text):
    """Return (findings, summary) for one HTML document."""
    parser = _HeadParser()
    parser.feed(text)
    parser.close()
    findings = []

    def add(line, kind, detail):
        findings.append({"line": line, "kind": kind, "detail": detail})

    title = _norm(parser.title)
    if not title:
        add(None, "title-missing", "<title> is missing or empty")
    for key, kind in (("description", "description-missing"),
                      ("og:title", "og-title-missing"),
                      ("og:description", "og-description-missing"),
                      ("og:image", "og-image-missing"),
                      ("og:url", "og-url-missing"),
                      ("twitter:card", "twitter-card-missing")):
        if key not in parser.meta:
            add(None, kind, f"meta {key!r} is missing")
        elif not _norm(parser.meta[key][0]):
            add(parser.meta[key][1], kind.replace("-missing", "-empty"),
                f"meta {key!r} is empty")
    if parser.canonical is None:
        add(None, "canonical-missing", '<link rel="canonical"> is missing')
    elif not _norm(parser.canonical[0]):
        add(parser.canonical[1], "canonical-empty", "canonical href is empty")
    for line, key in parser.duplicates:
        add(line, "duplicate", f"meta {key!r} appears more than once")
    if title and "og:title" in parser.meta and _norm(parser.meta["og:title"][0]) != title:
        add(parser.meta["og:title"][1], "og-title-mismatch",
            "og:title differs from <title>")
    if parser.canonical and "og:url" in parser.meta:
        canonical, og_url = _norm(parser.canonical[0]), _norm(parser.meta["og:url"][0])
        if canonical and og_url and urlsplit(canonical) != urlsplit(og_url):
            add(parser.meta["og:url"][1], "og-url-mismatch",
                "og:url differs from canonical href")
    card = _norm(parser.meta.get("twitter:card", ("", None))[0]).lower()
    if card and card not in _CARDS:
        add(parser.meta["twitter:card"][1], "twitter-card-unknown",
            f"twitter:card {card!r} not one of {sorted(_CARDS)}")
    if card == "summary_large_image" and "og:image" not in parser.meta:
        add(parser.meta["twitter:card"][1], "large-image-needs-og-image",
            "summary_large_image requires og:image")
    summary = {"schema": SCHEMA, "findings": len(findings), "clean": not findings}
    return findings, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="HTML file, or - for stdin")
    ap.add_argument("--json", action="store_true", help="print findings + summary as JSON")
    ap.add_argument("--out", help="write output to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"og_meta_bundle: {exc}", file=sys.stderr)
        return 2
    findings, summary = audit_html(text)
    if args.json:
        payload = json.dumps({"findings": findings, **summary}, indent=2) + "\n"
    else:
        lines = [f"{f['line'] or '-'}: [{f['kind']}] {f['detail']}" for f in findings]
        lines.append(f"{summary['findings']} findings")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
