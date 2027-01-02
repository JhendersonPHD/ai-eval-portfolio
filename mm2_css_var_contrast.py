#!/usr/bin/env python3
"""mm2_css_var_contrast.py — Wave 564 (mm2): WCAG AA contrast for CSS custom
properties declared in HTML ``<style>`` blocks, resolved through the scope
cascade.

Pure stdlib, offline, read-only. Input: ``.html`` files (and optionally
``.css`` files) supplied as paths or directories. Output: per scope, the
foreground/background token pairs that the stylesheet actually paints
together, each graded against WCAG 2.2 AA, plus the structural findings that
make a pair unsafe to eyeball.

WHY THIS IS NOT ANOTHER COPY (measured on this tree, 2027-01-01)
----------------------------------------------------------------
Every ratio-computing incumbent on this repo reads CSS from ``.css`` files or
from a JSON token map; none of them reads a token declared inside an HTML
``<style>`` block:

  scripts/check_color_token_contrast.py:575-613 (W108) builds its registry
      from ``self.root.rglob("*.css")`` and uses each ``.html`` only to read
      ``<link rel=stylesheet>`` order. A ``<style>`` block is never parsed.
      It also requires a usage site that paints ``color`` AND ``background``
      in ONE rule block, so a scoped ``--text`` override landing on a rule
      whose backdrop is a hardcoded literal in a DIFFERENT rule is invisible.
  scripts/design_token_contrast_pairs_cli.py:599 (W471) rejects any input
      whose suffix is not ``.css``, and requires an explicit ``--pairs``
      manifest.
  scripts/theme_token_contrast_matrix_cli.py (W323) consumes a JSON map keyed
      by theme — no CSS text at all.
  scripts/check_css_custom_props.py:51 (W176) is the only tool that reads
      ``<style>`` blocks, and it computes no ratio (0 hits for
      ``luminance``/``contrast``): it judges declaration/reference liveness.

Measured consequence: 46 HTML files on this tree carry inline ``<style>``
blocks, and 51 custom properties are declared ONLY there. Those tokens are
unreachable by every contrast auditor in the repo.

Unowned axis: the token cascade of HTML ``<style>`` blocks — scope-resolved
(``:root`` -> ``[data-theme=x]`` -> compound descendant scopes, ordered by
specificity then source order), ``var()`` aliasing resolved, translucent
foregrounds composited over the effective backdrop rather than refused, and
the effective backdrop allowed to be a hardcoded literal from an ancestor rule.

THE MATH (WCAG 2.2, REC 2024-12-12, https://www.w3.org/TR/WCAG22/)
-------------------------------------------------------------------
  Relative luminance: each sRGB channel is linearised with the NORMATIVE
  breakpoint 0.04045 (``c/12.92`` below, ``((c+0.055)/1.055)**2.4`` above),
  then ``L = 0.2126 R + 0.7152 G + 0.0722 B``. Ratio is
  ``(L_hi + 0.05) / (L_lo + 0.05)``. The 0.03928 boundary printed in the WCAG
  2.x prose is the known erratum
  (https://www.w3.org/WAI/GL/wiki/Relative_luminance); it only diverges for
  channels in ``(0.03928, 0.04045]``, which no 8-bit channel reaches.
  Thresholds compare against the UNROUNDED ratio (SC 1.4.3: computed values
  should not be rounded); only the reported value is rounded.
  Thresholds: normal text 4.5 (SC 1.4.3), large text 3.0 (SC 1.4.3), non-text
  UI 3.0 (SC 1.4.11).

THE MODEL (documented approximation, never a silent one)
-------------------------------------------------------
  * A layer is one rule block: its selector list, the theme it belongs to, its
    declarations, its line, and the maximum specificity of its selectors.
  * A rule's THEME is ``base`` unless its selector carries
    ``[data-theme=x]`` / ``[data-theme="x"]`` or it sits inside
    ``@media (prefers-color-scheme: x)``, in which case it is ``x``.
  * The effective map of a scope is every layer whose theme is ``base`` or the
    scope's own theme and whose specificity is <= the scope's, applied in
    ``(specificity, source order)`` order — the real cascade direction for
    custom properties at differing specificity. Layers of a DIFFERENT theme
    never leak in.
  * Token ROLE is derived from usage, not from the token's name: a token
    referenced by a ``color`` declaration is a foreground token, one
    referenced by ``background`` / ``background-color`` is a background
    token, one referenced by ``border-*-color`` / ``outline-color`` is a UI
    token. A name that merely looks like a background (``--obsidian``) is not
    treated as one unless something paints it as a background.
  * A pair is measured only when BOTH sides resolve. The background side is
    the effective backdrop at the scope: a background token if one is painted
    there, otherwise the nearest hardcoded literal ``background`` /
    ``background-color`` from an applicable lower-specificity layer.
  * Alpha is composited, not refused. A translucent foreground is composited
    over the opaque backdrop with source-over in gamma-encoded sRGB, which is
    what a browser does for a non-``color-mix`` paint. A translucent
    BACKGROUND is composited over the next opaque backdrop in the chain; if
    the chain has none, white is assumed and an advisory says so.

AXES THIS MODULE DOES NOT CLAIM (verified owned, 2027-01-01)
------------------------------------------------------------
A repo-wide audit of the ~30 existing contrast/token tools found the
following axes already implemented. This module re-implements the ones it
needs as prerequisites and claims NO novelty for them:

  var() aliasing, cycle guard, fallbacks
      scripts/design_token_contrast_pairs_cli.py:46,414-419 (depth 12);
      scripts/check_color_token_contrast.py:23-28,160-206;
      tools/check_css_contrast_pairs.py:61 (depth 16).
  Name-convention fg/bg pairing
      mm2_contrast_pair_chk.py:55-69 (primary/muted/paired-fg only);
      scripts/theme_token_contrast_matrix_cli.py:70-85 (JSON, Cartesian).
  One-sided theme override
      scripts/design_token_contrast_pairs_cli.py:37-45;
      scripts/check_color_token_contrast.py:26-28,57-58 (A3 cross_theme_drift);
      mm2_contrast_pair_chk.py:44-54 (A2 inherited_only).
  Alpha source-over compositing
      scripts/check_css_contrast.py:100-149;
      scripts/design_token_contrast_pairs_cli.py:52-54;
      scripts/wcag_palette_contrast_cli.py:48-50.
  Large-text threshold from the painting rule
      scripts/check_color_token_contrast.py:40-41.
  Remediation (always a NEW hex, never the nearest existing token)
      scripts/dark_contrast_remediation_cli.py:422-454 (OKLab);
      palette_contrast_qa.py:401-435 (bisection).

KNOWN LIMITATIONS (stated, never silently approximated)
-------------------------------------------------------
  * The ``border`` / ``outline`` SHORTHAND is not decomposed: only
    ``border-*-color`` / ``outline-color`` / ``accent-color`` / ``caret-color``
    longhands are read as UI paints. ``border: 1px solid var(--line)`` is
    therefore not measured. Decomposing a shorthand requires modelling which
    component is a colour, and a wrong guess is a false positive.
  * ``light-dark()``, ``currentColor``, ``color-mix()``, ``calc()`` and
    relative colour syntax are reported as C6, never guessed. The whole
    existing fleet also refuses ``light-dark()``; no tool resolves it.
  * ``@media print`` scopes are audited separately from screen scopes: a
    print sheet's backdrop never pairs with a screen scope's foreground.
  * A pair is only measured when the scope's chain resolves a backdrop. A
    scope that paints no background at all is skipped, not assumed white.
  * A ``background`` layer STACK is understood (``radial-gradient(…) ,
    var(--panel)`` rests on ``--panel``, per CSS Backgrounds), but a gradient
    painted ON TOP of the flat base is not blended into the measured backdrop:
    the pair is reported against the flat base and flagged C6 when the base is
    missing.

LAWS
----
  Errors (rc=2):
    C1 pair_below_aa_normal   foreground/background pair under 4.5:1 where
                              the painting rule is not large-scale text.
    C2 pair_below_aa_large    pair under 3.0:1 where the painting rule IS
                              large-scale text (>= 24px, or >= 18.66px at
                              font-weight >= 700; 1pt = 1.333px).
    C3 pair_below_aa_ui       non-text UI pair under 3.0:1 (SC 1.4.11).
  Advisories (rc-independent):
    C4 partial_scope_override a scope redefines SOME members of an inherited
                              token family and inherits the rest, so the pair
                              it paints is a cross-scope mixture nobody
                              declared.
    C5 unresolved_var         a ``var(--x)`` reference with no declaration in
                              the scope chain and no usable fallback.
    C6 unparseable_color      a token value that cannot be resolved to sRGB
                              (``color-mix``, ``light-dark``, ``currentColor``,
                              gradients, ``oklch``/``lab``/``hwb``, ``env()``).
    C7 backdrop_assumed       a translucent background was composited over an
                              assumed white backdrop because the chain had no
                              opaque layer.
    C8 self_fill              a foreground or border is painted from the very
                              token the scope's own background paints (a dot
                              sharing ``--ok`` with its pill's ``background:
                              var(--ok)``). The colour it must be measured
                              against lies outside the scope, so no ratio is
                              asserted — an error here would measure the wrong
                              reference.

Exit codes: 0 clean / 2 errors / 1 bad input.
Schema: ``l3-portfolio/mm2-css-var-contrast/v1``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

SCHEMA = "l3-portfolio/mm2-css-var-contrast/v1"
VERSION = "1.0.0"

# --- WCAG 2.2 constants (see module docstring for the primary sources) -------
LINEAR_BREAKPOINT = 0.04045
COEF_R = 0.2126
COEF_G = 0.7152
COEF_B = 0.0722
LUM_OFFSET = 0.05
AA_NORMAL = 4.5
AA_LARGE = 3.0
AA_UI = 3.0
LARGE_PX = 24.0
LARGE_BOLD_PX = 18.66
BOLD_WEIGHT = 700.0
PT_TO_PX = 1.333

SEVERITY_ERROR = "error"
SEVERITY_ADVISORY = "advisory"

BG_PROPS = ("background", "background-color")
FG_PROPS = ("color",)
UI_PROP_RE = re.compile(r"^(?:border(?:-(?:top|right|bottom|left|block|inline)(?:-(?:start|end))?)?-color|outline-color|column-rule-color|text-decoration-color|caret-color|accent-color)$")

COLOR_FN_RE = re.compile(r"^(rgba?|hsla?)\((.*)\)$", re.I | re.S)
VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,([\s\S]*))?\)$")
UNPARSEABLE_FN = (
    "color-mix", "light-dark", "color-contrast", "color(", "oklch(", "oklab(",
    "lab(", "lch(", "hwb(", "env(", "var(", "calc(", "conic-gradient",
    "radial-gradient", "linear-gradient", "repeating-",
)
NAMED_COLORS: Dict[str, Tuple[int, int, int]] = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
    "green": (0, 128, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0),
    "cyan": (0, 255, 255), "magenta": (255, 0, 255), "gray": (128, 128, 128),
    "grey": (128, 128, 128), "silver": (192, 192, 192), "maroon": (128, 0, 0),
    "olive": (128, 128, 0), "lime": (0, 255, 0), "aqua": (0, 255, 255),
    "teal": (0, 128, 128), "navy": (0, 0, 128), "fuchsia": (255, 0, 255),
    "purple": (128, 0, 128), "orange": (255, 165, 0), "pink": (255, 192, 203),
    "gold": (255, 215, 0), "indigo": (75, 0, 130), "violet": (238, 130, 238),
    "crimson": (220, 20, 60), "salmon": (250, 128, 114),
    "darkslategray": (47, 79, 79), "darkslategrey": (47, 79, 79),
    "lightgray": (211, 211, 211), "lightgrey": (211, 211, 211),
    "dimgray": (105, 105, 105), "dimgrey": (105, 105, 105),
    "whitesmoke": (245, 245, 245), "ivory": (255, 255, 240),
}
KEYWORD_UNRESOLVABLE = {"currentcolor", "inherit", "initial", "unset", "revert",
                        "revert-layer", "auto", "none"}

_STYLE_BLOCK_RE = re.compile(r"<style\b([^>]*)>([\s\S]*?)</style\s*>", re.I)
_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
_THEME_ATTR_RE = re.compile(r"""data-theme\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s\]]+))""", re.I)
_PREFERS_RE = re.compile(r"prefers-color-scheme\s*:\s*([A-Za-z-]+)", re.I)
_PROP_RE = re.compile(r"^\s*(--[A-Za-z0-9_-]+|[A-Za-z-]+)\s*:\s*([\s\S]*)$")
_FONT_SIZE_RE = re.compile(r"(-?\d*\.?\d+)\s*(px|pt|rem|em)?", re.I)
_HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}")


# --------------------------------------------------------------------------
# colour model
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class RGBA:
    """sRGB with alpha. ``alpha`` is 0.0-1.0; channels are 0-255 ints."""

    r: int
    g: int
    b: int
    a: float = 1.0

    @property
    def opaque(self) -> bool:
        return self.a >= 0.999


def _channel(v: float) -> float:
    """Linearise one 8-bit sRGB channel (WCAG 2.2 relative luminance)."""
    c = v / 255.0
    if c <= LINEAR_BREAKPOINT:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(color: RGBA) -> float:
    """WCAG 2.2 relative luminance of an opaque colour."""
    return (COEF_R * _channel(color.r) + COEF_G * _channel(color.g)
            + COEF_B * _channel(color.b))


def contrast_ratio(fg: RGBA, bg: RGBA) -> float:
    """Unrounded WCAG contrast ratio. Both sides must already be composited."""
    lf = relative_luminance(fg)
    lb = relative_luminance(bg)
    hi, lo = (lf, lb) if lf >= lb else (lb, lf)
    return (hi + LUM_OFFSET) / (lo + LUM_OFFSET)


def composite_over(top: RGBA, bottom: RGBA) -> RGBA:
    """Source-over composite in gamma-encoded sRGB (browser default paint).

    A translucent backdrop is itself flattened first, so a chain of translucent
    layers composites back-to-front without inventing an opaque base here.
    """
    if top.a >= 0.999:
        return RGBA(top.r, top.g, top.b, 1.0)
    if top.a <= 0.0:
        return RGBA(bottom.r, bottom.g, bottom.b, bottom.a)
    a = top.a + bottom.a * (1.0 - top.a)
    if a <= 0.0:
        return RGBA(0, 0, 0, 0.0)

    def mix(t: int, b: int) -> int:
        v = (t * top.a + b * bottom.a * (1.0 - top.a)) / a
        return max(0, min(255, int(round(v))))

    return RGBA(mix(top.r, bottom.r), mix(top.g, bottom.g),
                mix(top.b, bottom.b), a)


def _num(token: str, scale: float = 1.0) -> Optional[float]:
    token = token.strip()
    if not token:
        return None
    if token.endswith("%"):
        try:
            return float(token[:-1]) / 100.0 * scale
        except ValueError:
            return None
    try:
        return float(token)
    except ValueError:
        return None


def _top_level_split(value: str, seps: str = ",") -> List[str]:
    """Split on characters that sit outside every bracket.

    ``radial-gradient(1, 2), var(--bg)`` has one top-level comma, so it
    splits into two background LAYERS; the commas inside ``radial-gradient``
    belong to the function, not the layer list. ``rgba(0, 0, 0, .5)`` and
    ``color-mix(in srgb, var(--x) 10%, transparent)`` therefore stay whole.
    """
    out: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in value:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch in seps and depth == 0:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return [p.strip() for p in out if p.strip()]


def _split_args(inner: str) -> List[str]:
    """Split a colour-function argument list on commas or whitespace/slash."""
    if "," in inner:
        parts = [p.strip() for p in inner.split(",")]
    else:
        slash = inner.split("/")
        head = slash[0].split()
        parts = [p.strip() for p in head]
        if len(slash) > 1:
            parts.append(slash[1].strip())
    return [p for p in parts if p != ""]


def _hsl_to_rgb(h: float, s: float, l: float) -> Tuple[int, int, int]:
    h = (h % 360.0) / 360.0
    s = max(0.0, min(1.0, s))
    l = max(0.0, min(1.0, l))

    def hue(p: float, q: float, t: float) -> float:
        if t < 0.0:
            t += 1.0
        if t > 1.0:
            t -= 1.0
        if t < 1.0 / 6.0:
            return p + (q - p) * 6.0 * t
        if t < 0.5:
            return q
        if t < 2.0 / 3.0:
            return p + (q - p) * (2.0 / 3.0 - t) * 6.0
        return p

    if s == 0.0:
        v = int(round(l * 255))
        return (v, v, v)
    q = l * (1.0 + s) if l < 0.5 else l + s - l * s
    p = 2.0 * l - q
    return (
        int(round(hue(p, q, h + 1.0 / 3.0) * 255)),
        int(round(hue(p, q, h) * 255)),
        int(round(hue(p, q, h - 1.0 / 3.0) * 255)),
    )


def parse_color(value: str) -> Optional[RGBA]:
    """Parse one CSS colour value to sRGB+alpha, or ``None`` if unresolvable.

    Accepted: ``#rgb``, ``#rgba``, ``#rrggbb``, ``#rrggbbaa``, ``rgb()`` and
    ``rgba()`` in both comma and space/slash syntax, ``hsl()`` / ``hsla()``,
    the named colours in :data:`NAMED_COLORS`, and ``transparent``.

    Deliberately NOT accepted (returns ``None``, surfaced as C6 rather than
    guessed): ``color-mix()``, ``light-dark()``, ``color()``, ``oklch()``,
    ``oklab()``, ``lab()``, ``lch()``, ``hwb()``, ``currentColor``, gradients,
    ``env()``, and any value still carrying a ``var()`` reference.
    """
    raw = value.strip()
    if not raw:
        return None
    low = raw.lower()
    if low == "transparent":
        return RGBA(0, 0, 0, 0.0)
    if low in KEYWORD_UNRESOLVABLE:
        return None
    if low in NAMED_COLORS:
        r, g, b = NAMED_COLORS[low]
        return RGBA(r, g, b, 1.0)

    if raw.startswith("#"):
        hexpart = raw[1:]
        if not re.fullmatch(r"[0-9a-fA-F]+", hexpart):
            return None
        if len(hexpart) in (3, 4):
            hexpart = "".join(ch * 2 for ch in hexpart)
        if len(hexpart) not in (6, 8):
            return None
        r = int(hexpart[0:2], 16)
        g = int(hexpart[2:4], 16)
        b = int(hexpart[4:6], 16)
        a = int(hexpart[6:8], 16) / 255.0 if len(hexpart) == 8 else 1.0
        return RGBA(r, g, b, a)

    m = COLOR_FN_RE.match(raw)
    if not m:
        return None
    fn = m.group(1).lower()
    args = _split_args(m.group(2))
    if fn.startswith("rgb"):
        if len(args) not in (3, 4):
            return None
        chans: List[int] = []
        for tok in args[:3]:
            n = _num(tok, 255.0)
            if n is None:
                return None
            chans.append(max(0, min(255, int(round(n)))))
        alpha = 1.0
        if len(args) == 4:
            alpha = _num(args[3], 1.0)
            if alpha is None:
                return None
            alpha = max(0.0, min(1.0, alpha))
        return RGBA(chans[0], chans[1], chans[2], alpha)

    # hsl / hsla
    if len(args) not in (3, 4):
        return None
    h = _num(args[0].rstrip("deg").rstrip("grad").rstrip("rad").rstrip("turn"))
    if h is None:
        return None
    s = _num(args[1], 1.0)
    l = _num(args[2], 1.0)
    if s is None or l is None:
        return None
    alpha = 1.0
    if len(args) == 4:
        alpha = _num(args[3], 1.0)
        if alpha is None:
            return None
        alpha = max(0.0, min(1.0, alpha))
    r, g, b = _hsl_to_rgb(h, s, l)
    return RGBA(r, g, b, alpha)


# --------------------------------------------------------------------------
# CSS parsing
# --------------------------------------------------------------------------
@dataclass
class Rule:
    """One declaration block: a layer of the custom-property cascade."""

    selectors: Tuple[str, ...]
    theme: str
    decls: Dict[str, str]
    line: int
    order: int
    specificity: Tuple[int, int, int]
    origin: str
    media: str = ""

    @property
    def key(self) -> str:
        sel = ", ".join(self.selectors)
        return f"{self.origin}:{self.line}:{sel}"

    def scope_label(self) -> str:
        sel = ", ".join(self.selectors)
        if self.media:
            return f"@media {self.media} {{ {sel} }}"
        return sel


def strip_comments(text: str) -> str:
    """Blank out ``/* … */`` while preserving every newline's position.

    Replacing a comment with a single space shifted every later rule's line
    number up by the comment's newline count, so a finding pointed at the
    wrong line. Each comment is replaced by the same number of newlines it
    contained, keeping the byte-offset-to-line mapping exact.
    """
    def blank(m: re.Match) -> str:
        # Same length, newlines kept, everything else a space: line numbers
        # stay exact and two tokens either side of a comment stay separated.
        return "".join("\n" if c == "\n" else " " for c in m.group(0))
    return _COMMENT_RE.sub(blank, text)


def _split_selectors(head: str) -> Tuple[str, ...]:
    out: List[str] = []
    depth = 0
    buf: List[str] = []
    for ch in head:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return tuple(s for s in out if s)


def specificity(selector: str) -> Tuple[int, int, int]:
    """CSS specificity as ``(ids, classes+attrs+pseudo-classes, elements)``.

    Documented simplification: functional pseudo-classes such as ``:not()``
    and ``:is()`` contribute their own count only, not their argument's, and
    ``*`` contributes nothing. That is conservative for cascade ORDER only —
    it never changes a measured ratio.
    """
    sel = selector.strip()
    ids = len(re.findall(r"#[A-Za-z0-9_-]+", sel))
    classes = len(re.findall(r"\.[A-Za-z0-9_-]+", sel))
    classes += len(re.findall(r"\[[^\]]*\]", sel))
    classes += len(re.findall(r"(?<!:):[A-Za-z-]+", sel))
    elements = len(re.findall(r"(?:^|[\s>+~])([A-Za-z][A-Za-z0-9]*)", sel))
    elements += len(re.findall(r"::[A-Za-z-]+", sel))
    return (ids, classes, elements)


def _theme_of(selector: str, media: str) -> str:
    m = _THEME_ATTR_RE.search(selector)
    if m:
        val = m.group(1) or m.group(2) or m.group(3) or ""
        return val.strip().lower() or "base"
    if media:
        pm = _PREFERS_RE.search(media)
        if pm:
            return pm.group(1).strip().lower()
    return "base"


def _parse_decls(body: str) -> Dict[str, str]:
    decls: Dict[str, str] = {}
    depth = 0
    buf: List[str] = []
    chunks: List[str] = []
    for ch in body:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch == ";" and depth == 0:
            chunks.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    chunks.append("".join(buf))
    for chunk in chunks:
        if ":" not in chunk:
            continue
        m = _PROP_RE.match(chunk)
        if not m:
            continue
        prop = m.group(1).strip()
        val = " ".join(m.group(2).split()).strip()
        if not val:
            continue
        if prop.startswith("--"):
            decls[prop] = val
        else:
            decls[prop.lower()] = val
    return decls


def parse_css(text: str, origin: str = "<text>") -> List[Rule]:
    """Walk a stylesheet into :class:`Rule` layers.

    ``@media`` / ``@supports`` / ``@layer`` / ``@container`` wrappers are
    descended into with their media text preserved; ``@keyframes`` and
    ``@font-face`` are skipped because a custom property declared there never
    reaches a painted element's cascade.
    """
    clean = strip_comments(text)
    rules: List[Rule] = []
    counter = [0]

    def walk(src: str, line0: int, media: str) -> None:
        i = 0
        n = len(src)
        while i < n:
            brace = src.find("{", i)
            if brace < 0:
                break
            head = src[i:brace]
            depth = 1
            j = brace + 1
            while j < n and depth:
                c = src[j]
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                j += 1
            body = src[brace + 1:max(brace + 1, j - 1)]
            # The selector may sit after leading whitespace on its line;
            # counting from the start of that whitespace is off by one.
            line = line0 + src.count("\n", 0, i + len(head) - len(head.lstrip()))
            head_s = " ".join(head.split())
            if head_s.startswith("@"):
                at = head_s.split(None, 1)[0].lower()
                if at in ("@keyframes", "@-webkit-keyframes", "@font-face",
                          "@property", "@counter-style"):
                    i = j
                    continue
                if at in ("@media", "@supports", "@layer", "@container",
                          "@scope"):
                    inner_media = head_s[len(at):].strip().strip("()").strip()
                    walk(body, line0 + src.count("\n", 0, brace + 1),
                         inner_media or media)
                    i = j
                    continue
                i = j
                continue
            sels = _split_selectors(head_s)
            if not sels:
                i = j
                continue
            decls = _parse_decls(body)
            if not decls:
                i = j
                continue
            spec = max(specificity(s) for s in sels)
            theme = _theme_of(head_s, media)
            counter[0] += 1
            rules.append(Rule(sels, theme, decls, line, counter[0], spec,
                              origin, media))
            i = j

    walk(clean, 1, "")
    return rules


def extract_style_blocks(html: str) -> List[Tuple[str, int]]:
    """Return ``(css_text, first_line)`` for every ``<style>`` block in *html*.

    This is the unowned input: no ratio-computing incumbent in this repo
    parses it. Line numbers are relative to the HTML file so a finding can be
    opened at the right place.
    """
    out: List[Tuple[str, int]] = []
    for m in _STYLE_BLOCK_RE.finditer(html):
        if "type" in (m.group(1) or "").lower() and \
                "text/css" not in (m.group(1) or "").lower():
            continue
        start_line = html.count("\n", 0, m.start(2)) + 1
        out.append((m.group(2), start_line))
    return out


# --------------------------------------------------------------------------
# role classification and resolution
# --------------------------------------------------------------------------
def _var_refs(value: str) -> List[Tuple[str, Optional[str]]]:
    """Every ``var(--x[, fallback])`` in *value*, with its fallback text."""
    out: List[Tuple[str, Optional[str]]] = []
    for m in re.finditer(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,([\s\S]*?))?\)\s*",
                         value):
        fb = m.group(2)
        out.append((m.group(1), " ".join(fb.split()).strip() if fb else None))
    return out


def classify_token_roles(rules: Sequence[Rule]) -> Dict[str, Set[str]]:
    """Derive each token's role from how the stylesheet USES it.

    ``color`` -> ``fg``; ``background`` / ``background-color`` -> ``bg``;
    ``border-*-color`` / ``outline-color`` / ``accent-color`` -> ``ui``.
    A token may hold several roles.
    """
    roles: Dict[str, Set[str]] = {}
    for rule in rules:
        for prop, val in rule.decls.items():
            if prop.startswith("--"):
                continue
            if prop in FG_PROPS:
                role = "fg"
            elif prop in BG_PROPS:
                role = "bg"
            elif UI_PROP_RE.match(prop):
                role = "ui"
            else:
                continue
            for name, _fb in _var_refs(val):
                roles.setdefault(name, set()).add(role)
    return roles


def _is_rootish(selector: str) -> bool:
    """True for a selector that can only match the document root or ``body``.

    ``:root``, ``html``, ``body``, ``*``, and any of those carrying only a
    theme attribute / pseudo-class (``html[data-theme="dark"]``) qualify. A
    compound containing a class or id never does — that is an element
    somewhere in the tree, not an ancestor of everything.
    """
    parts = [p for p in re.split(r"[\s>+~]+", selector.strip()) if p]
    if not parts:
        return False
    for part in parts:
        rest = _THEME_ATTR_RE.sub("", part)
        rest = re.sub(r"\[[^\]]*\]", "", rest)
        rest = re.sub(r"::[A-Za-z-]+", "", rest)
        rest = re.sub(r"(?<!:):[A-Za-z-]+", "", rest)
        if re.search(r"[.#]", rest):
            return False
        rest = rest.strip()
        if rest and not re.fullmatch(r"html|body|\*", rest, re.I):
            return False
    return True


def _root_rank(selector: str) -> Optional[int]:
    """How close to the document root a rootish selector sits.

    ``0`` for ``:root`` / ``html``, ``1`` for ``body``, ``2`` for a bare
    ``*`` or an attribute/pseudo-class compound with no element name.
    ``None`` when the selector is not rootish at all. The rank orders the
    chain by distance from the root, because ``:root``'s specificity
    (0,1,0) is HIGHER than ``body``'s (0,0,1) while being further away.
    """
    if not _is_rootish(selector):
        return None
    low = selector.lower()
    if ":root" in low or re.search(r"\bhtml\b", low):
        return 0
    if re.search(r"\bbody\b", low):
        return 1
    return 2


def _selector_depth(selector: str) -> int:
    return len([p for p in re.split(r"[\s>+~]+", selector.strip()) if p])


_COMPOUND_SPLIT_RE = re.compile(r"[\s>+~]+")
_QUALIFIER_RE = re.compile(
    r"\[[^\]]*\]|::[A-Za-z-]+|:[A-Za-z-]+(?:\([^)]*\))?|[.#][A-Za-z0-9_-]+"
    r"|[A-Za-z][A-Za-z0-9-]*")


def _compounds(selector: str) -> List[str]:
    return [p for p in _COMPOUND_SPLIT_RE.split(selector.strip()) if p]


def _qualifiers(compound: str) -> Set[str]:
    """The qualifier tokens of one compound, as a comparable set.

    ``.fo-dot`` -> {".fo-dot"}; ``.fo-dot.big`` -> {".fo-dot", ".big"};
    ``[data-theme=light]`` -> {"[data-theme=light]"}. A theme attribute is
    kept verbatim, so ``[data-theme=light]`` never satisfies a layer written
    ``[data-theme=dark]``.
    """
    return {m.group(0) for m in _QUALIFIER_RE.finditer(compound)}


def _compound_subset(layer: str, scope: str) -> bool:
    """True when every qualifier *layer* requires is also required by *scope*.

    ``.fo-dot`` is satisfied by ``.fo-dot.big`` and by
    ``.fo-dot[aria-pressed="true"]``: the same element, more specific. It is
    NOT satisfied by ``.fo-dot:focus-visible`` in the layer — a state the
    scope does not require.
    """
    lq = _qualifiers(layer)
    return bool(lq) and lq <= _qualifiers(scope)


def _is_ancestor_selector(layer_sel: str, scope_sel: str) -> bool:
    """True when *layer_sel* can only match an ancestor-or-self of *scope_sel*.

    Documented approximation over compound lists, combinator-insensitive:

    * prefix alignment — the layer's compounds match a leading run of the
      scope's compounds, so the layer's last compound is an ancestor;
    * suffix alignment — the layer's compounds match a trailing run, so the
      layer's last compound is the scope's own element (this is what makes
      ``[data-theme=light] .fo-dot`` inherit the unqualified ``.fo-dot``
      rule, which real CSS requires);
    * rootish — a rootish layer strictly nearer the root than a non-rootish
      scope.

    Each aligned pair must be a qualifier subset, so an unrelated compound, a
    sibling, or a state the scope does not require is still excluded: pairing
    a foreground with a backdrop no shared element ever paints would be a
    false positive, not a finding.
    """
    if scope_sel == layer_sel:
        return True
    lparts = _compounds(layer_sel)
    sparts = _compounds(scope_sel)
    if not lparts or not sparts or len(lparts) > len(sparts):
        lrank = _root_rank(layer_sel)
        if lrank is None:
            return False
        srank = _root_rank(scope_sel)
        return srank is None or srank > lrank
    span = len(sparts) - len(lparts)
    for start in {0, span}:
        if all(_compound_subset(lparts[i], sparts[start + i])
               for i in range(len(lparts))):
            return True
    lrank = _root_rank(layer_sel)
    if lrank is None:
        return False
    srank = _root_rank(scope_sel)
    return srank is None or srank > lrank


def _is_print_media(media: str) -> bool:
    """True for an ``@media`` prelude that requires a print device.

    A print sheet is a separate rendering: measuring a screen pair against a
    ``@media print`` backdrop invents a failure no screen ever paints.
    """
    return bool(re.search(r"\bprint\b", media, re.I)) and \
        not bool(re.search(r"\bscreen\b", media, re.I))


def _applicable(scope: Rule, layer: Rule) -> bool:
    """True when *layer* participates in *scope*'s cascade.

    Ancestry — not specificity — is the gate. A rootish layer such as
    ``:root`` has specificity (0,1,0), higher than ``body``'s (0,0,1), yet it
    is the ancestor that supplies every token ``body`` paints with; filtering
    on specificity silently dropped it and emptied the scope's token map.
    """
    if layer.theme not in ("base", scope.theme):
        return False
    if _is_print_media(layer.media) != _is_print_media(scope.media):
        return False
    for lsel in layer.selectors:
        for ssel in scope.selectors:
            if _is_ancestor_selector(lsel, ssel):
                return True
    return False


def _layer_sort_key(rule: Rule) -> Tuple[int, int, Tuple[int, int, int], int]:
    """Cascade order: nearest-the-root first, then depth, specificity, source.

    A nearer element wins over a further ancestor regardless of specificity,
    which is what inheritance actually does for custom properties. Within one
    depth, specificity then source order decide, as the cascade specifies.
    """
    rank = min((r for r in (_root_rank(s) for s in rule.selectors)
                if r is not None), default=3)
    depth = min(_selector_depth(s) for s in rule.selectors)
    return (rank, depth, rule.specificity, rule.order)


def scope_layers(scope: Rule, rules: Sequence[Rule]) -> List[Rule]:
    """Layers that feed *scope*, in cascade order (root distance first).

    A layer feeds the scope only when it is theme-compatible and an
    ancestor-or-self selector of the scope. Specificity alone is not
    ancestry, and specificity alone is not distance either.
    """
    layers = [r for r in rules if _applicable(scope, r)]
    layers.sort(key=_layer_sort_key)
    return layers


def resolve_token(name: str, chain: Sequence[Rule], seen: Optional[Set[str]] = None
                  ) -> Tuple[Optional[str], Optional[str]]:
    """Resolve a custom property through *chain*.

    Returns ``(value, reason)``. ``value`` is ``None`` when unresolvable and
    ``reason`` names why (used by C5). Cycles are reported, never looped.

    Aliasing is resolved only when the whole value IS a single ``var()``:
    ``--text: var(--fg)`` resolves to ``--fg``'s value. A ``var()`` embedded
    in a larger expression (``color-mix(in srgb, var(--text) 50%, #000)``,
    ``1px solid var(--line)``) is NOT substituted — the surrounding function
    is not modelled, so substituting would silently report the inner token's
    ratio as if it were the painted colour. Such a value stays unresolvable
    and is surfaced as C6.
    """
    seen = set() if seen is None else set(seen)
    if name in seen:
        return None, f"cycle:{name}"
    seen.add(name)
    raw: Optional[str] = None
    for rule in chain:
        if name in rule.decls:
            raw = rule.decls[name]
    if raw is None:
        return None, "undeclared"
    stripped = raw.strip()
    if not stripped.lower().startswith("var("):
        if _var_refs(stripped):
            return None, "embedded-var"
        return stripped, None
    m = VAR_RE.match(stripped)
    if not m:
        return None, "embedded-var"
    inner, fb = m.group(1), m.group(2)
    sub, reason = resolve_token(inner, chain, seen)
    if sub is not None:
        return sub, None
    if fb and not _var_refs(fb):
        return fb.strip(), None
    return None, reason or f"undeclared:{inner}"


def _split_background(value: str) -> Tuple[Optional[str], List[str]]:
    """Split a ``background`` / ``background-color`` value into (base, layers).

    *base* is the flat colour the declaration paints; *layers* are the other
    top-level comma components — images, gradients, ``none`` — in paint order,
    first layer on top.

    Per CSS Backgrounds the colour lives in the FINAL layer only, so the base
    is the LAST component that is a plain colour, the keyword ``transparent``,
    or a bare ``var()`` reference. A ``var()`` NESTED inside a function
    (``color-mix(in srgb, var(--x) 12%, transparent)``) is NOT the flat colour:
    substituting it reports a colour no pixel was painted in, so such a
    declaration yields no base and surfaces as C6.

    Splitting is at TOP-LEVEL commas only: ``radial-gradient(1, 2),
    var(--bg)`` is two layers, not four tokens.
    """
    components = _top_level_split(value, ",")
    base: Optional[str] = None
    for comp in components:
        if parse_color(comp) is not None or VAR_RE.fullmatch(comp):
            base = comp
    layers = [c for c in components if c != base]
    return base, layers


def _backdrop_winner(chain: Sequence[Rule]
                     ) -> List[Tuple[Rule, Optional[str], List[str]]]:
    """Backdrop layers in cascade order, last = what is painted on top.

    Each entry is the declaring rule plus that declaration split into a flat
    base colour and its image layers.
    """
    winners: List[Tuple[Rule, Optional[str], List[str]]] = []
    for rule in chain:
        if "background-color" in rule.decls:
            winners.append((rule, rule.decls["background-color"].strip(), []))
        elif "background" in rule.decls:
            base, layers = _split_background(rule.decls["background"])
            winners.append((rule, base, layers))
    return winners


def effective_backdrop(chain: Sequence[Rule]) -> Tuple[Optional[str], bool]:
    """The painted backdrop at a scope: token reference or literal.

    Returns ``(value_text, is_token)`` — the FLAT base colour the cascade
    paints, ignoring any image layer stacked above it. The LAST layer in
    cascade order that carries a colour (via ``background-color``, or as the
    final component of a ``background`` layer stack) wins, matching the
    cascade: per CSS Backgrounds, the background-color of a multi-layer
    background paints beneath every image layer, so a stack like
    ``radial-gradient(…) 50%/12px 12px no-repeat, var(--panel)`` really does
    rest on ``--panel``.

    A value whose only colour is nested inside an unparseable function —
    ``color-mix(in srgb, var(--s-ok) 12%, transparent)`` — yields no base
    colour. Reporting the inner token there measures text against a colour no
    pixel was ever painted in, so it is left unresolved and surfaces as C6.
    """
    winners = _backdrop_winner(chain)
    if not winners:
        return None, False
    base = winners[-1][1]
    if base is None:
        return None, False
    return base, bool(VAR_RE.fullmatch(base))


def _flatten_backdrop(chain: Sequence[Rule], rules: Sequence[Rule],
                      bg_rule: Optional[Rule], bg_color: RGBA,
                      layer_cache: Optional[Dict[str, List[Rule]]] = None
                      ) -> Tuple[RGBA, bool]:
    """Composite *bg_color* over everything painted beneath it.

    Returns ``(colour, assumed_white)``. Layers are walked back-to-front,
    stopping at the nearest opaque one. Each LOWER cascade layer contributes
    its own flat colour and its image layers, resolved through the ancestors
    THAT layer can see — resolving an under-layer's ``var()`` against
    ``[layer]`` alone left ``background: var(--bg)`` undeclared, dropped the
    layer, and forced the assumed-white base, which fabricates a ratio instead
    of measuring one.

    Image layers stacked INSIDE the winning declaration are not under-paint
    (``background-color`` paints below them), so they are not folded here; a
    gradient wash that covers the base makes the measured pair the base plus
    that wash, which is why such scopes are documented as a limit rather than
    guessed.

    *layer_cache* memoises ``scope_layers`` per rule so the fold stays linear
    over the document rather than quadratic.
    """
    beneath: List[Tuple[str, Sequence[Rule]]] = []
    for rule, base, images in reversed(_backdrop_winner(chain)):
        if rule is bg_rule:
            continue
        own = _layer_chain(rule, rules, layer_cache)
        if base is not None:
            beneath.append((base, own))
        beneath.extend((image, own) for image in reversed(images))
    under: Optional[RGBA] = None
    for piece, own in beneath:
        u_color = _layer_color(piece, own)
        if u_color is None:
            continue
        under = u_color if under is None else composite_over(u_color, under)
        if under.opaque:
            break
    if under is None or not under.opaque:
        return composite_over(bg_color, RGBA(255, 255, 255, 1.0)), True
    return composite_over(bg_color, under), False


def _layer_chain(rule: Rule, rules: Sequence[Rule],
                 cache: Optional[Dict[str, List[Rule]]] = None) -> List[Rule]:
    """The cascade chain *rule* itself sits in, memoised in *cache*."""
    if cache is not None and rule.key in cache:
        return cache[rule.key]
    own = scope_layers(rule, rules) or [rule]
    if cache is not None:
        cache[rule.key] = own
    return own


def _layer_color(piece: str, chain: Sequence[Rule]) -> Optional[RGBA]:
    """Colour a single background layer contributes to what is beneath it.

    A plain colour parses directly; a bare ``var()`` resolves through *chain*.
    An unparseable function (a gradient, a ``color-mix()`` wash) is read as the
    first colour it mentions: opaque if that colour is opaque (an
    ``#18283d`` panel gradient covers what is under it), otherwise a
    translucent wash at no less than half strength — which is what the
    ``color-mix(… 12%, transparent)`` soft-badge pattern paints. ``None`` for
    a layer that carries no colour at all (``url(x.png)``, ``none``).
    """
    text = piece.strip()
    if not text or text.lower() == "none":
        return None
    direct = parse_color(text)
    if direct is not None:
        return direct
    m = VAR_RE.fullmatch(text)
    if m:
        val, _reason = resolve_token(m.group(1), chain)
        return parse_color(val) if val else None
    colour: Optional[RGBA] = None
    refs = _var_refs(text)
    if refs:
        val, _reason = resolve_token(refs[0][0], chain)
        colour = parse_color(val) if val else None
    if colour is None:
        for tok in _HEX_RE.findall(text):
            colour = parse_color(tok)
            if colour is not None:
                break
    if colour is None:
        return None
    if colour.a >= 0.999:
        return colour
    return RGBA(colour.r, colour.g, colour.b, max(colour.a, 0.5))


def _resolve_backdrop(chain: Sequence[Rule]
                      ) -> Tuple[Optional[str], Optional[str], Optional[str],
                                 Optional[Rule]]:
    """Resolve the scope's backdrop to a colour text.

    Returns ``(value, token, reason, winning_layer)``. The token is resolved
    through *chain*, so an under-layer written as ``background: var(--bg)``
    is a real colour, not an unparseable string. A backdrop that carries no
    flat colour at all (an image-only stack, a nested ``color-mix()``) comes
    back with ``reason="no-flat-color"`` so the scope surfaces C6 instead of
    being measured against a colour nobody painted.
    """
    winners = _backdrop_winner(chain)
    if not winners:
        return None, None, "no-backdrop", None
    winner, base, _layers = winners[-1]
    if base is None:
        # An image-only stack (``background: url(x.png)``, a gradient with no
        # flat colour) paints no measurable backdrop. The raw text is handed
        # back so the caller's ``parse_color`` rejects it and the scope
        # surfaces as C6 (unparseable colour), NOT C5 — C5 means an undeclared
        # ``var()`` reference, which this is not.
        raw = (winner.decls.get("background-color")
               or winner.decls.get("background") or "").strip()
        return (raw or None), None, "no-flat-color", winner
    m = VAR_RE.fullmatch(base.strip())
    if not m:
        return base, None, None, winner
    token = m.group(1)
    value, reason = resolve_token(token, chain)
    return value, token, reason, winner


def painted_foregrounds(chain: Sequence[Rule], scope: Rule
                        ) -> List[Tuple[Optional[str], str, str]]:
    """Foregrounds actually painted at a scope, as ``(token, value, role)``.

    ``color`` is an INHERITED property: an ancestor's ``color: var(--x)``
    paints this scope, but a nearer ``color`` declaration overrides it — so
    only the LAST ``color`` in cascade order counts, never the union.

    Border/outline/accent colours are NOT inherited: only layers that target
    the scope's own selector set can paint them.

    ``token`` is ``None`` for a hardcoded literal, which is measured rather
    than dropped: ``color: rgba(230,237,247,.1)`` is a real pair against the
    scope's backdrop. A literal carrying an embedded ``var()`` (a
    ``color-mix()`` over a token) is included too and surfaces as C6 rather
    than being silently skipped.

    A token that merely exists in the scope's effective map is NOT painted
    there and is never measured — the false-positive class the ancestry-aware
    chain exists to prevent.
    """
    out: List[Tuple[Optional[str], str, str]] = []
    last_color: Optional[str] = None
    own = set(scope.selectors)

    for rule in chain:
        for prop, val in rule.decls.items():
            if prop.startswith("--"):
                continue
            if prop in FG_PROPS:
                last_color = val
            elif UI_PROP_RE.match(prop) and (own & set(rule.selectors)):
                out.extend(_foreground_entries(val, "ui"))
    if last_color is not None:
        out.extend(_foreground_entries(last_color, "fg"))
    return out


def _foreground_entries(val: str, role: str) -> List[Tuple[Optional[str], str, str]]:
    """Split one painted declaration value into measurable foreground entries."""
    text = val.strip()
    if not text:
        return []
    if text.lower().startswith("var("):
        return [(name, text, role) for name, _fb in _var_refs(text)]
    if _var_refs(text):
        # An embedded var() inside a larger expression cannot be substituted
        # without modelling the surrounding function; keep it as a literal so
        # parse_color rejects it and C6 reports it.
        return [(None, text, role)]
    return [(None, text, role)]


# --------------------------------------------------------------------------
# findings
# --------------------------------------------------------------------------
@dataclass
class Finding:
    code: str
    severity: str
    origin: str
    line: int
    scope: str
    message: str
    detail: Dict[str, object] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, object]:
        return {
            "code": self.code,
            "severity": self.severity,
            "origin": self.origin,
            "line": self.line,
            "scope": self.scope,
            "message": self.message,
            **self.detail,
        }


@dataclass
class PairResult:
    origin: str
    line: int
    scope: str
    fg_token: Optional[str]
    fg_value: str
    bg_token: Optional[str]
    bg_value: str
    role: str
    large_text: bool
    threshold: float
    ratio: float
    passed: bool

    def as_dict(self) -> Dict[str, object]:
        return {
            "origin": self.origin,
            "line": self.line,
            "scope": self.scope,
            "fg_token": self.fg_token,
            "fg_value": self.fg_value,
            "bg_token": self.bg_token,
            "bg_value": self.bg_value,
            "role": self.role,
            "large_text": self.large_text,
            "threshold": self.threshold,
            "ratio": round(self.ratio, 2),
            "passed": self.passed,
        }


@dataclass
class Report:
    rules: int = 0
    scopes: int = 0
    tokens: int = 0
    pairs: List[PairResult] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    truncated_scopes: List[str] = field(default_factory=list)

    @property
    def errors(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == SEVERITY_ERROR]

    @property
    def advisories(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == SEVERITY_ADVISORY]

    def counts(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for f in self.findings:
            out[f.code] = out.get(f.code, 0) + 1
        return out

    def as_dict(self) -> Dict[str, object]:
        return {
            "schema": SCHEMA,
            "version": VERSION,
            "rules": self.rules,
            "scopes": self.scopes,
            "tokens": self.tokens,
            "pairs_evaluated": len(self.pairs),
            "pairs_failing": sum(1 for p in self.pairs if not p.passed),
            "counts": self.counts(),
            "truncated_scopes": sorted(self.truncated_scopes),
            "pairs": [p.as_dict() for p in self.pairs],
            "findings": [f.as_dict() for f in self.findings],
        }


def _font_px(value: str) -> Optional[float]:
    m = _FONT_SIZE_RE.search(value)
    if not m:
        return None
    try:
        n = float(m.group(1))
    except ValueError:
        return None
    unit = (m.group(2) or "px").lower()
    if unit == "pt":
        return n * PT_TO_PX
    if unit in ("rem", "em"):
        return n * 16.0
    return n


def _is_large_text(rule: Rule, chain: Sequence[Rule]) -> bool:
    """Large-scale text per SC 1.4.3, from the scope's own font declarations."""
    size: Optional[float] = None
    weight: Optional[float] = None
    for layer in chain:
        if "font-size" in layer.decls:
            px = _font_px(layer.decls["font-size"])
            if px is not None:
                size = px
        if "font-weight" in layer.decls:
            raw = layer.decls["font-weight"].strip().lower()
            if raw == "bold":
                weight = BOLD_WEIGHT
            else:
                try:
                    weight = float(raw)
                except ValueError:
                    weight = None
    if size is None:
        return False
    if size >= LARGE_PX:
        return True
    return size >= LARGE_BOLD_PX and (weight or 400.0) >= BOLD_WEIGHT


def _value_is_unparseable(value: str) -> Optional[str]:
    low = value.lower()
    for fn in UNPARSEABLE_FN:
        if fn in low:
            return fn.rstrip("(")
    if low in KEYWORD_UNRESOLVABLE:
        return low
    return None


def audit(rules: Sequence[Rule], max_pairs_per_scope: int = 400,
          emit_advisories: bool = True) -> Report:
    """Audit every scope of *rules* for WCAG AA token-pair contrast."""
    report = Report(rules=len(rules))
    roles = classify_token_roles(rules)
    declared: Set[str] = set()
    for rule in rules:
        declared.update(k for k in rule.decls if k.startswith("--"))
    report.tokens = len(declared)

    seen_pairs: Set[Tuple[str, str, str]] = set()
    seen_findings: Set[Tuple[str, str, int, str]] = set()

    def add(finding: Finding) -> None:
        key = (finding.code, finding.origin, finding.line, finding.scope)
        if key in seen_findings:
            return
        seen_findings.add(key)
        report.findings.append(finding)

    audited_scopes: Set[str] = set()
    layer_cache: Dict[str, List[Rule]] = {}
    chain_cache: Dict[str, List[Rule]] = {}

    for scope in rules:
        if scope.key in chain_cache:
            chain = chain_cache[scope.key]
        else:
            chain = scope_layers(scope, rules)
            chain_cache[scope.key] = chain
        if not chain:
            continue
        # Two rules with the same selector share one cascade scope; auditing
        # both would report every pair twice.
        scope_id = f"{scope.theme}|{'|'.join(scope.selectors)}"
        if scope_id in audited_scopes:
            continue
        audited_scopes.add(scope_id)

        # A scope that neither paints nor declares a token inherits both its
        # colour and its backdrop unchanged from an ancestor already audited;
        # measuring it again would only duplicate that ancestor's pair.
        own_paints = any(
            (p in FG_PROPS or p in BG_PROPS or UI_PROP_RE.match(p))
            for p in scope.decls if not p.startswith("--"))
        own_tokens = any(p.startswith("--") for p in scope.decls)
        if not (own_paints or own_tokens):
            continue
        report.scopes += 1

        scope_tokens: Dict[str, str] = {}
        for rule in chain:
            for prop, val in rule.decls.items():
                if prop.startswith("--"):
                    scope_tokens[prop] = val

        # C4: a scope that redefines SOME of an inherited family and inherits
        # the rest paints a cross-scope mixture.
        if emit_advisories:
            own = {k for k in scope.decls if k.startswith("--")}
            inherited = {k for k in scope_tokens if k not in own}
            own_roles = {r for k in own for r in roles.get(k, set())}
            inh_roles = {r for k in inherited for r in roles.get(k, set())}
            if own and inherited and own_roles and (own_roles & inh_roles):
                mixed = sorted(k for k in inherited
                               if roles.get(k, set()) & own_roles)
                add(Finding(
                    "C4", SEVERITY_ADVISORY, scope.origin, scope.line,
                    scope.scope_label(),
                    f"scope overrides {len(own)} token(s) and inherits "
                    f"{len(mixed)} token(s) of the same role "
                    f"({', '.join(mixed[:6])}) — the painted pair is a "
                    f"cross-scope mixture",
                    {"overridden": sorted(own), "inherited": mixed}))

        # C5 / C6 over every token this scope can see.
        for name in sorted(scope_tokens):
            val, reason = resolve_token(name, chain)
            if val is None:
                if emit_advisories:
                    add(Finding(
                        "C5", SEVERITY_ADVISORY, scope.origin, scope.line,
                        scope.scope_label(),
                        f"{name} is unresolvable in this scope ({reason})",
                        {"token": name, "reason": reason}))
                continue
            bad = _value_is_unparseable(val)
            if bad and emit_advisories:
                add(Finding(
                    "C6", SEVERITY_ADVISORY, scope.origin, scope.line,
                    scope.scope_label(),
                    f"{name} resolves to {val!r} which is not resolvable to "
                    f"sRGB ({bad})",
                    {"token": name, "value": val, "reason": bad}))

        # Foreground side: only what the stylesheet PAINTS at this scope.
        painted = painted_foregrounds(chain, scope)
        if not painted:
            continue

        bg_val, bg_token, bg_reason, bg_rule = _resolve_backdrop(chain)
        if bg_val is None:
            if emit_advisories and bg_reason != "no-backdrop":
                add(Finding(
                    "C5", SEVERITY_ADVISORY, scope.origin, scope.line,
                    scope.scope_label(),
                    f"backdrop {bg_token} is unresolvable ({bg_reason})",
                    {"token": bg_token, "reason": bg_reason}))
            continue
        bg_color = parse_color(bg_val)
        if bg_color is None:
            if emit_advisories:
                add(Finding(
                    "C6", SEVERITY_ADVISORY, scope.origin, scope.line,
                    scope.scope_label(),
                    f"backdrop {bg_val!r} is not resolvable to sRGB",
                    {"token": bg_token, "value": bg_val}))
            continue

        if not bg_color.opaque:
            bg_color, assumed_white = _flatten_backdrop(
                chain, rules, bg_rule, bg_color, layer_cache)
            if assumed_white and emit_advisories:
                add(Finding(
                    "C7", SEVERITY_ADVISORY, scope.origin, scope.line,
                    scope.scope_label(),
                    "translucent backdrop composited over an ASSUMED "
                    "white base — the chain has no opaque layer",
                    {"token": bg_token, "value": bg_val}))

        large = _is_large_text(scope, chain)
        scope_pairs = 0

        for name, raw_fg, role in painted:
            if scope_pairs >= max_pairs_per_scope:
                report.truncated_scopes.append(scope.key)
                break
            if role == "ui":
                threshold = AA_UI
            elif large:
                threshold = AA_LARGE
            else:
                threshold = AA_NORMAL

            if name is None:
                fg_val: Optional[str] = raw_fg
            else:
                fg_val, fg_reason = resolve_token(name, chain)
                if fg_val is None:
                    if emit_advisories:
                        add(Finding(
                            "C5", SEVERITY_ADVISORY, scope.origin, scope.line,
                            scope.scope_label(),
                            f"painted {role} token {name} is unresolvable "
                            f"({fg_reason})",
                            {"token": name, "reason": fg_reason}))
                    continue
            fg_color = parse_color(fg_val)
            if fg_color is None:
                if emit_advisories:
                    bad = _value_is_unparseable(fg_val) or "not-a-color"
                    add(Finding(
                        "C6", SEVERITY_ADVISORY, scope.origin, scope.line,
                        scope.scope_label(),
                        f"painted {role} {name or 'literal'} resolves to "
                        f"{fg_val!r}, not resolvable to sRGB ({bad})",
                        {"token": name, "value": fg_val, "reason": bad}))
                continue

            painted_fg = composite_over(fg_color, bg_color)
            if not painted_fg.opaque:
                painted_fg = composite_over(painted_fg,
                                            RGBA(255, 255, 255, 1.0))
            if fg_color == bg_color and (role == "ui"
                                         or (name is not None
                                             and name == bg_token)):
                # A border/outline painted in the scope's own fill colour is
                # invisible BY CONSTRUCTION: SC 1.4.11 measures a boundary
                # against what lies OUTSIDE it, which this cascade model does
                # not resolve. Likewise a foreground taken from the SAME token
                # the scope's own background paints (a dot icon sharing
                # ``--ok`` with its pill's ``background: var(--ok)``) is a
                # decorative fill, not text on a panel — asserting 1.00:1
                # against it fabricates a WCAG failure. Either way the honest
                # output is an advisory naming the unmodelled reference.
                if emit_advisories:
                    add(Finding(
                        "C8", SEVERITY_ADVISORY, scope.origin, scope.line,
                        scope.scope_label(),
                        f"{name or 'literal'} ({fg_val}) is painted from "
                        f"this scope's own backdrop colour — the adjacent "
                        f"colour it must be measured against lies outside the "
                        f"scope and is not modelled, so no ratio is asserted",
                        {"token": name, "value": fg_val,
                         "bg_token": bg_token, "bg_value": bg_val}))
                continue
            ratio = contrast_ratio(painted_fg, bg_color)
            label = name if name is not None else f"literal:{raw_fg}"
            dedupe = (scope.key, label, bg_token or bg_val)
            if dedupe in seen_pairs:
                continue
            seen_pairs.add(dedupe)
            scope_pairs += 1
            passed = ratio >= threshold
            report.pairs.append(PairResult(
                scope.origin, scope.line, scope.scope_label(), name,
                fg_val, bg_token, bg_val, role, large, threshold, ratio,
                passed))
            if passed:
                continue
            if role == "ui":
                code, law = "C3", "SC 1.4.11 non-text contrast"
            elif large:
                code, law = "C2", "SC 1.4.3 large-scale text"
            else:
                code, law = "C1", "SC 1.4.3 normal text"
            add(Finding(
                code, SEVERITY_ERROR, scope.origin, scope.line,
                scope.scope_label(),
                f"{label} ({fg_val}) on {bg_token or 'literal'} "
                f"({bg_val}) is {ratio:.2f}:1, below the {threshold}:1 "
                f"AA threshold for {law}",
                {"fg_token": name, "fg_value": fg_val,
                 "bg_token": bg_token, "bg_value": bg_val,
                 "ratio": round(ratio, 2), "threshold": threshold,
                 "role": role, "large_text": large, "law": law}))

    report.findings.sort(key=lambda f: (f.severity != SEVERITY_ERROR,
                                        f.origin, f.line, f.code, f.scope))
    report.pairs.sort(key=lambda p: (p.origin, p.line, p.ratio))
    return report


def audit_documents(rules: Sequence[Rule], max_pairs_per_scope: int = 400,
                    emit_advisories: bool = True) -> Report:
    """Audit every source document independently, then merge the reports.

    A ``<style>`` block in one document can never feed another document's
    cascade, so merging all rules into one list would both invent cross-file
    pairings and make the audit quadratic in the total rule count. Each
    origin is audited on its own, which is the correct model and the fast one.

    ``report.tokens`` is the SUM of per-document token counts, so a property
    declared in several documents counts once per document.
    """
    groups: Dict[str, List[Rule]] = {}
    for rule in rules:
        groups.setdefault(rule.origin, []).append(rule)
    merged = Report()
    for origin in sorted(groups):
        sub = audit(groups[origin],
                    max_pairs_per_scope=max_pairs_per_scope,
                    emit_advisories=emit_advisories)
        merged.rules += sub.rules
        merged.scopes += sub.scopes
        merged.tokens += sub.tokens
        merged.pairs.extend(sub.pairs)
        merged.findings.extend(sub.findings)
        merged.truncated_scopes.extend(sub.truncated_scopes)
    merged.findings.sort(key=lambda f: (f.severity != SEVERITY_ERROR,
                                        f.origin, f.line, f.code, f.scope))
    merged.pairs.sort(key=lambda p: (p.origin, p.line, p.ratio))
    return merged


# --------------------------------------------------------------------------
# input collection
# --------------------------------------------------------------------------
def load_rules(paths: Iterable[Path], root: Optional[Path] = None
               ) -> Tuple[List[Rule], List[str]]:
    """Collect rules from ``.html`` (inline ``<style>``) and ``.css`` files.

    Returns ``(rules, problems)``. A file that cannot be read is reported in
    ``problems`` and skipped; it never aborts the audit.
    """
    rules: List[Rule] = []
    problems: List[str] = []
    files: List[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(x for x in p.rglob("*")
                                if x.suffix.lower() in (".html", ".css")))
        elif p.is_file():
            files.append(p)
        else:
            problems.append(f"no such path: {p}")
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            problems.append(f"cannot read {path}: {exc}")
            continue
        try:
            label = path.relative_to(root).as_posix() if root else path.as_posix()
        except ValueError:
            label = path.as_posix()
        if path.suffix.lower() == ".css":
            rules.extend(parse_css(text, label))
            continue
        for css_text, start_line in extract_style_blocks(text):
            offset_rules = parse_css(css_text, label)
            for rule in offset_rules:
                rule.line += start_line - 1
            rules.extend(offset_rules)
    return rules, problems


def render_markdown(report: Report, title: str = "CSS token contrast audit"
                    ) -> str:
    lines: List[str] = [f"# {title}", ""]
    lines.append(f"schema `{SCHEMA}` · v{VERSION}")
    lines.append("")
    lines.append(f"- rules parsed: {report.rules}")
    lines.append(f"- scopes audited: {report.scopes}")
    lines.append(f"- custom properties seen: {report.tokens}")
    lines.append(f"- pairs measured: {len(report.pairs)}")
    lines.append(f"- pairs below AA: "
                 f"{sum(1 for p in report.pairs if not p.passed)}")
    lines.append("")
    counts = report.counts()
    if counts:
        lines.append("| law | count |")
        lines.append("| --- | --- |")
        for code in sorted(counts):
            lines.append(f"| {code} | {counts[code]} |")
        lines.append("")
    errors = report.errors
    if errors:
        lines.append("## Errors")
        lines.append("")
        for f in errors:
            lines.append(f"- **{f.code}** `{f.origin}:{f.line}` "
                         f"_{f.scope}_ — {f.message}")
        lines.append("")
    advisories = report.advisories
    if advisories:
        lines.append("## Advisories")
        lines.append("")
        for f in advisories:
            lines.append(f"- {f.code} `{f.origin}:{f.line}` "
                         f"_{f.scope}_ — {f.message}")
        lines.append("")
    if report.truncated_scopes:
        lines.append("## Truncated scopes")
        lines.append("")
        for s in sorted(set(report.truncated_scopes)):
            lines.append(f"- {s}")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_css_var_contrast",
        description="WCAG AA contrast for CSS custom-property fg/bg pairs "
                    "declared in HTML <style> blocks, resolved through the "
                    "scope cascade.")
    ap.add_argument("paths", nargs="*", default=["."],
                    help=".html/.css files or directories (default: .)")
    ap.add_argument("--root", type=Path, default=None,
                    help="base for relative labels in the output")
    ap.add_argument("--max-pairs-per-scope", type=int, default=400)
    ap.add_argument("--no-advisories", action="store_true")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--md-out", type=Path)
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--title", default="CSS token contrast audit")
    args = ap.parse_args(list(argv) if argv is not None else None)

    rules, problems = load_rules([Path(p) for p in args.paths], args.root)
    if problems and not rules:
        for p in problems:
            print(f"error: {p}", file=sys.stderr)
        return 1
    report = audit_documents(
        rules, max_pairs_per_scope=max(1, args.max_pairs_per_scope),
        emit_advisories=not args.no_advisories)
    report.findings.extend(
        Finding("C6", SEVERITY_ADVISORY, p, 0, "<input>", p)
        for p in problems)

    md = render_markdown(report, args.title)
    if args.json_out:
        args.json_out.write_text(json.dumps(report.as_dict(), indent=2) + "\n",
                                 encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(md, encoding="utf-8")
    if not args.quiet:
        if args.json:
            print(json.dumps(report.as_dict(), indent=2))
        else:
            sys.stdout.write(md)
    return 2 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
