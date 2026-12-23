#!/usr/bin/env python3
"""check_css_dupes.py — unused CSS custom-property & duplicate-selector-block
auditor for the static portfolio corpus (CSS + HTML, rendered to Markdown).

Companion to W176's ``check_css_custom_props.py`` (U1/A1 over the same
corpus): this CLI adds law D2 (duplicate selector blocks) while re-implementing
the unused-variable judgment (D1) so ONE report covers both task surfaces.
Best-practice anchor: identical selector blocks are a merge candidate in CSS
minification pipelines (devutils.run, "CSS/JS Minification & Tree-Shaking",
2026-10-04: "Merging identical selector blocks and removing redundant
semicolons"); stylelint's no-duplicate-selectors counts a block INSIDE an
@media as a duplicate of the same block OUTSIDE it (CSS-Nesting resolution),
so D2 groups per page, never per at-rule context. Theme duplication across
files mirrors W176's A1 precedent.

Corpus: every non-hidden ``*.css`` and ``*.html`` under ``--site``
(default: the sibling ``site/`` directory), RECURSIVE (rglob), sorted.

Laws — findings (move rc to 2):
  D1 custom_prop_unused — a ``--name`` declared in a CSS file or an HTML
     <style> block (or anywhere in a CSS file) with ZERO ``var(--name)``
     references anywhere in the corpus. One finding per unused TOKEN,
     anchored at its first declaration.
  D2 duplicate_selector_block — the same selector (whitespace-normalized)
     with the SAME declaration body (whitespace-normalized, order-preserving)
     appearing 2+ times in the SAME page. One finding per occurrence past the
     first, anchored at that occurrence's line; detail names the first line.
     Same selector with DIFFERENT bodies is legal cascade, never flagged.
     Nested at-rules (@media/@supports/@layer/@scope) are parsed into their
     inner rules; @keyframes/@font-face bodies are skipped (leaf blocks).

Advisories (never move rc; W262 split):
  A1 cross_file_duplicate_selector_block — the same normalized selector +
     body block appears in 2+ DISTINCT pages (theme duplication across
     files; merge candidate, like W176's A1).

Precedence / quirks (each pinned by test_css_dupes_audit.py):
  - Custom properties are CASE-SENSITIVE (css-variables-1): var(--FOO) does
    NOT satisfy --foo.
  - Comments are stripped before BOTH scans (newlines preserved so line
    numbers stay true): /* --dead: 1px */ is not a declaration and
    /* var(--live) */ is not a reference.
  - var( --x , 3px ) — whitespace and fallbacks — counts as a reference.
  - A token referenced only from inside another token's value still counts
    as referenced; a declaration in a CSS value (--x: 0 0 var(--y)) credits
    --y.
  - Declarations in HTML come from the whole-file text scan (style
    attributes, <style> blocks and JS template strings all count); a
    declaration pattern ``--name:`` is matched corpus-wide.
  - Selector and declaration-block comparison is whitespace-normalized:
    a duplicate written across lines still matches a one-line duplicate.
  - Duplicate selectors with different bodies = legal cascade (not D2);
    three identical occurrences produce TWO findings (every occurrence
    past the first).
  - read_error law R0: an unreadable file is counted and skipped, never
    aborts the scan.
  - Exit codes: 0 clean / 2 findings / 1 bad --site.

Schema: l3-portfolio/css-dupes/v1
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SCHEMA = "l3-portfolio/css-dupes/v1"
DEFAULT_SITE = Path(__file__).resolve().parent.parent / "site"
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
REPORT_STEM = "css-dupes-audit"

_RECURSIVE_AT = frozenset({"media", "supports", "layer", "scope"})
_DECL_RE = re.compile(r"--([A-Za-z0-9_-]+)\s*:")
_VAR_RE = re.compile(r"var\(\s*--([A-Za-z0-9_-]+)")


def _norm_ws(text: str) -> str:
    """Collapse all whitespace runs to single spaces, stripped."""
    return " ".join(text.split())


def _line_of(text: str, pos: int) -> int:
    """1-based line number of ``text[pos]``."""
    return text.count("\n", 0, pos) + 1


def strip_comments(text: str) -> str:
    """Blank /*...*/ comments (newlines preserved), keeping string literals
    intact so braces/semicolons inside quotes never fool the scanner."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j]))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                if text[j] == "\\":
                    j += 1
                j += 1
            j = min(j + 1, n)
            out.append(text[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _norm_decls(body: str) -> str:
    """Normalized declaration body: split on ';', collapse whitespace per
    declaration, drop empties, rejoin in ORDER (order-preserving)."""
    decls = [_norm_ws(d) for d in body.split(";")]
    return ";".join(d for d in decls if d)


def parse_blocks(text: str, base_line: int = 0):
    """Yield (selector_raw, body_raw, line) for every style rule in
    ``text``. ``base_line`` is the number of newlines BEFORE ``text`` in the
    original file (0-based line offset), so nested at-rule bodies report true
    file lines. Recursive at-rules are descended into; other at-rule bodies
    are skipped. Nested blocks inside style rules are also yielded (their own
    selectors)."""
    out = []
    n = len(text)
    i = 0
    start = 0
    while i < n:
        if text[i] == "{":
            sel = text[start:i].strip()
            depth = 1
            j = i + 1
            while j < n and depth:
                ch = text[j]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                j += 1
            body = text[i + 1:j - 1]
            line = text.count("\n", 0, i) + base_line + 1
            if sel.startswith("@"):
                head = _norm_ws(sel[1:])
                name = head.split()[0].lower() if head else ""
                if name in _RECURSIVE_AT:
                    out.extend(parse_blocks(
                        body, base_line + text.count("\n", 0, i + 1)))
            elif sel:
                out.append((sel, body, line))
                out.extend(parse_blocks(
                    body, base_line + text.count("\n", 0, i + 1)))
            start = j
            i = j
        else:
            i += 1
    return out


def _finding(page: str, law: str, kind: str, line: int, detail: str) -> dict:
    return {"page": page, "law": law, "kind": kind, "line": line,
            "detail": detail}


def _advisory(page: str, kind: str, line: int, detail: str) -> dict:
    return {"page": page, "kind": kind, "line": line, "detail": detail}


def scan(site: Path) -> dict:
    """Read-only scan of ``site/**/*.css`` + ``site/**/*.html``; return the
    measurement dict (schema l3-portfolio/css-dupes/v1)."""
    css_files = sorted(p for p in site.rglob("*.css") if p.is_file())
    html_files = sorted(p for p in site.rglob("*.html") if p.is_file())

    read_errors = 0
    texts: dict[str, str] = {}
    for path in css_files + html_files:
        page = path.relative_to(site).as_posix()
        try:
            texts[page] = strip_comments(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            read_errors += 1

    # ---- D1 inputs: declarations + references (whole-file scans) ----
    decls: dict[str, list[tuple[str, int]]] = {}
    refs: set[str] = set()
    for page, text in texts.items():
        for m in _DECL_RE.finditer(text):
            decls.setdefault(m.group(1), []).append((page, _line_of(text, m.start())))
        for m in _VAR_RE.finditer(text):
            refs.add(m.group(1))

    findings: list[dict] = []
    advisories: list[dict] = []

    for name, locations in decls.items():
        if name not in refs:
            page, line = sorted(locations)[0]
            others = ", ".join(f"{p}:{ln}" for p, ln in sorted(locations)[1:])
            detail = f"--{name} declared at {page}:{line}"
            if others:
                detail += f" (also {others})"
            detail += "; zero var() references corpus-wide"
            findings.append(_finding(page, "D1", "custom_prop_unused", line, detail))

    # ---- D2 / A1 inputs: selector blocks per page ----
    _STYLE_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)
    by_key: dict[tuple[str, str], dict[str, list[int]]] = {}
    for page, text in texts.items():
        if page.endswith(".css"):
            sources = [(text, 0)]
        else:
            sources = [(m.group(1), text.count("\n", 0, m.start(1)))
                       for m in _STYLE_RE.finditer(text)]
        for block, line_offset in sources:
            for sel, body, line in parse_blocks(block, line_offset):
                by_key.setdefault((" ".join(sel.split()), _norm_decls(body)),
                                  {}).setdefault(page, []).append(line)

    for (sel, _body), pages in sorted(by_key.items()):
        for page, lines in sorted(pages.items()):
            if len(lines) > 1:
                first = lines[0]
                for line in lines[1:]:
                    findings.append(_finding(
                        page, "D2", "duplicate_selector_block", line,
                        f"{sel} repeats its identical block (first at line {first})"))
        if len(pages) > 1:
            where = ", ".join(sorted(pages))
            for page in sorted(pages):
                line = pages[page][0]
                advisories.append(_advisory(
                    page, "cross_file_duplicate_selector_block", line,
                    f"{sel} block identical in {len(pages)} pages ({where})"))

    findings.sort(key=lambda f: (f["page"], f["law"], f["kind"], f["line"], f["detail"]))
    advisories.sort(key=lambda a: (a["page"], a["kind"], a["line"], a["detail"]))

    by_kind: dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1

    return {
        "schema": SCHEMA,
        "site": str(site),
        "css_files": len(css_files),
        "html_files": len(html_files),
        "read_errors": read_errors,
        "custom_props_declared": len(decls),
        "var_refs_distinct": len(refs),
        "findings": findings,
        "advisories": advisories,
        "by_kind": dict(sorted(by_kind.items())),
        "clean": not findings,
    }


def rc_of(report: dict) -> int:
    return 2 if report["findings"] else 0


def render_md(report: dict) -> str:
    lines = [
        "# CSS unused-vars & duplicate-selector audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- site: `{report['site']}`",
        f"- CSS files: {report['css_files']}; HTML files: {report['html_files']}",
        f"- custom props declared: {report['custom_props_declared']}; "
        f"distinct var() refs: {report['var_refs_distinct']}",
        f"- read errors: {report['read_errors']}",
        f"- findings: {len(report['findings'])}; advisories: {len(report['advisories'])}",
        f"- by_kind: `{json.dumps(report['by_kind'])}`",
        f"- clean: {report['clean']}",
        "",
    ]
    if report["findings"]:
        lines += ["## Findings", "", "| page | law | kind | line | detail |",
                  "|---|---|---|---|---|"]
        for f in report["findings"]:
            lines.append(f"| {f['page']} | {f['law']} | {f['kind']} | "
                         f"{f['line']} | {f['detail']} |")
        lines.append("")
    if report["advisories"]:
        lines += ["## Advisories", "", "| page | kind | line | detail |",
                  "|---|---|---|---|"]
        for a in report["advisories"]:
            lines.append(f"| {a['page']} | {a['kind']} | {a['line']} | "
                         f"{a['detail']} |")
        lines.append("")
    return "\n".join(lines)


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", type=Path, default=DEFAULT_SITE)
    ap.add_argument("--json", action="store_true",
                    help="print the measurement dict as JSON")
    ap.add_argument("--md", action="store_true",
                    help=f"write reports/{REPORT_STEM}.{{md,json}}")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    site = args.site
    if not site.is_dir():
        if not args.quiet:
            print(f"error: --site not a directory: {site}", flush=True)
        return 1

    report = scan(site)
    rc = rc_of(report)

    if args.json:
        print(json.dumps(report, indent=1, ensure_ascii=False))
    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        md_path = REPORTS_DIR / f"{REPORT_STEM}.md"
        json_path = REPORTS_DIR / f"{REPORT_STEM}.json"
        md_path.write_text(render_md(report), encoding="utf-8")
        json_path.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n",
                             encoding="utf-8")
        if not args.quiet:
            print(f"wrote {md_path}")
            print(f"wrote {json_path}")
    if not args.json and not args.quiet:
        print(render_md(report))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())