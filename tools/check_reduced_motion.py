#!/usr/bin/env python3
"""Reduced-motion guard checker: does every animation have a fallback? (CSS->MD)

Schema ``l3-portfolio/reduced-motion/v1``. Exit ``0`` clean, ``2`` findings,
``1`` usage or read error.

The question this CLI answers for a stylesheet tree is narrow: **when a visitor
asks the device for less motion, does anything still move?** A stylesheet can
declare a ``@keyframes`` animation, a ``transition``, or an infinite
``animation-iteration-count`` and never mention ``prefers-reduced-motion`` at
all, and the defect is invisible to every other checker in this repo —
``check_print_media_rules.py`` (W189) owns the print plane,
``dark_token_parity.py`` (W190) owns the colour-scheme plane, and
``check_css_custom_props.py`` (W176) owns the declares/uses axis. None of them
look at motion. This tool owns that axis.

Plane law
---------
A declaration's plane is decided by whether an enclosing ``@media`` EXPLICITLY
MENTIONS ``prefers-reduced-motion``, exactly as W190 does for
``prefers-color-scheme``:

* top level, or a query that never names the feature (``max-width``,
  ``screen``, ``print``) -> **motion plane**: the animation runs for every
  visitor, including one who asked for less motion.
* mentions the feature and reaches ``reduce`` -> **fallback plane**: this is the
  override that answers the request. The bare form ``@media
  (prefers-reduced-motion)`` is equivalent to ``: reduce`` (MDN), so it lands
  here too — a tool that read the bare form as ``no-preference`` would report
  every bare fallback as missing.
* mentions the feature and reaches ``no-preference`` -> **motion plane**: the
  block is scoped to visitors who want motion, so it needs no fallback of its
  own. This is the *opposite* of W190's colour plane, where a bare
  ``(prefers-color-scheme)`` reaches light *and* dark.
* mentions the feature and reaches both -> **clobber plane**: satisfies neither,
  because the query list is a union and a rule inside it cannot tell which
  visitor it is serving.
* mentions the feature and reaches ``reduce`` only, but is negated or
  combined so that it also reaches ``no-preference`` -> clobber.

Nested ``@media`` blocks INTERSECT their feature sets rather than overwriting,
so ``@media (prefers-reduced-motion: no-preference) { @media
(prefers-reduced-motion: reduce) { … } }`` is a clobber, and
``@media screen { @media (prefers-reduced-motion: reduce) { … } }`` narrows to a
real fallback.

Neutralisation
--------------
A fallback is only a fallback if it actually stops the motion. Inside the
fallback plane a declaration neutralises its family when it is one of:

* ``animation: none`` / ``animation-name: none`` / ``animation-duration: 0s``
  (any zero time) / ``animation-play-state: paused`` /
  ``animation-iteration-count: 1`` — a paused animation holds one static frame,
  which is the accepted reduced-motion spelling;
* ``transition: none`` / ``transition-property: none`` /
  ``transition-duration: 0s``.

A neutraliser counts as coverage only when all three agree:

* **same family** — an animation fallback never neutralises a transition and
  vice versa;
* **same selector** — ``selector_covers`` matches exactly per compound, with
  ``*`` covering everything and a comma list matching per compound. Matching is
  deliberately conservative: ``.card:hover`` covers ``.card:hover`` but not
  ``.card``, and ``.wrap .card`` covers ``.wrap .card`` but not ``.card``, so a
  narrower fallback leaves the base state reported rather than silently assumed
  guarded;
* **the neutraliser must win the cascade** — importance outranks specificity
  and source order within one origin, so an ``!important`` motion beats a plain
  fallback and is still reported as unguarded.

``animation-duration: 0.01ms`` counts as zero for neutralisation, but Chrome's
Modern Web Guidance warns against applying it *globally* because it can make an
animation feel **more** jarring — that spelling raises advisory ``A7``.

Only **spatial** motion is guarded. Chrome's guidance is explicit: "keep
non-motion transitions (such as ``color`` or ``background-color`` changes on
links and buttons) enabled; only dampen or disable spatial movement, scaling,
rotation, or persistent animations." A transition whose property list is
entirely non-spatial therefore never raises ``M2``.

Laws
----
``M1 animation_unreduced``        an unscoped animation no reduce-plane rule
                                  neutralises
``M2 transition_unreduced``       an unscoped **spatial** transition no
                                  reduce-plane rule neutralises
``M3 reduced_motion_block_empty`` a fallback block that declares nothing
``M4 motion_file_unreduced``      a file with unguarded motion and no fallback
``M5 infinite_motion_unreduced``  ``animation-iteration-count: infinite`` on the
                                  motion plane — the strongest vestibular trigger
``M6 keyframes_unreferenced``     ``@keyframes`` declared but never used
``M7 clobber_plane``              a block that mentions the feature and reaches
                                  both ``reduce`` and ``no-preference``
``M8 brace_unbalanced``           a block whose braces do not close
``M9 declaration_malformed``      a declaration with no ``:`` separator
``M10 comment_unterminated``      a ``/*`` with no matching ``*/``
``M11 fallback_re_enables_motion`` a reduce-plane block that introduces motion
                                  and neutralises nothing

Advisories (never change the exit code)
---------------------------------------
``A1 fallback_does_not_neutralise``  a fallback block declaring only
                                     non-motion properties
``A2 bare_reduced_motion_form``      ``@media (prefers-reduced-motion)`` written
                                     without the ``: reduce`` value
``A3 motion_only_under_no_preference``  opt-in motion with no fallback — legal,
                                     but worth seeing
``A4 long_duration_unreduced``       an unreduced animation longer than
                                     ``--max-duration`` (default 2s)
``A5 reduced_motion_not_screen``     a fallback block gated on ``print``
``A6 keyframes_name_mismatch``       an ``animation`` names a keyframes differing
                                     only in case — CSS names are
                                     case-sensitive, so it never resolves
``A7 collapse_idiom_globally_applied``  the ``0.01ms`` compression idiom
"""

from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/reduced-motion/v1"

FEATURE = re.compile(r"\(\s*prefers-reduced-motion\s*(?::\s*([A-Za-z-]+)\s*)?\)",
                     re.IGNORECASE)
KEYFRAMES = re.compile(r"@keyframes\s+([-A-Za-z0-9_]+)")
ANIMATION_NAME = re.compile(r"(?:^|[\s,])([-A-Za-z0-9_]+)(?:$|[\s,])")

# Properties that move something, and the families a fallback may neutralise.
ANIMATION_PROPS = ("animation", "animation-name", "animation-duration",
                   "animation-play-state", "animation-iteration-count")
TRANSITION_PROPS = ("transition", "transition-property", "transition-duration")
MOTION_PROPS = ANIMATION_PROPS + TRANSITION_PROPS

ZERO_TIME = re.compile(r"^0*(\.0*)?[a-z]*$|^0+$")
DEFAULT_MAX_DURATION_MS = 2000.0


# --------------------------------------------------------------------------
# comment masking
# --------------------------------------------------------------------------
def mask_comments(text: str) -> tuple[str, int | None]:
    """Blank every comment interior, preserving length and line breaks.

    Returns ``(masked, unterminated_line)``. Structural scanning runs on the
    masked text so a ``;``/``{``/``}`` inside a comment cannot split a block;
    offsets into the masked text index the raw text unchanged.
    """
    out = list(text)
    i = 0
    n = len(text)
    unterminated = None
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            stop = n if end == -1 else end + 2
            if end == -1:
                unterminated = text.count("\n", 0, i) + 1
            for j in range(i, stop):
                if out[j] != "\n":
                    out[j] = " "
            i = stop
            continue
        i += 1
    return "".join(out), unterminated


# --------------------------------------------------------------------------
# media queries
# --------------------------------------------------------------------------
def query_motion_plane(query: str) -> dict:
    """Classify a media query list against ``prefers-reduced-motion``.

    Returns ``{plane, mentions, reaches_reduce, reaches_no_preference,
    applies_to_screen, unknown, bare}`` where ``plane`` is one of ``motion``,
    ``fallback``, ``clobber`` or ``neutral``.
    """
    reaches_reduce = False
    reaches_no_pref = False
    mentions = False
    unknown = False
    bare = False
    applies_to_screen = False
    for part in (query or "").split(","):
        part = part.strip()
        if not part:
            continue
        tokens = part.split()
        negated = bool(tokens) and tokens[0].lower() == "not"
        if negated:
            tokens = tokens[1:]
        if tokens and tokens[0].lower() == "only":
            tokens = tokens[1:]
        mtype = "all"
        if tokens and not tokens[0].startswith("("):
            mtype = tokens[0].lower()
        if (mtype in ("all", "screen") and not negated) or \
           (mtype == "print" and negated):
            applies_to_screen = True
        match = FEATURE.search(part)
        if not match:
            # A query that never names the feature is the motion plane: the
            # animation runs for every visitor regardless of preference.
            continue
        mentions = True
        value = (match.group(1) or "").lower()
        if not value:
            bare = True
            # MDN: the bare form is equivalent to `: reduce`.
            reached = {"reduce"}
        elif value == "reduce":
            reached = {"reduce"}
        elif value == "no-preference":
            reached = {"no-preference"}
        else:
            unknown = True
            reached = set()
        if negated:
            reached = {"no-preference"} if reached == {"reduce"} else {"reduce"}
        if "reduce" in reached:
            reaches_reduce = True
        if "no-preference" in reached:
            reaches_no_pref = True
    if not mentions:
        plane = "motion"
    elif reaches_reduce and reaches_no_pref:
        plane = "clobber"
    elif reaches_reduce:
        plane = "fallback"
    elif reaches_no_pref:
        plane = "motion"
    else:
        plane = "clobber"
    return {"plane": plane, "mentions": mentions,
            "reaches_reduce": reaches_reduce,
            "reaches_no_preference": reaches_no_pref,
            "applies_to_screen": applies_to_screen, "unknown": unknown,
            "bare": bare}


def intersect(planes: list[dict]) -> dict:
    """Combine nested query classifications by intersection, not overwrite."""
    if not planes:
        return query_motion_plane("")
    out = {"plane": planes[0]["plane"], "mentions": False,
           "reaches_reduce": False, "reaches_no_preference": False,
           "applies_to_screen": False, "unknown": False, "bare": False}
    for p in planes:
        out["mentions"] = out["mentions"] or p["mentions"]
        out["unknown"] = out["unknown"] or p["unknown"]
        out["bare"] = out["bare"] or p["bare"]
        out["applies_to_screen"] = out["applies_to_screen"] or p["applies_to_screen"]
    if not out["mentions"]:
        out["plane"] = "motion"
        return out
    # Intersection: only features every enclosing block reaches survive.
    reduce_possible = all(p["reaches_reduce"] or not p["mentions"]
                          for p in planes)
    nopref_possible = all(p["reaches_no_preference"] or not p["mentions"]
                          for p in planes)
    if reduce_possible and nopref_possible:
        out["reaches_reduce"] = True
        out["reaches_no_preference"] = True
        out["plane"] = "clobber"
    elif reduce_possible:
        out["reaches_reduce"] = True
        out["plane"] = "fallback"
    elif nopref_possible:
        out["reaches_no_preference"] = True
        out["plane"] = "motion"
    else:
        out["plane"] = "clobber"
    return out


# --------------------------------------------------------------------------
# structural scan (same masked-cursor shape as W189/W190)
# --------------------------------------------------------------------------
class _Scanner:
    """Depth- and quote-aware cursor over the masked stylesheet."""

    def __init__(self, masked: str):
        self.s = masked
        self.newlines = [i for i, ch in enumerate(masked) if ch == "\n"]

    def line(self, offset: int) -> int:
        return bisect.bisect_right(self.newlines, offset - 1) + 1

    def next_structural(self, i: int, end: int) -> tuple[int, str]:
        """Return ``(offset, char)`` for the next ``{`` / ``;`` / ``}``."""
        depth = 0
        quote = ""
        while i < end:
            ch = self.s[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = ""
            elif ch in "\"'":
                quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            elif depth == 0 and ch in "{;}":
                return i, ch
            i += 1
        return -1, ""

    def match_brace(self, open_idx: int, end: int) -> int:
        depth = 0
        quote = ""
        i = open_idx
        while i < end:
            ch = self.s[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = ""
            elif ch in "\"'":
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        return -1


def _declaration(raw_chunk: str) -> tuple[str, str]:
    """Split one raw declaration chunk into ``(property, value)``."""
    masked, _ = mask_comments(raw_chunk)
    if ":" not in masked:
        return "", masked.strip()
    prop, _, value = masked.partition(":")
    return prop.strip().lower(), value.strip()


def parse_body(sc: _Scanner, raw: str, start: int, end: int) -> tuple[list, list]:
    """Split a block body into ``(declarations, child_nodes)``."""
    decls: list[dict] = []
    children: list[dict] = []
    i = start

    def chunk(lo: int, hi: int) -> dict | None:
        head = lo
        while head < hi and sc.s[head] in " \t\r\n":
            head += 1
        if head >= hi:
            return None
        return {"raw": raw[lo:hi], "offset": head, "span": hi - head,
                "line": sc.line(head)}

    while i < end:
        off, ch = sc.next_structural(i, end)
        if off == -1:
            row = chunk(i, end)
            if row is not None:
                decls.append(row)
            break
        if ch == ";":
            row = chunk(i, off)
            if row is not None:
                decls.append(row)
            i = off + 1
            continue
        if ch == "}":
            i = off + 1
            continue
        close = sc.match_brace(off, end)
        if close == -1:
            children.append({"kind": "unbalanced",
                             "prelude": sc.s[i:off].strip(),
                             "line": sc.line(i), "start": i, "end": end,
                             "decls": [], "children": []})
            break
        children.append({"kind": "at" if sc.s[i:off].strip().startswith("@")
                         else "rule",
                         "prelude": sc.s[i:off].strip(), "line": sc.line(i),
                         "start": i, "end": close, "decls": [], "children": []})
        child = children[-1]
        child["decls"], grand = parse_body(sc, raw, off + 1, close)
        child["children"] = grand
        i = close + 1
    return decls, children


def parse_stylesheet(raw: str) -> dict:
    masked, unterminated = mask_comments(raw)
    sc = _Scanner(masked)
    decls, children = parse_body(sc, raw, 0, len(masked))
    return {"scanner": sc, "masked": masked, "top_decls": decls,
            "nodes": children, "unterminated_comment": unterminated}


# --------------------------------------------------------------------------
# motion collection
# --------------------------------------------------------------------------
def _is_zero_time(value: str) -> bool:
    """True for ``0``, ``0s``, ``0ms``, ``0.01ms``, ``.000s`` — any collapsed time."""
    v = value.strip().lower()
    if not v:
        return False
    m = re.match(r"^([-+]?[0-9]*\.?[0-9]+)(ms|s|)$", v)
    if not m:
        return False
    try:
        num = float(m.group(1))
    except ValueError:
        return False
    return num <= 0.01


def _duration_ms(value: str) -> float | None:
    """Milliseconds for a time value, or None when it is not a time."""
    v = value.strip().lower()
    m = re.match(r"^([-+]?[0-9]*\.?[0-9]+)(ms|s)$", v)
    if not m:
        return None
    num = float(m.group(1))
    return num if m.group(2) == "ms" else num * 1000.0


def _first_duration_ms(value: str) -> float | None:
    """First time token inside a shorthand, or None.

    ``_duration_ms`` is anchored to the whole string, so ``animation: slide 4s
    ease-in-out`` would otherwise report no duration and A4 would silently
    never fire for shorthand spellings.
    """
    for tok in re.split(r"[\s,]+", value):
        ms = _duration_ms(tok)
        if ms is not None:
            return ms
    return None


def _family(prop: str) -> str | None:
    if prop in ANIMATION_PROPS or prop.startswith("animation-"):
        return "animation"
    if prop in TRANSITION_PROPS or prop.startswith("transition-"):
        return "transition"
    return None


def _moves(prop: str, value: str) -> bool:
    """True when this declaration actually introduces motion."""
    v = value.strip().lower()
    if not v:
        return False
    if prop == "animation":
        # `animation: none` is not motion; anything naming a keyframes is.
        return not re.search(r"(?:^|[\s,])none(?:$|[\s,])", v)
    if prop == "animation-name":
        return v != "none"
    if prop == "animation-duration":
        return not _is_zero_time(v)
    if prop == "animation-play-state":
        return v == "running"
    if prop == "animation-iteration-count":
        return v == "infinite"
    if prop == "transition":
        return not re.search(r"(?:^|[\s,])none(?:$|[\s,])", v)
    if prop == "transition-property":
        return v != "none"
    if prop == "transition-duration":
        return not _is_zero_time(v)
    return False


def _neutralises(prop: str, value: str) -> bool:
    """True when a fallback-plane declaration cancels motion in its family."""
    v = value.strip().lower()
    if not v:
        return False
    if prop in ("animation", "transition"):
        return bool(re.search(r"(?:^|[\s,])none(?:$|[\s,])", v))
    if prop in ("animation-name", "transition-property"):
        return v == "none"
    if prop in ("animation-duration", "transition-duration"):
        return _is_zero_time(v)
    if prop == "animation-play-state":
        return v == "paused"
    if prop == "animation-iteration-count":
        return v == "1"
    return False


def _important(value: str) -> bool:
    return "!important" in value.lower()


def _strip_important(value: str) -> str:
    return re.sub(r"!\s*important", "", value, flags=re.IGNORECASE).strip()


# Chrome's Modern Web Guidance: "only dampen or disable spatial movement,
# scaling, rotation, or persistent animations" and "keep non-motion transitions
# (such as `color` or `background-color`) enabled". A transition that only
# cross-fades a colour is not vestibular motion, so M2 must not flag it.
_NON_SPATIAL_PROPS = frozenset((
    "color", "background-color", "border-color", "outline-color",
    "text-decoration-color", "caret-color", "accent-color", "fill", "stroke",
    "opacity", "box-shadow", "text-shadow", "filter", "backdrop-filter",
    "visibility", "mix-blend-mode", "background-image", "background",
))


def _split_components(value: str) -> list[str]:
    """Split a shorthand on top-level commas, keeping parenthesised groups.

    ``cubic-bezier(.2,.8,.2,1)`` contains commas that are not component
    separators, so a naive ``split(",")`` would shatter it.
    """
    parts: list[str] = []
    depth = 0
    current = ""
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    parts.append(current)
    return [p.strip() for p in parts if p.strip()]


def _leading_property(component: str) -> str:
    """The property name of one ``transition`` shorthand component.

    MDN's syntax is ``<property> | <duration> | <easing> | <delay>`` in any
    order, so times, easing keywords and function calls (``var(--ease)``,
    ``cubic-bezier(...)``) are skipped rather than treated as property names.
    """
    for tok in component.split():
        if _duration_ms(tok) is not None:
            continue
        if tok in _ANIMATION_KEYWORDS:
            continue
        if "(" in tok or ")" in tok:
            continue
        return tok
    return ""


def _spatial(prop: str, value: str) -> bool:
    """True when a transition declaration moves or scales something.

    ``transition-property: all`` and a bare ``transition-duration`` (which
    defaults to ``all``) are spatial. A list of only non-spatial properties is
    not, so ``transition: color .3s, background-color .3s`` stays enabled under
    reduced motion by design — Chrome's Modern Web Guidance says to keep colour
    transitions running.

    Splitting the shorthand on whitespace alone made ``var(--l-ease)`` look
    like a property name and flagged colour-only transitions as spatial.
    """
    if prop not in ("transition", "transition-property", "transition-duration"):
        return True
    v = value.strip().lower()
    if not v:
        return False
    if prop == "transition-duration":
        return True
    if prop == "transition-property":
        parts = [p.strip() for p in v.split(",") if p.strip()]
    else:
        parts = [_leading_property(component) for component in
                 _split_components(v)]
    parts = [p for p in parts if p]
    if not parts:
        return True
    return any(p == "all" or p not in _NON_SPATIAL_PROPS for p in parts)


def _is_collapse_idiom(value: str) -> bool:
    """True for the tiny-nonzero ``0.01ms`` spelling Chrome warns about.

    A zero time removes motion; a tiny nonzero time *keeps* the animation and
    compresses it, which Chrome reports can make an animation feel more jarring
    rather than less. Only the global spelling is the anti-pattern.
    """
    ms = _duration_ms(value.strip().lower())
    return ms is not None and 0.0 < ms <= 1.0


def _norm_selector(sel: str) -> str:
    return re.sub(r"\s+", " ", (sel or "").strip()).lower()


def selector_covers(fallback_selector: str, motion_selector: str) -> bool:
    """True when a reduce-plane rule's selector covers the motion rule's.

    A universal selector ``*`` (with or without pseudo-elements) covers every
    scope, which is what makes the common one-line global fallback work:
    ``@media (prefers-reduced-motion: reduce) { * { animation: none !important } }``.
    Otherwise matching is exact per comma compound, as in W190: a fallback on
    ``.card`` does not cover an animation on ``.nav``, and reporting that gap is
    the point of M1 rather than a limitation of it.
    """
    f_parts = [p.strip() for p in _norm_selector(fallback_selector).split(",")
               if p.strip()]
    if any(p == "*" or p.startswith("*,") or re.fullmatch(r"\*::?[a-z-]+", p)
           for p in f_parts):
        return True
    m_parts = [p.strip() for p in _norm_selector(motion_selector).split(",")
               if p.strip()]
    return any(fp == mp for fp in f_parts for mp in m_parts)


def collect(sheet: dict, max_duration_ms: float) -> dict:
    """Walk the parsed tree and record motion, neutralisers, blocks, errors.

    Every motion record carries the plane its enclosing blocks leave it in and
    whether any enclosing block *mentions* the feature — the distinction that
    separates "runs for everyone" (M1/M2 fire) from "opt-in motion scoped to
    ``no-preference``" (A3 only).
    """
    motions: list[dict] = []
    neutralisers: list[dict] = []
    keyframes: list[dict] = []
    blocks: list[dict] = []
    errors: list[dict] = []

    def walk(nodes: list[dict], planes: list[dict]) -> None:
        for node in nodes:
            if node["kind"] == "unbalanced":
                errors.append({"kind": "M8 brace_unbalanced",
                               "line": node["line"],
                               "detail": f"unclosed block: "
                                         f"{node['prelude'][:60]}"})
                continue
            prelude = node["prelude"]
            low = prelude.lower()
            if node["kind"] == "at" and low.startswith("@media"):
                query = prelude[low.index("@media") + len("@media"):]
                planes = planes + [query_motion_plane(query)]
                blocks.append({"kind": "media", "line": node["line"],
                               "query": query.strip(),
                               "plane": intersect(planes)["plane"],
                               "bare": any(p["bare"] for p in planes)})
                walk(node["children"], planes)
                planes = planes[:-1]
                continue
            if node["kind"] == "at" and low.startswith("@keyframes"):
                names = KEYFRAMES.findall(prelude)
                keyframes.append({"name": names[0] if names else "",
                                  "line": node["line"]})
                # Keyframe stops are declaration lists, not style rules: their
                # bodies define motion and can never be a fallback.
                for decl in node["decls"]:
                    prop, value = _declaration(decl["raw"])
                    if not prop:
                        errors.append({"kind": "M9 declaration_malformed",
                                       "line": decl["line"],
                                       "detail": value[:60] or "(empty)"})
                walk(node["children"], planes)
                continue
            if node["kind"] == "at":
                # @supports / @layer / @container narrow scope without touching
                # the motion plane: recurse carrying the inherited planes.
                walk(node["children"], planes)
                continue

            # A style rule: record its declarations against the inherited plane.
            info = intersect(planes) if planes else \
                {"plane": "motion", "mentions": False}
            plane = info["plane"]
            mentions = info["mentions"]
            rule_motion = False
            rule_neutralise = False
            for decl in node["decls"]:
                prop, value = _declaration(decl["raw"])
                if not prop:
                    errors.append({"kind": "M9 declaration_malformed",
                                   "line": decl["line"],
                                   "detail": value[:60] or "(empty)"})
                    continue
                fam = _family(prop)
                if fam is None:
                    continue
                bare_value = _strip_important(value)
                if _moves(prop, bare_value):
                    rule_motion = True
                    motions.append({
                        "line": decl["line"], "prop": prop, "value": value,
                        "plane": plane, "mentions": mentions, "family": fam,
                        "selector": prelude[:80],
                        "spatial": _spatial(prop, bare_value),
                        "collapse": _is_collapse_idiom(bare_value),
                        "important": _important(value),
                        # The `animation` / `transition` shorthands carry the
                        # time too, so measure any motion value — gating on
                        # `prop.endswith("duration")` silently disabled A4 for
                        # every shorthand in the file.
                        "duration_ms": _first_duration_ms(bare_value),
                    })
                if _neutralises(prop, bare_value):
                    rule_neutralise = True
                    neutralisers.append({
                        "line": decl["line"], "prop": prop, "value": value,
                        "family": fam, "plane": plane,
                        "selector": prelude[:80],
                        "collapse": _is_collapse_idiom(bare_value),
                        "important": _important(value),
                    })
            if node["children"]:
                walk(node["children"], planes)
            if plane == "fallback":
                if not node["decls"]:
                    blocks.append({"kind": "empty_fallback",
                                   "line": node["line"],
                                   "selector": prelude[:80]})
                elif not rule_neutralise:
                    blocks.append({"kind": "re_enables" if rule_motion
                                   else "inert_fallback",
                                   "line": node["line"],
                                   "selector": prelude[:80]})

    walk(sheet["nodes"], [])
    if sheet["unterminated_comment"] is not None:
        errors.append({"kind": "M10 comment_unterminated",
                       "line": sheet["unterminated_comment"],
                       "detail": "a /* has no matching */"})
    for decl in sheet["top_decls"]:
        prop, value = _declaration(decl["raw"])
        if not prop:
            errors.append({"kind": "M9 declaration_malformed",
                           "line": decl["line"],
                           "detail": value[:60] or "(empty)"})
    return {"motions": motions, "neutralisers": neutralisers,
            "keyframes": keyframes, "blocks": blocks, "errors": errors,
            "max_duration_ms": max_duration_ms}


# --------------------------------------------------------------------------
# laws
# --------------------------------------------------------------------------
_ANIMATION_KEYWORDS = frozenset((
    "none", "infinite", "alternate", "alternate-reverse", "reverse",
    "forwards", "backwards", "both", "running", "paused", "linear", "ease",
    "ease-in", "ease-out", "ease-in-out", "step-start", "step-end", "normal",
    "initial", "inherit", "unset", "revert", "revert-layer", "slow", "fast",
))


def apply_laws(path: str, data: dict) -> tuple[list, list]:
    """Turn collected motion into findings and advisories."""
    findings: list[dict] = []
    advisories: list[dict] = []

    def add(kind: str, line: int, detail: str, **extra) -> None:
        row = {"file": path, "line": line, "kind": kind, "detail": detail}
        row.update(extra)
        (findings if kind[0] == "M" else advisories).append(row)

    motions = data["motions"]
    neutralisers = data["neutralisers"]
    blocks = data["blocks"]
    fallbacks = [n for n in neutralisers if n["plane"] == "fallback"]

    def guarded(motion: dict) -> bool:
        """True when a reduce-plane rule neutralises this motion's family.

        The neutraliser must also WIN the cascade. An ``!important`` motion
        declaration outranks a plain fallback whatever the specificity or source
        order, so a fallback that loses the importance contest guards nothing —
        reporting it as guarded would be a false negative (CSS Cascade:
        importance outranks specificity and order within one origin).
        """
        return any(n["family"] == motion["family"]
                   and selector_covers(n["selector"], motion["selector"])
                   and not (motion.get("important")
                            and not n.get("important"))
                   for n in fallbacks)

    # M1 / M2 / M5 / A4: motion that runs for every visitor.
    # A motion declaration inside a `no-preference` block is opt-in — a reduced
    # visitor never matches it — so it is exempt from M1/M2 and reported by A3.
    unscoped = [m for m in motions if m["plane"] == "motion"
                and not m["mentions"]]
    # A non-spatial transition (colour, opacity, shadow) is not vestibular
    # motion: Chrome's guidance says keep those enabled under reduced motion,
    # so M2 fires only on transitions that move or scale something.
    unguarded = [m for m in unscoped
                 if not guarded(m)
                 and (m["family"] == "animation" or m["spatial"])]
    for m in unguarded:
        if m["family"] == "animation":
            add("M1 animation_unreduced", m["line"],
                f"`{m['prop']}: {m['value']}` runs for every visitor; no "
                f"reduce-plane rule neutralises it",
                prop=m["prop"], value=m["value"], selector=m["selector"])
        else:
            add("M2 transition_unreduced", m["line"],
                f"`{m['prop']}: {m['value']}` moves something for every "
                f"visitor; no reduce-plane rule neutralises it",
                prop=m["prop"], value=m["value"], selector=m["selector"])
        if m["prop"] == "animation-iteration-count" and \
           m["value"].strip().lower() == "infinite":
            add("M5 infinite_motion_unreduced", m["line"],
                "`animation-iteration-count: infinite` never stops — the "
                "strongest vestibular trigger of the four",
                selector=m["selector"])
        elif m["prop"] == "animation" and \
           re.search(r"(?:^|[\s,])infinite(?:$|[\s,])",
                     m["value"].strip().lower()):
            # The shorthand spelling is the common one; M5 must not only catch
            # the longhand.
            add("M5 infinite_motion_unreduced", m["line"],
                "the `animation` shorthand ends in `infinite`, so the motion "
                "never stops — the strongest vestibular trigger of the four",
                selector=m["selector"])
        dur = m.get("duration_ms")
        if dur is not None and dur > data["max_duration_ms"]:
            add("A4 long_duration_unreduced", m["line"],
                f"unreduced duration {dur:g}ms exceeds "
                f"{data['max_duration_ms']:g}ms",
                duration_ms=dur, selector=m["selector"])

    # M4: the file as a whole never answers the reduced-motion request.
    if unguarded and not fallbacks:
        add("M4 motion_file_unreduced", min(m["line"] for m in unguarded),
            f"{len(unguarded)} motion declaration(s) and zero reduce-plane "
            f"neutralisers in this file")

    # A7: the `0.01ms` collapse idiom. Chrome warns against it as a *global*
    # reduced-motion strategy, so it belongs to the fallback plane, not the
    # motion plane — a motion-plane `0.01ms` is already zero for M1 purposes.
    for n in fallbacks:
        if n.get("collapse"):
            add("A7 collapse_idiom_globally_applied", n["line"],
                f"`{n['prop']}: {n['value']}` compresses rather than removes "
                f"the motion; Chrome's guidance says do not apply `0.01ms` "
                f"globally — slow the animation instead",
                prop=n["prop"], value=n["value"], selector=n["selector"])

    # M3 / M11 / A1: fallback blocks that do not do their job.
    for b in blocks:
        kind = b.get("kind")
        if kind == "empty_fallback":
            add("M3 reduced_motion_block_empty", b["line"],
                f"the reduce-plane block `{b['selector']}` declares nothing",
                selector=b["selector"])
        elif kind == "re_enables":
            add("M11 fallback_re_enables_motion", b["line"],
                f"`{b['selector']}` sits inside a reduce block but introduces "
                f"motion and neutralises nothing — the fallback re-enables it",
                selector=b["selector"])
        elif kind == "inert_fallback":
            add("A1 fallback_does_not_neutralise", b["line"],
                f"`{b['selector']}` is inside a reduce block but none of its "
                f"declarations cancel the motion", selector=b["selector"])

    # M7: a block that mentions the feature and reaches both values.
    for b in blocks:
        if b.get("kind") == "media" and b.get("plane") == "clobber":
            add("M7 clobber_plane", b["line"],
                f"`{b['query']}` reaches both `reduce` and `no-preference`, so "
                f"the block satisfies neither plane", query=b["query"])

    # A2: the bare form, which MDN makes equivalent to `: reduce`.
    for b in blocks:
        if b.get("kind") == "media" and b.get("bare") and \
           b.get("plane") == "fallback":
            add("A2 bare_reduced_motion_form", b["line"],
                "`@media (prefers-reduced-motion)` without `: reduce` — legal "
                "and equivalent, but the explicit value reads better",
                query=b["query"])

    # M6 / A6: keyframes reachability. CSS keyframe names are case-SENSITIVE, so
    # a case-differing reference is a silent mismatch, not a match.
    declared = {k["name"] for k in data["keyframes"] if k["name"]}
    declared_ci: dict[str, str] = {}
    for name in declared:
        declared_ci.setdefault(name.lower(), name)
    used: set[str] = set()
    for m in motions:
        if m["prop"] in ("animation", "animation-name"):
            for tok in re.split(r"[\s,()]+", m["value"]):
                tok = tok.strip()
                if tok and tok.lower() not in _ANIMATION_KEYWORDS \
                   and _duration_ms(tok) is None:
                    used.add(tok)
    for k in data["keyframes"]:
        if k["name"] and not any(u.lower() == k["name"].lower() for u in used):
            add("M6 keyframes_unreferenced", k["line"],
                f"`@keyframes {k['name']}` is declared but no animation in "
                f"this file names it", name=k["name"])
    for m in motions:
        if m["prop"] in ("animation", "animation-name"):
            for tok in re.split(r"[\s,()]+", m["value"]):
                tok = tok.strip()
                real = declared_ci.get(tok.lower())
                if real and real != tok:
                    add("A6 keyframes_name_mismatch", m["line"],
                        f"`{m['value']}` names `{tok}`, but the file declares "
                        f"`@keyframes {real}` — keyframe names are "
                        f"case-sensitive, so this never resolves",
                        value=m["value"], name=real)

    # A3: a file that opts some motion in with `no-preference` while leaving
    # other motion unscoped and unguarded. A purely opt-in file is Chrome's
    # *recommended* pattern, not a defect — only the mix is worth reporting.
    optin = [m for m in motions if m["plane"] == "motion" and m["mentions"]]
    if optin and unguarded:
        add("A3 motion_only_under_no_preference",
            min(m["line"] for m in optin),
            f"{len(optin)} motion declaration(s) are scoped to "
            f"`no-preference` while {len(unguarded)} more are unscoped with no "
            f"reduce block — use the opt-in pattern for all of them")

    # A5: a fallback block gated on print, where motion is rarely the problem.
    for b in blocks:
        if b.get("kind") == "media" and b.get("plane") == "fallback":
            q = (b.get("query") or "").lower()
            if "print" in q and "screen" not in q and "all" not in q:
                add("A5 reduced_motion_not_screen", b["line"],
                    f"`{b['query']}` narrows the fallback to print, where "
                    f"motion is rarely the problem", query=b["query"])

    findings.sort(key=lambda r: (r["line"], r["kind"]))
    advisories.sort(key=lambda r: (r["line"], r["kind"]))
    return findings, advisories


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------
def audit_file(path: str, max_duration_ms: float = DEFAULT_MAX_DURATION_MS
               ) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            raw = handle.read()
    except OSError as exc:
        return {"file": path, "error": str(exc), "findings": [],
                "advisories": [], "stats": {}, "keyframes": [],
                "motions": []}
    sheet = parse_stylesheet(raw)
    data = collect(sheet, max_duration_ms)
    findings, advisories = apply_laws(path, data)
    for err in data["errors"]:
        findings.append({"file": path, "line": err["line"],
                         "kind": err["kind"], "detail": err["detail"]})
    findings.sort(key=lambda r: (r["line"], r["kind"]))
    stats = {
        "motion_declarations": len(data["motions"]),
        # Same definition the laws use: motion plane AND no enclosing block
        # mentioning the feature. A `no-preference` rule is opt-in motion, not
        # an unreduced animation.
        "unscoped_motion": sum(1 for m in data["motions"]
                               if m["plane"] == "motion"
                               and not m["mentions"]),
        "reduce_neutralisers": sum(1 for n in data["neutralisers"]
                                   if n["plane"] == "fallback"),
        "reduce_blocks": sum(1 for b in data["blocks"]
                             if b.get("kind") == "media"
                             and b.get("plane") == "fallback"),
        "keyframes": len(data["keyframes"]),
    }
    return {"file": path, "error": None, "findings": findings,
            "advisories": advisories, "stats": stats,
            "keyframes": data["keyframes"], "motions": data["motions"]}


def audit(paths: list[str],
          max_duration_ms: float = DEFAULT_MAX_DURATION_MS) -> dict:
    """Audit every stylesheet in ``paths``."""
    results = [audit_file(p, max_duration_ms) for p in paths]
    findings = [f for r in results for f in r["findings"]]
    advisories = [a for r in results for a in r["advisories"]]
    errors = [{"file": r["file"], "detail": r["error"]}
              for r in results if r["error"]]
    by_kind: dict[str, int] = {}
    for item in findings + advisories:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "config": {"max_duration_ms": max_duration_ms},
        "files": [{"file": r["file"], **r["stats"]} for r in results],
        "errors": errors,
        "findings": findings,
        "advisories": advisories,
        "keyframes": [dict(k, file=f["file"]) for f in results
                      for k in f["keyframes"]],
        "motions": [dict(m, file=f["file"]) for f in results
                    for m in f["motions"]],
        "by_kind": dict(sorted(by_kind.items())),
        "counts": {"files": len(results), "findings": len(findings),
                   "advisories": len(advisories), "errors": len(errors)},
    }


def _md_cell(text: object) -> str:
    """Render one Markdown table cell: collapse whitespace, then escape pipes.

    A CSS declaration may span several source lines — wrapped ``transition:``
    lists are common — and a raw newline inside a table cell splits that row in
    two, silently corrupting the report. Every whitespace run therefore
    collapses to a single space before the pipe is escaped. The JSON payload
    keeps the value verbatim; only the Markdown surface is normalised.
    """
    return " ".join(str(text).split()).replace("|", chr(92) + "|")


def render_md(payload: dict) -> str:
    c = payload["counts"]
    out = [
        "# Reduced-motion guard audit",
        "",
        f"- files: {c['files']}",
        f"- findings: {c['findings']} · advisories: {c['advisories']} · "
        f"read errors: {c['errors']}",
        f"- long-duration threshold: {payload['config']['max_duration_ms']:g}ms",
        "",
    ]
    for title, rows in (("Findings", payload["findings"]),
                        ("Advisories", payload["advisories"])):
        out += ["", f"## {title}", ""]
        if rows:
            out += ["| file | line | kind | detail |", "|---|---|---|---|"]
            out += [f"| `{r['file']}` | {r['line']} | {r['kind']} | "
                    f"{_md_cell(r['detail'])} |"
                    for r in rows]
        else:
            out.append("_none_")
    if payload["errors"]:
        out += ["", "## Read errors", ""]
        out += [f"- `{e['file']}`: {e['detail']}" for e in payload["errors"]]
    out += ["", "## Motion declarations", "",
            "| file | line | property | value | plane | spatial |",
            "|---|---|---|---|---|---|"]
    if payload["motions"]:
        for m in payload["motions"]:
            value = _md_cell(m["value"])
            out.append(f"| `{m['file']}` | {m['line']} | `{m['prop']}` | "
                       f"`{value}` | {m['plane']} | "
                       f"{'yes' if m.get('spatial', True) else 'no'} |")
    else:
        out.append("| — | — | _none_ | — | — | — |")
    return "\n".join(out) + "\n"


def _collect(root: str) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower().endswith(".css"):
                found.append(os.path.join(dirpath, name))
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--root")
    ap.add_argument("--max-duration", type=float,
                    default=DEFAULT_MAX_DURATION_MS,
                    help="advisory threshold in ms (default 2000)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.max_duration <= 0:
        print("error: --max-duration must be positive", file=sys.stderr)
        return 1

    paths = list(args.file)
    if args.root:
        if not os.path.isdir(args.root):
            print(f"error: root not a directory: {args.root}", file=sys.stderr)
            return 1
        paths += _collect(args.root)
    if not paths:
        print("error: pass --root and/or --file", file=sys.stderr)
        return 1
    for path in paths:
        if not os.path.isfile(path):
            print(f"error: not a file: {path}", file=sys.stderr)
            return 1

    payload = audit(paths, args.max_duration)
    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        if args.md or not args.json:
            print(render_md(payload), end="")
    if payload["errors"]:
        return 1
    return 2 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())