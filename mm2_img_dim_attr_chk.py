#!/usr/bin/env python3
"""Wave 554 (mm2, 2027-01-01) — attribute-reservation EFFECTIVENESS audit for
``<img>`` width/height (HTML + linked CSS -> JSON/Markdown).

Schema ``l3-portfolio/img-dim-attr-chk/v1``. Pure stdlib, read-only, offline,
NO CLOCK (byte-deterministic output).

WHY THIS MODULE EXISTS — the measured ownership split
-----------------------------------------------------
Every incumbent in this repo answers a PRESENCE question:

* ``tools/cls_dimension_lint.py`` (W350) — ``L1 img_missing_dimensions``.
  Reads ONLY the HTML file it is handed (``read_text`` at line 146); it never
  opens a ``<link rel=stylesheet>``. Its ``A1 style_dimension_override``
  advisory is inline-``style`` only, and it fires merely because dims AND a
  style width/height coexist — it never asks what the CSS actually resolves to.
* ``scripts/check_img_lazy_cls.py`` — line 137: ``reserved = (has_w and has_h)
  or ("aspect-ratio" in style)``. Inline ``style`` substring test; no linked
  CSS at all.
* ``scripts/check_html_media.py`` (W58) ``R1`` — the only incumbent that DOES
  read linked CSS (``_page_css`` line 369) and resolve an ancestor chain
  (``_matching_bodies``). But its reservation test is
  ``if (w is None or h is None) and not reserved_by_css`` (line 426): CSS is
  consulted ONLY when an attribute is already missing. When ``width`` and
  ``height`` are both present it stops, and ``R4`` is skipped outright whenever
  a matching rule sets ``object-fit``.

So the whole class "attributes are present but the cascade DEFEATS them" is
unowned. That class is where the actual layout shift hides, because the markup
looks correct to every presence linter. Three distinct defeats, all measured
live on ``site/`` (149 pages, 109 ``<img>``, 0 missing attributes):

  1. CSS sets ``width`` AND ``height`` to definite values -> the attribute
     ratio is inert; the reserved box is the CSS box.
  2. CSS sets BOTH to ``auto`` -> the reservation is gone entirely. The
     attributes are decorative. (``site/index.html:1006``, matched by
     ``body.landing-page .vp-lb-stage img``.)
  3. CSS sets a definite ``aspect-ratio`` that DISAGREES with the attribute
     ratio -> the box reserved before load is not the box painted after load.
     (``site/videos.html:85``: ``width=832 height=480`` is 1.7333, the rule
     says ``16 / 9`` = 1.7778, 2.56% apart.)

Defeat 2 is the highest-severity finding this module can produce: an ``<img>``
carrying a complete, valid, positive-integer width/height pair that reserves
nothing at all.

APPROXIMATIONS, stated rather than hidden
-----------------------------------------
* Cascade ORDER is modelled as source order across the concatenated
  stylesheets, last declaration wins per property. Specificity is NOT computed.
  The bias is deliberate and fail-LOUD for the defeat laws: any matching rule
  that sets a definite value is enough to defeat the attributes, so a
  specificity mistake can produce a finding but never suppress one.
* A selector this module cannot decide (``:not()``, attribute selectors,
  pseudo-classes, ``*``, sibling combinators, ``&``) is treated as NOT
  matching, and each such selector that mentions ``img`` is reported once as
  ``A4 selector_undecidable`` so the blind spot is visible instead of silent.
* ``@media print`` rules are dropped: print pagination has no CLS. Other
  conditional at-rules (``@media (max-width: …)``, ``@supports``,
  ``@container``, ``@layer``, ``@scope``) DO apply at some viewport, so they
  are kept and demoted to ``A3 conditional_defeat`` rather than reported as a
  hard error.
* Percentage lengths are DEFINITE. ``check_html_media._to_px`` returns ``None``
  for ``%`` (line 90-91), which is right for its "is this wider than a phone"
  question and wrong for "does this reserve a box": ``width:100%;height:100%``
  is a fully determined box.
* ``srcset``/``sizes`` are NOT modelled. Measured: 0 of the 109 ``<img>`` in
  ``site/`` carry either, so there is no live case to be wrong about.

LAWS (severity; advisories never move the exit code)
----------------------------------------------------
  E1 attrs_missing            ERROR    no usable width+height pair and no CSS
                                       reservation (definite aspect-ratio, or
                                       definite width AND height).
  E2 attr_defeated_by_css_box ERROR    attribute pair present, cascade sets
                                       BOTH width and height to definite
                                       values: the attribute ratio is inert.
  E3 attr_defeated_by_css_auto ERROR   attribute pair present, cascade sets
                                       BOTH to ``auto``: nothing is reserved.
  E4 css_aspect_ratio_mismatch ERROR   attribute pair present, cascade sets a
                                       definite aspect-ratio differing from the
                                       attribute ratio by more than
                                       ``--ratio-tolerance`` (default 0.02).
  E5 attr_not_positive_int    ERROR    a declared width/height is present but
                                       not a positive integer (``0``, ``-5``,
                                       ``100%``, ``auto``, ``12px``, ``1e3``).
  A1 partial_attr             ADVISORY exactly one of width/height declared.
  A2 no_css_context           ADVISORY no stylesheet was resolvable for the
                                       page, so E2/E3/E4 are unjudgeable.
  A3 conditional_defeat       ADVISORY a defeat was found only inside a
                                       conditional at-rule.
  A4 selector_undecidable     ADVISORY a selector mentioning ``img`` could not
                                       be decided by this matcher.
  A5 css_aspect_ratio_parity  ADVISORY cascade aspect-ratio agrees with the
                                       attribute ratio within tolerance.

Exit codes (fail-closed): ``0`` clean (advisories included) · ``1`` one or
more ERROR findings · ``2`` usage, bounds or IO error. An unreadable page wins
over findings.

Citations (live-verified 2027-01-01):
  https://web.dev/articles/optimize-cls — "modern browsers set the default
    aspect ratio of images based on an image's width and height attributes";
    the attributes reserve space only when CSS does not override them.
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img —
    the width/height pair is an aspect hint the loaded image overrides.
  https://html.spec.whatwg.org/multipage/embedded-content.html — the ``img``
    element's dimension attributes are presentational hints.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/img-dim-attr-chk/v1"
VERSION = "1.0.0"

DEFAULT_RATIO_TOLERANCE = 0.02

#: Void elements never enter the ancestor chain.
VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})

#: At-rules whose bodies contain style rules that CAN apply at some viewport.
CONDITIONAL_AT = frozenset({"media", "supports", "container", "layer", "scope"})

#: At-rules whose bodies are not style rules at all.
SKIP_AT = frozenset({
    "keyframes", "-webkit-keyframes", "-moz-keyframes", "font-face",
    "import", "charset", "namespace", "page", "property", "counter-style",
})

#: CSS-wide keywords that mean "no definite box on this axis".
AUTO_KEYWORDS = frozenset({
    "auto", "initial", "unset", "revert", "revert-layer", "inherit",
    "fit-content", "min-content", "max-content", "none", "normal",
})

_POS_INT_RE = re.compile(r"^[1-9][0-9]*$")
_AT_NAME_RE = re.compile(r"^@\s*([-\w]+)", re.I)
_SIMPLE_COMPOUND_RE = re.compile(r"^([a-zA-Z][\w-]*)?((?:[.#][\w-]+)*)$")
_ID_RE = re.compile(r"#([\w-]+)")
_CLASS_RE = re.compile(r"\.([\w-]+)")
_IMG_MENTION_RE = re.compile(r"(^|[\s>+~])img($|[\s>+~.#\[:])", re.I)
_PRINT_MEDIA_RE = re.compile(r"\bprint\b", re.I)
_DOUBLED_COMBINATOR_RE = re.compile(r"[>+~]\s*[>+~]")
#: Guards the inclusive tolerance boundary against float representation error
#: (2.0 vs 2.04 is exactly 2%, but computes as 0.020000000000000018).
_RATIO_EPSILON = 1e-9
_LENGTH_PCT_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)(px|%|em|rem|vw|vh|vmin|vmax|cm|mm|in|pt|pc|q|ch|ex)?$", re.I)


class BoundsError(ValueError):
    """Raised for an out-of-range tuning argument (mapped to exit code 2)."""


# --------------------------------------------------------------------------
# CSS parsing
# --------------------------------------------------------------------------

def blank_comments(css: str) -> str:
    """Replace ``/* … */`` with spaces, preserving offsets and newlines."""
    out: List[str] = []
    i = 0
    n = len(css)
    while i < n:
        if css.startswith("/*", i):
            j = css.find("*/", i + 2)
            end = n if j < 0 else j + 2
            out.append("".join("\n" if c == "\n" else " " for c in css[i:end]))
            i = end
            continue
        out.append(css[i])
        i += 1
    return "".join(out)


def _read_block(src: str, open_idx: int) -> Tuple[int, str]:
    """From the ``{`` at ``open_idx``, return (index after matching ``}``, body).

    Quotes are respected so a ``}`` inside a string does not close the block.
    An unterminated block consumes the rest of the input.
    """
    depth = 0
    i = open_idx
    n = len(src)
    quote = ""
    body_start = open_idx + 1
    while i < n:
        c = src[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = ""
            i += 1
            continue
        if c in "\"'":
            quote = c
            i += 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1, src[body_start:i]
        i += 1
    return n, src[body_start:]


def _is_print_only(prelude: str) -> bool:
    """True when an ``@media`` prelude can only ever match print.

    ``@media print`` is dropped (print pagination has no CLS) but
    ``@media print, screen`` is KEPT: the screen branch does apply, so dropping
    the whole block would hide a real defeat.
    """
    _, _, query = prelude.partition("media")
    parts = [p.strip().lower() for p in _split_top_level(query, ",") if p.strip()]
    if not parts:
        return False
    return all(p.split()[0] == "print" if p.split() else False for p in parts)


def split_selectors(prelude: str) -> List[str]:
    """Split a selector list on top-level commas."""
    parts: List[str] = []
    depth = 0
    buf: List[str] = []
    for c in prelude:
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(0, depth - 1)
        if c == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(c)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return [p for p in parts if p]


def parse_css(css: str) -> List[Dict[str, Any]]:
    """Parse CSS text into style rules in source order.

    Each rule is ``{"selector", "body", "at_stack", "conditional", "order"}``.
    ``@media print`` subtrees are dropped. Non-style at-rules
    (``@keyframes``, ``@font-face``, …) are skipped whole.
    """
    src = blank_comments(css)
    rules: List[Dict[str, Any]] = []
    at_stack: List[str] = []
    pushed: List[bool] = []
    buf: List[str] = []
    i = 0
    n = len(src)
    order = 0
    while i < n:
        c = src[i]
        if c == "{":
            prelude = "".join(buf).strip()
            buf = []
            if prelude.startswith("@"):
                m = _AT_NAME_RE.match(prelude)
                name = (m.group(1).lower() if m else "")
                if name in SKIP_AT:
                    i, _ = _read_block(src, i)
                    continue
                if name == "media" and _is_print_only(prelude):
                    i, _ = _read_block(src, i)
                    continue
                if name in CONDITIONAL_AT:
                    at_stack.append(prelude)
                    pushed.append(True)
                    i += 1
                    continue
                # Unknown at-rule: skip its block rather than misread it as CSS.
                i, _ = _read_block(src, i)
                continue
            i, body = _read_block(src, i)
            conditional = bool(at_stack)
            for sel in split_selectors(prelude):
                rules.append({
                    "selector": sel,
                    "body": body,
                    "at_stack": list(at_stack),
                    "conditional": conditional,
                    "order": order,
                })
                order += 1
            continue
        if c == "}":
            if pushed:
                if pushed.pop():
                    at_stack.pop()
            i += 1
            continue
        if c == ";":
            buf = []
            i += 1
            continue
        buf.append(c)
        i += 1
    return rules


def declarations(body: str) -> List[Tuple[str, str]]:
    """Return ``(property, value)`` pairs of a rule body in source order.

    Values keep their internal whitespace collapsed; ``!important`` is kept
    in the value because this module never resolves the cascade by weight.
    """
    out: List[Tuple[str, str]] = []
    for chunk in _split_top_level(body, ";"):
        if ":" not in chunk:
            continue
        prop, _, val = chunk.partition(":")
        prop = prop.strip().lower()
        val = " ".join(val.split())
        if prop and val:
            out.append((prop, val))
    return out


def _split_top_level(text: str, sep: str) -> List[str]:
    parts: List[str] = []
    depth = 0
    quote = ""
    buf: List[str] = []
    i = 0
    while i < len(text):
        c = text[i]
        if quote:
            buf.append(c)
            if c == "\\" and i + 1 < len(text):
                buf.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                quote = ""
            i += 1
            continue
        if c in "\"'":
            quote = c
            buf.append(c)
            i += 1
            continue
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(0, depth - 1)
        if c == sep and depth == 0:
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(c)
        i += 1
    parts.append("".join(buf))
    return parts


def decl_of(body: str, prop: str) -> Optional[str]:
    """Last declaration of ``prop`` in ``body`` (source order), else ``None``."""
    found: Optional[str] = None
    for p, v in declarations(body):
        if p == prop:
            found = v
    return found


def strip_important(value: str) -> str:
    return re.sub(r"\s*!\s*important\s*$", "", value, flags=re.I).strip()


def is_definite(value: Optional[str]) -> bool:
    """True when a CSS value determines a box on its axis.

    Percentages ARE definite (``width:100%`` reserves a box); CSS-wide
    keywords and ``auto`` are not.
    """
    if value is None:
        return False
    v = strip_important(value).strip().lower()
    if not v:
        return False
    if v in AUTO_KEYWORDS:
        return False
    if v.startswith("calc(") or v.startswith("clamp(") or v.startswith("min(") \
            or v.startswith("max(") or v.startswith("var("):
        return True
    return bool(_LENGTH_PCT_RE.match(v))


def is_auto(value: Optional[str]) -> bool:
    """True when the value explicitly resolves the axis to ``auto``-like."""
    if value is None:
        return False
    v = strip_important(value).strip().lower()
    return v in AUTO_KEYWORDS


def parse_aspect_ratio(value: Optional[str]) -> Optional[float]:
    """Return the numeric ratio of a definite ``aspect-ratio`` value.

    ``None`` for ``auto``, ``auto 16/9`` (the auto keyword wins — the used
    ratio comes from the content), an unparseable value, or a zero
    denominator.
    """
    if value is None:
        return None
    v = strip_important(value).strip().lower()
    if not v:
        return None
    v = v.replace(" ", "")
    if "auto" in v:
        return None
    if "/" in v:
        num, _, den = v.partition("/")
        try:
            a = float(num)
            b = float(den)
        except ValueError:
            return None
        if a <= 0 or b <= 0:
            return None
        return a / b
    try:
        r = float(v)
    except ValueError:
        return None
    return r if r > 0 else None


# --------------------------------------------------------------------------
# Selector matching
# --------------------------------------------------------------------------

def _match_compound(sel: str, el: Dict[str, Any]) -> Optional[bool]:
    """``True``/``False`` for a decidable compound, ``None`` when undecidable."""
    sel = sel.strip()
    if not sel:
        return None
    m = _SIMPLE_COMPOUND_RE.match(sel)
    if not m:
        return None
    tag = m.group(1)
    rest = m.group(2) or ""
    if tag and tag.lower() != el["tag"].lower():
        return False
    for i in _ID_RE.findall(rest):
        if el.get("id") != i:
            return False
    have = set((el.get("class") or "").split())
    for c in _CLASS_RE.findall(rest):
        if c not in have:
            return False
    return True


def selector_parts(selector: str) -> Optional[List[str]]:
    """Split a selector into ancestor-ordered compounds, or ``None``.

    ``None`` means this matcher cannot decide the selector (``:not()``,
    attribute selectors, pseudo-classes, ``*``, sibling combinators, ``&``).
    """
    s = selector.strip()
    if not s:
        return None
    if any(ch in s for ch in "*[]&+~"):
        return None
    if _DOUBLED_COMBINATOR_RE.search(s):
        return None
    if ":" in s:
        return None
    if "::" in s:
        return None
    parts = [p for p in s.replace(">", " ").split() if p]
    if not parts:
        return None
    for p in parts:
        if _SIMPLE_COMPOUND_RE.match(p) is None:
            return None
    return parts


def match_selector(selector: str, el: Dict[str, Any],
                   chain: Sequence[Dict[str, Any]]) -> Optional[bool]:
    """Match ``selector`` against ``el`` with ancestor ``chain``.

    Descendant and child combinators are both matched as "some ancestor, in
    order" — the same approximation ``check_html_media`` documents. Returns
    ``None`` when the selector is undecidable.
    """
    parts = selector_parts(selector)
    if parts is None:
        return None
    if _match_compound(parts[-1], el) is not True:
        return False
    need = parts[:-1]
    if not need:
        return True
    idx = len(chain) - 1
    for req in reversed(need):
        found = False
        while idx >= 0:
            if _match_compound(req, chain[idx]) is True:
                found = True
                idx -= 1
                break
            idx -= 1
        if not found:
            return False
    return True


# --------------------------------------------------------------------------
# HTML extraction
# --------------------------------------------------------------------------

class _ImgParser(HTMLParser):
    """Collect ``<img>`` start tags with 1-based lines, ancestor chains and the
    page's inline ``<style>`` text plus ``<link rel=stylesheet>`` hrefs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: List[Dict[str, Any]] = []
        self.styles: List[str] = []
        self.css_links: List[str] = []
        self._stack: List[Dict[str, Any]] = []
        self._in_style = False

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        d: Dict[str, Any] = {k.lower(): (v if v is not None else "") for k, v in attrs}
        d["tag"] = tag.lower()
        if tag.lower() == "img":
            self.imgs.append({
                "line": self.getpos()[0],
                "attrs": d,
                "chain": [dict(x) for x in self._stack],
            })
        if tag.lower() == "style":
            self._in_style = True
        if tag.lower() == "link":
            rel = (d.get("rel") or "").lower()
            if "stylesheet" in rel and d.get("href"):
                self.css_links.append(d["href"])
        if tag.lower() not in VOID_TAGS:
            self._stack.append(d)

    def handle_startendtag(self, tag: str, attrs: Any) -> None:
        d: Dict[str, Any] = {k.lower(): (v if v is not None else "") for k, v in attrs}
        d["tag"] = tag.lower()
        if tag.lower() == "img":
            self.imgs.append({
                "line": self.getpos()[0],
                "attrs": d,
                "chain": [dict(x) for x in self._stack],
            })

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "style":
            self._in_style = False
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i]["tag"] == t:
                del self._stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.styles.append(data)


def extract_imgs(html: str) -> Dict[str, Any]:
    """Parse one page -> ``{"imgs", "styles", "css_links"}``."""
    p = _ImgParser()
    p.feed(html)
    p.close()
    return {"imgs": p.imgs, "styles": p.styles, "css_links": p.css_links}


def page_css(doc: Dict[str, Any], page_dir: Optional[Path]) -> Tuple[str, List[str]]:
    """Concatenate inline ``<style>`` text and resolvable local stylesheets.

    Returns ``(css_text, unresolved_hrefs)``. Remote, protocol-relative and
    ``data:`` hrefs are never fetched (offline law) and are reported as
    unresolved.
    """
    parts: List[str] = list(doc["styles"])
    unresolved: List[str] = []
    for href in doc["css_links"]:
        raw = href.split("?", 1)[0].split("#", 1)[0]
        if raw.startswith(("http://", "https://", "//", "data:", "mailto:")):
            unresolved.append(href)
            continue
        if page_dir is None:
            unresolved.append(href)
            continue
        f = (page_dir / raw).resolve()
        try:
            parts.append(f.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            unresolved.append(href)
    return "\n".join(parts), unresolved


# --------------------------------------------------------------------------
# Dimension resolution
# --------------------------------------------------------------------------

def attr_positive_int(value: Optional[str]) -> Optional[int]:
    """Return the positive integer a width/height attribute holds, else ``None``.

    ``None`` covers absent, empty, ``0``, negatives, ``100%``, ``auto``,
    ``12px`` and ``1e3`` — an HTML dimension attribute must be a bare
    non-negative integer, and 0 reserves nothing.
    """
    if value is None:
        return None
    v = value.strip()
    if not _POS_INT_RE.match(v):
        return None
    n = int(v)
    return n if n > 0 else None


def resolve_css(el: Dict[str, Any], chain: Sequence[Dict[str, Any]],
                rules: Sequence[Dict[str, Any]],
                inline_style: str) -> Dict[str, Any]:
    """Resolve width/height/aspect-ratio for one ``<img>`` from matching rules.

    Source order wins per property; specificity is not computed. Inline
    ``style`` is applied last. Every matching rule that sets a definite value
    is recorded so a defeat cannot be hidden by an earlier declaration.
    """
    matched: List[Dict[str, Any]] = []
    undecidable: List[str] = []
    for r in rules:
        verdict = match_selector(r["selector"], el, chain)
        if verdict is None:
            if _IMG_MENTION_RE.search(r["selector"]):
                undecidable.append(r["selector"])
            continue
        if verdict:
            matched.append(r)
    width = height = aspect = None
    definite_any_w = definite_any_h = False
    auto_both = False
    sources: List[str] = []
    conditional = False
    for r in matched:
        w = decl_of(r["body"], "width")
        h = decl_of(r["body"], "height")
        a = decl_of(r["body"], "aspect-ratio")
        touched = False
        if w is not None:
            width = w
            touched = True
            if is_definite(w):
                definite_any_w = True
        if h is not None:
            height = h
            touched = True
            if is_definite(h):
                definite_any_h = True
        if a is not None:
            aspect = a
            touched = True
        if touched:
            sources.append(r["selector"])
            if r["conditional"]:
                conditional = True
    if inline_style:
        w = decl_of(inline_style, "width")
        h = decl_of(inline_style, "height")
        a = decl_of(inline_style, "aspect-ratio")
        if w is not None:
            width = w
            if is_definite(w):
                definite_any_w = True
        if h is not None:
            height = h
            if is_definite(h):
                definite_any_h = True
        if a is not None:
            aspect = a
        if w is not None or h is not None or a is not None:
            sources.append("[inline style]")
    auto_both = is_auto(width) and is_auto(height)
    return {
        "width": width,
        "height": height,
        "aspect_ratio": aspect,
        "definite_width": definite_any_w,
        "definite_height": definite_any_h,
        "auto_both": auto_both,
        "matched_selectors": sources,
        "undecidable": undecidable,
        "conditional": conditional,
    }


def css_reserves(res: Dict[str, Any]) -> bool:
    """True when the cascade alone reserves a box (no attributes needed)."""
    if parse_aspect_ratio(res["aspect_ratio"]) is not None:
        return True
    return bool(res["definite_width"] and res["definite_height"])


# --------------------------------------------------------------------------
# Audit
# --------------------------------------------------------------------------

def _finding(source: str, line: int, code: str, severity: str, kind: str,
             detail: str) -> Dict[str, Any]:
    return {"source": source, "line": line, "code": code,
            "severity": severity, "kind": kind, "detail": detail}


def audit_html(html: str, source: str = "(memory)",
               page_dir: Optional[Path] = None,
               css_text: Optional[str] = None,
               ratio_tolerance: float = DEFAULT_RATIO_TOLERANCE) -> Dict[str, Any]:
    """Audit one page.

    ``css_text`` overrides stylesheet resolution (used by tests and by callers
    that already hold the CSS). ``page_dir`` enables linked-stylesheet reads.
    """
    if ratio_tolerance <= 0:
        raise BoundsError("ratio_tolerance must be > 0")
    doc = extract_imgs(html)
    if css_text is None:
        css_text, unresolved_links = page_css(doc, page_dir)
    else:
        unresolved_links = []
    rules = parse_css(css_text)
    has_css_context = bool(css_text.strip())
    findings: List[Dict[str, Any]] = []
    seen_undecidable: set = set()
    census = {"imgs": 0, "attrs_complete": 0, "attrs_partial": 0,
              "attrs_absent": 0, "reserved_by_attrs": 0,
              "reserved_by_css_only": 0, "unreserved": 0,
              "css_rules": len(rules), "css_unresolved_links": len(unresolved_links)}

    for img in doc["imgs"]:
        census["imgs"] += 1
        a = img["attrs"]
        line = img["line"]
        raw_w = a.get("width")
        raw_h = a.get("height")
        w = attr_positive_int(raw_w)
        h = attr_positive_int(raw_h)
        inline = a.get("style") or ""
        res = resolve_css(a, img["chain"], rules, inline)
        label = "<img> src=%s" % ((a.get("src") or "(none)")[:60])

        for sel in res["undecidable"]:
            if sel in seen_undecidable:
                continue
            seen_undecidable.add(sel)
            findings.append(_finding(
                source, line, "A4", "advisory", "selector_undecidable",
                "selector %r mentions img but this matcher cannot decide it; "
                "treated as not matching" % sel))

        for attr, raw, val in (("width", raw_w, w), ("height", raw_h, h)):
            # ``raw is not None`` distinguishes an absent attribute from a
            # present-but-empty or valueless one; both unusable forms are junk.
            if raw is not None and val is None:
                findings.append(_finding(
                    source, line, "E5", "error", "attr_not_positive_int",
                    '%s %s="%s" is not a positive integer, so it reserves '
                    'nothing' % (label, attr, raw)))

        if w is not None and h is not None:
            census["attrs_complete"] += 1
        elif w is not None or h is not None:
            census["attrs_partial"] += 1
        else:
            census["attrs_absent"] += 1

        if w is not None and h is not None:
            census["reserved_by_attrs"] += 1
            attr_ratio = w / h
            css_ar = parse_aspect_ratio(res["aspect_ratio"])
            sev_code = None
            if res["auto_both"] and css_ar is None:
                sev_code = ("E3", "attr_defeated_by_css_auto",
                            "width=%s height=%s are present but the cascade "
                            "sets BOTH axes to auto (%s): nothing is reserved "
                            "and the attributes are decorative"
                            % (raw_w, raw_h,
                               ", ".join(res["matched_selectors"]) or "inline"))
            elif res["definite_width"] and res["definite_height"] \
                    and css_ar is None:
                sev_code = ("E2", "attr_defeated_by_css_box",
                            "width=%s height=%s are present but the cascade "
                            "sets BOTH axes to definite values (width:%s "
                            "height:%s via %s): the attribute ratio is inert"
                            % (raw_w, raw_h, res["width"], res["height"],
                               ", ".join(res["matched_selectors"]) or "inline"))
            elif css_ar is not None:
                rel = abs(css_ar - attr_ratio) / attr_ratio
                if rel > ratio_tolerance + _RATIO_EPSILON:
                    sev_code = ("E4", "css_aspect_ratio_mismatch",
                                "width=%s height=%s declares ratio %.4f but "
                                "the cascade sets aspect-ratio:%s (%.4f), "
                                "%.2f%% apart: the box reserved before load "
                                "is not the box painted after it"
                                % (raw_w, raw_h, attr_ratio,
                                   res["aspect_ratio"], css_ar, rel * 100))
                else:
                    findings.append(_finding(
                        source, line, "A5", "advisory",
                        "css_aspect_ratio_parity",
                        "cascade aspect-ratio:%s agrees with the attribute "
                        "ratio %.4f within %.4f"
                        % (res["aspect_ratio"], attr_ratio, ratio_tolerance)))
            if sev_code is not None:
                code, kind, detail = sev_code
                if res["conditional"]:
                    findings.append(_finding(
                        source, line, "A3", "advisory", "conditional_defeat",
                        "%s would fire (%s) but only inside a conditional "
                        "at-rule" % (code, kind)))
                else:
                    findings.append(_finding(
                        source, line, code, "error", kind,
                        "%s: %s" % (label, detail)))
            continue

        # No usable attribute pair.
        if css_reserves(res):
            census["reserved_by_css_only"] += 1
            if w is not None or h is not None:
                findings.append(_finding(
                    source, line, "A1", "advisory", "partial_attr",
                    "%s declares only one of width/height; the box is reserved "
                    "by CSS (%s)"
                    % (label, ", ".join(res["matched_selectors"]) or "inline")))
            continue

        census["unreserved"] += 1
        if w is not None or h is not None:
            findings.append(_finding(
                source, line, "A1", "advisory", "partial_attr",
                "%s declares only one of width/height and CSS reserves "
                "nothing" % label))
        missing = []
        if w is None:
            missing.append("width")
        if h is None:
            missing.append("height")
        findings.append(_finding(
            source, line, "E1", "error", "attrs_missing",
            "%s has no usable %s and the cascade reserves no box "
            "(no definite aspect-ratio, no definite width+height)"
            % (label, " and ".join(missing))))

    if census["imgs"] and not has_css_context:
        findings.append(_finding(
            source, 1, "A2", "advisory", "no_css_context",
            "no stylesheet text was resolvable for this page, so E2/E3/E4 "
            "are unjudgeable; only attribute presence was checked"))

    findings.sort(key=lambda f: (f["source"], f["line"], f["code"], f["kind"],
                                 f["detail"]))
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = sum(1 for f in findings if f["severity"] == "advisory")
    return {"schema": SCHEMA, "source": source, "census": census,
            "findings": findings, "errors": errors, "advisories": advisories}


def audit_files(paths: Iterable[Path],
                ratio_tolerance: float = DEFAULT_RATIO_TOLERANCE
                ) -> Dict[str, Any]:
    """Audit explicit HTML files, merging findings in deterministic order."""
    reports: List[Dict[str, Any]] = []
    read_errors: List[Dict[str, str]] = []
    for p in paths:
        try:
            text = Path(p).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            read_errors.append({"source": str(p), "error": str(exc)})
            continue
        reports.append(audit_html(text, str(p), Path(p).parent,
                                  ratio_tolerance=ratio_tolerance))
    return _merge(reports, read_errors, ratio_tolerance)


def audit_root(root: Path,
               ratio_tolerance: float = DEFAULT_RATIO_TOLERANCE
               ) -> Dict[str, Any]:
    """Audit every ``*.html`` under ``root`` in sorted path order."""
    root = Path(root)
    paths = sorted(p for p in root.rglob("*.html") if p.is_file())
    return audit_files(paths, ratio_tolerance=ratio_tolerance)


def _merge(reports: Sequence[Dict[str, Any]],
           read_errors: Sequence[Dict[str, str]],
           ratio_tolerance: float) -> Dict[str, Any]:
    findings = sorted(
        (f for r in reports for f in r["findings"]),
        key=lambda f: (f["source"], f["line"], f["code"], f["kind"], f["detail"]))
    census: Dict[str, int] = {}
    for r in reports:
        for k, v in r["census"].items():
            census[k] = census.get(k, 0) + v
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "ratio_tolerance": ratio_tolerance,
        "files_scanned": len(reports),
        "census": census,
        "findings": findings,
        "errors": sum(1 for f in findings if f["severity"] == "error"),
        "advisories": sum(1 for f in findings if f["severity"] == "advisory"),
        "read_errors": list(read_errors),
        "files": list(reports),
    }


def format_findings(report: Dict[str, Any], limit: int = 0) -> str:
    """Byte-deterministic text report (NO CLOCK)."""
    c = report.get("census", {})
    lines = ["%s v%s" % (report.get("schema", SCHEMA), report.get("version", VERSION)),
             "files_scanned: %d" % report.get("files_scanned", 1),
             "imgs: %d | attrs_complete: %d | attrs_partial: %d | attrs_absent: %d"
             % (c.get("imgs", 0), c.get("attrs_complete", 0),
                c.get("attrs_partial", 0), c.get("attrs_absent", 0)),
             "reserved_by_attrs: %d | reserved_by_css_only: %d | unreserved: %d"
             % (c.get("reserved_by_attrs", 0), c.get("reserved_by_css_only", 0),
                c.get("unreserved", 0)),
             "css_rules: %d | css_unresolved_links: %d"
             % (c.get("css_rules", 0), c.get("css_unresolved_links", 0)),
             "errors: %d | advisories: %d"
             % (report.get("errors", 0), report.get("advisories", 0)),
             ""]
    findings = report.get("findings", [])
    shown = findings if limit <= 0 else findings[:limit]
    for f in shown:
        lines.append("%s:%d %s %s %s — %s"
                     % (f["source"], f["line"], f["severity"], f["code"],
                        f["kind"], f["detail"]))
    if limit > 0 and len(findings) > limit:
        lines.append("… %d more finding(s) suppressed by --limit"
                     % (len(findings) - limit))
    for e in report.get("read_errors", []):
        lines.append("READ ERROR %s: %s" % (e["source"], e["error"]))
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_img_dim_attr_chk.py",
        description="Attribute-reservation effectiveness audit for <img> "
                    "width/height against the resolved CSS cascade.")
    ap.add_argument("--root", help="directory scanned recursively for *.html")
    ap.add_argument("--file", action="append", default=[],
                    help="explicit HTML file (repeatable)")
    ap.add_argument("--ratio-tolerance", type=float,
                    default=DEFAULT_RATIO_TOLERANCE,
                    help="relative aspect-ratio tolerance (default 0.02)")
    ap.add_argument("--json", action="store_true", help="print JSON to stdout")
    ap.add_argument("--limit", type=int, default=0,
                    help="cap printed findings (0 = all)")
    ap.add_argument("--quiet", action="store_true", help="rc only")
    args = ap.parse_args(argv)

    if not args.root and not args.file:
        ap.error("give --root and/or --file")
    if args.ratio_tolerance <= 0:
        print("error: --ratio-tolerance must be > 0", file=sys.stderr)
        return 2
    if args.limit < 0:
        print("error: --limit must be >= 0", file=sys.stderr)
        return 2

    paths: List[Path] = [Path(p) for p in args.file]
    if args.root:
        root = Path(args.root)
        if not root.is_dir():
            print("error: --root is not a directory: %s" % args.root,
                  file=sys.stderr)
            return 2
        paths.extend(sorted(p for p in root.rglob("*.html") if p.is_file()))
    if not paths:
        print("error: no HTML files found", file=sys.stderr)
        return 2

    try:
        report = audit_files(paths, ratio_tolerance=args.ratio_tolerance)
    except BoundsError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    elif not args.quiet:
        sys.stdout.write(format_findings(report, limit=args.limit))

    if report["read_errors"]:
        for e in report["read_errors"]:
            print("error: cannot read %s: %s" % (e["source"], e["error"]),
                  file=sys.stderr)
        return 2
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
