#!/usr/bin/env python3
"""mm2_svg_tok_q38.py — standalone-SVG colour-token audit (Wave 573, mm2).

Pure stdlib, read-only, deterministic: no clock, no RNG, no network, no writes
except the paths the caller passes to ``--json-out``. Schema
``l3-portfolio/mm2-svg-tok/v1``.

THE QUESTION THIS OWNS
----------------------
A standalone ``.svg`` file is a *document of its own*. When a page embeds it
with ``<img src=...>`` the browser renders it in an isolated document: host CSS
custom properties do not cross the boundary, and ``currentColor`` resolves
against the SVG's own initial ``color`` rather than the embedding element's.
So a standalone SVG has exactly two ways to be theme-compatible:

  1. carry its own opaque full-bleed backdrop, so the host surface never shows
     through and the palette is self-contained; or
  2. be transparent and depend on the host surface — in which case its inks
     must clear the contrast floor against EVERY host surface it can land on.

No incumbent answers that. Measured on this tree (2027-01-01, 100 standalone
SVGs, 13 of them embedded by ``site/index.html`` and
``site/pass-at-k-confidence-bands.html`` through ``<img src>``):

  * ``scripts/check_svg_contrast.py`` (W173) resolves ONE background per file —
    a covering ``<rect>``, else a root ``style="background:..."``, else the
    literal ``#ffffff`` fallback — and grades every text fill against it. The 13
    embedded charts paint their backdrop as a full-bleed ``<path>`` (matplotlib
    ``patch_1``), which that resolver does not see, so all 13 fall through to
    the ``#ffffff`` fallback and it reports 52 A4 violations against a surface
    the file never paints. Its own output says ``bg=fallback-#ffffff``.
  * ``tools/svg_wcag_palette_cli.py`` also needs a declared background and
    errors out (``no declared background``) on the same path-backdrop files, so
    it grades 1 of the 13.
  * ``scripts/css_color_token_audit_cli.py`` (W119) decides in-token vs
    out-of-token for CSS literals and never opens an SVG.
  * ``mm2_contrast_pair_chk`` (W553) grades CSS theme scopes; ``mm2_palette_ct_ok``
    (W572) grades a palette's greyscale separation; neither reads SVG markup.

WHAT THIS MODULE DOES INSTEAD
-----------------------------
It resolves, per ``<text>`` element, the surface that element is actually
painted on — the topmost opaque solid-hex shape containing the text anchor in
document (paint) order — and grades that ink against THAT surface. Surfaces it
cannot resolve to a solid hex (an embedded raster ``<image>``, a translucent
fill, a gradient/pattern reference, an unsupported path grammar) are reported as
``SC08_surface_ungradeable`` and never convicted: an ungradeable surface is a
blind spot, not a failure.

LAWS
----
ERROR
  SC01_malformed_hex          a paint value that starts with ``#`` is not a
                              valid ``#rgb`` / ``#rgba`` / ``#rrggbb`` /
                              ``#rrggbbaa`` token, so the declaration is invalid
                              and the element falls back to the inherited or
                              initial paint.
  SC02_theme_inherit_token    a paint value uses ``currentColor`` or ``var()``.
                              In a standalone SVG those resolve against the
                              SVG's own initial values, not the host theme, so
                              the author sees the host colour inline and the
                              shipped file paints something else.
  SC06_ink_below_aa           a text ink whose resolved surface is a solid hex
                              scores below the contrast floor (default 4.5,
                              WCAG 2.2 SC 1.4.3) on that surface.
  SC07_ink_below_aa_on_host   the file has no opaque full-bleed backdrop, so the
                              host surface shows through, and a text ink scores
                              below the floor on one of the declared host
                              surfaces.
WARNING
  SC03_alpha_hex              4- or 8-digit hex carries alpha in the token. It is
                              valid CSS Color 4, but non-browser SVG
                              rasterisers (older librsvg / Inkscape / PDF
                              converters) reject it and fall back to opaque.
  SC04_notation_duplicate     one canonical colour is written in two or more
                              distinct notations in one file (``#fff`` and
                              ``#ffffff``, or mixed case): the palette is not
                              tokenised, so a future re-theme misses one form.
  SC05_near_duplicate         two distinct canonical colours within
                              ``near_delta`` per channel that are
                              interchangeable in place — two text inks resolved
                              to the SAME surface, or two opaque fills whose
                              boxes overlap. Distinguishable only by palette
                              luck; a re-theme or a colour-blind viewer loses the
                              difference.
  SC08_surface_ungradeable    a text ink whose surface is a raster image, a
                              translucent fill, a paint server, or geometry this
                              parser cannot bound. Census, never a conviction.
  SC09_transparent_backdrop   no opaque full-bleed backdrop: the file depends on
                              the host surface. Always reported; the ratio laws
                              (SC07) only fire when host surfaces are declared.

DELIBERATE LIMITS (stated so nobody reads silence as a pass)
-----------------------------------------------------------
  * Glyph extents are not modelled: the surface is resolved at the text ANCHOR
    point, not over the rendered glyph box. A label whose anchor sits inside a
    cell but whose glyphs overhang it is graded against the cell.
  * Only ``<text>`` inks are graded. ``<tspan>`` is counted in the census and
    not graded; strokes, shape fills and gradient stops are palette inputs
    (SC01-SC05) but not contrast subjects.
  * ``fill``/``stroke`` inheritance walks the ancestor chain; CSS specificity is
    NOT computed — rules are applied in source order, last match wins, and
    unsupported selectors are counted in ``css_selectors_unsupported`` rather
    than silently matched.
  * Path bounding boxes come from absolute ``M``/``L``/``H``/``V``/``Z`` runs
    only. A path using curves or relative commands is skipped as a surface
    (its own bbox is unknown), never approximated.
  * Group opacity, clip paths and masks are not modelled.

CONTRAST MATH
-------------
Relative luminance per WCAG 2.x: linearise each sRGB channel with the 0.04045
breakpoint, then ``0.2126 R + 0.7152 G + 0.0722 B``; ratio
``(L_light + 0.05) / (L_dark + 0.05)``, compared UNROUNDED against the floor so
a 4.4999 does not pass as 4.5.
<https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>

ISOLATION (why SC02 is an error, not a style note)
--------------------------------------------------
An SVG loaded through ``<img>`` is an isolated document: it cannot see the host
page's CSS, so ``currentColor`` resolves to the SVG's own initial ``color``
(``canvastext``, i.e. black on most setups) and ``var(--token)`` resolves to
nothing. See <https://developer.mozilla.org/en-US/docs/Web/SVG/Guides/Image_tag>
and SVG 2 §5.1 "referencing modes" / the ``<img>`` secure-animated-image
processing model in the HTML standard.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from dataclasses import dataclass, field
from fractions import Fraction
from html.parser import HTMLParser
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/mm2-svg-tok/v1"

#: Presentation attributes and CSS properties that carry a paint value.
PAINT_PROPS = (
    "fill",
    "stroke",
    "stop-color",
    "color",
    "flood-color",
    "lighting-color",
    "solid-color",
)

#: Shapes whose extent this audit can model.
SHAPE_TAGS = ("rect", "path", "circle", "ellipse", "polygon")

#: SVG's initial ``fill``: ``canvastext``, i.e. black on standard setups. A
#: shape or text with no fill declared anywhere in the cascade really does
#: paint black, so the colour is known, not "unpaintable".
_INITIAL_FILL = "#000000"

_NUM = r"-?\d*\.?\d+(?:[eE][-+]?\d+)?"
_NUM_RE = re.compile(_NUM)

#: Absolute path commands whose extent is modelled: moveto, lineto, the two
#: axis-locked line forms, closepath, and the four Bézier forms. Elliptical arcs
#: (extent depends on the sweep / large-arc flags) and every relative command
#: (needs the subpath start) leave the box unknown — see :func:`_path_bbox`.
MODELLED_PATH_COMMANDS = frozenset("MLHVZzCQST")

#: Coordinate arguments per command, ignoring the current point.
_PATH_ARG_COUNT = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Q": 4, "S": 4, "T": 2, "Z": 0}

#: Splits path data into command letters and everything between them.
_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[^MmLlHhVvCcSsQqTtAaZz]+")
_TRANSFORM_RE = re.compile(r"([a-zA-Z]+)\s*\(([^()]*)\)")
_CLIP_REF_RE = re.compile(r"^url\(\s*#([^\s)]+)\s*\)$")
_HEXISH_RE = re.compile(r"^#[0-9a-fA-F]+$")
_VALID_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_STYLE_DECL_RE = re.compile(r"(?:^|;)\s*([a-zA-Z-]+)\s*:\s*([^;]+)")
_CSS_RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_SELECTOR_RE = re.compile(r"^(\*|[a-zA-Z][\w-]*)?((?:\.[\w-]+)*)$")

#: WCAG 2.x linearisation breakpoint and coefficients.
_SRGB_BREAKPOINT = 0.04045
_LUMA = (0.2126, 0.7152, 0.0722)

DEFAULT_AA = 4.5
DEFAULT_NEAR_DELTA = 2
DEFAULT_MAX_PALETTE = 0  # 0 disables the census-only palette budget note

#: Roots this tool refuses to read (L2/L3 air-gap).
BANNED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")


class SvgTokError(ValueError):
    """Raised for caller-input problems (bad bounds, unreadable path, bad hex)."""


# --------------------------------------------------------------------------
# colour primitives
# --------------------------------------------------------------------------


def parse_hex(value: str) -> Tuple[str, Optional[Fraction]]:
    """Return ``(canonical #rrggbb lowercase, alpha or None)`` for a hex token.

    ``#rgb`` / ``#rgba`` expand by digit doubling. Alpha is a ``Fraction`` in
    [0, 1] or ``None`` for the opaque 3/6-digit forms. Anything else raises
    :class:`SvgTokError` — including ``#12`` (too short), ``#12345`` (5 digits),
    ``#gggggg`` (non-hex digit) and a trailing unit.
    """
    if not isinstance(value, str):
        raise SvgTokError("colour token must be a string, got %r" % (value,))
    token = value.strip()
    if not _VALID_HEX_RE.match(token):
        raise SvgTokError("colour %s is not #rgb, #rgba, #rrggbb or #rrggbbaa" % token)
    digits = token[1:]
    if len(digits) in (3, 4):
        digits = "".join(ch * 2 for ch in digits)
    rgb = digits[:6].lower()
    alpha: Optional[Fraction] = None
    if len(digits) == 8:
        alpha = Fraction(int(digits[6:8], 16), 255)
    return "#" + rgb, alpha


def is_hexish(value: str) -> bool:
    """True when the value LOOKS like a hex colour (``#`` + hex digits only)."""
    return bool(_HEXISH_RE.match(value.strip()))


def relative_luminance(hex_colour: str) -> float:
    """WCAG 2.x relative luminance of a canonical ``#rrggbb`` colour."""
    canonical, _ = parse_hex(hex_colour)
    digits = canonical[1:]
    total = 0.0
    for index, coefficient in enumerate(_LUMA):
        channel = int(digits[index * 2 : index * 2 + 2], 16) / 255.0
        linear = channel / 12.92 if channel <= _SRGB_BREAKPOINT else ((channel + 0.055) / 1.055) ** 2.4
        total += coefficient * linear
    return total


def contrast_ratio(first: str, second: str) -> float:
    """Unrounded WCAG contrast ratio between two hex colours."""
    lum_a = relative_luminance(first)
    lum_b = relative_luminance(second)
    lighter, darker = (lum_a, lum_b) if lum_a >= lum_b else (lum_b, lum_a)
    return (lighter + 0.05) / (darker + 0.05)


def channel_delta(first: str, second: str) -> int:
    """Largest per-channel absolute difference between two canonical colours."""
    a, _ = parse_hex(first)
    b, _ = parse_hex(second)
    return max(
        abs(int(a[i : i + 2], 16) - int(b[i : i + 2], 16)) for i in (1, 3, 5)
    )


# --------------------------------------------------------------------------
# document scan
# --------------------------------------------------------------------------


@dataclass
class Element:
    index: int
    tag: str
    line: int
    attrs: Dict[str, str]
    parent: Optional[int]
    style: Dict[str, str] = field(default_factory=dict)
    css: Dict[str, str] = field(default_factory=dict)
    #: Attribute names declared more than once; the first declaration wins.
    duplicates: List[str] = field(default_factory=list)

    def declaration(self, prop: str) -> Optional[str]:
        """Own declaration for ``prop``: inline style > CSS rule > attribute."""
        if prop in self.style:
            return self.style[prop]
        if prop in self.css:
            return self.css[prop]
        value = self.attrs.get(prop)
        return value.strip() if value is not None else None


@dataclass
class PaintUse:
    element_index: int
    element: str
    prop: str
    origin: str  # "attribute" | "style" | "css"
    raw: str
    line: int


@dataclass
class Surface:
    element_index: int
    kind: str  # "fill" | "raster" | "unpaintable"
    colour: Optional[str]
    box: Tuple[float, float, float, float]
    reason: str = ""


@dataclass
class TextInk:
    element_index: int
    line: int
    ink: Optional[str]
    raw_ink: Optional[str]
    point: Optional[Tuple[float, float]]
    surface: Optional[Surface]
    reason: str = ""


class _SvgScanner(HTMLParser):
    """Document-order scanner: elements, inline styles, flat CSS rules."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: List[Element] = []
        self.css_text: List[str] = []
        self._stack: List[int] = []
        self._in_style = False

    def _record(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        seen: Dict[str, str] = {}
        duplicates: List[str] = []
        for key, value in attrs:
            if value is None:
                continue
            if key in seen:
                duplicates.append(key)  # first declaration wins, as in the DOM
                continue
            seen[key] = value
        element = Element(
            index=len(self.elements),
            tag=tag,
            line=self.getpos()[0],
            attrs=seen,
            parent=self._stack[-1] if self._stack else None,
            duplicates=duplicates,
        )
        raw_style = seen.get("style", "")
        for match in _STYLE_DECL_RE.finditer(raw_style):
            element.style[match.group(1).lower()] = match.group(2).strip()
        self.elements.append(element)

    def handle_starttag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        self._record(tag, attrs)
        if tag == "style":
            self._in_style = True
        self._stack.append(len(self.elements) - 1)

    def handle_startendtag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        self._record(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self._in_style = False
        if self._stack:
            self._stack.pop()

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.css_text.append(data)


def _css_rules(css_text: str) -> Tuple[List[Tuple[str, Dict[str, str]]], int]:
    """Parse flat ``selector { decls }`` rules; unsupported selectors counted."""
    text = _CSS_COMMENT_RE.sub(" ", css_text)
    rules: List[Tuple[str, Dict[str, str]]] = []
    unsupported = 0
    for selector_group, body in _CSS_RULE_RE.findall(text):
        declarations = {
            match.group(1).lower(): match.group(2).strip()
            for match in _STYLE_DECL_RE.finditer(body)
        }
        for selector in selector_group.split(","):
            selector = " ".join(selector.split())
            if not selector:
                continue
            match = _SELECTOR_RE.match(selector)
            if not match:
                unsupported += 1
                continue
            tag = match.group(1) or "*"
            classes = tuple(c for c in match.group(2).split(".") if c)
            rules.append(("%s|%s" % (tag, ".".join(classes)), declarations))
    return rules, unsupported


def _selector_matches(key: str, element: Element) -> bool:
    tag, _, classes = key.partition("|")
    if tag not in ("*", element.tag):
        return False
    if not classes:
        return True
    present = set(element.attrs.get("class", "").split())
    return all(name in present for name in classes.split("."))


def _apply_css(elements: List[Element], rules: Sequence[Tuple[str, Dict[str, str]]]) -> None:
    for key, declarations in rules:  # source order, last match wins
        for element in elements:
            if _selector_matches(key, element):
                element.css.update(declarations)


def _numbers(text: str) -> List[float]:
    return [float(token) for token in _NUM_RE.findall(text)]


def _text_anchor(element: Element) -> Optional[Tuple[float, float]]:
    """Declared text position in the element's own user space.

    Per SVG, ``x`` and ``y`` each default to ``0`` when absent, so a matplotlib
    ``<text transform="translate(101 409)">`` with no coordinate attributes is
    anchored at that group origin, not unplaceable. ``text-anchor="middle"`` /
    ``"end"`` shift the run sideways but the declared point still lies on the
    baseline of the glyph run, so it samples the surface the ink lands on. A
    list-valued ``x`` (one entry per positioned glyph) is read at its first
    entry; ``dx``/``dy`` micro-shifts are ignored.
    """
    xs = _numbers(element.attrs.get("x", "0"))
    ys = _numbers(element.attrs.get("y", "0"))
    if not xs or not ys:
        return None  # non-numeric x/y: length or percentage, not modelled
    return (xs[0], ys[0])


#: An affine matrix ``(a, b, c, d, e, f)``: ``x' = a*x + c*y + e``,
#: ``y' = b*x + d*y + f`` — the SVG matrix component order.
Matrix = Tuple[float, float, float, float, float, float]

_IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _matrix_multiply(outer: Matrix, inner: Matrix) -> Matrix:
    """``outer`` applied after ``inner`` (inner acts on the point first)."""
    a1, b1, c1, d1, e1, f1 = outer
    a2, b2, c2, d2, e2, f2 = inner
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def _transform_numbers(text: str) -> Optional[List[float]]:
    """Parse a transform argument list; None if anything is not a number.

    ``_numbers`` skips garbage between matches, which would turn
    ``translate(nan,0)`` into ``translate(0)`` — a silent geometry lie. Every
    character here must belong to a number or to whitespace/separator.
    """
    values: List[float] = []
    pos = 0
    for num in _NUM_RE.finditer(text):
        if text[pos : num.start()].strip(" \t\r\n,+"):
            return None
        values.append(float(num.group()))
        pos = num.end()
    if text[pos:].strip(" \t\r\n,+"):
        return None
    return values


def _parse_transform(text: str) -> Optional[Matrix]:
    """Matrix for one ``transform`` attribute, or None for anything unmodelled.

    Modelled: ``translate``, ``scale``, ``rotate`` (with optional centre),
    ``skewX``, ``skewY``, ``matrix``. A list is composed left to right, which
    matches SVG 1.1: in ``translate(10 20) scale(2)`` the point is scaled
    first, then moved — so the resulting matrix carries e=10, f=20.
    Non-finite arguments and singular matrices (``scale(0)``, a zeroed
    ``matrix``) return None: the geometry they produce cannot be trusted, and
    a silent identity fallback would lie about where paint lands.
    """
    result: Matrix = _IDENTITY
    consumed = 0
    for match in _TRANSFORM_RE.finditer(text):
        if text[consumed : match.start()].strip(" \t\r\n,"):
            return None  # unmodelled syntax between functions
        consumed = match.end()
        name = match.group(1)
        values = _transform_numbers(match.group(2))
        if values is None:
            return None
        try:
            if name == "translate" and len(values) in (1, 2):
                step: Matrix = (1.0, 0.0, 0.0, 1.0, values[0], values[1] if len(values) > 1 else 0.0)
            elif name == "scale" and len(values) in (1, 2):
                step = (values[0], 0.0, 0.0, values[1] if len(values) > 1 else values[0], 0.0, 0.0)
            elif name == "rotate" and len(values) in (1, 3):
                angle = math.radians(values[0])
                cos, sin = math.cos(angle), math.sin(angle)
                step = (cos, sin, -sin, cos, 0.0, 0.0)
                if len(values) == 3:
                    cx, cy = values[1], values[2]
                    step = _matrix_multiply((1.0, 0.0, 0.0, 1.0, cx, cy), step)
                    step = _matrix_multiply(step, (1.0, 0.0, 0.0, 1.0, -cx, -cy))
            elif name == "skewX" and len(values) == 1:
                step = (1.0, 0.0, math.tan(math.radians(values[0])), 1.0, 0.0, 0.0)
            elif name == "skewY" and len(values) == 1:
                step = (1.0, math.tan(math.radians(values[0])), 0.0, 1.0, 0.0, 0.0)
            elif name == "matrix" and len(values) == 6:
                step = (values[0], values[1], values[2], values[3], values[4], values[5])
            else:
                return None
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
        if not all(math.isfinite(value) for value in step):
            return None
        if step[0] * step[3] - step[1] * step[2] == 0.0:
            return None  # singular: collapses space, extent cannot be trusted
        result = _matrix_multiply(result, step)
    if text[consumed:].strip(" \t\r\n,"):
        return None
    if not all(math.isfinite(value) for value in result):
        return None
    return result


def _ctm(element: Element, elements: Sequence[Element]) -> Optional[Matrix]:
    """Current transformation matrix of ``element``, ancestors included.

    None when any transform in the chain is not modelled — callers must then
    treat the geometry as unknown rather than guess.
    """
    chain: List[Element] = []
    index: Optional[int] = element.index
    while index is not None:
        chain.append(elements[index])
        index = elements[index].parent
    result: Matrix = _IDENTITY
    for current in reversed(chain):
        transform = current.attrs.get("transform")
        if not transform:
            continue
        step = _parse_transform(transform)
        if step is None:
            return None
        result = _matrix_multiply(result, step)
    return result


def _apply_matrix(matrix: Matrix, point: Tuple[float, float]) -> Tuple[float, float]:
    a, b, c, d, e, f = matrix
    return a * point[0] + c * point[1] + e, b * point[0] + d * point[1] + f


def _transform_box(matrix: Matrix, box: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
    """Axis-aligned bounds of ``box`` after ``matrix`` (corners then bounds)."""
    corners = [
        _apply_matrix(matrix, (box[0], box[1])),
        _apply_matrix(matrix, (box[2], box[1])),
        _apply_matrix(matrix, (box[0], box[3])),
        _apply_matrix(matrix, (box[2], box[3])),
    ]
    xs = [corner[0] for corner in corners]
    ys = [corner[1] for corner in corners]
    return min(xs), min(ys), max(xs), max(ys)


def _intersect(
    first: Tuple[float, float, float, float], second: Tuple[float, float, float, float]
) -> Optional[Tuple[float, float, float, float]]:
    box = (
        max(first[0], second[0]),
        max(first[1], second[1]),
        min(first[2], second[2]),
        min(first[3], second[3]),
    )
    return box if box[0] < box[2] and box[1] < box[3] else None


def _local_bbox(element: Element) -> Optional[Tuple[float, float, float, float]]:
    """Untransformed bounding box of a shape, in its own user space."""
    if element.tag in SHAPE_TAGS:
        return _shape_bbox(element)
    if element.tag == "image":
        return _shape_bbox_rect_like(element)
    return None


def _clip_region(
    element: Element,
    elements: Sequence[Element],
    by_id: Dict[str, Element],
) -> Tuple[str, Optional[Tuple[float, float, float, float]]]:
    """Painted region of ``element`` in root user space.

    ``("ok", box)`` — the element paints inside ``box``; ``("empty", None)`` —
    clipping removed it entirely; ``("unknown", None)`` — the box, a transform
    in the chain, or a ``clip-path`` reference could not be modelled, so the
    caller must not guess where the paint lands. A ``clipPath`` is modelled
    only when it has exactly one shape child with default ``clipPathUnits``;
    a multi-child or ``objectBoundingBox`` clip is unknown.
    """
    box = _local_bbox(element)
    if box is None:
        return "unknown", None
    matrix = _ctm(element, elements)
    if matrix is None:
        return "unknown", None
    visible = _transform_box(matrix, box)
    index: Optional[int] = element.index
    while index is not None:
        current = elements[index]
        declared = current.declaration("clip-path")
        if declared and declared.strip().lower() not in ("none", ""):
            match = _CLIP_REF_RE.match(declared.strip())
            target = by_id.get(match.group(1)) if match else None
            if target is None or target.tag != "clippath":
                return "unknown", None
            if target.attrs.get("clippathunits", "userSpaceOnUse").strip() != "userSpaceOnUse":
                return "unknown", None
            children = [child for child in elements if child.parent == target.index]
            if len(children) != 1:
                return "unknown", None  # a union clip is not a single region
            child = children[0]
            child_box = _local_bbox(child)
            child_matrix = _ctm(child, elements)
            if child_box is None or child_matrix is None:
                return "unknown", None
            clipped = _intersect(visible, _transform_box(child_matrix, child_box))
            if clipped is None:
                return "empty", None
            visible = clipped
        index = current.parent
    return "ok", visible


def _curve_extrema(p0: float, p1: float, p2: float, p3: Optional[float]) -> List[float]:
    """Parameter values where a Bézier coordinate reaches a local extremum.

    With ``p3`` absent the segment is quadratic. The extrema of a polynomial
    Bézier coordinate never lie outside the root set of its derivative, so
    solving ``B'(t) = 0`` exactly (rather than taking the control-point hull,
    which over-estimates) gives a tight box.
    """
    roots: List[float] = []
    if p3 is None:
        # quadratic: B'(t) = 2[(P1-P0) + (P0-2P1+P2)t]
        denom = p0 - 2.0 * p1 + p2
        if denom != 0.0:
            roots.append((p0 - p1) / denom)
        return [t for t in roots if 0.0 < t < 1.0]
    # cubic: B'(t) = 3[(P1-P0) + 2(P0-2P1+P2)t + (P3-3P2+3P1-P0)t^2]
    a = p3 - 3.0 * p2 + 3.0 * p1 - p0
    b = 2.0 * (p0 - 2.0 * p1 + p2)
    c = p1 - p0
    if a == 0.0:
        if b != 0.0:
            roots.append(-c / b)
    else:
        disc = b * b - 4.0 * a * c
        if disc >= 0.0:
            root = math.sqrt(disc)
            roots.append((-b + root) / (2.0 * a))
            roots.append((-b - root) / (2.0 * a))
    return [t for t in roots if 0.0 < t < 1.0]


def _bezier_point(x0, y0, x1, y1, x2, y2, x3, y3, t):
    """Point on the cubic at parameter ``t``."""
    mt = 1.0 - t
    return (
        mt * mt * mt * x0 + 3.0 * mt * mt * t * x1 + 3.0 * mt * t * t * x2 + t * t * t * x3,
        mt * mt * mt * y0 + 3.0 * mt * mt * t * y1 + 3.0 * mt * t * t * y2 + t * t * t * y3,
    )


def _bezier(x0, y0, x1, y1, x2, y2, x3, y3):
    """Endpoints plus every extremum of a cubic segment, as ``(x, y)`` pairs.

    Extrema are taken on both axes: an x-derivative root changes the extent only
    through its y value, so each root must be evaluated as a full point.
    """
    points = [(x0, y0), (x3, y3)]
    seen: List[float] = []
    for t in _curve_extrema(x0, x1, x2, x3) + _curve_extrema(y0, y1, y2, y3):
        if any(abs(t - prior) < 1e-12 for prior in seen):
            continue
        seen.append(t)
        points.append(_bezier_point(x0, y0, x1, y1, x2, y2, x3, y3, t))
    return points


def _quadratic(x0, y0, x1, y1, x2, y2):
    """Endpoint-and-extrema points of a quadratic segment as ``(x, y)`` pairs."""
    cx1 = x0 + 2.0 / 3.0 * (x1 - x0)
    cy1 = y0 + 2.0 / 3.0 * (y1 - y0)
    cx2 = x2 + 2.0 / 3.0 * (x1 - x2)
    cy2 = y2 + 2.0 / 3.0 * (y1 - y2)
    return _bezier(x0, y0, cx1, cy1, cx2, cy2, x2, y2)


def _path_bbox(data: str) -> Optional[Tuple[float, float, float, float]]:
    """Tight axis-aligned box of a path using absolute M/L/H/V/Z/C/Q/S/T only.

    ``None`` whenever the extent is genuinely unknown — an elliptical arc (its
    box depends on the sweep and large-arc flags), a relative command (it needs
    the subpath start), a malformed argument run, or a command with no numbers.
    Callers must treat that as "cannot model", never as an empty box.
    """
    if not data:
        return None
    groups: List[Tuple[str, List[float]]] = []
    command = ""
    for token in re.findall(_PATH_TOKEN_RE, data):
        if len(token) == 1 and token.isalpha():
            if token not in MODELLED_PATH_COMMANDS:
                return None
            command = token
            groups.append((command, []))
            continue
        if not command:
            return None  # numbers before any command letter
        groups[-1][1].extend(_numbers(token))

    points: List[Tuple[float, float]] = []
    cursor_x = cursor_y = start_x = start_y = 0.0
    last_control: Optional[Tuple[float, float]] = None
    last_curve = ""
    for command, values in groups:
        upper = command.upper()
        if upper == "Z":
            points.append((start_x, start_y))  # the closing line's far end
            cursor_x, cursor_y = start_x, start_y
            last_control, last_curve = None, ""
            continue
        step = _PATH_ARG_COUNT[upper]
        if not values or len(values) % step:
            return None  # truncated segment list: extent unknown
        for index in range(0, len(values), step):
            args = values[index : index + step]
            if upper == "M" and index:
                upper = "L"  # pairs after a moveto are implicit linetos
            if upper == "M":
                cursor_x, cursor_y = args[0], args[1]
                start_x, start_y = cursor_x, cursor_y
                points.append((cursor_x, cursor_y))
                last_control, last_curve = None, ""
            elif upper == "L":
                cursor_x, cursor_y = args[0], args[1]
                points.append((cursor_x, cursor_y))
                last_control, last_curve = None, ""
            elif upper == "H":
                cursor_x = args[0]
                points.append((cursor_x, cursor_y))
                last_control, last_curve = None, ""
            elif upper == "V":
                cursor_y = args[0]
                points.append((cursor_x, cursor_y))
                last_control, last_curve = None, ""
            elif upper == "C":
                points.extend(
                    _bezier(cursor_x, cursor_y, args[0], args[1], args[2], args[3], args[4], args[5])
                )
                last_control, last_curve = (args[2], args[3]), "C"
                cursor_x, cursor_y = args[4], args[5]
            elif upper == "Q":
                points.extend(_quadratic(cursor_x, cursor_y, args[0], args[1], args[2], args[3]))
                last_control, last_curve = (args[0], args[1]), "Q"
                cursor_x, cursor_y = args[2], args[3]
            elif upper == "S":
                mirror = (
                    (2.0 * cursor_x - last_control[0], 2.0 * cursor_y - last_control[1])
                    if last_control is not None and last_curve in ("C", "S")
                    else (cursor_x, cursor_y)
                )
                points.extend(_bezier(cursor_x, cursor_y, mirror[0], mirror[1], args[0], args[1], args[2], args[3]))
                last_control, last_curve = (args[1], args[2]), "S"
                cursor_x, cursor_y = args[2], args[3]
            else:  # T
                mirror = (
                    (2.0 * cursor_x - last_control[0], 2.0 * cursor_y - last_control[1])
                    if last_control is not None and last_curve in ("Q", "T")
                    else (cursor_x, cursor_y)
                )
                points.extend(_quadratic(cursor_x, cursor_y, mirror[0], mirror[1], args[0], args[1]))
                last_control, last_curve = mirror, "T"
                cursor_x, cursor_y = args[0], args[1]
    if not points:
        return None
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return min(xs), min(ys), max(xs), max(ys)


def _shape_bbox(element: Element) -> Optional[Tuple[float, float, float, float]]:
    attrs = element.attrs
    tag = element.tag
    try:
        if tag == "rect":
            x = float(_numbers(attrs.get("x", "0"))[0])
            y = float(_numbers(attrs.get("y", "0"))[0])
            width = float(_numbers(attrs["width"])[0])
            height = float(_numbers(attrs["height"])[0])
            return x, y, x + width, y + height
        if tag == "circle":
            cx = float(_numbers(attrs.get("cx", "0"))[0])
            cy = float(_numbers(attrs.get("cy", "0"))[0])
            r = float(_numbers(attrs["r"])[0])
            return cx - r, cy - r, cx + r, cy + r
        if tag == "ellipse":
            cx = float(_numbers(attrs.get("cx", "0"))[0])
            cy = float(_numbers(attrs.get("cy", "0"))[0])
            rx = float(_numbers(attrs["rx"])[0])
            ry = float(_numbers(attrs["ry"])[0])
            return cx - rx, cy - ry, cx + rx, cy + ry
        if tag == "polygon":
            values = _numbers(attrs.get("points", ""))
            if len(values) < 4 or len(values) % 2:
                return None
            xs = values[0::2]
            ys = values[1::2]
            return min(xs), min(ys), max(xs), max(ys)
        if tag == "path":
            return _path_bbox(attrs.get("d", ""))
    except (KeyError, IndexError, ValueError):
        return None
    return None


def _shape_bbox_rect_like(element: Element) -> Optional[Tuple[float, float, float, float]]:
    """Box of an ``<image>``/``<rect>``-style element from x/y/width/height."""
    try:
        x = float(_numbers(element.attrs.get("x", "0"))[0])
        y = float(_numbers(element.attrs.get("y", "0"))[0])
        width = float(_numbers(element.attrs["width"])[0])
        height = float(_numbers(element.attrs["height"])[0])
    except (KeyError, IndexError, ValueError):
        return None
    return x, y, x + width, y + height


def _is_opaque(element: Element) -> bool:
    """True when neither fill-opacity nor opacity makes the paint translucent."""
    for prop in ("fill-opacity", "opacity"):
        declared = element.declaration(prop)
        if declared is None:
            continue
        try:
            if float(declared) < 1.0:
                return False
        except ValueError:
            return False
    return True


def _viewport(elements: Sequence[Element]) -> Optional[Tuple[float, float, float, float]]:
    root = elements[0] if elements else None
    if root is None or root.tag != "svg":
        return None
    # HTMLParser lowercases attribute names; real files write ``viewBox``.
    view_box = root.attrs.get("viewbox") or root.attrs.get("viewBox")
    if view_box:
        values = _numbers(view_box)
        if len(values) == 4 and values[2] > 0 and values[3] > 0:
            return values[0], values[1], values[0] + values[2], values[1] + values[3]
        return None
    try:
        width = float(_numbers(root.attrs["width"])[0])
        height = float(_numbers(root.attrs["height"])[0])
    except (KeyError, IndexError, ValueError):
        return None
    if width <= 0 or height <= 0:
        return None
    return 0.0, 0.0, width, height


def _contains(box: Tuple[float, float, float, float], point: Tuple[float, float], tol: float = 0.5) -> bool:
    return box[0] - tol <= point[0] <= box[2] + tol and box[1] - tol <= point[1] <= box[3] + tol


def _covers(box: Tuple[float, float, float, float], view: Tuple[float, float, float, float], tol: float = 0.5) -> bool:
    return (
        box[0] <= view[0] + tol
        and box[1] <= view[1] + tol
        and box[2] >= view[2] - tol
        and box[3] >= view[3] - tol
    )


# --------------------------------------------------------------------------
# findings
# --------------------------------------------------------------------------


@dataclass
class Finding:
    code: str
    severity: str
    element_index: int
    line: int
    message: str
    detail: Dict[str, object] = field(default_factory=dict)

    def sort_key(self) -> Tuple[int, int, str]:
        order = 0 if self.severity == "error" else 1
        return (self.element_index, order, self.code)


@dataclass
class Report:
    schema: str
    source: str
    aa: float
    near_delta: int
    host_surfaces: List[str]
    census: Dict[str, int]
    findings: List[Finding]
    backdrop: Optional[str]

    @property
    def errors(self) -> int:
        return sum(1 for finding in self.findings if finding.severity == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for finding in self.findings if finding.severity == "warning")

    @property
    def ok(self) -> bool:
        return self.errors == 0

    def counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for finding in self.findings:
            counts[finding.code] = counts.get(finding.code, 0) + 1
        return dict(sorted(counts.items()))

    def to_json(self) -> str:
        payload = {
            "schema": self.schema,
            "source": self.source,
            "aa": self.aa,
            "near_delta": self.near_delta,
            "host_surfaces": list(self.host_surfaces),
            "backdrop": self.backdrop,
            "census": dict(sorted(self.census.items())),
            "findings": [
                {
                    "code": finding.code,
                    "severity": finding.severity,
                    "element_index": finding.element_index,
                    "line": finding.line,
                    "message": finding.message,
                    "detail": finding.detail,
                }
                for finding in self.findings
            ],
            "counts": self.counts(),
            "errors": self.errors,
            "warnings": self.warnings,
            "ok": self.ok,
        }
        return json.dumps(payload, sort_keys=True, indent=2)


# --------------------------------------------------------------------------
# the audit
# --------------------------------------------------------------------------


def _validate_bounds(aa: float, near_delta: int) -> None:
    if isinstance(aa, bool) or not isinstance(aa, (int, float)):
        raise SvgTokError("aa must be a number")
    if aa <= 0:
        raise SvgTokError("aa must be positive, got %r" % (aa,))
    if isinstance(near_delta, bool) or not isinstance(near_delta, int):
        raise SvgTokError("near_delta must be an int")
    if near_delta < 0 or near_delta > 255:
        raise SvgTokError("near_delta must be within 0..255, got %r" % (near_delta,))


def _resolve_paint(element: Element, prop: str, elements: Sequence[Element]) -> Tuple[Optional[str], str]:
    """Own declaration, else the inherited one (fill/stroke/color inherit)."""
    declared = element.declaration(prop)
    if declared is not None:
        origin = "style" if prop in element.style else ("css" if prop in element.css else "attribute")
        return declared, origin
    if prop not in ("fill", "stroke", "color"):
        return None, "none"
    index = element.parent
    while index is not None:
        ancestor = elements[index]
        declared = ancestor.declaration(prop)
        if declared is not None:
            origin = "style" if prop in ancestor.style else ("css" if prop in ancestor.css else "attribute")
            return declared, "inherited-" + origin
        index = ancestor.parent
    return None, "initial"


def audit_markup(
    markup: str,
    *,
    source: str = "<markup>",
    aa: float = DEFAULT_AA,
    near_delta: int = DEFAULT_NEAR_DELTA,
    host_surfaces: Sequence[str] = (),
) -> Report:
    """Audit one SVG document. Pure: no I/O, no clock, deterministic output."""
    _validate_bounds(aa, near_delta)
    surfaces: List[str] = []
    for raw in host_surfaces:
        canonical, alpha = parse_hex(raw)
        if alpha is not None and alpha != 1:
            raise SvgTokError("host surface %s must be opaque" % raw)
        if canonical not in surfaces:
            surfaces.append(canonical)

    scanner = _SvgScanner()
    scanner.feed(markup)
    scanner.close()
    elements = scanner.elements
    rules, unsupported_selectors = _css_rules("".join(scanner.css_text))
    _apply_css(elements, rules)

    findings: List[Finding] = []
    census: Dict[str, int] = {
        "elements": len(elements),
        "text_elements": 0,
        "tspan_elements": 0,
        "paint_values": 0,
        "hex_paint_values": 0,
        "non_hex_paint_values": 0,
        "distinct_colours": 0,
        "css_rules": len(rules),
        "css_selectors_unsupported": unsupported_selectors,
        "duplicate_attributes": 0,
        "surfaces_resolved": 0,
        "surfaces_ungradeable": 0,
        "surfaces_unmodelled": 0,
        "surface_order_unknown": 0,
        "texts_graded": 0,
        "texts_ungradeable": 0,
    }

    # ---- palette pass: every paint declaration in the document ----------
    paint_uses: List[PaintUse] = []
    for element in elements:
        if element.duplicates:
            census["duplicate_attributes"] += len(element.duplicates)
        for prop in PAINT_PROPS:
            declared = element.declaration(prop)
            if declared is None:
                continue
            origin = "style" if prop in element.style else ("css" if prop in element.css else "attribute")
            paint_uses.append(PaintUse(element.index, element.tag, prop, origin, declared, element.line))

    notations: Dict[str, set] = {}
    canonical_uses: Dict[str, List[PaintUse]] = {}
    for use in paint_uses:
        census["paint_values"] += 1
        value = use.raw.strip()
        if not value:
            continue
        if value.startswith("#"):
            if not is_hexish(value) or not _VALID_HEX_RE.match(value):
                census["non_hex_paint_values"] += 1
                findings.append(
                    Finding(
                        "SC01_malformed_hex",
                        "error",
                        use.element_index,
                        use.line,
                        "%s %s=%r is not a valid hex colour, so the declaration is "
                        "invalid and the element falls back to the inherited or "
                        "initial paint" % (use.element, use.prop, value),
                        {"prop": use.prop, "value": value, "origin": use.origin},
                    )
                )
                continue
            canonical, alpha = parse_hex(value)
            census["hex_paint_values"] += 1
            notations.setdefault(canonical, set()).add(value)
            canonical_uses.setdefault(canonical, []).append(use)
            if alpha is not None:
                findings.append(
                    Finding(
                        "SC03_alpha_hex",
                        "warning",
                        use.element_index,
                        use.line,
                        "%s %s=%r carries alpha in the token; non-browser SVG "
                        "rasterisers reject 4/8-digit hex and paint it opaque"
                        % (use.element, use.prop, value),
                        {"prop": use.prop, "value": value, "alpha": str(alpha)},
                    )
                )
            continue
        census["non_hex_paint_values"] += 1
        lowered = value.lower()
        if lowered == "currentcolor" or lowered.startswith("var("):
            findings.append(
                Finding(
                    "SC02_theme_inherit_token",
                    "error",
                    use.element_index,
                    use.line,
                    "%s %s=%r resolves against this SVG's own initial values, not "
                    "the host theme: an <img>-embedded SVG cannot see host CSS"
                    % (use.element, use.prop, value),
                    {"prop": use.prop, "value": value, "origin": use.origin},
                )
            )

    census["distinct_colours"] = len(canonical_uses)

    for canonical in sorted(notations):
        forms = sorted(notations[canonical])
        if len(forms) > 1:
            first = canonical_uses[canonical][0]
            findings.append(
                Finding(
                    "SC04_notation_duplicate",
                    "warning",
                    first.element_index,
                    first.line,
                    "colour %s is written %d ways in one file (%s): the palette is "
                    "not tokenised" % (canonical, len(forms), ", ".join(forms)),
                    {"canonical": canonical, "forms": forms},
                )
            )

    # ---- geometry pass: surfaces in document order ---------------------
    by_id = {element.attrs["id"]: element for element in elements if "id" in element.attrs}
    shape_surfaces: List[Surface] = []
    raster_surfaces: List[Surface] = []
    for element in elements:
        if element.tag not in SHAPE_TAGS and element.tag != "image":
            continue
        status, box = _clip_region(element, elements, by_id)
        if status == "empty":
            continue  # clipped away: it paints nothing anywhere
        if status == "unknown" or box is None:
            census["surfaces_unmodelled"] += 1
            shape_surfaces.append(
                Surface(element.index, "unmodelled", None, (0.0, 0.0, 0.0, 0.0), "geometry not modelled")
            )
            continue
        if element.tag == "image":
            raster_surfaces.append(Surface(element.index, "raster", None, box))
            continue
        declared, _ = _resolve_paint(element, "fill", elements)
        if declared is None:
            # Nothing declares a fill anywhere in the cascade: initial value.
            value = _INITIAL_FILL
        else:
            value = declared.strip()
        if value.lower() in ("none", "transparent"):
            continue
        if not _VALID_HEX_RE.match(value):
            # url(#gradient), rgb(), a named colour: opaque but ungradeable.
            shape_surfaces.append(Surface(element.index, "unpaintable", None, box, value))
            continue
        canonical, alpha = parse_hex(value)
        if (alpha is not None and alpha != 1) or not _is_opaque(element):
            shape_surfaces.append(Surface(element.index, "unpaintable", None, box, "translucent"))
            continue
        shape_surfaces.append(Surface(element.index, "fill", canonical, box))

    view = _viewport(elements)
    backdrop: Optional[str] = None
    if view is not None:
        for surface in shape_surfaces:
            if surface.kind == "fill" and _covers(surface.box, view):
                backdrop = surface.colour
                break
    if backdrop is None:
        findings.append(
            Finding(
                "SC09_transparent_backdrop",
                "warning",
                0,
                elements[0].line if elements else 0,
                "no opaque full-bleed backdrop: the host surface shows through, so "
                "this file is only theme-compatible if its inks clear the floor on "
                "every host surface",
                {"view": list(view) if view else None},
            )
        )

    # ---- text pass ----------------------------------------------------
    ink_by_surface: Dict[str, set] = {}
    for element in elements:
        if element.tag == "tspan":
            census["tspan_elements"] += 1
            continue
        if element.tag != "text":
            continue
        census["text_elements"] += 1
        declared, _ = _resolve_paint(element, "fill", elements)
        raw_ink = declared.strip() if declared else _INITIAL_FILL
        ink: Optional[str] = None
        if _VALID_HEX_RE.match(raw_ink):
            canonical, alpha = parse_hex(raw_ink)
            if alpha is None or alpha == 1:
                ink = canonical
        anchor = _text_anchor(element)
        matrix = _ctm(element, elements)
        if anchor is None or matrix is None:
            census["texts_ungradeable"] += 1
            census["surfaces_ungradeable"] += 1
            findings.append(
                Finding(
                    "SC08_surface_ungradeable",
                    "warning",
                    element.index,
                    element.line,
                    "text anchor could not be placed (x=%s, y=%s, transform=%s), so "
                    "its surface is unknown"
                    % (
                        element.attrs.get("x", "unset"),
                        element.attrs.get("y", "unset"),
                        element.attrs.get("transform", "unset"),
                    ),
                    {"ink": raw_ink},
                )
            )
            continue
        point = _apply_matrix(matrix, anchor)
        status, surface = _surface_at(point, shape_surfaces, raster_surfaces, element.index)
        if status == "unknown":
            census["texts_ungradeable"] += 1
            census["surfaces_ungradeable"] += 1
            census["surface_order_unknown"] += 1
            findings.append(
                Finding(
                    "SC08_surface_ungradeable",
                    "warning",
                    element.index,
                    element.line,
                    "geometry this audit cannot model is painted above this text, so "
                    "its surface is unknown",
                    {"ink": raw_ink},
                )
            )
            continue
        if surface is None:
            if ink is None:
                census["texts_ungradeable"] += 1
                census["surfaces_ungradeable"] += 1
                findings.append(
                    Finding(
                        "SC08_surface_ungradeable",
                        "warning",
                        element.index,
                        element.line,
                        "text ink %r is not an opaque hex colour and no surface was "
                        "painted under it" % (raw_ink,),
                        {"ink": raw_ink},
                    )
                )
                continue
            for host in surfaces:
                ratio = contrast_ratio(ink, host)
                if ratio < aa:
                    findings.append(
                        Finding(
                            "SC07_ink_below_aa_on_host",
                            "error",
                            element.index,
                            element.line,
                            "text ink %s scores %.2f:1 on host surface %s (floor %.2f); "
                            "the file paints no backdrop of its own"
                            % (ink, ratio, host, aa),
                            {"ink": ink, "host": host, "ratio": round(ratio, 4)},
                        )
                    )
            census["texts_graded"] += 1
            continue
        if surface.kind != "fill" or surface.colour is None or ink is None:
            census["texts_ungradeable"] += 1
            census["surfaces_ungradeable"] += 1
            findings.append(
                Finding(
                    "SC08_surface_ungradeable",
                    "warning",
                    element.index,
                    element.line,
                    "text ink %r sits on a %s surface (%s); not graded"
                    % (raw_ink, surface.kind, surface.reason or surface.colour or "unknown"),
                    {"ink": raw_ink, "surface": surface.kind, "reason": surface.reason},
                )
            )
            continue
        census["surfaces_resolved"] += 1
        census["texts_graded"] += 1
        ink_by_surface.setdefault(surface.colour, set()).add(ink)
        ratio = contrast_ratio(ink, surface.colour)
        if ratio < aa:
            findings.append(
                Finding(
                    "SC06_ink_below_aa",
                    "error",
                    element.index,
                    element.line,
                    "text ink %s scores %.2f:1 on its own surface %s (floor %.2f)"
                    % (ink, ratio, surface.colour, aa),
                    {"ink": ink, "surface": surface.colour, "ratio": round(ratio, 4)},
                )
            )

    # ---- near-duplicate pass ------------------------------------------
    if near_delta:
        fills = [surface for surface in shape_surfaces if surface.kind == "fill" and surface.colour]
        for i in range(len(fills)):
            for j in range(i + 1, len(fills)):
                first, second = fills[i], fills[j]
                if first.colour == second.colour:
                    continue
                if not _boxes_overlap(first.box, second.box):
                    continue
                if channel_delta(first.colour, second.colour) <= near_delta:  # type: ignore[arg-type]
                    findings.append(
                        Finding(
                            "SC05_near_duplicate",
                            "warning",
                            second.element_index,
                            elements[second.element_index].line,
                            "opaque fills %s and %s overlap and differ by at most %d "
                            "per channel: the two are not separable by palette"
                            % (first.colour, second.colour, near_delta),
                            {"first": first.colour, "second": second.colour},
                        )
                    )
        for surface_colour in sorted(ink_by_surface):
            inks = sorted(ink_by_surface[surface_colour])
            for i in range(len(inks)):
                for j in range(i + 1, len(inks)):
                    if channel_delta(inks[i], inks[j]) <= near_delta:
                        findings.append(
                            Finding(
                                "SC05_near_duplicate",
                                "warning",
                                0,
                                elements[0].line if elements else 0,
                                "text inks %s and %s are painted on the same surface %s "
                                "and differ by at most %d per channel"
                                % (inks[i], inks[j], surface_colour, near_delta),
                                {"first": inks[i], "second": inks[j], "surface": surface_colour},
                            )
                        )

    findings.sort(key=Finding.sort_key)
    return Report(
        schema=SCHEMA,
        source=source,
        aa=float(aa),
        near_delta=near_delta,
        host_surfaces=surfaces,
        census=census,
        findings=findings,
        backdrop=backdrop,
    )


def _boxes_overlap(
    first: Tuple[float, float, float, float], second: Tuple[float, float, float, float]
) -> bool:
    return first[0] < second[2] and second[0] < first[2] and first[1] < second[3] and second[1] < first[3]


def _surface_at(
    point: Tuple[float, float],
    shape_surfaces: Sequence[Surface],
    raster_surfaces: Sequence[Surface],
    before_index: int,
) -> Tuple[str, Optional[Surface]]:
    """Topmost surface containing ``point`` painted before ``before_index``.

    ``("ok", surface)`` / ``("none", None)`` when nothing is painted under the
    point, or ``("unknown", None)`` when an element whose geometry could not be
    modelled is painted earlier: its real extent is undetermined, so claiming a
    surface underneath it would be a guess.
    """
    best: Optional[Surface] = None
    for surface in list(shape_surfaces) + list(raster_surfaces):
        if surface.element_index >= before_index:
            continue
        if surface.kind == "unmodelled":
            return "unknown", None
        if _contains(surface.box, point):
            if best is None or surface.element_index > best.element_index:
                best = surface
    return ("ok" if best is not None else "none"), best


# --------------------------------------------------------------------------
# file / directory entry points
# --------------------------------------------------------------------------


def _guard_path(path: str) -> None:
    resolved = os.path.abspath(path)
    for banned in BANNED_ROOTS:
        if resolved == banned or resolved.startswith(banned + os.sep):
            raise SvgTokError("refusing to read %s: protected root" % path)


def audit_path(path: str, **kwargs) -> Report:
    """Audit one ``.svg`` file. Unreadable files raise :class:`SvgTokError`."""
    _guard_path(path)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            markup = handle.read()
    except OSError as exc:
        raise SvgTokError("cannot read %s: %s" % (path, exc)) from exc
    return audit_markup(markup, source=path, **kwargs)


def audit_paths(paths: Iterable[str], **kwargs) -> List[Report]:
    """Audit many files, sorted by path so the result is order-independent."""
    return [audit_path(path, **kwargs) for path in sorted(paths)]


def format_report(report: Report, *, quiet: bool = False) -> str:
    lines: List[str] = []
    if not quiet:
        lines.append(
            "%s  backdrop=%s  aa=%.2f  near_delta=%d"
            % (report.source, report.backdrop or "none", report.aa, report.near_delta)
        )
        lines.append("  census: " + ", ".join("%s=%d" % kv for kv in sorted(report.census.items())))
    for finding in report.findings:
        lines.append(
            "  %s %s L%d %s" % (finding.severity.upper(), finding.code, finding.line, finding.message)
        )
    lines.append(
        "%s: %d error(s) %d warning(s)" % (report.source, report.errors, report.warnings)
    )
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mm2_svg_tok_q38.py",
        description="Audit standalone SVG files for theme-compatible hex palettes.",
    )
    parser.add_argument("paths", nargs="*", help="SVG files to audit")
    parser.add_argument("--surface", action="append", default=[], metavar="HEX",
                        help="host surface the file may land on (repeatable)")
    parser.add_argument("--aa", type=float, default=DEFAULT_AA, help="contrast floor (default 4.5)")
    parser.add_argument("--near-delta", type=int, default=DEFAULT_NEAR_DELTA,
                        help="per-channel near-duplicate window (default 2)")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--json-out", metavar="PATH", help="also write the JSON payload here")
    parser.add_argument("--quiet", action="store_true", help="findings and totals only")
    parser.add_argument("--strict", action="store_true", help="warnings also fail the run")
    args = parser.parse_args(argv)

    if not args.paths:
        parser.error("at least one SVG path is required")

    try:
        reports = audit_paths(
            args.paths, aa=args.aa, near_delta=args.near_delta, host_surfaces=args.surface
        )
    except SvgTokError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    if args.json:
        payload = "[" + ",\n".join(report.to_json() for report in reports) + "]"
        print(payload)
    else:
        for report in reports:
            print(format_report(report, quiet=args.quiet))

    if args.json_out:
        try:
            with open(args.json_out, "w", encoding="utf-8") as handle:
                handle.write("[" + ",\n".join(report.to_json() for report in reports) + "]\n")
        except OSError as exc:
            print("error: cannot write %s: %s" % (args.json_out, exc), file=sys.stderr)
            return 2

    if any(not report.ok for report in reports):
        return 1
    if args.strict and any(report.warnings for report in reports):
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
