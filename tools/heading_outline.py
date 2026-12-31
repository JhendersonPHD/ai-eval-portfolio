#!/usr/bin/env python3
"""W348 (ft5, 2026-12-22) — portfolio heading outline & anchor-slug
uniqueness CLI (HTML -> MD).

Pure-stdlib CLI (html.parser/argparse/json/re/pathlib; read-only, offline,
deterministic) checking SYNTHETIC HTML pages for a sequential h1-h4 heading
hierarchy and collision-free Markdown section anchors, and emitting the
Markdown outline (``- [Title](#anchor)`` indented 2 spaces per level) that a
HTML->MD converter would produce. NO dogfood path: input pages are synthetic
files given on the command line (``tools/heading_outline_example.html`` ships
as the reference fixture), never a live site scan.

Sibling delta: ``ops/qa/check_heading_order.py`` (W346) lints HTML heading
order over a corpus; ``ops/qa/check_md_anchors.py`` (W348-sibling lane) audits
Markdown-side anchors; ``scripts/check_heading_skip_links.py`` (W171) audits
the live site. THIS tool is the converter-parity piece: the anchor it prints
in the Markdown outline IS the section id it checks, over synthetic pages.

Anchor law (GitHub-compatible slug; carets.app
articles/build-table-of-contents-markdown-anchor-links + GitHub
autolinked-header docs, cited 2026-12-22 via search_hub): a heading's
section anchor is its ``id`` attribute VERBATIM when present and non-empty,
else ``slugify(text)`` = strip + lowercase, drop every char except word
chars / hyphens / spaces, each whitespace RUN -> one ``-``.
``"Hello, World!"`` -> ``"hello-world"``.

Laws (each finding names file + line + law + kind + detail; per-file sorted
``(line, law, kind)``, cross-file sorted ``(file, line, law, kind)`` —
deterministic):

  O1 first-heading    the FIRST heading of a page MUST be an ``<h1>``
                      (webaim.org/techniques/headings: "use the h1 for the
                      page title"; accessibility.arizona.edu/web-apps/
                      heading-structure). Kind ``first_heading_not_h1``.
  O2 level-skip       a heading level MUST be <= previous level + 1: no
                      ``h1 -> h3`` jumps (atomica11y.com heading checklist;
                      octopusmarketing.agency H1/H2/H3 hierarchy guide).
                      DESCENT (h3 -> h1, h5 -> h2) is ALWAYS legal. Kind
                      ``level_skip``, detail names the transition.
  O3 anchor-unique    the resolved Markdown section anchors MUST be
                      collision-free on the page: two headings resolving to
                      the same anchor (duplicate slug OR duplicate explicit
                      id) make ``#anchor`` links ambiguous. Kind
                      ``anchor_collision``, detail names the anchor + first
                      line.

Parsing laws: tags are CASE-INSENSITIVE (``<H3>`` == ``<h3>``; HTMLParser
lowercases); HTML comments are not markup (a commented-out heading is not a
heading); heading text is whitespace-normalized; FLAT-heading law — a new
``<hN>`` start tag while another heading is open implicitly closes it
(document order preserved).

Exit-code law (fail-closed, W259/W262 convention): ``0`` clean ·
``1`` violations found · ``2`` usage or IO error (unreadable page = rc 2,
never silently skipped). NO CLOCK -> ``--json`` and ``--md`` are
byte-deterministic.

Usage::

    python3 tools/heading_outline.py tools/heading_outline_example.html
    python3 tools/heading_outline.py page.html --json
    python3 tools/heading_outline.py page.html --md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/heading-outline/v1"

HEADING_LEVELS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}

# GitHub slug law: keep word chars (unicode), hyphens, spaces; then collapse.
NON_SLUG_RE = re.compile(r"[^\w\- ]+")
WS_RUN_RE = re.compile(r"\s+")


def slugify(text: str) -> str:
    """GitHub-compatible heading slug: strip + lowercase, drop punctuation
    (keep word chars / hyphens / spaces), each whitespace run -> one hyphen.
    ``"Hello, World!"`` -> ``"hello-world"``."""
    text = text.strip().lower()
    text = NON_SLUG_RE.sub("", text)
    return WS_RUN_RE.sub("-", text)


class _HeadingParser(HTMLParser):
    """Collects h1-h6 headings in document order with 1-based line numbers.

    Flat-heading law: a new heading start tag while another is open implicitly
    closes it; ``convert_charrefs`` decodes entities inside heading text.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: List[Dict[str, Any]] = []
        self._cur: Optional[Dict[str, Any]] = None

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in HEADING_LEVELS:
            if self._cur is not None:
                self._flush()
            attr_map = dict(attrs)
            self._cur = {
                "line": self.getpos()[0],
                "level": HEADING_LEVELS[tag],
                "id": attr_map.get("id", "") or "",
                "parts": [],
            }

    def handle_data(self, data: str) -> None:
        if self._cur is not None:
            self._cur["parts"].append(data)

    def handle_endtag(self, tag: str) -> None:
        if (self._cur is not None and tag in HEADING_LEVELS
                and HEADING_LEVELS[tag] == self._cur["level"]):
            self._flush()

    def _flush(self) -> None:
        cur = self._cur
        self._cur = None
        text = " ".join("".join(cur["parts"]).split())
        self.headings.append({"line": cur["line"], "level": cur["level"],
                              "text": text, "id": cur["id"]})


def extract_headings(text: str) -> List[Dict[str, Any]]:
    """Parse HTML text -> [{"line","level","text","id"}] in document order."""
    parser = _HeadingParser()
    parser.feed(text)
    parser.close()
    return parser.headings


def audit_text(name: str, text: str) -> Dict[str, Any]:
    """Audit ONE page: outline + O1/O2/O3 findings + per-page stats."""
    headings = extract_headings(text)
    findings: List[Dict[str, Any]] = []
    outline: List[str] = []
    stats = {"headings_total": len(headings),
             "first_heading_not_h1": 0, "level_skip": 0,
             "anchor_collision": 0}
    prev_level: Optional[int] = None
    first_anchor_line: Dict[str, int] = {}
    for h in headings:
        raw_id = h["id"].strip()
        anchor = raw_id if raw_id else slugify(h["text"])
        if prev_level is None and h["level"] != 1:
            findings.append({
                "file": name, "line": h["line"], "law": "O1",
                "kind": "first_heading_not_h1",
                "detail": "first heading is h%d; a page MUST open with an h1"
                          % h["level"]})
            stats["first_heading_not_h1"] += 1
        if prev_level is not None and h["level"] > prev_level + 1:
            findings.append({
                "file": name, "line": h["line"], "law": "O2",
                "kind": "level_skip",
                "detail": "h%d -> h%d: heading level jumps more than one"
                          % (prev_level, h["level"])})
            stats["level_skip"] += 1
        if anchor in first_anchor_line:
            findings.append({
                "file": name, "line": h["line"], "law": "O3",
                "kind": "anchor_collision",
                "detail": "section anchor '#%s' repeats (first at line %d)"
                          % (anchor, first_anchor_line[anchor])})
            stats["anchor_collision"] += 1
        else:
            first_anchor_line[anchor] = h["line"]
        outline.append("%s- [%s](#%s)"
                       % ("  " * (h["level"] - 1), h["text"], anchor))
        prev_level = h["level"]
    findings.sort(key=lambda f: (f["line"], f["law"], f["kind"]))
    return {"file": name, "headings": len(headings), "outline": outline,
            "findings": findings, "stats": stats}


def audit_paths(paths: List[str]) -> Dict[str, Any]:
    """Audit every given HTML page; aggregate totals + sorted findings."""
    files: List[Dict[str, Any]] = []
    read_errors: List[Dict[str, str]] = []
    for p in paths:
        try:
            text = Path(p).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            read_errors.append({"file": p, "error": str(exc)})
            continue
        files.append(audit_text(p, text))
    all_findings = sorted(
        (f for fr in files for f in fr["findings"]),
        key=lambda f: (f["file"], f["line"], f["law"], f["kind"]))
    by_law = {"O1": 0, "O2": 0, "O3": 0}
    stat_key = {"O1": "first_heading_not_h1", "O2": "level_skip",
                "O3": "anchor_collision"}
    for fr in files:
        for law, key in stat_key.items():
            by_law[law] += fr["stats"][key]
    return {"schema": SCHEMA,
            "files_scanned": len(files),
            "headings_total": sum(fr["headings"] for fr in files),
            "by_law": by_law,
            "read_errors": read_errors,
            "findings": all_findings,
            "files": files}


def render_md(result: Dict[str, Any]) -> str:
    """Byte-deterministic Markdown report (NO CLOCK)."""
    lines = ["# heading-outline audit", "",
             "schema: %s" % result["schema"], "",
             "files_scanned: %d" % result["files_scanned"],
             "headings_total: %d" % result["headings_total"],
             "O1 first_heading_not_h1: %d" % result["by_law"]["O1"],
             "O2 level_skip: %d" % result["by_law"]["O2"],
             "O3 anchor_collision: %d" % result["by_law"]["O3"],
             ""]
    for fr in result["files"]:
        lines.append("## %s" % fr["file"])
        lines.append("")
        lines.append("headings: %d | findings: %d"
                     % (fr["headings"], len(fr["findings"])))
        lines.append("")
        lines.append("### Outline")
        lines.append("")
        if fr["outline"]:
            lines.extend(fr["outline"])
        else:
            lines.append("(no headings)")
        lines.append("")
        lines.append("### Findings")
        lines.append("")
        if fr["findings"]:
            for f in fr["findings"]:
                lines.append("- line %d: %s %s — %s"
                             % (f["line"], f["law"], f["kind"], f["detail"]))
        else:
            lines.append("(none)")
        lines.append("")
    for e in result["read_errors"]:
        lines.append("- READ ERROR %s: %s" % (e["file"], e["error"]))
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="heading_outline.py",
        description="Heading outline + anchor-slug uniqueness audit "
                    "(HTML -> MD) for synthetic pages.")
    ap.add_argument("files", nargs="+", help="HTML page(s) to outline")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON audit to stdout")
    ap.add_argument("--md", action="store_true",
                    help="print the Markdown report to stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="print nothing on stdout (rc only)")
    args = ap.parse_args(argv)
    result = audit_paths(args.files)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    elif args.md:
        sys.stdout.write(render_md(result))
    elif not args.quiet:
        for fr in result["files"]:
            for ln in fr["outline"]:
                print(ln)
    if result["read_errors"]:
        for e in result["read_errors"]:
            print("error: cannot read %s: %s" % (e["file"], e["error"]),
                  file=sys.stderr)
        return 2
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())