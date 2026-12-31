#!/usr/bin/env python3
"""Wave 55 (2026-12-21) — offline mobile 390px horizontal-overflow &
44px tap-target static audit for the portfolio site.

WHY STATIC. ``tools/visual_qa_playwright.py`` measures the real Chromium
layout (and is ground truth for rendering). This checker is the OFFLINE gate
that runs without a browser, so a commit can fail before a page is served.
It models the 390px CSS cascade (media queries, specificity, ``!important``,
inline ``style``, ``var()`` lookup) over the page's local stylesheets and
applies these laws:

1. ``fixed_width_overflow`` — a rendered element whose winning ``width`` or
   ``min-width`` is a fixed length > 390px must be clamped by ``max-width``
   (<= 390px or <= 100%) or sit inside a NON-BODY ancestor with ``overflow-x``
   in ``auto|scroll|hidden|clip``. ``body{overflow-x:hidden}`` is NOT a
   containment: it hides the symptom, it does not fix the layout.
2. ``tap_target_height`` / ``tap_target_width`` — WCAG 2.2 SC 2.5.5 Target
   Size floor, 44 CSS px: every interactive element (``a[href]``, ``button``,
   enabled non-hidden ``input``/``select``/``textarea``, ``summary``,
   ``[role=button|link|menuitem|tab|switch|checkbox|radio]``, ``[onclick]``,
   ``[tabindex>=0]``) must resolve to >= 44px high AND >= 44px wide. Height
   is taken from explicit ``height``/``min-height`` (max of both), else from
   padding + line box. Width is taken from ``width``/``min-width`` (a fluid
   ``%``/``vw`` width passes), else from padding + text estimate. Hidden
   elements (``display:none``, ``visibility:hidden``, ``hidden`` attr,
   ``aria-hidden=true``, inside ``template``/``noscript``, inside a closed
   ``<details>`` other than its first ``<summary>``) are skipped.
3. ``viewport_meta_missing`` / ``viewport_zoom_blocked`` — each page has
   ``<meta name="viewport" content="width=device-width...">`` and does not
   block zoom (``user-scalable=no`` or ``maximum-scale <= 1``).

Media queries are evaluated at 390px; ``print`` and non-width features
(``prefers-*``, ``hover`` ...) do not match. Pseudo-elements (``::before``)
and state pseudos (``:hover``, ``:focus`` ...) are not part of the base
style and do not match.

Exit codes: ``0`` clean, ``1`` violations found, ``2`` usage/IO error.
Pure stdlib, read-only, deterministic (violations sorted by page, rule,
element). ``--json`` prints the machine report on stdout.

Usage::

    python3 scripts/check_mobile_390.py                 # landing + case-studies
    python3 scripts/check_mobile_390.py --json
    python3 scripts/check_mobile_390.py --files index.html
    python3 scripts/check_mobile_390.py --site DIR --files page.html
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
VIEWPORT_PX = 390.0
MIN_TAP_PX = 44.0
ROOT_FONT_PX = 16.0
SCHEMA = "mm2.mobile_390_audit/1"
OVERFLOW_X = ("auto", "scroll", "hidden", "clip")

VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img",
                  "input", "link", "meta", "param", "source", "track", "wbr"})
SKIP_TAGS = frozenset({"script", "style", "noscript", "template", "head",
                       "meta", "link", "title", "base"})
MEDIA_TAGS = frozenset({"img", "video", "iframe", "canvas", "svg", "embed",
                        "object", "picture"})
INTERACTIVE_ROLES = frozenset({"button", "link", "menuitem", "tab", "switch",
                               "checkbox", "radio"})


# ------------------------------------------------------------------- CSS ----

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)


def strip_comments(css: str) -> str:
    return _COMMENT_RE.sub("", css)


def _split_top(text: str, sep: str) -> List[str]:
    """Split on ``sep`` at paren/bracket depth 0, respecting quotes."""
    out: List[str] = []
    buf: List[str] = []
    depth = 0
    quote = ""
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = ""
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            out.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    out.append("".join(buf))
    return out


def _iter_css_items(css: str) -> Iterable[Tuple[str, str]]:
    """Yield (prelude, body) for every top-level block of a stylesheet."""
    i = 0
    n = len(css)
    buf: List[str] = []
    paren = 0
    quote = ""
    while i < n:
        ch = css[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                buf.append(css[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = ""
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "(":
            paren += 1
            buf.append(ch)
            i += 1
            continue
        if ch == ")":
            paren = max(0, paren - 1)
            buf.append(ch)
            i += 1
            continue
        if ch == ";" and paren == 0:
            buf = []
            i += 1
            continue
        if ch == "{" and paren == 0:
            prelude = "".join(buf).strip()
            buf = []
            depth = 1
            j = i + 1
            q = ""
            while j < n and depth:
                c = css[j]
                if q:
                    if c == "\\":
                        j += 2
                        continue
                    if c == q:
                        q = ""
                    j += 1
                    continue
                if c in "\"'":
                    q = c
                    j += 1
                    continue
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                j += 1
            yield prelude, css[i + 1:j - 1]
            i = j
            continue
        if ch == "}" and paren == 0:
            i += 1
            continue
        buf.append(ch)
        i += 1


_FEATURE_RE = re.compile(
    r"\(\s*(max-width|min-width|width)\s*:\s*([0-9.]+)\s*(px|em|rem)?\s*\)", re.I)
_RANGE_RE = re.compile(
    r"\(\s*width\s*(<=|>=|<|>)\s*([0-9.]+)\s*(px|em|rem)?\s*\)", re.I)


def _len_num(num: str, unit: Optional[str]) -> float:
    v = float(num)
    if unit and unit.lower() in ("em", "rem"):
        v *= ROOT_FONT_PX
    return v


def media_matches(cond: str, viewport: float = VIEWPORT_PX) -> bool:
    """Evaluate a CSS media query list at ``viewport`` CSS px."""
    for part in _split_top(cond, ","):
        part = part.strip().lower()
        if not part:
            continue
        ok = True
        for tok in (t.strip() for t in re.split(r"\band\b", part) if t.strip()):
            tok = re.sub(r"^only\s+", "", tok)
            if tok in ("screen", "all"):
                continue
            if tok == "print":
                ok = False
                break
            m = _FEATURE_RE.fullmatch(tok)
            if m:
                feat, num, unit = m.group(1).lower(), m.group(2), m.group(3)
                val = _len_num(num, unit)
                if feat == "max-width":
                    ok = ok and viewport <= val
                elif feat == "min-width":
                    ok = ok and viewport >= val
                else:
                    ok = ok and viewport == val
                continue
            m = _RANGE_RE.fullmatch(tok)
            if m:
                op, num, unit = m.group(1), m.group(2), m.group(3)
                val = _len_num(num, unit)
                ok = ok and {"<=": viewport <= val, ">=": viewport >= val,
                             "<": viewport < val, ">": viewport > val}[op]
                continue
            ok = False
            break
        if ok:
            return True
    return False


def _expand_decl(prop: str, value: str) -> List[Tuple[str, str]]:
    if prop == "padding":
        parts = value.split()
        if len(parts) == 1:
            t = r = b = l = parts[0]  # noqa: E741
        elif len(parts) == 2:
            t = b = parts[0]
            r = l = parts[1]  # noqa: E741
        elif len(parts) == 3:
            t, r, b = parts[0], parts[1], parts[2]
            l = r  # noqa: E741
        elif len(parts) >= 4:
            t, r, b, l = parts[:4]  # noqa: E741
        else:
            return []
        return [("padding-top", t), ("padding-right", r),
                ("padding-bottom", b), ("padding-left", l)]
    if prop in ("padding-block", "padding-inline"):
        parts = value.split()
        if not parts:
            return []
        a, b = parts[0], parts[-1]
        if prop == "padding-block":
            return [("padding-top", a), ("padding-bottom", b)]
        return [("padding-left", a), ("padding-right", b)]
    if prop == "border" or prop in (
            "border-top", "border-right", "border-bottom", "border-left"):
        width = None
        for part in value.split():
            low = part.lower()
            if low in ("thin", "medium", "thick"):
                width = {"thin": "1px", "medium": "3px", "thick": "5px"}[low]
                break
            if re.fullmatch(r"\d*\.?\d+(?:px|rem|em)?", low):
                width = low
                break
        if width is None:
            return [(prop, value)]
        if prop == "border":
            return [("border-" + s + "-width", width) for s in
                    ("top", "right", "bottom", "left")]
        return [(prop + "-width", width)]
    if prop == "overflow":
        parts = value.split()
        if not parts:
            return []
        x = parts[0]
        y = parts[1] if len(parts) > 1 else x
        return [("overflow-x", x), ("overflow-y", y)]
    if prop == "font":
        m = re.search(
            r"(?<![\w.-])(\d*\.?\d+(?:px|rem|em))\b(?:\s*/\s*([^\s,]+))?", value)
        out: List[Tuple[str, str]] = []
        if m:
            out.append(("font-size", m.group(1)))
            if m.group(2):
                out.append(("line-height", m.group(2)))
        return out
    return [(prop, value)]


def parse_declarations(body: str) -> Dict[str, Tuple[str, bool]]:
    """Parse a declaration block -> {longhand: (value, important)}."""
    out: Dict[str, Tuple[str, bool]] = {}
    for chunk in _split_top(body, ";"):
        if ":" not in chunk:
            continue
        prop, value = chunk.split(":", 1)
        prop = prop.strip().lower()
        if not prop or not re.fullmatch(r"(?:--)?[a-z-][a-z0-9-]*", prop):
            continue
        value = value.strip()
        important = False
        m = re.search(r"!\s*important\s*$", value, re.I)
        if m:
            important = True
            value = value[:m.start()].strip()
        if not value:
            continue
        if prop.startswith("--"):
            out[prop] = (value, important)
            continue
        for p, v in _expand_decl(prop, value):
            out[p] = (v, important)
    return out


# ------------------------------------------------------------ selectors ----

@dataclass(frozen=True)
class Compound:
    tag: Optional[str] = None
    ids: Tuple[str, ...] = ()
    classes: Tuple[str, ...] = ()
    attrs: Tuple[Tuple[str, Optional[str], Optional[str]], ...] = ()
    nots: Tuple["Compound", ...] = ()
    root: bool = False


_IDENT = r"[A-Za-z0-9_-]+"


def _parse_compound(sel: str) -> Optional[Compound]:
    if not sel:
        return None
    i = 0
    n = len(sel)
    tag: Optional[str] = None
    ids: List[str] = []
    classes: List[str] = []
    attrs: List[Tuple[str, Optional[str], Optional[str]]] = []
    nots: List[Compound] = []
    root = False
    m = re.match(r"([a-zA-Z][\w-]*|\*)", sel)
    if m:
        t = m.group(1)
        tag = None if t == "*" else t.lower()
        i = m.end()
    while i < n:
        ch = sel[i]
        if ch == ".":
            m = re.match(r"\.(" + _IDENT + r")", sel[i:])
            if not m:
                return None
            classes.append(m.group(1))
            i += m.end()
            continue
        if ch == "#":
            m = re.match(r"#(" + _IDENT + r")", sel[i:])
            if not m:
                return None
            ids.append(m.group(1))
            i += m.end()
            continue
        if ch == "[":
            depth = 0
            j = i
            while j < n:
                if sel[j] == "[":
                    depth += 1
                elif sel[j] == "]":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if depth != 0:
                return None
            inner = sel[i + 1:j].strip()
            am = re.match(
                r"^([\w-]+)\s*(?:([~^$*|]?=)\s*"
                r"(?:\"([^\"]*)\"|'([^']*)'|([^\s\]]+)))?$", inner)
            if not am:
                return None
            name = am.group(1).lower()
            op = am.group(2)
            val = (am.group(3) if am.group(3) is not None else
                   am.group(4) if am.group(4) is not None else am.group(5))
            attrs.append((name, op, val if op else None))
            i = j + 1
            continue
        if ch == ":":
            if sel.startswith("::", i):
                return None  # pseudo-element: not an element match
            m = re.match(r":([a-zA-Z-]+)", sel[i:])
            if not m:
                return None
            pseudo = m.group(1).lower()
            j = i + m.end()
            if pseudo == "root":
                root = True
                i = j
                continue
            if pseudo == "not" and j < n and sel[j] == "(":
                depth = 0
                k = j
                while k < n:
                    if sel[k] == "(":
                        depth += 1
                    elif sel[k] == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    k += 1
                if depth != 0:
                    return None
                inner = sel[j + 1:k].strip()
                if re.search(r"[\s>+~,]", inner):
                    return None
                sub = _parse_compound(inner)
                if sub is None:
                    return None
                nots.append(sub)
                i = k + 1
                continue
            return None  # :hover, :focus, :first-child ... are not base state
        if ch.isspace() or ch in ">+~":
            break
        return None
    return Compound(tag=tag, ids=tuple(ids), classes=tuple(classes),
                    attrs=tuple(attrs), nots=tuple(nots), root=root)


def parse_selector(sel: str) -> Optional[Tuple[List[Compound], List[str]]]:
    """'a.b > .c' -> ([Compound(a.b), Compound(.c)], ['>'])."""
    parts: List[str] = []
    combs: List[str] = []
    buf: List[str] = []
    pending = " "
    depth = 0
    i = 0
    n = len(sel)

    def flush() -> None:
        if buf:
            parts.append("".join(buf).strip())
            buf.clear()
            if len(parts) > 1:
                combs.append(pending)

    while i < n:
        ch = sel[i]
        if ch in "([":
            depth += 1
            buf.append(ch)
            i += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
            buf.append(ch)
            i += 1
        elif depth == 0 and (ch.isspace() or ch in ">+~"):
            comb = " "
            while i < n and (sel[i].isspace() or sel[i] in ">+~"):
                if sel[i] in ">+~":
                    comb = sel[i]
                i += 1
            flush()
            pending = comb
        else:
            buf.append(ch)
            i += 1
    flush()
    if not parts:
        return None
    compounds: List[Compound] = []
    for p in parts:
        c = _parse_compound(p)
        if c is None:
            return None
        compounds.append(c)
    combs = combs[:len(compounds) - 1]
    while len(combs) < len(compounds) - 1:
        combs.append(" ")
    return compounds, combs


def specificity(compounds: Sequence[Compound]) -> Tuple[int, int, int]:
    a = b = c = 0

    def walk(comp: Compound) -> None:
        nonlocal a, b, c
        a += len(comp.ids)
        b += len(comp.classes) + len(comp.attrs)
        if comp.tag is not None:
            c += 1
        if comp.root:
            b += 1
        for sub in comp.nots:
            walk(sub)

    for comp in compounds:
        walk(comp)
    return (a, b, c)


@dataclass
class Rule:
    selector: str
    compounds: List[Compound]
    combs: List[str]
    decls: Dict[str, Tuple[str, bool]]
    spec: Tuple[int, int, int]
    order: int


def parse_css(css: str, viewport: float = VIEWPORT_PX,
              start_order: int = 0) -> Tuple[List[Rule], int]:
    """Parse a stylesheet into 390px-active rules (media filtered)."""
    rules: List[Rule] = []
    order = start_order

    def walk(text: str, media: Tuple[str, ...]) -> None:
        nonlocal order
        for prelude, body in _iter_css_items(text):
            if prelude.startswith("@"):
                rest = prelude[1:].strip()
                name = rest.split(None, 1)[0].lower() if rest else ""
                if name == "media":
                    cond = rest[len(name):].strip()
                    walk(body, media + (cond,))
                continue
            decls = parse_declarations(body)
            if not decls:
                continue
            order += 1
            if media and not all(media_matches(m, viewport) for m in media):
                continue
            for sel in _split_top(prelude, ","):
                sel = sel.strip()
                if not sel:
                    continue
                parsed = parse_selector(sel)
                if parsed is None:
                    continue
                compounds, combs = parsed
                rules.append(Rule(sel, compounds, combs, decls,
                                  specificity(compounds), order))

    walk(strip_comments(css), ())
    return rules, order


# ------------------------------------------------------------------ DOM ----

class Node:
    __slots__ = ("tag", "attrs", "children", "parent", "text_parts")

    def __init__(self, tag: str, attrs: Dict[str, str], parent: "Node | None"):
        self.tag = tag
        self.attrs = attrs
        self.children: List[Node] = []
        self.parent = parent
        self.text_parts: List[str] = []

    @property
    def classes(self) -> frozenset:
        return frozenset(self.attrs.get("class", "").split())

    def element_children(self) -> List["Node"]:
        return [c for c in self.children if not c.tag.startswith("#")]


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, None)
        self.stack: List[Node] = [self.root]

    def _attrs(self, attrs) -> Dict[str, str]:  # noqa: ANN001
        return {k.lower(): (v if v is not None else "") for k, v in attrs}

    def handle_starttag(self, tag, attrs) -> None:  # noqa: ANN001
        t = tag.lower()
        node = Node(t, self._attrs(attrs), self.stack[-1])
        self.stack[-1].children.append(node)
        if t not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs) -> None:  # noqa: ANN001
        t = tag.lower()
        node = Node(t, self._attrs(attrs), self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag) -> None:  # noqa: ANN001
        t = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == t:
                del self.stack[i:]
                break

    def handle_data(self, data) -> None:  # noqa: ANN001
        if self.stack and data.strip():
            self.stack[-1].text_parts.append(data)


def parse_html(html: str) -> Node:
    b = _TreeBuilder()
    b.feed(html)
    b.close()
    return b.root


def text_content(node: Node, _depth: int = 0) -> str:
    if node.tag in SKIP_TAGS or _depth > 40:
        return ""
    parts: List[str] = list(node.text_parts)
    for ch in node.children:
        if not ch.tag.startswith("#"):
            parts.append(text_content(ch, _depth + 1))
    return "".join(parts)


def _compound_matches(node: Node, c: Compound) -> bool:
    if c.root and node.tag != "html":
        return False
    if c.tag is not None and node.tag != c.tag:
        return False
    if c.ids and any(node.attrs.get("id") != i for i in c.ids):
        return False
    if c.classes:
        cls = node.classes
        if any(x not in cls for x in c.classes):
            return False
    for name, op, val in c.attrs:
        if name not in node.attrs:
            return False
        if op is None:
            continue
        actual = node.attrs.get(name, "")
        v = val or ""
        if op == "=":
            if actual != v:
                return False
        elif op == "~=":
            if v not in actual.split():
                return False
        elif op == "^=":
            if not actual.startswith(v):
                return False
        elif op == "$=":
            if not actual.endswith(v):
                return False
        elif op == "*=":
            if v not in actual:
                return False
        elif op == "|=":
            if actual != v and not actual.startswith(v + "-"):
                return False
    for sub in c.nots:
        if _compound_matches(node, sub):
            return False
    return True


def _prev_sibling(node: Node) -> Optional[Node]:
    if node.parent is None:
        return None
    sibs = node.parent.element_children()
    try:
        idx = sibs.index(node)
    except ValueError:
        return None
    return sibs[idx - 1] if idx > 0 else None


def matches(node: Node, compounds: Sequence[Compound],
            combs: Sequence[str]) -> bool:
    if not _compound_matches(node, compounds[-1]):
        return False
    if len(compounds) == 1:
        return True
    comb = combs[-1]
    pc, pk = compounds[:-1], combs[:-1]
    if comb == ">":
        p = node.parent
        return p is not None and matches(p, pc, pk)
    if comb == " ":
        p = node.parent
        while p is not None and p.tag != "#document":
            if matches(p, pc, pk):
                return True
            p = p.parent
        return False
    if comb == "+":
        s = _prev_sibling(node)
        return s is not None and matches(s, pc, pk)
    if comb == "~":
        s = _prev_sibling(node)
        while s is not None:
            if matches(s, pc, pk):
                return True
            s = _prev_sibling(s)
        return False
    return False


# ------------------------------------------------------------- cascade ----

_VAR_RE = re.compile(
    r"var\(\s*(--[a-z0-9-]+)\s*(?:,\s*([^()]*(?:\([^()]*\)[^()]*)*))?\)", re.I)


def resolve_vars(value: str, props: Dict[str, str], depth: int = 0) -> str:
    if "var(" not in value or depth > 8:
        return value

    def repl(m: "re.Match[str]") -> str:
        name = m.group(1)
        fallback = m.group(2)
        if name in props:
            return resolve_vars(props[name], props, depth + 1)
        if fallback is not None:
            return resolve_vars(fallback.strip(), props, depth + 1)
        return m.group(0)

    return _VAR_RE.sub(repl, value)


class StyleEngine:
    """Cascade for one document at one viewport."""

    INHERITED = ("font-size", "line-height", "visibility")

    def __init__(self, rules: Sequence[Rule]):
        self.rules = list(rules)
        self._by_class: Dict[str, List[Rule]] = {}
        self._by_tag: Dict[str, List[Rule]] = {}
        self._by_id: Dict[str, List[Rule]] = {}
        self._universal: List[Rule] = []
        for r in self.rules:
            right = r.compounds[-1]
            if right.ids:
                self._by_id.setdefault(right.ids[0], []).append(r)
            elif right.classes:
                self._by_class.setdefault(right.classes[0], []).append(r)
            elif right.tag:
                self._by_tag.setdefault(right.tag, []).append(r)
            else:
                self._universal.append(r)
        self._memo: Dict[int, Tuple[Dict[str, str], Dict[str, str]]] = {}

    def candidates(self, node: Node) -> List[Rule]:
        out = list(self._universal)
        t = node.tag
        if t in self._by_tag:
            out += self._by_tag[t]
        for cl in node.classes:
            if cl in self._by_class:
                out += self._by_class[cl]
        nid = node.attrs.get("id")
        if nid and nid in self._by_id:
            out += self._by_id[nid]
        return out

    def _raw_decls(self, node: Node) -> Dict[str, Tuple[str, Tuple]]:
        best: Dict[str, Tuple[str, Tuple]] = {}
        for r in self.candidates(node):
            if not matches(node, r.compounds, r.combs):
                continue
            for prop, (val, imp) in r.decls.items():
                key = (1 if imp else 0, 0, r.spec, r.order)
                cur = best.get(prop)
                if cur is None or key >= cur[1]:
                    best[prop] = (val, key)
        inline = node.attrs.get("style")
        if inline:
            for prop, (val, imp) in parse_declarations(inline).items():
                key = (1 if imp else 0, 1, (0, 0, 0), 10 ** 9)
                cur = best.get(prop)
                if cur is None or key >= cur[1]:
                    best[prop] = (val, key)
        return best

    def _compute(self, node: Optional[Node]) -> Tuple[Dict[str, str], Dict[str, str]]:
        if node is None or node.tag == "#document":
            return {}, {}
        nid = id(node)
        if nid in self._memo:
            return self._memo[nid]
        parent_style, parent_vars = self._compute(node.parent)
        raw = self._raw_decls(node)
        all_vars = dict(parent_vars)
        for p, (v, _k) in raw.items():
            if p.startswith("--"):
                all_vars[p] = v
        style: Dict[str, str] = {}
        for p in self.INHERITED:
            if p in parent_style:
                style[p] = parent_style[p]
        for p, (v, _k) in raw.items():
            if p.startswith("--"):
                continue
            style[p] = resolve_vars(v, all_vars)
        style.setdefault("font-size", "16px")
        self._memo[nid] = (style, all_vars)
        return self._memo[nid]

    def style(self, node: Optional[Node]) -> Dict[str, str]:
        return self._compute(node)[0]


# ------------------------------------------------------------ lengths ----

_NUM_RE = re.compile(r"^\s*([+-]?\d*\.?\d+)\s*(px|rem|em)?\s*$")


def length_px(value: Optional[str]) -> Optional[float]:
    """Fixed CSS length -> px. Percentages, keywords, unresolved vars -> None."""
    if not value:
        return None
    v = value.strip().lower()
    m = _NUM_RE.match(v)
    if m:
        unit = m.group(2) or "px"
        n = float(m.group(1))
        if unit in ("rem", "em"):
            n *= ROOT_FONT_PX
        return n
    m = re.match(r"^(min|max)\((.*)\)$", v)
    if m:
        parts = [length_px(p) for p in _split_top(m.group(2), ",")]
        if parts and all(p is not None for p in parts):
            vals = [p for p in parts if p is not None]
            return min(vals) if m.group(1) == "min" else max(vals)
    return None


def _is_fluid_width(value: Optional[str]) -> bool:
    if not value:
        return False
    v = value.strip().lower()
    if v.endswith("%") or v.endswith("vw"):
        return True
    if v in ("auto", "fit-content", "max-content", "min-content",
             "-webkit-fill-available", "100dvw", "100svw"):
        return True
    m = re.match(r"^min\((.*)\)$", v)
    if m:
        parts = [p.strip() for p in _split_top(m.group(1), ",")]
        return any(p.endswith("%") or p.endswith("vw") for p in parts)
    return False


def clamp_ok(value: Optional[str], viewport: float) -> bool:
    """True if ``max-width: value`` keeps an element <= viewport."""
    if not value:
        return False
    v = value.strip().lower()
    if v in ("none", "initial", "unset", "auto", "fit-content", "max-content"):
        return False
    if v.endswith("%"):
        try:
            return float(v[:-1]) <= 100.0
        except ValueError:
            return False
    if v.endswith("vw"):
        try:
            return float(v[:-2]) <= 100.0
        except ValueError:
            return False
    n = length_px(v)
    if n is not None:
        return n <= viewport
    m = re.match(r"^min\((.*)\)$", v)
    if m:
        for p in (x.strip() for x in _split_top(m.group(1), ",")):
            if p.endswith("%") or p.endswith("vw"):
                return True
            pn = length_px(p)
            if pn is not None and pn <= viewport:
                return True
        return False
    return False


# -------------------------------------------------------------- audit ----

def _locator(node: Node) -> str:
    cls = node.attrs.get("class", "").split()
    s = node.tag
    nid = node.attrs.get("id")
    if nid:
        s += "#" + nid
    if cls:
        s += "." + ".".join(cls[:3])
    return s


def _visible_walk(body: Node, engine: StyleEngine
                  ) -> List[Tuple[Node, bool, Dict[str, str]]]:
    """(node, rendered, style) in document order under body."""
    out: List[Tuple[Node, bool, Dict[str, str]]] = []

    def rec(node: Node, parent_hidden: bool) -> None:
        if node.tag in SKIP_TAGS or node.tag.startswith("#"):
            return
        style = engine.style(node)
        hidden = parent_hidden
        attrs = node.attrs
        if ("hidden" in attrs or attrs.get("aria-hidden", "").lower() == "true"
                or style.get("display", "").strip().lower() == "none"
                or style.get("visibility", "").strip().lower() == "hidden"):
            hidden = True
        out.append((node, not hidden, style))
        if node.tag == "details" and "open" not in attrs:
            summary_seen = False
            for ch in node.children:
                if ch.tag == "summary" and not summary_seen:
                    summary_seen = True
                    rec(ch, hidden)
                elif not ch.tag.startswith("#"):
                    rec(ch, True)  # closed details: non-summary children hidden
            return
        for ch in node.children:
            rec(ch, hidden)

    rec(body, False)
    return out


def _inside_svg(node: Node) -> bool:
    p = node.parent
    while p is not None and p.tag != "#document":
        if p.tag == "svg":
            return True
        p = p.parent
    return False


def _is_real_control(node: Node) -> bool:
    """Pointer control inside an <svg> (focus-only chart marks excluded)."""
    if node.tag in ("a", "button", "summary", "select", "textarea"):
        return True
    if node.attrs.get("role", "").lower() in INTERACTIVE_ROLES:
        return True
    return "onclick" in node.attrs


def _is_interactive(node: Node) -> bool:
    tag = node.tag
    a = node.attrs
    if "disabled" in a:
        return False
    if tag == "a":
        return "href" in a
    if tag == "button":
        return True
    if tag == "input":
        return a.get("type", "text").lower() != "hidden"
    if tag in ("select", "textarea", "summary"):
        return True
    if a.get("role", "").lower() in INTERACTIVE_ROLES:
        return True
    if "onclick" in a:
        return True
    tb = a.get("tabindex")
    if tb is not None:
        try:
            return int(tb) >= 0
        except ValueError:
            return False
    return False


def _pad(style: Dict[str, str], side: str) -> float:
    v = length_px(style.get(f"padding-{side}"))
    return v if v is not None else 0.0



def _border_px(style: Dict[str, str], side: str) -> float:
    v = length_px(style.get("border-{side}-width".format(side=side)))
    return v if v is not None else 0.0


def _border_box_h(style: Dict[str, str]) -> float:
    return _border_px(style, "top") + _border_px(style, "bottom")


def _border_box_w(style: Dict[str, str]) -> float:
    return _border_px(style, "left") + _border_px(style, "right")


def _declared_is_border_box(style: Dict[str, str]) -> bool:
    """True when box-sizing:border-box already folds padding+border into the
    declared height/width, so adding them again would double-count."""
    return (style.get("box-sizing") or "").strip().lower() == "border-box"


def _ancestor_box_px(node: Node, style_of: Dict[int, Dict[str, str]]) -> float:
    """Padding+border of every ancestor up to body: the box the child svg
    actually lays out inside."""
    total = 0.0
    p = node.parent
    while p is not None and p.tag not in ("body", "html", "#document"):
        st = style_of.get(id(p), {})
        total += _pad(st, "top") + _pad(st, "bottom")
        total += _border_box_h(st)
        p = p.parent
    return total


def _svg_aspect_height(node: Node, style_of: Dict[int, Dict[str, str]],
                       viewport: float) -> Optional[float]:
    """Rendered height of the first visible viewBox svg descendant whose CSS
    width is fluid or min-width floored: ``height:auto`` follows the viewBox
    aspect (W3C SVG sizing / MDN viewBox), so Playwright's bounding box is
    content-driven while a declared min-height is only a floor."""
    for ch in _iter_nodes(node):
        if ch.tag != "svg" or ch is node:
            continue
        vb = ch.attrs.get("viewbox") or ch.attrs.get("viewBox")
        if not vb:
            continue
        parts = vb.replace(",", " ").split()
        if len(parts) != 4:
            continue
        try:
            vbw, vbh = float(parts[2]), float(parts[3])
        except ValueError:
            continue
        if vbw <= 0:
            continue
        st = style_of.get(id(ch), {})
        raw_w = st.get("width")
        if raw_w is None or _is_fluid_width(raw_w):
            avail = viewport - _ancestor_box_px(node, style_of)
            width = avail if avail > 0 else viewport
        else:
            width = length_px(raw_w) or viewport
        mw = length_px(st.get("min-width"))
        if mw is not None:
            width = max(width, mw)
        return width * vbh / vbw
    return None


def _font_px(style: Dict[str, str]) -> float:
    return length_px(style.get("font-size")) or ROOT_FONT_PX


def _line_height_px(style: Dict[str, str]) -> float:
    fs = _font_px(style)
    lh = style.get("line-height")
    if lh:
        n = length_px(lh)
        if n is not None:
            return n
        try:
            return float(lh) * fs
        except ValueError:
            pass
    return fs * 1.2


def estimate_height(style: Dict[str, str], tag: str) -> Tuple[float, str]:
    h = length_px(style.get("height"))
    mh = length_px(style.get("min-height"))
    if h is not None or mh is not None:
        vals = [x for x in (h, mh) if x is not None]
        base = max(vals)
        if _declared_is_border_box(style):
            return base, "declared"
        # Playwright's bounding box is the BORDER box: content-box declared
        # sizing plus padding plus border (W385: the static estimator read a
        # bare declared min-height while the rendered box carried padding and
        # border on top of it).
        add = _pad(style, "top") + _pad(style, "bottom") + _border_box_h(style)
        return base + add, "declared+box"
    pad = _pad(style, "top") + _pad(style, "bottom")
    if pad > 0:
        return (pad + _line_height_px(style) + _border_box_h(style),
                "padding+line")
    # bare UA default control / inline link: no sizing declared anywhere
    fs = 13.33 if tag in ("button", "input", "select", "summary") else _font_px(style)
    extra = 6.0 if tag in ("button", "input", "select", "textarea", "summary") else 0.0
    return fs * 1.2 + extra + _border_box_h(style), "ua-default"


def estimate_width(style: Dict[str, str], node: Node, text: str
                   ) -> Tuple[float, str]:
    raw_w = style.get("width")
    if _is_fluid_width(raw_w):
        return float("inf"), "fluid"
    w = length_px(raw_w)
    mw_raw = style.get("min-width")
    fluid_mw = _is_fluid_width(mw_raw)
    mw = length_px(mw_raw)
    if w is None and mw == 0.0:
        # ``min-width:0`` is the flex-shrink idiom: it declares no natural
        # width, so fall through to the content estimate instead of 0px.
        mw = None
        fluid_mw = False
    if w is not None or mw is not None:
        vals = [x for x in (w, mw) if x is not None]
        base = max(vals)
        if _declared_is_border_box(style):
            return base, "declared"
        return (base + _pad(style, "left") + _pad(style, "right")
                + _border_box_w(style)), "declared+box"
    if fluid_mw:
        return float("inf"), "fluid"
    pad = _pad(style, "left") + _pad(style, "right")
    fs = _font_px(style)
    txt = (text or "").strip()
    return (pad + len(txt) * 0.55 * fs + _border_box_w(style)), "estimated"


def _overflow_container_ancestor(node: Node, style_of: Dict[int, Dict[str, str]]) -> bool:
    p = node.parent
    while p is not None and p.tag not in ("body", "html", "#document"):
        st = style_of.get(id(p), {})
        ox = (st.get("overflow-x") or "").strip().lower().split()[0:1]
        if ox and ox[0] in OVERFLOW_X:
            return True
        p = p.parent
    return False


def _viewport_meta(root: Node) -> Tuple[Optional[str], List[Dict[str, Any]]]:
    vp: Optional[str] = None
    for n in _iter_nodes(root):
        if n.tag == "meta" and n.attrs.get("name", "").lower() == "viewport":
            vp = n.attrs.get("content", "")
            break
    viol: List[Dict[str, Any]] = []
    if vp is None or "width=device-width" not in vp.replace(" ", "").lower():
        viol.append({"rule": "viewport_meta_missing",
                     "element": "meta[name=viewport]",
                     "detail": "missing width=device-width viewport meta"})
    else:
        low = vp.lower().replace(" ", "")
        ms = re.search(r"maximum-scale=([0-9.]+)", low)
        if "user-scalable=no" in low or (ms and float(ms.group(1)) <= 1.0):
            viol.append({"rule": "viewport_zoom_blocked",
                         "element": "meta[name=viewport]",
                         "detail": f"content={vp!r} blocks pinch zoom"})
    return vp, viol


def _iter_nodes(node: Node) -> Iterable[Node]:
    yield node
    for ch in node.children:
        yield from _iter_nodes(ch)


def audit_html(html: str, page: str, page_dir: Path,
               viewport: float = VIEWPORT_PX,
               min_tap: float = MIN_TAP_PX) -> Dict[str, Any]:
    """Audit one HTML page (local stylesheets resolved relative to page_dir)."""
    root = parse_html(html)
    rules: List[Rule] = []
    order = 0
    missing_sheets: List[str] = []
    for n in _iter_nodes(root):
        if n.tag == "style":
            css_text = "".join(n.text_parts)
            # style text nodes may be nested in comment-like children; use all
            for ch in n.children:
                css_text += "".join(ch.text_parts)
            r, order = parse_css(css_text, viewport, order)
            rules.extend(r)
        elif n.tag == "link":
            rels = n.attrs.get("rel", "").lower().split()
            href = n.attrs.get("href", "").strip()
            if "stylesheet" not in rels or not href:
                continue
            low = href.lower()
            if low.startswith(("http://", "https://", "//", "data:")):
                continue
            target = (page_dir / href.split("?")[0].split("#")[0]).resolve()
            try:
                css_text = target.read_text(encoding="utf-8")
            except OSError:
                missing_sheets.append(href)
                continue
            r, order = parse_css(css_text, viewport, order)
            rules.extend(r)

    engine = StyleEngine(rules)
    violations: List[Dict[str, Any]] = []
    for href in missing_sheets:
        violations.append({"rule": "stylesheet_missing",
                           "element": f"link[href={href!r}]",
                           "detail": f"local stylesheet not found: {href}"})

    _vp, vp_viol = _viewport_meta(root)
    violations.extend(vp_viol)

    body = next((n for n in _iter_nodes(root) if n.tag == "body"), root)
    walked = _visible_walk(body, engine)
    style_of = {id(n): st for n, _vis, st in walked}

    overflow_viol: List[Dict[str, Any]] = []
    overflow_contained = 0
    overflow_clamped = 0
    for node, visible, style in walked:
        if not visible or node.tag in ("html", "body"):
            continue
        w = length_px(style.get("width"))
        mw = length_px(style.get("min-width"))
        fixed = max([x for x in (w, mw) if x is not None], default=0.0)
        attr_w = node.attrs.get("width", "").strip()
        if node.tag in MEDIA_TAGS and re.fullmatch(r"\d+(?:\.\d+)?", attr_w):
            fixed = max(fixed, float(attr_w))
        if fixed <= viewport:
            continue
        if clamp_ok(style.get("max-width"), viewport):
            overflow_clamped += 1
            continue
        if _overflow_container_ancestor(node, style_of):
            overflow_contained += 1
            continue
        overflow_viol.append({
            "rule": "fixed_width_overflow",
            "element": _locator(node),
            "detail": f"fixed width/min-width {fixed:g}px > {viewport:g}px "
                      f"with no max-width clamp and no overflow-x container",
        })

    tap_viol: List[Dict[str, Any]] = []
    checked = 0
    passed = 0
    heights: List[float] = []
    widths: List[float] = []
    for node, visible, style in walked:
        if not visible or not _is_interactive(node):
            continue
        if _inside_svg(node) and not _is_real_control(node):
            continue
        checked += 1
        text = text_content(node) or node.attrs.get("placeholder", "")
        h, h_src = estimate_height(style, node.tag)
        asp = _svg_aspect_height(node, style_of, viewport)
        if asp is not None:
            content = (asp + _pad(style, "top") + _pad(style, "bottom")
                       + _border_box_h(style))
            if content > h:
                h, h_src = content, "aspect-svg"
        w, w_src = estimate_width(style, node, text)
        heights.append(h)
        if w != float("inf"):
            widths.append(w)
        ok = True
        if h < min_tap:
            ok = False
            tap_viol.append({
                "rule": "tap_target_height",
                "element": _locator(node),
                "detail": f"height {h:.1f}px < {min_tap:g}px ({h_src})",
            })
        if w != float("inf") and w < min_tap:
            ok = False
            tap_viol.append({
                "rule": "tap_target_width",
                "element": _locator(node),
                "detail": f"width {w:.1f}px < {min_tap:g}px ({w_src})",
            })
        if ok:
            passed += 1


    # Hidden modal surfaces (drawer asides, closed <dialog>s) are display:none
    # at load time, so the rendered walk above never tap-checks them. Audit
    # their declared sizes anyway: when a surface opens, its controls must
    # already meet the floor. Self-hidden, aria-hidden, display:none and
    # closed-<details> elements stay excluded (wave 55 pins); only
    # descendants of a [hidden] ancestor or a <dialog> count.
    hidden_viol: List[Dict[str, Any]] = []
    hidden_checked = 0

    def _under_modal_surface(node: Node) -> bool:
        p = node.parent
        while p is not None and p.tag != "body":
            if p.tag == "dialog" or "hidden" in p.attrs:
                return True
            p = p.parent
        return False

    for node, visible, style in walked:
        if visible or not _is_interactive(node):
            continue
        if not _under_modal_surface(node):
            continue
        if _inside_svg(node) and not _is_real_control(node):
            continue
        hidden_checked += 1
        text = text_content(node) or node.attrs.get("placeholder", "")
        h, h_src = estimate_height(style, node.tag)
        w, w_src = estimate_width(style, node, text)
        if h < min_tap:
            hidden_viol.append({
                "rule": "tap_target_height_hidden_surface",
                "element": _locator(node),
                "detail": f"height {h:.1f}px < {min_tap:g}px ({h_src}) inside "
                          "a hidden drawer/dialog surface",
            })
        if w != float("inf") and w < min_tap:
            hidden_viol.append({
                "rule": "tap_target_width_hidden_surface",
                "element": _locator(node),
                "detail": f"width {w:.1f}px < {min_tap:g}px ({w_src}) inside "
                          "a hidden drawer/dialog surface",
            })
    violations.extend(overflow_viol)
    violations.extend(tap_viol)
    violations.extend(hidden_viol)
    violations.sort(key=lambda v: (v["rule"], v["element"], v["detail"]))

    return {
        "page": page,
        "violations": violations,
        "overflow": {
            "fixed_width_candidates": overflow_contained + overflow_clamped + len(overflow_viol),
            "contained": overflow_contained,
            "clamped": overflow_clamped,
            "violations": overflow_viol,
        },
        "tap_targets": {
            "checked": checked,
            "passed": passed,
            "min_height_px": round(min(heights), 2) if heights else None,
            "min_width_px": round(min(widths), 2) if widths else None,
            "violations": tap_viol,
        },
        "hidden_surface_tap_targets": {
            "checked": hidden_checked,
            "violations": hidden_viol,
        },
        "viewport_meta": _vp,
    }


def resolve_pages(site: Path, files: Optional[Sequence[str]]) -> List[Path]:
    if files:
        return [site / f for f in files]
    pages: List[Path] = []
    idx = site / "index.html"
    if idx.is_file():
        pages.append(idx)
    cs = site / "case-studies"
    if cs.is_dir():
        pages.extend(sorted(cs.glob("*.html")))
    return pages


def audit_site(site: Path, files: Optional[Sequence[str]] = None,
               viewport: float = VIEWPORT_PX,
               min_tap: float = MIN_TAP_PX) -> Dict[str, Any]:
    pages = resolve_pages(site, files)
    if not pages:
        raise FileNotFoundError(f"no pages found under {site}")
    page_reports: List[Dict[str, Any]] = []
    by_rule: Dict[str, int] = {}
    for p in pages:
        if not p.is_file():
            raise FileNotFoundError(f"page not found: {p}")
        html = p.read_text(encoding="utf-8")
        rel = p.relative_to(site).as_posix() if p.is_relative_to(site) else p.name
        rep = audit_html(html, rel, p.parent, viewport, min_tap)
        page_reports.append(rep)
        for v in rep["violations"]:
            by_rule[v["rule"]] = by_rule.get(v["rule"], 0) + 1
    total = sum(by_rule.values())
    return {
        "schema": SCHEMA,
        "viewport_px": int(viewport),
        "min_tap_px": int(min_tap),
        "pages": page_reports,
        "summary": {
            "pages": len(page_reports),
            "violations": total,
            "by_rule": dict(sorted(by_rule.items())),
            "tap_targets_checked": sum(r["tap_targets"]["checked"] for r in page_reports),
            "tap_targets_passed": sum(r["tap_targets"]["passed"] for r in page_reports),
            "hidden_surface_controls_checked": sum(
                r["hidden_surface_tap_targets"]["checked"] for r in page_reports),
            "clean": total == 0,
        },
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--site", default=str(DEFAULT_SITE),
                    help="site root to audit (default: repo site/)")
    ap.add_argument("--files", nargs="*", default=None,
                    help="page paths relative to --site (default: index + case-studies)")
    ap.add_argument("--json", action="store_true", help="JSON report on stdout")
    args = ap.parse_args(argv)

    site = Path(args.site).resolve()
    try:
        report = audit_site(site, args.files)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=1, sort_keys=True))
    else:
        s = report["summary"]
        print(f"pages={s['pages']} violations={s['violations']} "
              f"tap_checked={s['tap_targets_checked']} "
              f"tap_passed={s['tap_targets_passed']} clean={s['clean']}")
        for pr in report["pages"]:
            for v in pr["violations"]:
                print(f"  {pr['page']}: [{v['rule']}] {v['element']} — {v['detail']}")
        if s["by_rule"]:
            print("by_rule=" + json.dumps(s["by_rule"], sort_keys=True))
    return 0 if report["summary"]["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
