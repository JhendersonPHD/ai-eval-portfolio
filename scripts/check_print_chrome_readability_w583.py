#!/usr/bin/env python3
"""check_print_chrome_readability_w583.py — case-study print chrome audit.

W262's check_print_css.py proves a page HAS a print scope that hides
SOMETHING (`print_chrome_not_hidden` = any display:none in scope). That is
vacuously satisfiable: style.css hides .nav/.cta/.skip-link for every page,
so the rule passes even when the page's OWN chrome — breadcrumb nav, the
case-study pager, the footer block — still lands on the recruiter's one-page
PDF handout. Live gap found on first audit: of the 6 case-study pages, only
qwen4-3toad hides .cs-crumb/.cs-pager inline; the other 5 rely on style.css,
which hides .cs-pager (line 1610) but NEVER .cs-crumb — so 5 of 6 printed
handouts carry a "Home / Case Studies / …" breadcrumb line above the title.
MDN (developer.mozilla.org/en-US/docs/Web/CSS/Guides/Media_queries/Printing)
names hiding header/nav chrome as the primary print stylesheet job; W262's
own docstring cites sitepoint.com/css-printer-friendly-pages for the same.

Print scope = inline <style> bodies + every linked print-relevant sheet with
@import chains, resolved exactly like W336/W340 (same helpers, imported from
check_print_css — no second resolver convention).

Laws (per page in scope, default site/case-studies/*.html):
P1 chrome_not_hidden   a chrome selector the PAGE actually uses (token match
                       against its class attributes and bare nav/header/
                       footer tags, from CHROME_SELECTORS) never receives
                       display:none in the print scope.
P2 page_margin_unsafe  the merged @page scope has no margin, or a margin
                       edge over --max-page-margin (default 20mm — a print
                       area so wide the printer clips it, or so tight it
                       reads as margin:0 on real hardware).
Every finding also lands in findings[] with rule/page/detail; output is
deterministic (sorted, no clock, no subprocess).

rc: 0 clean · 1 findings · 2 input law (no site dir / no pages in scope) ·
3 boundary (site root under ZWork/Probate/mnt backup).

Usage::

    python3 scripts/check_print_chrome_readability_w583.py            # 0/1/2
    python3 scripts/check_print_chrome_readability_w583.py --json
    python3 scripts/check_print_chrome_readability_w583.py --site <dir> --scope all
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parent.parent
if str(REPO / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO / "scripts"))

# Reuse the W336/W340 print-scope resolver verbatim: inline styles, linked
# print-relevant sheets, cycle-safe @import chains, root-relative hrefs.
from check_print_css import (  # noqa: E402
    DISPLAY_NONE_RE,
    HTML_COMMENT_RE,
    STYLE_BLOCK_RE,
    _extract_at_page,
    _extract_media_print_block,
    _external_sheet_bodies,
)

DEFAULT_SITE = REPO / "site"
BOUNDARY_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "/mnt/backup")

# (selector, human name). A selector is LIVE on a page when any of its class
# tokens appears in the page's class= attributes, or (for bare element
# selectors) the tag occurs outside script/style. Only live selectors are
# audited — hiding a class the page never uses is not that page's business.
CHROME_SELECTORS = (
    (".nav", "primary nav (header.nav)"),
    (".cs-crumb", "breadcrumb nav"),
    (".cs-pager", "case-study pager"),
    ("footer", "footer block"),
    (".skip-link", "skip link"),
)

CLASS_ATTR_RE = re.compile(r"\bclass\s*=\s*[\"']([^\"']+)[\"']", re.I)
BARE_TAG_RE = re.compile(r"<(nav|header|footer|aside)\b", re.I)
LENGTH_RE = re.compile(r"(-?\d*\.?\d+)(mm|cm|in|pt|pc|px|%)?")
# 20mm (~0.79in) upper bound per edge: beyond this the printable area is
# clipped by real printers (MDN paged-media @page margin; typical unprintable
# hardware margin is 4-6mm, so 20mm is generous, not tight).
DEFAULT_MAX_PAGE_MARGIN = 20.0
UNIT_TO_MM = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0,
              "pc": 25.4 / 6.0, "px": 0.264583}


def _live_selectors(html: str) -> List[str]:
    stripped = HTML_COMMENT_RE.sub("", html)
    body = re.sub(r"<(script|style)\b.*?</\1>", "", stripped, flags=re.S | re.I)
    classes = set()
    for attr in CLASS_ATTR_RE.findall(body):
        classes.update(c.lower() for c in attr.split())
    bare_tags = {t.lower() for t in BARE_TAG_RE.findall(body)}
    live: List[str] = []
    for selector, _name in CHROME_SELECTORS:
        if selector.startswith("."):
            token = selector[1:].lower()
            if any(c == token or c.startswith(token + "-") or f"-{token}" in c
                   or c.endswith("-" + token) for c in classes):
                live.append(selector)
        elif selector in bare_tags:
            live.append(selector)
    return live


def _page_scope_classes(html: str):
    """Classes actually present on <body>/<html> of THIS page — print rules
    qualified by a body/html class the page lacks (style.css
    `body.landing-page footer{display:none}`) hide nothing on a page without
    that class, so they must not exonerate a chrome selector."""
    stripped = HTML_COMMENT_RE.sub("", html)
    body_m = re.search(r"<body\b[^>]*\bclass\s*=\s*[\"']([^\"']+)[\"']",
                       stripped, re.I)
    html_m = re.search(r"<html\b[^>]*\bclass\s*=\s*[\"']([^\"']+)[\"']",
                       stripped, re.I)
    return ({c.lower() for c in body_m.group(1).split()} if body_m else set(),
            {c.lower() for c in html_m.group(1).split()} if html_m else set())


QUALIFIER_RE = re.compile(r"\b(html|body)\.([\w-]+)")


def _selector_hidden(print_scope: str, selector: str, body_classes,
                     html_classes) -> bool:
    """True when a rule whose prelude mentions `selector` sets display:none.

    Prelude = the text between braces; checked per-rule so a display:none
    that only names .nav does not exonerate a sibling .cs-crumb in the same
    block (W262's whole-scope regex cannot tell those apart), and so a rule
    qualified by a body/html class THIS page lacks never counts."""
    token = re.escape(selector)
    for m in re.finditer(r"(?P<pre>[^{}]+)\{(?P<body>[^{}]*)\}", print_scope):
        if not DISPLAY_NONE_RE.search(m.group("body")):
            continue
        pre = m.group("pre")
        if any(q.lower() not in (html_classes if tag == "html" else body_classes)
               for tag, q in QUALIFIER_RE.findall(pre)):
            continue
        if selector.startswith("."):
            if re.search(rf"\.{re.escape(selector[1:])}(?![\w-])", pre):
                return True
        elif re.search(rf"(^|[\s,>+~]){token}(?![\w-])", pre):
            return True
    return False


def _margin_edges(at_page: str) -> List[float]:
    """Every margin edge in mm from @page margin* declarations. Percent and
    unitless values are skipped (no absolute reading); a bad length yields
    nothing, and the caller's no-margin law still fires."""
    edges: List[float] = []
    for m in re.finditer(r"margin(?:-(?:top|bottom|left|right))?\s*:\s*([^;{}]+)",
                         at_page, re.I):
        for val in m.group(1).split():
            lm = LENGTH_RE.fullmatch(val)
            if not lm:
                continue
            unit = (lm.group(2) or "px").lower()
            if unit == "%":
                continue
            edges.append(float(lm.group(1)) * UNIT_TO_MM.get(unit, 1.0))
    return edges


def audit_page(path: Path, root: Path, site_root: Path,
               max_margin_mm: float) -> List[Dict[str, str]]:
    html = path.read_text(encoding="utf-8")
    stripped = HTML_COMMENT_RE.sub("", html)
    sheet_bodies, _parsed, _missing = _external_sheet_bodies(
        path.parent, stripped, site_root)
    bodies = STYLE_BLOCK_RE.findall(stripped) + sheet_bodies
    print_scope = _extract_media_print_block(bodies)
    rel = str(path.relative_to(root))
    findings: List[Dict[str, str]] = []
    body_classes, html_classes = _page_scope_classes(html)
    for selector in _live_selectors(html):
        if not _selector_hidden(print_scope, selector, body_classes,
                                html_classes):
            name = dict(CHROME_SELECTORS)[selector]
            findings.append({
                "rule": "P1_chrome_not_hidden", "page": rel,
                "detail": f"{name} {selector!r} is on the page but never "
                          f"display:none in the print scope (prints above/below "
                          f"the content of the recruiter PDF)",
            })
    at_page = _extract_at_page(bodies)
    edges = _margin_edges(at_page) if at_page else []
    if not edges:
        findings.append({
            "rule": "P2_page_margin_unsafe", "page": rel,
            "detail": "no @page margin length in print scope — browser "
                      "defaults vary; the one-pager clips per device",
        })
    elif max(edges) > max_margin_mm:
        findings.append({
            "rule": "P2_page_margin_unsafe", "page": rel,
            "detail": f"@page margin edge {max(edges):.1f}mm > "
                      f"{max_margin_mm:.1f}mm printable bound",
        })
    return findings


def summarize(site: Path, scope: str, max_margin_mm: float) -> Dict[str, Any]:
    pages = (sorted(site.glob("*.html")) if scope == "all"
             else sorted((site / "case-studies").glob("*.html")))
    findings: List[Dict[str, str]] = []
    for page in pages:
        findings.extend(audit_page(page, site.parent, site, max_margin_mm))
    findings.sort(key=lambda f: (f["rule"], f["page"], f["detail"]))
    by_rule: Dict[str, int] = {}
    for f in findings:
        by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + 1
    return {
        "schema": "l3-portfolio/print-chrome-readability/v1",
        "site": str(site),
        "scope": scope,
        "pages_audited": len(pages),
        "summary": {"findings": len(findings), "by_rule": by_rule},
        "findings": findings,
    }


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", type=Path, default=DEFAULT_SITE)
    ap.add_argument("--scope", choices=("case-studies", "all"),
                    default="case-studies")
    ap.add_argument("--max-page-margin", type=float,
                    default=DEFAULT_MAX_PAGE_MARGIN,
                    help="mm upper bound per @page margin edge")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    site = args.site.resolve()
    if any(str(site).startswith(pre) for pre in BOUNDARY_PREFIXES):
        print(f"BOUNDARY: refusing to audit {site} (protected tree)",
              file=sys.stderr)
        return 3
    if not site.is_dir():
        print(f"INPUT LAW: no site dir at {site}", file=sys.stderr)
        return 2
    report = summarize(site, args.scope, args.max_page_margin)
    if report["pages_audited"] == 0:
        print(f"INPUT LAW: no HTML pages in scope {args.scope} of {site}",
              file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=True))
    else:
        print(f"pages audited: {report['pages_audited']}, "
              f"findings: {report['summary']['findings']}")
        for f in report["findings"]:
            print(f"  {f['rule']}  {f['page']}: {f['detail']}")
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
