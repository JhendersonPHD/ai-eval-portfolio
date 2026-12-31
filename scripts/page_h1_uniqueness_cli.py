"""page_h1_uniqueness_cli.py — per-page H1 uniqueness auditor.

Wave 121 (mm2_visual_media_qa). Read-only stdlib CLI that parses every local
HTML page and verifies each declares EXACTLY ONE non-empty ``<h1>`` element,
publishing a Markdown report and a JSON payload.

The gap, verified by reading the standing heading tools — not assumed:
W118 ``heading_outline_depth_cli.py`` judges outline DEPTH and AT
reachability (are headings nested, do they reach an assistive-tech user) and
W177 ``check_a11y_headings.py`` judges heading SKIP order (h2 after h1 with
no h2 between). Neither asserts the page-level contract "exactly one
non-empty h1": W118 counts h1 entries in the OUTLINE (an h1 hidden with
aria-hidden leaves the outline but stays in the DOM), and W177's skip rule is
silent on a page that declares three h1s or zero. The uniqueness axis — one
page, one title element — was unowned.

Laws (error vs advisory split by consequence):
  E1 missing_h1          page declares zero non-empty h1 elements
  E2 multiple_h1         page declares two or more non-empty h1 elements
  A1 h1_hidden           a counted h1 carries ``hidden`` or
                         ``aria-hidden="true"`` (declared, but invisible)
  A2 h1_in_template      an h1 sits inside ``<template>`` — inert content
                         that is never rendered, so it does NOT count toward
                         declared/uniqueness
  A3 h1_in_svg           an h1 sits inside ``<svg>`` — foreign content, not
                         an HTML heading at all
  A4 h1_whitespace_only  empty/whitespace-only h1 element(s) alongside at
                         least one non-empty h1 (cleanup, not a contract
                         break: the page still declares exactly one)
  A5 fragment_not_judged one row per fragment page (no doctype AND no
                         ``<html>`` tag): a partial cannot declare a page
                         title, so uniqueness is not judged and the page is
                         counted in ``fragments_skipped`` instead.

"Non-empty" is the whole contract: ``<h1></h1>`` and ``<h1>   </h1>`` declare
nothing; ``<h1><span>Title &amp; co</span></h1>`` declares one (text is
extracted across nested markup, character references resolved). Tag case and
attribute order do not matter (HTMLParser lowercases); an h1 left open at EOF
is still judged (``finalize`` closes it).

External context (live search 2026-12-24): WCAG 1.3.1 Info and Relationships
(Level A) is the standard home of the rule — accessknight.com/wcag/missing-h1
scores a missing-or-multiple h1 as a serious violation because the h1 anchors
the heading outline assistive technology depends on; rocketvalidator.com
recommends "exactly one per page to describe the main topic or title".

Exit codes (lane convention, as in W115/W118/W119/W120): 0 clean / 1
findings (or any advisory under --strict-advisories) / 2 bad invocation or
IO fault / 3 SFW law violated. Nothing is ever written on rc 3: the L2/L3
air-gap holds by refusing to name an L2 path inside an L3 report. The CLI
never writes inside the scanned tree, uses no network and no clock — output
is byte-deterministic.

Usage:
  scripts/page_h1_uniqueness_cli.py --root site
  scripts/page_h1_uniqueness_cli.py --root site --json
  scripts/page_h1_uniqueness_cli.py --root site \
      --md-out reports/page-h1-uniqueness.md \
      --json-out reports/page-h1-uniqueness.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/page-h1-uniqueness/v1"

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

LAWS = {
    "E1": "missing_h1",
    "E2": "multiple_h1",
    "A1": "h1_hidden",
    "A2": "h1_in_template",
    "A3": "h1_in_svg",
    "A4": "h1_whitespace_only",
    "A5": "fragment_not_judged",
}
ERROR_LAWS = ("E1", "E2")


class InputLaw(Exception):
    """Bad invocation: missing root, no candidates, unreadable file."""


class SfwViolation(Exception):
    """L2/L3 air-gap law: an explicit token in a path or in the report."""


@dataclass
class H1Record:
    """One ``<h1>`` element as parsed: its text, source line, and context."""

    line: int
    text: str
    hidden: bool
    in_template: bool
    in_svg: bool

    @property
    def nonempty(self) -> bool:
        return bool(self.text)


class PageH1Parser(HTMLParser):
    """Collect every ``<h1>`` with its text, line number, and context flags.

    ``<template>`` and ``<svg>`` depth is tracked so an h1 inside either can
    be reported (A2/A3) without counting toward the rendered contract.
    Comments never reach ``handle_data``, so commented-out h1s are invisible
    by construction. ``<script>``/``<style>`` run in CDATA mode, so markup
    inside them is data, not tags.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.saw_doctype = False
        self.saw_html = False
        self.records: List[H1Record] = []
        self._depth = 0
        self._parts: List[str] = []
        self._line = 0
        self._hidden = False
        self._in_template = False
        self._in_svg = False
        self._template_depth = 0
        self._svg_depth = 0

    def handle_decl(self, decl: str) -> None:  # noqa: ARG002
        self.saw_doctype = True

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        d = dict(attrs)
        if tag == "html":
            self.saw_html = True
        elif tag == "svg":
            self._svg_depth += 1
        elif tag == "template":
            self._template_depth += 1
        elif tag == "h1":
            if self._depth == 0:
                self._line = self.getpos()[0]
                self._hidden = ("hidden" in d
                                or d.get("aria-hidden") == "true")
                self._in_template = self._template_depth > 0
                self._in_svg = self._svg_depth > 0
                self._parts = []
            self._depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "svg":
            self._svg_depth = max(0, self._svg_depth - 1)
        elif tag == "template":
            self._template_depth = max(0, self._template_depth - 1)
        elif tag == "h1" and self._depth > 0:
            self._depth -= 1
            if self._depth == 0:
                self._flush()

    def handle_data(self, data: str) -> None:
        if self._depth > 0:
            self._parts.append(data)

    def _flush(self) -> None:
        self.records.append(H1Record(
            line=self._line,
            text="".join(self._parts).strip(),
            hidden=self._hidden,
            in_template=self._in_template,
            in_svg=self._in_svg))
        self._parts = []

    def finalize(self) -> None:
        """Close an h1 left open at EOF so malformed pages are still judged."""
        if self._depth > 0:
            self._flush()
            self._depth = 0


@dataclass
class Finding:
    law: str
    path: str
    detail: str
    line: int

    def as_dict(self) -> dict:
        return {"law": self.law, "name": LAWS[self.law], "path": self.path,
                "line": self.line, "detail": self.detail}


@dataclass
class Report:
    census: Dict[str, Any]
    findings: List[Finding]

    @property
    def errors(self) -> List[Finding]:
        return [f for f in self.findings if f.law in ERROR_LAWS]

    @property
    def advisories(self) -> List[Finding]:
        return [f for f in self.findings if f.law not in ERROR_LAWS]


def sfw_scan(text: str) -> Optional[str]:
    low = text.lower()
    for tok in sorted(BANNED_SFW_TOKENS):
        if tok in low:
            return tok
    return None


def _clip(text: str, n: int = 72) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= n else flat[: n - 3] + "..."


def _lines_of(records: Sequence[H1Record]) -> str:
    return ", ".join(f"line {r.line}" for r in records)


def iter_html(root: Path, exclude: Sequence[str]) -> List[Path]:
    if not root.exists():
        raise InputLaw(f"root does not exist: {root}")
    if not root.is_dir():
        raise InputLaw(f"root is not a directory: {root}")
    out: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            rel = os.path.relpath(os.path.join(dirpath, name), root)
            low = rel.lower()
            if any(x in low for x in exclude):
                continue
            if name.startswith("."):
                continue
            if not low.endswith(".html"):
                continue
            sfw = sfw_scan(rel)
            if sfw:
                raise SfwViolation(f"{sfw} in path {rel}")
            out.append(Path(rel))
    return out


def judge_page(rel: Path, root: Path) -> Tuple[List[Finding], Dict[str, Any]]:
    """Parse one page, return (findings for this page, census facts)."""
    path = root / rel
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputLaw(f"unreadable {rel}: {exc}") from exc
    facts: Dict[str, Any] = {
        "size": path.stat().st_size,
        "fragment": False,
        "h1_total": 0,
        "rendered_nonempty": 0,
        "empty_h1": 0,
        "hidden_h1": 0,
        "template_h1": 0,
        "svg_h1": 0,
    }
    parser = PageH1Parser()
    try:
        parser.feed(text)
        parser.close()
    except AssertionError as exc:  # HTMLParser marks malformed input
        raise InputLaw(f"unparseable {rel}: {exc}") from exc
    parser.finalize()

    if not parser.saw_doctype and not parser.saw_html:
        facts["fragment"] = True
        return [Finding(
            "A5", str(rel),
            "fragment: no doctype and no <html> tag; a partial cannot "
            "declare a page title, so h1 uniqueness is not judged", 0)], facts

    records = parser.records
    rendered = [r for r in records if not r.in_template and not r.in_svg]
    nonempty = [r for r in rendered if r.nonempty]
    empty_total = sum(1 for r in records if not r.nonempty)
    facts.update({
        "h1_total": len(records),
        "rendered_nonempty": len(nonempty),
        "empty_h1": empty_total,
        "hidden_h1": sum(1 for r in nonempty if r.hidden),
        "template_h1": sum(1 for r in records
                           if r.in_template and not r.in_svg and r.nonempty),
        "svg_h1": sum(1 for r in records if r.in_svg and r.nonempty),
    })

    findings: List[Finding] = []
    if not nonempty:
        empties = [r for r in records if not r.nonempty]
        detail = "0 non-empty h1 elements"
        if empties:
            detail += (f" ({len(empties)} empty h1 element(s), first at "
                       f"line {empties[0].line})")
        findings.append(Finding(
            "E1", str(rel), detail,
            empties[0].line if empties else 0))
    elif len(nonempty) > 1:
        listed = "; ".join(f"line {r.line} \"{_clip(r.text)}\""
                           for r in nonempty)
        findings.append(Finding(
            "E2", str(rel),
            f"{len(nonempty)} non-empty h1 elements: {listed}",
            nonempty[0].line))
    hidden = [r for r in nonempty if r.hidden]
    if hidden:
        findings.append(Finding(
            "A1", str(rel),
            "counted h1 hidden from AT: " + _lines_of(hidden),
            hidden[0].line))
    tmpl = [r for r in records
            if r.in_template and not r.in_svg and r.nonempty]
    if tmpl:
        findings.append(Finding(
            "A2", str(rel),
            "h1 inside <template> (inert; does not count toward the "
            "contract): " + _lines_of(tmpl),
            tmpl[0].line))
    svg = [r for r in records if r.in_svg and r.nonempty]
    if svg:
        findings.append(Finding(
            "A3", str(rel),
            "h1 inside <svg> (foreign content, not an HTML heading): "
            + _lines_of(svg),
            svg[0].line))
    if empty_total and nonempty:
        first_empty = next(r.line for r in records if not r.nonempty)
        findings.append(Finding(
            "A4", str(rel),
            f"{empty_total} empty/whitespace-only h1 element(s) alongside "
            f"{len(nonempty)} non-empty h1",
            first_empty))
    return findings, facts


def build_report(root: Path, exclude: Sequence[str]) -> Report:
    cands = iter_html(root, exclude)
    if not cands:
        raise InputLaw(f"no .html candidates under {root}")
    findings: List[Finding] = []
    census: Dict[str, Any] = {
        "html_files": len(cands),
        "pages_judged": 0,
        "fragments_skipped": 0,
        "pages_with_one_h1": 0,
        "pages_missing_h1": 0,
        "pages_multiple_h1": 0,
        "h1_total": 0,
        "empty_h1_total": 0,
        "hidden_h1_total": 0,
        "template_h1_total": 0,
        "svg_h1_total": 0,
        "bytes_read": 0,
    }
    for rel in cands:
        file_findings, facts = judge_page(rel, root)
        census["bytes_read"] = int(census["bytes_read"]) + int(facts["size"])
        census["h1_total"] = int(census["h1_total"]) + int(facts["h1_total"])
        census["empty_h1_total"] = (int(census["empty_h1_total"])
                                    + int(facts["empty_h1"]))
        census["hidden_h1_total"] = (int(census["hidden_h1_total"])
                                     + int(facts["hidden_h1"]))
        census["template_h1_total"] = (int(census["template_h1_total"])
                                       + int(facts["template_h1"]))
        census["svg_h1_total"] = (int(census["svg_h1_total"])
                                  + int(facts["svg_h1"]))
        if facts["fragment"]:
            census["fragments_skipped"] = int(census["fragments_skipped"]) + 1
        else:
            census["pages_judged"] = int(census["pages_judged"]) + 1
            n = int(facts["rendered_nonempty"])
            if n == 1:
                census["pages_with_one_h1"] = \
                    int(census["pages_with_one_h1"]) + 1
            elif n == 0:
                census["pages_missing_h1"] = \
                    int(census["pages_missing_h1"]) + 1
            else:
                census["pages_multiple_h1"] = \
                    int(census["pages_multiple_h1"]) + 1
        findings.extend(file_findings)
    findings.sort(key=lambda f: (f.law, f.path))
    return Report(census, findings)


def _law_summary(items: Sequence[Finding]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for f in items:
        out[f.law] = out.get(f.law, 0) + 1
    return dict(sorted(out.items()))


def as_json(rep: Report, root: Path, strict: bool) -> Dict[str, Any]:
    errs = rep.errors
    advs = rep.advisories
    return {
        "schema": SCHEMA,
        "root": str(root),
        "census": rep.census,
        "law_names": dict(LAWS),
        "error_laws": list(ERROR_LAWS),
        "errors_by_law": _law_summary(errs),
        "advisories_by_law": _law_summary(advs),
        "errors": [f.as_dict() for f in errs],
        "advisories": [f.as_dict() for f in advs],
        "counts": {"errors": len(errs), "advisories": len(advs)},
        "strict_advisories": strict,
        "exit_code": 1 if (errs or (strict and advs)) else 0,
    }


def _table(rows: List[List[str]], header: List[str]) -> List[str]:
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return out


def render_md(census: Dict[str, Any], errors: List[Finding],
              advisories: List[Finding], limit: int, strict: bool,
              root: Path) -> str:
    lines: List[str] = ["# Page H1 uniqueness", ""]
    lines.append(f"Schema `{SCHEMA}` · root `{root}`")
    lines.append("")
    lines.append(
        f"**Scanned** {census['html_files']} html · "
        f"**judged** {census['pages_judged']} · "
        f"**fragments skipped** {census['fragments_skipped']} · "
        f"**exactly one h1** {census['pages_with_one_h1']} · "
        f"**missing h1** {census['pages_missing_h1']} · "
        f"**multiple h1** {census['pages_multiple_h1']} · "
        f"**h1 elements** {census['h1_total']} · "
        f"**empty h1** {census['empty_h1_total']} · "
        f"**hidden h1** {census['hidden_h1_total']}")
    lines.append("")
    err_laws = _law_summary(errors)
    adv_laws = _law_summary(advisories)
    lines.append(
        f"Errors **{len(errors)}** "
        f"({', '.join(f'{k} {v}' for k, v in err_laws.items()) or 'none'})"
        f" · Advisories **{len(advisories)}** "
        f"({', '.join(f'{k} {v}' for k, v in adv_laws.items()) or 'none'})"
        + (" · advisories GATE the exit code (--strict-advisories)"
           if strict else ""))
    lines.append("")
    if errors:
        lines.append("## Findings")
        lines.append("")
        rows = [[f.law, f"`{f.path}`",
                 str(f.line) if f.line else "—", f.detail]
                for f in errors[:limit]]
        lines += _table(rows, ["law", "page", "line", "why"])
        if len(errors) > limit:
            lines.append("")
            lines.append(f"_{len(errors) - limit} more finding row(s) in "
                         f"the JSON payload; raise `--limit` to print "
                         f"them._")
        lines.append("")
    if advisories:
        lines.append("## Advisories")
        lines.append("")
        rows = [[f.law, f"`{f.path}`", f.detail] for f in advisories[:limit]]
        lines += _table(rows, ["law", "page", "note"])
        if len(advisories) > limit:
            lines.append("")
            lines.append(f"_{len(advisories) - limit} more advisory row(s) "
                         f"in the JSON payload._")
        lines.append("")
    lines.append("_Read-only: one parse per page, nothing written inside "
                 "the scanned tree, no network, no clock; byte-deterministic_"
                 "._")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="page_h1_uniqueness_cli.py",
        description="Verify each HTML page declares exactly one non-empty "
                    "h1 element.")
    ap.add_argument("--root", default="site",
                    help="directory to scan (default site)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="substring path filter (repeatable)")
    ap.add_argument("--limit", type=int, default=40,
                    help="rows per table in the Markdown report")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories fail the gate like errors")
    ap.add_argument("--json", action="store_true", dest="json_stdout",
                    help="print the JSON payload instead of Markdown")
    ap.add_argument("--json-out", default=None, help="write JSON payload here")
    ap.add_argument("--md-out", default=None, help="write Markdown report here")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout")
    try:
        args = ap.parse_args(argv)
    except SystemExit:
        return 2
    if args.limit < 0:
        print("usage: --limit must be >= 0", file=sys.stderr)
        return 2
    root = Path(args.root)
    try:
        rep = build_report(root, args.exclude)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as exc:
        print(f"SFW fail-closed: {exc}. No report written.", file=sys.stderr)
        return 3
    payload = as_json(rep, root, args.strict_advisories)
    md = render_md(rep.census, rep.errors, rep.advisories, args.limit,
                   args.strict_advisories, root)
    blob = json.dumps(payload, indent=1, sort_keys=True)
    if sfw_scan(md) or sfw_scan(blob):
        print("SFW fail-closed: banned token in report. No report written.",
              file=sys.stderr)
        return 3
    if args.md_out:
        try:
            Path(args.md_out).write_text(md, encoding="utf-8")
        except OSError as exc:
            print(f"IO fault: {exc}", file=sys.stderr)
            return 2
    if args.json_out:
        try:
            Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"IO fault: {exc}", file=sys.stderr)
            return 2
    if not args.quiet:
        print(blob if args.json_stdout else md)
    return int(payload["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
