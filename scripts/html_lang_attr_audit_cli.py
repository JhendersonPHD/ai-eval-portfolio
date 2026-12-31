#!/usr/bin/env python3
"""html_lang_attr_audit_cli.py — per-page ``lang`` attribute auditor (HTML -> MD/JSON).

Wave 271 (mm4_ci_portfolio). Read-only stdlib CLI that walks every local
HTML document under ``--root`` and verifies each declares a valid page-level
language, then checks EVERY in-document ``lang`` / ``xml:lang`` value against
the RFC 5646 (BCP 47) syntax. Publishing a Markdown report and a JSON payload.

The gap, verified by reading the standing language tool — not assumed:
``tools/check_canonical_hreflang.py`` (W368) judges hreflang ALTERNATE
SYMMETRY across a multilingual corpus (H1-H4, C1-C3, S1). Nothing in the repo
asserts the per-page contract of WCAG SC 3.1.1 "Language of Page" (Level A):
the root element declares a non-empty language (W3C technique H57; ACT atomic
rule ``html-page-lang-b5c3f8``), nor the H58 rule that every language
attribute in the document conforms to BCP 47.

Laws (error vs advisory split by consequence):
  L1 missing_lang       ``<html>`` declares neither ``lang`` nor ``xml:lang``
                        — SC 3.1.1 fails outright; AT falls back to the
                        user's OS language and may read the page in the
                        wrong one.
  L2 empty_lang         ``lang``/``xml:lang`` present but empty or
                        whitespace-only. ACT b5c3f8 requires NON-EMPTY;
                        ``lang=""`` resets to undefined and is a failure.
  L3 invalid_bcp47      any ``lang``/``xml:lang`` value anywhere in the
                        document is not syntactically an RFC 5646
                        Language-Tag (``english``, ``en_US``, ``en-``,
                        ``a``, ``en--US``). H58 checks EVERY declaration,
                        not just the page default; a broken in-span tag
                        makes that span read in the wrong voice.
  L4 xmllang_conflict   ``<html>`` carries both ``lang`` and ``xml:lang``
                        with different values (W3C qa-html-language-
                        declarations: polyglot documents must keep them
                        identical; divergent values split AT behaviour).
  L5 multiple_html      two or more ``<html>`` start tags — the page
                        default becomes ambiguous; last-tag attribute
                        overwrites are a known authoring accident.
  A1 fragment_not_judged no ``<html>`` element at all (no doctype needed):
                        a partial cannot declare the page default, so SC
                        3.1.1 is not judged and the page lands in
                        ``fragments_skipped`` (same convention as W121
                        ``page_h1_uniqueness_cli.py`` A5).
  A2 body_lang_hint     ``<html>`` lacks the declaration (already L1) but
                        ``<body>`` carries one — the author's intent is
                        recorded so the fix is a MOVE, not an invention.
                        H57/ACT place the page default on ``html``; a
                        body-level lang does not satisfy 3.1.1.
  A3 undefined_language page default is syntactically valid but
                        semantically void as a default: primary subtag
                        ``und`` (undetermined). Legit in alternates,
                        useless as THE page language.

Effective page language: ``lang`` wins over ``xml:lang`` (what browsers
implement); an attribute repeated on one element keeps its FIRST value,
as browsers do. Tag/attribute case does not matter (HTMLParser lowercases
names; RFC 5646 declares tags case-insensitive). ``<html/>`` written
self-closing still counts as the root declaration.

Validation is SYNTACTIC (RFC 5646 ABNF + the registered grandfathered
tags), never against the IANA subregistry: unregistered-but-well-formed
tags such as ``en-USA`` pass, wrong-shape tags fail. This matches what
the W3C validator does offline and keeps the CLI hermetic — no network,
no clock, byte-deterministic output. Nothing is ever written inside
``--root``.

External context (live search 2026-12-24):
  w3.org/WAI/WCAG22/Understanding/language-of-page.html  (SC 3.1.1 A:
    "the default human language of each Web page can be programmatically
    determined")
  w3.org/WAI/WCAG22/Techniques/html/H57  (lang on the HTML element is the
    SUFFICIENT technique; H58 checks every lang attribute against BCP 47)
  w3.org/WAI/standards-guidelines/act/rules/html-page-lang-b5c3f8  (atomic
    rule: a non-empty ``lang`` attribute on the html element)
  w3.org/International/questions/qa-html-language-declarations  (both
    lang and xml:lang must match in polyglot documents)
  rfc-editor.org/info/bcp47  (RFC 5646 syntax + grandfathered list)

Exit codes (lane convention, as in W115/W118-W121/W270): 0 clean /
1 findings (or any advisory under ``--strict-advisories``) / 2 bad
invocation or IO fault / 3 SFW law violated. Nothing is ever written on
rc 3: the L2/L3 air-gap holds by refusing to name an L2 path inside an
L3 report.

Usage:
  scripts/html_lang_attr_audit_cli.py --root site
  scripts/html_lang_attr_audit_cli.py --root site --json
  scripts/html_lang_attr_audit_cli.py --root site \
      --md-out reports/html-lang-attr-2026-12-24.md \
      --json-out reports/html-lang-attr-2026-12-24.json

Verification (W271):
  python3 scripts/html_lang_attr_audit_cli.py --root site --json
  python3 -m pytest tests/test_wave271_html_lang_attr_audit_cli.py -q
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/html-lang-attr/v1"
DEFAULT_ROOT = "site"
HTML_SUFFIXES = (".html", ".htm")

ERROR_CODES = ("L1", "L2", "L3", "L4", "L5")
ADVISORY_CODES = ("A1", "A2", "A3")
LAWS: Dict[str, str] = {
    "L1": "missing_page_lang",
    "L2": "empty_page_lang",
    "L3": "invalid_bcp47_tag",
    "L4": "xmllang_conflict",
    "L5": "multiple_html_elements",
    "A1": "fragment_not_judged",
    "A2": "body_lang_hint",
    "A3": "undefined_language_default",
}

BANNED_SFW_TOKENS = frozenset({
    "porn", "porno", "pornographic", "nudity", "nude", "nudes", "naked",
    "orgasm", "masturbation", "intercourse", "genitalia", "penis", "vulva",
    "vagina", "breasts", "nipple", "nipples", "anal", "fetish", "bondage",
    "succubus", "lewd", "erotic",
})
_WORD_RE = re.compile(r"[a-z]+")


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


# --------------------------------------------------------------------------
# RFC 5646 syntactic validation
# --------------------------------------------------------------------------

# Registered grandfathered regular tags (RFC 5646 §2.2.1 / §3.2); compared
# case-insensitively. Anything else starting with i- is NOT valid syntax.
_GRANDFATHERED = frozenset({
    "EN-GB-OED", "I-DEFAULT", "I-ENOCHIAN", "I-KLINGON", "I-LUXIANGBOTO",
    "I-MINGO", "I-NAVAJO", "SGN-BE-FR", "SGN-BE-NL", "SGN-CH-DE",
    "X-HACBIT", "X-KLINGON", "X-PIG-LATIN", "ZH-GUOYU", "ZH-HAKKA",
    "ZH-XIANG",
})
_PRIMARY_RE = re.compile(r"[A-Za-z]{2,3}|[A-Za-z]{4}|[A-Za-z]{5,8}")
_EXTLANG_RE = re.compile(r"[A-Za-z]{3}")
_SCRIPT_RE = re.compile(r"[A-Za-z]{4}")
_REGION_RE = re.compile(r"[A-Za-z]{2}|[0-9]{3}")
_VARIANT_RE = re.compile(r"[0-9][A-Za-z0-9]{3}|[A-Za-z0-9]{5,8}")
_ALNUM_1_8_RE = re.compile(r"[A-Za-z0-9]{1,8}")
_ALNUM_3_8_RE = re.compile(r"[A-Za-z0-9]{3,8}")


def is_bcp47_tag(value: str) -> bool:
    """True when *value* is syntactically an RFC 5646 Language-Tag.

    Structural check per the ABNF: primary (2-3 ALPHA, 0-3 extlangs, or
    4 / 5-8 ALPHA), then script/region/variants in order, extensions
    (singleton + 3-8 alnum, repeated), optional private use (``x-`` +
    1-8 subtags of 1-8 alnum). A hyphenless tag is valid only as a
    2-8 ALPHA primary or a grandfathered form. Underscores, empty
    subtags, stray punctuation, lone singletons and bad lengths all
    fail. Case-insensitive, as RFC 5646 §2.1.1 declares.
    """
    if not value or value.strip() != value or " " in value or "_" in value:
        return False
    if value.upper() in _GRANDFATHERED:
        return True
    parts = value.split("-")
    if any(not p for p in parts):
        return False
    first = parts[0]
    # Leading private use: "x" 1*8("-" 1*8ALNUM).
    if first.lower() == "x":
        rest = parts[1:]
        return bool(rest) and len(rest) <= 8 and all(
            _ALNUM_1_8_RE.fullmatch(p) for p in rest)
    if first.lower() == "i":
        return False                      # non-registered i-form is invalid
    if not _PRIMARY_RE.fullmatch(first):
        return False
    if len(first) >= 5 and len(parts) == 1:
        # 5-8 ALPHA primaries are "reserved for future use" (RFC 5646
        # §2.2.1); NO tag in that range is registered, so a bare
        # "english"-style token is rejected even though the ABNF allows it.
        return False
    i = 1
    # Extlang subtags: at most 3 further 3-ALPHA, only after a 2/3-ALPHA
    # primary. A 4-ALPHA next subtag is a script, never an extlang.
    if len(first) <= 3:
        while i < len(parts) and (i - 1) < 3 and _EXTLANG_RE.fullmatch(parts[i]):
            i += 1
    # Script (4 ALPHA) then region (2 ALPHA / 3 DIGIT) then variants.
    if i < len(parts) and _SCRIPT_RE.fullmatch(parts[i]):
        i += 1
    if i < len(parts) and _REGION_RE.fullmatch(parts[i]):
        i += 1
    while i < len(parts) and _VARIANT_RE.fullmatch(parts[i]):
        i += 1
    # Extensions and/or a private-use tail.
    while i < len(parts):
        tok = parts[i]
        if tok.lower() == "x":
            rest = parts[i + 1:]
            return bool(rest) and len(rest) <= 8 and all(
                _ALNUM_1_8_RE.fullmatch(p) for p in rest)
        if len(tok) == 1:
            if i + 1 < len(parts) and _ALNUM_3_8_RE.fullmatch(parts[i + 1]):
                i += 2
                while i < len(parts) and _ALNUM_3_8_RE.fullmatch(parts[i]):
                    i += 1
                continue
            return False                  # dangling singleton
        return False
    return True


def primary_subtag(tag: str) -> str:
    return tag.split("-", 1)[0].lower()


# --------------------------------------------------------------------------
# Collection
# --------------------------------------------------------------------------

@dataclass
class LangAttr:
    """One language attribute on one element."""
    element: str
    name: str          # lang | xml:lang (lowercased)
    value: str         # raw attribute value ("" when value-less)
    lineno: int

    def row(self) -> Dict[str, Any]:
        return {"element": self.element, "name": self.name,
                "value": self.value, "line": self.lineno}


@dataclass
class Doc:
    page: str
    html_tags: List[Dict[str, Optional[str]]] = field(default_factory=list)
    html_lines: List[int] = field(default_factory=list)
    lang_attrs: List[LangAttr] = field(default_factory=list)
    body_lang: List[LangAttr] = field(default_factory=list)
    parse_error: str = ""


class LangCollector(HTMLParser):
    """Collects the root declaration and every lang/xml:lang attribute."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.doc = Doc(page="")

    def _record(self, tag: str,
                attrs: List[Tuple[str, Optional[str]]]) -> None:
        table: Dict[str, Optional[str]] = {}
        for name, value in attrs:
            key = name.lower()
            if key not in table:          # first wins, as browsers do
                table[key] = value
        lineno = self.getpos()[0]
        if tag == "html":
            self.doc.html_tags.append(table)
            self.doc.html_lines.append(lineno)
        lang = table.get("lang")
        xlang = table.get("xml:lang")
        for name, raw in (("lang", lang), ("xml:lang", xlang)):
            if raw is None:
                continue
            row = LangAttr(element=tag, name=name, value=raw, lineno=lineno)
            self.doc.lang_attrs.append(row)
            if tag == "body":
                self.doc.body_lang.append(row)

    def handle_starttag(self, tag, attrs) -> None:
        self._record(tag, list(attrs))

    def handle_startendtag(self, tag, attrs) -> None:
        self._record(tag, list(attrs))


# --------------------------------------------------------------------------
# Auditing
# --------------------------------------------------------------------------

def _value_of(table: Dict[str, Optional[str]], name: str) -> Optional[str]:
    """Attribute presence vs value, tolerating bare ``lang`` (value None)."""
    if name not in table:
        return None
    raw = table[name]
    return "" if raw is None else raw


@dataclass
class Finding:
    code: str
    page: str
    line: Optional[int]
    value: str
    detail: str

    @property
    def severity(self) -> str:
        return "error" if self.code in ERROR_CODES else "advisory"

    def row(self) -> Dict[str, Any]:
        return {"code": self.code, "rule": LAWS[self.code],
                "severity": self.severity, "page": self.page,
                "line": self.line, "value": self.value,
                "detail": self.detail}


def audit_doc(doc: Doc) -> Tuple[List[Finding], Dict[str, Any]]:
    """All law rows for one document, plus its census record."""
    findings: List[Finding] = []
    d = doc.page
    html_tags = doc.html_tags
    census: Dict[str, Any] = {
        "page": d, "judged": bool(html_tags), "declared": None,
        "elements_with_lang": len({(a.element, a.lineno)
                                   for a in doc.lang_attrs}),
        "attrs_checked": len(doc.lang_attrs),
    }

    # L3: every NON-EMPTY declaration in the document, root or not, is a
    # valid BCP 47 tag. Empty values are owned by L2 on the root and are
    # legal on an inner element (``lang=""`` inherits the parent default),
    # so they never double-report here.
    for a in doc.lang_attrs:
        if not a.value.strip():
            continue
        if not is_bcp47_tag(a.value):
            shown = a.value if len(a.value) <= 40 else a.value[:37] + "..."
            findings.append(Finding(
                "L3", d, a.lineno, shown,
                f'{a.element} {a.name}="{shown}" is not a valid '
                "BCP 47 tag (RFC 5646 syntax)"))

    if not html_tags:
        # A1: a fragment cannot declare the page default; not judged.
        findings.append(Finding(
            "A1", d, None, "",
            "no <html> element — SC 3.1.1 page default not judged "
            "(fragment)"))
        return findings, census

    if len(html_tags) > 1:
        lines = ", ".join(str(n) for n in doc.html_lines)
        findings.append(Finding(
            "L5", d, doc.html_lines[1], str(len(html_tags)),
            f"{len(html_tags)} <html> elements (lines {lines}) — the page "
            "default is ambiguous"))

    root = html_tags[0]
    lang = _value_of(root, "lang")
    xlang = _value_of(root, "xml:lang")

    if lang is None and xlang is None:
        findings.append(Finding(
            "L1", d, doc.html_lines[0], "",
            "<html> declares neither lang nor xml:lang — assistive "
            "technology falls back to the user's OS language (SC 3.1.1)"))
        for a in doc.body_lang:
            if a.value.strip():
                findings.append(Finding(
                    "A2", d, a.lineno, a.value,
                    "body carries the language instead — move it to <html>"))
        return findings, census

    declared = lang if lang is not None else xlang
    if not declared.strip():
        findings.append(Finding(
            "L2", d, doc.html_lines[0], declared,
            "empty page language declaration — a non-empty lang is "
            "required (ACT b5c3f8)"))
        return findings, census

    if lang is not None and xlang is not None and \
            lang.strip().lower() != xlang.strip().lower():
        findings.append(Finding(
            "L4", d, doc.html_lines[0], f"{lang} / {xlang}",
            "lang and xml:lang disagree — keep them identical (W3C "
            "polyglot guidance)"))

    if primary_subtag(declared) == "und":
        findings.append(Finding(
            "A3", d, doc.html_lines[0], declared,
            "undetermined language as the page default is valid syntax "
            "but void intent"))

    census["declared"] = declared.lower()
    return findings, census


def iter_pages(root: Path, excludes: Sequence[str]) -> Tuple[List[Path], List[Dict[str, str]]]:
    pages: List[Path] = []
    skipped: List[Dict[str, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in HTML_SUFFIXES:
            continue
        rel = path.relative_to(root).as_posix()
        if any(fnmatch.fnmatch(rel, pat) for pat in excludes):
            skipped.append({"page": rel, "reason": "excluded"})
            continue
        pages.append(path)
    return pages, skipped


def audit(root: Path, excludes: Sequence[str]) -> Dict[str, Any]:
    pages, skipped = iter_pages(root, excludes)
    findings: List[Finding] = []
    census_rows: List[Dict[str, Any]] = []
    parse_skips: List[Dict[str, str]] = []
    judged = fragments = 0
    for path in pages:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            parse_skips.append({"page": path.relative_to(root).as_posix(),
                                "reason": f"unreadable: {exc.strerror}"})
            continue
        rel = path.relative_to(root).as_posix()
        for probe in (rel, *_tokens_for_sfw(text)):
            hit = sfw_scan(probe)
            if hit:
                raise SfwViolation(
                    f"banned token {hit!r} in {rel} — report withheld")
        collector = LangCollector()
        try:
            collector.feed(text)
            collector.close()
        except Exception as exc:                # noqa: BLE001 - never fatal
            parse_skips.append({"page": rel,
                                "reason": f"parse error: {exc}"})
            continue
        doc = collector.doc
        doc.page = rel
        rows, census = audit_doc(doc)
        findings.extend(rows)
        census_rows.append(census)
        if census["judged"]:
            judged += 1
        else:
            fragments += 1

    lang_census: Dict[str, int] = {}
    for row in census_rows:
        if row["declared"]:
            lang_census[row["declared"]] = lang_census.get(
                row["declared"], 0) + 1

    rows = [f.row() for f in sorted(
        findings, key=lambda f: (f.page, f.line or 0, f.code))]
    by_page: Dict[str, int] = {}
    for f in findings:
        if f.severity == "error":
            by_page[f.page] = by_page.get(f.page, 0) + 1
    errors = sum(1 for f in findings if f.severity == "error")
    advisories = len(findings) - errors
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f.code] = by_code.get(f.code, 0) + 1
    return {
        "schema": SCHEMA,
        "root": root.name or str(root),
        "pages_scanned": len(pages),
        "pages_judged": judged,
        "fragments_skipped": fragments,
        "pages_with_errors": len(by_page),
        "pages_clean": judged - len(by_page),
        "lang_census": dict(sorted(lang_census.items())),
        "errors": errors,
        "advisories": advisories,
        "findings_by_code": dict(sorted(by_code.items())),
        "findings_by_page": dict(sorted(by_page.items(),
                                        key=lambda kv: (-kv[1], kv[0]))),
        "findings": rows,
        "pages_skipped": parse_skips + skipped,
        "laws": LAWS,
        "rc": 0,
        "strict_advisories": False,
    }


def _tokens_for_sfw(text: str) -> List[str]:
    """Only the language-bearing vocabulary, not the whole document."""
    out: List[str] = []
    for m in re.finditer(r'(?:xml:)?lang\s*=\s*("([^"]*)"|\'([^\']*)\')',
                         text, flags=re.IGNORECASE):
        out.append(m.group(2) if m.group(2) is not None else m.group(3))
    return out


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def _cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


def render_markdown(rep: Dict[str, Any]) -> str:
    lines: List[str] = []
    push = lines.append
    push("# HTML ``lang`` attribute audit")
    push("")
    push(f"- schema: `{rep['schema']}`")
    push(f"- root: `{rep['root']}`")
    push(f"- pages scanned: {rep['pages_scanned']} "
         f"({rep['pages_judged']} judged, "
         f"{rep['fragments_skipped']} fragment(s) not judged)")
    push(f"- page defaults declared: {sum(rep['lang_census'].values())}")
    push(f"- errors: {rep['errors']}   advisories: {rep['advisories']}   "
         f"rc: {rep['rc']}")
    push("")
    push("Read-only WCAG SC 3.1.1 gate: every page declares a non-empty, "
         "RFC 5646-valid language on ``<html>`` (H57 / ACT b5c3f8), and "
         "every ``lang``/``xml:lang`` in the corpus conforms to BCP 47 "
         "(H58).")
    push("")
    if rep["lang_census"]:
        push("## Page-default language census")
        push("")
        push("|lang|pages|")
        push("|---|---|")
        for lang, count in rep["lang_census"].items():
            push(f"|`{lang}`|{count}|")
        push("")
    push("## Laws")
    push("")
    push("|code|rule|severity|count|")
    push("|---|---|---|---|")
    for code, rule in LAWS.items():
        sev = "error" if code in ERROR_CODES else "advisory"
        push(f"|`{code}`|`{rule}`|{sev}|{rep['findings_by_code'].get(code, 0)}|")
    push("")
    if rep["findings"]:
        push("## Errors")
        push("")
        push("|code|page|line|value|detail|")
        push("|---|---|---|---|---|")
        for f in rep["findings"]:
            if f["severity"] != "error":
                continue
            push(f"|`{f['code']}`|`{f['page']}`|{f['line'] or '-'}|"
                 f"`{_cell(f['value']) or '-'}`|{_cell(f['detail'])}|")
        push("")
        advisories = [f for f in rep["findings"] if f["severity"] == "advisory"]
        if advisories:
            push("## Advisories")
            push("")
            push("|code|page|line|value|detail|")
            push("|---|---|---|---|---|")
            for f in advisories:
                push(f"|`{f['code']}`|`{f['page']}`|{f['line'] or '-'}|"
                     f"`{_cell(f['value']) or '-'}`|{_cell(f['detail'])}|")
            push("")
        if rep["findings_by_page"]:
            push("## Pages by error count")
            push("")
            push("|page|errors|")
            push("|---|---|")
            for page, count in rep["findings_by_page"].items():
                push(f"|`{page}`|{count}|")
            push("")
    else:
        push("## Findings")
        push("")
        push("None. Every judged page declares one valid page language and "
             "every language attribute in the corpus conforms to BCP 47.")
        push("")
    if rep["pages_skipped"]:
        push("## Pages skipped")
        push("")
        for row in rep["pages_skipped"]:
            push(f"- `{row['page']}` — {row['reason']}")
        push("")
    push("## Verdict")
    push("")
    if rep["errors"] == 0 and rep["advisories"] == 0:
        push(f"Clean: {rep['pages_judged']} page(s) all pass SC 3.1.1 and "
             "every BCP 47 declaration is valid.")
    elif rep["errors"] == 0:
        push(f"No errors. {rep['advisories']} advisory finding(s)"
             + (" — promoted to failures by `--strict-advisories`."
                if rep["strict_advisories"] else "; rc stays 0."))
    else:
        err_pages = {f["page"] for f in rep["findings"]
                     if f["severity"] == "error"}
        push(f"{rep['errors']} error finding(s) across {len(err_pages)} "
             f"page(s) out of {rep['pages_judged']} judged.")
    push("")
    return "\n".join(lines)


def emit(text: str, out: Optional[Path]) -> None:
    if out is None:
        sys.stdout.write(text)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(root.resolve(strict=False))
        return True
    except (OSError, ValueError):
        return False


def _rc(rep: Dict[str, Any], strict: bool) -> int:
    if rep["errors"]:
        return 1
    if strict and rep["advisories"]:
        return 1
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="html_lang_attr_audit_cli.py",
        description="Audit local HTML for WCAG 3.1.1 page lang + BCP 47 validity.")
    ap.add_argument("--root", default=DEFAULT_ROOT,
                    help=f"HTML tree to audit (default {DEFAULT_ROOT})")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                    help="glob matched against the root-relative page path (repeatable)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="treat A2/A3 advisories as rc-1 failures")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON report to stdout instead of Markdown")
    ap.add_argument("--md-out", metavar="FILE", help="write the Markdown report here")
    ap.add_argument("--json-out", metavar="FILE", help="write the JSON report here")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        sys.stderr.write(f"error: --root is not a directory: {args.root}\n")
        return 2
    try:
        root = root.resolve()
    except OSError as exc:
        sys.stderr.write(f"error: cannot resolve --root: {exc}\n")
        return 2

    outs: List[Tuple[str, Path]] = []
    for flag, value in (("--md-out", args.md_out), ("--json-out", args.json_out)):
        if not value:
            continue
        path = Path(value)
        if _is_within(path, root):
            sys.stderr.write(
                f"error: {flag} must not write inside --root ({root.name}/): {value}\n")
            return 2
        outs.append((flag, path))

    try:
        rep = audit(root, args.exclude)
    except SfwViolation as exc:
        sys.stderr.write(f"SFW violation, no report written: {exc}\n")
        return 3

    rep["strict_advisories"] = bool(args.strict_advisories)
    rep["rc"] = _rc(rep, args.strict_advisories)

    payload = json.dumps(rep, indent=2, sort_keys=True) + "\n"
    if args.json:
        sys.stdout.write(payload)
    else:
        emit(render_markdown(rep), None)
    for flag, path in outs:
        emit(payload if flag == "--json-out" else render_markdown(rep), path)
    return rep["rc"]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
