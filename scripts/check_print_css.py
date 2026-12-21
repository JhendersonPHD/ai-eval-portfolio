#!/usr/bin/env python3
"""Wave 262 (2026-12-21) — print-CSS audit & missing page-break checker for
the recruiter-facing case-study printouts (site/case-studies/*.html).

Each case-study page doubles as a one-page PDF handout for recruiters.
This read-only checker audits the print stylesheet of every page in scope
(default: ``site/case-studies/*.html``) and reports four rules:

1. ``print_media_missing`` — no ``@media print`` block at all.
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

BREAK_CRITICAL_SUBSTRINGS = ("card", "box", "strip", "table", "figure", "kpi", "tier", "panel")


def _extract_media_print_block(html: str) -> str:
    """Concatenate every ``@media print { ... }`` block (brace-matched),
    searching inline <style> bodies only (external sheets are out of scope
    and disclosed as such in the JSON report)."""
    bodies: List[str] = []
    for style in STYLE_BLOCK_RE.findall(html):
        bodies.append(style)
    found: List[str] = []
    for body in bodies:
        for m in PRINT_BLOCK_RE.finditer(body):
            start = m.end() - 1  # at '{'
            depth = 0
            i = start
            while i < len(body):
                if body[i] == "{":
                    depth += 1
                elif body[i] == "}":
                    depth -= 1
                    if depth == 0:
                        found.append(body[start : i + 1])
                        break
                i += 1
    return "\n".join(found)


def _extract_at_page(html: str) -> str:
    bodies = STYLE_BLOCK_RE.findall(html)
    found: List[str] = []
    for body in bodies:
        for m in AT_PAGE_RE.finditer(body):
            start = m.end() - 1
            depth = 0
            i = start
            while i < len(body):
                if body[i] == "{":
                    depth += 1
                elif body[i] == "}":
                    depth -= 1
                    if depth == 0:
                        found.append(body[start : i + 1])
                        break
                i += 1
    return "\n".join(found)


def _has_external_sheets(html: str) -> bool:
    stripped = HTML_COMMENT_RE.sub("", html)
    for m in LINK_SHEET_RE.finditer(stripped):
        tag = m.group(0)
        if re.search(r"\brel\s*=\s*[\"']stylesheet[\"']", tag, re.I) and "media" not in tag.lower():
            return True
    return False


def _page_classes(html: str) -> List[str]:
    classes: List[str] = []
    for attr in CLASS_ATTR_RE.findall(html):
        for cls in attr.split():
            if cls not in classes:
                classes.append(cls)
    return classes


def audit_page(path: Path, root: Path) -> Dict[str, Any]:
    html = path.read_text(encoding="utf-8")
    stripped = HTML_COMMENT_RE.sub("", html)
    print_block = _extract_media_print_block(stripped)
    at_page = _extract_at_page(stripped)
    violations: List[Dict[str, str]] = []

    if not print_block:
        violations.append({
            "file": str(path.relative_to(root)),
            "rule": "print_media_missing",
            "detail": "no @media print block found in any inline <style>",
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
        reports = [audit_page(p, root) for p in pages]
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