#!/usr/bin/env python3
"""Wave 503 — print-CSS page-break & hidden-nav parity checker.

The print-CSS incumbents each answer a different question and none of them
joins the two scopes per selector:

* ``check_print_css.py`` (W262) asks "does a print block exist, does it
  declare *any* display:none, is there an @page margin" — it never checks
  WHICH selector is hidden, so a print block that hides only ``.hero`` while
  ``nav`` prints passes clean.
* ``check_print_css_coverage.py`` asks "is the page's print scope reachable
  and alive" — a ledger, not a parity join.
* ``check_resume_print_budget.py`` asks "does the print scope keep atomic
  blocks together and control widows/orphans" — break-inside only.

This tool joins screen scope and print scope selector-by-selector:

P1 ERROR   nav_leaks_to_print  — a nav/chrome selector (nav, header,
        footer, .nav, .navbar, .menu, .breadcrumb, .skip-link, .toolbar,
        .pagination, .search, .toc, button, .cta, .hero) is visible on
        screen (styled in screen scope or present as markup) but NO
        @media print rule hides it (display:none / visibility:hidden).
        The nav prints.
P2 ERROR   print_only_dead     — a print rule re-shows a selector
        (display:block / visibility:visible) that screen scope hides
        (display:none) — or that has no screen counterpart at all — but
        the selector's class/tag never appears in the page markup.
        A print-only rule with nothing to render.
P4 ADVISORY heading_break_orphan — h1/h2 is styled in screen scope but
        no print rule sets break-after / page-break-after: avoid for the
        heading (or a global h1,h2 / * rule), so a heading can strand at
        the bottom of a page.
P5 ADVISORY print_hides_ghost  — a print rule hides a selector that
        never appears in the markup (parity twin of P2).

Scope: every *.html under --root (default: this repo's site/), resolving
inline <style> plus linked local stylesheets (media=all/screen/print/none).
Print scope = @media print blocks (any comma-list containing "print") plus
sheets linked with media="print". Screen scope = everything else.
Comments are stripped before parsing, so /* display:none */ never counts.

rc: 0 clean / 1 any ERROR (advisories too under --strict-advisories) /
2 bad input / 3 banned path (ZWork/Probate/koopa:/mnt/backup).
Stdlib only, read-only, deterministic sorted output, no clock.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/print-parity/v1"
DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "site"
BANNED = ("ZWork", "Probate", "koopa:/mnt/backup")

NAVISH_RE = re.compile(
    r"(?:^|[\s>+~.,#])"
    r"(?:nav|header|footer|button|"
    r"\.nav(?:bar)?|\.menu|\.breadcrumb|\.skip-link|\.toolbar|"
    r"\.pagination|\.search|\.toc|\.cta|\.hero)"
    r"(?![\w-])",
    re.I,
)
HEADING_RE = re.compile(r"(?:^|[\s>+~.,#])h[12](?![\w-])", re.I)
CLASS_RE = re.compile(r"\.([A-Za-z_][\w-]*)")
TAG_RE = re.compile(r"<([a-zA-Z][\w-]*)[\s>]")
HREF_RE = re.compile(
    r"<link\b[^>]*?\bhref\s*=\s*['\"]([^'\"]+)['\"][^>]*>", re.I | re.S)
MEDIA_ATTR_RE = re.compile(r"\bmedia\s*=\s*['\"]([^'\"]*)['\"]", re.I)
STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
DISPLAY_RE = re.compile(r"\bdisplay\s*:\s*([a-z-]+)", re.I)
VISIBILITY_RE = re.compile(r"\bvisibility\s*:\s*([a-z-]+)", re.I)
BREAK_AFTER_RE = re.compile(r"(?:page-)?break-after\s*:\s*avoid", re.I)
HIDE_VALUES = {"none"}
SHOW_VALUES = {"block", "inline", "inline-block", "flex", "grid", "table",
               "list-item", "contents"}


def _block_end(text: str, brace_at: int) -> int:
    """Index just past the matching '}' for the '{' at brace_at, or -1."""
    depth = 0
    for i in range(brace_at, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i + 1
    return -1


def _split_scopes(css: str) -> tuple[str, str]:
    """Return (screen_css, print_css) with @media blocks split by prelude.

    A comma-separated media list applies to print when ANY member is
    'print' (CSS media-list law, same as check_print_css_coverage.py).
    Non-print @media blocks stay in screen scope. @page goes to print.
    """
    css = CSS_COMMENT_RE.sub("", css)
    screen_parts: list[str] = []
    print_parts: list[str] = []
    i = 0
    n = len(css)
    while i < n:
        m = re.search(r"@media\b([^{]*)\{", css[i:], re.I)
        if not m:
            screen_parts.append(css[i:])
            break
        start = i + m.start()
        brace_at = i + m.end() - 1
        end = _block_end(css, brace_at)
        if end < 0:
            screen_parts.append(css[i:])
            break
        screen_parts.append(css[i:start])
        prelude = m.group(1).lower()
        members = [p.strip() for p in prelude.split(",")]
        body = css[brace_at + 1:end - 1]
        if any(mem == "print" or mem.startswith("print ") or
               mem.startswith("print and") for mem in members):
            print_parts.append(body)
        else:
            screen_parts.append(body)
        i = end
    # @page belongs to print scope wherever it appears.
    def _extract_page(text: str) -> tuple[str, str]:
        kept: list[str] = []
        pages: list[str] = []
        pos = 0
        for m in re.finditer(r"@page\b[^{]*\{", text, re.I):
            end = _block_end(text, m.end() - 1)
            if end < 0:
                kept.append(text[pos:])
                pos = len(text)
                break
            kept.append(text[pos:m.start()])
            pages.append(text[m.end():end - 1])
            pos = end
        kept.append(text[pos:])
        return "".join(kept), "".join(pages)

    screen_css, page_rules = _extract_page("".join(screen_parts))
    print_css, _ = _extract_page("".join(print_parts))
    return screen_css, print_css + page_rules


def _rules(css: str) -> list[tuple[str, str]]:
    """Top-level (selector, declaration-body) pairs, brace-matched."""
    out: list[tuple[str, str]] = []
    i = 0
    while True:
        m = re.search(r"\{", css[i:])
        if not m:
            break
        brace_at = i + m.start()
        end = _block_end(css, brace_at)
        if end < 0:
            break
        selector = css[i:brace_at].strip()
        if selector and not selector.startswith("@"):
            out.append((selector, css[brace_at + 1:end - 1]))
        i = end
    return out


def _display_of(body: str) -> str | None:
    m = DISPLAY_RE.search(body)
    return m.group(1).lower() if m else None


def _visibility_of(body: str) -> str | None:
    m = VISIBILITY_RE.search(body)
    return m.group(1).lower() if m else None


def _selector_keys(selector: str) -> set[str]:
    """Class names and bare tags a selector can match in markup."""
    keys: set[str] = set()
    for cls in CLASS_RE.findall(selector):
        keys.add("." + cls)
    for part in re.split(r"[\s>+~,]+", selector):
        if re.fullmatch(r"[a-zA-Z][\w-]*", part):
            keys.add(part.lower())
    return keys


def _markup_keys(html: str) -> set[str]:
    keys: set[str] = set()
    for tag in TAG_RE.findall(html):
        keys.add(tag.lower())
    for cls in re.findall(r"\bclass\s*=\s*['\"]([^'\"]+)['\"]", html, re.I):
        for token in cls.split():
            keys.add("." + token)
    return keys


def _resolve_href(href: str, base_dir: Path, root: Path) -> Path | None:
    href = href.split("?", 1)[0].split("#", 1)[0]
    if not href or "://" in href or href.startswith(("data:", "mailto:")):
        return None
    candidate = (base_dir / href).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def _page_css(page: Path, root: Path) -> tuple[str, str]:
    """(screen_css, print_css) for a page: inline + linked local sheets."""
    html = page.read_text(encoding="utf-8", errors="replace")
    stripped = HTML_COMMENT_RE.sub("", html)
    screen_parts: list[str] = []
    print_parts: list[str] = []
    for body in STYLE_RE.findall(stripped):
        s, p = _split_scopes(body)
        screen_parts.append(s)
        print_parts.append(p)
    for m in re.finditer(r"<link\b[^>]*>", stripped, re.I | re.S):
        tag = m.group(0)
        href_m = re.search(r"\bhref\s*=\s*['\"]([^'\"]+)['\"]", tag, re.I)
        if not href_m:
            continue
        rel_m = re.search(r"\brel\s*=\s*['\"]([^'\"]+)['\"]", tag, re.I)
        if not rel_m or "stylesheet" not in rel_m.group(1).lower():
            continue
        target = _resolve_href(href_m.group(1), page.parent, root)
        if target is None:
            continue
        try:
            css = target.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        media_m = MEDIA_ATTR_RE.search(tag)
        media = media_m.group(1).lower() if media_m else "all"
        members = [p.strip() for p in media.split(",")]
        if any(mem == "print" for mem in members):
            print_parts.append(css)
        elif any(mem in ("screen", "all") for mem in members) or not members:
            s, p = _split_scopes(css)
            screen_parts.append(s)
            print_parts.append(p)
        else:
            # media="handheld" etc.: neither scope; print rules inside
            # still count via the split.
            s, p = _split_scopes(css)
            screen_parts.append(s)
            print_parts.append(p)
    return "".join(screen_parts), "".join(print_parts)


def _elements(html: str) -> list[tuple[str, list[str]]]:
    """(tag, class list) for every opening tag in the markup."""
    out: list[tuple[str, list[str]]] = []
    for m in re.finditer(r"<([a-zA-Z][\w-]*)([^>]*)>", html):
        cm = re.search(r"\bclass\s*=\s*['\"]([^'\"]+)['\"]", m.group(2), re.I)
        out.append((m.group(1).lower(),
                    cm.group(1).split() if cm else []))
    return out


def audit_page(page: Path, root: Path) -> dict:
    html = HTML_COMMENT_RE.sub("", page.read_text(encoding="utf-8",
                                                  errors="replace"))
    screen_css, print_css = _page_css(page, root)
    screen_rules = _rules(screen_css)
    print_rules = _rules(print_css)
    markup = _markup_keys(html)
    rel = str(page.relative_to(root))

    # selector -> display/visibility in each scope (last rule wins, as CSS).
    screen_disp: dict[str, str] = {}
    print_disp: dict[str, str] = {}
    print_vis: dict[str, str] = {}
    for sel, body in screen_rules:
        d = _display_of(body)
        if d:
            screen_disp[sel] = d
    for sel, body in print_rules:
        d = _display_of(body)
        if d:
            print_disp[sel] = d
        v = _visibility_of(body)
        if v:
            print_vis[sel] = v

    def hidden_in_print(sel: str) -> bool:
        return (print_disp.get(sel) in HIDE_VALUES
                or print_vis.get(sel) == "hidden")

    # Tag/class hide sets per scope: a print rule hides an element when it
    # hides its tag OR any of its classes (parity across tag/class rules).
    def _hide_sets(rules: list[tuple[str, str]]) -> tuple[set[str], set[str]]:
        tags: set[str] = set()
        classes: set[str] = set()
        for sel, body in rules:
            if _display_of(body) in HIDE_VALUES or _visibility_of(body) == "hidden":
                for key in _selector_keys(sel):
                    (classes if key.startswith(".") else tags).add(key)
        return tags, classes

    print_tags, print_classes = _hide_sets(print_rules)
    screen_tags, screen_classes = _hide_sets(screen_rules)

    def _hidden(tag: str, classes: list[str], tags: set[str],
                cls: set[str]) -> bool:
        return tag in tags or any("." + c in cls for c in classes)

    findings: list[dict] = []

    # P1 nav_leaks_to_print: a nav/chrome markup element visible on screen
    # (not screen-hidden) that no print rule hides by tag or class.
    seen: set[tuple[str, str]] = set()
    for tag, classes in _elements(html):
        navish = NAVISH_RE.search(tag) or any(
            NAVISH_RE.search("." + c) for c in classes)
        if not navish:
            continue
        name = tag if NAVISH_RE.search(tag) else "." + next(
            c for c in classes if NAVISH_RE.search("." + c))
        if (tag, name) in seen:
            continue
        seen.add((tag, name))
        if _hidden(tag, classes, screen_tags, screen_classes):
            continue  # already display:none on screen; cannot print
        if _hidden(tag, classes, print_tags, print_classes):
            continue
        findings.append({
            "law": "P1", "severity": "ERROR", "file": rel, "name": name,
            "detail": f"nav/chrome element <{tag}> (classes "
                      f"{classes or 'none'}) is visible on screen but no "
                      f"@media print rule hides it by tag or class; it "
                      f"prints",
        })

    # P2 print_only_dead / P5 print_hides_ghost: print rules for selectors
    # whose markup keys never appear in the page. P2 requires a real
    # screen-hidden counterpart (a print-only element), not a global rule.
    for sel in sorted(set(print_disp) | set(print_vis)):
        keys = _selector_keys(sel)
        if not keys or keys & markup:
            continue
        if print_disp.get(sel) in SHOW_VALUES or print_vis.get(sel) == "visible":
            if screen_disp.get(sel) in HIDE_VALUES:
                findings.append({
                    "law": "P2", "severity": "ERROR", "file": rel,
                    "name": sel,
                    "detail": f"print rule re-shows '{sel}' but no markup "
                              f"key {sorted(keys)} appears in the page; "
                              f"print-only rule renders nothing",
                })
        elif hidden_in_print(sel):
            findings.append({
                "law": "P5", "severity": "ADVISORY", "file": rel,
                "name": sel,
                "detail": f"print rule hides '{sel}' but no markup key "
                          f"{sorted(keys)} appears in the page; dead hide",
            })

    # P4 heading_break_orphan: h1/h2 styled in screen scope, no print rule
    # with break-after: avoid for it (or a global h1,h2 / * rule).
    heading_sels = [s for s, _ in screen_rules if HEADING_RE.search(s)]
    if heading_sels:
        global_guard = any(
            BREAK_AFTER_RE.search(body)
            and (re.search(r"(?:^|[\s,])h[12]\b", sel, re.I)
                 or sel.strip() == "*")
            for sel, body in print_rules)
        for sel in heading_sels:
            if global_guard:
                break
            if any(sel == psel and BREAK_AFTER_RE.search(pbody)
                   for psel, pbody in print_rules):
                continue
            findings.append({
                "law": "P4", "severity": "ADVISORY", "file": rel,
                "name": sel,
                "detail": f"heading selector '{sel}' has no print "
                          f"break-after: avoid; it can strand at the "
                          f"bottom of a printed page",
            })
            break  # one advisory per page is enough signal

    return {
        "file": rel,
        "screen_rules": len(screen_rules),
        "print_rules": len(print_rules),
        "findings": findings,
    }


def audit(root: Path) -> dict:
    pages = sorted(root.rglob("*.html"))
    reports = [audit_page(p, root) for p in pages]
    findings = sorted(
        (f for r in reports for f in r["findings"]),
        key=lambda f: (f["file"], f["law"], f["name"]))
    return {
        "schema": SCHEMA,
        "root": str(root),
        "pages_audited": len(reports),
        "pages_with_print_rules": sum(1 for r in reports if r["print_rules"]),
        "findings": findings,
        "census": {
            "errors": sum(1 for f in findings if f["severity"] == "ERROR"),
            "advisories": sum(1 for f in findings
                              if f["severity"] == "ADVISORY"),
            "by_law": {law: sum(1 for f in findings if f["law"] == law)
                       for law in sorted({f["law"] for f in findings})},
        },
    }


def render_md(report: dict) -> str:
    c = report["census"]
    lines = [
        "# Print-CSS page-break & hidden-nav parity report",
        "",
        f"schema: `{SCHEMA}` · root: `{report['root']}`",
        "",
        f"- pages audited: {report['pages_audited']} "
        f"({report['pages_with_print_rules']} with print rules)",
        f"- findings: {c['errors']} ERROR, {c['advisories']} advisory "
        f"({c['by_law']})",
        "",
        "## Findings",
        "",
        "| law | severity | file | name | detail |",
        "|---|---|---|---|---|",
    ]
    for f in report["findings"]:
        lines.append(f"| {f['law']} | {f['severity']} | `{f['file']}` | "
                     f"`{f['name']}` | {f['detail']} |")
    if not report["findings"]:
        lines.append("| — | — | — | — | clean |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Print-CSS page-break & hidden-nav parity checker")
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--strict-advisories", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"root not a directory: {root}", file=sys.stderr)
        return 2
    if any(b in str(root) for b in BANNED):
        print(f"banned path: {root}", file=sys.stderr)
        return 3
    report = audit(root)
    if args.md_out:
        Path(args.md_out).write_text(render_md(report), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    if not args.md_out and not args.json_out:
        print(render_md(report))
    errors = report["census"]["errors"]
    if errors:
        return 1
    if args.strict_advisories and report["census"]["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
