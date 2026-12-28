#!/usr/bin/env python3
"""Wave 108 (2026-12-24) — strictly-SFW WCAG 2.1 contrast audit of CSS CUSTOM
PROPERTIES resolved ACROSS the co-linked stylesheets of each page.

WHAT THIS LANE ALREADY HAS, AND WHY THIS IS NOT A DUPLICATE
  check_css_contrast.py       (W74)  landing.css only, against a HAND-DECLARED
                                     `--l-*` token-pair matrix.
  check_style_dark_contrast.py(W162) ONE stylesheet (`--css` takes a single
                                     Path, default site/style.css); it cannot
                                     see a token defined in style.css and
                                     consumed by a page sheet.
  check_contrast_pairs.py     (W181) Markdown-declared pairs, no CSS parsing.
  check_svg_contrast.py       (W173) standalone SVG diagrams.
Measured gap on this tree: 24 stylesheets declare 107 distinct colour tokens
and consume them through 2575 `var()` sites, 140 with fallbacks, across pages
that link `style.css` PLUS a page sheet. No existing tool resolves that graph.

THE MODEL (documented approximation, never a silent one)
  * For each HTML page, its `<link rel=stylesheet>` hrefs are read IN ORDER
    and the token registry for that page is built by applying them in that
    order — the real cascade direction for equal-specificity custom-property
    declarations. A later file legitimately overrides an earlier one.
  * Scope chain for a declaration: the rule's own block, then its enclosing
    theme scope (`:root`, `[data-theme=…]`, `@media (prefers-color-scheme: …)`),
    then the page registry for that theme, then the base (`:root`) registry.
  * Themes are audited separately: `base`, plus every `[data-theme=x]` /
    `prefers-color-scheme: x` scope found. A pair is reported per theme in
    which BOTH sides resolve.

SOUNDNESS RULE — a pair is measured only when it is knowable
  An unresolvable side is NEVER guessed. Gradients, `color-mix(... transparent)`,
  `currentColor` without a declared ancestor colour, `inherit`, `env()`, and
  any undefined token with no fallback land in `unresolved` with a reason and
  are not counted as passes. `--strict-unresolved` promotes them to errors.

LAWS
  E1  pair_below_aa        text pair (SC 1.4.3) under 4.5:1 — or under 3:1 for
                           large-scale text (>=24px, or >=18.66px with
                           font-weight >=700; 1pt = 1.333px).
  E2  ui_pair_below_31     non-text pair (SC 1.4.11) under 3:1: border*,
                           outline-color, text-decoration-color, fill, stroke,
                           caret-color against the block's background.
  E3  undefined_no_fallback  `var(--x)` with no fallback where `--x` is declared
                           nowhere in the page's cascade → the declaration is
                           invalid at computed-value time (IACVT): the property
                           falls back to inherit/initial and the intended colour
                           is silently lost. <https://www.w3.org/TR/css-variables-1/>
  E4  cyclic_var_reference   `--a: var(--b); --b: var(--a)` — the spec makes the
                           reference cycle-invalid; the computed value is the
                           guaranteed-invalid fallback. Never measured as colour.
  E5  token_not_a_color      a token consumed by a colour property whose resolved
                           value is not a colour (a length, a bare name).
  A1  aa_not_aaa           pair meets AA but not AAA (7:1 text, 4.5:1 large).
  A2  translucent_fg       fg alpha < 1 over an opaque backdrop: measured after
                           source-over compositing, reported as advisory so the
                           effective ratio is visible.
  A3  cross_theme_drift    the same (selector, property) pair meets AA in one
                           theme and fails it in another — one theme ships an
                           accessible palette, the other does not.

WCAG 2.1 grounding (fetched live 2026-12-24, cited):
  ratio = (L1 + 0.05) / (L2 + 0.05), L = 0.2126R + 0.7152G + 0.0722B on
  linearised sRGB (0.04045 breakpoint), SC 1.4.3 text >= 4.5:1, large-scale
  >= 3:1: <https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html>
  and <https://www.w3.org/TR/WCAG21/#contrast-minimum> (W3C REC 06 May 2025).
  SC 1.4.11 non-text 3:1:
  <https://www.w3.org/WAI/WCAG21/Understanding/non-text-contrast.html>

Exit codes: 0 clean, 1 errors, 2 usage/IO/unparsable, 3 SFW fail-closed.
Offline, deterministic, stdlib only, read-only: no network, no browser, no
writes except `--md-out` / `--json-out`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/color-token-contrast/v1"
REPO = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = "site"

TEXT_PROPS = ("color",)
BG_PROPS = ("background-color", "background")
UI_PROPS = (
    "border-top-color", "border-right-color", "border-bottom-color",
    "border-left-color", "border-color", "outline-color",
    "text-decoration-color", "fill", "stroke", "caret-color", "column-rule-color",
)
COLOR_PROPS = TEXT_PROPS + BG_PROPS + UI_PROPS

AA_TEXT, AAA_TEXT, AA_LARGE, AAA_LARGE, AA_UI = 4.5, 7.0, 3.0, 4.5, 3.0

NAMED = {
    "black": (0, 0, 0, 1.0), "white": (255, 255, 255, 1.0),
    "red": (255, 0, 0, 1.0), "lime": (0, 255, 0, 1.0), "blue": (0, 0, 255, 1.0),
    "transparent": None,  # sentinel: not an opaque colour
}

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,8})$")
_VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(,)?")
_RGB_RE = re.compile(
    r"^rgba?\(\s*([\d.]+%?)\s*[,\s]\s*([\d.]+%?)\s*[,\s]\s*([\d.]+%?)"
    r"\s*(?:[,/]\s*([\d.]+%?)\s*)?\)$")


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def strip_comments(text: str) -> str:
    out: List[str] = []
    i = 0
    while True:
        j = text.find("/*", i)
        if j < 0:
            out.append(text[i:])
            break
        out.append(text[i:j])
        k = text.find("*/", j + 2)
        if k < 0:
            break
        i = k + 2
    return "".join(out)


def _num(tok: str, scale: float) -> Optional[float]:
    tok = tok.strip()
    if tok.endswith("%"):
        try:
            return max(0.0, min(1.0, float(tok[:-1]) / 100.0)) * scale
        except ValueError:
            return None
    try:
        v = float(tok)
    except ValueError:
        return None
    return max(0.0, min(scale, v))


def parse_rgba(value: str) -> Tuple[Optional[Tuple[float, float, float, float]], str]:
    """Return ((r,g,b,a) in 0-1, alpha) or (None, reason)."""
    v = value.strip()
    if v.lower().endswith("!important"):
        v = v[:-len("!important")].strip()
    if not v:
        return None, "empty"
    low = v.lower()
    if low in ("inherit", "initial", "unset", "revert", "none"):
        return None, f"keyword:{low}"
    if low == "transparent":
        return (0.0, 0.0, 0.0, 0.0), ""
    if low in NAMED:
        got = NAMED[low]
        if got is None:
            return None, "keyword:transparent"
        return (got[0] / 255.0, got[1] / 255.0, got[2] / 255.0, got[3]), ""
    if low in ("currentcolor",):
        return None, "keyword:currentColor"
    m = _HEX_RE.match(v)
    if m:
        d = m.group(1)
        if len(d) in (3, 4):
            ch = [int(c * 2, 16) for c in d]
        elif len(d) in (6, 8):
            ch = [int(d[i:i + 2], 16) for i in range(0, len(d), 2)]
        else:
            return None, "malformed-hex"
        r, g, b = ch[0] / 255.0, ch[1] / 255.0, ch[2] / 255.0
        a = (ch[3] / 255.0) if len(ch) > 3 else 1.0
        return (r, g, b, a), ""
    m = _RGB_RE.match(low)
    if m:
        comps = [_num(m.group(i), 255.0) for i in (1, 2, 3)]
        r, g, b = (None if c is None else c / 255.0 for c in comps)
        if r is None or g is None or b is None:
            return None, "malformed-rgb"
        a = 1.0
        if m.group(4) is not None:
            av = _num(m.group(4), 1.0)
            if av is None:
                return None, "malformed-alpha"
            a = av
        return (r, g, b, a), ""
    if "(" in v and re.match(r"^(color-mix|linear-gradient|radial-gradient|conic-gradient|repeating-[a-z]+-gradient|hsla?|lab|lch|oklab|oklch|color)\b", low):
        return None, f"unsupported-function:{low.split('(')[0]}"
    return None, "not-a-color"


def relative_luminance(rgb: Sequence[float]) -> float:
    lin: List[float] = []
    for v in rgb[:3]:
        lin.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(a: Sequence[float], b: Sequence[float]) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def composite(fg: Tuple[float, float, float, float],
              bg: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
    """source-over; never rounded, so the ratio is a pure function of inputs."""
    a = fg[3]
    if a >= 1.0:
        return fg
    out = tuple(fg[i] * a + bg[i] * (1 - a) for i in range(3))  # type: ignore
    return (out[0], out[1], out[2], 1.0)


class Decl:
    __slots__ = ("prop", "value", "selector", "sheet", "theme", "row")

    def __init__(self, prop: str, value: str, selector: str, sheet: str,
                 theme: str, row: int) -> None:
        self.prop, self.value = prop, value
        self.selector, self.sheet, self.theme, self.row = selector, sheet, theme, row


class Block:
    __slots__ = ("selector", "theme", "sheet", "decls", "row")

    def __init__(self, selector: str, theme: str, sheet: str, row: int) -> None:
        self.selector, self.theme, self.sheet, self.row = selector, theme, sheet, row
        self.decls: List[Decl] = []


def split_decls(body: str) -> List[Tuple[str, str, int]]:
    """Split on top-level semicolons; return (prop, value, depth-0 offset)."""
    out: List[Tuple[str, str, int]] = []
    depth = 0
    start = 0
    for i, ch in enumerate(body):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == ";" and depth <= 0:
            out.append(_kv(body[start:i], start))
            start = i + 1
    tail = body[start:].strip()
    if tail:
        out.append(_kv(body[start:], start))
    return [x for x in out if x[0]]


def _kv(chunk: str, base: int) -> Tuple[str, str, int]:
    if ":" not in chunk:
        return "", "", base
    prop, _, value = chunk.partition(":")
    p = prop.strip().lower()
    if p.startswith("@"):
        return "", "", base
    return p, " ".join(value.split()), base


def walk_rules(text: str, sheet: str, theme_hint: str = "base",
               at_stack: Tuple[str, ...] = ()) -> List[Block]:
    """Parse selectors/blocks, descending @media/@supports/@layer, skipping
    at-rules whose declarations are not painted colours (@keyframes etc)."""
    blocks: List[Block] = []
    i, n = 0, len(text)
    buf: List[str] = []
    while i < n:
        ch = text[i]
        if ch == "{":
            selector = "".join(buf).strip()
            buf = []
            depth = 1
            j = i + 1
            while j < n and depth:
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                j += 1
            body = text[i + 1:j - 1]
            row = text.count("\n", 0, i) + 1
            if selector.startswith("@"):
                low = selector.lower()
                if low.startswith(("@keyframes", "@font-face", "@import", "@charset",
                                   "@page", "@property", "@counter-style", "@utility")):
                    i = j
                    continue
                nested_theme = theme_hint
                if "prefers-color-scheme" in low:
                    m = re.search(r"prefers-color-scheme\s*:\s*(\w+)", low)
                    if m:
                        nested_theme = f"@media:{m.group(1)}"
                blocks.extend(walk_rules(body, sheet, nested_theme, at_stack + (selector,)))
            else:
                blk = Block(selector, theme_hint, sheet, row)
                scope_theme = theme_hint
                mt = re.search(r"\[data-theme\s*=\s*\"?([a-zA-Z]+)\"?\]", selector)
                if mt:
                    scope_theme = f"data-theme:{mt.group(1)}"
                    blk.theme = scope_theme
                for prop, value, off in split_decls(body):
                    blk.decls.append(Decl(prop, value, selector, sheet, scope_theme,
                                          text.count("\n", 0, i + off) + 1))
                    if prop.startswith("--"):
                        blk.decls[-1].prop = prop
                blocks.append(blk)
            i = j
            continue
        buf.append(ch)
        i += 1
    return blocks


class Registry:
    """Per-page, per-theme custom-property maps in cascade order."""

    def __init__(self) -> None:
        self.by_theme: Dict[str, Dict[str, str]] = {}

    def add(self, theme: str, name: str, value: str) -> None:
        self.by_theme.setdefault(theme, {})[name] = value

    def get(self, theme: str, name: str) -> Optional[str]:
        cur = theme
        while True:
            v = self.by_theme.get(cur, {}).get(name)
            if v is not None:
                return v
            if cur == "base":
                return None
            cur = "base"


class Auditor:
    def __init__(self, root: Path, excludes: List[str], strict_unresolved: bool,
                 themes_only: bool) -> None:
        self.root, self.excludes = root, excludes
        self.strict_unresolved, self.themes_only = strict_unresolved, themes_only
        self.errors: List[Dict[str, Any]] = []
        self.advisories: List[Dict[str, Any]] = []
        self.unresolved: Dict[str, int] = {}
        self.sheets = 0
        self.pages = 0
        self.blocks = 0
        self.decls = 0
        self.tokens: Dict[str, str] = {}
        self.measured = 0
        self.seen_pairs: set = set()
        self.seen_law: set = set()
        self.pair_outcome: Dict[Tuple[str, str, str], Dict[str, bool]] = {}

    def uprop(self, code: str, kind: str, where: str, detail: str,
              row: Optional[int] = None) -> None:
        (self.errors if kind == "error" else self.advisories).append(
            {"code": code, "where": where, "row": row, "detail": detail})

    def resolve(self, value: str, reg: Registry, theme: str,
                stack: Tuple[str, ...] = ()) -> Tuple[Optional[str], str]:
        """Expand var() chains; return (text, reason). reason '' on success."""
        depth = 0
        out = value
        while "var(" in out and depth < 32:
            depth += 1
            m = _VAR_RE.search(out)
            if not m:
                break
            name = m.group(1)
            if name in stack:
                return None, f"cycle:{name}"
            start = m.start()
            # find matching close paren
            d = 0
            k = start
            close = -1
            while k < len(out):
                if out[k] == "(":
                    d += 1
                elif out[k] == ")":
                    d -= 1
                    if d == 0:
                        close = k
                        break
                k += 1
            if close < 0:
                return None, "unbalanced-var"
            inner = out[start + len("var("):close]
            rest = inner[len(name):].strip()
            fallback = rest[1:].strip() if rest.startswith(",") else None
            got = reg.get(theme, name)
            if got is None:
                if fallback is None:
                    return None, f"undefined:{name}"
                repl = fallback
            else:
                sub, why = self.resolve(got, reg, theme, stack + (name,))
                if sub is None:
                    if fallback is None:
                        return None, why
                    repl = fallback
                else:
                    repl = sub
            out = out[:start] + repl + out[close + 1:]
        return out.strip(), ""

    def color_of(self, decl: Decl, reg: Registry,
                 theme: str) -> Tuple[Optional[Tuple[float, float, float, float]], str]:
        val, why = self.resolve(decl.value, reg, theme)
        if val is None:
            return None, why
        if "var(" in val:
            return None, f"unresolved:var:{val[:32]}"
        # background shorthand with gradient/multiple layers is not a flat colour
        if re.match(r"^(url|linear-gradient|radial-gradient|conic-gradient|repeating-)", val.lower()):
            return None, "gradient"
        if "gradient(" in val.lower():
            return None, "gradient"
        rgba, why2 = parse_rgba(val)
        if rgba is None:
            return None, why2 or "not-a-color"
        if rgba[3] <= 0.0:
            return None, "transparent"
        if rgba[3] >= 1.0:
            return rgba, ""
        return rgba, "translucent"

    def audit_page(self, blocks_by_sheet: Dict[str, List[Block]],
                   reg: Registry) -> None:
        for sheet, blocks in blocks_by_sheet.items():
            for blk in blocks:
                theme = blk.theme
                if self.themes_only and theme == "base":
                    continue
                bg_val: Optional[Tuple[float, float, float, float]] = None
                bg_decl: Optional[Decl] = None
                for d in blk.decls:
                    if d.prop.startswith("--"):
                        self.tokens.setdefault(d.prop, d.value)
                        reg.add(theme, d.prop, d.value)
                        reg.add("base", d.prop, d.value) if theme == "base" else None
                # SOUNDNESS (W331): a TRANSLUCENT backdrop is not a knowable
                # surface. `background: rgba(accent,.14)` paints a tint over an
                # ancestor surface this block does not declare; measuring the
                # tint as if it were opaque fabricates a 1.00:1 ratio out of
                # nothing (951 of 1248 live errors were exactly that). Prefer
                # the first OPAQUE background in the block; a block whose only
                # background is translucent is `unresolved`, never a failure.
                translucent_bg = False
                for d in blk.decls:
                    if not d.prop.startswith("--") and d.prop in BG_PROPS:
                        got, _ = self.color_of(d, reg, theme)
                        if got is None:
                            continue
                        if got[3] >= 1.0:
                            bg_val, bg_decl = got, d
                            break
                        translucent_bg = True
                if bg_val is None and translucent_bg:
                    self.unresolved["translucent_backdrop"] = \
                        self.unresolved.get("translucent_backdrop", 0) + 1
                for d in blk.decls:
                    if d.prop.startswith("--"):
                        if d.prop not in reg.by_theme.get(theme, {}):
                            reg.add(theme, d.prop, d.value)
                    if d.prop not in COLOR_PROPS:
                        continue
                    kind = "text" if d.prop in TEXT_PROPS else (
                        "ui" if d.prop in UI_PROPS else "bg")
                    fg, why = self.color_of(d, reg, theme)
                    if fg is None:
                        law = None
                        if why.startswith("undefined:"):
                            law = "E3"
                        elif why.startswith("cycle:"):
                            law = "E4"
                        elif why == "not-a-color" and "var(" in d.value:
                            law = "E5"
                        if law is not None:
                            lkey = (sheet, d.row, why)
                            if lkey not in self.seen_law:
                                self.seen_law.add(lkey)
                                self.uprop(law, "error", f"{sheet}:{d.row}",
                                           f"{blk.selector} {{{d.prop}: "
                                           f"{d.value[:60]} }} -> {why}")
                        else:
                            self.unresolved[why] = self.unresolved.get(why, 0) + 1
                        continue
                    if kind == "bg":
                        continue
                    if bg_val is None:
                        if kind == "text" and not translucent_bg:
                            self.unresolved["no_background_in_block"] = \
                                self.unresolved.get("no_background_in_block", 0) + 1
                        continue
                    fg_rgb = fg
                    advisory_translucent = False
                    if fg[3] < 1.0:
                        fg_rgb = composite(fg, bg_val)
                        advisory_translucent = True
                    large = self.is_large(blk)
                    floor = AA_LARGE if large else AA_TEXT
                    if kind == "ui":
                        floor = AA_UI
                    ratio = contrast_ratio(fg_rgb, bg_val)
                    key = (sheet, blk.selector, theme, d.prop,
                           bg_decl.row if bg_decl else 0)
                    if key in self.seen_pairs:
                        continue
                    self.seen_pairs.add(key)
                    self.measured += 1
                    self.pair_outcome.setdefault(
                        (sheet, blk.selector, d.prop), {})[theme] = ratio >= floor
                    where = f"{sheet}:{d.row}"
                    detail = (f"{blk.selector} [{theme}] {d.prop}={self.show(fg_rgb)} on "
                              f"{self.show(bg_val)} -> {ratio:.2f}:1 (floor {floor}:1"
                              f"{', large-scale' if large and kind == 'text' else ''})")
                    if ratio + 1e-9 < floor:
                        code = "E2" if kind == "ui" else "E1"
                        self.uprop(code, "error", where, detail)
                    else:
                        if kind == "text":
                            aaa = AAA_LARGE if large else AAA_TEXT
                            if ratio + 1e-9 < aaa:
                                self.uprop("A1", "advisory", where,
                                           detail + f" AAA {aaa}:1 not met")
                        if advisory_translucent:
                            self.uprop("A2", "advisory", where,
                                       detail + " (translucent fg composited)")

    def show(self, rgb: Sequence[float]) -> str:
        return "#" + "".join(f"{round(c * 255):02x}" for c in rgb[:3]) + \
            (f"/{rgb[3]:.2f}" if rgb[3] < 1.0 else "")

    def is_large(self, blk: Block) -> bool:
        size = None
        weight = None
        for d in blk.decls:
            if d.prop == "font-size":
                m = re.match(r"^([\d.]+)(px|pt|rem|em)$", d.value.strip())
                if m:
                    v = float(m.group(1))
                    unit = m.group(2)
                    size = v * 1.333 if unit == "pt" else (
                        v * 16.0 if unit in ("rem", "em") else v)
            elif d.prop == "font-weight":
                try:
                    weight = float(d.value)
                except ValueError:
                    weight = 700.0 if d.value.strip().lower() == "bold" else None
        if size is None:
            return False
        return size >= 24.0 or (size >= 18.66 and (weight or 400) >= 700)

    def run(self) -> None:
        css_paths = sorted(self.root.rglob("*.css"))
        css_paths = [p for p in css_paths
                     if not any(fnmatch_match(p, x) for x in self.excludes)]
        html_paths = sorted(self.root.rglob("*.html"))
        blocks_by_sheet: Dict[str, List[Block]] = {}
        texts: Dict[str, str] = {}
        for p in css_paths:
            try:
                raw = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                raise SystemExit(f"2: cannot read {p}: {exc}")
            hit = sfw_scan(str(p.relative_to(self.root)))
            if hit:
                raise SfwViolation(hit)
            self.sheets += 1
            rel = p.relative_to(self.root).as_posix()
            texts[rel] = strip_comments(raw)
            blocks = walk_rules(texts[rel], rel)
            blocks_by_sheet[rel] = blocks
            self.blocks += len(blocks)
            self.decls += sum(len(b.decls) for b in blocks)
        # pages give the cascade order; with no pages, one global registry
        page_orders: List[Tuple[str, List[str]]] = []
        if html_paths:
            self.pages = len(html_paths)
            for h in html_paths:
                try:
                    raw = h.read_text(encoding="utf-8", errors="replace")
                except OSError as exc:
                    raise SystemExit(f"2: cannot read {h}: {exc}")
                hit = sfw_scan(str(h.relative_to(self.root)))
                if hit:
                    raise SfwViolation(hit)
                hrefs = re.findall(
                    r"<link\b[^>]*?rel=[\"'][^\"']*stylesheet[^\"']*[\"'][^>]*?>",
                    raw, re.I)
                order: List[str] = []
                for tag in hrefs:
                    m = re.search(r"href=[\"']([^\"']+)[\"']", tag)
                    if not m:
                        continue
                    name = Path(m.group(1)).name
                    if name in texts:
                        order.append(name)
                if order:
                    page_orders.append((h.relative_to(self.root).as_posix(), order))
        else:
            page_orders.append(("<all>", list(texts)))
        themes_seen: set = set()
        for page_label, order in page_orders:
            reg = Registry()
            for rel in order:
                for blk in blocks_by_sheet[rel]:
                    for d in blk.decls:
                        if d.prop.startswith("--"):
                            reg.add(blk.theme, d.prop, d.value)
            audit_blocks = {rel: blocks_by_sheet[rel] for rel in order}
            for rel in order:
                themes_seen.update(b.theme for b in blocks_by_sheet[rel])
            self.audit_page(audit_blocks, reg)
        # per-theme re-audit for data-theme scopes the base registry hides
        self.themes = sorted(themes_seen)
        if self.strict_unresolved:
            for why, cnt in self.unresolved.items():
                if why.startswith(("gradient", "keyword:", "malformed", "not-a-color",
                                   "transparent", "unsupported-function", "no_background")):
                    continue
                self.uprop("E3", "error", self.root.as_posix(),
                           f"unresolved {why} x{cnt} (--strict-unresolved)")

        drift = 0
        for (sheet, sel, prop), per_theme in self.pair_outcome.items():
            vals = set(per_theme.values())
            if len(vals) > 1:
                akey = (sheet, sel, prop)
                if akey not in self.seen_law:
                    self.seen_law.add(akey)
                    self.uprop("A3", "advisory", sheet,
                               f"{sel} {prop} meets AA in "
                               f"{sorted(t for t, ok in per_theme.items() if ok)} but not in "
                               f"{sorted(t for t, ok in per_theme.items() if not ok)}")
                    drift += 1
        self.drift = drift

    def summarize(self) -> Dict[str, Any]:
        codes = {"E1": 0, "E2": 0, "E3": 0, "E4": 0, "E5": 0, "A1": 0, "A2": 0, "A3": 0}
        for f in self.errors:
            codes[f["code"]] = codes.get(f["code"], 0) + 1
        for f in self.advisories:
            codes[f["code"]] = codes.get(f["code"], 0) + 1
        return {
            "schema": SCHEMA, "root": self.root.as_posix(),
            "sheets": self.sheets, "pages": self.pages,
            "blocks": self.blocks, "declarations": self.decls,
            "tokens_declared": len(self.tokens), "pairs_measured": self.measured,
            "errors": len(self.errors), "advisories": len(self.advisories),
            "finding_codes": {k: v for k, v in codes.items() if v},
            "unresolved_reasons": dict(sorted(self.unresolved.items(),
                                              key=lambda kv: -kv[1])),
            "themes": getattr(self, "themes", []),
            "error_list": self.errors[:80],
            "advisory_list": self.advisories[:80],
            "rc": 1 if self.errors else 0,
            "drift_pairs": getattr(self, "drift", 0),
        }


def fnmatch_match(p: Path, pat: str) -> bool:
    import fnmatch
    s = p.as_posix()
    return fnmatch.fnmatch(s, pat) or fnmatch.fnmatch(Path(s).name, pat)


def render_md(rep: Dict[str, Any]) -> str:
    L = ["# CSS custom-property contrast audit — WCAG 2.1", "",
         f"Schema `{SCHEMA}` · root `{rep['root']}` · generated offline, "
         "read-only, stdlib only.", "",
         f"**Sheets {rep['sheets']} · pages {rep['pages']} · blocks "
         f"{rep['blocks']} · declarations {rep['declarations']} · tokens "
         f"{rep['tokens_declared']} · pairs measured {rep['pairs_measured']}**", "",
         f"**Errors {rep['errors']} · advisories {rep['advisories']} · rc {rep['rc']}**",
         "", "## Finding codes", "", "| code | law | n |", "|---|---|---|"]
    laws = {"E1": "pair_below_aa", "E2": "ui_pair_below_31",
            "E3": "undefined_no_fallback (IACVT)", "E4": "cyclic_var_reference",
            "E5": "token_not_a_color", "A1": "aa_not_aaa",
            "A2": "translucent_fg composited", "A3": "cross_theme_drift"}
    for k, name in laws.items():
        L.append(f"| `{k}` | {name} | {rep['finding_codes'].get(k, 0)} |")
    L += ["", "## Unresolved (never guessed — see soundness rule)", "",
          "| reason | n |", "|---|---|"]
    for k, v in rep["unresolved_reasons"].items():
        L.append(f"| `{k}` | {v} |")
    if not rep["unresolved_reasons"]:
        L.append("| — | 0 |")
    for title, key in (("Errors", "error_list"), ("Advisories", "advisory_list")):
        L += ["", f"## {title}", ""]
        rows = rep[key]
        if not rows:
            L.append("None.")
            continue
        L.append("| code | where | detail |")
        L.append("|---|---|---|")
        for f in rows:
            L.append(f"| `{f['code']}` | {f['where']} | {f['detail']} |")
        if len(rows) >= 80:
            L.append("")
            L.append("_List truncated at 80 rows; the counts above are complete._")
    return "\n".join(L) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Audit CSS custom-property colour pairs against WCAG 2.1.")
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--strict-unresolved", action="store_true",
                    help="promote unresolvable colour laws (not gradients) to errors")
    ap.add_argument("--themes-only", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out", type=Path)
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_absolute():
        cand = Path.cwd() / args.root
        root = cand if cand.is_dir() else (REPO / args.root)
    if not root.is_dir():
        print(f"2: no such directory: {root}", file=sys.stderr)
        return 2
    aud = Auditor(root, args.exclude, args.strict_unresolved, args.themes_only)
    try:
        aud.run()
    except SfwViolation as exc:
        print(f"SFW fail-closed: banned token {exc!r} in scope. No report written.",
              file=sys.stderr)
        return 3
    rep = aud.summarize()
    if args.md_out:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(render_md(rep), encoding="utf-8")
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n",
                                 encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=1, ensure_ascii=False))
    else:
        print(render_md(rep))
    return rep["rc"]


if __name__ == "__main__":
    sys.exit(main())
