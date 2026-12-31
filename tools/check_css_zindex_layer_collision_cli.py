#!/usr/bin/env python3
"""check_css_zindex_layer_collision_cli.py — W346 mm2_visual_media_qa.

CSS **z-index layering collision** reporter: a pure-static, offline auditor
for the one question no sibling gate answers — *what stacking tier does an
element actually get, as a function of viewport width, and does the author's
breakpoint intent survive the cascade?*

The bug class this exists for (classic responsive-header failure):

    @media (min-width: 900px) { .nav { z-index: 5; } }
    .nav        { z-index: 1000; }   /* equal specificity, LATER source:
                                        the desktop rule is DEAD — 5 is
                                        never used at any width */

Both declarations pass every line-based z-index grep in the repo; the conflict
lives in the interaction between a media scope, specificity and source order.

Offline. Stdlib only. No browser, no network, no clock, no randomness.

What it reads
  * ``*.css`` files and the ``<style>`` blocks of ``*.html`` files under the
    given paths/roots. Rules nested inside ``@media`` (any depth) and CSS
    nesting inside a rule body (joined as implicit-descendant, documented)
    are walked; each declaration keeps its full ``@media`` prelude chain.

How a band is modelled (the core approximation, stated up front)
  * Every media chain reduces to a viewport-width interval ``[lo, hi]`` in
    px, ENDPOINT-INCLUSIVE both sides — exactly CSS semantics:
    ``(max-width: 900px)`` matches AT 900 and ``(min-width: 900px)`` also
    matches AT 900, so adjacent bands collide at one width; that is reported
    (``boundary_touch``) instead of rounded away.
  * ``(min-width: W)``/``(width >= W)`` -> ``lo = W``; ``(max-width: W)``/
    ``(width <= W)`` -> ``hi = W``; ``(width: W)`` -> the single width ``W``;
    ``and``-conjunctions intersect; nested ``@media`` chains intersect. A bare
    ``screen``/``all`` is universal (screen assumed — the documented
    simplification for a screen-first site).
  * Conditions this gate refuses to guess become OPAQUE (censused under L5,
    EXCLUDED from L1-L4 so no verdict rests on a guessed band):
    comma-separated queries (OR), ``not``/``only``, ``device-width``
    (DPR-dependent), height/resolution/aspect/dynamic features
    (``prefers-*``, ``hover``, ``pointer``, ``color-scheme``, ``update``),
    calc()/%/vw lengths, unsatisfiable bands, strict MQ4 range comparisons
    (``(width > W)`` — an exclusive endpoint the closed-interval model cannot
    state), and the wrapping at-rules whose cascade semantics are not
    width-ordered: ``@layer`` (layer precedence outranks specificity),
    ``@supports``, ``@container``.
  * Lengths: ``px`` face value, ``rem``/``em`` by ``--rem-px`` (default 16;
    ``em`` in a font-size context is unknown statically — approximation,
    stated), ``pt`` by 96/72, ``pc`` by 16.
  * Viewport width is SAMPLED: every finite band bound, a midpoint between
    consecutive bounds, one point above the largest. A media condition is
    constant between bounds, so the cascade winner is constant per sampled
    column — sampling is exact for the modelled interval semantics.
  * z-index must resolve to an INTEGER to be judged: literals, ``!important``
    honoured as the top cascade key, and ``var(--token)`` /
    ``var(--token, fallback)`` resolved against the ``--custom-property`` map
    of the same file. ``auto``, ``inherit``/``initial``/``revert``/``unset``
    and unresolvable expressions are censused (``keyword_values``) and never
    judged. Ordering-wise ``auto`` behaves like ``0``; STACKING-CONTEXT
    creation is the layer-map sibling's axis (see Divergence).
  * Winner at a sampled width: ``(important, specificity, source order)``,
    highest wins — the cascade result WITHIN ONE FILE; cross-file link order
    is out of scope by design and stated in the report.
  * Target identity: normalized final compound (element + ids + classes;
    pseudo-classes/attribute tests dropped), so ``.nav`` and ``header .nav``
    are recognized as the same element an author is re-tiering.

Laws
  L1 dead_band_override      error     a declaration whose band has media
                                       intent NEVER wins the cascade anywhere
                                       inside its own band — the value is
                                       unreachable at every width it claims.
  L2 contested_overlap_band  error     same target, different integers, two
                                       bands that OVERLAP with neither
                                       containing the other: both authors'
                                       width-intents claim the overlap and
                                       only specificity/source order decides.
                                       ``boundary_touch`` marks the
                                       single-width collision of adjacent
                                       max-width/min-width values.
  L3 sign_crossing_band      error     the EFFECTIVE tier for one target
                                       changes sign across viewport width —
                                       negative = behind the root background
                                       and page content on one side of a
                                       breakpoint, non-negative on the other:
                                       a visibility flip, not a nuance.
  L4 band_dependent_tier     advisory  the effective integer tier ladder for
                                       one target REVERSES direction across
                                       widths (e.g. 50 -> 30 -> 70), so its
                                       stacking order against any fixed
                                       sibling flips back at some breakpoint;
                                       monotonic mobile-first ladders are
                                       expected responsive behaviour and are
                                       NOT reported. Emits the per-band table
                                       (capped by ``--max-band-tables``).
  L5 opaque_scope            advisory  a z-index sits in a condition that
                                       cannot be width-ordered (reasoned;
                                       excluded from L1-L4 judgment).

Divergence (why a new tool, not a new law)
  * ``scripts/css_zindex_cascade_conflict_cli.py`` (W334) owns inline-origin
    z-index conflicts: ``!important`` pairs, specificity-vs-number flips,
    source order, magic tiers (I1-I3/V1-V2/N1/G1). It DESCENDS ``@media``
    bodies but THROWS THE SCOPE AWAY — V1/V2 comparisons are "same file,
    base scope only", so a base rule and a 900px-band rule are never even
    placed in one candidate set. grep ``min-width`` there: zero hits.
  * ``scripts/portfolio_zindex_layer_map_cli.py`` (W324) owns the cross-file
    tier map and the PROPERTY-INDUCED stacking-context clamp
    (X1/C1/C2/S1/A1/A2 — ``opacity``/``transform``/``filter``/``isolation``/
    ``will-change``/``contain`` are all already claimed there, which is why
    this gate looks at media bands instead). Its C2 is explicitly base-scoped.
  * ``scripts/css_zindex_layering_audit_cli.py`` (W311) owns value-shape laws
    (E1 extremes, N1/N2 negative traps, D1 duplicate constants, A1 ratchet)
    — never viewport-dependent.
  * ``../scripts/css_zindex_layer_budget_cli.py`` (W317) is per-PAGE budget +
    Z2 same-tier-one-page + Z3 static-no-effect; grep ``min-width``: zero.
    ``../scripts/portfolio_zindex_gap_cli.py`` (W252) needs a RENDERED DOM,
    so it cannot speak about a CSS file at all.
  * No incumbent computes band containment/overlap, detects a media-scoped
    declaration that can never win, or reports the effective tier as a
    function of viewport width. Disjoint judgment, new tool.

Grounding: MDN "Using media queries" (queries add constraints; a declaration
outside any query always applies), MDN "Specificity", MDN "Using z-index"
(ordering, and ``z-index`` applying only to positioned elements), WCAG 2.1
1.4.10 Reflow (breakpoint tiers are what keeps overlays reachable at 320px).

Exit contract: 0 = clean, 2 = findings (or vacuous scope, or argparse usage
error), 1 = IO/audit failure (fail-closed). Same 0/1/2 family as
tools/check_css_custom_properties.py.

Stdlib only: argparse, json, os, re, sys.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/css-zindex-layer-collision-audit/v1"
TOOL = "tools/check_css_zindex_layer_collision_cli.py"
VERSION = "1.0.0"
INF = float("inf")

ERROR_LAWS = ("L1", "L2", "L3")
LAW_ORDER = ("L1", "L2", "L3", "L4", "L5")
LAW_NAMES = {
    "L1": "dead_band_override",
    "L2": "contested_overlap_band",
    "L3": "sign_crossing_band",
    "L4": "band_dependent_tier",
    "L5": "opaque_scope",
}

RECURSE_MEDIA = re.compile(r"^@media\b", re.I)
OPAQUE_WRAP_AT = re.compile(r"^@(layer|supports|container|scope)\b", re.I)
LEAF_SKIP_AT = re.compile(
    r"^@(charset|import|namespace|font-face|font-feature-values|counter-style|"
    r"keyframes|-webkit-keyframes|page|property|viewport|position-try)\b", re.I)
DECL_RE = re.compile(r"^\s*(--[A-Za-z0-9_-]+|[-a-zA-Z]+)\s*:\s*(.+)$", re.S)
IMPORTANT_RE = re.compile(r"!\s*important\b", re.I)
VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,((?:[^()]|\([^()]*\))*))?\)", re.I)
INT_RE = re.compile(r"^[+-]?\d+$")
GLOBAL_KEYWORDS = ("inherit", "initial", "revert", "revert-layer", "unset")
STYLE_BLOCK_RE = re.compile(r"<\s*style\b[^>]*>(.*?)<\s*/\s*style\s*>", re.I | re.S)


# ---------------------------------------------------------------------------
# CSS brace-walker primitives (same proven family as the W334 sibling,
# reimplemented here so this gate stays dependency-free).
# ---------------------------------------------------------------------------
def strip_comments(text: str) -> str:
    """Blank out /* */ but keep newlines so every offset stays file-accurate."""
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
    """Top-level (prelude_start, brace_open, body_close) triples in src[start:end]."""
    out: List[Tuple[int, int, int]] = []
    i, depth, pstart, instr = start, 0, start, ""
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
    """[(offset_in_body, declaration_text)] split on top-level semicolons."""
    out: List[Tuple[int, str]] = []
    start, depth, instr = 0, 0, ""
    for i, c in enumerate(body):
        if instr:
            if c == instr:
                instr = ""
            continue
        if c in "\"'":
            instr = c
        elif c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
        elif c == ";" and depth == 0:
            out.append((start, body[start:i]))
            start = i + 1
    if body[start:].strip():
        out.append((start, body[start:]))
    return out


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def split_selector_list(prelude: str) -> List[str]:
    """Split a selector list on top-level commas only."""
    out: List[str] = []
    start, depth, instr = 0, 0, ""
    for i, c in enumerate(prelude):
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
            out.append(prelude[start:i].strip())
            start = i + 1
    tail = prelude[start:].strip()
    if tail:
        out.append(tail)
    return [s for s in out if s]


def specificity(sel: str) -> Tuple[int, int, int]:
    """(id, class/attr/pseudo-class, type/pseudo-element). :not/:is/:has take
    their argument's specificity; :where contributes 0. Same pragmatic
    approximation as the W334 sibling, kept consistent across the family."""
    sel = sel.strip()
    a = b = c = 0
    for m in re.finditer(r":(not|is|has|where)\(([^()]*(?:\([^()]*\)[^()]*)*)\)", sel, re.I):
        sub = (0, 0, 0)
        for part in m.group(2).split(","):
            s = specificity(part)
            if s > sub:
                sub = s
        if m.group(1).lower() != "where":
            a, b, c = a + sub[0], b + sub[1], c + sub[2]
        sel = sel.replace(m.group(0), " ", 1)
    a += len(re.findall(r"#[\w-]+", sel))
    b += len(re.findall(r"\.[\w-]+", sel)) + len(re.findall(r"\[[^\]]+\]", sel))
    c += len(re.findall(r"::[\w-]+", sel))
    # strip ::x first, else `:(?!:)` matches the second colon of `::before`
    b += len(re.findall(r":(?!:)[\w-]+(?:\([^)]*\))?",
                       re.sub(r"::[\w-]+", " ", sel)))
    for token in re.split(r"[\s>+~]+", sel):
        token = token.strip()
        if not token or token == "*":
            continue
        base = re.sub(r"[.:#\[][\w-]*", "", token)
        if re.fullmatch(r"[A-Za-z][\w-]*", base):
            c += 1
    return (a, b, c)


def final_compound(sel: str) -> str:
    """Normalized last compound (element + ids + classes) — target identity.
    Pseudo-classes and attribute tests dropped: media scope and specificity
    carry the judgment, not decorative state."""
    tail = re.split(r"[\s>+~]+", sel.strip())[-1] if sel.strip() else ""
    tail = re.sub(r":[\w-]+(?:\([^)]*\))?", "", tail)
    tail = re.sub(r"\[[^\]]*\]", "", tail)
    m = re.match(r"([A-Za-z][\w-]*)?", tail)
    name = m.group(1).lower() if (m and m.group(1)) else ""
    classes = ",".join(sorted(set(re.findall(r"\.([\w-]+)", tail))))
    ids = ",".join(re.findall(r"#([\w-]+)", tail))
    return f"{name}|{ids}|{classes}"


# ---------------------------------------------------------------------------
# Media-scope modelling
# ---------------------------------------------------------------------------
def length_px(value: str, rem_px: float) -> Optional[float]:
    """Static px value of a media length; None when not statically ordered."""
    v = norm_ws(value).lower()
    if not v:
        return None
    if "calc(" in v or "%" in v or re.search(r"\b(vw|vh|dvh|svh|lvh|dppx|dpi|dpcm)\b", v):
        return None
    m = re.fullmatch(r"([+-]?[\d.]+)(px|rem|em|pt|pc)?", v)
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2) or "px"
    if unit == "px":
        return num
    if unit in ("rem", "em"):
        return num * rem_px
    if unit == "pt":
        return num * 96.0 / 72.0
    if unit == "pc":
        return num * 96.0 / 12.0
    return None


NONWIDTH = {
    "min-height", "max-height", "height", "vh",
    "min-device-width", "max-device-width", "device-width",
    "min-device-height", "max-device-height", "device-height",
    "aspect-ratio", "min-aspect-ratio", "max-aspect-ratio",
    "orientation", "resolution", "min-resolution", "max-resolution",
}


def _feature_bounds(feat: str, rem_px: float) -> Tuple[bool, float, float, str]:
    """(ok, lo, hi, reason) for ONE parenthesised media feature."""
    inner = feat.strip()
    if inner.startswith("(") and inner.endswith(")"):
        inner = inner[1:-1].strip()
    if not inner:
        return False, 0.0, -1.0, "empty media feature"
    low = inner.lower()
    # MQ4 range syntax: `width >= 600px` and the mirrored `600px <= width`.
    # The length side also matches a bare identifier pattern, so try both
    # orientations and keep the one whose name is a width feature.
    m = re.fullmatch(r"([-\w]+)\s*(>=|<=|>|<)\s*(.+)", inner, re.S)
    rev = re.fullmatch(r"(.+?)\s*(>=|<=|>|<)\s*([-\w]+)", inner, re.S)
    FLIP = {">=": "<=", ">": "<", "<=": ">=", "<": ">"}
    name = op = val = None
    if m and m.group(1).lower() in ("width", "w"):
        name, op, val = m.group(1).lower(), m.group(2), m.group(3).strip()
    elif rev and rev.group(3).lower() in ("width", "w"):
        val, name = rev.group(1).strip(), rev.group(3).lower()
        op = FLIP[rev.group(2)]
    elif m:
        return False, 0.0, -1.0, f"non-width axis ({m.group(1).lower()})"
    if name is not None:
        if op in (">", "<"):
            return False, 0.0, -1.0, "strict range comparison (MQ4)"
        px = length_px(val, rem_px)
        if px is None:
            return False, 0.0, -1.0, f"unorderable width length ({val})"
        if op == ">=":
            return True, px, INF, ""
        return True, 0.0, px, ""
    m = re.fullmatch(r"([-\w]+)\s*:\s*(.+)", inner, re.S)
    if m:
        name, val = m.group(1).lower(), m.group(2).strip()
        if name in NONWIDTH:
            return False, 0.0, -1.0, f"non-width axis ({name})"
        if name.startswith(("prefers-", "any-hover", "hover", "any-pointer",
                            "pointer", "color-scheme", "update", "scan",
                            "grid", "scripting", "forced-colors",
                            "display-mode", "inverted-colors", "dynamic-range")):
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
    if low in ("screen", "all", "print", "speech"):
        return False, 0.0, -1.0, f"media type only ({low})"
    return False, 0.0, -1.0, "unordered media feature"


def classify_media(cond: str, rem_px: float) -> Tuple[str, float, float, str]:
    """Reduce one @media condition to a width interval.

    ('interval', lo, hi, '') width-ordered band | ('all', 0, INF, '') bare
    screen/all | ('opaque', 0, -1, reason) not statically width-orderable.
    """
    raw = norm_ws(cond)
    if not raw:
        return "opaque", 0.0, -1.0, "empty media condition"
    if "," in raw:
        return "opaque", 0.0, -1.0, "comma-separated query (OR set)"
    low = raw.lower()
    if re.search(r"(^|\s)not\s", low):
        return "opaque", 0.0, -1.0, "negated query (not)"
    if low.startswith("only "):
        return "opaque", 0.0, -1.0, "only-qualified query"
    lo, hi = 0.0, INF
    saw_width = all_like = False
    for part in re.split(r"\s+and\s+", low):
        part = part.strip()
        if not part.startswith("("):
            if part in ("screen", "all"):
                all_like = True
                continue
            return "opaque", 0.0, -1.0, f"media type {part}"
        ok, plo, phi, reason = _feature_bounds(part, rem_px)
        if not ok:
            return "opaque", 0.0, -1.0, reason
        saw_width = True
        lo, hi = max(lo, plo), min(hi, phi)
    if not saw_width:
        if all_like:
            return "all", 0.0, INF, ""
        return "opaque", 0.0, -1.0, "no width constraint"
    if lo > hi:
        return "opaque", 0.0, -1.0, "unsatisfiable band"
    return "interval", lo, hi, ""


def combine_scopes(chain: List[str], rem_px: float) -> Tuple[str, float, float, str]:
    """Intersect a rule's full @media chain -> ('band', lo, hi, '') |
    ('opaque', 0, -1, reason)."""
    lo, hi = 0.0, INF
    saw_width = False
    for cond in chain:
        kind, plo, phi, reason = classify_media(cond, rem_px)
        if kind == "opaque":
            return "opaque", 0.0, -1.0, reason
        if kind == "interval":
            saw_width = True
            lo, hi = max(lo, plo), min(hi, phi)
    if saw_width and lo > hi:
        return "opaque", 0.0, -1.0, "unsatisfiable band"
    return "band", lo, hi, ""


# ---------------------------------------------------------------------------
# Stylesheet parse -> z-index declaration records
# ---------------------------------------------------------------------------
def resolve_int(raw: str, props: Dict[str, str]) -> Tuple[Optional[int], str]:
    """(value, kind) — kind in int|auto|keyword|var_unresolved|other."""
    v = norm_ws(IMPORTANT_RE.sub("", raw).strip())
    if not v:
        return None, "other"
    if INT_RE.match(v):
        return int(v), "int"
    low = v.lower()
    if low == "auto":
        return None, "auto"
    if low in GLOBAL_KEYWORDS:
        return None, "keyword"
    hole = "\x00"

    def _sub(m):
        name, fb = m.group(1), norm_ws(m.group(2) or "")
        if INT_RE.match(norm_ws(props.get(name, ""))):
            return norm_ws(props[name])
        if INT_RE.match(fb):
            return fb
        return hole
    subbed = norm_ws(VAR_RE.sub(_sub, v))
    if hole in subbed:
        return None, "var_unresolved"
    if INT_RE.match(subbed):
        return int(subbed), "int"
    return None, "other"


def parse_stylesheet(text: str, rem_px: float = 16.0) -> Tuple[List[dict], dict]:
    """Walk one CSS fragment -> (z-index/custom-prop decl records, census).

    Record fields: selector, target, line (1-based in `text`), order (source
    order among z-index decls), raw, value, kind, important, spec, lo, hi,
    opaque, opaque_reason, media (chain list).
    """
    src = strip_comments(text)
    props: Dict[str, str] = {}
    decls: List[dict] = []
    order = [0]
    census = {"nested_rule_blocks": 0, "at_wrappers_opaque": 0,
              "selector_lists_expanded": 0}

    def record(sel: str, chunk: str, pos: int, chain: List[str]) -> None:
        m = DECL_RE.match(chunk)
        if not m:
            return
        name = m.group(1).lower()
        val = m.group(2)
        if name.startswith("--"):
            props.setdefault(m.group(1), norm_ws(IMPORTANT_RE.sub("", val)))
            return
        if name != "z-index":
            return
        important = bool(IMPORTANT_RE.search(val))
        band = combine_scopes(chain, rem_px)
        value, kind = resolve_int(val, props)
        rec = {
            "selector": norm_ws(sel),
            "target": final_compound(sel),
            "line": line_of(src, pos),
            "order": order[0],
            "raw": norm_ws(IMPORTANT_RE.sub("", val).strip()),
            "value": value,
            "kind": kind,
            "important": important,
            "spec": specificity(sel),
            "media": list(chain),
            "opaque": band[0] == "opaque",
            "opaque_reason": band[3] if band[0] == "opaque" else "",
            "lo": band[1], "hi": band[2],
        }
        order[0] += 1
        decls.append(rec)

    def join_sel(parent: Optional[str], sel: str) -> str:
        if not parent:
            return sel
        return (f"{parent}{sel}" if sel.startswith(">")
                else f"{parent} {sel}")

    def walk(start: int, end: int, chain: List[str],
             parent_sel: Optional[str]) -> None:
        for (pstart, brace, close) in top_blocks(src, start, end):
            prelude = norm_ws(src[pstart:brace])
            bs, be = brace + 1, close
            if prelude.startswith("@"):
                if RECURSE_MEDIA.match(prelude):
                    walk(bs, be, chain + [prelude[6:].strip()], parent_sel)
                elif OPAQUE_WRAP_AT.match(prelude):
                    census["at_wrappers_opaque"] += 1
                    walk(bs, be, chain + [prelude.split("{")[0]], parent_sel)
                continue
            if not prelude:
                continue
            sels = split_selector_list(prelude)
            if len(sels) > 1:
                census["selector_lists_expanded"] += len(sels)
            for sel in sels:
                emit_rule(join_sel(parent_sel, sel), bs, be, chain)

    def emit_rule(sel: str, bs: int, be: int, chain: List[str]) -> None:
        body = src[bs:be]
        for (off, chunk) in split_decls(body):
            record(sel, chunk, bs + off, chain)
        for (np_, nb, nc) in top_blocks(src, bs, be):
            npre = norm_ws(src[np_:nb])
            if not npre:
                continue
            if RECURSE_MEDIA.match(npre):
                walk(nb + 1, nc, chain + [npre[6:].strip()], sel)
            elif OPAQUE_WRAP_AT.match(npre):
                census["at_wrappers_opaque"] += 1
                walk(nb + 1, nc, chain + [npre.split("{")[0]], sel)
            elif LEAF_SKIP_AT.match(npre):
                continue
            else:
                census["nested_rule_blocks"] += 1
                sels = split_selector_list(npre)
                if len(sels) > 1:
                    census["selector_lists_expanded"] += len(sels)
                for ns in sels:
                    emit_rule(join_sel(sel, ns), nb + 1, nc, chain)

    walk(0, len(src), [], None)
    return decls, census


# ---------------------------------------------------------------------------
# Width sampling + cascade winner
# ---------------------------------------------------------------------------
def sample_widths(bands: List[Tuple[float, float]]) -> List[float]:
    """Every finite bound, midpoints between consecutive bounds, one point
    above the largest, plus 0. Exact for interval-constant cascade columns."""
    finite = sorted({float(v) for lo, hi in bands for v in (lo, hi) if v != INF})
    pts = {0.0}
    prev = 0.0
    for b in finite:
        if b > prev:
            pts.add((prev + b) / 2.0)
        pts.add(b)
        prev = b
    if finite:
        pts.add(finite[-1] + max(1000.0, abs(finite[-1]) * 0.5))
    else:
        pts.add(500.0)
    return sorted(pts)


def active_at(decls: List[dict], width: float) -> List[dict]:
    return [d for d in decls if d["lo"] <= width <= d["hi"]]


def cascade_key(d: dict) -> Tuple[int, Tuple[int, int, int], int]:
    return (1 if d["important"] else 0, d["spec"], d["order"])


def winner_at(decls: List[dict], width: float) -> Optional[dict]:
    on = active_at(decls, width)
    return max(on, key=cascade_key) if on else None


def fmt_num(w: float) -> str:
    if w == INF:
        return "inf"
    return f"{w:.1f}".rstrip("0").rstrip(".")


def fmt_band(lo: float, hi: float) -> str:
    if lo <= 0.0 and hi == INF:
        return "any width"
    if hi == INF:
        return f">={fmt_num(lo)}px"
    if lo <= 0.0:
        return f"<={fmt_num(hi)}px"
    if lo == hi:
        return f"=={fmt_num(lo)}px"
    return f"{fmt_num(lo)}-{fmt_num(hi)}px"


def overlap_of(a, b) -> Optional[Tuple[float, float]]:
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if lo <= hi else None


def contains(outer, inner) -> bool:
    return outer[0] <= inner[0] and outer[1] >= inner[1]


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------
def collect_paths(files: List[str], roots: List[str]) -> List[str]:
    """Explicit files + every *.css / *.html under --root, sorted, deduped."""
    out = list(files)
    for r in roots:
        if not os.path.isdir(r):
            if os.path.isfile(r):
                out.append(r)
                continue
            raise FileNotFoundError(r)
        for dirpath, dirnames, names in os.walk(r):
            dirnames[:] = sorted(d for d in dirnames
                                 if d not in (".git", "node_modules", "__pycache__",
                                              ".venv", "dist", "build"))
            for n in sorted(names):
                if n.lower().endswith((".css", ".html", ".htm")):
                    out.append(os.path.join(dirpath, n))
    seen, uniq = set(), []
    for p in out:
        ap = os.path.abspath(p)
        if ap not in seen:
            seen.add(ap)
            uniq.append(p)
    return uniq


def fragments(path: str, text: str) -> List[Tuple[int, str]]:
    """(frag_offset, css_text) pairs: whole file for CSS, <style> blocks for HTML."""
    if os.path.splitext(path)[1].lower() in (".html", ".htm"):
        return [(m.start(1), m.group(1)) for m in STYLE_BLOCK_RE.finditer(text)]
    return [(0, text)]


def band_segments(samples: List[float], decls: List[dict]) -> List[dict]:
    """Collapse sampled winners into contiguous effective segments."""
    segs: List[dict] = []
    for w in samples:
        cw = winner_at(decls, w)
        if cw is None:
            continue
        key = (cw["order"], cw["value"])
        if segs and segs[-1]["_key"] == key:
            segs[-1]["hi"] = w
            continue
        if segs:
            segs[-1]["hi"] = max(segs[-1]["hi"], w)
        segs.append({"_key": key, "lo": w, "hi": w, "value": cw["value"],
                     "selector": cw["selector"], "line": cw["line"],
                     "file": cw.get("file", ""), "target": cw.get("target", ""),
                     "media": cw["media"], "important": cw["important"]})
    for s in segs:
        s.pop("_key", None)
    return segs


def audit_paths(paths: List[str], args) -> Tuple[dict, List[dict]]:
    decls_all: List[dict] = []
    files_scanned = 0
    census = {"auto": 0, "keyword": 0, "var_unresolved": 0, "other_value": 0,
              "nested_rule_blocks": 0, "at_wrappers_opaque": 0,
              "selector_lists_expanded": 0, "style_blocks": 0}
    for path in paths:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            print(f"{TOOL}: cannot read {path}: {exc}", file=sys.stderr)
            raise
        files_scanned += 1
        for frag_off, frag in fragments(path, text):
            if frag_off:
                census["style_blocks"] += 1
            decls, cen = parse_stylesheet(frag, args.rem_px)
            prefix_lines = text.count("\n", 0, frag_off)
            for d in decls:
                d["line"] += prefix_lines
                d["file"] = path
            census["nested_rule_blocks"] += cen["nested_rule_blocks"]
            census["at_wrappers_opaque"] += cen["at_wrappers_opaque"]
            census["selector_lists_expanded"] += cen["selector_lists_expanded"]
            decls_all.extend(decls)

    for d in decls_all:
        if d["kind"] == "auto":
            census["auto"] += 1
        elif d["kind"] == "keyword":
            census["keyword"] += 1
        elif d["kind"] == "var_unresolved":
            census["var_unresolved"] += 1
        elif d["kind"] == "other":
            census["other_value"] += 1

    findings: List[dict] = []
    judged = [d for d in decls_all if not d["opaque"] and d["kind"] == "int"]

    def emit(code: str, sev: str, rec: dict, detail: str, **extra) -> None:
        row = {"law": code, "law_name": LAW_NAMES[code], "severity": sev,
               "file": rec.get("file", ""), "line": rec.get("line", 0),
               "selector": rec.get("selector", ""),
               "target": rec.get("target", ""), "detail": detail}
        row.update(extra)
        findings.append(row)

    # L5: opaque-scoped z-index declarations (reasoned, never judged)
    for d in decls_all:
        if d["opaque"]:
            emit("L5", "advisory", d,
                 f"z-index: {d['raw']} sits in a scope with no static width "
                 f"ordering ({d['opaque_reason']}); excluded from L1-L4",
                 reason=d["opaque_reason"], media=d["media"])

    groups: Dict[Tuple[str, str], List[dict]] = {}
    for d in judged:
        groups.setdefault((d["file"], d["target"]), []).append(d)

    targets_scanned = len(groups)
    band_pairs = 0
    l4_tables = 0
    for (path, target) in sorted(groups):
        ds = sorted(groups[(path, target)], key=lambda d: d["order"])
        samples = sample_widths([(d["lo"], d["hi"]) for d in ds])
        segs = band_segments(samples, ds)

        # L1 dead band override: media-intent decl never wins inside its band
        for d in ds:
            if not d["media"]:
                continue  # base-scope duplicates belong to W324 C2's axis
            own = [w for w in samples if d["lo"] <= w <= d["hi"]]
            if any(winner_at(ds, w) is d for w in own):
                continue
            blockers: List[dict] = []
            for w in own:
                b = winner_at(ds, w)
                if b is not None and b is not d and b not in blockers:
                    blockers.append(b)
            blockers.sort(key=lambda b: b["line"])
            blk = blockers[0] if blockers else None
            emit("L1", "error", d,
                 f"z-index: {d['value']} on `{d['selector']}` "
                 f"[{fmt_band(d['lo'], d['hi'])}] never wins the cascade "
                 f"anywhere inside its own band — the effective value there "
                 f"is z-index: {blk['value'] if blk else '?'} from "
                 f"`{blk['selector'] if blk else '(none)'}`"
                 + (f" (line {blk['line']}, "
                    f"{'base scope' if not blk or not blk['media'] else ' + '.join(blk['media'])})"
                    if blk else "")
                 + ": unreachable declaration",
                 band=fmt_band(d["lo"], d["hi"]), dead_value=d["value"],
                 winner_selector=blk["selector"] if blk else None,
                 winner_line=blk["line"] if blk else None,
                 winner_value=blk["value"] if blk else None)
        for i, a in enumerate(ds):
            for b in ds[i + 1:]:
                if a["value"] == b["value"]:
                    continue
                ov = overlap_of((a["lo"], a["hi"]), (b["lo"], b["hi"]))
                if ov is None or a["media"] == [] or b["media"] == []:
                    continue
                band_pairs += 1
                if contains((a["lo"], a["hi"]), (b["lo"], b["hi"])) or \
                   contains((b["lo"], b["hi"]), (a["lo"], a["hi"])):
                    continue  # containment is L1/expected-responsive territory
                w = (ov[0] + ov[1]) / 2.0
                cw = winner_at(ds, w)
                loser = b if cw is a else a
                decide = ("source order" if a["spec"] == b["spec"]
                          else "specificity")
                emit("L2", "error", a if a["order"] <= b["order"] else b,
                     f"`{a['selector']}` z-index: {a['value']} "
                     f"[{fmt_band(a['lo'], a['hi'])}] and `{b['selector']}` "
                     f"z-index: {b['value']} [{fmt_band(b['lo'], b['hi'])}] "
                     f"both claim {fmt_band(*ov)}; {decide} resolves the "
                     f"overlap to z-index: {cw['value']} "
                     f"(`{cw['selector']}`, line {cw['line']}) — "
                     f"`{loser['selector']}` loses the band it asked for",
                     overlap=fmt_band(*ov), boundary_touch=(ov[0] == ov[1]),
                     winner_selector=cw["selector"], winner_value=cw["value"],
                     loser_selector=loser["selector"], loser_value=loser["value"])
        # L3 / L4 on effective segments
        won = [s for s in segs if s["value"] is not None]
        vals = sorted({s["value"] for s in won})
        if any(v < 0 for v in vals) and any(v >= 0 for v in vals):
            neg = next(s for s in won if s["value"] < 0)
            pos = next(s for s in won if s["value"] >= 0)
            emit("L3", "error", neg if neg["line"] <= pos["line"] else pos,
                 f"effective tier for target `{target}` crosses zero across "
                 f"viewport width: {fmt_band(neg['lo'], neg['hi'])} -> "
                 f"z-index: {neg['value']} (`{neg['selector']}`) vs "
                 f"{fmt_band(pos['lo'], pos['hi'])} -> z-index: {pos['value']} "
                 f"(`{pos['selector']}`) — one side of the breakpoint renders "
                 f"the element behind the root background",
                 neg_band=fmt_band(neg["lo"], neg["hi"]),
                 pos_band=fmt_band(pos["lo"], pos["hi"]))
        seq: List[int] = []
        for s in won:  # collapse consecutive equal tiers
            if not seq or seq[-1] != s["value"]:
                seq.append(s["value"])
        asc = all(x < y for x, y in zip(seq, seq[1:]))
        desc = all(x > y for x, y in zip(seq, seq[1:]))
        if len(seq) > 1 and not (asc or desc):
            # tier reverses direction across the ladder: relative stacking
            # order against any fixed sibling flips back at some width
            show = l4_tables < args.max_band_tables
            l4_tables += 1
            first = won[0]
            emit("L4", "advisory", first,
                 f"effective tier for target `{target}` is band-dependent "
                 f"and non-monotonic (" + " -> ".join(map(str, seq)) + "): "
                 + "; ".join(f"{fmt_band(s['lo'], s['hi'])} -> z-index: "
                             f"{s['value']}" for s in won[:6])
                 + ("..." if len(won) > 6 else ""),
                 segments=([{"band": fmt_band(s["lo"], s["hi"]),
                             "value": s["value"], "selector": s["selector"],
                             "line": s["line"]} for s in won] if show else []),
                 truncated=(not show))

    counts = {code: sum(1 for f in findings if f["law"] == code)
              for code in LAW_ORDER}
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = sum(1 for f in findings if f["severity"] == "advisory")
    env = {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "scope": {"inputs": paths, "files_scanned": files_scanned},
        "totals": {
            "z_index_declarations": len(decls_all),
            "judged": len(judged), "targets_scanned": targets_scanned,
            "overlapping_band_pairs": band_pairs,
            "findings": len(findings), "errors": errors,
            "advisories": advisories,
        },
        "by_law": counts,
        "census": census,
        "options": {"rem_px": args.rem_px,
                    "max_band_tables": args.max_band_tables,
                    "strict_advisories": args.strict_advisories},
        "findings": findings,
        "law_names": LAW_NAMES,
        "notes": [
            "Single-file cascade: link order between stylesheets is not "
            "modeled; collisions are reported per file + per final compound.",
            "Bands are endpoint-inclusive on both sides (CSS max-width/min-"
            "width both match AT the boundary), so adjacent breakpoints "
            "collide at one width — reported as boundary_touch.",
            "Screen media type assumed for bare screen/all queries; print "
            "and negated/only/comma queries are opaque (L5), never guessed.",
            "auto/inherit/initial/revert/unset/unresolved var() values are "
            "censused, not judged; stacking-CONTEXT creation (opacity, "
            "transform, filter, isolation, will-change, contain) is owned "
            "by scripts/portfolio_zindex_layer_map_cli.py (W324).",
            "CSS nesting is joined as implicit-descendant for specificity; "
            "the &-relative form is normalized away at the final compound.",
            "Pseudo-class and media-type conditions beyond width are not "
            "modeled; a band is a width interval only.",
        ],
    }
    return env, findings


def render_md(env: dict, title: str) -> str:
    t = env["totals"]
    L: List[str] = [f"# {title}", "",
                    f"Tool: `{env['tool']}` v{env['version']} · schema "
                    f"`{env['schema']}`", "",
                    f"**Files scanned:** {env['scope']['files_scanned']} · "
                    f"z-index declarations: {t['z_index_declarations']} "
                    f"(judged {t['judged']}) · targets: {t['targets_scanned']} "
                    f"· overlapping band pairs: {t['overlapping_band_pairs']}",
                    "",
                    f"**Findings:** {t['findings']} "
                    f"({t['errors']} error / {t['advisories']} advisory)", "",
                    "| law | name | severity | count |", "|---|---|---|---|"]
    for code in LAW_ORDER:
        L.append(f"| {code} | `{env['law_names'][code]}` | "
                 f"{'error' if code in ERROR_LAWS else 'advisory'} | "
                 f"{env['by_law'][code]} |")
    c = env["census"]
    L += ["", f"Census: auto {c['auto']} · global keywords {c['keyword']} · "
              f"unresolved var() {c['var_unresolved']} · other {c['other_value']}"
              f" · @layer/@supports/@container-wrapped rules "
              f"{c['at_wrappers_opaque']} · <style> blocks {c['style_blocks']}", ""]
    errs = [f for f in env["findings"] if f["severity"] == "error"]
    advs = [f for f in env["findings"] if f["severity"] == "advisory"]
    L += ["## Errors", ""]
    if not errs:
        L.append("None.")
    for f in errs:
        L.append(f"- **{f['law']}** `{f['file']}:{f['line']}` — {f['detail']}")
    L += ["", "## Advisories", ""]
    if not advs:
        L.append("None.")
    for f in advs[:40]:
        L.append(f"- **{f['law']}** `{f['file']}:{f['line']}` — {f['detail']}")
    if len(advs) > 40:
        L.append(f"- … {len(advs) - 40} more (see --json)")
    L += ["", "## Modeling notes", ""]
    for n in env["notes"]:
        L.append(f"- {n}")
    L.append("")
    return "\n".join(L)


def _write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL, description="CSS z-index media-band collision reporter "
        "(W346). Offline, stdlib only.")
    ap.add_argument("files", nargs="*", help="CSS/HTML files to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory tree to walk for *.css / *.html")
    ap.add_argument("--rem-px", type=float, default=16.0,
                    help="px per rem/em in media queries (default 16)")
    ap.add_argument("--max-band-tables", type=int, default=12,
                    help="cap on L4 per-band tables (default 12)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also fail the exit code")
    ap.add_argument("--json", action="store_true", help="print JSON report")
    ap.add_argument("--md", action="store_true", help="print Markdown report")
    ap.add_argument("--json-out", metavar="PATH", help="write JSON report")
    ap.add_argument("--md-out", metavar="PATH", help="write Markdown report")
    ap.add_argument("--title", metavar="TEXT", default="CSS z-index layer "
                    "collision audit", help="Markdown report title")
    ap.add_argument("--quiet", action="store_true", help="suppress summary")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(argv)
    if args.version:
        print(f"{TOOL} {VERSION} (schema {SCHEMA})")
        return 0
    try:
        paths = collect_paths(args.files, args.root)
        env, findings = audit_paths(paths, args)
    except (OSError, FileNotFoundError) as exc:
        print(f"{TOOL}: error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # fail closed, never trace back over findings
        print(f"{TOOL}: error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if not paths:
        if not args.quiet:
            print(f"{TOOL}: no input files (vacuous scope)")
        return 2
    if args.json_out:
        _write(args.json_out, json.dumps(env, indent=1, sort_keys=True) + "\n")
    if args.md_out:
        _write(args.md_out, render_md(env, args.title))
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    if args.md:
        print(render_md(env, args.title))
    if not args.quiet and not args.json and not args.md:
        t = env["totals"]
        print(f"{TOOL}: {t['findings']} finding(s) "
              f"({t['errors']} error / {t['advisories']} advisory) across "
              f"{env['scope']['files_scanned']} file(s), "
              f"{t['z_index_declarations']} z-index declaration(s)")
        for code in LAW_ORDER:
            if env["by_law"][code]:
                print(f"  {code} {LAW_NAMES[code]}: {env['by_law'][code]}")
    t = env["totals"]
    if t["errors"] or (args.strict_advisories and t["advisories"]):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
