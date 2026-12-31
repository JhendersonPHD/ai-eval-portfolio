#!/usr/bin/env python3
"""Wave 262 (2026-12-21) — print-CSS audit & missing page-break checker for
the recruiter-facing case-study printouts (site/case-studies/*.html).

Each case-study page doubles as a one-page PDF handout for recruiters.
This read-only checker audits the print stylesheet of every page in scope
(default: ``site/case-studies/*.html``) and reports four rules.

W336 (Wave 156, 2026-12-22): the print scope is no longer inline-only. It
is every inline ``<style>`` body PLUS the text of every linked
``<link rel="stylesheet">`` that applies in print (no ``media`` attribute,
or a media list containing ``all``/``print``), resolved relative to the
page. Remote/data URLs are skipped (air-gap: no fetch), ``@import`` chains
were NOT followed until W340 (below), and a sheet missing on disk is
disclosed
(``external_sheets_missing``), never fatal. Sources:
tools.jlvextension.com/css-print-stylesheet-generator and
expressjs.org/how-to-add-a-print-stylesheet (the two standard print-CSS
placements: a block inside the main sheet, or a linked sheet).

W340 (Wave 160, 2026-12-22): two resolution fixes. (1) Local ``@import``
chains ARE followed — cycle-safe (a resolved sheet is parsed at most once,
so cycles and diamonds terminate; breadth-first in document order), every
import resolves against the IMPORTING sheet's directory (CSS spec), and
remote/data imports stay skipped (air-gap). (2) Root-relative hrefs
(``/style.css``) resolve against the SITE ROOT — the served tree
(``--site``, or the repo's ``site/``; the same convention as
check_anchor_jsonld.py) — instead of falling through to the filesystem
root. A missing ``@import`` target is disclosed through the same
``external_sheets_missing`` channel, never fatal; every parsed sheet is
disclosed in the new ``sheets_parsed`` key (``file::href``, sorted).

1. ``print_media_missing`` — no ``@media print`` block in inline ``<style>``
   or any linked print-relevant sheet.
2. ``page_break_avoid_missing`` — a print block exists, but a break-critical
   class present on the page (substring match against ``card``, ``box``,
   ``strip``, ``table``, ``figure``, ``kpi``, ``tier``, ``panel``) has no
   ``break-inside: avoid`` (or the legacy ``page-break-inside: avoid``)
   declared in the print scope. Source: stackoverflow.com/questions/34534231
   (break-inside:avoid is the mechanism that keeps cards on one page).
3. ``print_chrome_not_hidden`` — a print block exists but never hides page
   chrome (no ``display: none`` inside it). Source:
   sitepoint.com/css-printer-friendly-pages.
4. ``page_margin_missing`` — no ``@page`` rule with a ``margin`` declaration.

Exit-code law (fail-closed, matches the W259 builder convention):
``0`` clean · ``1`` violations found · ``2`` usage or IO error.

Pure stdlib, read-only, deterministic (violations sorted by file, rule,
detail). ``--json`` prints the machine report on stdout.

Usage::

    python3 scripts/check_print_css.py                 # human summary, 0/1/2
    python3 scripts/check_print_css.py --json          # JSON report on stdout
    python3 scripts/check_print_css.py --scope all     # every site/*.html
    python3 scripts/check_print_css.py --files a.html b.html
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
DEFAULT_CASE_STUDIES = DEFAULT_SITE / "case-studies"

PRINT_BLOCK_RE = re.compile(r"@media\s+print\s*\{", re.I)
AT_PAGE_RE = re.compile(r"@page\b[^{]*\{", re.I)
BREAK_AVOID_RE = re.compile(r"(?:page-)?break-inside\s*:\s*avoid", re.I)
DISPLAY_NONE_RE = re.compile(r"display\s*:\s*none", re.I)
MARGIN_RE = re.compile(r"margin(?:-bottom|-top|-left|-right)?\s*:", re.I)
CLASS_ATTR_RE = re.compile(r"\bclass\s*=\s*[\"']([^\"']+)[\"']", re.I)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
LINK_SHEET_RE = re.compile(r"<link\b[^>]*>", re.I)
HREF_ATTR_RE = re.compile(r"\bhref\s*=\s*[\"']([^\"']+)[\"']", re.I)
MEDIA_ATTR_RE = re.compile(r"\bmedia\s*=\s*[\"']([^\"']+)[\"']", re.I)
REMOTE_SCHEMES = ("http://", "https://", "//", "data:")

CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
IMPORT_STMT_RE = re.compile(
    r"@import\s+(?:url\(\s*(?P<urlq>['\"][^'\"]+['\"]|[^'\")]+?)\s*\)"
    r"|(?P<bareq>[\"'][^\"']+[\"']))[^;]*;",
    re.I,
)

BREAK_CRITICAL_SUBSTRINGS = ("card", "box", "strip", "table", "figure", "kpi", "tier", "panel")


def _brace_matched_blocks(text: str, header_re: "re.Pattern[str]") -> List[str]:
    """Every brace-matched ``header_re ... { ... }`` block in ``text``.
    Nesting-aware: an ``@page`` inside an ``@media print`` is found by BOTH
    extractors, which is correct — each rule is evaluated in the merged
    print scope."""
    found: List[str] = []
    for m in header_re.finditer(text):
        start = m.end() - 1  # at '{'
        depth = 0
        i = start
        while i < len(text):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    found.append(text[start : i + 1])
                    break
            i += 1
    return found


def _extract_media_print_block(bodies: List[str]) -> str:
    """Concatenate every ``@media print { ... }`` block (brace-matched)
    across the FULL print scope: inline <style> bodies AND the text of
    every linked print-relevant sheet (W336)."""
    blocks: List[str] = []
    for body in bodies:
        blocks.extend(_brace_matched_blocks(body, PRINT_BLOCK_RE))
    return "\n".join(blocks)


def _extract_at_page(bodies: List[str]) -> str:
    blocks: List[str] = []
    for body in bodies:
        blocks.extend(_brace_matched_blocks(body, AT_PAGE_RE))
    return "\n".join(blocks)


def _has_external_sheets(html: str) -> bool:
    stripped = HTML_COMMENT_RE.sub("", html)
    for m in LINK_SHEET_RE.finditer(stripped):
        tag = m.group(0)
        if re.search(r"\brel\s*=\s*[\"']stylesheet[\"']", tag, re.I) and "media" not in tag.lower():
            return True
    return False


def _sheet_applies_in_print(tag: str) -> bool:
    """True when the <link> carries no media attribute (CSS default
    ``all``) or a media list containing ``all`` or ``print``. A
    screen-only sheet cannot contribute print rules, so it is skipped."""
    m = MEDIA_ATTR_RE.search(tag)
    if not m:
        return True
    return any(tok.strip().lower() in ("all", "print") for tok in m.group(1).split(","))


def _resolve_sheet_href(href: str, base_dir: Path, site_root: Path) -> Path:
    """Resolve one stylesheet href to a filesystem path. Root-relative
    hrefs (``/style.css``) resolve against the SITE ROOT — the served tree
    (W340; the same convention as check_anchor_jsonld.py) — and everything
    else against ``base_dir`` (the page for <link>, the importing sheet
    for @import). Query/fragment suffixes are stripped first."""
    rel = re.split(r"[?#]", href, 1)[0]
    if rel.startswith("/"):
        return (site_root / rel.lstrip("/")).resolve()
    return (base_dir / rel).resolve()


def _external_sheet_bodies(page_dir: Path, html: str, site_root: Path) -> tuple:
    """Resolve every print-relevant local ``<link rel="stylesheet">``
    against the page's directory AND follow local ``@import`` chains
    (W340). Returns ``(bodies, parsed_hrefs, missing_hrefs)``.

    W340 laws: a resolved sheet is parsed at most ONCE (cycle- and
    diamond-safe breadth-first walk in document order); every ``@import``
    resolves against the IMPORTING sheet's directory (CSS spec) and
    root-relative hrefs (links AND imports) against the site root;
    remote/data hrefs are skipped at every level (air-gap: no fetch); CSS
    comments are blanked before the import scan so a commented-out
    ``@import`` is ignored; a sheet or import missing on disk is disclosed,
    never fatal."""
    bodies: List[str] = []
    parsed: List[str] = []
    missing: List[str] = []
    stripped = HTML_COMMENT_RE.sub("", html)
    seen: set = set()          # resolved targets — cycle & duplicate safe
    work: List[tuple] = []     # (href_as_written, base_dir), document order
    for m in LINK_SHEET_RE.finditer(stripped):
        tag = m.group(0)
        if not re.search(r"\brel\s*=\s*[\"']stylesheet[\"']", tag, re.I):
            continue
        href_m = HREF_ATTR_RE.search(tag)
        if not href_m:
            continue
        href = href_m.group(1).strip()
        if not href or href.startswith(REMOTE_SCHEMES):
            continue
        if not _sheet_applies_in_print(tag):
            continue
        work.append((href, page_dir))
    i = 0
    while i < len(work):
        href, base = work[i]
        i += 1
        target = _resolve_sheet_href(href, base, site_root)
        if target in seen:
            continue
        seen.add(target)
        try:
            text = target.read_text(encoding="utf-8")
        except OSError:
            missing.append(href)
            continue
        parsed.append(href)
        bodies.append(text)
        for im in IMPORT_STMT_RE.finditer(CSS_COMMENT_RE.sub("", text)):
            imp = (im.group("urlq") or im.group("bareq")).strip().strip("\"'")
            if not imp or imp.startswith(REMOTE_SCHEMES):
                continue
            work.append((imp, target.parent))
    return bodies, parsed, missing


def _page_classes(html: str) -> List[str]:
    classes: List[str] = []
    for attr in CLASS_ATTR_RE.findall(html):
        for cls in attr.split():
            if cls not in classes:
                classes.append(cls)
    return classes


def audit_page(path: Path, root: Path, site_root: Path) -> Dict[str, Any]:
    html = path.read_text(encoding="utf-8")
    stripped = HTML_COMMENT_RE.sub("", html)
    sheet_bodies, sheets_parsed, sheets_missing = _external_sheet_bodies(
        path.parent, stripped, site_root)
    bodies = STYLE_BLOCK_RE.findall(stripped) + sheet_bodies
    print_block = _extract_media_print_block(bodies)
    at_page = _extract_at_page(bodies)
    violations: List[Dict[str, str]] = []

    if not print_block:
        violations.append({
            "file": str(path.relative_to(root)),
            "rule": "print_media_missing",
            "detail": "no @media print block found in inline <style> or linked "
                      "print-relevant sheets",
        })
    else:
        critical = sorted({
            cls for cls in _page_classes(stripped)
            if any(sub in cls.lower() for sub in BREAK_CRITICAL_SUBSTRINGS)
        })
        if critical and not BREAK_AVOID_RE.search(print_block):
            violations.append({
                "file": str(path.relative_to(root)),
                "rule": "page_break_avoid_missing",
                "detail": "break-critical classes without break-inside:avoid in print scope: "
                          + ", ".join(critical),
            })
        if not DISPLAY_NONE_RE.search(print_block):
            violations.append({
                "file": str(path.relative_to(root)),
                "rule": "print_chrome_not_hidden",
                "detail": "print block declares no display:none (nav/hero/CTA chrome prints)",
            })
    if not at_page or not MARGIN_RE.search(at_page):
        violations.append({
            "file": str(path.relative_to(root)),
            "rule": "page_margin_missing",
            "detail": "no @page rule with a margin declaration",
        })

    return {
        "file": str(path.relative_to(root)),
        "print_block_present": bool(print_block),
        "external_sheets": _has_external_sheets(stripped),
        "external_sheets_parsed": sheets_parsed,
        "external_sheets_missing": sheets_missing,
        "violations": violations,
    }


def resolve_scope(args: argparse.Namespace, site: Path) -> List[Path]:
    if args.files:
        return [Path(f) for f in args.files]
    if args.scope == "all":
        return sorted(site.glob("*.html"))
    return sorted((site / "case-studies").glob("*.html"))


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Print-CSS audit & page-break checker")
    ap.add_argument("--json", action="store_true", help="JSON report on stdout")
    ap.add_argument("--scope", choices=("case-studies", "all"), default="case-studies")
    ap.add_argument("--files", nargs="*", default=None, help="explicit file subset")
    ap.add_argument("--site", default=None, help="site dir override (tests)")
    args = ap.parse_args(argv)

    site = Path(args.site) if args.site else DEFAULT_SITE
    try:
        pages = resolve_scope(args, site)
        if not pages:
            print("no pages in scope", file=sys.stderr)
            return 2
        for p in pages:
            if not p.is_file():
                print(f"missing file: {p}", file=sys.stderr)
                return 2
        root = site.parent if site.name == "site" else site
        reports = [audit_page(p, root, site) for p in pages]
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2

    violations = sorted(
        (v for r in reports for v in r["violations"]),
        key=lambda v: (v["file"], v["rule"], v["detail"]),
    )
    payload = {
        "schema": "l3-portfolio/print-css-audit/v1",
        "scope": "files" if args.files else args.scope,
        "pages_audited": len(reports),
        "pages_with_print_block": sum(1 for r in reports if r["print_block_present"]),
        "external_sheet_pages": sum(1 for r in reports if r["external_sheets"]),
        "sheets_parsed": sorted(
            f"{r['file']}::{href}"
            for r in reports for href in r["external_sheets_parsed"]
        ),
        "pages_with_sheets_parsed": sum(1 for r in reports if r["external_sheets_parsed"]),
        "sheets_missing": sorted(
            f"{r['file']}::{href}"
            for r in reports for href in r["external_sheets_missing"]
        ),
        "violations": violations,
        "violation_count": len(violations),
    }
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        print(f"pages audited: {payload['pages_audited']} "
              f"(with @media print: {payload['pages_with_print_block']})")
        for v in violations:
            print(f"  {v['file']}: {v['rule']} — {v['detail']}")
        print(f"violations: {len(violations)}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
