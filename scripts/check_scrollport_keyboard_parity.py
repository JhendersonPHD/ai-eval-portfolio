#!/usr/bin/env python3
"""mm2 wave 422 — keyboard-reachability parity for NON-`.tw` scroll ports
(l3-portfolio/scrollport-keyboard-parity/v1).

The `.tw` family is fully gated (check_tw_single_wrapper, check_table_scroll_
wrap, check_all_tables_scroll: every .tw carries tabindex="0" role="region"
and an accessible name — verified 0 drift site-wide on 2026-12-30). This gate
covers the gap nobody measured: hand-rolled scroll ports with their OWN class
that declare `overflow(-x):auto|scroll` and are NOT `.tw`. A clipped region
with no focusable content and no tabindex cannot be scrolled by keyboard at
all — axe-core rule `scrollable-region-focusable`, impact "Serious", maps it
to WCAG 2.0/2.1/2.2 SC 2.1.1 (Level A).
https://dequeuniversity.com/rules/axe/4.10/scrollable-region-focusable

Laws:
  K1  error    — an unfocusable scroll port (class declared scrollable by
                 local CSS / a <style> block, or inline `overflow*:auto|scroll`)
                 that CONTAINS A <TABLE>: table cells are provable data
                 behind the clip, keyboard-only users cannot reach them
                 (WCAG 2.1.1, axe scrollable-region-focusable, Serious).
                 `hidden` panels count — interaction reveals the same markup.
  K2  advisory — an unfocusable non-table scroll port (chart wraps, <pre>
                 blocks, svg slots). axe measures RENDERED overflow; static
                 analysis cannot prove the content actually clips, so this is
                 a backlog census (377 site-wide on 2026-12-30), never a
                 build failure.
  K3  advisory — a port that IS focusable (tabindex) but has no accessible
                 name (aria-label/aria-labelledby/title): screen-reader Tab
                 users land in an unlabelled region mid-page.

Exemptions (deliberate, pinned in tests):
  - `.tw` wrappers — sibling gates own them; this file must not double-report.
  - `overflow: hidden` / `clip` — no scroll port exists.
  - ports containing any focusable descendant (a[href], button, input,
    select, textarea, [tabindex]) — axe's own exemption: the user can Tab
    inside and arrow/scroll from there (oss-tools-hub .jdt-wrap: 112 controls).

Read-only: never writes site/*, stdlib only, offline (remote stylesheet links
never count — an unreachable declaration is not evidence). Reuses the W416
sibling's CSS scroll-class extractor so the two gates share one definition of
"this class scrolls".

rc 0 clean | 1 K1 (or K2 with --strict-advisories) | 2 InputLaw | 3 SfwViolation.

CLI: python3 scripts/check_scrollport_keyboard_parity.py [--root site]
     [--exclude GLOB] [--strict-advisories] [--json] [--md-out F] [--json-out F]
     [--quiet]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

SCHEMA = "l3-portfolio/scrollport-keyboard-parity/v1"
SIBLING = "check_tw_single_wrapper.py"
TW_CLASS = "tw"

ERR_LAWS = ("K1",)
ADV_LAWS = ("K2", "K3")

FOCUSABLE_DESC_RE = re.compile(
    r'<(a\b[^>]*\bhref=|button\b|input\b|select\b|textarea\b|summary\b)'
    r'|[^>]*\btabindex\s*=\s*"0"', re.I)
TABINDEX_RE = re.compile(r"\btabindex\s*=", re.I)
NAME_RE = re.compile(r"\baria-(label|labelledby)\s*=|\btitle\s*=", re.I)
ATTR_CLASS_RE = re.compile(r'\bclass\s*=\s*"([^"]*)"')
ATTR_STYLE_RE = re.compile(r'\bstyle\s*=\s*"([^"]*)"')
OPEN_TAG_RE = re.compile(
    r"<(div|section|figure|main|ul|ol|pre)\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>",
    re.I)
CLOSE_NAME = {t: f"</{t}>" for t in
              ("div", "section", "figure", "main", "ul", "ol", "pre")}


class InputLaw(Exception):
    """Bad invocation or unreadable corpus — rc 2, fail-closed."""


def _load_sibling():
    spec = importlib.util.spec_from_file_location(
        "w422_parity_sibling", Path(__file__).resolve().parent / SIBLING)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise InputLaw(f"cannot load module {SIBLING}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def inner_span(html: str, open_m: re.Match) -> Tuple[int, int]:
    """(start, end) of the element's inner text via tag-depth matching.

    Void-ish children cannot close a block element, so only same-name open/
    close tags change depth. Falls back to +8000 chars if unbalanced (we then
    still see the first focusable descendant, never fewer)."""
    tag = open_m.group(1).lower()
    depth, i = 1, open_m.end()
    pat = re.compile(rf"<(/?){tag}\b", re.I)
    while i < len(html):
        m = pat.search(html, i)
        if not m:
            return open_m.end(), min(len(html), open_m.end() + 8000)
        depth += -1 if m.group(1) else 1
        i = m.end()
        if depth == 0:
            return open_m.end(), m.start()
    return open_m.end(), min(len(html), open_m.end() + 8000)


def is_port(attrs: str, scroll_classes: Set[str]) -> Set[str] | None:
    """Class tokens of a non-.tw scroll port declared in this attrs, else None."""
    cls = ATTR_CLASS_RE.search(attrs)
    toks = set(cls.group(1).split()) if cls else set()
    if TW_CLASS in toks:
        return None
    style = ATTR_STYLE_RE.search(attrs)
    inline = bool(style and re.search(
        r"overflow(?:-[xy])?\s*:\s*(auto|scroll)", style.group(1), re.I))
    if inline or (toks & scroll_classes):
        return toks
    return None


def count_ports(html: str, scroll_classes: Set[str]) -> int:
    return sum(1 for m in OPEN_TAG_RE.finditer(html)
               if is_port(m.group(2), scroll_classes) is not None)


def judge_page(rel: str, html: str, scroll_classes: Set[str]) -> List[dict]:
    out: List[dict] = []
    for m in OPEN_TAG_RE.finditer(html):
        attrs = m.group(2)
        cls = ATTR_CLASS_RE.search(attrs)
        cls_tokens = set(cls.group(1).split()) if cls else set()
        if TW_CLASS in cls_tokens:
            continue  # sibling gates own .tw; never double-report
        style = ATTR_STYLE_RE.search(attrs)
        inline_scroll = bool(style and re.search(
            r"overflow(?:-x|-y)?\s*:\s*(auto|scroll)", style.group(1), re.I))
        cls_scroll = bool(cls_tokens & scroll_classes)
        if not (inline_scroll or cls_scroll):
            continue
        line = html.count("\n", 0, m.start()) + 1
        if TABINDEX_RE.search(attrs):
            if not NAME_RE.search(attrs):
                out.append({"law": "K3", "page": rel, "line": line,
                            "severity": "advisory",
                            "detail": ("scroll port is focusable but has no "
                                       "accessible name; a screen-reader Tab "
                                       "stops in an unlabelled region — add "
                                       'aria-label="Scrollable <what>"')})
            continue
        start, end = inner_span(html, m)
        if FOCUSABLE_DESC_RE.search(html[start:end]):
            continue  # axe exemption: focusable content inside is reachable
        label = f" class=\"{' '.join(sorted(cls_tokens))}\"" if cls_tokens \
            else " (inline style)"
        has_table = "<table" in html[start:end].lower()
        out.append({
            "law": "K1" if has_table else "K2",
            "page": rel, "line": line,
            "severity": "error" if has_table else "advisory",
            "detail": (f"<{m.group(1)}{label}> at line {line} wraps a "
                       "<table> in its OWN scroll port (not the `.tw` "
                       "convention) with no tabindex and no focusable "
                       "descendant: keyboard users cannot reach the clipped "
                       "cells — WCAG 2.1.1 (axe scrollable-region-focusable, "
                       "Serious); fix: tabindex=\"0\" role=\"region\" "
                       'aria-label=...') if has_table else (
                f"<{m.group(1)}{label}> at line {line} is an unfocusable "
                "scroll port with no focusable descendant; static analysis "
                "cannot prove its content actually clips (axe measures "
                "rendered overflow), so this is backlog, not a build error — "
                "if it does clip, keyboard users miss it: WCAG 2.1.1")})
    return out


def main(argv: List[str] | None = None) -> int:
    """CLI entry: rc 2 fail-closed on InputLaw, mirroring the sibling."""
    try:
        return _main(argv)
    except InputLaw as e:
        print(f"INPUT LAW: {e}", file=sys.stderr)
        return 2


def _main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="keyboard-reachability parity for non-.tw scroll ports")
    ap.add_argument("--root", default="site")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    sib = _load_sibling()
    root = Path(args.root)
    if not root.is_dir():
        raise InputLaw(f"--root is not a directory: {root}")
    try:
        files = sib.walk_html(root, args.exclude)
    except AttributeError:
        files = sorted(root.rglob("*.html"))
    cache: Dict[Path, Set[str]] = {}
    findings: List[dict] = []
    n_ports = 0
    for f in files:
        html = f.read_text(encoding="utf-8", errors="replace")
        page_classes = sib.page_scroll_classes(f, html, root, cache)
        n_ports += count_ports(html, page_classes)
        findings += judge_page(str(f.relative_to(root)), html, page_classes)
    errors = [d for d in findings if d["law"] in ERR_LAWS]
    advs = [d for d in findings if d["law"] in ADV_LAWS]
    payload = {
        "schema": SCHEMA, "root": str(root), "files": len(files),
        "non_tw_scroll_ports": n_ports,
        "summary": {"errors": len(errors), "advisories": len(advs)},
        "findings": findings,
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"scroll-port keyboard parity ({SCHEMA})")
        print(f"  files {len(files)} | non-.tw scroll ports {n_ports} | "
              f"K1 {len(errors)} | K2 {len(advs)}")
        for d in findings:
            print(f"  {d['law']} {d['page']}:{d['line']}: {d['detail']}")
        if not findings:
            print("  OK every non-.tw scroll port is keyboard-reachable "
                  "(tabindex or focusable content)")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if args.md_out:
        lines = [f"# Scroll-port keyboard parity (`{SCHEMA}`)", "",
                 f"root `{root}` | files {len(files)} | non-.tw ports "
                 f"{n_ports} | errors {len(errors)} | advisories {len(advs)}",
                 ""]
        lines += [f"- `{d['law']}` **{d['page']}:{d['line']}** — {d['detail']}"
                  for d in findings] or ["No findings."]
        Path(args.md_out).write_text("\n".join(lines) + "\n",
                                     encoding="utf-8")
    if errors:
        return 1
    if advs and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except InputLaw as e:
        print(f"INPUT LAW: {e}", file=sys.stderr)
        sys.exit(2)
