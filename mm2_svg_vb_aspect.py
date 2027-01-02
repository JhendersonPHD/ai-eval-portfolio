#!/usr/bin/env python3
"""mm2_svg_vb_aspect.py - standalone .svg file viewBox gate, XML-side.

Pure stdlib, offline, deterministic, read-only. Parses each .svg FILE with an
XML parser (``xml.etree.ElementTree`` over expat) and grades the root ``<svg>``
for viewBox numeric syntax and width/height-vs-viewBox ratio matching.

Why an XML module when the HTML-side siblings exist: an HTML parser is
forgiving in exactly the places a standalone .svg document is not.
  * HTMLParser lowercases every attribute name, so ``viewbox="0 0 10 10"`` in
    an HTML page silently keeps working; in an XML-parsed .svg file the
    attribute is case-SENSITIVE, ``viewBox`` is absent, and the file has no
    viewBox at all (SVG 2: attribute names in SVG are case-sensitive; XML
    documents are not HTML).
  * HTMLParser never fails on undefined entities: ``&nbsp;`` inside ``<text>``
    is legal HTML character data. In strict XML it is a well-formedness
    error, and a browser refuses to render the ENTIRE document
    ("xml parsing failure" placeholder image). This is the classic trap when
    an inline chart is saved out as .svg from HTML source.
  * A standalone .svg root without ``xmlns="http://www.w3.org/2000/svg"`` is
    just an unknown element to XML consumers; inline in HTML the parser
    auto-assigns the SVG namespace, so no HTML-side tool can see this file
    bug.
  * Duplicate attributes are a ParseError in XML (no first-wins fallback).

Spec basis (attribute grammar and ratio law mirrored from the siblings,
verified live 2027-01-01 for W561/W563): SVG 2 coords
<https://www.w3.org/TR/SVG2/coords.html> — viewBox is four numbers separated
by whitespace and/or a comma; negative width/height invalidates the attribute
(treated as absent); zero width/height disables rendering.

Laws (schema ``l3-portfolio/mm2-svg-vb-aspect/v1``), root element only:

  VA01_unparseable_xml       error    file is not well-formed XML (undefined
                                      entity, duplicate attribute, truncated
                                      document): nothing renders
  VA02_root_not_svg          error    root element is not <svg>: the file is
                                      not an SVG document
  VA03_missing_svg_namespace error    root <svg> carries no
                                      xmlns="http://www.w3.org/2000/svg"
  VA04_viewbox_wrong_case    error    a viewbox/VIEWBOX/... attribute exists
                                      but not viewBox; XML consumers treat it
                                      as absent (the file HAS no viewBox)
  VA05_malformed_viewbox     error    viewBox is not four SVG numbers
  VA06_zero_extent           error    viewBox width or height == 0: rendering
                                      disabled by spec
  VA07_negative_extent       error    viewBox width or height < 0: attribute
                                      invalid, treated as absent
  VA08_missing_viewbox       warning  no usable viewBox: no intrinsic ratio
                                      for <img>/<object> sizing
  VA09_ratio_distortion      error    box ratio != viewBox ratio beyond tol
                                      under preserveAspectRatio=none: content
                                      is scaled non-uniformly
  VA10_ratio_letterbox       error    same disagreement under meet (default,
                                      and the fallback for an invalid par
                                      value): drawing shrinks in its own frame
  VA11_ratio_crop            warning  same disagreement under slice: overflow
                                      cropped - legitimate, confirm intent

Not gated here, deliberately owned elsewhere: preserveAspectRatio GRAMMAR
(malformed values resolve to the initial xMidYMid meet via the reused
``mm2_svg_viewbox_chk.parse_par``) is owned by VB09/VB10/VB11 on the HTML
side; child-element viewBox on nested <svg>/<symbol>/<marker>/<pattern>/<view>
is owned by ``mm2_svg_viewbox_chk`` (it walks every viewBox-bearing element);
inline <svg> inside HTML pages is owned by ``mm2_svg_viewbox_chk`` /
``mm2_svg_viewbox_ok``. This module owns the FILE: what an XML consumer
(browser <img src>, Inkscape, librsvg) actually sees when the document is
parsed as XML, and no other tool in the repo does that.

The module IS the CLI (no tools/*_cli.py wrapper):
    python3 mm2_svg_vb_aspect.py <file-or-dir>... [--tol 0.02] [--strict]
        [--json] [--quiet] [--fix]
``--fix`` (opt-in; the gate stays read-only by default) rewrites files with
the three safe fixes, each mirroring the exact fix quoted in the finding:
undefined HTML entities -> numeric character references (VA01, one expat
error at a time, so entities DEFINED by a DOCTYPE are never touched and
names with no HTML5 mapping are left for a human); wrong-case root
``viewbox`` -> ``viewBox`` (VA04); root ``width`` rewritten to the exact px
value that matches the viewBox ratio under none/meet (VA09/VA10 — never the
slice crop VA11, which is a legitimate artistic choice). A file with an
``encoding=`` XML declaration is re-encoded UTF-8 and the declaration
updated so the bytes stay self-consistent. Report lines gain
``FIX <path>: <changes>``; rc reflects what REMAINS after fixing.
rc: 0 clean, 1 findings (error, or warning under --strict), 2 input error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from html.entities import html5 as _HTML5
from typing import Any, Dict, List, Optional, Sequence, Tuple

from mm2_svg_viewbox_chk import (
    DEFAULT_TOL,
    parse_length,
    parse_par,
    parse_viewbox,
)

__all__ = [
    "SCHEMA", "SVG_NS", "ERROR_CODES", "WARNING_CODES", "ALL_CODES",
    "Finding", "FileReport", "check_markup", "check_path", "check_files",
    "collect_svg_files", "fix_file", "to_json", "format_report", "main",
]

SCHEMA = "l3-portfolio/mm2-svg-vb-aspect/v1"
SVG_NS = "http://www.w3.org/2000/svg"

VA_UNPARSEABLE = "VA01_unparseable_xml"
VA_NOT_SVG = "VA02_root_not_svg"
VA_NO_NS = "VA03_missing_svg_namespace"
VA_WRONG_CASE = "VA04_viewbox_wrong_case"
VA_MALFORMED = "VA05_malformed_viewbox"
VA_ZERO = "VA06_zero_extent"
VA_NEGATIVE = "VA07_negative_extent"
VA_MISSING = "VA08_missing_viewbox"
VA_DISTORTION = "VA09_ratio_distortion"
VA_LETTERBOX = "VA10_ratio_letterbox"
VA_CROP = "VA11_ratio_crop"

ERROR_CODES = frozenset({
    VA_UNPARSEABLE, VA_NOT_SVG, VA_NO_NS, VA_WRONG_CASE, VA_MALFORMED,
    VA_ZERO, VA_NEGATIVE, VA_DISTORTION, VA_LETTERBOX,
})
WARNING_CODES = frozenset({VA_MISSING, VA_CROP})
ALL_CODES = ERROR_CODES | WARNING_CODES

_BANNED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
_ROUND = 6


def _r(value: float) -> float:
    out = round(float(value), _ROUND)
    return 0.0 if out == 0 else out


@dataclass
class Finding:
    code: str
    line: int
    message: str

    @property
    def severity(self) -> str:
        return "error" if self.code in ERROR_CODES else "warning"

    def to_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "severity": self.severity,
                "line": self.line, "message": self.message}


@dataclass
class FileReport:
    path: str
    findings: List[Finding] = field(default_factory=list)
    census: Dict[str, Any] = field(default_factory=dict)

    @property
    def errors(self) -> int:
        return sum(1 for f in self.findings if f.severity == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f.severity == "warning")


def _split_tag(tag: str) -> Tuple[str, str]:
    if tag.startswith("{"):
        ns, _, local = tag[1:].partition("}")
        return ns, local
    return "", tag


def _root_line(text: str) -> int:
    """Line of the first ELEMENT open tag (where every root law lives).

    Skips the XML declaration, comments, DOCTYPE and closing tags so a file
    starting with ``<?xml ...?>`` still reports the root element's line.
    """
    i = 0
    while True:
        i = text.find("<", i)
        if i < 0:
            return 1
        nxt = text[i + 1:i + 2]
        if nxt not in ("?", "!", "/"):
            return text.count("\n", 0, i) + 1
        i += 1


def _ratio_findings(attrib: Dict[str, str], vb: Dict[str, Any],
                    line: int, tol: float) -> List[Finding]:
    """Compare the declared box ratio against the viewBox ratio.

    Only fires when BOTH width and height are absolute, parseable, positive
    lengths; relative (%, em, viewport units) or absent boxes have no
    file-side ratio to grade (the container decides), so they are census,
    never judgement.
    """
    w = parse_length(attrib.get("width"))
    h = parse_length(attrib.get("height"))
    if w["kind"] != "absolute" or h["kind"] != "absolute":
        return []
    if w["px"] <= 0 or h["px"] <= 0:
        return []
    box_ratio = w["px"] / h["px"]
    vb_ratio = vb["width"] / vb["height"]
    drift = abs(box_ratio / vb_ratio - 1.0)
    if drift <= tol + 1e-9:  # boundary inclusive, like the sibling gates
        return []
    par = parse_par(attrib.get("preserveAspectRatio"))
    suggested_w = _r(h["px"] * vb_ratio)
    detail = ("box %sx%s px (ratio %s) vs viewBox ratio %s: drift %.1f%%"
              % (_r(w["px"]), _r(h["px"]), _r(box_ratio), _r(vb_ratio),
                 drift * 100.0))
    if par["effective_align"] == "none":
        return [Finding(VA_DISTORTION, line,
                        "preserveAspectRatio=none: content scaled "
                        "NON-uniformly. %s; set width=%s px or fix viewBox"
                        % (detail, suggested_w))]
    if par["effective_meet_or_slice"] == "slice":
        return [Finding(VA_CROP, line,
                        "preserveAspectRatio=slice: viewBox overflow is "
                        "cropped. %s; confirm the crop is intended or "
                        "set width=%s px" % (detail, suggested_w))]
    return [Finding(VA_LETTERBOX, line,
                    "default meet: drawing shrinks inside its own frame. "
                    "%s; set width=%s px or fix viewBox" % (detail,
                                                            suggested_w))]


def check_markup(text: str, *, source: str = "",
                 tol: float = DEFAULT_TOL) -> FileReport:
    """Grade one standalone SVG document given as text."""
    rep = FileReport(path=source)
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        line = getattr(exc, "lineno", 0) or _root_line(text)
        reason = str(exc)
        if "undefined entity" in reason:
            reason += (" (HTML entities like &nbsp; are not defined in XML; "
                       "use the numeric form, e.g. &#160;)")
        rep.findings.append(Finding(VA_UNPARSEABLE, line,
                                    "not well-formed XML: %s" % reason))
        rep.census["well_formed"] = False
        return rep
    rep.census["well_formed"] = True
    line = _root_line(text)
    ns, local = _split_tag(root.tag)
    if local != "svg":
        rep.findings.append(Finding(
            VA_NOT_SVG, line,
            "root element is <%s>, not <svg>: not an SVG document" % local))
        return rep
    if ns != SVG_NS:
        rep.findings.append(Finding(
            VA_NO_NS, line,
            'root <svg> has no xmlns="%s": XML consumers treat the whole '
            "document as unknown elements (nothing renders)" % SVG_NS))
        return rep
    attrib = dict(root.attrib)
    vb_raw = attrib.get("viewBox")
    if vb_raw is None:
        wrong = [k for k in sorted(attrib) if k.lower() == "viewbox"]
        if wrong:
            rep.findings.append(Finding(
                VA_WRONG_CASE, line,
                "attribute %r is not %r: SVG attribute names are "
                "case-sensitive in XML, so this file HAS no viewBox "
                "(rename it)" % (wrong[0], "viewBox")))
            rep.census["viewbox_state"] = "wrong_case"
            return rep
        rep.findings.append(Finding(
            VA_MISSING, line,
            "no viewBox: no intrinsic ratio, <img>/<object> consumers cannot "
            "size the drawing"))
        rep.census["viewbox_state"] = "missing"
        return rep
    vb = parse_viewbox(vb_raw)
    rep.census["viewbox_state"] = vb["state"]
    if vb["state"] == "malformed":
        rep.findings.append(Finding(VA_MALFORMED, line,
                                    "viewBox %r: %s" % (vb_raw,
                                                        vb["reason"])))
        return rep
    if vb["state"] == "zero":
        rep.findings.append(Finding(VA_ZERO, line,
                                    "viewBox %r: %s" % (vb_raw,
                                                        vb["reason"])))
        return rep
    if vb["state"] == "negative":
        rep.findings.append(Finding(VA_NEGATIVE, line,
                                    "viewBox %r: %s" % (vb_raw,
                                                        vb["reason"])))
        return rep
    rep.findings.extend(_ratio_findings(attrib, vb, line, tol))
    return rep


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def check_path(path: str, *, tol: float = DEFAULT_TOL) -> FileReport:
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        rep = FileReport(path=path)
        rep.findings.append(Finding(VA_UNPARSEABLE, 1,
                                    "cannot read file: %s" % exc))
        rep.census["well_formed"] = False
        return rep
    return check_markup(_decode(raw), source=path, tol=tol)


def collect_svg_files(paths: Sequence[str]) -> Tuple[List[str], List[str]]:
    """Expand dirs to *.svg (sorted, deduped by realpath); report bad inputs."""
    files: List[str] = []
    errors: List[str] = []
    seen = set()

    def _add(fp: str) -> None:
        rp = os.path.realpath(fp)
        if rp in seen:
            return
        seen.add(rp)
        files.append(fp)

    for p in paths:
        if any(p == b or p.startswith(b + os.sep) for b in _BANNED_ROOTS):
            errors.append("banned root (historical record): %s" % p)
            continue
        if os.path.isdir(p):
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames.sort()
                for name in sorted(filenames):
                    if name.lower().endswith(".svg"):
                        _add(os.path.join(dirpath, name))
        elif os.path.isfile(p):
            _add(p)
        else:
            errors.append("no such file or directory: %s" % p)
    return files, errors


_ENTITY_TOKEN = re.compile(r"&([A-Za-z][A-Za-z0-9]*);")
_ERR_POS = re.compile(r"line (\d+), column (\d+)")
_ENC_DECL = re.compile(r"<\?xml[^>]*?\bencoding\s*=\s*([\"'])([^\"']*)\1")
_WIDTH_REWRITE = re.compile(r"set width=([0-9.]+) px")
_WRONG_CASE_VB = re.compile(
    r"(?<![A-Za-z0-9_:.-])[Vv][Ii][Ee][Ww][Bb][Oo][Xx](?=\s*=)")
_ROOT_WIDTH_ATTR = re.compile(
    r"(?<![A-Za-z0-9_:.-])width(\s*=\s*)([\"'])[^\"']*\2")


def _line_starts(text: str) -> List[int]:
    starts = [0]
    idx = text.find("\n")
    while idx >= 0:
        starts.append(idx + 1)
        idx = text.find("\n", idx + 1)
    return starts


def _root_tag_span(text: str) -> Tuple[int, int]:
    """Byte span of the first ELEMENT open tag, quote-aware end bracket.

    Mirrors _root_line's skipping of declarations/comments/DOCTYPE but
    returns (start, end) so the fixer can rewrite just the root tag.
    """
    i = 0
    while True:
        i = text.find("<", i)
        if i < 0:
            return (-1, -1)
        if text[i + 1:i + 2] not in ("?", "!", "/"):
            break
        i += 1
    j = i + 1
    quote = ""
    while j < len(text):
        ch = text[j]
        if quote:
            if ch == quote:
                quote = ""
        elif ch in ("\"", "'"):
            quote = ch
        elif ch == ">":
            return (i, j + 1)
        j += 1
    return (i, len(text))


def _fix_entities(text: str, changes: List[str]) -> str:
    """Undefined HTML entities -> numeric character references (VA01).

    expat reports one undefined entity per parse, so this loops. An entity
    DEFINED by a DOCTYPE never errors (untouched); a name with no HTML5
    mapping is left for a human, exactly as the finding message advises.
    """
    for _ in range(64):
        try:
            ET.fromstring(text)
            return text
        except ET.ParseError as exc:
            msg = str(exc)
            if "undefined entity" not in msg:
                return text
            m = _ERR_POS.search(msg)
            if not m:
                return text
            line, col = int(m.group(1)), int(m.group(2))
            starts = _line_starts(text)
            if line > len(starts):
                return text
            pos = starts[line - 1] + col
            if text[pos:pos + 1] != "&":
                pos = text.find("&", starts[line - 1])
                if pos < 0:
                    return text
            tok = _ENTITY_TOKEN.match(text, pos)
            if not tok:
                return text
            name = tok.group(1)
            repl = _HTML5.get(name + ";") or _HTML5.get(name)
            if not repl:
                return text
            refs = "".join("&#%d;" % ord(ch) for ch in repl)
            text = text[:pos] + refs + text[tok.end():]
            changes.append("entity &%s; -> %s" % (name, refs))
    return text


def _rename_viewbox(text: str, changes: List[str]) -> str:
    """Wrong-case root viewbox -> viewBox (VA04), only if no exact match."""
    s, e = _root_tag_span(text)
    if s < 0:
        return text
    tag = text[s:e]
    if re.search(r"(?<![A-Za-z0-9_:.-])viewBox(?=\s*=)", tag):
        return text
    new, n = _WRONG_CASE_VB.subn("viewBox", tag)
    if not n:
        return text
    changes.append("renamed root attribute viewbox -> viewBox")
    return text[:s] + new + text[e:]


def _fix_root_width(text: str, tol: float, changes: List[str]) -> str:
    """Rewrite root width to the suggested px value (VA09/VA10 only).

    VA11 (slice crop) is never rewritten: it is a legitimate artistic
    choice, and the fix suggestion would silently destroy the crop.
    """
    rep = check_markup(text, tol=tol)
    want = None
    for f in rep.findings:
        if f.code in (VA_DISTORTION, VA_LETTERBOX):
            m = _WIDTH_REWRITE.search(f.message)
            if m:
                want = m.group(1)
                if want.endswith(".0"):  # 'set width=150.0 px' -> '150'
                    want = want[:-2]
    if want is None:
        return text
    s, e = _root_tag_span(text)
    if s < 0:
        return text
    tag = text[s:e]
    new, n = _ROOT_WIDTH_ATTR.subn(
        lambda m: "width%s%s%s%s" % (m.group(1), m.group(2), want,
                                     m.group(2)),
        tag, count=1)
    if not n:
        return text
    changes.append("root width rewritten to %s px (matches viewBox ratio)"
                   % want)
    return text[:s] + new + text[e:]


def fix_file(path: str, *, tol: float = DEFAULT_TOL) -> List[str]:
    """Apply the safe fixes to one file in place; return change summaries.

    Empty list = file left byte-identical. A file whose bytes are not UTF-8
    or that carries an ``encoding=`` declaration is rewritten as UTF-8 with
    the declaration updated (so bytes stay self-consistent); a leading BOM
    is kept. Unfixable problems (truncated tag, unknown entity, missing
    namespace) are never guessed at.
    """
    with open(path, "rb") as fh:
        raw = fh.read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = _decode(raw)
    changes: List[str] = []
    text = _fix_entities(text, changes)
    text = _rename_viewbox(text, changes)
    text = _fix_root_width(text, tol, changes)
    if not changes:
        return []
    m = _ENC_DECL.search(text)
    if m and m.group(2).lower().replace("-", "") not in ("utf8", "utf8sig"):
        text = text[:m.start(2)] + "utf-8" + text[m.end(2):]
    data = text.encode("utf-8-sig" if bom else "utf-8")
    with open(path, "wb") as fh:
        fh.write(data)
    return changes


def check_files(paths: Sequence[str],
                *, tol: float = DEFAULT_TOL) -> Tuple[List[FileReport],
                                                      List[str]]:
    files, errors = collect_svg_files(paths)
    return [check_path(f, tol=tol) for f in files], errors


def to_json(reports: Sequence[FileReport], input_errors: Sequence[str],
            *, tol: float, strict: bool,
            fixes: Sequence[Dict[str, Any]] = ()) -> str:
    return json.dumps({
        "schema": SCHEMA,
        "files": [{"path": r.path, "errors": r.errors,
                   "warnings": r.warnings, "census": r.census,
                   "findings": [f.to_dict() for f in r.findings]}
                  for r in reports],
        "fixes": list(fixes),
        "input_errors": list(input_errors),
        "totals": {
            "files": len(reports),
            "errors": sum(r.errors for r in reports),
            "warnings": sum(r.warnings for r in reports),
        },
        "options": {"tol": tol, "strict": strict},
    }, indent=2, sort_keys=True) + "\n"


def format_report(reports: Sequence[FileReport],
                  input_errors: Sequence[str],
                  fixes: Sequence[Dict[str, Any]] = ()) -> str:
    out: List[str] = []
    for fx in fixes:
        out.append("FIX %s: %s" % (fx["path"], "; ".join(fx["changes"])))
    for r in reports:
        if not r.findings:
            continue
        out.append(r.path)
        for f in sorted(r.findings, key=lambda f: (f.line, f.code)):
            out.append("  %s %s:%d: %s" % (f.severity.upper(), f.code,
                                           f.line, f.message))
    for e in input_errors:
        out.append("INPUT-ERROR %s" % e)
    te = sum(r.errors for r in reports)
    tw = sum(r.warnings for r in reports)
    out.append("TOTAL %d file(s) %d error(s) %d warning(s)"
               % (len(reports), te, tw))
    return "\n".join(out)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_svg_vb_aspect",
        description="Validate standalone .svg files with an XML parser: "
                    "well-formedness, viewBox grammar, box-vs-viewBox ratio.")
    ap.add_argument("paths", nargs="+",
                    help=".svg files and/or directories to expand")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL,
                    help="relative ratio drift allowed before a ratio law "
                         "fires (default %s)" % DEFAULT_TOL)
    ap.add_argument("--strict", action="store_true",
                    help="warnings also fail the run")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--quiet", action="store_true",
                    help="one summary line only")
    ap.add_argument("--fix", action="store_true",
                    help="apply the safe fixes in place (undefined entities "
                         "-> numeric refs, root viewbox -> viewBox, root "
                         "width to the matching px value) before grading")
    args = ap.parse_args(argv)
    if args.tol < 0:
        print("INPUT-ERROR --tol must be >= 0", file=sys.stderr)
        return 2
    files, input_errors = collect_svg_files(args.paths)
    if not files:
        for e in input_errors:
            print("INPUT-ERROR %s" % e, file=sys.stderr)
        return 2
    fixes: List[Dict[str, Any]] = []
    if args.fix:
        for f in files:
            try:
                changes = fix_file(f, tol=args.tol)
            except OSError as exc:
                input_errors.append("cannot fix %s: %s" % (f, exc))
                continue
            if changes:
                fixes.append({"path": f, "changes": changes})
    reports = [check_path(f, tol=args.tol) for f in files]
    reports.sort(key=lambda r: r.path)
    te = sum(r.errors for r in reports)
    tw = sum(r.warnings for r in reports)
    if args.as_json:
        sys.stdout.write(to_json(reports, input_errors,
                                 tol=args.tol, strict=args.strict,
                                 fixes=fixes))
    elif args.quiet:
        line = "%d file(s), %d error(s), %d warning(s)" % (len(reports),
                                                           te, tw)
        if args.fix:
            line += ", %d file(s) fixed" % len(fixes)
        print(line)
    else:
        print(format_report(reports, input_errors, fixes))
    for e in input_errors:
        print("INPUT-ERROR %s" % e, file=sys.stderr)
    if te or input_errors:
        return 1
    if tw and args.strict:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
