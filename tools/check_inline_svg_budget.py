#!/usr/bin/env python3
"""check_inline_svg_budget.py — inline-<svg> byte budget & viewBox/aria
auditor (HTML -> Markdown + JSON).

Schema: l3-portfolio/inline-svg-budget/v1

Measures what the existing SVG auditors in this repo do NOT measure: how many
bytes each inline ``<svg>`` element contributes to a page, and whether that
element carries the two attributes that make it scalable and legible to
assistive technology.

WHY THIS CLI EXISTS (divergence stated, not implied)
----------------------------------------------------
Four SVG/weight tools already ship here. Each owns a different object:

* ``scripts/check_inline_svg_a11y.py`` (W175) owns the ACCESSIBILITY-TREE
  SHAPE of inline ``<svg>``: the decorative-vs-named decision, ``role``,
  and the ``aria-label`` / ``aria-labelledby`` / ``<title>`` name-resolution
  law. It measures NO bytes and reads no ``viewBox``.
* ``scripts/check_svg_charts.py`` (et6 w289) owns STANDALONE ``*.svg`` FILES
  and documents inline ``<svg>`` blocks as out of its contract — its
  ``missing_viewbox`` / ``invalid_viewbox`` laws never reach inline markup.
* ``scripts/check_page_weight.py`` (W257) and
  ``scripts/check_asset_byte_budget.py`` are page/media WEIGHT auditors:
  image file bytes, intrinsic pixels, ``<video>`` attributes. Neither counts
  inline SVG markup bytes.

So the unowned surface is exactly: inline ``<svg>`` BYTES, plus the
viewBox/aria ATTRIBUTE PRESENCE question on inline markup (which is a
different, cheaper question than W175's name-resolution law, and the one a
budget review asks). This CLI reads ONLY the HTML text given on the command
line — no CSS, no JS execution, no network, no image decoder, no site tree.

Byte measurement
----------------
An element's byte cost is the length in UTF-8 bytes of its own start tag
(``<svg ... >``) plus its interior markup, up to and including its matching
``</svg>`` — the source text the browser must download and parse. The count
is taken from the RAW SOURCE, not a re-serialisation, so it reflects what
ships. A ``<svg>`` with no matching ``</svg>`` runs to end of file; that is
flagged by ``D6`` and still measured. Nested ``<svg>`` elements are measured
individually AND counted once in the page total (an inner element's bytes
are inside its parent's span), so the total is not inflated by nesting.

LAWS
----
Findings (change the exit code):

* ``D1 svg_missing_viewbox`` — no ``viewBox`` attribute at all. Per MDN the
  viewBox defines the user-space rectangle mapped to the viewport; without it
  the element has no scalable coordinate system, so it renders at its
  intrinsic size and clips or collapses when the container resizes.
* ``D2 svg_invalid_viewbox`` — a ``viewBox`` whose value is not exactly four
  finite numbers (whitespace and/or comma separated). MDN's grammar is
  ``<number>,? <number>,? <number>,? <number>``; a three-value or
  non-numeric value is ignored by the parser, which is silently equivalent
  to ``D1``.
* ``D3 svg_nonpositive_viewbox`` — a syntactically valid viewBox whose width
  or height is zero or negative. A zero extent disables rendering of the
  element's content: the icon ships but draws nothing.
* ``D4 svg_missing_aria`` — the element carries none of ``role``,
  ``aria-label``, ``aria-labelledby``, ``aria-hidden``, or a descendant
  ``<title>``. A bare inline ``<svg>`` has undefined assistive-technology
  behaviour; the author must choose decorative or named explicitly. This is
  the PRESENCE question only — whether the name RESOLVES is W175's law and
  is deliberately not re-litigated here.
* ``D5 svg_over_budget`` — the element's byte cost exceeds
  ``--max-svg-bytes`` (default 4096).
* ``D6 svg_unclosed`` — a ``<svg>`` start tag with no matching ``</svg>``.
  The markup is malformed and the byte measurement is a floor, not a fact.
* ``D7 page_over_budget`` — the sum of inline SVG bytes on one page exceeds
  ``--max-page-svg-bytes`` (default 16384).
* ``D8 svg_duplicate_id`` — the same ``id`` attribute appears on two inline
  SVG elements on one page. Inline SVG ``<defs>`` ids share the HOST
  DOCUMENT's id namespace, so a duplicate id resolves to whichever element
  the browser happens to find first and the wrong gradient/mask can paint.

Advisories (never change the exit code — W175 A1 / W169 D1 precedent):

* ``A1 svg_no_width_or_height`` — no ``width`` and no ``height`` attribute.
  With a viewBox present this is usually intentional (CSS-driven sizing);
  recorded, not failed.
* ``A2 svg_fixed_px_size`` — ``width``/``height`` given in absolute ``px``
  only, with no ``%`` and no viewBox fallback note; recorded because a
  fixed-px icon is the one most likely to be clipped on a narrow viewport.
* ``A3 svg_oversized_for_icon`` — the element is flagged as an icon (has a
  ``class`` matching ``icon``) yet exceeds ``--icon-bytes`` (default 1024).
  An inline icon that costs more than a kilobyte is usually an exported
  illustration that should be a file.
* ``A4 svg_empty`` — zero bytes of interior markup between the tags: an
  ``<svg></svg>`` that contributes cost and nothing else.
* ``A5 svg_data_uri_image`` — the page carries an ``<img>`` whose ``src`` is
  a ``data:image/svg+xml`` URI over ``--icon-bytes``; the same illustration
  inlined as base64 costs a third more than the markup it encodes.

Exit-code law: 0 clean · 2 findings · 1 usage / IO error
(W172/W173/W174/W175 convention). Deterministic: no clock, no RNG, no
network. Rows sorted by (page, line, law).

Documented limit: no CSS is applied and no JS is executed, so an SVG
injected client-side is invisible here (same limit W175 states).

Usage::

    python3 tools/check_inline_svg_budget.py page.html --quiet \
        --md reports/inline-svg-budget.md --json reports/inline-svg-budget.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/inline-svg-budget/v1"
DEFAULT_TITLE = "Inline SVG byte budget & viewBox/aria audit"

DEFAULT_MAX_SVG_BYTES = 4096
DEFAULT_MAX_PAGE_SVG_BYTES = 16384
DEFAULT_ICON_BYTES = 1024

EXIT_CLEAN = 0
EXIT_USAGE = 1
EXIT_FINDINGS = 2

LAWS = ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8")
ADVISORIES = ("A1", "A2", "A3", "A4", "A5")

NUMBER_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")
ICON_CLASS_RE = re.compile(r"\bicon\b", re.IGNORECASE)
DATA_SVG_RE = re.compile(r"^data:image/svg\+xml", re.IGNORECASE)


def parse_viewbox(value: str) -> Tuple[bool, List[float]]:
    """Return (valid, numbers). MDN grammar: four numbers, whitespace/comma."""
    if not value or not value.strip():
        return False, []
    parts = [p for p in re.split(r"[\s,]+", value.strip()) if p]
    if len(parts) != 4:
        return False, []
    numbers: List[float] = []
    for part in parts:
        if not NUMBER_RE.match(part):
            return False, []
        try:
            numbers.append(float(part))
        except ValueError:  # pragma: no cover - guarded by NUMBER_RE
            return False, []
    return True, numbers


def _attr(attrs: List[Tuple[str, Optional[str]]], name: str) -> Optional[str]:
    for key, value in attrs:
        if key.lower() == name.lower():
            return value
    return None


class _Collector(HTMLParser):
    """One pass over the raw source, recording inline <svg> spans.

    ``HTMLParser.getpos()`` returns (line, COLUMN) — a column is not a file
    offset, so every span here is converted through a line-start table
    built once from the raw text. Byte costs are read from the source, never
    from a re-serialisation.
    """

    def __init__(self, raw: str) -> None:
        super().__init__(convert_charrefs=False)
        self.raw = raw
        self.line_starts = [0]
        for match in re.finditer(r"\n", raw):
            self.line_starts.append(match.end())
        self.elements: List[Dict[str, Any]] = []
        self.stack: List[int] = []
        self.data_uri_images: List[Dict[str, Any]] = []
        self._titled: set = set()

    def _offset(self) -> int:
        line, column = self.getpos()
        index = line - 1
        if index < 0 or index >= len(self.line_starts):
            return len(self.raw)
        return min(self.line_starts[index] + column, len(self.raw))

    def _record(self, attrs: List[Tuple[str, Optional[str]]]) -> Dict[str, Any]:
        offset = self._offset()
        raw = self.raw
        open_end = raw.find(">", offset)
        tag_end = (open_end + 1) if open_end != -1 else len(raw)
        return {
            "index": len(self.elements),
            "line": self.getpos()[0],
            "attrs": {k.lower(): v for k, v in attrs},
            "start_offset": offset,
            "tag_end": tag_end,
            "end_offset": None,
            "depth": len(self.stack),
            "has_title": False,
            "interior_bytes": 0,
            "id": _attr(attrs, "id"),
        }

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]):
        if tag.lower() == "svg":
            record = self._record(attrs)
            self.elements.append(record)
            self.stack.append(record["index"])
            return
        if tag.lower() == "title" and self.stack:
            # Innermost-svg rule: the <title> names the nearest open <svg>.
            self._titled.add(self.stack[-1])
        if tag.lower() == "img":
            src = _attr(attrs, "src") or ""
            if DATA_SVG_RE.match(src.strip()):
                self.data_uri_images.append({
                    "line": self.getpos()[0],
                    "src_bytes": len(src.encode("utf-8")),
                })

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]):
        # A self-closing <svg/> has no interior and no </svg>.
        if tag.lower() == "svg":
            record = self._record(attrs)
            record["end_offset"] = record["tag_end"]
            record["self_closing"] = True
            self.elements.append(record)

    def handle_endtag(self, tag: str):
        if tag.lower() == "title":
            return
        if tag.lower() != "svg" or not self.stack:
            return
        index = self.stack.pop()
        record = self.elements[index]
        raw = self.raw
        close_at = raw.find(">", self._offset())
        record["end_offset"] = (close_at + 1) if close_at != -1 else len(raw)
        close_start = raw.rfind("</svg", record["tag_end"],
                                record["end_offset"])
        if close_start == -1:
            close_start = record["end_offset"]
        record["interior_bytes"] = max(0, close_start - record["tag_end"])
        record["has_title"] = index in self._titled


def _measure(raw: str, record: Dict[str, Any]) -> int:
    """UTF-8 byte cost: own start tag + interior up to the matching close."""
    start = record["start_offset"]
    end = record["end_offset"]
    if end is None:
        end = len(raw)
    return len(raw[start:end].encode("utf-8"))


def analyze_text(raw: str, name: str = "page.html",
                 max_svg_bytes: int = DEFAULT_MAX_SVG_BYTES,
                 max_page_svg_bytes: int = DEFAULT_MAX_PAGE_SVG_BYTES,
                 icon_bytes: int = DEFAULT_ICON_BYTES) -> Dict[str, Any]:
    """Audit one HTML document. Pure function of its arguments."""
    collector = _Collector(raw)
    collector.feed(raw)
    collector.close()

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = []

    seen_ids: Dict[str, int] = {}

    for record in collector.elements:
        line = record["line"]
        attrs = record["attrs"]
        unclosed = record.get("end_offset") is None
        byte_cost = _measure(raw, record)

        row: Dict[str, Any] = {
            "page": name,
            "line": line,
            "depth": record["depth"],
            "bytes": byte_cost,
            "interior_bytes": record["interior_bytes"],
            "closed": not unclosed,
        }
        rows.append(row)

        viewbox = attrs.get("viewbox")
        if viewbox is None:
            findings.append({
                "page": name, "line": line, "law": "D1",
                "kind": "svg_missing_viewbox",
                "detail": "no viewBox attribute: the element has no scalable "
                          "user-space coordinate system, so it renders at its "
                          "intrinsic size and clips or collapses when the "
                          "container resizes",
            })
        else:
            valid, numbers = parse_viewbox(viewbox)
            if not valid:
                findings.append({
                    "page": name, "line": line, "law": "D2",
                    "kind": "svg_invalid_viewbox",
                    "detail": f"viewBox={viewbox!r} is not exactly four "
                              f"finite numbers (MDN grammar: <number>,? x4); "
                              f"the parser ignores it, which is silently "
                              f"equivalent to D1",
                })
            elif numbers[2] <= 0 or numbers[3] <= 0:
                findings.append({
                    "page": name, "line": line, "law": "D3",
                    "kind": "svg_nonpositive_viewbox",
                    "detail": f"viewBox={viewbox!r} has width={numbers[2]} "
                              f"height={numbers[3]}: a zero or negative "
                              f"extent disables rendering, so the icon ships "
                              f"and draws nothing",
                })

        has_aria = any(attrs.get(key) is not None
                       for key in ("role", "aria-label", "aria-labelledby",
                                   "aria-hidden"))
        if not has_aria and not record["has_title"]:
            findings.append({
                "page": name, "line": line, "law": "D4",
                "kind": "svg_missing_aria",
                "detail": "no role, aria-label, aria-labelledby, aria-hidden "
                          "or descendant <title>: a bare inline <svg> has "
                          "undefined assistive-technology behaviour, so the "
                          "author must choose decorative or named explicitly",
            })

        if byte_cost > max_svg_bytes:
            findings.append({
                "page": name, "line": line, "law": "D5",
                "kind": "svg_over_budget",
                "detail": f"{byte_cost} bytes exceeds --max-svg-bytes "
                          f"{max_svg_bytes}",
            })

        if unclosed:
            findings.append({
                "page": name, "line": line, "law": "D6",
                "kind": "svg_unclosed",
                "detail": "no matching </svg>: the markup is malformed and "
                          "this element's byte cost is a floor, not a fact",
            })

        svg_id = record.get("id")
        if svg_id:
            if svg_id in seen_ids:
                findings.append({
                    "page": name, "line": line, "law": "D8",
                    "kind": "svg_duplicate_id",
                    "detail": f"id={svg_id!r} already used at line "
                              f"{seen_ids[svg_id]}: inline SVG ids share the "
                              f"host document's id namespace, so a duplicate "
                              f"resolves to whichever element is found first "
                              f"and the wrong gradient or mask can paint",
                })
            else:
                seen_ids[svg_id] = line

        width = attrs.get("width")
        height = attrs.get("height")
        if width is None and height is None:
            advisories.append({
                "page": name, "line": line, "advisory": "A1",
                "kind": "svg_no_width_or_height",
                "detail": "no width and no height attribute: usually "
                          "intentional when a viewBox and CSS drive sizing, "
                          "recorded not failed",
            })
        elif (width and height and width.strip().endswith("px")
              and height.strip().endswith("px")
              and viewbox is None):
            advisories.append({
                "page": name, "line": line, "advisory": "A2",
                "kind": "svg_fixed_px_size",
                "detail": f"width={width!r} height={height!r} are absolute px "
                          f"with no viewBox fallback: the icon most likely to "
                          f"clip on a narrow viewport",
            })

        class_attr = attrs.get("class") or ""
        if ICON_CLASS_RE.search(class_attr) and byte_cost > icon_bytes:
            advisories.append({
                "page": name, "line": line, "advisory": "A3",
                "kind": "svg_oversized_for_icon",
                "detail": f"class={class_attr!r} marks this an icon but it "
                          f"costs {byte_cost} bytes (> --icon-bytes "
                          f"{icon_bytes}): an exported illustration that "
                          f"should be a file",
            })

        if record["interior_bytes"] == 0 and not unclosed:
            advisories.append({
                "page": name, "line": line, "advisory": "A4",
                "kind": "svg_empty",
                "detail": "zero bytes of interior markup: an <svg> that "
                          "contributes cost and draws nothing",
            })

    for image in collector.data_uri_images:
        if image["src_bytes"] > icon_bytes:
            advisories.append({
                "page": name, "line": image["line"], "advisory": "A5",
                "kind": "svg_data_uri_image",
                "detail": f"data:image/svg+xml src is {image['src_bytes']} "
                          f"bytes (> --icon-bytes {icon_bytes}): base64 "
                          f"inflates the illustration by about a third over "
                          f"the markup it encodes",
            })

    # Nested elements' bytes are inside their parent's span, so the page
    # total must count each element's own tag cost plus top-level spans.
    total = 0
    by_index = {r["index"]: r for r in collector.elements}
    for record in collector.elements:
        if record["depth"] == 0:
            total += _measure(raw, record)
    if not collector.elements:
        total = 0
    del by_index

    if total > max_page_svg_bytes:
        findings.append({
            "page": name, "line": 0, "law": "D7",
            "kind": "page_over_budget",
            "detail": f"{total} inline SVG bytes on this page exceeds "
                      f"--max-page-svg-bytes {max_page_svg_bytes}",
        })

    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["kind"]))
    advisories.sort(key=lambda a: (a["page"], a["line"], a["advisory"],
                                   a["kind"]))
    rows.sort(key=lambda r: (r["page"], r["line"], r["bytes"]))

    return {
        "name": name,
        "svgs": len(collector.elements),
        "svg_bytes": total,
        "rows": rows,
        "findings": findings,
        "advisories": advisories,
    }


def analyze_files(documents: Dict[str, str],
                  max_svg_bytes: int = DEFAULT_MAX_SVG_BYTES,
                  max_page_svg_bytes: int = DEFAULT_MAX_PAGE_SVG_BYTES,
                  icon_bytes: int = DEFAULT_ICON_BYTES) -> Dict[str, Any]:
    docs: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    for name in sorted(documents):
        doc = analyze_text(documents[name], name, max_svg_bytes,
                           max_page_svg_bytes, icon_bytes)
        docs.append({k: v for k, v in doc.items()
                     if k not in ("findings", "advisories")})
        findings.extend(doc["findings"])
        advisories.extend(doc["advisories"])
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["kind"]))
    advisories.sort(key=lambda a: (a["page"], a["line"], a["advisory"],
                                   a["kind"]))
    return {
        "schema": SCHEMA,
        "max_svg_bytes": max_svg_bytes,
        "max_page_svg_bytes": max_page_svg_bytes,
        "icon_bytes": icon_bytes,
        "documents": docs,
        "findings": findings,
        "advisories": advisories,
        "exit_code": EXIT_FINDINGS if findings else EXIT_CLEAN,
    }


def render_markdown(report: Dict[str, Any], title: Optional[str] = None) -> str:
    out: List[str] = []
    out.append(f"# {title or DEFAULT_TITLE} — {len(report['documents'])} page(s)")
    out.append("")
    out.append(f"_Schema: {report['schema']} · max svg "
               f"{report['max_svg_bytes']} B · max page "
               f"{report['max_page_svg_bytes']} B · icon "
               f"{report['icon_bytes']} B_")
    out.append("")
    out.append("## Pages")
    out.append("")
    out.append("| Page | Inline SVGs | SVG bytes |")
    out.append("|------|------------:|----------:|")
    for d in report["documents"]:
        out.append(f"| {d['name']} | {d['svgs']} | {d['svg_bytes']} |")
    out.append("")
    out.append("## Elements")
    out.append("")
    if not any(d["rows"] for d in report["documents"]):
        out.append("_None._")
    else:
        out.append("| Page | Line | Depth | Bytes | Closed |")
        out.append("|------|-----:|------:|------:|:------:|")
        for d in report["documents"]:
            for r in d["rows"]:
                out.append(f"| {r['page']} | {r['line']} | {r['depth']} | "
                           f"{r['bytes']} | {'yes' if r['closed'] else 'NO'} |")
    out.append("")
    out.append("## Findings")
    out.append("")
    if not report["findings"]:
        out.append("_None._")
    else:
        out.append("| Page | Line | Law | Kind | Detail |")
        out.append("|------|-----:|-----|------|--------|")
        for f in report["findings"]:
            out.append(f"| {f['page']} | {f['line']} | {f['law']} | "
                       f"{f['kind']} | {f['detail']} |")
    out.append("")
    out.append("## Advisories")
    out.append("")
    if not report["advisories"]:
        out.append("_None._")
    else:
        out.append("| Page | Line | Advisory | Kind | Detail |")
        out.append("|------|-----:|----------|------|--------|")
        for a in report["advisories"]:
            out.append(f"| {a['page']} | {a['line']} | {a['advisory']} | "
                       f"{a['kind']} | {a['detail']} |")
    out.append("")
    out.append(f"_Total: {len(report['findings'])} finding(s), "
               f"{len(report['advisories'])} advisory(ies)._")
    out.append("")
    return "\n".join(out)


def render_json(report: Dict[str, Any], title: Optional[str] = None) -> str:
    payload = dict(report)
    if title:
        payload["title"] = title
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_inline_svg_budget.py",
        description="Audit inline <svg> byte cost and viewBox/aria attributes "
                    "in HTML pages.")
    parser.add_argument("paths", nargs="+", metavar="HTML",
                        help="HTML page(s) to audit")
    parser.add_argument("--max-svg-bytes", type=int,
                        default=DEFAULT_MAX_SVG_BYTES,
                        help=f"per-element ceiling (default "
                             f"{DEFAULT_MAX_SVG_BYTES})")
    parser.add_argument("--max-page-svg-bytes", type=int,
                        default=DEFAULT_MAX_PAGE_SVG_BYTES,
                        help=f"per-page inline SVG ceiling (default "
                             f"{DEFAULT_MAX_PAGE_SVG_BYTES})")
    parser.add_argument("--icon-bytes", type=int, default=DEFAULT_ICON_BYTES,
                        help=f"advisory icon ceiling (default "
                             f"{DEFAULT_ICON_BYTES})")
    parser.add_argument("--json", action="store_true",
                        help="emit JSON instead of Markdown")
    parser.add_argument("--md", metavar="PATH", help="write the report here")
    parser.add_argument("--title", metavar="TEXT", help="override the H1 title")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress stdout")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_USAGE if exc.code else EXIT_CLEAN

    for flag, value in (("--max-svg-bytes", args.max_svg_bytes),
                        ("--max-page-svg-bytes", args.max_page_svg_bytes),
                        ("--icon-bytes", args.icon_bytes)):
        if value < 1:
            print(f"check_inline_svg_budget.py: {flag} must be >= 1, got "
                  f"{value}", file=sys.stderr)
            return EXIT_USAGE

    documents: Dict[str, str] = {}
    for raw_path in args.paths:
        path = Path(raw_path)
        try:
            documents[path.name] = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"check_inline_svg_budget.py: cannot read {path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    report = analyze_files(documents, args.max_svg_bytes,
                           args.max_page_svg_bytes, args.icon_bytes)
    rendered = (render_json(report, args.title) if args.json
                else render_markdown(report, args.title))

    if args.md:
        out_path = Path(args.md)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"check_inline_svg_budget.py: cannot write {out_path}: "
                  f"{exc}", file=sys.stderr)
            return EXIT_USAGE

    if not args.quiet:
        sys.stdout.write(rendered)

    return report["exit_code"]


if __name__ == "__main__":  # pragma: no cover - CLI entry
    sys.exit(main())
