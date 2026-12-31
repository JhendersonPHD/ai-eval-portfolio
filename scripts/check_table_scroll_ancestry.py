#!/usr/bin/env python3
"""Site-wide table scroll-ancestry + exec-lead gate (Wave 419).

check_all_tables_scroll.py (W894/W413) proves a focusable labelled scroll
region appears within 400 chars BEFORE each <table>. It cannot see nesting:
a wrapper inside an already-scrolling wrapper passes it, and the table then
has TWO horizontal scroll ancestors. The outer one is dead weight: the inner
wrapper is capped at max-width:100% so it can never overflow the outer, yet
both carry overscroll-behavior-x:contain (no chaining), so the reader pays
two tab stops and hears the same data announced twice.

Laws, per page under site/ (recursive — W413's lesson):

  A1 one-scroll-path    a <table> has at most ONE scroll-capable ancestor.
                        A scroll ancestor is an element whose class matches a
                        CSS rule setting overflow/overflow-x to auto|scroll
                        (site/style.css or the page's own <style>), whose
                        class ends in -table-scroll / -table-wrap (the
                        style.css attribute-suffix rules), or whose inline
                        style sets it. Zero ancestors is legal ONLY inside
                        <main>, where `main table:not(.tw table)...` scrolls
                        the table itself; outside <main> with zero is drift.
  A2 focusable-label    every scroll ancestor of a table carries
                        tabindex="0" + role="region" + aria-label: the thing
                        that actually moves is the thing announced.
  A3 bluf-before-scroll  a page's exec-summary opens BEFORE its first <table>
                        — on a 390px phone the answer comes before the
                        horizontal-scroll work.
  A4 air-gap            exec-summary blocks carry no RFC1918 address and no
                        ZWork / Probate / GlassThorn token.

Ancestry comes from a real tokenizer (html.parser) snapshot of the open-element
stack at each <table>, not a regex window or a div-depth heuristic: unclosed
<td>/<li> cannot corrupt it, and non-div wrappers (section/figure/nav) count.

Two counts are INVENTORY, not law (reported, never failing): `dead_wrapper`
(a table that self-scrolls via the global main rule while ALSO inside a
wrapper — the wrapper adds a border and a tab stop but no scroll) and
`band_double` (a bare div/section directly wrapping a table that already has
a wrapper ancestor — style.css makes any `div:has(> table)` scroll at
641-900px, so that band gets a second path).

Stdlib only. Exit 0 aligned, 1 drift, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

VOID = {"br", "img", "hr", "input", "meta", "link", "source", "area", "col",
        "embed", "param", "track", "wbr", "base"}
SCROLL_BODY = re.compile(r"overflow(?:-x)?\s*:\s*(?:auto|scroll)")
CLASS_RE = re.compile(r"\.([A-Za-z][A-Za-z0-9_-]*)")
SUFFIX_RE = re.compile(r'\[class\$="(-[A-Za-z0-9_-]+)"\]')
TABLE_RE = re.compile(r"<table\b", re.I)
EXEC_RE = re.compile(r'<(section|div)\s+class="exec-summary"[^>]*>', re.I)
AIRGAP_RE = re.compile(
    r"\b(?:10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})\b")
# the global rule's :not() list — a table inside one of these does NOT self-scroll
SELF_SCROLL_EXEMPT = {"tw", "oc-wrap", "ar-scroll", "ck-table-wrap"}


def strip_css_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _selector_list(sel: str) -> list[str]:
    """Split a selector list on top-level commas, ignoring those inside ()."""
    out, depth, cur = [], 0, ""
    for ch in sel:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [s.strip() for s in out if s.strip()]


def _last_compound(part: str) -> str:
    """The subject compound: everything after the last top-level combinator."""
    depth, last = 0, 0
    for i, ch in enumerate(part):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and ch in " >+~\t\n":
            last = i + 1
    return part[last:]


def scroll_rules(css: str) -> tuple[set[str], set[str]]:
    """(class tokens, class suffixes) whose rule makes an element scrollable.

    @media preludes are skipped as selectors; their inner rules still count
    (the wrapper scrolls at that breakpoint).
    """
    classes: set[str] = set()
    suffixes: set[str] = set()
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", strip_css_comments(css)):
        sel, body = m.group(1).strip(), m.group(2)
        if sel.startswith("@") or not SCROLL_BODY.search(body):
            continue
        for part in _selector_list(sel):
            # Subject compound only: `.bench-card pre{overflow-x:auto}` scrolls
            # the PRE, not .bench-card. Reading classes off every compound
            # (first cut) marked main.bench-card a scroll ancestor.
            for c in CLASS_RE.findall(_last_compound(part)):
                classes.add(c)
            suffixes.update(SUFFIX_RE.findall(_last_compound(part)))
    return classes, suffixes


def page_scroll_rules(text: str) -> tuple[set[str], set[str]]:
    classes: set[str] = set()
    suffixes: set[str] = set()
    for style in re.findall(r"<style[^>]*>(.*?)</style>", text, re.S | re.I):
        c, s = scroll_rules(style)
        classes |= c
        suffixes |= s
    return classes, suffixes


class _Ancestry(HTMLParser):
    """Open-element stack snapshots at every <table>, with char offsets.

    Also records every element's [start, end) span and the offsets of
    non-whitespace text, so a wrapper can be asked "do you hold anything
    besides other scroll wrappers?".
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.stack: list[tuple[str, dict, int]] = []
        self.tables: list[tuple[int, list[tuple[str, dict, int]]]] = []
        self.elems: list[dict] = []
        self.text: list[int] = []
        self._starts: list[int] = []

    def _offset(self) -> int:
        line_no, col = self.getpos()
        return self._starts[line_no - 1] + col if 0 < line_no <= len(self._starts) else 0

    def set_text(self, text: str) -> None:
        starts, acc = [], 0
        for line in text.split("\n"):
            starts.append(acc)
            acc += len(line) + 1
        self._starts = starts

    def handle_starttag(self, tag, attrs):
        off = self._offset()
        if tag == "table":
            self.tables.append((off, list(self.stack)))
        if tag not in VOID:
            self.elems.append({"tag": tag, "attrs": dict(attrs), "start": off,
                               "end": None,
                               "parent": self.stack[-1][2] if self.stack else None})
            self.stack.append((tag, dict(attrs), len(self.elems) - 1))

    def handle_endtag(self, tag):
        off = self._offset()
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                self.elems[self.stack[i][2]]["end"] = off
                del self.stack[i:]
                return

    def handle_data(self, data):
        if data.strip():
            self.text.append(self._offset())


def _classes(attrs: dict) -> list[str]:
    raw = attrs.get("class")
    return raw.split() if isinstance(raw, str) else []


def _is_scrollable(attrs: dict, classes: set[str], suffixes: set[str]) -> bool:
    style = attrs.get("style")
    if isinstance(style, str) and SCROLL_BODY.search(style):
        return True
    return any(c in classes or c.endswith(tuple(suffixes)) for c in _classes(attrs))


FOCUSABLE_RE = re.compile(
    r"<(?:a\s[^>]*href=|button\b|input\b|select\b|textarea\b|video\b|audio\b|"
    r"summary\b|iframe\b)", re.I)
TAG_RE = re.compile(r"<[a-z][^>]*>", re.I)
NEGATIVE_TABINDEX_RE = re.compile(r"\stabindex=\"-1\"", re.I)


def _holds_focusable(text: str, start: int, end: int) -> bool:
    """axe `scrollable-region-focusable` (WCAG 2.1.1): a scroll region that
    contains a focusable element is already keyboard-reachable — Tab lands
    inside it and the arrow keys scroll it — so the region itself needs no
    tabindex. axe's own fail examples are regions whose only focusable
    content carries tabindex="-1", which this skips per element.
    https://dequeuniversity.com/rules/axe/4.8/scrollable-region-focusable
    """
    for tag in TAG_RE.findall(text[start:end]):
        if FOCUSABLE_RE.match(tag) and not NEGATIVE_TABINDEX_RE.search(tag):
            return True
    return False


def _labelled(attrs: dict) -> bool:
    return (attrs.get("tabindex") == "0" and attrs.get("role") == "region"
            and bool(attrs.get("aria-label")))


def _label(attrs: dict) -> str:
    cls = _classes(attrs)
    return cls[0] if cls else attrs.get("style", "")[:24] or "element"


def _only_wrappers_inside(idx: int, parser: _Ancestry,
                          classes: set[str], suffixes: set[str]) -> bool:
    """True when element `idx` holds nothing but scroll-capable children.

    Such a wrapper is a pure duplicate scroll path: it exists only to wrap
    another wrapper, and the inner one is capped at max-width:100%, so the
    outer can never overflow. One that ALSO carries headings, controls,
    prose or a sibling table is a real island scroller (oss-tools-hub
    .jdt-wrap: heading + slider + buttons + three tables, wave 86/374
    overflow law) and stays legal.
    """
    el = parser.elems[idx]
    start, end = el["start"], el["end"]
    if end is None:
        return False
    children = [e for e in parser.elems if e["parent"] == idx]
    if any(e["end"] is None
           or not _is_scrollable(e["attrs"], classes, suffixes)
           for e in children):
        return False
    spans = [(e["start"], e["end"]) for e in children]
    for t in parser.text:
        if start < t < end and not any(s < t < e for s, e in spans):
            return False
    return True


def audit_page(text: str, page: str, rules: tuple[set[str], set[str]]
               ) -> tuple[list[str], dict]:
    classes, suffixes = rules
    parser = _Ancestry()
    parser.set_text(text)
    parser.feed(text)
    parser.close()
    # HTMLParser counts lines by "\n" and reports col in CHARACTERS, so
    # offsets must come from text.split("\n") — splitlines() also breaks on
    # \x0b/\x0c/\u2028 and shifted every later offset (false A3 hit).
    line_of = [1]
    for n, line in enumerate(text.split("\n"), 1):
        line_of += [n] * (len(line) + 1)

    def line_at(off: int) -> int:
        return line_of[off] if 0 <= off < len(line_of) else len(line_of)

    issues: list[str] = []
    inv = {"dead_wrapper": 0, "band_double": 0, "island_scroller": 0}
    for off, stack in parser.tables:
        line_no = line_at(off)
        scrolls = [(t, a, i) for t, a, i in stack
                   if _is_scrollable(a, classes, suffixes)]
        in_main = any(t == "main" for t, _, _ in stack)
        redundant = [(t, a, i) for t, a, i in scrolls[:-1]
                     if _only_wrappers_inside(i, parser, classes, suffixes)]
        if redundant:
            chain = " > ".join(_label(a) for _, a, _ in scrolls)
            issues.append(
                f"{page}:{line_no}: <table> has {len(scrolls)} scroll ancestors "
                f"({chain}) and the outer wrapper holds nothing but the inner "
                f"one — it can never overflow (inner is capped at "
                f"max-width:100%), so it costs a tab stop and a duplicate aria "
                f"region for no scroll")
        elif len(scrolls) > 1:
            inv["island_scroller"] += 1
        if not scrolls and not in_main:
            issues.append(
                f"{page}:{line_no}: <table> has no scroll ancestor and is "
                f"outside <main> — the global main table rule cannot reach it")
        for _, a, i in scrolls:
            if _labelled(a):
                continue
            el = parser.elems[i]
            if el["end"] is not None and _holds_focusable(text, el["start"],
                                                          el["end"]):
                continue  # axe: focusable content inside = keyboard-reachable
            issues.append(
                f"{page}:{line_no}: scroll ancestor is not focusable+labelled "
                f"(needs tabindex=\"0\" role=\"region\" aria-label, or "
                f"focusable content inside the region per axe "
                f"scrollable-region-focusable)")
        if scrolls:
            anc_classes = {c for _, a, _ in stack for c in _classes(a)}
            if in_main and not (anc_classes & SELF_SCROLL_EXEMPT):
                inv["dead_wrapper"] += 1
            direct = stack[-1] if stack else None
            if (direct is not None and direct[0] in ("div", "section")
                    and not _is_scrollable(direct[1], classes, suffixes)):
                inv["band_double"] += 1
    first_table = min((off for off, _ in parser.tables), default=None)
    for m in EXEC_RE.finditer(text):
        if first_table is not None and m.start() > first_table:
            issues.append(
                f"{page}: exec-summary opens after the first <table> — BLUF "
                f"must precede scroll work")
        end = text.find(f"</{m.group(1)}>", m.end())
        block = text[m.start():end if end > 0 else m.end() + 3000]
        if AIRGAP_RE.search(block):
            issues.append(f"{page}: exec-summary carries an RFC1918 address")
        for token in ("ZWork", "Probate", "GlassThorn"):
            if token in block:
                issues.append(f"{page}: exec-summary carries banned token {token}")
    return issues, inv


def audit_site(site: Path) -> tuple[list[str], dict]:
    pages = sorted(p for p in site.rglob("*.html") if p.is_file())
    if not pages:
        raise FileNotFoundError(f"no html under {site}")
    css = (site / "style.css").read_text(encoding="utf-8")
    base = scroll_rules(css)
    issues: list[str] = []
    inv = {"dead_wrapper": 0, "band_double": 0, "island_scroller": 0}
    tables = execs = 0
    for p in pages:
        text = p.read_text(encoding="utf-8")
        pc, ps = page_scroll_rules(text)
        rules = (base[0] | pc, base[1] | ps)
        page_issues, page_inv = audit_page(text, str(p.relative_to(site)), rules)
        issues += page_issues
        for k, v in page_inv.items():
            inv[k] += v
        tables += len(TABLE_RE.findall(text))
        execs += len(EXEC_RE.findall(text))
    stats = {"pages": len(pages), "tables": tables, "exec_summaries": execs,
             "scroll_classes": sorted(base[0]), "scroll_suffixes": sorted(base[1]),
             "inventory": inv}
    return issues, stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--site", default=str(SITE), help="site root (default site/)")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    args = ap.parse_args(argv)
    try:
        issues, stats = audit_site(Path(args.site))
    except (OSError, ValueError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"schema": "l3-portfolio/table-scroll-ancestry/v1",
                          "stats": stats, "issues": issues}, indent=1))
    else:
        print(f"{stats['pages']} pages / {stats['tables']} tables / "
              f"{stats['exec_summaries']} exec-summaries / "
              f"{len(stats['scroll_classes'])} scroll classes + "
              f"{len(stats['scroll_suffixes'])} suffixes")
        print(f"INVENTORY dead_wrapper={stats['inventory']['dead_wrapper']} "
              f"band_double={stats['inventory']['band_double']} "
              f"island_scroller={stats['inventory']['island_scroller']} "
              f"(reported, not law)")
        for line in issues:
            print(f"ISSUE {line}")
        print(f"{'SCROLL_ANCESTRY_OK' if not issues else 'DRIFT'} "
              f"{len(issues)} issue(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
