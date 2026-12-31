#!/usr/bin/env python3
"""port_html_head_doc_cli.py — the <head> document contract gate (offline, stdlib).

Wave 453 (mm4_ci_portfolio). Scans local HTML pages and enforces the
document-level head contract that decides WHETHER a page is parsed and
decoded correctly at all: doctype, ``<html lang>``, UTF-8 meta charset
(including the 1024-byte placement rule), and a single ``<title>``.

Why this gate, verified by reading the incumbents — not assumed:
  * ``scripts/html_lang_attr_audit_cli.py`` (W271) judges lang values deeply
    (RFC 5646 syntax, xml:lang conflicts, multiple <html>) but NEVER looks at
    charset, doctype, or title. It also decodes files as UTF-8 first, so it
    cannot see what browsers do with non-UTF-8 or late declarations.
  * ``scripts/check_seo_meta.py`` R2 judges the title VALUE across pages
    (exists / non-empty / unique site-wide) with a regex that captures only
    the first ``<title>`` — a page shipping TWO title elements never trips
    it, and no tool anywhere in the repo judges the meta charset at all
    (the only charset hits are generator boilerplate).
The head contract is what the portfolio-overhaul templates must pass before
publishing: a missing charset or a stray second title is invisible to every
standing gate.

Sources (fetched 2026-12-28):
  * W3C "Declaring character encodings in HTML" — the declaration "should
    fit completely within the first 1024 bytes" —
    https://www.w3.org/International/questions/qa-html-encoding-declarations.en
  * Lighthouse best-practices ``charset`` audit (same 1024-byte rule, load
    performance) — https://developer.chrome.com/docs/lighthouse/best-practices/charset/
  * WCAG SC 3.1.1 + technique H57 (page language on ``<html>``).

Laws (severity split by consequence):
  G1 html_lang_missing   no ``<html>`` element, or it carries no non-empty
                         ``lang``/``xml:lang`` — SC 3.1.1 fails; presence
                         gate only, W271 owns value syntax.
  G2 charset_missing     no ``<meta charset>`` and no pragma form — the
                         browser falls back to its locale default; a
                         non-ASCII page can render mojibake.
  G3 charset_not_utf8    a declaration naming an encoding other than UTF-8
                         — the fleet is UTF-8 end to end; any other label
                         reinterprets every non-ASCII byte.
  G4 charset_late        the complete declaration tag does not end within
                         the first 1024 bytes of the raw byte stream —
                         beyond the sniffing window the declaration is
                         IGNORED, so the page effectively has none.
  G5 charset_conflict    two or more declarations naming DIFFERENT
                         encodings — which one wins depends on parser
                         restart behaviour; undefined text.
  G6 title_duplicate     two or more ``<title>`` elements — the first is
                         displayed, the rest are silently dead weight that
                         future maintainers will edit by mistake.
  G7 doctype_missing     no ``<!DOCTYPE html>`` — quirks mode changes box
                         sizing and line heights, so every CSS audit run
                         against the page measures a different layout.
  A1 title_missing       no ``<title>`` — error-classified by
                         check_seo_meta R2; advisory here to avoid double
                         ownership while keeping the contract complete.
  A2 title_outside_head  a title element outside ``<head>``.
  A3 charset_redundant   repeated IDENTICAL declarations — harmless but a
                         template-copy smell.
  A4 xmllang_only        page language declared via ``xml:lang`` only —
                         valid for XHTML, not the HTML5 convention.

Pages with no ``<html>`` element at all are FRAGMENTS: the head contract
belongs to their includer, so they are counted, not judged (same convention
as W271 A1). Byte offsets for G4/G5 measure the raw stream — exactly the
window the prescriptive parser sniffs.

Foreign content: a ``<title>`` inside ``<svg>``/``<math>`` is the element's
accessible name (SVG title), not a document title — counted in
``svg_titles_not_judged``, never fed to G6/A2 (live pages ship dozens of
inline SVGs each; without this split the gate cries wolf everywhere).
``<foreignObject>`` re-enters HTML content and is judged normally.

EXIT: 0 clean / 1 findings (advisories alone only with --strict) /
2 input error. Output is deterministic: rows sorted by
(file, line, col, law), summary counts stable, no timestamps.

USAGE
  scripts/port_html_head_doc_cli.py --root site
  scripts/port_html_head_doc_cli.py --root site --md out/head.md
  scripts/port_html_head_doc_cli.py --page site/index.html
  scripts/port_html_head_doc_cli.py --root site --strict --max-rows 50
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SUPPORTED_LAWS: Tuple[str, ...] = ("G1", "G2", "G3", "G4", "G5", "G6", "G7",
                                   "A1", "A2", "A3", "A4")
ERROR_LAWS = frozenset(("G1", "G2", "G3", "G4", "G5", "G6", "G7"))
SNIFF_WINDOW = 1024

LAW_TITLES: Dict[str, str] = {
    "G1": "html element lacks a non-empty lang/xml:lang",
    "G2": "no meta charset declaration",
    "G3": "charset declaration is not UTF-8",
    "G4": "charset declaration ends after the first 1024 bytes",
    "G5": "conflicting charset declarations",
    "G6": "duplicate <title> elements",
    "G7": "missing <!DOCTYPE html>",
    "A1": "no <title> element (owner: check_seo_meta R2)",
    "A2": "<title> outside <head>",
    "A3": "redundant identical charset declarations",
    "A4": "page language via xml:lang only",
}

# charset declarations live in the raw ASCII case; judge the BYTE stream so
# G4 measures the actual sniffing window (utf-8 == ascii for valid tags).
_META_RE = re.compile(rb"<meta\b[^>]*?>", re.I)
_CHARSET_ATTR_RE = re.compile(rb"""charset\s*=\s*["']?\s*([A-Za-z0-9._:-]+)""", re.I)
_EQUIV_RE = re.compile(r"""http-equiv\s*=\s*["']?\s*content-type\b""", re.I)
_COMMENT_RE = re.compile(rb"<!--.*?-->", re.S)


def _blank_comments(raw: bytes) -> bytes:
    """Replace comment bytes with spaces so offset-preserving scans ignore
    commented-out declarations, exactly like the prescan does."""
    def sub(m: "re.Match[bytes]") -> bytes:
        return re.sub(rb"[^ \t\r\n]", b" ", m.group(0))
    return _COMMENT_RE.sub(sub, raw)


class Finding:
    __slots__ = ("law", "rel", "line", "col", "detail")

    def __init__(self, law: str, rel: str, line: int, col: int, detail: str):
        self.law, self.rel, self.line, self.col, self.detail = law, rel, line, col, detail

    @property
    def severity(self) -> str:
        return "error" if self.law in ERROR_LAWS else "advisory"

    def sort_key(self) -> Tuple[str, int, int, str]:
        return (self.rel, self.line, self.col, self.law)

    def as_row(self) -> Dict[str, object]:
        return {"file": self.rel, "line": self.line, "column": self.col,
                "law": self.law, "severity": self.severity,
                "title": LAW_TITLES[self.law], "detail": self.detail}


def _norm_encoding(name: str) -> str:
    """WHATWG-ish encoding-key normalisation: alphanumeric only, lowered."""
    return "".join(ch for ch in name.lower() if ch.isalnum())


def _line_col(text: str, pos: int) -> Tuple[int, int]:
    line = text.count("\n", 0, pos) + 1
    start = text.rfind("\n", 0, pos) + 1
    return line, pos - start + 1


class _HeadParser(HTMLParser):
    """Collects head-contract facts from the decoded text (positions)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_declared = False
        self.has_lang = False
        self.has_xml_lang_only = False
        self.doctype = False
        self.fragment = False          # saw no <html> start tag at all
        self.title_spans: List[Tuple[int, int, bool]] = []  # line, col, in_head
        self._in_head = False
        self._title_open: Optional[int] = None
        self._title_line: int = 1
        self._title_col: int = 1
        self._foreign = 0             # depth inside <svg>/<math> (foreign content)
        self._in_fobj = False         # foreignObject re-enters HTML content
        self.svg_titles = 0           # census: SVG accessible titles, not judged

    def _outside_html_title(self) -> bool:
        # A <title> inside <svg>/<math> is the element's accessible name
        # (SVG 1.1 <title>), NOT a document title — foreign content ends
        # again inside <foreignObject>.
        return self._foreign > 0 and not self._in_fobj

    def _foreign_open(self, tag: str) -> None:
        if tag in ("svg", "math"):
            self._foreign += 1
        elif tag == "foreignobject":
            self._in_fobj = True

    def _foreign_close(self, tag: str) -> None:
        if tag in ("svg", "math"):
            self._foreign = max(0, self._foreign - 1)
            if self._foreign == 0:
                self._in_fobj = False
        elif tag == "foreignobject":
            self._in_fobj = False

    def handle_starttag(self, tag: str, attrs) -> None:
        d = {}
        for k, v in attrs:
            if k not in d:            # duplicate attribute keeps FIRST (browser rule)
                d[k] = v
        if tag == "html":
            self.html_declared = True
            lang = (d.get("lang") or "").strip()
            xlink = (d.get("xml:lang") or "").strip()
            if lang or xlink:
                self.has_lang = True
            if xlink and not lang:
                self.has_xml_lang_only = True
        elif tag == "head":
            self._in_head = True
        self._foreign_open(tag)
        if tag == "title":
            if self._outside_html_title():
                self.svg_titles += 1  # SVG accessible name: census, not judged
            elif self._title_open is None:
                line, col = self.getpos()
                self._title_open = line
                self._title_line, self._title_col = line, col + 1  # 1-based report

    def handle_startendtag(self, tag: str, attrs) -> None:
        if tag == "title":
            if self._outside_html_title():
                self.svg_titles += 1
            else:
                line, col = self.getpos()
                self.title_spans.append((line, col + 1, self._in_head))
            return
        self._foreign_open(tag)       # <svg/> self-closes immediately
        if tag in ("svg", "math"):
            self._foreign_close(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == "head":
            self._in_head = False
        if tag == "title":
            if self._outside_html_title():
                return                # closes an SVG title, not the document one
            if self._title_open is not None:
                self.title_spans.append((self._title_line, self._title_col, self._in_head))
                self._title_open = None
        self._foreign_close(tag)

    def handle_decl(self, decl: str) -> None:
        if decl.lower().startswith("doctype"):
            self.doctype = True


def scan_text(rel: str, raw: bytes, findings: List[Finding],
              stats: Optional[Dict[str, int]] = None) -> str:
    """Judge one document; returns 'fragment' or 'page'. Optional ``stats``
    dict receives the svg_titles census (foreign-content titles)."""
    text = raw.decode("utf-8", errors="replace")
    parser = _HeadParser()
    try:
        parser.feed(text)
        parser.close()
    except Exception:
        pass                          # malformed HTML: judge what was seen
    if stats is not None:
        stats["svg_titles"] = stats.get("svg_titles", 0) + parser.svg_titles
    if not parser.html_declared:
        parser.fragment = True
    if parser.fragment:
        return "fragment"

    if not parser.has_lang:
        findings.append(Finding("G1", rel, 1, 1,
                                "<html> declares no lang/xml:lang — SC 3.1.1 (H57)"))
    elif parser.has_xml_lang_only:
        findings.append(Finding("A4", rel, 1, 1,
                                "page language via xml:lang only; HTML5 convention is lang="))
    if not parser.doctype:
        findings.append(Finding("G7", rel, 1, 1,
                                "no <!DOCTYPE html> — the page renders in quirks mode"))

    # -- charset: judge the raw byte stream (the sniffing window is bytes);
    #    comments are blanked offset-preservingly, matching the prescan --
    stream = _blank_comments(raw)
    declarations: List[Tuple[int, int, str]] = []  # start,end,named_encoding(""=pragma-no-charset)
    for m in _META_RE.finditer(stream):
        tag = m.group(0)
        cm = _CHARSET_ATTR_RE.search(tag)
        if cm:
            declarations.append((m.start(), m.end(),
                                 cm.group(1).decode("ascii", "replace")))
        elif _EQUIV_RE.search(tag.decode("ascii", "replace")):
            declarations.append((m.start(), m.end(), ""))
    named = {_norm_encoding(e) for _, _, e in declarations if e}
    utf8_tags = [d for d in declarations if _norm_encoding(d[2]) == "utf8"]
    if not declarations:
        findings.append(Finding("G2", rel, 1, 1,
                                "no <meta charset> nor content-type pragma in the document"))
    else:
        if len(named) > 1:
            findings.append(Finding("G5", rel, 1, 1,
                                    "conflicting charset declarations: %s"
                                    % ", ".join(sorted(named))))
        elif named and named != {"utf8"}:
            findings.append(Finding("G3", rel, 1, 1,
                                    "charset declares '%s'; fleet contract is UTF-8"
                                    % sorted(named)[0]))
        for start, end, enc in declarations:
            if end > SNIFF_WINDOW:
                line, col = _line_col(text, min(start, len(text)))
                findings.append(Finding("G4", rel, line, col,
                                        "charset tag ends at byte %d > %d — beyond the "
                                        "sniffing window the declaration is ignored "
                                        "(W3C qa / Lighthouse charset)"
                                        % (end, SNIFF_WINDOW)))
        if len(utf8_tags) > 1:
            findings.append(Finding("A3", rel, 1, 1,
                                    "%d identical UTF-8 charset declarations (template "
                                    "copy smell)" % len(utf8_tags)))

    # -- title --
    if not parser.title_spans:
        findings.append(Finding("A1", rel, 1, 1,
                                "no <title> element — check_seo_meta R2 owns the error class"))
    elif len(parser.title_spans) > 1:
        first = parser.title_spans[0]
        extra = len(parser.title_spans) - 1
        findings.append(Finding("G6", rel, first[0], first[1],
                                "%d extra <title> element(s) — only the first displays" % extra))
    for line, col, in_head in parser.title_spans:
        if not in_head:
            findings.append(Finding("A2", rel, line, col,
                                    "<title> appears outside <head>"))
    return "page"


def iter_html(root: Path) -> List[Path]:
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def run(root: Optional[Path], page: Optional[Path], strict: bool,
        max_rows: int) -> Tuple[int, List[Finding], Dict[str, int]]:
    files: List[Path] = []
    if page is not None:
        files = [page]
    elif root is not None:
        files = iter_html(root)
    base = (root if root is not None else (page.parent if page is not None else Path(".")))
    findings: List[Finding] = []
    census = {"pages": 0, "fragments": 0, "bytes": 0, "svg_titles": 0}
    for p in files:
        try:
            raw = p.read_bytes()
        except OSError as exc:
            print("INPUT ERROR: cannot read %s: %s" % (p, exc), file=sys.stderr)
            return 2, [], census
        rel = str(p.relative_to(base)) if p.is_relative_to(base) else str(p)
        census["bytes"] += len(raw)
        kind = scan_text(rel, raw, findings, census)
        census["pages" if kind == "page" else "fragments"] += 1
    findings.sort(key=lambda f: f.sort_key())
    errors = sum(1 for f in findings if f.severity == "error")
    advisories = len(findings) - errors
    census["errors"], census["advisories"] = errors, advisories
    if errors or (strict and advisories):
        return 1, findings[:max_rows], census
    return 0, findings[:max_rows], census


def render_md(findings: List[Finding], census: Dict[str, int],
              root: Optional[Path], page: Optional[Path], strict: bool) -> str:
    scope = str(page) if page is not None else str(root)
    out = ["# port_html_head_doc_cli report", "",
           "|field|value|", "|---|---|",
           "|scope|`%s`|" % scope,
           "|pages|%d|" % census["pages"],
           "|fragments_skipped|%d|" % census["fragments"],
           "|svg_titles_not_judged|%d|" % census.get("svg_titles", 0),
           "|sha256_output|`%s`|" % hashlib.sha256(
               "\n".join("%s:%d:%d:%s" % (f.rel, f.line, f.col, f.law)
                         for f in findings).encode("utf-8")).hexdigest()[:16],
           "|errors|%d|" % census["errors"],
           "|advisories|%d|" % census["advisories"],
           "|strict|%s|" % strict,
           "", "|file|line:col|law|severity|detail|", "|---|---|---|---|---|"]
    for f in findings:
        out.append("|`%s`|%d:%d|`%s`|%s|%s|" % (f.rel, f.line, f.col, f.law,
                                                f.severity, f.detail))
    out += ["", "|law|class|title|", "|---|---|---|"]
    for code in SUPPORTED_LAWS:
        out.append("|`%s`|%s|%s|" % (code, "error" if code in ERROR_LAWS else "advisory",
                                     LAW_TITLES[code]))
    return "\n".join(out) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="HTML <head> document contract gate: doctype, lang presence, "
                    "UTF-8 charset (1024-byte window, conflicts), single <title>.")
    scope = ap.add_mutually_exclusive_group(required=True)
    scope.add_argument("--root", help="directory scanned recursively for *.html")
    scope.add_argument("--page", help="single HTML file (overrides --root layout)")
    ap.add_argument("--md", help="write the Markdown report here")
    ap.add_argument("--strict", action="store_true",
                    help="advisories alone also fail (rc 1)")
    ap.add_argument("--max-rows", type=int, default=200)
    args = ap.parse_args(argv)

    root = Path(args.root) if args.root else None
    page = Path(args.page) if args.page else None
    if root is not None and not root.is_dir():
        print("INPUT ERROR: --root is not a directory: %s" % root, file=sys.stderr)
        return 2
    if page is not None and not page.is_file():
        print("INPUT ERROR: --page is not a file: %s" % page, file=sys.stderr)
        return 2
    if args.max_rows < 1:
        print("INPUT ERROR: --max-rows must be >= 1", file=sys.stderr)
        return 2

    rc, findings, census = run(root, page, args.strict, args.max_rows)
    if rc == 2:
        return rc
    text = render_md(findings, census, root, page, args.strict)
    if args.md:
        out = Path(args.md)
        if out.parent.is_dir():
            out.write_text(text, encoding="utf-8")
        else:
            print("INPUT ERROR: --md parent does not exist: %s" % out.parent, file=sys.stderr)
            return 2
    shown = len(findings)
    print("pages=%d fragments=%d errors=%d advisories=%d shown=%d rc=%d"
          % (census["pages"], census["fragments"], census["errors"],
             census["advisories"], shown, rc))
    for f in findings:
        print("  %s:%d:%d %s %s: %s" % (f.rel, f.line, f.col, f.law, f.severity, f.detail))
    return rc


if __name__ == "__main__":
    sys.exit(main())
