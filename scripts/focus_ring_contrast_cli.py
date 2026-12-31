#!/usr/bin/env python3
"""focus_ring_contrast_cli — :focus-visible indicator geometry + contrast auditor.

Answers the question every contrast incumbent stops short of: does a rule that
matches a focus state actually PAINT an indicator, at what thickness, against
which surface, and at what contrast?

  W342 css_contrast_rule_site_sc_cli grades `outline-color` as a SC 1.4.11
  non-text pair. It never reads outline-WIDTH, outline-STYLE, outline-OFFSET,
  and never matches a :focus state (grep -c "outline-width|outline-style|
  outline-offset|focus" on it returns 0). On this repo it is also near-blind by
  construction: 118 of 119 outline declarations in site/*.css are the
  `outline:` SHORTHAND, and only 1 is the `outline-color` longhand W342 reads.

Laws:

  F1 indicator_removed        (error)    a focus rule sets outline to none/0 (or
                                       outline-style:none / outline-width:0) and
                                       declares no replacement indicator. WCAG
                                       F78: styling outlines so the indicator is
                                       removed fails SC 2.4.7 and 1.4.11.
  F2 perimeter_below_2px      (error)    the resolved outline width is under
                                       --min-width (default 2 CSS px). SC 2.4.13
                                       requires a 2 CSS px perimeter.
  F3 contrast_below_3         (error)    the ring colour against the surface it
                                       actually sits on is under 3:1 (SC 1.4.11,
                                       and SC 2.4.13's contrast change).
  A1 colour_unresolved        (advisory) the ring or its surface is not
                                       measurable; NO contrast claim is made.
  A2 no_indicator_declared    (advisory) a focus rule paints no outline at all,
                                       leaving the UA default indicator.
  A3 box_shadow_ring          (advisory) the ring is a box-shadow spread, not an
                                       outline: it is clipped by an ancestor
                                       overflow:hidden and is not offsettable.
  A4 low_alpha_replacement    (advisory) an outline was suppressed and replaced
                                       by a translucent ring whose alpha is under
                                       --min-alpha (default 0.5) — measured
                                       opaque it would pass, painted it will not.
  A5 auto_width_ungradeable   (advisory) outline-width:auto has no CSS px value,
                                       so no thickness claim is made.
  A6 canvas_assumed           (advisory) this file declares no unambiguous
                                       html/body background, so contrast was
                                       graded against --canvas.
  A7 ring_inside_element      (advisory) a zero or negative outline-offset puts
                                       the ring over the element's own background
                                       rather than the page canvas.

The surface a ring is measured against depends on outline-offset: a positive
offset lifts the ring off the element so it sits on the page canvas, while a
zero or negative offset leaves it against the element's own background. No
incumbent models this, and it changes the ratio by orders of magnitude.

Exit codes: 0 clean or advisory-only | 1 >=1 error (F1/F2/F3), or any finding
under --strict | 2 input law (bad path, bad extension, bad knob, vacuous run) |
3 boundary law (protected tree or raw RFC1918 literal in an argument; the path
is never echoed).

Stdlib only, offline, no clock, byte-deterministic.
Schema: l3-portfolio/focus-ring-contrast/v1
Sources:
  https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance
  https://www.w3.org/WAI/WCAG21/Understanding/focus-visible.html
  https://www.w3.org/WAI/WCAG21/Techniques/failures/F78
  https://www.w3.org/TR/css-ui-4/  (outline-width/style/offset, auto)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from bisect import bisect_right

TOOL = "focus_ring_contrast_cli"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/focus-ring-contrast/v1"
SOURCES = [
    "https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance",
    "https://www.w3.org/WAI/WCAG21/Understanding/focus-visible.html",
    "https://www.w3.org/WAI/WCAG21/Techniques/failures/F78",
    "https://www.w3.org/TR/css-ui-4/",
]

ERROR_LAWS = {"F1", "F2", "F3"}
ADVISORY_LAWS = {"A1", "A2", "A3", "A4", "A5", "A6", "A7"}

LAW_TEXT = {
    "F1": "indicator_removed — focus indicator suppressed with no replacement (F78)",
    "F2": "perimeter_below_2px — outline thinner than the 2 CSS px perimeter",
    "F3": "contrast_below_3 — ring against its own surface under 3:1",
    "A1": "colour_unresolved — ring or surface not measurable; no contrast claim",
    "A2": "no_indicator_declared — focus rule paints no outline; UA default remains",
    "A3": "box_shadow_ring — ring is a box-shadow spread, not an outline",
    "A4": "low_alpha_replacement — replacement ring alpha under --min-alpha",
    "A5": "auto_width_ungradeable — outline-width:auto has no px value",
    "A6": "canvas_assumed — graded against --canvas, not a declared page canvas",
    "A7": "ring_inside_element — non-positive outline-offset puts the ring on the "
          "element's own background",
}

PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "/mnt/backup")
LAN_IP = re.compile(
    r"\b(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})\b"
)

COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
STYLE_BLOCK = re.compile(r"<style\b[^>]*>(.*?)</style>", re.DOTALL | re.IGNORECASE)
DECL = re.compile(r"^\s*(--[A-Za-z0-9-]+|[a-zA-Z-][a-zA-Z0-9-]*)\s*:\s*(.+?)\s*$",
                  re.DOTALL)
VAR_REF = re.compile(r"^var\(\s*(--[\w-]+)\s*(?:,\s*(.+))?\)$", re.DOTALL)
VAR_ANY = re.compile(r"var\(\s*(--[\w-]+)")
TOKEN_DEF = re.compile(r"(--[A-Za-z0-9-]+)\s*:\s*([^;{}]+)")
LENGTH = re.compile(r"^(-?\d*\.?\d+)(px|rem|em|pt)?$", re.IGNORECASE)

FOCUS_STATE = re.compile(r":focus(?:-visible|-within)?\b", re.IGNORECASE)
OUTLINE_STYLES = {"none", "hidden", "solid", "dashed", "dotted", "double",
                  "groove", "ridge", "inset", "outset", "auto"}
SUPPRESSING_STYLES = {"none", "hidden"}
NAMED = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "lime": "#00ff00",
    "blue": "#0000ff", "yellow": "#ffff00", "cyan": "#00ffff",
    "magenta": "#ff00ff", "silver": "#c0c0c0", "gray": "#808080",
    "grey": "#808080", "maroon": "#800000", "olive": "#808000",
    "green": "#008000", "purple": "#800080", "teal": "#008080",
    "navy": "#000080", "orange": "#ffa500", "transparent": "#00000000",
}
HEX = re.compile(r"^#([0-9a-f]{3,8})$", re.IGNORECASE)
RGB_FN = re.compile(r"^rgba?\(([^)]*)\)$", re.IGNORECASE)
HSL_FN = re.compile(r"^hsla?\(([^)]*)\)$", re.IGNORECASE)


def die(msg: str, code: int = 2) -> int:
    print(f"{TOOL}: {msg}", file=sys.stderr)
    return code


def _clip(text: str, limit: int = 80) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "\u2026"


def strip_comments(text: str) -> str:
    return COMMENT.sub(lambda m: "\n" * m.group(0).count("\n")
                       + " " * (len(m.group(0)) - m.group(0).count("\n")), text)


def css_sources(paths: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for path in paths:
        try:
            raw = open(path, encoding="utf-8", errors="replace").read()
        except OSError as exc:
            raise SystemExit(die(f"unreadable input: {exc.strerror}"))
        if path.lower().endswith((".html", ".htm")):
            out[path] = "\n".join(STYLE_BLOCK.findall(raw))
        else:
            out[path] = raw
    return out


class Lines:
    def __init__(self, text: str) -> None:
        self._nl = [i for i, ch in enumerate(text) if ch == "\n"]

    def at(self, offset: int) -> int:
        return bisect_right(self._nl, offset - 1) + 1


def walk_rules(text: str):
    """yield (selector, scope, decls, line). @keyframes bodies are skipped."""
    lines = Lines(text)
    frames: list[dict] = []
    buf: list[str] = []
    quote = ""
    i, n = 0, len(text)
    start = 0

    def flush(frame: dict, raw: str, offset: int) -> None:
        m = DECL.match(raw)
        if m:
            frame["decls"].append((m.group(1).strip().lower(),
                                   m.group(2).strip(), lines.at(offset)))

    while i < n:
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == quote and text[i - 1:i] != "\\":
                quote = ""
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "{":
            prelude = "".join(buf).strip()
            kind = "at" if prelude.startswith("@") else "rule"
            frames.append({"kind": kind, "prelude": prelude, "decls": [],
                           "start": start,
                           "skip": (kind == "at" and "keyframes" in prelude.lower())
                           or any(f["skip"] for f in frames)})
            buf = []
            i += 1
            start = i
            continue
        if ch == "}":
            if frames:
                frame = frames.pop()
                if not frame["skip"]:
                    flush(frame, "".join(buf), start)
                    if frame["kind"] == "rule":
                        scope = tuple(f["prelude"] for f in frames
                                      if f["kind"] == "at")
                        nested = tuple(f["prelude"] for f in frames
                                       if f["kind"] == "rule")
                        sel = frame["prelude"]
                        if nested:
                            sel = " ".join(nested) + " " + sel
                        yield sel, scope, frame["decls"], lines.at(frame["start"])
            buf = []
            i += 1
            start = i
            continue
        if ch == ";":
            if frames and not frames[-1]["skip"]:
                flush(frames[-1], "".join(buf), start)
            buf = []
            i += 1
            start = i
            continue
        if not buf and ch in " \t\r\n":
            i += 1
            start = i
            continue
        buf.append(ch)
        i += 1


def load_tokens(text: str) -> dict[str, str | None]:
    """custom properties declared in ONE stylesheet.

    Scoped to a single file on purpose: a token table merged across stylesheets
    lets one page's `--accent` leak into another's, which fabricates contrast
    numbers. A name defined with two or more distinct values inside the same
    file (theme overrides such as `[data-theme=light]`) maps to None, meaning
    "ambiguous — no claim", never "last definition wins".
    """
    tokens: dict[str, str | None] = {}
    for m in TOKEN_DEF.finditer(strip_comments(text)):
        name, value = m.group(1), m.group(2).strip()
        if name in tokens and tokens[name] != value:
            tokens[name] = None
        else:
            tokens.setdefault(name, value)
    return tokens


def resolve_canvas(text: str, tokens: dict[str, str | None]):
    """(rgba, selector) of this file's page canvas, or (None, None).

    Only an UNAMBIGUOUS canvas is used. A rule counts only if its selector list
    contains a bare `html`, `body` or `:root`; `body.landing-page` paints one
    page, not the canvas. A stylesheet that gives html and body different
    colours, or sets a different colour under any media/container query (dark
    theme, print, a contained subtree), has more than one real canvas, so this
    returns none and the caller falls back to --canvas and says so (A6).
    Picking one theme's surface for every ring would grade a dark page against
    white and convict every correct ring on it.
    """
    found: list[tuple[tuple, str]] = []
    seen: set[str] = set()
    for selector, _scope, decls, _line in walk_rules(strip_comments(text)):
        parts = {p.strip().lower() for p in split_commas(selector)}
        if not parts & {"html", "body", ":root"}:
            continue
        table = {prop: value for prop, value, _ in decls}
        slot = table.get("background-color")
        if slot is None and "background" in table:
            slots = split_slots(table["background"])
            slot = slots[0] if slots else None
        if slot is None or slot.strip().lower() in ("none", "transparent"):
            continue
        colour = parse_color(slot, tokens)
        if colour is None:
            return None, None  # a canvas is painted but is not measurable
        key = f"{colour[0]:.4f},{colour[1]:.4f},{colour[2]:.4f},{colour[3]:.4f}"
        if key not in seen:
            seen.add(key)
            found.append((colour, selector))
    if len(found) == 1:
        return found[0]
    return None, None


def split_slots(value: str) -> list[str]:
    slots, depth, cur = [], 0, []
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch.isspace() and depth == 0:
            if cur:
                slots.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
    if cur:
        slots.append("".join(cur))
    return slots


# ---------------------------------------------------------------- colour

def _clamp01(x: float) -> float:
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def _hsl_to_rgb(h: float, s: float, l: float) -> tuple[float, float, float]:
    h = (h % 360.0) / 360.0
    if s == 0:
        return l, l, l

    def hue(p: float, q: float, t: float) -> float:
        if t < 0:
            t += 1
        if t > 1:
            t -= 1
        if t < 1 / 6:
            return p + (q - p) * 6 * t
        if t < 1 / 2:
            return q
        if t < 2 / 3:
            return p + (q - p) * (2 / 3 - t) * 6
        return p

    q = l * (1 + s) if l < 0.5 else l + s - l * s
    p = 2 * l - q
    return hue(p, q, h + 1 / 3), hue(p, q, h), hue(p, q, h - 1 / 3)


def parse_color(raw: str, tokens: dict[str, str],
                seen: frozenset[str] = frozenset()):
    """(r, g, b, a) floats in 0..1, or None when unmeasurable."""
    s = raw.strip()
    if not s:
        return None
    low = s.lower()
    if low in NAMED:
        s = NAMED[low]
        low = s.lower()
    if low in ("currentcolor", "inherit", "initial", "unset", "revert",
               "revert-layer"):
        return None
    m = HEX.match(s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) == 6:
            h += "ff"
        if len(h) != 8:
            return None
        try:
            return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0,
                    int(h[4:6], 16) / 255.0, int(h[6:8], 16) / 255.0)
        except ValueError:
            return None
    m = RGB_FN.match(s)
    if m:
        parts = [p.strip() for p in re.split(r"[,/]", m.group(1)) if p.strip()]
        if len(parts) not in (3, 4):
            return None
        try:
            rgb = []
            for p in parts[:3]:
                if p.endswith("%"):
                    rgb.append(_clamp01(float(p[:-1]) / 100.0))
                else:
                    rgb.append(_clamp01(float(p) / 255.0))
            a = 1.0
            if len(parts) == 4:
                a = _clamp01(float(parts[3][:-1]) / 100.0 if parts[3].endswith("%")
                             else float(parts[3]))
            return (rgb[0], rgb[1], rgb[2], a)
        except ValueError:
            return None
    m = HSL_FN.match(s)
    if m:
        parts = [p.strip() for p in re.split(r"[,/]", m.group(1)) if p.strip()]
        if len(parts) not in (3, 4):
            return None
        try:
            h = float(parts[0].removesuffix("deg"))
            sat = _clamp01(float(parts[1].removesuffix("%")) / 100.0)
            lig = _clamp01(float(parts[2].removesuffix("%")) / 100.0)
            a = 1.0
            if len(parts) == 4:
                a = _clamp01(float(parts[3][:-1]) / 100.0 if parts[3].endswith("%")
                             else float(parts[3]))
            r, g, b = _hsl_to_rgb(h, sat, lig)
            return (r, g, b, a)
        except ValueError:
            return None
    vm = VAR_REF.match(s)
    if vm:
        name, fallback = vm.group(1), vm.group(2)
        if name in tokens:
            if name in seen or tokens[name] is None:
                # a cycle, or a name this file defines with two different
                # values (a theme override): neither is a colour we can claim
                return None
            return parse_color(tokens[name], tokens, seen | {name})
        if fallback:
            return parse_color(fallback.strip(), tokens, seen | {name})
        return None
    return None


def composite(fg: tuple, bg: tuple) -> tuple:
    """source-over: the ring as painted, over its surface."""
    fa = fg[3]
    return tuple(fg[i] * fa + bg[i] * (1.0 - fa) for i in range(3)) + (1.0,)


def rel_luminance(rgb: tuple) -> float:
    def chan(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * chan(rgb[0]) + 0.7152 * chan(rgb[1]) + 0.0722 * chan(rgb[2])


def contrast(a: tuple, b: tuple) -> float:
    la, lb = rel_luminance(a), rel_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# ---------------------------------------------------------------- outline

def measure_px(slot: str, root_px: float, tokens: dict[str, str],
               seen: frozenset[str] = frozenset()):
    """(px, kind) with kind in {ok, auto, unresolved}."""
    s = slot.strip().lower()
    if s == "auto":
        return 0.0, "auto"
    if s in ("thin", "medium", "thick"):
        return {"thin": 1.0, "medium": 3.0, "thick": 5.0}[s], "ok"
    if s == "0":
        return 0.0, "ok"
    m = LENGTH.match(s)
    if m:
        num, unit = float(m.group(1)), (m.group(2) or "px").lower()
        if unit == "px":
            return num, "ok"
        if unit == "rem":
            return num * root_px, "ok"
        if unit == "pt":
            return num * 4.0 / 3.0, "ok"
        return 0.0, "unresolved"  # em depends on font-size we do not model here
    vm = VAR_REF.match(s)
    if vm:
        name, fallback = vm.group(1), vm.group(2)
        if name in tokens:
            # a cycle, or a name this file defines twice (theme override): the
            # width is not a single value, so no thickness claim can be made
            if name in seen or tokens[name] is None:
                return 0.0, "unresolved"
            inner = split_slots(tokens[name])
            if len(inner) == 1:
                return measure_px(inner[0], root_px, tokens, seen | {name})
            return 0.0, "unresolved"
        if fallback:
            return measure_px(fallback.strip(), root_px, tokens, seen | {name})
    return 0.0, "unresolved"


def parse_outline(value: str):
    """split an outline shorthand into (width_slot, style, colour_slot).

    Each slot is optional and may appear in any order. A style keyword and a
    colour are told apart by shape: a style is one of OUTLINE_STYLES and is not
    a colour; `auto` is a style whose width is also auto (CSS UI 4).

    A `var()` slot could fill any role, so it is held back and assigned only
    when exactly one role is still open. Design-token rings are the common
    real shape (`outline: var(--focus-ring)`); placing the token in the wrong
    role would measure a colour as a thickness, so an ambiguous case yields no
    claim at all.
    """
    width = style = colour = None
    refs: list[str] = []
    for slot in split_slots(value):
        low = slot.strip().lower()
        if low == "auto":
            # `auto` is a style that also implies the width (CSS UI 4). An
            # explicit width slot still wins; `outline: auto 2px` is invalid
            # CSS, so a second slot alongside auto is not a width.
            if style is None:
                style = "auto"
                width = "auto"
                continue
            return None
        if low.startswith("var("):
            refs.append(slot.strip())
            continue
        if low in OUTLINE_STYLES and style is None:
            style = low
            continue
        if width is None and (LENGTH.match(low) or low in ("thin", "medium", "thick")):
            width = low
            continue
        if colour is None:
            colour = slot.strip()
            continue
        return None  # more slots than an outline shorthand can hold
    if refs:
        # A token fills whichever single role is still open. If two roles are
        # open the spec allows either reading, and guessing wrong would measure
        # a colour as a thickness — so an ambiguous case makes no claim.
        open_roles = [r for r, v in (("width", width), ("colour", colour))
                      if v is None]
        if len(refs) > 1 or len(open_roles) != 1:
            return None
        if open_roles[0] == "width":
            width = refs[0]
        else:
            colour = refs[0]
    return width, style, colour


def split_commas(value: str) -> list[str]:
    """top-level comma split; commas inside rgb()/var() do not separate."""
    out, depth, cur = [], 0, []
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur))
    return [s.strip() for s in out if s.strip()]


def box_shadow_ring(value: str):
    """(spread_px, colour_slot) for the first usable spread shadow.

    A focus ring drawn as a box-shadow needs all four lengths (offset-x,
    offset-y, blur, spread); an inset shadow paints inside the box and is not a
    ring around it.
    """
    for shadow in split_commas(value):
        slots = split_slots(shadow)
        if not slots or slots[0].lower() in ("none", "inherit", "initial",
                                            "unset", "revert"):
            continue
        if any(s.lower() == "inset" for s in slots):
            continue
        lengths = [s for s in slots if LENGTH.match(s.lower())]
        if len(lengths) < 4:
            continue
        m = LENGTH.match(lengths[3].lower())
        colour = next((s for s in slots if s not in lengths), None)
        return float(m.group(1)), colour
    return None


def _finding(law: str, where: str, detail: dict) -> dict:
    return {"law": law, "where": where,
            "severity": "error" if law in ERROR_LAWS else "advisory",
            "detail": detail}


def audit(files: dict[str, str], opts: dict) -> tuple[list[dict], dict]:
    min_width: float = opts["min_width"]
    min_ratio: float = opts["min_ratio"]
    min_alpha: float = opts["min_alpha"]
    root_px: float = opts["root_px"]
    canvas_default = opts["canvas"]
    findings: list[dict] = []
    census = {"files": len(files), "rules": 0, "decls": 0, "focus_rules": 0,
              "rules_with_outline": 0, "rules_with_shorthand": 0,
              "suppressed_outlines": 0, "replaced_outlines": 0,
              "widths_measured": 0, "contrasts_measured": 0,
              "colour_unresolved": 0, "auto_widths": 0, "box_shadow_rings": 0,
              "no_indicator_rules": 0, "canvas_assumed_rules": 0,
              "inside_element_rings": 0, "low_alpha_replacements": 0,
              "keyframes_skipped": 0, "canvas_from_stylesheet": 0,
              "canvas_from_flag": 0}
    ratio_hist: dict[str, int] = {}
    widths: dict[str, int] = {}

    for path, raw in sorted(files.items()):
        text = strip_comments(raw)
        # Tokens and the page canvas are resolved PER FILE. A shared token
        # table would let one page's --accent answer for another's and invent
        # a contrast number; a name one file redefines across themes stays
        # ambiguous here and yields no claim.
        tokens = load_tokens(text)
        file_canvas, canvas_selector = resolve_canvas(text, tokens)
        if file_canvas is None:
            file_canvas, canvas_selector = canvas_default, None
            census["canvas_from_flag"] += 1
        else:
            census["canvas_from_stylesheet"] += 1
        census["keyframes_skipped"] += len(
            re.findall(r"@(?:-[a-z]+-)?keyframes\b", text, re.IGNORECASE))
        for selector, scope, decls, line in walk_rules(text):
            census["rules"] += 1
            census["decls"] += len(decls)
            if not FOCUS_STATE.search(selector):
                continue
            census["focus_rules"] += 1
            table = {prop: (value, dline) for prop, value, dline in decls}
            where = f"{path}:{line} {selector}"

            width_slot = style = colour_slot = None
            width_line = None
            if "outline" in table:
                census["rules_with_shorthand"] += 1
                width_line = table["outline"][1]
                parsed = parse_outline(table["outline"][0])
                if parsed is None:
                    findings.append(_finding("A1", where, {
                        "selector": selector, "scope": list(scope),
                        "paint": _clip(table["outline"][0]),
                        "line": width_line,
                        "reason": "outline shorthand slots are ambiguous or "
                                  "more than it can hold"}))
                    continue
                width_slot, style, colour_slot = parsed
            else:
                for prop, key in (("outline-width", "w"), ("outline-style", "s"),
                                  ("outline-color", "c")):
                    if prop in table:
                        if key == "w":
                            width_slot = table[prop][0]
                            width_line = table[prop][1]
                        elif key == "s":
                            style = table[prop][0].strip().lower()
                        else:
                            colour_slot = table[prop][0]
            has_outline = ("outline" in table or "outline-width" in table
                           or "outline-style" in table
                           or "outline-color" in table)
            shadow = box_shadow_ring(table["box-shadow"][0]) if "box-shadow" in table else None
            bg_slot = None
            if "background-color" in table:
                bg_slot = table["background-color"][0]
            elif "background" in table:
                slots = split_slots(table["background"][0])
                bg_slot = slots[0] if slots else None

            if not has_outline:
                if shadow is None:
                    census["no_indicator_rules"] += 1
                    findings.append(_finding("A2", where, {
                        "selector": selector, "scope": list(scope), "line": line,
                        "reason": "focus rule declares no outline; the UA default "
                                  "indicator remains"}))
                    continue
                census["box_shadow_rings"] += 1
                spread, shadow_colour = shadow
                findings.append(_finding("A3", where, {
                    "selector": selector, "scope": list(scope),
                    "paint": _clip(table["box-shadow"][0]), "spread_px": spread,
                    "line": table["box-shadow"][1],
                    "reason": "ring is a box-shadow spread: an ancestor "
                              "overflow:hidden clips it and outline-offset cannot "
                              "move it"}))
                # A box-shadow-only ring has no outline colour to grade, and the
                # shadow's own surface depends on stacking this tool does not
                # model. Claiming a ratio here would be a fabricated number.
                continue

            census["rules_with_outline"] += 1
            suppressing = (style in SUPPRESSING_STYLES
                           or (width_slot is not None
                               and width_slot.strip().lower() in ("0", "0px")))
            if suppressing:
                census["suppressed_outlines"] += 1
                if shadow is None:
                    findings.append(_finding("F1", where, {
                        "selector": selector, "scope": list(scope),
                        "paint": _clip(table.get("outline", ("", 0))[0]
                                       or f"outline-style:{style}"),
                        "line": width_line or line,
                        "reason": "focus indicator suppressed with no "
                                  "replacement (WCAG F78)"},))
                    continue
                census["replaced_outlines"] += 1
                spread, shadow_colour = shadow
                ring_colour = parse_color(shadow_colour, tokens) if shadow_colour else None
                if ring_colour is not None and ring_colour[3] < min_alpha:
                    census["low_alpha_replacements"] += 1
                    findings.append(_finding("A4", where, {
                        "selector": selector, "scope": list(scope),
                        "paint": _clip(table["box-shadow"][0]),
                        "spread_px": spread, "alpha": round(ring_colour[3], 4),
                        "line": table["box-shadow"][1],
                        "reason": "replacement ring is translucent; measured "
                                  "opaque it would pass, painted it will not"}))
                continue

            if width_slot is None:
                census["auto_widths"] += 1
                findings.append(_finding("A5", where, {
                    "selector": selector, "scope": list(scope), "line": line,
                    "paint": _clip(table.get("outline", ("", 0))[0]),
                    "reason": "no outline-width declared; UA medium width "
                              "applies and no thickness claim is made"}))
            else:
                px, kind = measure_px(width_slot, root_px, tokens)
                if kind == "auto":
                    census["auto_widths"] += 1
                    findings.append(_finding("A5", where, {
                        "selector": selector, "scope": list(scope),
                        "paint": _clip(width_slot), "line": width_line,
                        "reason": "outline-width:auto has no CSS px value"}))
                elif kind == "unresolved":
                    census["colour_unresolved"] += 1
                    findings.append(_finding("A1", where, {
                        "selector": selector, "scope": list(scope),
                        "prop": "outline-width", "paint": _clip(width_slot),
                        "line": width_line,
                        "reason": "width is not measurable in px; no "
                                  "thickness claim"}))
                    # The thickness is unknown but the ring is still painted, so
                    # its colour is graded below. Dropping out here would hide
                    # an invisible-but-2px ring behind an unresolvable token.
                else:
                    census["widths_measured"] += 1
                    widths[f"{px:g}px"] = widths.get(f"{px:g}px", 0) + 1
                    if px + 1e-9 < min_width:
                        findings.append(_finding("F2", where, {
                            "selector": selector, "scope": list(scope),
                            "paint": _clip(width_slot), "px": px,
                            "min_width_px": min_width, "line": width_line,
                            "reason": "outline is thinner than the 2 CSS px "
                                      "perimeter"}))

            if colour_slot is None:
                census["colour_unresolved"] += 1
                findings.append(_finding("A1", where, {
                    "selector": selector, "scope": list(scope),
                    "prop": "outline-color", "line": width_line or line,
                    "reason": "outline declares no colour; the UA "
                              "currentColor applies and no contrast claim is made"}))
                continue

            # ---- contrast against the surface the ring ACTUALLY sits on
            offset_px = 0.0
            offset_known = True
            if "outline-offset" in table:
                px, kind = measure_px(table["outline-offset"][0], root_px, tokens)
                if kind != "ok":
                    offset_known = False
                else:
                    offset_px = px
            element_bg = parse_color(bg_slot, tokens) if bg_slot else None
            if offset_known and offset_px <= 0 and bg_slot is not None:
                # Only worth saying when the element actually paints its own
                # background: with none declared the ring sits on the canvas
                # whether or not the offset is zero.
                census["inside_element_rings"] += 1
                findings.append(_finding("A7", where, {
                    "selector": selector, "scope": list(scope),
                    "offset_px": offset_px, "paint": _clip(bg_slot),
                    "line": table.get("outline-offset", ("", line))[1],
                    "reason": "non-positive outline-offset leaves the ring "
                              "against the element's own background, not the canvas"}))
            # A positive offset lifts the ring off the element so it sits on the
            # page canvas; a non-positive one leaves it against the element's
            # own background. The element's background is NOT the ring surface
            # once the ring has been pushed outside the box.
            if offset_known and offset_px > 0:
                surface, surface_from = file_canvas, "canvas"
            elif element_bg is not None:
                surface, surface_from = element_bg, "element background"
            elif bg_slot is not None:
                # The ring sits on a declared background we cannot measure, so
                # falling through to the canvas would assert a contrast number
                # against a surface that is not the one painted.
                surface, surface_from = None, "element background"
            else:
                surface, surface_from = file_canvas, "canvas"
            if surface is None:
                census["colour_unresolved"] += 1
                findings.append(_finding("A1", where, {
                    "selector": selector, "scope": list(scope),
                    "prop": "surface", "paint": _clip(bg_slot or ""),
                    "line": line,
                    "reason": "ring surface is not measurable; no contrast claim"}))
                continue
            if surface_from == "canvas" and canvas_selector is None:
                census["canvas_assumed_rules"] += 1
                findings.append(_finding("A6", where, {
                    "selector": selector, "scope": list(scope), "line": line,
                    "canvas": _clip(str(canvas_default)),
                    "reason": "this stylesheet declares no resolvable html/body "
                              "background; contrast graded against --canvas"}))

            ring = parse_color(colour_slot, tokens) if colour_slot else None
            if ring is None:
                census["colour_unresolved"] += 1
                findings.append(_finding("A1", where, {
                    "selector": selector, "scope": list(scope),
                    "prop": "outline-color", "paint": _clip(colour_slot or ""),
                    "line": width_line or line,
                    "reason": "ring colour is not measurable; no contrast claim"}))
                continue
            painted = composite(ring, surface)
            ratio = round(contrast(painted, surface), 3)
            census["contrasts_measured"] += 1
            ratio_hist[f"{ratio:.2f}"] = ratio_hist.get(f"{ratio:.2f}", 0) + 1
            if ratio + 1e-9 < min_ratio:
                findings.append(_finding("F3", where, {
                    "selector": selector, "scope": list(scope),
                    "paint": _clip(colour_slot), "ring_rgba":
                    [round(c, 4) for c in ring],
                    "surface_source": surface_from,
                    "surface_rgba": [round(c, 4) for c in surface],
                    "offset_px": offset_px if offset_known else None,
                    "ratio": ratio, "min_ratio": min_ratio,
                    "line": width_line or line,
                    "reason": "ring against its own surface is under the "
                              "non-text contrast bar"}))

    census["width_histogram"] = dict(sorted(widths.items()))
    census["ratio_histogram"] = dict(sorted(ratio_hist.items()))
    findings.sort(key=lambda f: (f["where"], f["law"]))
    return findings, census


def totals(findings: list[dict]) -> dict:
    by_law: dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {"errors": sum(1 for f in findings if f["severity"] == "error"),
            "advisories": sum(1 for f in findings if f["severity"] == "advisory"),
            "by_law": dict(sorted(by_law.items()))}


def render_markdown(doc: dict, top: int) -> str:
    c, t, o = doc["census"], doc["totals"], doc["opts"]
    out = [f"# focus ring contrast audit — {doc['schema']}", "",
           f"- min width {o['min_width']}px | min ratio {o['min_ratio']}:1 | "
           f"min alpha {o['min_alpha']} | root {o['root_px']}px",
           f"- files {c['files']} | rules {c['rules']} | focus rules "
           f"{c['focus_rules']} | with outline {c['rules_with_outline']} | "
           f"suppressed {c['suppressed_outlines']} (replaced "
           f"{c['replaced_outlines']}) | box-shadow rings {c['box_shadow_rings']}",
           f"- widths measured {c['widths_measured']} | contrasts measured "
           f"{c['contrasts_measured']} | unresolved {c['colour_unresolved']}",
           f"- errors {t['errors']} | advisories {t['advisories']}", "",
           "| law | where | paint | px / ratio | detail |",
           "| --- | --- | --- | --- | --- |"]
    shown = doc["findings"] if top == 0 else doc["findings"][:top]
    for f in shown:
        d = f["detail"]
        metric = d.get("ratio", d.get("px", d.get("spread_px", d.get("alpha", ""))))
        out.append(f"| {f['law']} | {f['where']} | {d.get('paint', '')} "
                   f"| {metric} | {d.get('reason', '')} |")
    if top and len(doc["findings"]) > top:
        out.append(f"\n_… {len(doc['findings']) - top} more_")
    out.append("")
    out.append("Sources: " + " · ".join(doc["sources"]))
    return "\n".join(out) + "\n"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=TOOL, description=__doc__.split("\n")[0])
    p.add_argument("paths", nargs="*", help="CSS or HTML files")
    p.add_argument("--file", action="append", default=[], dest="more")
    p.add_argument("--min-width", type=float, default=2.0, dest="min_width",
                   help="perimeter thickness in CSS px (default 2)")
    p.add_argument("--min-ratio", type=float, default=3.0, dest="min_ratio",
                   help="ring contrast bar (default 3.0)")
    p.add_argument("--min-alpha", type=float, default=0.5, dest="min_alpha",
                   help="replacement ring alpha bar (default 0.5)")
    p.add_argument("--root-px", type=float, default=16.0, dest="root_px")
    p.add_argument("--canvas", default="#ffffff",
                   help="page canvas colour when none is resolvable")
    p.add_argument("--top", type=int, default=40)
    p.add_argument("--max-findings", type=int, default=0, dest="max_findings")
    p.add_argument("--strict", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--json-out", default=None, dest="json_out")
    p.add_argument("--md-out", default=None, dest="md_out")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    paths = list(args.paths) + list(args.more)
    if not paths:
        return die("no input files")
    for arg in paths:
        for bad in PROTECTED:
            if bad in arg:
                return die("refusing a protected path argument", 3)
        if LAN_IP.search(arg):
            return die("refusing an argument carrying a private LAN literal", 3)
    if args.min_width < 0:
        return die(f"--min-width must be >= 0, got {args.min_width}")
    if args.min_ratio <= 0:
        return die(f"--min-ratio must be > 0, got {args.min_ratio}")
    if not 0.0 <= args.min_alpha <= 1.0:
        return die(f"--min-alpha must be within 0..1, got {args.min_alpha}")
    if args.root_px <= 0:
        return die(f"--root-px must be > 0, got {args.root_px}")
    if args.max_findings < 0:
        return die("--max-findings must be >= 0")
    canvas = parse_color(args.canvas, {})
    if canvas is None:
        return die(f"--canvas is not a colour this tool can parse: {args.canvas!r}")
    for path in paths:
        if not path.lower().endswith((".css", ".html", ".htm")):
            return die("inputs must be .css, .html or .htm")
        try:
            open(path, "rb").close()
        except OSError as exc:
            return die(f"unreadable input: {exc.strerror}")

    files = css_sources(paths)
    opts = {"min_width": args.min_width, "min_ratio": args.min_ratio,
            "min_alpha": args.min_alpha, "root_px": args.root_px,
            "canvas": canvas}
    findings, census = audit(files, opts)
    if census["focus_rules"] == 0:
        return die("vacuous run: no rule selector matches a :focus state")
    if args.max_findings:
        findings = findings[: args.max_findings]
    doc = {"tool": TOOL, "version": VERSION, "schema": SCHEMA,
           "sources": SOURCES, "opts": {**opts, "canvas": args.canvas},
           "census": census, "totals": totals(findings), "findings": findings}
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1, ensure_ascii=False, sort_keys=True)
            fh.write("\n")
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as fh:
            fh.write(render_markdown(doc, args.top))
    if args.json:
        json.dump(doc, sys.stdout, indent=1, ensure_ascii=False, sort_keys=True)
        sys.stdout.write("\n")
    else:
        sys.stdout.write(render_markdown(doc, args.top))
    if doc["totals"]["errors"]:
        return 1
    if args.strict and doc["totals"]["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
