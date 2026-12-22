#!/usr/bin/env python3
"""case_study_digest.py — HTML case studies -> recruiter-ready Markdown digest.

Wave 92 (neon_1_ci_portfolio, 2026-12-21): pure-Python stdlib
(argparse/html/json/sys/re + html.parser), zero deps, offline, read-only on
the inputs — extracts title, abstract, key metrics and links from local HTML
case studies and renders ONE Markdown card per input into a single digest.
Research anchor: github.com/AmyLin2013/docx2md (stdlib-only extractor law:
headings/lists/tables/metadata, 2026-12-21 search_hub --mode web).

Extraction laws (pinned by test_case_study_digest.py):
  * title law — first <h1> text (whitespace collapsed) > <title> >
    filename stem; never empty when a file is readable.
  * abstract law — <meta name="description"> content > first non-empty <p>
    > "" (section then omitted). Whitespace collapsed; character references
    converted by the parser (convert_charrefs default True).
  * metrics law — first source that yields pairs, in priority order:
    (1) <dl> — each <dt> pairs with the NEXT <dd> (orphan <dt> skipped);
    (2) <table class="metrics"> — rows with >= 2 cells: key = cell 0,
    value = remaining cells joined " — "; (3) <ul|ol class="metrics"> —
    each <li> is a keyless value. Rendered "- **K**: V" or "- V"; the
    section is omitted when no source yields pairs.
  * links law — every <a href> in document order; href "" or "#..."-prefixed
    skipped; deduped on the exact (text, href) pair; markdown brackets and
    backslashes escaped in rendered text; hrefs verbatim (relative kept).
  * card law — "## {title}" + "*Source: {basename}*" + abstract + optional
    "**Key metrics**" + optional "**Links**" sections (empty omitted);
    cards joined "\\n\\n---\\n\\n".
  * digest law — H1 default "Case-Study Digest" (--title override) +
    "*{N} study|studies — generated offline by tools/case_study_digest.py*"
    (no clock, no hostname → byte-identical reruns).
  * input law — args must be .html/.htm (case-insensitive extension check,
    rc 1 otherwise); missing/unreadable file or non-UTF-8 → rc 1; zero
    inputs → rc 2 + header-only digest; malformed HTML never raises
    (html.parser tolerance).
  * rc law — 0 rendered / 1 usage-IO / 2 zero inputs.
  * --json payload {inputs, n_cards, cards:[{source,title,abstract,
    metrics,links}]}; --json suppresses the digest stdout dump.

CLI::

    python3 tools/case_study_digest.py site/a.html site/b.html --out digest.md
    python3 tools/case_study_digest.py tools/case_study_example.html --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Tuple

DEFAULT_DIGEST_TITLE = "Case-Study Digest"


def _collapse(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


class _StudyParser(HTMLParser):
    """Single-pass extractor: title/abstract/metrics/links per the laws."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.h1: str | None = None
        self.doc_title: str | None = None
        self.meta_desc: str | None = None
        self.first_p: str | None = None
        self.dl_pairs: List[Tuple[str, str]] = []
        self.tm_rows: List[Tuple[str, str]] = []
        self.ul_items: List[str] = []
        self.links: List[Tuple[str, str]] = []
        self._cap: str | None = None
        self._buf: List[str] = []
        self._pending_dt: str | None = None
        self._dl_depth = 0
        self._tm_depth = 0
        self._in_metrics_table = False
        self._row: List[str] = []
        self._ls_depth = 0
        self._in_metrics_list = False
        self._href: str | None = None
        self._link_buf: List[str] = []

    # -- parser hooks ------------------------------------------------------
    def handle_starttag(self, tag: str,
                        attrs: List[Tuple[str, str | None]]) -> None:
        a = dict(attrs)
        cls = (a.get("class") or "").lower().split()
        if (self._cap in ("h1", "title", "p")
                and (tag in ("div", "p", "table", "dl", "ul", "ol")
                     or (len(tag) == 2 and tag[0] == "h"
                         and tag[1].isdigit()))):
            self._finish_cap()  # block boundary closes a text capture
        if tag == "h1" and self.h1 is None and self._cap is None:
            self._cap, self._buf = "h1", []
        elif tag == "title" and self.doc_title is None and self._cap is None:
            self._cap, self._buf = "title", []
        elif tag == "meta" and (a.get("name") or "").lower() == "description":
            if self.meta_desc is None and a.get("content"):
                self.meta_desc = _collapse(a["content"])
        elif tag == "p" and self.first_p is None and self._cap is None:
            self._cap, self._buf = "p", []
        elif tag == "dl":
            self._dl_depth += 1
        elif tag == "dt" and self._dl_depth >= 1 and self._cap is None:
            self._cap, self._buf = "dt", []
        elif tag == "dd" and self._dl_depth >= 1 and self._cap is None:
            self._cap, self._buf = "dd", []
        elif tag == "table":
            self._tm_depth += 1
            if self._tm_depth == 1 and "metrics" in cls:
                self._in_metrics_table = True
        elif self._in_metrics_table and tag == "tr":
            self._row, self._cap, self._buf = [], None, []
        elif (self._in_metrics_table and tag in ("td", "th")
              and self._cap is None):
            self._cap, self._buf = "td", []
        elif tag in ("ul", "ol"):
            self._ls_depth += 1
            if self._ls_depth == 1 and "metrics" in cls:
                self._in_metrics_list = True
        elif self._in_metrics_list and tag == "li" and self._cap is None:
            self._cap, self._buf = "li", []
        elif tag == "a":
            href = a.get("href")
            if href and not href.startswith("#") and self._href is None:
                self._href, self._link_buf = href, []

    def handle_endtag(self, tag: str) -> None:
        if (tag == self._cap
                or (self._cap == "td" and tag in ("td", "th"))):
            self._finish_cap()
            return
        if tag == "a" and self._href is not None:
            self._flush_link()
            return
        if tag == "dl":
            self._dl_depth = max(0, self._dl_depth - 1)
        elif tag == "table":
            if self._in_metrics_table and self._tm_depth == 1:
                self._in_metrics_table = False
            self._tm_depth = max(0, self._tm_depth - 1)
        elif tag == "tr" and self._in_metrics_table:
            if len(self._row) >= 2:
                self.tm_rows.append((self._row[0],
                                     " — ".join(self._row[1:])))
            self._row = []
        elif tag in ("ul", "ol"):
            if self._in_metrics_list and self._ls_depth == 1:
                self._in_metrics_list = False
            self._ls_depth = max(0, self._ls_depth - 1)

    def handle_data(self, data: str) -> None:
        if self._cap is not None:
            self._buf.append(data)
        if self._href is not None:
            self._link_buf.append(data)

    def close(self) -> None:
        super().close()
        if self._cap is not None:  # unclosed capture at EOF (malformed)
            self._finish_cap()
        if self._href is not None:  # unclosed anchor at EOF
            self._flush_link()

    # -- helpers -----------------------------------------------------------
    def _text(self) -> str:
        return _collapse("".join(self._buf))

    def _flush_link(self) -> None:
        pair = (_collapse("".join(self._link_buf)), self._href)
        assert self._href is not None
        if pair not in self.links:
            self.links.append(pair)
        self._href, self._link_buf = None, []

    def _finish_cap(self) -> None:
        text = self._text()
        if self._cap == "h1":
            self.h1 = text
        elif self._cap == "title":
            self.doc_title = text
        elif self._cap == "p":
            self.first_p = text
        elif self._cap == "dt":
            self._pending_dt = text
        elif self._cap == "dd":
            self.dl_pairs.append((self._pending_dt or "", text))
            self._pending_dt = None
        elif self._cap == "td":
            self._row.append(text)
        elif self._cap == "li":
            self.ul_items.append(text)
        self._cap, self._buf = None, []


def extract(path: Path) -> Dict[str, Any]:
    """Parse one HTML file into the card dict (laws above)."""
    raw = path.read_bytes()
    try:
        html_src = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ValueError("%s: not valid UTF-8" % path.name) from e
    p = _StudyParser()
    p.feed(html_src)
    p.close()
    title = p.h1 or p.doc_title or path.stem
    abstract = p.meta_desc or p.first_p or ""
    metrics = p.dl_pairs or p.tm_rows or [("", it) for it in p.ul_items]
    return {"source": path.name, "title": _collapse(title),
            "abstract": abstract, "metrics": metrics, "links": p.links}


def _md_escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace("[", "\\[")
            .replace("]", "\\]"))


def render_card(card: Dict[str, Any]) -> str:
    parts = ["## %s" % card["title"], "", "*Source: %s*" % card["source"], ""]
    if card["abstract"]:
        parts += [card["abstract"], ""]
    if card["metrics"]:
        parts += ["**Key metrics**", ""]
        for k, v in card["metrics"]:
            parts.append("- **%s**: %s" % (_md_escape(k), _md_escape(v))
                         if k else "- %s" % _md_escape(v))
        parts.append("")
    if card["links"]:
        parts += ["**Links**", ""]
        for text, href in card["links"]:
            parts.append("- [%s](%s)" % (_md_escape(text), href))
        parts.append("")
    return "\n".join(parts).rstrip()


def render_digest(cards: List[Dict[str, Any]],
                  title: str | None = None) -> str:
    head = ["# %s" % (title or DEFAULT_DIGEST_TITLE), "",
            "*%d %s — generated offline by tools/case_study_digest.py*"
            % (len(cards), "study" if len(cards) == 1 else "studies")]
    out = "\n".join(head)
    if cards:
        out += "\n\n" + "\n\n---\n\n".join(render_card(c) for c in cards)
    return out + "\n"


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="case_study_digest",
        description="Extract title/abstract/metrics/links from local HTML "
                    "case studies into a recruiter-ready Markdown digest. "
                    "rc 0/1/2.")
    ap.add_argument("inputs", nargs="*", help=".html/.htm case-study files")
    ap.add_argument("--out", help="write the digest here (default: stdout)")
    ap.add_argument("--title", help="digest H1 override")
    ap.add_argument("--json", action="store_true",
                    help="print the {inputs,n_cards,cards} payload "
                         "(suppresses the digest stdout dump)")
    args = ap.parse_args(argv)

    if not args.inputs:
        digest = render_digest([], args.title)
        if args.out:
            try:
                Path(args.out).write_text(digest, encoding="utf-8")
            except OSError as e:
                print("case_study_digest: %s" % e, file=sys.stderr)
                return 1
        if args.json:
            print(json.dumps({"inputs": [], "n_cards": 0, "cards": []},
                             ensure_ascii=False))
        elif not args.out:
            print(digest, end="")
        return 2

    cards: List[Dict[str, Any]] = []
    for inp in args.inputs:
        path = Path(inp)
        if path.suffix.lower() not in (".html", ".htm"):
            print("case_study_digest: %s: not an .html/.htm input" % inp,
                  file=sys.stderr)
            return 1
        try:
            cards.append(extract(path))
        except (OSError, ValueError) as e:
            print("case_study_digest: %s" % e, file=sys.stderr)
            return 1

    digest = render_digest(cards, args.title)
    wrote = False
    if args.out:
        try:
            Path(args.out).write_text(digest, encoding="utf-8")
            wrote = True
        except OSError as e:
            print("case_study_digest: %s" % e, file=sys.stderr)
            return 1
    if args.json:
        print(json.dumps({"inputs": list(args.inputs),
                          "n_cards": len(cards), "cards": cards},
                         ensure_ascii=False))
    elif not wrote:
        print(digest, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())