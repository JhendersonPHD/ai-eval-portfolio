#!/usr/bin/env python3
"""check_table_scroll_wrap.py — wide-table overflow-wrapper gate (W199, 2026-12-25).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime; findings
sorted by page → law → detail; JSON emitted with ``sort_keys=True``). Walks
every ``*.html`` under ``--root`` RECURSIVELY, builds an element tree with
``html.parser`` keeping the parent chain, and audits the CONTAINMENT axis no
sibling table tool owns.

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force):

  * ``check_table_a11y.py`` (W341) is a regex PRESENCE gate — caption/scope/
    labelledby only. It never looks at a table's ancestors.
  * ``table_caption_a11y_cli.py`` (W267) is the DOM labelling-QUALITY gate
    (T1–T10, A1–A3): labels, captions, scope values. No containment law.
  * ``portfolio_table_header_cli.py`` (W285) judges thead/section/position
    STRUCTURE INSIDE the table. Nothing above the table is read.
  * grep ``overflow`` across ``scripts/`` hits page BUILDERS and the W51
    Playwright tool only — no shipped stdlib auditor answers: does a wide
    table sit inside a horizontal-scroll container at all? A 10-column table
    at 390px viewport either crushes cells into unreadable slivers or blows
    out the page; the recommended remedy is a block-container wrapper with
    ``overflow-x: auto`` (MDN "Table accessibility" / responsive-tables
    guidance; web.dev and practitioner refs live-checked 2026-12-25 via
    search_hub — e.g. doesitfit.lol/blog/fix-horizontal-scroll-on-mobile).

Laws (schema ``l3-portfolio/table-scroll-wrap/v1``):

Errors (rc 1):

 W1 unwrapped_wide_table      a WIDE table (column count >= --min-cols, or an
                              inline ``width``/``min-width`` px value >=
                              --min-width-px) with no ancestor carrying a
                              horizontal scroll declaration. A declaration is
                              ``overflow``/``overflow-x``/``overflow-inline``
                              in ``auto``/``scroll``, found either in the
                              ancestor's inline ``style`` attribute or in a
                              rule of a stylesheet THIS page links (or an
                              inline ``<style>`` block on the page) whose
                              selector mentions one of the ancestor's class
                              tokens — i.e. the exemption is grounded in CSS
                              text, not in a class NAME that merely looks
                              scrolly.

Advisories (rc-neutral; --strict-advisories promotes them to rc 1):

 A1 scroll_wrapper_not_focusable
                              a wide table IS rescued by a scroll wrapper,
                              but that wrapper has no ``tabindex``: a
                              keyboard-only user cannot scroll the region
                              (24a11y "Focusable areas for keyboard and
                              screen reader users"; WCAG 2.1.1).
 A2 overflow_declared_on_table
                              the scroll declaration sits on the ``<table>``
                              element itself instead of a block-container
                              wrapper — the table box then scrolls its
                              caption out of view and the CSS2 table
                              formatting context handles clipping
                              unreliably; move it to a wrapping div.
 A3 unbreakable_cell_token    a cell holds an unbreakable token of
                              >= --min-token characters (an ID, path or URL
                              with no space or hyphen — browsers may break
                              after a hyphen-minus, so hyphenated paths are
                              clean) while neither the cell nor any ancestor
                              declares a min-content-shrinking break rule —
                              ``overflow-wrap``/``word-wrap``:``anywhere``,
                              ``word-break``:``break-all``/``anywhere`` or
                              ``hyphens:auto``. ``overflow-wrap:break-word``
                              does NOT exempt: per CSS Text 3 it breaks at
                              render but is not considered for min-content
                              intrinsic width, so the table still stretches
                              past 320px (MDN overflow-wrap). Even inside a scroll
                              wrapper this forces the table past its intrinsic
                              min-content width, so the page reflows
                              horizontally on a phone (WCAG 2.2 SC 1.4.10
                              reflow, 320 CSS px min width). Checked on EVERY
                              table, narrow ones included.

Deliberately NOT owned here, with the owner named: caption/scope/label
semantics (W341, W267), header-section structure (W285), duplicate ids
(W280). A ``role="presentation"`` or ``role="none"`` table is EXEMPT from
all laws (it is a layout box, not data) but is still CENSUSED under
``tables_exempt_presentation`` so the numbers reconcile.

Input law (rc 2, fail-closed, nothing written): root missing or not a
directory; zero ``*.html`` under root; ``--min-cols < 1`` or
``--min-width-px < 1``; an HTML file that cannot be read.

SFW law (rc 3, fail-closed, aborts BEFORE any artifact is written): every
page path and every caption / header-cell text fragment is tokenized
against ``BANNED_SFW_TOKENS``, imported from ``check_srcset_width_audit.py``
(no second copy in the lane).

Usage:
    check_table_scroll_wrap.py [--root DIR] [--exclude GLOB]...
        [--min-cols N] [--min-width-px N] [--strict-advisories]
        [--json] [--md-out FILE] [--json-out FILE] [--quiet]

Verification (W199):
    python3 scripts/check_table_scroll_wrap.py --root site --json
    python3 -m pytest tests/test_wave199_table_scroll_wrap.py -q
"""
from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

SCHEMA = "l3-portfolio/table-scroll-wrap/v1"

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "param", "source", "track", "wbr"}
# HTML lets td/tr/caption-group end tags be omitted; generators in this
# corpus do omit them. Auto-close on the sibling/parent boundary instead
# of nesting the whole rest of the row inside the first cell.
AUTO_CLOSE = {"td": ("td", "th"), "th": ("td", "th"),
              "tr": ("td", "th", "tr"),
              "tbody": ("td", "th", "tr", "tbody", "thead", "tfoot"),
              "thead": ("td", "th", "tr", "tbody", "thead", "tfoot"),
              "tfoot": ("td", "th", "tr", "tbody", "thead", "tfoot"),
              "table": ("td", "th", "tr", "tbody", "thead", "tfoot")}

OVERFLOW_DECL_RE = re.compile(
    r"\boverflow(?:-x|-inline)?\s*:\s*(?:auto|scroll)\b", re.I)
PX_DECL_RE = re.compile(r"\b(?:min-)?width\s*:\s*(\d+)px", re.I)
WIDTH_ATTR_RE = re.compile(r"""^\d+$""")
CLASS_TOKEN_RE = re.compile(r"\.([A-Za-z][A-Za-z0-9_-]*)")
RULE_SPLIT_RE = re.compile(r"}")
WORD_RE = re.compile(r"[a-z]+")
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
# A3: an unbreakable token in a cell — long ID/path/URL with no break
# opportunity. Hyphen and space EXCLUDED from the class: browsers may
# break a line after a hyphen-minus, so hyphenated paths do wrap.
LONG_TOKEN_RE = re.compile(r"[A-Za-z0-9_./:%?&#+=@]{20,}")
# Only declarations that shrink min-content intrinsic width exempt a cell.
# overflow-wrap:break-word is deliberately ABSENT (CSS Text 3: breaks at
# render but NOT considered for min-content — table still stretches past
# 320px; MDN overflow-wrap). word-break:keep-all forbids breaking, absent.
BREAK_DECL_RE = re.compile(
    r"\b(?:overflow-wrap|word-wrap)\s*:\s*anywhere\b"
    r"|\bword-break\s*:\s*(?:break-all|anywhere)\b"
    r"|\bhyphens\s*:\s*auto\b", re.I)


def break_classes_from_css(css_text: str) -> Set[str]:
    """Class tokens whose rules declare a word-break property (A3)."""
    out: Set[str] = set()
    css_text = CSS_COMMENT_RE.sub(" ", css_text)
    for chunk in RULE_SPLIT_RE.split(css_text):
        if "{" not in chunk:
            continue
        selector, _, decls = chunk.partition("{")
        if not BREAK_DECL_RE.search(decls):
            continue
        for sel in selector.split(","):
            for m in CLASS_TOKEN_RE.finditer(sel):
                out.add(m.group(1))
    return out


def page_break_classes(page: Path, html_text: str, root: Path,
                       cache: Dict[Path, Set[str]]) -> Set[str]:
    """Mirror of page_css_classes for word-break rules (A3 exemption)."""
    classes: Set[str] = set()
    for m in re.finditer(r"<link\b[^>]*>", html_text, re.I):
        tag = m.group(0)
        if not re.search(r"\brel\s*=\s*[\"']?stylesheet", tag, re.I):
            continue
        href = re.search(r"""\bhref\s*=\s*["']([^"']+)["']""", tag, re.I)
        if not href:
            continue
        url = href.group(1)
        if url.startswith(("http://", "https://", "//", "mailto:")):
            continue  # offline: remote CSS cannot be read, never exempts
        target = (page.parent / url).resolve()
        if target not in cache:
            try:
                under_root = root.resolve() in target.parents or target == root.resolve()
            except OSError:
                under_root = False
            text = ""
            if under_root and target.is_file():
                text = target.read_text(encoding="utf-8", errors="replace")
            cache[target] = break_classes_from_css(text)
        classes |= cache[target]
    for m in re.finditer(r"<style\b[^>]*>(.*?)</style\s*>", html_text, re.I | re.S):
        classes |= break_classes_from_css(m.group(1))
    return classes



def unbreakable_tokens(node: Node, min_len: int) -> List[str]:
    """Tokens in cell text >= min_len that contain no break opportunity."""
    hits: List[str] = []
    for tok in LONG_TOKEN_RE.findall(subtree_text(node)):
        if len(tok) >= min_len:
            hits.append(tok)
    return hits


def break_declared_upchain(start: Node, page_classes: Set[str]) -> bool:
    """Inline word-break style / break-class on a cell or any ancestor
    (the declaration cascades down, so one rule wraps every cell)."""
    node = start
    while node is not None:
        if BREAK_DECL_RE.search(node.style()):
            return True
        if node.classes() & page_classes:
            return True
        node = node.parent
    return False


class InputLaw(Exception):
    """Bad invocation or unreadable corpus — rc 2, fail-closed."""


class SfwViolation(Exception):
    """Banned token on a path or in extracted text — rc 3, nothing written."""


# --------------------------------------------------------------------- vocab

def _load_sibling(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise InputLaw(f"cannot load sibling module {name}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- tree parse

class Node:
    __slots__ = ("tag", "attrs", "parent", "children", "line", "text")

    def __init__(self, tag: str, attrs: Dict[str, str],
                 parent: Optional["Node"], line: int) -> None:
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children: List["Node"] = []
        self.line = line
        self.text: List[str] = []
        if parent is not None:
            parent.children.append(self)

    def classes(self) -> Set[str]:
        return set(self.attrs.get("class", "").split())

    def style(self) -> str:
        return self.attrs.get("style", "")


def build_tree(html_text: str):
    """Return (root sentinel, table nodes) parsed with html.parser."""
    from html.parser import HTMLParser

    root = Node("#root", {}, None, 0)
    tables: List[Node] = []
    stack: List[Node] = [root]

    class P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            tag = tag.lower()
            for opener in AUTO_CLOSE.get(tag, ()):
                while len(stack) > 1 and stack[-1].tag == opener:
                    stack.pop()
            d: Dict[str, str] = {}
            for k, v in attrs:
                if k and k.lower() not in d:
                    d[k.lower()] = (v or "").strip()
            node = Node(tag, d, stack[-1], self.getpos()[0])
            if tag not in VOID_TAGS:
                stack.append(node)
            if tag == "table":
                tables.append(node)

        def handle_startendtag(self, tag, attrs):
            tag = tag.lower()
            d: Dict[str, str] = {}
            for k, v in attrs:
                if k and k.lower() not in d:
                    d[k.lower()] = (v or "").strip()
            Node(tag, d, stack[-1], self.getpos()[0])

        def handle_endtag(self, tag):
            tag = tag.lower()
            for i in range(len(stack) - 1, 0, -1):
                if stack[i].tag == tag:
                    del stack[i:]
                    return
            # unmatched close: ignore

        def handle_data(self, data):
            stack[-1].text.append(data)

    p = P(convert_charrefs=True)
    p.feed(html_text)
    p.close()
    return root, tables


def subtree_text(node: Node) -> str:
    """All text under node, whitespace-normalised (nested <code> included)."""
    parts: List[str] = list(node.text)

    def walk(n: Node) -> None:
        for c in n.children:
            parts.extend(c.text)
            walk(c)

    walk(node)
    return " ".join(" ".join(parts).split())


def collect_cells(table: Node) -> List[Node]:
    out: List[Node] = []

    def walk(n: Node) -> None:
        for c in n.children:
            if c.tag == "table":
                continue  # nested tables: separate node, judged separately
            if c.tag in ("td", "th"):
                out.append(c)
            else:
                walk(c)

    walk(table)
    return out


def column_count(table: Node) -> int:
    """Max per-row colspan sum; rows are direct-or-nested <tr> children."""
    rows: List[Node] = []

    def walk(n: Node) -> None:
        for c in n.children:
            if c.tag == "table":
                continue
            if c.tag == "tr":
                rows.append(c)
            else:
                walk(c)

    walk(table)
    best = 0
    for r in rows:
        cols = 0
        for c in r.children:
            if c.tag in ("td", "th"):
                raw = c.attrs.get("colspan", "1")
                cols += int(raw) if WIDTH_ATTR_RE.match(raw) else 1
        best = max(best, cols)
    if best == 0:  # row-less table: count header/any cells as a fallback
        best = len(collect_cells(table))
    return best


def declared_px(table: Node) -> int:
    """Inline-style min-width/width px on the table itself (0 if none)."""
    px = 0
    for m in PX_DECL_RE.finditer(table.style()):
        px = max(px, int(m.group(1)))
    wattr = table.attrs.get("width", "")
    if WIDTH_ATTR_RE.match(wattr):
        px = max(px, int(wattr))
    return px


# ------------------------------------------------------- CSS scroll classes

def scroll_classes_from_css(css_text: str) -> Set[str]:
    """Class tokens appearing in a selector whose rule declares h-scroll."""
    out: Set[str] = set()
    css_text = CSS_COMMENT_RE.sub(" ", css_text)
    for chunk in RULE_SPLIT_RE.split(css_text):
        if "{" not in chunk:
            continue
        selector, _, decls = chunk.partition("{")
        if not OVERFLOW_DECL_RE.search(decls):
            continue
        for sel in selector.split(","):
            for m in CLASS_TOKEN_RE.finditer(sel):
                out.add(m.group(1))
    return out


def page_css_classes(page: Path, html_text: str, root: Path,
                     cache: Dict[Path, Set[str]]) -> Set[str]:
    classes: Set[str] = set()
    for m in re.finditer(r"<link\b[^>]*>", html_text, re.I):
        tag = m.group(0)
        if not re.search(r"\brel\s*=\s*[\"']?stylesheet", tag, re.I):
            continue
        href = re.search(r"""\bhref\s*=\s*["']([^"']+)["']""", tag, re.I)
        if not href:
            continue
        url = href.group(1)
        if url.startswith(("http://", "https://", "//", "mailto:")):
            continue  # offline: remote CSS cannot be read, never exempts
        target = (page.parent / url).resolve()
        if target not in cache:
            try:
                under_root = root.resolve() in target.parents or target == root.resolve()
            except OSError:
                under_root = False
            text = ""
            if under_root and target.is_file():
                text = target.read_text(encoding="utf-8", errors="replace")
            cache[target] = scroll_classes_from_css(text)
        classes |= cache[target]
    for m in re.finditer(r"<style\b[^>]*>(.*?)</style\s*>", html_text, re.I | re.S):
        classes |= scroll_classes_from_css(m.group(1))
    return classes


# --------------------------------------------------------------------- judge

def overflow_on(node: Node) -> bool:
    return bool(OVERFLOW_DECL_RE.search(node.style()))


def judge_table(table: Node, page: Path, page_classes: Set[str],
                min_cols: int, min_width_px: int) -> List[dict]:
    findings: List[dict] = []
    role = table.attrs.get("role", "").lower()
    if role in ("presentation", "none"):
        return findings
    cols = column_count(table)
    px = declared_px(table)
    if cols < min_cols and px < min_width_px:
        return findings  # not wide: nothing to rescue

    # scroll declaration on the table itself is A2, never a W1 exemption
    # (the wrapper is the recommended container; on the table the caption
    # scrolls out of view).
    if overflow_on(table):
        findings.append({
            "law": "A2", "page": str(page), "line": table.line,
            "detail": (f"overflow scroll declared on the <table> itself "
                       f"(cols={cols or '-'}, px={px or '-'}); move it to a "
                       f"block-container wrapper div"),
        })

    wrapper: Optional[Node] = None
    n = table.parent
    while n is not None and n.tag != "#root":
        if overflow_on(n) or (n.classes() & page_classes):
            wrapper = n
            break
        n = n.parent
    if wrapper is None:
        findings.append({
            "law": "W1", "page": str(page), "line": table.line,
            "detail": (f"wide table (cols={cols or '-'}, px={px or '-'}) has "
                       f"no overflow-x:auto/scroll ancestor"),
        })
    elif not wrapper.attrs.get("tabindex"):
        findings.append({
            "law": "A1", "page": str(page), "line": wrapper.line,
            "detail": (f"scroll wrapper <{wrapper.tag}"
                       + (f" class=\"{' '.join(sorted(wrapper.classes()))}\""
                          if wrapper.classes() else "")
                       + "> has no tabindex; keyboard users cannot scroll it "
                         "(24a11y / WCAG 2.1.1)"),
        })
    return findings


def judge_cells(table: Node, page: Path, break_classes: Set[str],
                min_token: int) -> List[dict]:
    """A3: unbreakable cell token with no word-break declaration anywhere on
    the ancestor chain. Runs on every non-presentation table, narrow ones
    included — a single long ID stretches a 3-column table past 320 px."""
    findings: List[dict] = []
    if table.attrs.get("role", "").lower() in ("presentation", "none"):
        return findings
    seen: set = set()
    for cell in collect_cells(table):
        for tok in unbreakable_tokens(cell, min_token):
            if tok in seen:
                continue
            if break_declared_upchain(cell, break_classes):
                continue
            seen.add(tok)
            findings.append({
                "law": "A3", "page": str(page), "line": cell.line,
                "detail": (f"cell holds an unbreakable {len(tok)}-char token "
                           f"\"{tok[:48]}{'…' if len(tok) > 48 else ''}\" and "
                           f"no overflow-wrap/word-break/hyphens on the cell "
                           f"or any ancestor; the table cannot shrink below "
                           f"this token, forcing horizontal reflow on a phone "
                           f"(WCAG 2.2 SC 1.4.10)"),
            })
    return findings


def sfw_guard(text: str, banned: frozenset) -> None:
    for tok in WORD_RE.findall(text.lower()):
        if tok in banned:
            raise SfwViolation(tok)


# ----------------------------------------------------------------------- run

def walk_html(root: Path, excludes: List[str]) -> List[Path]:
    files = sorted(p for p in root.rglob("*.html") if p.is_file())
    kept: List[Path] = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        if rel == "page.html":
            continue  # HARD LOCK: site/page.html is never read or reported
        if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(p.name, pat)
               for pat in excludes):
            continue
        kept.append(p)
    return kept


def run(root: Path, min_cols: int, min_width_px: int,
        excludes: List[str], banned: frozenset, min_token: int = 40) -> dict:
    files = walk_html(root, excludes)
    if not files:
        raise InputLaw(f"no *.html under {root}")
    cache: Dict[Path, Set[str]] = {}
    break_cache: Dict[Path, Set[str]] = {}
    findings: List[dict] = []
    census = {"files_scanned": 0, "tables_total": 0,
              "tables_wide": 0, "tables_exempt_presentation": 0,
              "tables_wrapped": 0, "by_law": {}}
    for page in files:
        try:
            html_text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable {page}: {exc}") from exc
        census["files_scanned"] += 1
        sfw_guard(str(page.relative_to(root)), banned)
        _, tables = build_tree(html_text)
        page_classes = page_css_classes(page, html_text, root, cache)
        page_break = page_break_classes(page, html_text, root, break_cache)
        wide_here = 0
        for t in tables:
            census["tables_total"] += 1
            role = t.attrs.get("role", "").lower()
            if role in ("presentation", "none"):
                census["tables_exempt_presentation"] += 1
                continue
            cols = column_count(t)
            px = declared_px(t)
            if cols >= min_cols or px >= min_width_px:
                wide_here += 1
                sfw_guard(subtree_text(t), banned)
            found = judge_table(t, page, page_classes, min_cols, min_width_px)
            found += judge_cells(t, page, page_break, min_token)
            for f in found:
                sfw_guard(f["detail"], banned)
            findings.extend(found)
        census["tables_wide"] += wide_here
    census["tables_wrapped"] = (census["tables_wide"]
                                - sum(1 for f in findings if f["law"] == "W1"))
    for law in ("W1", "A1", "A2", "A3"):
        n = sum(1 for f in findings if f["law"] == law)
        if n:
            census["by_law"][law] = n
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    return {"schema": SCHEMA, "root": root.as_posix(),
            "knobs": {"min_cols": min_cols, "min_width_px": min_width_px,
                      "min_token": min_token,
                      "excludes": sorted(excludes)},
            "census": census, "findings": findings}


def to_md(report: dict) -> str:
    c = report["census"]
    lines = [
        "# Table scroll-wrap audit (`l3-portfolio/table-scroll-wrap/v1`)",
        "",
        f"root `{report['root']}` | knobs min_cols={report['knobs']['min_cols']}"
        f" min_width_px={report['knobs']['min_width_px']}"
        f" min_token={report['knobs'].get('min_token', 40)}",
        f"files {c['files_scanned']} | tables {c['tables_total']}"
        f" (wide {c['tables_wide']}, wrapped {c['tables_wrapped']},"
        f" presentation-exempt {c['tables_exempt_presentation']})",
        "",
    ]
    if not report["findings"]:
        lines.append("No findings: every wide table sits in a horizontal-scroll container.")
    else:
        lines.append("| law | page | line | detail |")
        lines.append("|---|---|---|---|")
        for f in report["findings"]:
            lines.append(f"| {f['law']} | {f['page']} | {f['line']} | {f['detail']} |")
        lines.append("")
        lines.append("W1 = error (unwrapped wide table); A1/A2/A3 advisory"
                     " (keyboard-focusable wrapper / overflow on the table"
                     " itself / unbreakable cell token). Wide = cols >="
                     " min_cols or declared px >= min_width_px. Presentation"
                     " tables exempt; site/page.html never read.")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="wide-table overflow-wrapper gate")
    ap.add_argument("--root", default="site")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-cols", type=int, default=6)
    ap.add_argument("--min-width-px", type=int, default=640)
    ap.add_argument("--min-token", type=int, default=40,
                    help="A3: unbreakable cell-token length that trips the "
                         "advisory (default 40; scanner floor is 20)")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.min_cols < 1 or args.min_width_px < 1 or args.min_token < 1:
        print("InputLaw: --min-cols, --min-width-px and --min-token must be >= 1",
              file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.is_dir():
        print(f"InputLaw: --root {root} is not a directory", file=sys.stderr)
        return 2
    try:
        sibling = _load_sibling(
            "w199_srcset_vocab",
            Path(__file__).resolve().parent / "check_srcset_width_audit.py")
        banned = sibling.BANNED_SFW_TOKENS
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    try:
        report = run(root, args.min_cols, args.min_width_px, args.exclude,
                     banned, args.min_token)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as tok:
        print(f"SfwViolation: banned token '{tok}' — no artifact written",
              file=sys.stderr)
        return 3

    payload = json.dumps(report, indent=1, sort_keys=True) + "\n"
    md = to_md(report)
    errors = sum(1 for f in report["findings"] if f["law"] == "W1")
    advisories = sum(1 for f in report["findings"] if f["law"] in ("A1", "A2", "A3"))
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(payload, encoding="utf-8")
    if args.json:
        sys.stdout.write(payload)
    elif not args.quiet:
        sys.stdout.write(md)
    if errors:
        return 1
    if advisories and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
