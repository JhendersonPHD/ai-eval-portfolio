#!/usr/bin/env python3
"""W350 (ft5, 2026-12-23) — portfolio CLS layout-shift dimension checker
(HTML -> Markdown).

Deterministic (NO CLOCK) stdlib CLI checking SYNTHETIC HTML pages for
explicit width/height declarations on ``<img>``, ``<video>`` and
``<iframe>`` elements: a resource without reserved dimensions shifts the
layout when it loads (the CLS law). NO dogfood path: input pages are
synthetic files given on the command line (the shipped
``tools/cls_dimension_lint_example.html`` is the reference fixture),
tests use tmp_path only.

Laws
  L1 img_missing_dimensions    an ``<img>`` MUST declare width AND height
  L2 video_missing_dimensions  a ``<video>`` MUST declare width AND height
  L3 iframe_missing_dimensions an ``<iframe>`` MUST declare width AND height
  L4 nonpositive_dimension     a declared width/height MUST be a positive
                               integer ("0", "auto", "100%", "-5" fire)
  A1 style_dimension_override  ADVISORY (rc-neutral): dims declared AND
                               inline style also sets width:/height: —
                               the reservation may be overridden; verify
                               aspect-ratio parity.

Citations (searched 2026-12-23 via search_hub):
  developer.mozilla.org/en-US/docs/Glossary/CLS — CLS quantifies
    unexpected layout shifts; media without reserved space is the
    canonical shift source.
  sizzy.co/blog/fix-cumulative-layout-shift — width+height attributes
    reserve space before the resource loads.
  builderlexicon.com/terms/layout-shift-aspect-ratio-reservation —
    aspect-ratio reservation as the modern CLS fix.
  screenshotneo.com/blog/lazy-load-html-video — lazy-loaded media still
    needs declared dimensions.

Exit-code law (fail-closed, W259/W262 convention): ``0`` clean (advisories
included) · ``1`` violations found · ``2`` usage or IO error (an unreadable
file wins over findings).
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/cls-dimension-lint/v1"

DIM_TAGS = ("img", "video", "iframe")

_LAW_OF = {"img": "L1", "video": "L2", "iframe": "L3"}
_KIND_OF = {"L1": "img_missing_dimensions",
            "L2": "video_missing_dimensions",
            "L3": "iframe_missing_dimensions"}


def _positive_dim(v: Optional[str]) -> bool:
    """True when a declared dimension is a positive integer string."""
    return v is not None and v.isdigit() and int(v) > 0


def _style_has_dims(style: Optional[str]) -> bool:
    s = (style or "").lower()
    return "width:" in s or "height:" in s


class _DimParser(HTMLParser):
    """Collects img/video/iframe start tags in document order with 1-based
    line numbers.

    Void/flat law: ``<img>`` is void; ``<video>``/``<iframe>`` are read
    from their START tag alone (nesting is irrelevant to dimensions).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: List[Dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in DIM_TAGS:
            m = dict(attrs)
            self.elements.append({
                "line": self.getpos()[0],
                "tag": tag,
                "width": m.get("width"),
                "height": m.get("height"),
                "style_dims": _style_has_dims(m.get("style")),
            })


def extract_elements(text: str) -> List[Dict[str, Any]]:
    """Parse HTML text -> [{"line","tag","width","height","style_dims"}]."""
    parser = _DimParser()
    parser.feed(text)
    parser.close()
    return parser.elements


def audit_text(name: str, text: str) -> Dict[str, Any]:
    """Audit ONE page: element census + L1-L4 findings + A1 advisories."""
    elements = extract_elements(text)
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    counts = {"elements_total": 0, "L1": 0, "L2": 0, "L3": 0, "L4": 0,
              "A1": 0}
    for el in elements:
        counts["elements_total"] += 1
        law = _LAW_OF[el["tag"]]
        w, h = el["width"], el["height"]
        if w is None or h is None:
            missing = "width" if w is None else "height"
            findings.append({
                "file": name, "line": el["line"], "law": law,
                "kind": _KIND_OF[law],
                "detail": "<%s> without %s: no reserved layout space "
                          "(CLS shift on load)" % (el["tag"], missing)})
            counts[law] += 1
        for attr, val in (("width", w), ("height", h)):
            if val is not None and not _positive_dim(val):
                findings.append({
                    "file": name, "line": el["line"], "law": "L4",
                    "kind": "nonpositive_dimension",
                    "detail": '<%s %s="%s"> is not a positive integer'
                              % (el["tag"], attr, val)})
                counts["L4"] += 1
        if (w is not None or h is not None) and el["style_dims"]:
            advisories.append({
                "file": name, "line": el["line"], "law": "A1",
                "kind": "style_dimension_override",
                "detail": "dimension attributes + inline style width/height "
                          "override: verify aspect-ratio parity"})
            counts["A1"] += 1
    findings.sort(key=lambda f: (f["line"], f["law"], f["kind"]))
    advisories.sort(key=lambda f: (f["line"], f["law"], f["kind"]))
    return {"file": name, "elements": elements, "counts": counts,
            "findings": findings, "advisories": advisories}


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
    by_law = {"L1": 0, "L2": 0, "L3": 0, "L4": 0}
    advisories = {"A1": 0}
    for fr in files:
        for law in by_law:
            by_law[law] += fr["counts"][law]
        advisories["A1"] += fr["counts"]["A1"]
    return {"schema": SCHEMA,
            "files_scanned": len(files),
            "elements_total": sum(fr["counts"]["elements_total"]
                                  for fr in files),
            "by_law": by_law,
            "advisories": advisories,
            "read_errors": read_errors,
            "findings": all_findings,
            "files": files}


def render_md(result: Dict[str, Any]) -> str:
    """Byte-deterministic Markdown report (NO CLOCK)."""
    lines = ["# cls-dimension-lint audit", "",
             "schema: %s" % result["schema"], "",
             "files_scanned: %d" % result["files_scanned"],
             "elements_total: %d" % result["elements_total"],
             "L1 img_missing_dimensions: %d" % result["by_law"]["L1"],
             "L2 video_missing_dimensions: %d" % result["by_law"]["L2"],
             "L3 iframe_missing_dimensions: %d" % result["by_law"]["L3"],
             "L4 nonpositive_dimension: %d" % result["by_law"]["L4"],
             "A1 style_dimension_override (advisory): %d"
             % result["advisories"]["A1"],
             ""]
    for fr in result["files"]:
        c = fr["counts"]
        lines.append("## %s" % fr["file"])
        lines.append("")
        lines.append("elements: %d | findings: %d"
                     % (c["elements_total"], len(fr["findings"])))
        lines.append("")
        lines.append("### Elements")
        lines.append("")
        if fr["elements"]:
            for el in fr["elements"]:
                w = el["width"] if el["width"] is not None else "-"
                h = el["height"] if el["height"] is not None else "-"
                lines.append("- line %d: <%s> width=%s height=%s "
                             "style_dims=%s"
                             % (el["line"], el["tag"], w, h,
                                "true" if el["style_dims"] else "false"))
        else:
            lines.append("(no elements)")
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
        lines.append("### Advisories")
        lines.append("")
        if fr["advisories"]:
            for a in fr["advisories"]:
                lines.append("- line %d: %s %s — %s"
                             % (a["line"], a["law"], a["kind"], a["detail"]))
        else:
            lines.append("(none)")
        lines.append("")
    for e in result["read_errors"]:
        lines.append("- READ ERROR %s: %s" % (e["file"], e["error"]))
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="cls_dimension_lint.py",
        description="CLS layout-shift dimension linter (HTML -> MD) for "
                    "synthetic pages: explicit width/height on "
                    "img/video/iframe elements.")
    ap.add_argument("files", nargs="+", help="HTML page(s) to lint")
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
            for el in fr["elements"]:
                w = el["width"] if el["width"] is not None else "-"
                h = el["height"] if el["height"] is not None else "-"
                print("- line %d: <%s> width=%s height=%s"
                      % (el["line"], el["tag"], w, h))
    if result["read_errors"]:
        for e in result["read_errors"]:
            print("error: cannot read %s: %s" % (e["file"], e["error"]),
                  file=sys.stderr)
        return 2
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
