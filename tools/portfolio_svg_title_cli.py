#!/usr/bin/env python3
"""W378 (mm4, 2026-12-26) — ELEMENT-LEVEL inline-SVG <title> a11y linter CLI.

Read-only, stdlib-only, offline, deterministic. Zero HTML edits.

WHY THIS CLI EXISTS (sibling-delta, measured not implied)
---------------------------------------------------------
Eight sibling CLIs in this lane already grade inline-SVG naming, and every one
of them stops at the ``<svg>`` ROOT:

  tools/check_svg_a11y.py                 (W352) root role/name presence S1-S4
  tools/check_svg_desc_a11y.py            (W372) ``<desc>`` reachability D1-D4
  scripts/portfolio_inline_svg_title_cli.py (W282) root name V1/V2/V4, V3 late
  scripts/check_svg_title_accessibility.py  (W209) root name agreement N1-N3
  scripts/check_svg_title_a11y.py           (W336) RUNTIME roots in <script>
  scripts/check_svg_a11y_labels.py          (W114) root label audit
  scripts/check_inline_svg_a11y.py          (W175) inline root role/name
  scripts/svg_role_title_conformance_cli.py (W195) root role/title conformance
  scripts/svg_aria_label_audit_cli.py            per-page root declaration rollup

W209 states its own limit, live-verified 2026-12-26: run on
``site/grounding-pareto-frontier.html`` it reports ``nested (non-root) titles:
6 — presence is W282/W175's law, census only here`` and exits **rc 0**, while
six ``<circle role="img">`` points carry BOTH an ``aria-label`` and a ``<title>``
whose texts DIFFER. Nobody gates those six. Same for the data points, bars and
groups a benchmark chart makes focusable (``tabindex="0"``) so a keyboard user
can inspect each value — exactly the markup the video-overhaul Deep-Dive panels
are being rewritten with. The ELEMENTS are un-gated. That is this CLI's delta.

The SVG accessibility model names the ELEMENT, not just the canvas. SVG2
``<title>`` "provides an accessible, short-text description of any SVG container
element or graphics element", and for backward compatibility it "should be the
FIRST child element of their parent" (verified live 2026-12-26,
https://developer.mozilla.org/en-US/docs/Web/SVG/Reference/Element/title).
Accessible-name computation is per element, precedence
``aria-labelledby`` > ``aria-label`` > ``<title>`` (accname-1.1); SVG-AAM maps a
graphics element's ``role="img"`` to the platform image role whose name comes
from that same computation (https://www.w3.org/TR/svg-aam-1.0/,
https://www.w3.org/TR/graphics-aria-1.0/). The HTML ``title`` ATTRIBUTE is not
an SVG name source at all: it draws a mouse tooltip and nothing else.

FAIL (rc 1) — scored on an element INSIDE an ``<svg>`` root (a nested ``<svg>``
counts as an element; the root itself is scored only for E3/E6/A3/A4):
  E1 element_name_conflict  the element carries an ARIA name (``aria-label``, or
                            ``aria-labelledby`` resolving to non-empty text) AND
                            a non-empty direct ``<title>`` child whose folded
                            text DIFFERS. Only the precedence winner is
                            announced; the other string is dead text that has
                            already drifted. (W209 N1 is this pair for ROOTS.)
  E2 element_unnamed        the element declares image semantics
                            (role=img / graphics-document / graphics-symbol) or
                            is focusable (``tabindex`` >= 0) and has NO name that
                            yields text — a keyboard/AT stop that says nothing.
                            Blank ``<title></title>`` and dangling
                            ``aria-labelledby`` count as no text.
  E3 tooltip_only_name      a ``title=`` ATTRIBUTE is the element's only "name".
                            SVG has no title attribute: browsers render a
                            tooltip, AT receives nothing, and touch/keyboard
                            never see the tooltip either. E3 replaces E2 where
                            it fires (same node, one diagnostic).
  E4 late_title             the element's ``<title>`` child is not its FIRST
                            element child (SVG 1.1 back-compat note). Roots are
                            left to W282 V3 so one node never gets two laws for
                            one position bug.
  E5 duplicate_title        the element has 2+ ``<title>`` children; the name
                            computation takes the first, the rest is dead
                            markup. (W209 N2 is the root SIBLING-SOURCE twin;
                            this is multiple titles on ONE element.)
  E6 hidden_focusable       the element is focusable (``tabindex`` >= 0, or
                            ``focusable=y|true|1``) while it or an ancestor is
                            ``aria-hidden="true"`` / role=presentation|none: a
                            phantom tab stop inside a subtree AT skips.

ADVISORY (rc-neutral; ``--strict-advisories`` promotes them to rc 1)
  A1 element_double_name  both sources present, folded-IDENTICAL — fine today,
                          one single-sided edit from E1, and announced twice.
  A2 element_punct_drift  sources differ only in trailing punctuation/space.
  A3 legacy_focusable_attr ``focusable=`` set: IE-only, no effect in any
                          current engine, so the node is not actually reachable.
  A4 root_name_eq_page_text a non-decorative ROOT's name equals the document
                          ``<title>`` or a heading verbatim — announced twice
                          in a row on load. Roots only; nothing else covers it.

Precedence chain E1/A1/A2 (two live sources, one node) is exactly 3-way:
fold-equal → A1, strip-punct-equal → A2, else E1.

Exemptions: a node hidden from AT (own or inherited ``aria-hidden="true"``,
role=presentation/none) skips E1-E5, A1, A2, A4 — E6 is precisely the hidden
contradiction and IS judged there. ``aria-labelledby`` resolves only when EVERY
referenced id exists in the document and yields non-empty text. The document
``<head><title>`` never names an SVG element: only a ``<title>`` ELEMENT that is
a direct child of the element being judged names it.

Exit codes: 0 clean (advisories allowed) · 1 any FAIL (or advisory under
``--strict-advisories``) · 2 InputLaw (path missing, not a file or directory,
zero pages collected, unreadable page, ``--max-examples`` < 1).

Determinism: findings sorted by (file, line, law, detail); no timestamps in the
payload; two runs on the same tree are byte-identical.

Usage:
    portfolio_svg_title_cli.py PATH [PATH ...] [--root PATH]
        [--pattern GLOB] [--exclude SUBSTR]... [--format md|json]
        [--out FILE] [--json-out FILE] [--max-examples N]
        [--strict-advisories] [--quiet]
PATHs are HTML files or directories; a directory expands recursively over
``--pattern`` (default ``*.html``, plus ``*.htm``).

Verification (W378):
    python3 tools/portfolio_svg_title_cli.py site --quiet; echo $?   # 1 (E1 x6)
    python3 -m pytest tools/test_portfolio_svg_title_cli.py -q
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

SCHEMA = "l3-portfolio/svg-title-a11y-elements/v1"
VERSION = "1.0.0"

GRAPHICS_ROLES = frozenset({"img", "graphics-document", "graphics-symbol"})
HIDE_ROLES = frozenset({"presentation", "none"})
CENSUS_KEYS = (
    "svg_roots", "nested_svg_roots", "decorative_roots", "named_roots",
    "elements", "named_elements", "unnamed_elements", "title_elements",
    "title_attributes", "focusable_elements", "hidden_elements",
)

LAW_TEXT = {
    "E1": "element_name_conflict (ARIA name and <title> differ; only the precedence winner is announced)",
    "E2": "element_unnamed (role=img/graphics-* or focusable, no name that yields text)",
    "E3": "tooltip_only_name (title= attribute on an SVG element is never an accessible name)",
    "E4": "late_title (<title> is not the element's first child element)",
    "E5": "duplicate_title (2+ <title> children; all but the first are dead markup)",
    "E6": "hidden_focusable (focusable inside an aria-hidden / role=presentation subtree)",
    "A1": "element_double_name (identical ARIA name + <title>: announced twice, one edit from E1)",
    "A2": "element_punct_drift (the two sources differ only in trailing punctuation)",
    "A3": "legacy_focusable_attr (focusable= attribute: IE-only, no effect in current engines)",
    "A4": "root_name_eq_page_text (root name repeats the document title or a heading verbatim)",
}
FAIL_LAWS = ("E1", "E2", "E3", "E4", "E5", "E6")
ADVISORY_LAWS = ("A1", "A2", "A3", "A4")

_WS = re.compile(r"\s+")
_TRAILING_PUNCT = re.compile(r"[\s.,;:!?()\[\]\"'`~—–-]+$")

# HTML void elements only: they legally have no end tag, so an unclosed one must
# not swallow its following siblings. SVG graphics elements are deliberately NOT
# listed — `<circle>`/`<rect>`/`<path>` legally contain `<title>`/`<desc>`, and
# treating them as void would silently drop the very titles being audited
# (found by running the CLI against site/ on 2026-12-26: 6 real E1 conflicts read
# as 0 findings until this set was corrected). Self-closing forms (`<path/>`) are
# handled separately by handle_startendtag.
_NEVER_NESTS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
})


def norm(text: str) -> str:
    """Collapse whitespace runs, trim."""
    return _WS.sub(" ", text).strip()


def fold(text: str) -> str:
    """Comparison key for "same name": case-fold + whitespace-collapse."""
    return norm(text).casefold()


def despace(text: str) -> str:
    """Comparison key for "drift is punctuation only": ``fold`` minus tail punct."""
    return _TRAILING_PUNCT.sub("", fold(text))


# ---------------------------------------------------------------------- tree
class Node:
    """Element node; ``#text`` nodes hold their content in ``attrs['v']``."""

    __slots__ = ("tag", "attrs", "kids", "line")

    def __init__(self, tag: str, attrs: Dict[str, str], line: int) -> None:
        self.tag = tag
        self.attrs = attrs
        self.kids: List[Node] = []
        self.line = line


class TreeParser(HTMLParser):
    """Lenient tree builder: an end tag pops to the nearest open ancestor."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#doc", {}, 0)
        self.stack: List[Node] = [self.root]

    def _push(self, tag: str, attrs: Iterable[Tuple[str, Optional[str]]]) -> None:
        first: Dict[str, str] = {}
        for key, value in attrs:
            key = key.lower()
            if key not in first:          # duplicate attribute: first wins, per spec
                first[key] = "" if value is None else value
        self.stack[-1].kids.append(Node(tag.lower(), first, self.getpos()[0]))

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        self._push(tag, attrs)
        node = self.stack[-1].kids[-1]
        if node.tag not in _NEVER_NESTS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: Any) -> None:
        self._push(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.stack[-1].kids.append(Node("#text", {"v": data}, self.getpos()[0]))


def walk(root: Node) -> Iterator[Node]:
    """Document order over element and text nodes."""
    stack = list(root.kids)
    while stack:
        node = stack.pop(0)
        yield node
        stack = list(node.kids) + stack


def descendant_text(node: Node) -> str:
    """All text below ``node``, document order, whitespace-normalised."""
    if node.tag == "#text":
        return node.attrs["v"]
    return norm(" ".join(k.attrs["v"] for k in walk(node) if k.tag == "#text"))


def attr(node: Node, key: str) -> str:
    value = node.attrs.get(key)
    return "" if value is None else str(value)


def bool_attr(node: Node, key: str) -> bool:
    """Enumerated-boolean ARIA attribute.

    The attribute must be PRESENT to mean anything: an absent ``aria-hidden``
    takes the spec default ``false``, i.e. the node is VISIBLE. Treating the
    empty string (absent) as truthy hides the whole tree — the bug this helper
    exists to prevent. A bare ``aria-hidden`` (present, empty value) is the
    author's boolean idiom and does mean true; an invalid value falls back to
    the default, false.
    """
    raw = node.attrs.get(key)
    if raw is None:
        return False
    stripped = str(raw).strip().lower()
    return stripped == "" or stripped == "true"


def focus_state(node: Node) -> Tuple[bool, str]:
    """(creates a tab stop, raw tabindex). Non-numeric clamps to 0 per spec."""
    raw = attr(node, "tabindex")
    if not raw.strip():
        return False, raw
    try:
        return int(raw.strip()) >= 0, raw
    except ValueError:
        return True, raw


# ---------------------------------------------------------------- name model
class NameSources:
    """The three live name sources on one element, post-computation."""

    __slots__ = ("label", "ref_text", "ref_dangling", "title", "title_present",
                 "tooltip")

    def __init__(self, label: str, ref_text: str, ref_dangling: bool,
                 title: str, title_present: bool, tooltip: str) -> None:
        self.label = label
        self.ref_text = ref_text
        self.ref_dangling = ref_dangling
        self.title = title
        self.title_present = title_present
        self.tooltip = tooltip

    @property
    def aria(self) -> str:
        """The ARIA-layer text that would win, if any."""
        return self.ref_text or self.label

    @property
    def text(self) -> str:
        """Computed accessible name under accname precedence."""
        return self.aria or self.title

    @property
    def has_text(self) -> bool:
        return bool(self.text)


def labelledby_text(node: Node, ids: Dict[str, Node]) -> Tuple[str, bool]:
    """(joined referenced text, dangling). Dangling if any id is missing/empty."""
    refs = attr(node, "aria-labelledby").split()
    if not refs:
        return "", False
    parts: List[str] = []
    dangling = False
    for ref in refs:
        target = ids.get(ref)
        text = "" if target is None else descendant_text(target)
        if not text:
            dangling = True
        else:
            parts.append(text)
    return norm(" ".join(parts)), dangling


def read_sources(node: Node, ids: Dict[str, Node]) -> NameSources:
    label = norm(attr(node, "aria-label"))
    ref_text, ref_dangling = labelledby_text(node, ids)
    titles = [k for k in node.kids if k.tag == "title"]
    first = titles[0] if titles else None
    title = "" if first is None else descendant_text(first)
    return NameSources(label, ref_text, ref_dangling, title,
                       first is not None, attr(node, "title"))


# --------------------------------------------------------------------- audit
class PageAudit:
    """Per-page findings + census for one HTML document."""

    def __init__(self, rel: str) -> None:
        self.rel = rel
        self.findings: List[Dict[str, Any]] = []
        self.advisories: List[Dict[str, Any]] = []
        self.census: Dict[str, int] = {k: 0 for k in CENSUS_KEYS}
        self.law_counts: Dict[str, int] = {k: 0 for k in sorted(LAW_TEXT)}

    def add(self, law: str, node: Node, detail: str) -> None:
        row = {"law": law, "kind": LAW_TEXT[law].split(" ", 1)[0], "file": self.rel,
               "element": node.tag, "line": node.line, "detail": detail}
        self.law_counts[law] += 1
        (self.findings if law in FAIL_LAWS else self.advisories).append(row)

    def result(self) -> Dict[str, Any]:
        key = lambda r: (r["line"], r["law"], r["detail"])
        self.findings.sort(key=key)
        self.advisories.sort(key=key)
        return {"page": self.rel, "census": self.census,
                "law_counts": self.law_counts, "findings": self.findings,
                "advisories": self.advisories}


class DocContext:
    """Document-level facts a per-element verdict needs."""

    __slots__ = ("ids", "doc_title", "headings")

    def __init__(self, ids: Dict[str, Node], doc_title: str,
                 headings: set) -> None:
        self.ids = ids
        self.doc_title = doc_title
        self.headings = headings


def judge_element(aud: PageAudit, ctx: DocContext, node: Node, *, is_root: bool,
                  node_hidden: bool, self_hidden: bool,
                  inherited_hidden: bool) -> None:
    """Apply every element-level law to one node inside an ``<svg>`` scope."""
    focus, raw_index = focus_state(node)
    role = attr(node, "role").lower()
    legacy_raw = attr(node, "focusable")
    legacy_focus = legacy_raw.strip().lower() in ("y", "true", "1")
    src = read_sources(node, ctx.ids)
    titles = [k for k in node.kids if k.tag == "title"]
    first_el = next((k for k in node.kids if k.tag != "#text"), None)
    declared = role in GRAPHICS_ROLES or focus

    if src.tooltip:
        aud.census["title_attributes"] += 1
    if focus:
        aud.census["focusable_elements"] += 1
    if node_hidden and not is_root:
        aud.census["hidden_elements"] += 1

    # E6 is the hidden contradiction itself: judged even though the node is exempt
    # from E1-E5, and only when the hiding is real (own attribute or an ancestor).
    if (focus or legacy_focus) and node_hidden and (self_hidden or inherited_hidden):
        if bool_attr(node, "aria-hidden") and self_hidden:
            why = 'aria-hidden set on itself'
        elif self_hidden:
            why = f"role={attr(node, 'role').lower()} on itself"
        else:
            why = "an ancestor is aria-hidden/role=presentation"
        how = f'tabindex="{raw_index}"' if focus else "a focusable attribute"
        aud.add("E6", node,
                f"<{node.tag}> is focusable ({how}) while {why} — a phantom tab stop "
                f"inside a subtree assistive tech skips")

    if src.tooltip and not src.has_text:
        # E3: the specific diagnosis for a title= attribute standing in for a name.
        aud.add("E3", node,
                f"<{node.tag}> relies on title=\"{src.tooltip[:44]}\" for its name: "
                f"SVG has no title attribute, so the text reaches mouse tooltips only "
                f"— AT, keyboard and touch get nothing")

    if node_hidden:
        if legacy_focus:
            aud.add("A3", node, _a3_text(node, legacy_raw))
        return

    if not is_root:
        if src.has_text:
            aud.census["named_elements"] += 1
        elif declared:
            aud.census["unnamed_elements"] += 1

        # E1 / A1 / A2 — two live sources on ONE element; 3-way by construction.
        if src.aria and src.title:
            if fold(src.aria) == fold(src.title):
                aud.add("A1", node,
                        f"<{node.tag}> ARIA name and <title> are identical "
                        f"({src.title[:48]!r}): announced twice, and one single-sided "
                        f"edit turns it into an E1 conflict")
            elif despace(src.aria) == despace(src.title):
                aud.add("A2", node,
                        f"<{node.tag}> ARIA name {src.aria[:40]!r} and <title> "
                        f"{src.title[:40]!r} differ only in trailing punctuation — AT "
                        f"announces the ARIA text")
            else:
                winner = "aria-labelledby" if src.ref_text else "aria-label"
                loser = (f"aria-label {src.label[:40]!r}"
                         if winner == "aria-labelledby"
                         else f"<title> {src.title[:40]!r}")
                aud.add("E1", node,
                        f"<{node.tag}> name conflict: {winner} wins and announces "
                        f"{src.aria[:48]!r}; the {loser} is never read — the two have "
                        f"already drifted")
        elif declared and not src.has_text and not src.tooltip:
            how = (f'role="{role}"' if role in GRAPHICS_ROLES
                   else f'tabindex="{raw_index}"' if focus else "nested <svg>")
            if src.title_present:
                why = "its only <title> child is empty"
            elif src.ref_dangling:
                why = (f"aria-labelledby={attr(node, 'aria-labelledby').strip()!r} "
                       f"resolves to no text")
            else:
                why = "no <title>, no aria-label, no resolvable aria-labelledby"
            aud.add("E2", node,
                    f"<{node.tag}> declares {how} with {why} — a keyboard/AT stop that "
                    f"announces nothing")

        # E5 / E4 — root twins stay with W209 N2 and W282 V3 so one node never
        # collects two laws for one position bug.
        if len(titles) > 1:
            aud.add("E5", node,
                    f"<{node.tag}> carries {len(titles)} <title> children (lines "
                    f"{', '.join(str(t.line) for t in titles)}); the name computation "
                    f"takes the first, the rest is dead markup")
        if titles and first_el is not None and titles[0] is not first_el:
            aud.add("E4", node,
                    f"<{node.tag}> <title> (line {titles[0].line}) is not its first "
                    f"child element (<{first_el.tag}> is) — SVG 1.1 back-compat: AT and "
                    f"legacy renderers read the first child title only")

    if legacy_focus:
        aud.add("A3", node, _a3_text(node, legacy_raw))

    if is_root and src.has_text:
        name = fold(src.text)
        if name and (name == fold(ctx.doc_title) or name in ctx.headings):
            aud.add("A4", node,
                    f"root <svg> name {src.text[:48]!r} repeats the document title or a "
                    f"heading verbatim — the same string is announced twice on load")


def _a3_text(node: Node, raw: str) -> str:
    return (f"<{node.tag}> sets focusable=\"{raw}\" — an IE-only attribute with no "
            f"effect in current engines, so the element is not actually reachable")


def audit_text(rel: str, html_text: str) -> Dict[str, Any]:
    """Judge every SVG element in one document string. Pure, no I/O."""
    aud = PageAudit(rel)
    parser = TreeParser()
    parser.feed(html_text)
    parser.close()
    root = parser.root

    ids: Dict[str, Node] = {}
    doc_title = doc_title_text(root)
    headings: set = set()
    for node in walk(root):
        if node.tag == "#text":
            continue
        ident = attr(node, "id")
        if ident and ident not in ids:
            ids[ident] = node
        if node.tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            text = descendant_text(node)
            if text:
                headings.add(fold(text))
    ctx = DocContext(ids, doc_title, headings)

    def visit(node: Node, depth: int, inherited_hidden: bool) -> None:
        if node.tag == "#text":
            return
        is_svg = node.tag == "svg"
        is_root = is_svg and depth == 0
        if is_svg:
            depth += 1
            aud.census["svg_roots" if is_root else "nested_svg_roots"] += 1
        self_hidden = bool_attr(node, "aria-hidden") or \
            attr(node, "role").lower() in HIDE_ROLES
        node_hidden = inherited_hidden or self_hidden
        if depth > 0:
            if node.tag == "title":
                aud.census["title_elements"] += 1
            metadata = node.tag in ("title", "desc")
            if is_root:
                aud.census["decorative_roots" if node_hidden else "named_roots"] += 1
            elif not metadata:
                # <title>/<desc> are the parent's name sources, not nameable
                # geometry of their own: they are neither judged nor counted as
                # inner elements (measured 2026-12-26: counting them inflated the
                # element census and made a <title> child look like a sibling
                # competing for the name).
                aud.census["elements"] += 1
            if not metadata:
                judge_element(aud, ctx, node, is_root=is_root,
                              node_hidden=node_hidden, self_hidden=self_hidden,
                              inherited_hidden=inherited_hidden)
        for kid in node.kids:
            visit(kid, depth, node_hidden)

    for kid in root.kids:
        visit(kid, 0, False)
    return aud.result()


def doc_title_text(root: Node) -> str:
    """The document ``<title>``: the first one OUTSIDE any ``<svg>`` subtree.

    An SVG ``<title>`` names its element, never the page. Taking the first
    ``<title>`` in document order instead made every page whose body opened with
    a titled chart report that chart's own name as the document title, so A4
    fired against itself (found by running the CLI, 2026-12-26).
    """
    stack = [root]
    while stack:
        node = stack.pop()
        if node.tag == "svg":
            continue
        if node.tag == "title":
            return descendant_text(node)
        stack.extend(reversed(node.kids))
    return ""


def collect_pages(paths: List[str], pattern: str,
                  excludes: List[str]) -> Tuple[List[Tuple[str, Path]], List[str]]:
    """Expand PATHs into sorted (rel, path) pairs plus input errors."""
    pages: List[Tuple[str, Path]] = []
    errors: List[str] = []
    seen: set = set()
    globs = [pattern]
    if pattern == "*.html":
        globs.append("*.htm")
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            errors.append(f"path does not exist: {raw}")
            continue
        if path.is_file():
            candidates = [path]
        elif path.is_dir():
            candidates = []
            for glob in globs:
                candidates.extend(path.rglob(glob))
        else:
            errors.append(f"not a file or directory: {raw}")
            continue
        for file in candidates:
            rel = str(file)
            if not file.is_file() or any(x in rel for x in excludes) or rel in seen:
                continue
            seen.add(rel)
            pages.append((rel, file))
    pages.sort(key=lambda t: t[0])
    return pages, errors


def audit_paths(paths: List[str], pattern: str = "*.html",
                excludes: Optional[List[str]] = None) -> Dict[str, Any]:
    """Run :func:`audit_text` over every collected page; roll up one report."""
    excludes = excludes or []
    pages, input_errors = collect_pages(paths, pattern, excludes)
    report: Dict[str, Any] = {
        "schema": SCHEMA, "version": VERSION,
        "roots": [str(p) for p in paths], "pattern": pattern,
        "excludes": list(excludes),
        "pages_collected": len(pages), "pages_readable": 0,
        "pages_with_findings": 0, "input_errors": list(input_errors),
        "census": {k: 0 for k in CENSUS_KEYS},
        "law_counts": {k: 0 for k in sorted(LAW_TEXT)},
        "findings": [], "advisories": [], "pages": [],
    }
    if not pages:
        return report
    for rel, file in pages:
        try:
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            report["input_errors"].append(f"unreadable page {rel}: {exc}")
            continue
        report["pages_readable"] += 1
        result = audit_text(rel, text)
        for key in CENSUS_KEYS:
            report["census"][key] += result["census"][key]
        for law, count in result["law_counts"].items():
            report["law_counts"][law] += count
        if result["findings"]:
            report["pages_with_findings"] += 1
        report["findings"].extend(result["findings"])
        report["advisories"].extend(result["advisories"])
        report["pages"].append({
            "page": rel, "census": result["census"],
            "law_counts": {k: v for k, v in result["law_counts"].items() if v},
            "findings": result["findings"], "advisories": result["advisories"],
        })
    order = lambda r: (r["file"], r["line"], r["law"], r["detail"])
    report["findings"].sort(key=order)
    report["advisories"].sort(key=order)
    return report


def compute_rc(report: Dict[str, Any], strict: bool = False) -> int:
    if report["input_errors"] or not report["pages_collected"]:
        return 2
    if report["findings"]:
        return 1
    if strict and report["advisories"]:
        return 1
    return 0


LAW_ORDER = FAIL_LAWS + ADVISORY_LAWS


def render_md(report: Dict[str, Any], max_examples: int = 40) -> str:
    c = report["census"]
    lc = report["law_counts"]
    fail_total = sum(lc[k] for k in FAIL_LAWS)
    adv_total = sum(lc[k] for k in ADVISORY_LAWS)
    out: List[str] = []
    a = out.append
    a("# Inline-SVG element `<title>` accessibility audit (W378, mm4)\n")
    a(f"- schema `{report['schema']}` {report['version']} · read-only stdlib · zero HTML edits")
    a(f"- roots: {', '.join(f'`{r}`' for r in report['roots'])} · pattern `{report['pattern']}`"
      + (f" · excludes {report['excludes']}" if report["excludes"] else ""))
    a(f"- pages: **{report['pages_readable']}** of {report['pages_collected']} scanned · "
      f"pages with findings: **{report['pages_with_findings']}**")
    a(f"- svg roots: **{c['svg_roots']}** ({c['nested_svg_roots']} nested, "
      f"{c['decorative_roots']} decorative, {c['named_roots']} non-decorative) · "
      f"inner elements: **{c['elements']}** ({c['named_elements']} named, "
      f"{c['unnamed_elements']} unnamed, {c['hidden_elements']} hidden) · "
      f"`<title>` elements {c['title_elements']} · `title=` attributes "
      f"{c['title_attributes']} · focusable elements {c['focusable_elements']}")
    a(f"- FAIL findings: **{fail_total}** · advisories: **{adv_total}** · rc "
      f"{compute_rc(report)}\n")
    if report["input_errors"]:
        a("## Input errors (rc 2)\n")
        for err in report["input_errors"]:
            a(f"- {err}")
        a("")
    a("## Laws\n")
    a("| law | meaning | count |")
    a("| --- | --- | --- |")
    for law in LAW_ORDER:
        a(f"| `{law}` | {LAW_TEXT[law]} | {lc[law]} |")
    a("")
    a("## Drain list (FAIL)\n")
    if report["findings"]:
        a("| law | file | line | element | detail |")
        a("| --- | --- | --- | --- | --- |")
        for row in report["findings"][:max_examples]:
            a(f"| `{row['law']}` | `{row['file']}` | {row['line']} | "
              f"`<{row['element']}>` | {row['detail'].replace('|', chr(92) + '|')} |")
        if len(report["findings"]) > max_examples:
            a(f"| … | | | | {len(report['findings']) - max_examples} more |")
    else:
        a("No element-level SVG naming violations. ✅")
    a("")
    a("## Advisories (rc-neutral)\n")
    if report["advisories"]:
        a("| law | file | line | element | detail |")
        a("| --- | --- | --- | --- | --- |")
        for row in report["advisories"][:max_examples]:
            a(f"| `{row['law']}` | `{row['file']}` | {row['line']} | "
              f"`<{row['element']}>` | {row['detail'].replace('|', chr(92) + '|')} |")
        if len(report["advisories"]) > max_examples:
            a(f"| … | | | | {len(report['advisories']) - max_examples} more |")
    else:
        a("None.")
    a("")
    a("## Per-file rollup\n")
    a("| file | svg roots | inner elements | FAIL | advisory |")
    a("| --- | --- | --- | --- | --- |")
    for page in sorted(report["pages"], key=lambda p: p["page"]):
        pc = page["census"]
        a(f"| `{page['page']}` | {pc['svg_roots']} | {pc['elements']} | "
          f"{len(page['findings'])} | {len(page['advisories'])} |")
    a("")
    a("## Grounding (live-verified 2026-12-26)\n")
    a("- https://developer.mozilla.org/en-US/docs/Web/SVG/Reference/Element/title — "
      "`<title>` describes *any* SVG container or graphics element; must be the first "
      "child for SVG 1.1 back-compat; only the first of several is used")
    a("- https://www.w3.org/TR/svg-aam-1.0/ — accessible name computed per SVG element")
    a("- https://www.w3.org/TR/accname-1.1/ — precedence `aria-labelledby` > "
      "`aria-label` > `<title>`; the losing string is never announced")
    a("- https://www.w3.org/TR/graphics-aria-1.0/ — `role=img` / `graphics-symbol` / "
      "`graphics-document` name the element")
    a("- https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/ — hidden "
      "subtrees must not hold focusable nodes (phantom tab stops)")
    a("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_svg_title_cli.py",
        description="Element-level inline-SVG <title> accessibility linter (W378, mm4).")
    ap.add_argument("paths", nargs="*", help="HTML files or directories")
    ap.add_argument("--root", action="append", default=[],
                    help="additional file/directory root, repeatable")
    ap.add_argument("--pattern", default="*.html",
                    help="recursive glob for directory roots (default *.html)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="substring exclusion on the path, repeatable")
    ap.add_argument("--format", choices=("md", "json"), default="md",
                    help="stdout format")
    ap.add_argument("--out", help="write the Markdown report to FILE")
    ap.add_argument("--json-out", help="write the JSON report to FILE")
    ap.add_argument("--max-examples", type=int, default=40,
                    help="rows per table in the Markdown report (default 40)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also fail the run")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout")
    ap.add_argument("--version", action="version", version=f"{VERSION}")
    args = ap.parse_args(argv)

    targets = list(args.paths) + list(args.root)
    if not targets:
        print("portfolio_svg_title_cli.py: no PATH or --root given", file=sys.stderr)
        return 2
    if args.max_examples < 1:
        print("portfolio_svg_title_cli.py: --max-examples must be >= 1",
              file=sys.stderr)
        return 2

    report = audit_paths(targets, args.pattern, args.exclude)
    rc = compute_rc(report, args.strict_advisories)
    payload = dict(report)
    payload["rc"] = rc
    md = render_md(report, args.max_examples)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not args.quiet:
        print(json.dumps(payload, indent=2, sort_keys=True)
              if args.format == "json" else md, end="")
    return rc


if __name__ == "__main__":
    sys.exit(main())
