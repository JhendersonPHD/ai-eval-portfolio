#!/usr/bin/env python3
"""Wave 553 (2027-01-01) — SCOPE-COMPLETE theme colour-pair WCAG AA audit.

WHAT THIS LANE ALREADY HAS, AND WHY THIS IS NOT A DUPLICATE
  portfolio_dark_contrast_tokens_cli.py (W226) derives text/surface token pairs
      from the token declarations and grades the WORST surface — the right
      palette-layer model. Its scope vocabulary is fixed, though:
      ``:root`` / ``html`` / ``*`` / ``[data-theme=dark]`` / ``[data-theme=light]``
      / ``prefers-color-scheme``, and ``@media print`` blocks are COUNTED AND
      SKIPPED. Any other attribute-qualified theme root is silently dropped.
  check_style_dark_contrast.py (W162), check_color_token_contrast.py (W108)
      pair what a RULE paints (color + background in one block) — they need a
      usage site, so a theme block that is never consumed by a same-block
      painting rule is invisible to them.
  design_token_contrast_pairs_cli.py (W471) needs a hand-written ``--pairs``
      JSON manifest. theme_token_contrast_matrix_cli.py (W323) reads a JSON
      token map, not CSS. check_contrast_pairs.py (W181) reads Markdown.
  css_theme_fallback_parity_cli.py compares fallbacks and computes no ratio.

MEASURED GAP (2027-01-01, on this tree)
  site/eval-monitor-studio.css declares three skins over one telemetry object:
  ``:root`` (exec) plus ``html[data-studio-theme="tavern"]`` and
  ``html[data-studio-theme="memeops"]``. W226 recognises none of the latter two
  selectors, so on that sheet it measured the exec palette only — its
  ``--s-fg``/``--s-panel-2`` row reads 15.16, which is exactly the exec value
  (``#edf2f8`` on ``#141c2b``). The tavern and memeops palettes were never
  audited by any tool in this repo (``grep -l data-studio-theme scripts/*.py``
  returns nothing). site/style.css additionally carries an ``@media print``
  token block that no tool measures. The result is a coverage hole, not a
  disagreement: every palette in the tree passes, but two of them pass
  unexamined.

THE MODEL
  * A SCOPE is any declaration block whose selector qualifies as a theme root:
    every comma-part, after attribute qualifiers are removed, consists only of
    ``:root`` / ``html`` / ``*`` (no class, id, descendant or other pseudo).
    Scope key = ``"<at-stack>|<selector>"``; blocks sharing a key merge in
    document order, last declaration wins — the real custom-property cascade.
  * BASE scopes (unqualified ``:root`` / ``html`` / ``*``) form the base chain.
    Every qualified scope (attribute-qualified, or inside an at-rule such as
    ``@media print`` / ``@media (prefers-color-scheme: light)``) INHERITS the
    base chain and overrides it with its own declarations. A token's
    provenance in a scope is ``declared`` or ``inherited``.
  * Tokens are NEVER cross-producted across scopes. site/*.css contains 973
    distinct token names in 63 prefix families; a naive cross-product yields
    1165 pairs and 347 AA failures, all of which are cross-theme mixes (light
    ``--bpt-fg:#111827`` on dark ``--bpt-bg:#07090e``). Per-scope resolution is
    the correctness axis, not an optimisation.
  * ROLE comes from the token NAME: ``primary`` and ``muted`` text, ``surface``,
    ``accent``, ``paired_fg`` (a foreground whose backdrop is another token, not
    a surface), ``unknown``.
  * Every primary/muted token is paired against every OPAQUE surface token of
    the SAME scope; the worst ratio is the verdict. A translucent surface is not
    a backdrop and is skipped. A translucent foreground is composited
    source-over onto the surface first, as a browser paints it.
  * Ratios are compared UNROUNDED against 4.5 (WCAG 2.2 SC 1.4.3: a ratio of
    4.499:1 does not meet the 4.5:1 threshold).

LAWS
  E1  pair_below_aa          primary/muted token under 4.5:1 on an opaque
                             surface of its own scope (SC 1.4.3) — error.
  E2  undefined_token        a var() reference with no declaration in the
                             effective scope — error, never a pass.
  E3  cyclic_var_reference   var() chain revisits a token — error.
  E4  unresolvable_color     value is not a colour this module can judge
                             (gradient, color-mix, light-dark, length) — error.
  A1  aa_not_aaa             worst surface meets AA but not AAA (7:1).
  A2  inherited_only         a measured text token is inherited, not declared in
                             this scope — the theme relies on another palette's
                             value against its own surfaces.
  A3  no_opaque_surface      scope has text tokens but no opaque surface, so
                             nothing was measured. Fail-closed, not a pass.
  E5  paired_fg_below_aa    an ink whose own name names its backdrop token
                             (``--ss-accent-ink`` on ``--ss-accent``) is under
                             4.5:1 against that backdrop — error.
  A4  paired_fg_unmeasured   a paired foreground whose name names no backdrop
                             token present in the scope, or whose ink/backdrop
                             does not resolve. Fail-closed, not a pass.
  A5  paired_fg_ok           a paired foreground cleared AA against its backdrop.

MEASURED EFFECT (site/, 89 sheets, 81 scopes, 2027-01-01)
  A first run graded ``--ss-accent-ink`` (site/site-search.css) as a muted-role
  token against ``--ss-bg``: 1.0166 dark, 1.027 light — two E1 errors that were
  both artefacts. The token is painted only on ``--ss-accent`` (lines 359, 411),
  where it reads 11.03 dark / 5.10 light. Name-derived backdrop pairing turned
  two false errors into five measured pairs and left the real palette claim
  intact: 853 pairs, 0 errors, 70 A1 advisories.

Offline, deterministic, stdlib only, read-only. No clock, no randomness.
Every finding is JSON-serialisable and the finding list is sorted.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/theme-contrast-pairs/v1"
AA_FLOOR = 4.5
AAA_FLOOR = 7.0

__all__ = [
    "SCHEMA",
    "AA_FLOOR",
    "AAA_FLOOR",
    "ContrastLaw",
    "ParseLaw",
    "parse_color",
    "relative_luminance",
    "contrast_ratio",
    "composite_over",
    "classify_role",
    "iter_blocks",
    "collect_scopes",
    "audit_text",
    "audit_files",
    "audit_root",
    "format_findings",
    "main",
]


class ContrastLaw(ValueError):
    """Input violates a law this module refuses to guess around."""


class ParseLaw(ContrastLaw):
    """Stylesheet text cannot be split into declaration blocks."""


# --------------------------------------------------------------------------
# colour parsing
# --------------------------------------------------------------------------

_NAMED = {
    "black": (0, 0, 0, 1.0),
    "white": (255, 255, 255, 1.0),
    "red": (255, 0, 0, 1.0),
    "lime": (0, 255, 0, 1.0),
    "blue": (0, 0, 255, 1.0),
    "yellow": (255, 255, 0, 1.0),
    "cyan": (0, 255, 255, 1.0),
    "aqua": (0, 255, 255, 1.0),
    "magenta": (255, 0, 255, 1.0),
    "fuchsia": (255, 0, 255, 1.0),
    "gray": (128, 128, 128, 1.0),
    "grey": (128, 128, 128, 1.0),
    "silver": (192, 192, 192, 1.0),
    "maroon": (128, 0, 0, 1.0),
    "olive": (128, 128, 0, 1.0),
    "green": (0, 128, 0, 1.0),
    "purple": (128, 0, 128, 1.0),
    "teal": (0, 128, 128, 1.0),
    "navy": (0, 0, 128, 1.0),
    "orange": (255, 165, 0, 1.0),
    "transparent": (0, 0, 0, 0.0),
}

_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_FUNC_RE = re.compile(r"^(rgba?)\(([^)]*)\)$", re.I)
_VAR_RE = re.compile(r"^var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,\s*(.*?))?\s*\)$", re.I | re.S)
_UNJUDGEABLE = (
    ("gradient", re.compile(r"gradient\(", re.I)),
    ("color_mix", re.compile(r"color-mix\(", re.I)),
    ("light_dark", re.compile(r"light-dark\(", re.I)),
    ("current_color", re.compile(r"^currentcolor$", re.I)),
)

RGBA = Tuple[float, float, float, float]


def _hex_to_rgba(text: str) -> RGBA:
    body = text[1:]
    if len(body) in (3, 4):
        body = "".join(ch * 2 for ch in body)
    r = int(body[0:2], 16)
    g = int(body[2:4], 16)
    b = int(body[4:6], 16)
    a = int(body[6:8], 16) / 255.0 if len(body) == 8 else 1.0
    return (float(r), float(g), float(b), a)


def _channel(token: str, is_alpha: bool = False) -> float:
    token = token.strip()
    if token.endswith("%"):
        pct = float(token[:-1])
        return pct / 100.0 if is_alpha else pct * 255.0 / 100.0
    value = float(token)
    if is_alpha:
        return value
    if not 0.0 <= value <= 255.0:
        raise ContrastLaw(f"channel out of range: {token!r}")
    return value


def _func_to_rgba(name: str, args: str) -> RGBA:
    parts = [p for p in re.split(r"[,\s/]+", args.strip()) if p]
    if len(parts) == 3:
        r, g, b = (_channel(p) for p in parts)
        a = 1.0
    elif len(parts) == 4:
        r, g, b = (_channel(p) for p in parts[:3])
        a = _channel(parts[3], is_alpha=True)
    else:
        raise ContrastLaw(f"bad {name}() argument count: {len(parts)}")
    for value in (r, g, b):
        if not 0.0 <= value <= 255.0:
            raise ContrastLaw(f"channel out of range in {name}()")
    if not 0.0 <= a <= 1.0:
        raise ContrastLaw(f"alpha out of range in {name}(): {a}")
    return (r, g, b, a)


def parse_color(
    value: str,
    tokens: Optional[Dict[str, str]] = None,
    _seen: Optional[Tuple[str, ...]] = None,
) -> Tuple[Optional[RGBA], str]:
    """Return ``(rgba, reason)``. ``reason == "ok"`` only for a judged colour.

    ``tokens`` maps custom-property name (with leading ``--``) to raw value and
    is used to resolve ``var()`` chains. A reference cycle, an undefined token
    with no usable fallback, and an unjudgeable value all return ``(None, why)``
    so the caller can never record them as a pass.
    """
    if not isinstance(value, str):
        raise ContrastLaw(f"colour value must be str, got {type(value).__name__}")
    text = value.strip().rstrip(";").strip()
    if not text:
        return (None, "empty_value")
    for reason, pattern in _UNJUDGEABLE:
        if pattern.search(text):
            return (None, reason)
    if _HEX_RE.match(text):
        return (_hex_to_rgba(text), "ok")
    low = text.lower()
    if low in _NAMED:
        return (_NAMED[low], "ok")
    func = _FUNC_RE.match(text)
    if func:
        try:
            return (_func_to_rgba(func.group(1), func.group(2)), "ok")
        except ContrastLaw:
            return (None, "bad_function_args")
    var = _VAR_RE.match(text)
    if var:
        name = var.group(1)
        fallback = var.group(2)
        seen = _seen or ()
        if name in seen:
            return (None, "cyclic_var_reference")
        table = tokens or {}
        if name in table:
            return parse_color(table[name], table, seen + (name,))
        if fallback is not None and fallback.strip():
            return parse_color(fallback, table, seen + (name,))
        return (None, "undefined_token")
    return (None, "not_a_color")


def _linearize(channel: float) -> float:
    c = channel / 255.0
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: Sequence[float]) -> float:
    """WCAG 2.2 relative luminance of an sRGB triple in 0..255."""
    if len(rgb) < 3:
        raise ContrastLaw("relative_luminance needs 3 channels")
    try:
        r, g, b = (float(v) for v in rgb[:3])
    except (TypeError, ValueError) as exc:
        raise ContrastLaw(f"channel is not a number: {exc}") from exc
    for v in (r, g, b):
        if not 0.0 <= v <= 255.0:
            raise ContrastLaw(f"channel out of range: {v}")
    return 0.2126 * _linearize(r) + 0.7152 * _linearize(g) + 0.0722 * _linearize(b)


def contrast_ratio(fg: Sequence[float], bg: Sequence[float]) -> float:
    """Unrounded WCAG contrast ratio of two sRGB triples."""
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def composite_over(fg: RGBA, bg: RGBA) -> RGBA:
    """Source-over composite of ``fg`` onto an opaque ``bg`` (no 8-bit rounding)."""
    if len(fg) != 4 or len(bg) != 4:
        raise ContrastLaw("composite_over needs RGBA quadruples")
    fa = float(fg[3])
    if not 0.0 <= fa <= 1.0:
        raise ContrastLaw(f"alpha out of range: {fa}")
    if float(bg[3]) < 1.0:
        raise ContrastLaw("composite_over requires an opaque backdrop")
    out = tuple(float(fg[i]) * fa + float(bg[i]) * (1.0 - fa) for i in range(3))
    return (out[0], out[1], out[2], 1.0)


# --------------------------------------------------------------------------
# role classification
# --------------------------------------------------------------------------

_TEXT_STEMS = frozenset(
    {"fg", "text", "ink", "body", "copy", "heading", "label", "title", "content"}
)
_MUTED_STEMS = frozenset(
    {
        "muted",
        "dim",
        "subtle",
        "sub",
        "secondary",
        "tertiary",
        "placeholder",
        "caption",
        "note",
        "help",
        "hint",
        "meta",
    }
)
_SURFACE_STEMS = frozenset(
    {
        "bg",
        "background",
        "surface",
        "panel",
        "card",
        "inset",
        "well",
        "backdrop",
        "canvas",
        "sheet",
        "page",
        "layer",
    }
)
_ACCENT_STEMS = frozenset(
    {"accent", "brand", "link", "highlight", "focus", "primary", "cta"}
)
_PAIRED_FG_RE = re.compile(
    r"(?:^|-)on-[a-z0-9-]+-(?:fg|text|ink)$"
    r"|(?:^|-)btn-[a-z0-9-]*-(?:fg|text|ink)$"
    r"|(?:^|-)(?:accent|brand|cta|primary|active|selected)-ink$",
    re.I,
)
_LEVEL_RE = re.compile(r"^(\d+)$")


_ON_RE = re.compile(r"^(.*?)-on-([A-Za-z0-9_-]+)-(?:fg|text|ink)$", re.I)
_TRAIL_RE = re.compile(r"-(?:fg|text|ink)$", re.I)
_BTN_PREFIX_RE = re.compile(r"^btn-?", re.I)
_STATE_RE = re.compile(
    r"^(.*?)-(?:btn-)?(?:active|pressed|selected|primary|cta)(?:-(?:bg|fill|surface))?$",
    re.I,
)
_STATE_SUFFIXES = ("accent", "brand", "accent-bg", "primary", "cta", "active-bg")
_BACKDROP_SIGNAL_RE = re.compile(
    r"(?:^|-)(?:accent|brand|cta|primary|active|pressed|selected|highlight)(?:-|$)",
    re.I,
)


def _backdrop_for(name: str, values: Dict[str, str]) -> Optional[str]:
    """The token an ink is painted on, derived from the ink's own NAME.

    ``--ss-accent-ink`` -> ``--ss-accent``; ``--x-on-brand-fg`` -> ``--x-brand``;
    ``--s-btn-active-fg`` -> ``--s-accent``. Returns ``None`` when the name
    carries no backdrop signal or names no token present in this scope, so the
    ink is reported unmeasured (A4) rather than guessed. ``--x-ink`` names no
    backdrop and is NOT resolved to ``--x``: a bare ink token is just text.
    """
    bare = name[2:] if name.startswith("--") else name
    match = _ON_RE.match(bare)
    if match:
        prefix, stem = match.group(1), match.group(2)
        trimmed = _BTN_PREFIX_RE.sub("", prefix)
        for head in (prefix, trimmed):
            candidate = "--" + "-".join(p for p in (head, stem) if p)
            if candidate in values:
                return candidate
    stripped = _TRAIL_RE.sub("", bare)
    if _BACKDROP_SIGNAL_RE.search(stripped) and f"--{stripped}" in values:
        return f"--{stripped}"
    state = _STATE_RE.match(stripped)
    if state:
        for suffix in _STATE_SUFFIXES:
            candidate = f"--{state.group(1)}-{suffix}"
            if candidate in values:
                return candidate
    return None


def classify_role(name: str) -> str:
    """Role of a custom property from its NAME.

    ``primary`` / ``muted`` are the measured text roles, ``surface`` the pairing
    backdrop, ``accent`` and ``paired_fg`` are recognised but not measured here,
    ``unknown`` is counted only.
    """
    if not isinstance(name, str):
        raise ContrastLaw("token name must be str")
    bare = name[2:] if name.startswith("--") else name
    if not bare:
        return "unknown"
    if _PAIRED_FG_RE.search(bare):
        return "paired_fg"
    parts = bare.split("-")
    stem = parts[-1]
    level = 1
    if len(parts) >= 2 and _LEVEL_RE.match(stem):
        level = int(stem)
        stem = parts[-2]
    stem = stem.lower()
    if stem in _MUTED_STEMS:
        return "muted"
    if stem in _TEXT_STEMS:
        return "muted" if level >= 2 else "primary"
    if stem in _SURFACE_STEMS:
        return "surface"
    if stem in _ACCENT_STEMS:
        return "accent"
    return "unknown"


# --------------------------------------------------------------------------
# stylesheet scanning
# --------------------------------------------------------------------------


def _strip_comments(text: str) -> str:
    """Blank comments while preserving newlines, so line numbers stay true."""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                out.append("\n" * text.count("\n", i))
                break
            out.append("\n" * text.count("\n", i, end + 2))
            i = end + 2
            continue
        if text[i] in "\"'":
            quote = text[i]
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == quote:
                    break
                j += 1
            out.append(text[i : j + 1])
            i = j + 1
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def iter_blocks(text: str) -> List[Tuple[str, str, Tuple[str, ...], int]]:
    """``(selector, body, at_stack, selector_line)`` per declaration block.

    Strings are skipped so a brace inside ``content: "{"`` cannot desynchronise
    the scan. At-rule statements (``@import ...;``) are dropped. An unbalanced
    brace raises :class:`ParseLaw` — a half-read stylesheet must never produce a
    clean report.
    """
    if not isinstance(text, str):
        raise ParseLaw(f"stylesheet text must be str, got {type(text).__name__}")
    clean = _strip_comments(text)
    blocks: List[Tuple[str, str, Tuple[str, ...], int]] = []
    stack: List[Dict[str, Any]] = []
    buf: List[str] = []
    line = 1
    i = 0
    n = len(clean)
    while i < n:
        ch = clean[i]
        if ch in "\"'":
            j = i + 1
            while j < n:
                if clean[j] == "\\":
                    j += 2
                    continue
                if clean[j] == ch:
                    break
                j += 1
            seg = clean[i : j + 1]
            (stack[-1]["body"] if stack else buf).append(seg)  # type: ignore[arg-type]
            line += seg.count("\n")
            i = j + 1
            continue
        if ch == "{":
            prelude = "".join(buf).strip()
            buf = []
            kind = "at" if prelude.startswith("@") else "rule"
            stack.append({"kind": kind, "prelude": prelude, "body": [], "line": line})
            i += 1
            continue
        if ch == "}":
            if not stack:
                raise ParseLaw("unbalanced '}'")
            frame = stack.pop()
            if frame["kind"] == "rule":
                at_stack = tuple(
                    str(f["prelude"]) for f in stack if f["kind"] == "at"
                )
                blocks.append(
                    (
                        str(frame["prelude"]),
                        "".join(frame["body"]),  # type: ignore[arg-type]
                        at_stack,
                        int(frame["line"]),  # type: ignore[arg-type]
                    )
                )
            i += 1
            continue
        if ch == ";" and not stack:
            buf = []
            i += 1
            continue
        if stack and stack[-1]["kind"] == "rule":
            stack[-1]["body"].append(ch)  # type: ignore[union-attr]
        else:
            # Top level, or inside an at-rule: text here is the NEXT selector
            # prelude, never declarations. Buffering it is what keeps
            # `@media print { :root { --fg: … } }` visible.
            buf.append(ch)
        if ch == "\n":
            line += 1
        i += 1
    if stack:
        raise ParseLaw("unbalanced '{'")
    return blocks


_ATTR_RE = re.compile(r"\[[^\]]*\]")
_ROOT_RE = re.compile(r":root\b", re.I)
_OTHER_TOKEN_RE = re.compile(r"[.#]|(?<!:):[a-z-]+|::[a-z-]+", re.I)
_IDENT_RE = re.compile(r"[A-Za-z][\w-]*")
_COMBINATOR_RE = re.compile(r"[>+~]")


def _is_theme_selector(selector: str) -> bool:
    """True when every comma-part is a theme root: at most one element name
    (``html``/``body``), ``:root``, ``*`` and attribute qualifiers — no class,
    id, combinator, descendant or other pseudo. ``html[data-studio-theme="tavern"]``
    qualifies; ``.card`` and ``html > body`` do not."""
    parts = [p.strip() for p in selector.split(",") if p.strip()]
    if not parts:
        return False
    for part in parts:
        rest = _ATTR_RE.sub("", part)
        rest = _ROOT_RE.sub("", rest)
        if _COMBINATOR_RE.search(rest):
            return False
        rest = rest.replace("*", "")
        if _OTHER_TOKEN_RE.search(rest):
            return False
        names = _IDENT_RE.findall(rest)
        if len(names) > 1:
            return False
        if names and names[0].lower() not in ("html", "body"):
            return False
    return True


def _is_base_selector(selector: str) -> bool:
    return "[" not in selector


_DECL_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;]+)")


class Scope:
    """One theme scope: its key, its declarations and its inherited base."""

    __slots__ = ("key", "selector", "at_stack", "declared", "lines", "order")

    def __init__(self, key: str, selector: str, at_stack: Tuple[str, ...], order: int):
        self.key = key
        self.selector = selector
        self.at_stack = at_stack
        self.declared: Dict[str, str] = {}
        self.lines: Dict[str, int] = {}
        self.order = order

    @property
    def label(self) -> str:
        at = " ".join(self.at_stack)
        return f"{at} | {self.selector}" if at else self.selector


def collect_scopes(text: str) -> List[Scope]:
    """Theme scopes in document order, base scopes first.

    Blocks sharing a scope key merge with last-declaration-wins. A qualified
    scope (attribute qualifier, or nested in an at-rule) is returned after the
    base scopes it inherits from; :func:`audit_text` applies the inheritance.
    """
    by_key: Dict[str, Scope] = {}
    order: List[str] = []
    for selector, body, at_stack, line in iter_blocks(text):
        if not _is_theme_selector(selector):
            continue
        decls = list(_DECL_RE.finditer(body))
        if not decls:
            continue
        at = " ".join(at_stack)
        key = f"{at}|{selector}"
        scope = by_key.get(key)
        if scope is None:
            scope = Scope(key, selector, at_stack, len(order))
            by_key[key] = scope
            order.append(key)
        for match in decls:
            name = match.group(1)
            scope.declared[name] = match.group(2).strip()
            scope.lines[name] = line + body.count("\n", 0, match.start(1))
    scopes = [by_key[k] for k in order]
    scopes.sort(key=lambda s: (0 if _is_base_selector(s.selector) and not s.at_stack else 1, s.order))
    return scopes


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------


def _effective(scope: Scope, base: Dict[str, str]) -> Tuple[Dict[str, str], Dict[str, int], Dict[str, str]]:
    """``(values, lines, provenance)`` for a scope given the base chain."""
    values = dict(base)
    lines: Dict[str, int] = {}
    provenance: Dict[str, str] = {}
    for name, value in scope.declared.items():
        values[name] = value
        lines[name] = scope.lines[name]
        provenance[name] = "declared"
    return (values, lines, provenance)


def audit_text(text: str, source: str = "<text>") -> Dict[str, Any]:
    """Audit one stylesheet's theme scopes. Never raises on bad CSS VALUES —
    unresolvable colours become E4 findings — but does raise :class:`ParseLaw`
    on unbalanced braces."""
    if not isinstance(source, str) or not source:
        raise ContrastLaw("source must be a non-empty str")
    scopes = collect_scopes(text)
    base: Dict[str, str] = {}
    base_lines: Dict[str, int] = {}
    for scope in scopes:
        if _is_base_selector(scope.selector) and not scope.at_stack:
            base.update(scope.declared)
            base_lines.update(scope.lines)

    scope_reports: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    unresolved: List[Dict[str, Any]] = []
    pair_count = 0
    measured_tokens = 0

    for scope in scopes:
        values, lines, provenance = _effective(scope, base)
        is_base = _is_base_selector(scope.selector) and not scope.at_stack
        roles = {name: classify_role(name) for name in values}
        surfaces: Dict[str, RGBA] = {}
        for name, role in sorted(roles.items()):
            if role != "surface":
                continue
            rgba, reason = parse_color(values[name], values)
            if rgba is None:
                continue
            if rgba[3] < 1.0:
                continue
            surfaces[name] = rgba
        text_tokens = sorted(n for n, r in roles.items() if r in ("primary", "muted"))
        paired_fg = sorted(n for n, r in roles.items() if r == "paired_fg")
        scope_pairs = 0

        for name in text_tokens:
            rgba, reason = parse_color(values[name], values)
            line = lines.get(name, base_lines.get(name, 0))
            prov = provenance.get(name, "inherited")
            if rgba is None:
                code = {
                    "undefined_token": "E2_undefined_token",
                    "cyclic_var_reference": "E3_cyclic_var_reference",
                }.get(reason, "E4_unresolvable_color")
                entry = {
                    "code": code,
                    "level": "error",
                    "source": source,
                    "scope": scope.label,
                    "token": name,
                    "role": roles[name],
                    "surface": None,
                    "ratio": None,
                    "floor": AA_FLOOR,
                    "line": line,
                    "provenance": prov,
                    "reason": reason,
                    "note": "token never resolves to a judged colour; not a pass",
                }
                findings.append(entry)
                unresolved.append(
                    {
                        "source": source,
                        "scope": scope.label,
                        "token": name,
                        "reason": reason,
                        "value": values[name],
                    }
                )
                continue
            if not surfaces:
                continue
            measured_tokens += 1
            worst_ratio: Optional[float] = None
            worst_surface = ""
            for sname, srgba in sorted(surfaces.items()):
                if rgba[3] < 1.0:
                    fg = composite_over(rgba, srgba)
                else:
                    fg = rgba
                ratio = contrast_ratio(fg[:3], srgba[:3])
                scope_pairs += 1
                pair_count += 1
                if worst_ratio is None or ratio < worst_ratio:
                    worst_ratio = ratio
                    worst_surface = sname
            assert worst_ratio is not None
            if worst_ratio < AA_FLOOR:
                findings.append(
                    {
                        "code": "E1_pair_below_aa",
                        "level": "error",
                        "source": source,
                        "scope": scope.label,
                        "token": name,
                        "role": roles[name],
                        "surface": worst_surface,
                        "ratio": round(worst_ratio, 4),
                        "floor": AA_FLOOR,
                        "line": line,
                        "provenance": prov,
                        "reason": "worst opaque surface of this scope",
                        "note": "SC 1.4.3; compared unrounded",
                    }
                )
            elif worst_ratio < AAA_FLOOR:
                findings.append(
                    {
                        "code": "A1_aa_not_aaa",
                        "level": "advisory",
                        "source": source,
                        "scope": scope.label,
                        "token": name,
                        "role": roles[name],
                        "surface": worst_surface,
                        "ratio": round(worst_ratio, 4),
                        "floor": AAA_FLOOR,
                        "line": line,
                        "provenance": prov,
                        "reason": "meets AA, not AAA",
                        "note": "",
                    }
                )
            if prov == "inherited" and not is_base:
                findings.append(
                    {
                        "code": "A2_inherited_only",
                        "level": "advisory",
                        "source": source,
                        "scope": scope.label,
                        "token": name,
                        "role": roles[name],
                        "surface": worst_surface,
                        "ratio": round(worst_ratio, 4),
                        "floor": AA_FLOOR,
                        "line": line,
                        "provenance": prov,
                        "reason": "not declared in this scope; inherits another palette's value",
                        "note": "",
                    }
                )

        if text_tokens and not surfaces:
            findings.append(
                {
                    "code": "A3_no_opaque_surface",
                    "level": "advisory",
                    "source": source,
                    "scope": scope.label,
                    "token": None,
                    "role": None,
                    "surface": None,
                    "ratio": None,
                    "floor": AA_FLOOR,
                    "line": 0,
                    "provenance": None,
                    "reason": "text tokens present, no opaque surface to pair against",
                    "note": "nothing measured; not a pass",
                }
            )
        for name in paired_fg:
            pline = lines.get(name, base_lines.get(name, 0))
            pprov = provenance.get(name, "inherited")
            backdrop = _backdrop_for(name, values)
            prgba, preason = parse_color(values[name], values)
            brgba = None
            if backdrop is not None:
                brgba, _ = parse_color(values[backdrop], values)
                if brgba is not None and brgba[3] < 1.0:
                    brgba = None
            if prgba is None or brgba is None:
                findings.append(
                    {
                        "code": "A4_paired_fg_unmeasured",
                        "level": "advisory",
                        "source": source,
                        "scope": scope.label,
                        "token": name,
                        "role": "paired_fg",
                        "surface": backdrop,
                        "ratio": None,
                        "floor": AA_FLOOR,
                        "line": pline,
                        "provenance": pprov,
                        "reason": (
                            "no backdrop token named by this ink; needs a usage-site check"
                            if backdrop is None
                            else f"ink or backdrop unresolvable ({preason})"
                        ),
                        "note": "",
                    }
                )
                continue
            fg = composite_over(prgba, brgba) if prgba[3] < 1.0 else prgba
            pratio = contrast_ratio(fg[:3], brgba[:3])
            scope_pairs += 1
            pair_count += 1
            below = pratio < AA_FLOOR
            findings.append(
                {
                    "code": "E5_paired_fg_below_aa" if below else "A5_paired_fg_ok",
                    "level": "error" if below else "advisory",
                    "source": source,
                    "scope": scope.label,
                    "token": name,
                    "role": "paired_fg",
                    "surface": backdrop,
                    "ratio": round(pratio, 4),
                    "floor": AA_FLOOR,
                    "line": pline,
                    "provenance": pprov,
                    "reason": "ink against the backdrop token its own name names",
                    "note": "SC 1.4.3; compared unrounded",
                }
            )

        scope_reports.append(
            {
                "scope": scope.label,
                "selector": scope.selector,
                "at_stack": list(scope.at_stack),
                "is_base": is_base,
                "declared": len(scope.declared),
                "effective": len(values),
                "text_tokens": text_tokens,
                "surfaces": sorted(surfaces),
                "pairs": scope_pairs,
            }
        )

    findings.sort(
        key=lambda f: (
            str(f["source"]),
            str(f["scope"]),
            str(f["code"]),
            str(f["token"]),
            str(f["surface"]),
        )
    )
    unresolved.sort(key=lambda u: (u["source"], u["scope"], u["token"]))
    errors = sum(1 for f in findings if f["level"] == "error")
    advisories = sum(1 for f in findings if f["level"] == "advisory")
    return {
        "schema": SCHEMA,
        "source": source,
        "scopes": scope_reports,
        "findings": findings,
        "unresolved": unresolved,
        "census": {
            "scopes": len(scope_reports),
            "tokens_declared": sum(int(s["declared"]) for s in scope_reports),
            "text_tokens": sum(len(s["text_tokens"]) for s in scope_reports),
            "text_tokens_measured": measured_tokens,
            "pairs": pair_count,
            "errors": errors,
            "advisories": advisories,
            "unresolved": len(unresolved),
        },
    }


def audit_files(paths: Sequence[Path]) -> Dict[str, Any]:
    """Audit explicit stylesheet paths, merged into one report."""
    if not paths:
        raise ContrastLaw("audit_files needs at least one path")
    reports = []
    for path in paths:
        p = Path(path)
        if p.suffix.lower() != ".css":
            raise ContrastLaw(f"not a .css file: {p}")
        reports.append(audit_text(p.read_text(encoding="utf-8"), str(p)))
    return _merge(reports)


def audit_root(root: Path) -> Dict[str, Any]:
    """Audit every ``*.css`` under ``root`` (sorted, deterministic)."""
    base = Path(root)
    if not base.is_dir():
        raise ContrastLaw(f"not a directory: {base}")
    paths = sorted(p for p in base.rglob("*.css") if p.is_file())
    if not paths:
        raise ContrastLaw(f"no .css files under {base}")
    return audit_files(paths)


def _merge(reports: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    if len(reports) == 1:
        return reports[0]
    scopes: List[Any] = []
    findings: List[Any] = []
    unresolved: List[Any] = []
    census = {
        "scopes": 0,
        "tokens_declared": 0,
        "text_tokens": 0,
        "text_tokens_measured": 0,
        "pairs": 0,
        "errors": 0,
        "advisories": 0,
        "unresolved": 0,
    }
    for report in reports:
        scopes.extend(report["scopes"])  # type: ignore[arg-type]
        findings.extend(report["findings"])  # type: ignore[arg-type]
        unresolved.extend(report["unresolved"])  # type: ignore[arg-type]
        for key in census:
            census[key] += int(report["census"][key])  # type: ignore[index]
    findings.sort(  # type: ignore[union-attr]
        key=lambda f: (
            str(f["source"]),
            str(f["scope"]),
            str(f["code"]),
            str(f["token"]),
            str(f["surface"]),
        )
    )
    return {
        "schema": SCHEMA,
        "source": f"{len(reports)} files",
        "scopes": scopes,
        "findings": findings,
        "unresolved": unresolved,
        "census": census,
    }


def format_findings(report: Dict[str, Any]) -> str:
    """Deterministic text receipt. Same report in, same bytes out."""
    census = report["census"]  # type: ignore[index]
    lines = [
        f"schema: {report['schema']}",
        f"source: {report['source']}",
        "scopes: {scopes}  text tokens: {text_tokens} (measured {text_tokens_measured})"
        "  pairs: {pairs}  errors: {errors}  advisories: {advisories}"
        "  unresolved: {unresolved}".format(**census),  # type: ignore[arg-type]
    ]
    findings = report["findings"]  # type: ignore[index]
    if not findings:
        lines.append("no findings")
        return "\n".join(lines)
    for f in findings:  # type: ignore[union-attr]
        ratio = "—" if f["ratio"] is None else f"{f['ratio']:.2f}"
        lines.append(
            "{level:8} {code:24} {source}:{line} [{scope}] {token} on {surface} = {ratio}"
            " ({reason})".format(
                level=f["level"],
                code=f["code"],
                source=f["source"],
                line=f["line"],
                scope=f["scope"],
                token=f["token"] or "—",
                surface=f["surface"] or "—",
                ratio=ratio,
                reason=f["reason"],
            )
        )
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mm2_contrast_pair_chk",
        description="scope-complete theme colour-pair WCAG AA audit (read-only)",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--root", type=Path, help="directory scanned for *.css")
    group.add_argument("--css", type=Path, action="append", help="explicit .css file")
    parser.add_argument("--json", action="store_true", help="payload to stdout")
    args = parser.parse_args(argv)
    try:
        report = audit_root(args.root) if args.root else audit_files(args.css or [])
    except ContrastLaw as exc:
        print(f"mm2_contrast_pair_chk: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"mm2_contrast_pair_chk: io fault: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(format_findings(report))
    return 1 if report["census"]["errors"] else 0  # type: ignore[index]


if __name__ == "__main__":
    raise SystemExit(main())
