#!/usr/bin/env python3
"""css_breakpoint_selector_coverage_cli.py — mm2 W347: the "media break" gate.

Read-only stdlib CLI. It parses every width-bearing `@media` condition in
`**/*.css` (plus inline `<style>` blocks in `**/*.html`), attaches each
LAYOUT-PROPERTY declaration to the viewport interval its media chain
actually matches, then grades coverage PER COMPONENT — the pair
(selector final-compound, property) — not per file, not per corpus.

WHY THIS EXISTS (the gap the incumbents cannot see)
---------------------------------------------------
The media break a reviewer actually hits: `.gallery` is
`grid-template-columns:repeat(2,1fr)` inside `(max-width:600px)` and
`repeat(3,1fr)` inside `(min-width:900px)`, with NO base rule. Every
tablet from 601px to 899px — iPad 768, iPad Air 834 — renders the UA
default single column instead of either designed layout. The twin:
`(max-width:600px)` and `(min-width:600px)` set different `display`
values, and at exactly 600px BOTH match, so one author's intent is
silently dead at that width.

  scripts/css_media_range_coverage_cli.py (W320) — closest neighbour.
      `grep -ci selector` -> 0 hits. Correct interval algebra (E1
      emptiness, E2 duplicates, A1 gap, A2 hairline, A3/A4 boundary) over
      the WHOLE-FILE/CORPUS UNION of queries. So the width axis above
      LOOKS covered: other components' rules fill 600-900 while THIS
      component falls through. Union coverage cannot see a per-component
      hole; that is the whole point of shipping this gate.
  scripts/css_breakpoint_summary_cli.py (W215) — flat (kind,value) pairs;
      its own docstring: "It flags only CROSS-query overlaps". Zero
      selector state, zero cascade.
  scripts/css_breakpoint_device_ladder_cli.py (W341) — devices vs QUERIES
      per file (M1-M3, A1); `grep -ci selector` -> 0 hits. A file whose
      ladder covers 390px passes even when this component has no rule.
  tools/check_css_zindex_layer_collision_cli.py (W346) — proved the
      band+cascade machinery, but on exactly ONE property (z-index).

Nothing owned component-scoped gaps, component boundary collisions with
the named cascade loser, sub-threshold seams, or per-file solo
breakpoints. Shipped here.

LAWS (every finding carries MEASURED px bounds + device names; never
boolean-only). A declaration is in scope when its property is in the
layout set and its full @media chain resolves to a width-ordered closed
interval. Base rules (no @media, or a bare `@media screen`/`all`) cover
(-inf,inf) and fill every hole for that component+property.
  B1 component_band_gap (error) — the component styles the property
      inside >=2 disjoint media bands whose union leaves a hole of
      >= --min-gap-px (default 24) STRICTLY inside the component's own
      span, or any standard device width lands in the hole, and no base
      rule fills it -> UA-default fall-through mid-ladder. Reports both
      flanking bands, the measured hole, and `devices_hit`.
  B2 component_boundary_collision (error) — two bands of the same
      component+property that neither contains the other demand
      DIFFERENT values and their intervals intersect. min-/max-width are
      endpoint-INCLUSIVE, so both fire across the whole intersection and
      the cascade loser is proven dead there (the classic
      max-600/min-600 single-width collision is the degenerate case,
      flagged boundary_touch=true). Containment — a narrow band inside a
      wide one, or anything inside a base — is the INTENTIONAL
      progressive-override pattern and is skipped by design; equal
      values are counted as reuses, not fired. The full cascade
      (importance, specificity, source order) names the winner.
  B3 sub_threshold_seam (advisory) — 0 < hole < --min-gap-px with no
      base rule and no device hit: every integer width may be fine but
      the band pair still leaves real viewport widths unstyled (browser
      zoom, fractional DPR — the 767/768 seam family).
  B4 solo_off_ladder_breakpoint (advisory) — a band endpoint used by
      exactly ONE component group in the file and further than
      --off-ladder-px (default 16) from every other breakpoint value in
      that file: a hand-tuned one-off no sibling shares, so the page
      switches layout at a width the rest was not designed around.
      Capped by --max-solo-breakpoints.
  B5 opaque_scope (advisory) — declarations excluded from B1-B4 because
      their chain is not statically width-orderable (comma lists, not/
      only, strict MQ4 comparisons, non-width or runtime features,
      unorderable lengths, unsatisfiable bands, @supports/@layer/
      @container nesting). Reported so the clean counts stay honest
      about what was actually judged. Capped by --max-opaque-rows.

CENSUS (never findings): files scanned, layout declarations collected,
judged component groups, media bands, evaluated overlapping band pairs,
identical-value reuses skipped, non-screen (print/speech) declarations
excluded, container/scope-excluded rules, nested rules, selector lists
expanded, <style> blocks, non-layout declarations skipped, opaque rows.

LAYOUT PROPERTY SET (what responsive overrides actually fight over;
extend with --properties): display, position, top/right/bottom/left,
width/min/max, height/min/max, margin+longhands, padding+longhands,
gap/column-gap/row-gap, grid-template-columns/rows/areas, grid-column,
grid-row, flex-direction/wrap/flex/flex-basis, order, align-items,
align-self, justify-content, font-size, line-height, float, clear,
overflow(+x/y), object-fit, visibility.

GROUNDING (search_hub live 2026-12-28; device ladder inherited from
scripts/css_breakpoint_device_ladder_cli.py W341, same sources):
- https://www.w3.org/TR/mediaqueries-4/#range-context — min-/max- bounds
  are INCLUSIVE (a chained range is the AND of both); `>` and `<`
  exclude. This is why B2 is a defect, not a style nit.
- https://developer.mozilla.org/en-US/docs/Web/CSS/@media#range_syntax —
  the strict range form is the documented fix B2 recommends.
- https://stackoverflow.com/questions/62392079/the-1px-gap-when-using-min-and-max-with-media-queries
  — "the 1px gap when using min and max": adjacent bands authored as
  600/601 leave non-integer widths unstyled. B1/B3 hole arithmetic.
- https://ovatly.com/blog/common-media-query-mistakes-that-break-responsive-layouts
  and reddit r/webdev "Media Queries Are Overlapping" — overlapping
  breakpoints shipped by accident; per-component checking advised.

Exit codes (same family as W346):
  0 = no error findings (advisories allowed)
  1 = IO/audit failure, fail-closed
  2 = error findings, OR any finding with --strict-advisories, OR
      vacuous scope (no input files selected)
argparse usage errors also exit 2. Stdlib only: argparse, json, os, re,
sys, time.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/css-breakpoint-selector-coverage/v1"
TOOL = "tools/css_breakpoint_selector_coverage_cli.py"
WAVE = 347
INF = float("inf")

LAW_ORDER = ("B1", "B2", "B3", "B4", "B5")
LAW_NAMES = {
    "B1": "component_band_gap",
    "B2": "component_boundary_collision",
    "B3": "sub_threshold_seam",
    "B4": "solo_off_ladder_breakpoint",
    "B5": "opaque_scope",
}
LAW_SEVERITY = {
    "B1": "error", "B2": "error", "B3": "advisory",
    "B4": "advisory", "B5": "advisory",
}

# Viewport probe ladder (px) — same widths W341 shipped, cited there.
DEVICE_LADDER: Tuple[Tuple[str, float], ...] = (
    ("iPhone SE / small Android", 320),
    ("Galaxy S24 / Pixel 8", 360),
    ("iPhone X / SE landscape", 375),
    ("iPhone 14 / 15", 390),
    ("iPhone Plus / Pixel 8 Pro", 414),
    ("iPhone 15 Pro Max", 440),
    ("iPad mini / portrait tablet", 768),
    ("iPad Air portrait", 834),
    ("iPad landscape / low-res desktop", 1024),
    ("Small laptop", 1280),
    ("HD laptop / desktop", 1440),
)

DEFAULT_PROPERTIES: Tuple[str, ...] = (
    "display", "position", "top", "right", "bottom", "left",
    "width", "min-width", "max-width", "height", "min-height",
    "max-height", "margin", "margin-top", "margin-right", "margin-bottom",
    "margin-left", "padding", "padding-top", "padding-right",
    "padding-bottom", "padding-left", "gap", "column-gap", "row-gap",
    "grid-template-columns", "grid-template-rows", "grid-template-areas",
    "grid-column", "grid-row", "flex-direction", "flex-wrap", "flex",
    "flex-basis", "order", "align-items", "align-self", "justify-content",
    "font-size", "line-height", "float", "clear", "overflow",
    "overflow-x", "overflow-y", "object-fit", "visibility",
)

NON_WIDTH = ("min-height", "max-height", "height", "aspect-ratio",
             "min-aspect-ratio", "max-aspect-ratio", "orientation",
             "resolution", "min-resolution", "max-resolution", "color",
             "monochrome", "grid", "scan", "update", "hover", "any-hover",
             "pointer", "any-pointer", "color-index", "device-width",
             "device-height", "min-device-width", "max-device-width")

RUNTIME_PREFIX = ("prefers-", "env(", "dynamic-range", "video-color-gamut",
                  "inverted-colors", "forced-colors", "display-mode",
                  "scripting", "navigation", "custom-", "nested", "lang")


# ---------------------------------------------------------------------------
# CSS text surgery — comments, brace walking, declaration splitting.
# Offset-preserving so every finding cites the true source line.
# ---------------------------------------------------------------------------
def strip_comments(text: str) -> str:
    """Blank /* */ to spaces keeping newlines; string-aware so a `/*` inside
    content:"/*" is content. Length-preserving -> offsets/lines stay exact."""
    out: List[str] = []
    i, n, quote = 0, len(text), ""
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                quote = ""
            i += 1
            continue
        if c in "\"'":
            quote = c
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j]))
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out)


def top_blocks(src: str, start: int, end: int) -> List[Tuple[int, int, int]]:
    """Top-level (prelude_start, brace_open, brace_close) triples in
    src[start:end]. Atoms (@import ...;, stray ;) are skipped, not blocks."""
    out: List[Tuple[int, int, int]] = []
    i, depth, pstart, instr = start, 0, start, ""
    brace = -1
    while i < end:
        c = src[i]
        if instr:
            if c == "\\" and i + 1 < end:
                i += 2
                continue
            if c == instr:
                instr = ""
            i += 1
            continue
        if c in "\"'":
            instr = c
            i += 1
            continue
        if c == "{":
            if depth == 0:
                brace = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                out.append((pstart, brace, i))
                pstart = i + 1
        elif c == ";" and depth == 0:
            pstart = i + 1
        i += 1
    return out


def split_decls(body: str) -> List[Tuple[int, str]]:
    """[(offset, text)] top-level declarations, semicolon-split, paren- and
    string-aware so background:url("a;b.png") stays one declaration. The
    final declaration survives without its semicolon."""
    out: List[Tuple[int, str]] = []
    start, depth, instr = 0, 0, ""
    i, n = 0, len(body)
    while i < n:
        c = body[i]
        if instr:
            if c == "\\":
                i += 2
                continue
            if c == instr:
                instr = ""
            i += 1
            continue
        if c in "\"'":
            instr = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == ";" and depth == 0:
            out.append((start, body[start:i]))
            start = i + 1
        i += 1
    if body[start:].strip():
        out.append((start, body[start:]))
    return out


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def squeeze(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def split_top_commas(raw: str) -> List[str]:
    """Split on top-level commas only (never inside :is(...)/url(...)/[attr])."""
    out: List[str] = []
    start, depth, instr = 0, 0, ""
    for i, c in enumerate(raw):
        if instr:
            if c == instr:
                instr = ""
            continue
        if c in "\"'":
            instr = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            out.append(raw[start:i])
            start = i + 1
    out.append(raw[start:])
    return [s.strip() for s in out if s.strip()]


def specificity(sel: str) -> Tuple[int, int, int]:
    """Pragmatic (id, class/attr/pseudo-class, type/pseudo-element), the same
    approximation as the W346 sibling so cascade winners agree across the
    family. :where() contributes 0; :is/:not/:has take their arguments."""
    sel = sel.strip()
    a = b = c = 0
    for m in re.finditer(r":(not|is|has|where)\(([^()]*(?:\([^()]*\)[^()]*)*)\)",
                         sel, re.I):
        sub = (0, 0, 0)
        for part in split_top_commas(m.group(2)):
            s = specificity(part)
            if s > sub:
                sub = s
        if m.group(1).lower() != "where":
            a += sub[0]; b += sub[1]; c += sub[2]
        sel = sel.replace(m.group(0), " ", 1)
    a += len(re.findall(r"#[\w-]+", sel))
    b += len(re.findall(r"\.[\w-]+", sel)) + len(re.findall(r"\[[^\]]+\]", sel))
    c += len(re.findall(r"::[\w-]+", sel))
    b += len(re.findall(r":(?!:)[\w-]+", re.sub(r"::[\w-]+", " ", sel)))
    for token in re.split(r"[\s>+~]+", sel):
        token = token.strip()
        if not token or token == "*":
            continue
        base = re.sub(r"[.:#\[].*", "", token)
        if re.fullmatch(r"[A-Za-z][\w-]*", base):
            c += 1
    return (a, b, c)


def final_compound(sel: str) -> str:
    """Component identity: the last compound, tag+ids+classes kept, state
    pseudo-classes and attribute tests dropped. `.card:hover` and `.card`
    are the SAME component; the media band and the property carry the
    judgment, not decorative state."""
    tail = re.split(r"[\s>+~]+", squeeze(sel))[-1] if squeeze(sel) else ""
    tail = re.sub(r":(?!:)[\w-]+(?:\([^)]*\))?", "", tail)
    tail = re.sub(r"\[[^\]]*\]", "", tail)
    m = re.match(r"([A-Za-z][\w-]*)?", tail)
    name = (m.group(1) or "").lower()
    ids = ",".join(re.findall(r"#([\w-]+)", tail))
    classes = ",".join(sorted(set(re.findall(r"\.([\w-]+)", tail))))
    return f"{name}|{ids}|{classes}"


def display_target(target: str) -> str:
    """Render the internal `tag|ids|classes` compound back to CSS-ish text so
    findings read `.gallery`, `#hero`, `div.card` instead of `||gallery`."""
    name, ids, classes = (target.split("|") + ["", ""])[:3]
    out = name
    out += "".join(f"#{i}" for i in ids.split(",") if i)
    out += "".join(f".{c}" for c in classes.split(",") if c)
    return out or target


# ---------------------------------------------------------------------------
# @media -> viewport interval. combine_scopes() intersects the FULL chain so
# nested @media (min-width:600px){@media (max-width:900px){...}} collapses to
# the real [600,900] band. 'all' = bare screen/all with no width bound.
# ---------------------------------------------------------------------------
def length_px(value: str, rem_px: float) -> Optional[float]:
    v = squeeze(value).lower()
    if "calc(" in v or "%" in v or re.search(r"\b(vw|vh|dvh|svh|lvh|dppx|dpi|dpcm)\b", v):
        return None
    m = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+))(px|rem|em|pt|pc)?", v)
    if not m:
        return None
    num, unit = float(m.group(1)), m.group(2) or "px"
    if unit == "px":
        return num
    if unit in ("rem", "em"):
        return num * rem_px
    if unit == "pt":
        return num * 96.0 / 72.0
    if unit == "pc":
        return num * 16.0  # 1pc = 12pt = 16px @96dpi
    return None


def _feature_bounds(feat: str, rem_px: float) -> Tuple[bool, float, float, str]:
    """(ok, lo, hi, reason) for ONE parenthesised media feature. ok=False ->
    the caller marks the row opaque with `reason` (never a silent drop)."""
    inner = squeeze(feat)
    if inner.startswith("(") and inner.endswith(")"):
        inner = inner[1:-1].strip()
    if not inner:
        return False, 0.0, -1.0, "empty media feature"
    # Chained MQ4 range: `600px <= width <= 1200px` (web.dev range syntax).
    ch = re.fullmatch(r"(.+?)\s*(<=|>=|<|>)\s*([-\w]+)\s*(<=|>=|<|>)\s*(.+)",
                      inner, re.S)
    if ch and ch.group(3).lower() in ("width", "w"):
        a, op1, op2, b = ch.group(1), ch.group(2), ch.group(4), ch.group(5)
        if "<" in (op1, op2) or ">" in (op1, op2):
            return False, 0.0, -1.0, "strict range comparison (MQ4)"
        pa, pb = length_px(a, rem_px), length_px(b, rem_px)
        if pa is None or pb is None:
            return False, 0.0, -1.0, f"unorderable width length ({a}/{b})"
        lo = pa if op1 == "<=" else pb
        hi = pb if op2 == "<=" else pa
        return True, lo, hi, ""
    # MQ4 range form, BOTH orientations: `width >= 600px` and `600px <= width`.
    m = re.fullmatch(r"([-\w]+)\s*(>=|<=|>|<)\s*(.+)", inner, re.S)
    rev = re.fullmatch(r"(.+?)\s*(>=|<=|>|<)\s*([-\w]+)", inner, re.S)
    FLIP = {">=": "<=", ">": "<", "<=": ">=", "<": ">"}
    name = op = val = None
    if m and m.group(1).lower() in ("width", "w"):
        name, op, val = m.group(1).lower(), m.group(2), m.group(3).strip()
    elif rev and rev.group(3).lower() in ("width", "w"):
        val, name, op = rev.group(1).strip(), rev.group(3).lower(), FLIP[rev.group(2)]
    elif m:
        return False, 0.0, -1.0, f"non-width axis ({m.group(1).lower()})"
    if name is not None:
        if op in (">", "<"):
            return False, 0.0, -1.0, "strict range comparison (MQ4)"
        px = length_px(val, rem_px)
        if px is None:
            return False, 0.0, -1.0, f"unorderable width length ({val})"
        return (True, px, INF, "") if op == ">=" else (True, 0.0, px, "")
    m = re.fullmatch(r"([-\w]+)\s*:\s*(.+)", inner, re.S)
    if m:
        name, val = m.group(1).lower(), m.group(2).strip()
        if name in NON_WIDTH:
            return False, 0.0, -1.0, f"non-width axis ({name})"
        if name.startswith(RUNTIME_PREFIX):
            return False, 0.0, -1.0, f"runtime feature ({name})"
        if name not in ("min-width", "max-width", "width"):
            return False, 0.0, -1.0, f"unknown feature ({name})"
        px = length_px(val, rem_px)
        if px is None:
            return False, 0.0, -1.0, f"unorderable {name} length ({val})"
        if name == "min-width":
            return True, px, INF, ""
        if name == "max-width":
            return True, 0.0, px, ""
        return True, px, px, ""
    if inner.lower() in ("screen", "all", "print", "speech", "tv", "tty",
                         "braille", "embossed", "aural"):
        return False, 0.0, -1.0, "media type only"
    return False, 0.0, -1.0, "unordered media feature"


def classify_media(cond: str, rem_px: float) -> Tuple[str, float, float, str]:
    """Reduce ONE @media condition to a viewport interval.
    ('band', lo, hi, '')    width-ordered inclusive interval
    ('all', -inf, inf, '')  bare screen/all, no width constraint
    ('non_screen', 0,-1, t) print/speech/tv: never fires on a screen viewport
    ('opaque', 0,-1, why)   not statically width-orderable
    """
    raw = squeeze(cond)
    if not raw:
        return "opaque", 0.0, -1.0, "empty media condition"
    if raw.startswith("@container") or raw.startswith("@scope"):
        return "opaque", 0.0, -1.0, "container/scope axis is not the viewport"
    low = raw.lower()
    if re.search(r"(^|\s)not\s", low):
        return "opaque", 0.0, -1.0, "negated query (not)"
    if low.startswith("only "):
        return "opaque", 0.0, -1.0, "only-qualified query"
    members = split_top_commas(raw)
    if len(members) > 1:
        # OR set. Reducible only when every member lands on the same band;
        # otherwise the union is not one interval -> opaque.
        kinds = [classify_media(mm, rem_px) for mm in members]
        if all(k[0] == "band" and (k[1], k[2]) == (kinds[0][1], kinds[0][2])
               for k in kinds):
            return kinds[0]
        if all(k[0] == "all" for k in kinds):
            return "all", -INF, INF, ""
        return "opaque", 0.0, -1.0, f"comma list of {len(members)} queries"
    part = members[0]
    lo, hi = 0.0, INF
    saw_width = False
    all_like = False
    for clause in re.split(r"\s+and\s+", part, flags=re.I):
        clause = clause.strip()
        if not clause:
            return "opaque", 0.0, -1.0, "empty and-operand"
        if not clause.startswith("("):
            t = clause.lower()
            if t in ("screen", "all"):
                all_like = True
                continue
            if t in ("print", "speech", "tv", "tty", "braille", "embossed",
                     "aural"):
                return "non_screen", 0.0, -1.0, t
            return "opaque", 0.0, -1.0, f"media type {clause}"
        ok, plo, phi, reason = _feature_bounds(clause, rem_px)
        if not ok:
            if reason == "media type only":
                t = squeeze(clause).strip("()").lower()
                if t in ("print", "speech", "tv", "tty", "braille",
                         "embossed", "aural"):
                    return "non_screen", 0.0, -1.0, t
                if t in ("screen", "all"):
                    all_like = True
                    continue
            return "opaque", 0.0, -1.0, reason
        saw_width = True
        lo, hi = max(lo, plo), min(hi, phi)
    if not saw_width:
        if all_like:
            return "all", -INF, INF, ""
        return "opaque", 0.0, -1.0, "no width constraint"
    if lo > hi:
        return "opaque", 0.0, -1.0, "unsatisfiable band"
    return "band", lo, hi, ""


def combine_scopes(chain: List[str], rem_px: float) -> Tuple[str, float, float, str]:
    """Intersect a rule's full @media chain. Any opaque member -> opaque; any
    non-screen member -> non_screen; bands intersect; bare screen/all widen
    nothing."""
    lo, hi = -INF, INF
    saw_width = False
    for cond in chain:
        kind, plo, phi, reason = classify_media(cond, rem_px)
        if kind == "non_screen":
            return "non_screen", 0.0, -1.0, reason
        if kind == "opaque":
            return "opaque", 0.0, -1.0, reason
        if kind == "band":
            saw_width = True
            lo, hi = max(lo, plo), min(hi, phi)
    if not saw_width:
        return "all", -INF, INF, ""
    if lo > hi:
        return "opaque", 0.0, -1.0, "unsatisfiable nested band"
    return "band", lo, hi, ""


# ---------------------------------------------------------------------------
# Stylesheet -> layout-property declaration records
# ---------------------------------------------------------------------------
DECL_RE = re.compile(r"^\s*(--[A-Za-z0-9_-]+|[-a-zA-Z]+)\s*:\s*(.+)$", re.S)
IMPORTANT_RE = re.compile(r"!\s*important\b", re.I)
MEDIA_AT = re.compile(r"^@media\b", re.I)
CONTAINER_AT = re.compile(r"^@(container|scope)\b", re.I)
OPAQUE_WRAP_AT = re.compile(r"^@(supports|layer)\b", re.I)
LEAF_SKIP_AT = re.compile(
    r"^@(charset|import|namespace|font-face|font-feature-values|counter-style"
    r"|keyframes|-webkit-keyframes|page|property|viewport|position-try)\b", re.I)
STYLE_BLOCK_RE = re.compile(r"<\s*style\b[^>]*>(.*?)<\s*/\s*style\s*>",
                            re.I | re.S)


def parse_stylesheet(text: str, rem_px: float,
                     props: frozenset) -> Tuple[List[dict], dict]:
    """Walk one CSS fragment -> (layout declaration records, census).
    Record keys: selector/target/prop/line/order/raw/important/spec/chain/
    kind/reason/lo/hi. Base rules (empty chain) carry kind='base' and cover
    every width, so they fill holes and never participate as bands."""
    src = strip_comments(text)
    decls: List[dict] = []
    order = [0]
    cen = {"selector_lists_expanded": 0, "container_wrapped_rules": 0,
           "opaque_at_wrappers": 0, "non_layout_decls": 0,
           "nested_rule_blocks": 0}

    def add(sel: str, chunk: str, pos: int, chain: List[str]) -> None:
        m = DECL_RE.match(chunk)
        if not m:
            return
        name = m.group(1).lower()
        if name.startswith("--"):
            return
        if name not in props:
            cen["non_layout_decls"] += 1
            return
        val = m.group(2)
        if not chain:
            kind, lo, hi, reason = "base", -INF, INF, ""
        else:
            kind, lo, hi, reason = combine_scopes(chain, rem_px)
        order[0] += 1
        decls.append({
            "selector": squeeze(sel), "target": final_compound(sel),
            "prop": name, "line": line_of(src, pos), "order": order[0],
            "raw": squeeze(IMPORTANT_RE.sub("", val).strip()),
            "important": bool(IMPORTANT_RE.search(val)),
            "spec": specificity(sel), "chain": list(chain),
            "kind": kind, "reason": reason, "lo": lo, "hi": hi,
        })

    def emit(sel: str, bs: int, be: int, chain: List[str]) -> None:
        body = src[bs:be]
        for (off, chunk) in split_decls(body):
            add(sel, chunk, bs + off, chain)
        nested = top_blocks(src, bs, be)
        if nested:
            cen["nested_rule_blocks"] += len(nested)
            for (pstart, brace, close) in nested:
                prelude = squeeze(src[pstart:brace])
                if prelude.startswith("@") and MEDIA_AT.match(prelude):
                    walk(brace + 1, close, chain + [prelude[6:].strip()], sel)
                elif prelude.startswith("@") and CONTAINER_AT.match(prelude):
                    cen["container_wrapped_rules"] += 1
                elif prelude.startswith("@") and OPAQUE_WRAP_AT.match(prelude):
                    cen["opaque_at_wrappers"] += 1
                # nested plain rules under a selector rule: rare, skipped —
                # counted as nested_rule_blocks above, never judged.

    def walk(start: int, end: int, chain: List[str],
             parent: Optional[str]) -> None:
        for (pstart, brace, close) in top_blocks(src, start, end):
            prelude = squeeze(src[pstart:brace])
            bs, be = brace + 1, close
            if not prelude:
                continue
            if prelude.startswith("@"):
                if LEAF_SKIP_AT.match(prelude):
                    continue
                if MEDIA_AT.match(prelude):
                    walk(bs, be, chain + [prelude[6:].strip()], parent)
                elif CONTAINER_AT.match(prelude):
                    cen["container_wrapped_rules"] += 1
                elif OPAQUE_WRAP_AT.match(prelude):
                    cen["opaque_at_wrappers"] += 1
                continue
            sels = split_top_commas(prelude)
            if len(sels) > 1:
                cen["selector_lists_expanded"] += len(sels) - 1
            for sel in sels:
                full = (parent + sel if parent and sel.startswith(">")
                        else (parent + " " + sel if parent else sel))
                emit(full, bs, be, chain)

    walk(0, len(src), [], None)
    return decls, cen


# ---------------------------------------------------------------------------
# Law engine
# ---------------------------------------------------------------------------
def fmt_band(lo: float, hi: float) -> str:
    a = "0" if lo <= 0 else f"{lo:g}"
    b = "inf" if hi >= INF else f"{hi:g}"
    return f"[{a},{b}]"


def devices_in(lo: float, hi: float) -> List[str]:
    return [n for n, w in DEVICE_LADDER if lo <= w <= hi]


def cascade_pick(arows: List[dict], brows: List[dict]):
    """Winner = max by (important, specificity, source order); loser the
    other side. One of the two sides must lose across an overlap when the
    values differ — this names WHICH declaration dies."""
    a = max(arows, key=lambda r: (r["important"], r["spec"], r["order"]))
    b = max(brows, key=lambda r: (r["important"], r["spec"], r["order"]))
    ka = (a["important"], a["spec"], a["order"])
    kb = (b["important"], b["spec"], b["order"])
    return (a, b) if ka > kb else (b, a)


def judge_group(file: str, target: str, prop: str, rows: List[dict],
                min_gap_px: float) -> Tuple[List[dict], dict]:
    """B1/B2/B3 over ONE (component, property) group inside one file."""
    out: List[dict] = []
    stats = {"bands": 0, "pairs": 0, "reuses": 0}
    base = [r for r in rows if r["kind"] in ("base", "all")]
    bmap: Dict[Tuple[float, float], List[dict]] = {}
    for r in rows:
        if r["kind"] == "band":
            bmap.setdefault((r["lo"], r["hi"]), []).append(r)
    stats["bands"] = len(bmap)
    if not bmap:
        return out, stats
    span_lo = min(lo for lo, _ in bmap)
    span_hi = max(hi for _, hi in bmap)

    # ---- B1 / B3: holes inside the component's own span ------------------
    if not base:
        merged: List[List[float]] = []
        for lo, hi in sorted(bmap):
            if merged and lo <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        for i in range(len(merged) - 1):
            gap_lo, gap_hi = merged[i][1], merged[i + 1][0]
            w = gap_hi - gap_lo
            if w <= 0 or gap_lo <= span_lo or gap_hi >= span_hi:
                continue
            devs = devices_in(gap_lo, gap_hi)
            left = max((b for b in bmap if b[1] <= gap_lo + 1e-9),
                       key=lambda b: b[1], default=None)
            right = min((b for b in bmap if b[0] >= gap_hi - 1e-9),
                        key=lambda b: b[0], default=None)
            lb = fmt_band(*left) if left else "?"
            rb = fmt_band(*right) if right else "?"
            first = (bmap[left] if left else rows)[0]
            row = {"file": file, "target": target, "prop": prop,
                   "gap_px": round(w, 3),
                   "gap": [round(gap_lo, 3), round(gap_hi, 3)],
                   "left_band": lb, "right_band": rb, "devices_hit": devs,
                   "line": first["line"], "selector": first["selector"]}
            if w >= min_gap_px or devs:
                row["law"], row["severity"] = "B1", "error"
                dv = (" | devices: " + ", ".join(devs)) if devs else ""
                row["message"] = (f"{display_target(target)} sets {prop} in "
                                  f"{lb} and {rb} with no base rule: "
                                  f"{gap_lo:g}-{gap_hi:g}px ({w:g}px) fall "
                                  f"through to the UA default{dv}")
            else:
                row["law"], row["severity"] = "B3", "advisory"
                row["message"] = (f"{display_target(target)}/{prop}: "
                                  f"{w:g}px seam between {lb} and " + rb +
                                  " — integer widths may be "
                                  "covered but fractional viewports (zoom, "
                                  "DPR) fall through both bands")
            out.append(row)

    # ---- B2: intersecting non-containing bands, different values ---------
    blist = sorted(bmap.items())
    for i in range(len(blist)):
        (alo, ahi), arows = blist[i]
        for j in range(i + 1, len(blist)):
            (blo, bhi), brows = blist[j]
            stats["pairs"] += 1
            olo, ohi = max(alo, blo), min(ahi, bhi)
            if olo > ohi:
                continue
            if (alo <= blo and bhi <= ahi) or (blo <= alo and ahi <= bhi):
                continue  # containment = intentional progressive override
            if {r["raw"].lower() for r in arows} == \
               {r["raw"].lower() for r in brows}:
                stats["reuses"] += 1
                continue
            winner, loser = cascade_pick(arows, brows)
            when = (f"exactly {olo:g}px" if olo == ohi
                    else f"{olo:g}-{ohi:g}px")
            out.append({
                "file": file, "target": target, "prop": prop,
                "law": "B2", "severity": "error", "line": loser["line"],
                "overlap": [round(olo, 3), round(ohi, 3)],
                "boundary_touch": olo == ohi,
                "bands": [fmt_band(alo, ahi), fmt_band(blo, bhi)],
                "values": [winner["raw"], loser["raw"]],
                "winner_selector": winner["selector"],
                "winner_line": winner["line"],
                "loser_selector": loser["selector"],
                "loser_line": loser["line"],
                "devices_hit": devices_in(olo, ohi),
                "message": (f"{display_target(target)}/{prop}: "
                            f"{fmt_band(alo, ahi)} and "
                            f"{fmt_band(blo, bhi)} overlap at {when} with "
                            f"different values; cascade winner "
                            f"'{winner['selector']}' L{winner['line']} kills "
                            f"'{loser['selector']}' L{loser['line']} there"),
            })
    return out, stats


# ---------------------------------------------------------------------------
# Collection + per-file pipeline
# ---------------------------------------------------------------------------
def collect_files(root: str, file_filter: Optional[str]) -> List[str]:
    """Deterministic sorted scan of *.css / *.html under root."""
    hits: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames
                             if not d.startswith(".")
                             and d not in ("node_modules", "__pycache__",
                                           ".git", "venv", ".venv"))
        for fn in sorted(filenames):
            low = fn.lower()
            if not (low.endswith(".css") or low.endswith(".html")
                    or low.endswith(".htm")):
                continue
            p = os.path.join(dirpath, fn)
            if file_filter and file_filter not in p:
                continue
            hits.append(p)
    return hits


def style_blocks(path: str, text: str) -> List[Tuple[str, int]]:
    """(css_fragment, line_offset) for every inline <style> block."""
    out: List[Tuple[str, int]] = []
    for m in STYLE_BLOCK_RE.finditer(text):
        body = m.group(1)
        if "@import" in body or body.lstrip().startswith("text/x"):
            pass  # still parsed; the walker skips @import atoms anyway
        # body-relative line 1 maps to the absolute line the fragment starts
        # on, so subtract one before scan_file adds the offset.
        out.append((body, line_of(text, m.start(1)) - 1))
    return out


def scan_file(path: str, rem_px: float, props: frozenset) -> Tuple[List[dict], dict]:
    """One file -> (decl records with file/abs_line set, census)."""
    try:
        raw = open(path, "r", encoding="utf-8", errors="replace").read()
    except OSError:
        return [], {"unreadable": 1}
    units: List[Tuple[str, int]] = []
    cen = {"style_blocks": 0}
    if path.lower().endswith((".html", ".htm")):
        for body, off in style_blocks(path, raw):
            cen["style_blocks"] += 1
            units.append((body, off))
    else:
        units.append((raw, 0))
    decls: List[dict] = []
    for body, off in units:
        d, c = parse_stylesheet(body, rem_px, props)
        for r in d:
            r["file"] = path
            r["line"] += off
            r["chain"] = [squeeze(x) for x in r["chain"]]
        decls.extend(d)
        for k, v in c.items():
            cen[k] = cen.get(k, 0) + v
    return decls, cen


def judge_file(path: str, decls: List[dict], opts) -> Tuple[List[dict], dict]:
    """B1-B5 over one file's declaration records."""
    findings: List[dict] = []
    groups: Dict[Tuple[str, str], List[dict]] = {}
    opaque: List[dict] = []
    nonscreen = 0
    for r in decls:
        if r["kind"] == "non_screen":
            nonscreen += 1
            continue
        if r["kind"] == "opaque":
            opaque.append(r)
            continue
        groups.setdefault((r["target"], r["prop"]), []).append(r)
    stats = {"groups": len(groups), "bands": 0, "pairs": 0, "reuses": 0}
    for (target, prop), rows in sorted(groups.items()):
        f, s = judge_group(path, target, prop, rows, opts.min_gap_px)
        stats["bands"] += s["bands"]
        stats["pairs"] += s["pairs"]
        stats["reuses"] += s["reuses"]
        findings.extend(f)

    # ---- B4: solo off-ladder breakpoint endpoints ------------------------
    vals = sorted({v for r in decls if r["kind"] == "band"
                   for v in (r["lo"], r["hi"]) if 0 < v < INF})
    group_endpoints: Dict[float, set] = {}
    for r in decls:
        if r["kind"] != "band":
            continue
        for v in (r["lo"], r["hi"]):
            if 0 < v < INF:
                group_endpoints.setdefault(v, set()).add(
                    (r["target"], r["prop"]))
    solo_rows = 0
    for v, gs in sorted(group_endpoints.items()):
        if len(gs) > 1 or solo_rows >= opts.max_solo_breakpoints:
            continue
        near = [u for u in vals if u != v and abs(u - v) <= opts.off_ladder_px]
        if near:
            continue
        users = ", ".join(
            f"{display_target(t)}·{p}" for t, p in sorted(gs))[:120]
        findings.append({
            "file": path, "law": "B4", "severity": "advisory",
            "px": v, "line": next(r["line"] for r in decls
                                  if r["kind"] == "band"
                                  and v in (r["lo"], r["hi"])),
            "message": (f"{path}: {v:g}px is a breakpoint used only by "
                        f"({users}); no other breakpoint in the file is "
                        f"within {opts.off_ladder_px:g}px — a solo, "
                        "hand-tuned edge the rest of the page ignores"),
        })
        solo_rows += 1

    # ---- B5: opaque scope disclosure -------------------------------------
    seen_reasons: Dict[str, dict] = {}
    for r in opaque:
        k = r["reason"]
        e = seen_reasons.setdefault(k, {"reason": k, "count": 0,
                                        "file": path, "line": r["line"],
                                        "selector": r["selector"],
                                        "prop": r["prop"]})
        e["count"] += 1
    rows = sorted(seen_reasons.values(), key=lambda e: -e["count"])
    for i, e in enumerate(rows[: opts.max_opaque_rows]):
        findings.append({
            "file": path, "law": "B5", "severity": "advisory",
            "reason": e["reason"], "count": e["count"], "line": e["line"],
            "message": (f"{path}: {e['count']} {e['prop']} declaration(s) "
                        f"excluded from B1-B4 ({e['reason']}), first at "
                        f"'{e['selector']}' L{e['line']}"),
        })
    return findings, {"groups": stats["groups"], "bands": stats["bands"],
                      "pairs": stats["pairs"], "reuses": stats["reuses"],
                      "opaque_rows": len(opaque), "nonscreen_decls": nonscreen,
                      "opaque_kinds": len(seen_reasons)}


def run_scan(paths: List[str], opts) -> Tuple[List[dict], dict]:
    props = frozenset(p.strip().lower() for p in opts.properties.split(",")
                      if p.strip())
    all_findings: List[dict] = []
    cen = {"files_scanned": 0, "layout_decls": 0, "component_groups": 0,
           "media_bands": 0, "band_pairs_evaluated": 0,
           "identical_value_reuses": 0, "non_screen_decls": 0,
           "opaque_decls": 0, "unreadable": 0, "style_blocks": 0,
           "selector_lists_expanded": 0, "container_wrapped_rules": 0,
           "opaque_at_wrappers": 0, "nested_rule_blocks": 0,
           "non_layout_decls": 0}
    for p in paths:
        decls, c = scan_file(p, opts.rem_px, props)
        cen["files_scanned"] += 1
        cen["layout_decls"] += len(decls)
        for k in ("style_blocks", "selector_lists_expanded",
                  "container_wrapped_rules", "opaque_at_wrappers",
                  "nested_rule_blocks", "non_layout_decls"):
            cen[k] += c.get(k, 0)
        if c.get("unreadable"):
            cen["unreadable"] += 1
            continue
        f, s = judge_file(p, decls, opts)
        for k in ("component_groups", "media_bands", "band_pairs_evaluated",
                  "identical_value_reuses", "non_screen_decls"):
            src = {"component_groups": "groups", "media_bands": "bands",
                   "band_pairs_evaluated": "pairs",
                   "identical_value_reuses": "reuses",
                   "non_screen_decls": "nonscreen_decls"}[k]
            cen[k] += s.get(src, 0)
        cen["opaque_decls"] += s.get("opaque_rows", 0)
        all_findings.extend(f)
    order = {law: i for i, law in enumerate(LAW_ORDER)}
    all_findings.sort(key=lambda x: (order.get(x["law"], 9), x["file"],
                                     x.get("line", 0)))
    return all_findings, cen


# ---------------------------------------------------------------------------
# Renderers
# ---------------------------------------------------------------------------
def law_counts(findings: List[dict]) -> Dict[str, int]:
    out = {f"{law}:{LAW_NAMES[law]}": 0 for law in LAW_ORDER}
    for f in findings:
        out[f"{f['law']}:{LAW_NAMES[f['law']]}"] += 1
    return out


def render_md(findings: List[dict], cen: dict, opts, started: float) -> str:
    errs = [f for f in findings if f["severity"] == "error"]
    advs = [f for f in findings if f["severity"] == "advisory"]
    L: List[str] = []
    L.append(f"# CSS breakpoint selector-coverage audit — wave {WAVE} (mm2)")
    L.append("")
    L.append(f"- tool: `{TOOL}` schema `{SCHEMA}`")
    L.append(f"- root `{opts.root}` | files **{cen['files_scanned']}** | "
             f"layout decls **{cen['layout_decls']}** | component groups "
             f"**{cen['component_groups']}** | bands {cen['media_bands']} | "
             f"band pairs {cen['band_pairs_evaluated']}")
    L.append(f"- judged: min-gap {opts.min_gap_px:g}px, off-ladder "
             f"{opts.off_ladder_px:g}px, rem={opts.rem_px:g}px, properties="
             f"{len(opts.properties.split(','))}")
    L.append(f"- findings: **{len(errs)} errors / {len(advs)} advisories** "
             f"| {', '.join(f'{k}={v}' for k, v in law_counts(findings).items() if v) or 'clean'}")
    L.append(f"- excluded: {cen['non_screen_decls']} non-screen decls, "
             f"{cen['opaque_decls']} opaque, {cen['identical_value_reuses']} "
             f"identical-value reuses kept silent; census: "
             f"style-blocks {cen['style_blocks']}, selector-lists "
             f"+{cen['selector_lists_expanded']}, container-wrapped "
             f"{cen['container_wrapped_rules']}, nested {cen['nested_rule_blocks']}")
    L.append(f"- elapsed {time.time() - started:.2f}s")
    L.append("")
    L.append("| law | name | severity | count |")
    L.append("|---|---|---|---|")
    for law in LAW_ORDER:
        n = law_counts(findings)[f"{law}:{LAW_NAMES[law]}"]
        L.append(f"| {law} | {LAW_NAMES[law]} | {LAW_SEVERITY[law]} | {n} |")
    L.append("")
    if not findings:
        L.append("**No component-scoped breakpoint gaps or collisions "
                 "found.** All bands either fill their component span or "
                 "contain one another intentionally.")
        return "\n".join(L) + "\n"
    for law in LAW_ORDER:
        rows = [f for f in findings if f["law"] == law]
        if not rows:
            continue
        L.append(f"## {law} {LAW_NAMES[law]} — {len(rows)}")
        L.append("")
        for f in rows[: opts.max_rows]:
            src = f["file"] + (f":{f['line']}" if f.get("line") else "")
            L.append(f"- `{src}` — {f['message']}")
        if len(rows) > opts.max_rows:
            L.append(f"- … {len(rows) - opts.max_rows} more")
        L.append("")
    return "\n".join(L) + "\n"


def render_json(findings: List[dict], cen: dict, opts, started: float,
                rc: int) -> dict:
    errs = [f for f in findings if f["severity"] == "error"]
    advs = [f for f in findings if f["severity"] == "advisory"]
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "wave": WAVE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                      time.gmtime()),
        "root": opts.root,
        "args": {"rem_px": opts.rem_px, "min_gap_px": opts.min_gap_px,
                 "off_ladder_px": opts.off_ladder_px,
                 "max_solo_breakpoints": opts.max_solo_breakpoints,
                 "max_opaque_rows": opts.max_opaque_rows,
                 "strict_advisories": opts.strict_advisories,
                 "file_filter": opts.file},
        "laws": {f"{law}": {"name": LAW_NAMES[law],
                            "severity": LAW_SEVERITY[law]}
                 for law in LAW_ORDER},
        "devices": [{"name": n, "px": w} for n, w in DEVICE_LADDER],
        "summary": {"files_scanned": cen["files_scanned"],
                    "layout_decls": cen["layout_decls"],
                    "component_groups": cen["component_groups"],
                    "errors": len(errs), "advisories": len(advs),
                    "law_counts": law_counts(findings),
                    "exit_code": rc,
                    "elapsed_s": round(time.time() - started, 3)},
        "census": cen,
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="Per-component CSS media-band gap / boundary-collision "
                    "auditor (mm2 W347). Reads only; exits 0 clean, 1 IO "
                    "failure, 2 findings or vacuous scope.")
    ap.add_argument("--root", default="site",
                    help="directory to scan (default: site)")
    ap.add_argument("--file", default=None,
                    help="substring path filter")
    ap.add_argument("--rem-px", type=float, default=16.0,
                    help="root font size for rem/em in media features")
    ap.add_argument("--min-gap-px", type=float, default=24.0,
                    help="component band hole >= this (or any device hit) "
                         "is B1 error, smaller is B3 advisory")
    ap.add_argument("--off-ladder-px", type=float, default=16.0,
                    help="B4: distance from the file's other breakpoints "
                         "above which a solo endpoint is flagged")
    ap.add_argument("--max-solo-breakpoints", type=int, default=40,
                    help="B4 cap per file")
    ap.add_argument("--max-opaque-rows", type=int, default=25,
                    help="B5 cap per file")
    ap.add_argument("--max-rows", type=int, default=200,
                    help="markdown rows per law")
    ap.add_argument("--properties", default=",".join(DEFAULT_PROPERTIES),
                    help="comma-separated layout property set")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="any advisory also exits 2")
    ap.add_argument("--show-findings", action="store_true",
                    help="echo findings on stdout")
    ap.add_argument("--json", action="store_true", dest="json_stdout",
                    help="print full JSON to stdout")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    opts = build_parser().parse_args(argv)
    if opts.version:
        print(f"{TOOL} schema={SCHEMA} wave={WAVE}")
        return 0
    started = time.time()
    if not os.path.isdir(opts.root):
        print(f"ERROR: --root not a directory: {opts.root}", file=sys.stderr)
        return 1
    paths = collect_files(opts.root, opts.file)
    if not paths:
        # vacuous scope: a filter that matches nothing must NOT read clean.
        print(f"ERROR: no CSS/HTML files under {opts.root}"
              + (f" matching {opts.file!r}" if opts.file else ""),
              file=sys.stderr)
        return 2
    findings, cen = run_scan(paths, opts)
    errs = sum(1 for f in findings if f["severity"] == "error")
    advs = len(findings) - errs
    rc = 2 if errs or (advs and opts.strict_advisories) else 0
    if opts.json_out:
        os.makedirs(os.path.dirname(opts.json_out) or ".", exist_ok=True)
        with open(opts.json_out, "w", encoding="utf-8") as fh:
            json.dump(render_json(findings, cen, opts, started, rc), fh,
                      indent=2, sort_keys=False)
            fh.write("\n")
    if opts.md_out:
        os.makedirs(os.path.dirname(opts.md_out) or ".", exist_ok=True)
        with open(opts.md_out, "w", encoding="utf-8") as fh:
            fh.write(render_md(findings, cen, opts, started))
    if opts.json_stdout:
        print(json.dumps(render_json(findings, cen, opts, started, rc),
                         indent=2))
    elif not opts.quiet:
        print(render_md(findings, cen, opts, started))
    if opts.show_findings and not opts.json_stdout:
        for f in findings[: opts.max_rows]:
            print(f"  {f['severity']:8s} {f['law']} {f['file']}:"
                  f"{f.get('line', '?')} {f['message']}")
    if not opts.quiet and (opts.md_out or opts.json_out):
        print(f"{TOOL}: {cen['files_scanned']} files, "
              f"{cen['component_groups']} groups, {errs} errors, "
              f"{advs} advisories -> rc{rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
