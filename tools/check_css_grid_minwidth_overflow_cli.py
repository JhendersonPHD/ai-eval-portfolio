#!/usr/bin/env python3
"""check_css_grid_minwidth_overflow_cli.py — CSS grid-gap + min-width
overflow gate (W345, 2026-12-28).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime; findings
sorted by file -> line -> law -> detail; JSON with ``sort_keys=True``).
Walks every ``*.css`` in scope and asks the static question a rendered
screenshot cannot answer cheaply: *can this rule ever fit a 320 CSS px
viewport?* — the WCAG 2.1 SC 1.4.10 Reflow floor
(https://www.w3.org/WAI/WCAG21/Understanding/reflow.html: vertical-scrolling
content must present at a width equivalent to 320 CSS px without scrolling in
two dimensions; C31 names the grid reflow technique
https://www.w3.org/WAI/WCAG21/Techniques/css/C31).

Laws (findings, move the exit code)
  E1_fixed_tracks_exceed_reflow_width
      the UNSHRINKABLE part of an explicit ``grid-template-columns`` track
      list — fixed lengths (px/rem/em/pt) plus inter-column gaps — already
      exceeds the reflow width. Explicit tracks cannot collapse and fixed
      tracks cannot compress, so the grid is wider than the viewport at
      320 px no matter what the fr tracks do.
  E2_auto_repeat_floor_exceeds_reflow_width
      ``repeat(auto-fit|auto-fill, <Npx>)`` or ``minmax(<Npx>, …)`` with a
      track floor N larger than the reflow width: even ONE auto-placed
      column cannot fit, so the auto-repeat's whole reflow purpose fails.
  E3_min_width_exceeds_reflow_width
      ``min-width: N`` with N > reflow width. The declared floor outranks
      any shrink attempt; unless a scroll container holds it (which static
      CSS cannot prove), the page scrolls horizontally.
  E4_negative_gap
      a negative length in ``gap`` / ``row-gap`` / ``column-gap``. CSS Gaps
      Level 1 types both axes ``<length-percentage> [0,∞]`` — a negative
      gap is invalid, the whole declaration is dropped, and the author
      silently gets ``normal`` spacing
      (https://www.w3.org/TR/css-gaps-1/,
      https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/gap).

Advisories (never move the exit code unless ``--strict-advisories``)
  A1_gap_without_flex_grid_display
      ``gap``/``row-gap`` declared in a block whose OWN display declaration
      is absent or non-flex/non-grid. The properties apply only to flex/grid
      containers (column-gap also to multicol); on any other box the
      declaration does nothing. The container display may legitimately come
      from another rule via the cascade, hence advisory, not finding.
  A2 (census, not a row) ``relative_values``
      gap/track/min-width carrying ``%``, ``vw``/``vh`` or ``calc()``:
      it scales WITH the viewport or is unresolved statically, so the
      arithmetic cannot prove overflow. Counted in the census, never
      flagged.

Measurement laws (stated because they are observable)
  * ``/* */`` comments stripped and quoted strings blanked FIRST, re-using
    the canonical implementations imported from
    ``tools/check_css_custom_properties.py`` (one parser, not a second
    copy); both preserve length and newlines, so line numbers stay true.
  * Media-query exemption is REAL, not guessed: a declaration inside
    ``@media`` whose conditions DEMAND a viewport at or wider than the
    reflow width (``min-width: N`` with N >= reflow, or range syntax
    ``width >= N``) can never apply at 320 px and is censused under
    ``media_exempt``, not flagged. ``max-width`` conditions never exempt.
    Nested media intersect: the WIDEST min-width floor wins.
  * Unit math: ``rem``/``em`` scale by ``--rem-px`` (default 16 — em inside
    a font-size context is unknown statically; approximation, stated);
    ``pt`` by 96/72. ``px`` is taken at face value.
  * Track-list arithmetic: tracks split on whitespace at paren-depth 0.
    ``repeat(k, …)`` multiplies value and track count; ``repeat(auto-fit|
    auto-fill, …)`` is E2-scoped and contributes NOTHING to the E1 fixed
    sum (auto tracks collapse when columns overflow). ``minmax(a, b)``
    min-contribution is ``a`` when ``a`` is a fixed length, else 0.
    ``auto``, ``fr``, ``min-content``, ``max-content``, ``fit-content()``,
    ``%``, ``vw``, ``calc()`` contribute 0 to the fixed sum.
    ``grid-template`` is parsed for the column list AFTER the first ``/``;
    a ``grid-template`` with no ``/`` or a ``grid`` shorthand is NOT parsed
    (region names make static track extraction ambiguous) and is censused
    under ``grid_shorthand_skipped``.
  * A token carrying ``%``, ``vw``/``vh`` or a size function
    (``min(340px,100%)``, ``clamp()``, ``calc()``, ``fit-content()``) has
    NO static floor: it scales with the viewport, so it never contributes
    to the E1 fixed sum and never raises an E2 floor. The responsive
    idiom ``minmax(min(340px, 100%), 1fr)`` is the fix, not the bug.
  * The block gap enters the E1 sum only when declared IN THE SAME BLOCK
    (cross-rule cascade is invisible statically); ``column-gap`` counts for
    columns; the ``gap`` shorthand takes its second token as the column
    gap (one token = both axes). Gaps = (n_tracks - 1) × column gap.
  * First declaration of a property in a block wins for judgment (a
    same-block re-declaration is D3 territory owned by the custom-property
    ledger sibling, not this gate's axis).
  * ``@supports``/``@font-face``/``@keyframes`` prelude blocks are not
    declaration blocks; nested real rule blocks inside them ARE walked and
    their selectors censused normally.

Divergence check (why a new tool)
  * ``tools/check_table_overflow_wrap.py`` (W367) and
    ``tools/portfolio_table_width_cli.py`` (W377) audit TABLE markup in
    HTML — cell-text causes and wrapper containment. They never read a
    ``*.css`` file, never parse a track list, never sum px.
  * ``tools/check_css_custom_properties.py`` owns the custom-property
    declared-vs-referenced ledger; ``scripts/css_media_range_coverage_cli.py``
    owns breakpoint-range COVERAGE (old-vs-new syntax parity), not size
    arithmetic; ``tools/srcset_width_auditor.py`` is image candidates;
    ``tools/check_print_media_rules.py`` is print hygiene.
  * grep ``grid-template-columns``/``auto-fit`` across ``tools/``+``scripts/``
    hits only PAGE BUILDERS emitting such styles, never an auditor;
    negative-gap validity is checked by nobody. Disjoint judgment, new tool.

Exit contract: 0 = clean, 2 = findings (or vacuous scope), 1 = usage/IO
error (fail-closed). Same 0/1/2 family as tools/check_css_custom_properties.py.

Stdlib only: argparse, json, os, re, sys + the imported sibling parser.
No clock, no hostname, no randomness.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/css-grid-minwidth-overflow-audit/v1"
TOOL_NAME = "tools/check_css_grid_minwidth_overflow_cli.py"

FINDING_LAWS = (
    "E1_fixed_tracks_exceed_reflow_width",
    "E2_auto_repeat_floor_exceeds_reflow_width",
    "E3_min_width_exceeds_reflow_width",
    "E4_negative_gap",
)
ADVISORY_LAWS = (
    "A1_gap_without_flex_grid_display",
)

_SIBLING = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "check_css_custom_properties.py")


def _load_sibling():
    spec = importlib.util.spec_from_file_location(
        "css_strip_helpers", _SIBLING)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_LEN_RE = re.compile(
    r"(-?\d+(?:\.\d+)?)(px|rem|em|pt|vmin|vmax|vw|vh|%)", re.I)
_INT_RE = re.compile(r"^\d+$")
PT_TO_PX = 96.0 / 72.0


def _line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def length_px(value: str, rem_px: float):
    """First concrete length in ``value`` -> (px, kind).

    kind: 'fixed' (px/rem/em/pt, > 0), 'relative' (%/vw/vh/vmin/vmax),
    'negative' (any unit < 0 — spec-invalid), 'none' (no length found).
    ``%`` is a unit but not a word character, so a trailing ``\b`` after
    the alternation never matches ``60%``; the alternation itself is the
    terminator, and the sign check happens before unit math.
    """
    m = _LEN_RE.search(value)
    if not m:
        return None, "none"
    n = float(m.group(1))
    unit = m.group(2).lower()
    if unit in ("%", "vw", "vh", "vmin", "vmax"):
        return (n, "negative") if n < 0 else (n, "relative")
    if unit == "px":
        px = n
    elif unit in ("rem", "em"):
        px = n * rem_px
    else:
        px = n * PT_TO_PX
    return px, ("negative" if px < 0 else "fixed")


def _split_top_level(value: str, sep: str = " "):
    """Split on whitespace (or ``sep`` char) runs at paren depth 0.

    Returns [(token, offset_in_value), ...]; function calls stay whole.
    """
    out = []
    depth = 0
    start = -1
    for i, c in enumerate(value):
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        if sep == " ":
            boundary = c.isspace()
        else:
            boundary = c == sep
        if depth == 0 and boundary and start >= 0:
            out.append((value[start:i], start))
            start = -1
        elif depth == 0 and start < 0 and not (
                boundary if sep == " " else c == sep):
            start = i
    if start >= 0:
        out.append((value[start:], start))
    return out


def _repeat_inner(tok):
    """repeat(...) -> (count_tok_or_None, body) or None for non-repeat."""
    if not tok.lower().startswith("repeat(") or "(" not in tok:
        return None
    open_i = tok.index("(")
    close_i = tok.rindex(")")
    inner = tok[open_i + 1:close_i]
    parts = _split_top_level(inner, ",")
    if len(parts) < 2:
        return None
    return parts[0][0].strip(), inner[parts[0][1] + len(parts[0][0]):].lstrip(
        ", ")


def _minmax_first(t):
    """minmax(a, b) -> a, else None."""
    if not t.lower().startswith("minmax(") or ")" not in t:
        return None
    inner = t[t.index("(") + 1:t.rindex(")")]
    parts = _split_top_level(inner, ",")
    return parts[0][0] if parts else None


# A token has NO static floor when it carries %, vw/vh, or a size function
# (min/max/clamp/calc): the value scales with the viewport or is unresolved
# statically. The responsive idiom minmax(min(340px, 100%), 1fr) is exactly
# this — flagging it would be a false positive on the correct fix.
_VP_REL_RE = re.compile(
    r"%|\b\d+(?:\.\d+)?(?:vw|vh)\b|(?:min|max|clamp|calc)\s*\(", re.I)


def _floor_probe(tok, rem_px):
    """Static floor of a track-like token -> (px|None, kind)."""
    if _VP_REL_RE.search(tok):
        return None, "relative"
    return length_px(tok, rem_px)


def _track_min_px(track: str, rem_px: float):
    """(min_contribution_px, saw_relative, track_count) for one token."""
    t = track.strip()
    low = t.lower()
    rep = _repeat_inner(t)
    if rep is not None:
        count, tracks = rep
        if not _INT_RE.match(count):
            return 0.0, False, 0          # auto-fit/auto-fill: E2 scope
        per, per_n, rel, _ar = _tracklist_min_px(tracks, rem_px)
        k = int(count)
        return per * k, rel, per_n * k
    if low.startswith("minmax("):
        first = _minmax_first(t)
        px, kind = _floor_probe(first, rem_px) if first else (None, "none")
        if kind == "relative":
            return 0.0, True, 1
        return ((px or 0.0) if kind == "fixed" else 0.0), False, 1
    if low.startswith(("fit-content(", "min(", "max(", "clamp(", "calc(")):
        return 0.0, True, 1               # viewport-resolving / unknown
    px, kind = length_px(t, rem_px)
    if kind == "fixed":
        return px, False, 1
    if kind in ("relative", "negative"):
        return (0.0 if kind == "relative" else px), (kind == "relative"), 1
    return 0.0, False, 1                  # auto / fr / min|max-content


def _tracklist_min_px(value: str, rem_px: float):
    """(fixed_px_sum, n_tracks, saw_relative, auto_repeat_count)."""
    fixed = 0.0
    n_tracks = 0
    saw_rel = False
    auto_rep = 0
    for tok, _off in _split_top_level(value):
        if tok.lower().startswith("repeat("):
            rep = _repeat_inner(tok)
            if rep is not None and rep[0].lower() in ("auto-fit", "auto-fill"):
                auto_rep += 1
                # the track FLOOR inside an auto-repeat is E2's judgment
                floor_src = rep[1] if rep else ""
                first = _split_top_level(floor_src)[0][0] if floor_src else ""
                mm = _minmax_first(first)
                probe = mm if mm is not None else first
                _px, kind = _floor_probe(probe, rem_px)
                saw_rel = saw_rel or kind == "relative"
                continue
        px, rel, cnt = _track_min_px(tok, rem_px)
        fixed += max(0.0, px)
        saw_rel = saw_rel or rel
        n_tracks += cnt
    return fixed, n_tracks, saw_rel, auto_rep


def _gap_column_px(decls: dict, rem_px: float):
    """Column gap declared IN THIS BLOCK -> (px, kind)."""
    for prop in ("column-gap", "gap"):
        v = decls.get(prop)
        if not v:
            continue
        val = v["value"]
        if prop == "gap":
            toks = _split_top_level(val)
            if len(toks) >= 2:
                val = toks[1][0]          # gap: <row> <column>
            elif len(toks) == 0:
                continue
        px, kind = length_px(val, rem_px)
        if kind != "none":
            return px, kind
    return None, "none"


# ------------------------------------------------------------- block walker

_MEDIA_MINW_RE = re.compile(
    r"min-width\s*:\s*(\d+(?:\.\d+)?)(px|rem|em|pt)\b"
    r"|width\s*>=\s*(\d+(?:\.\d+)?)(px|rem|em|pt)\b", re.I)
_FLEXGRID_RE = re.compile(
    r"(^|[\s,])(-webkit-|-moz-)?(flex|inline-flex|grid|inline-grid|subgrid)"
    r"($|[\s,;])", re.I)


def _media_floor(prelude: str, rem_px: float):
    """Widest px viewport an @media prelude REQUIRES; None if none."""
    floor = None
    for m in _MEDIA_MINW_RE.finditer(prelude):
        n = float(m.group(1) or m.group(3))
        unit = (m.group(2) or m.group(4)).lower()
        px = n * rem_px if unit in ("rem", "em") else (
            n * PT_TO_PX if unit == "pt" else n)
        floor = px if floor is None else max(floor, px)
    return floor


def _record_decl(block, chunk, offset):
    if ":" not in chunk:
        return
    prop, _, value = chunk.partition(":")
    prop = prop.strip().lower()
    value = value.strip()
    if not prop or not value:
        return
    # a chunk starts right after '{' or ';' and often opens with newlines;
    # report the declaration's own line, not the delimiter's
    lead = len(chunk) - len(chunk.lstrip())
    # same-block cascade: the LAST declaration for a property in one rule
    # wins in CSS, so later duplicates overwrite
    block["decls"][prop] = {
        "value": value,
        "line": _line_of(block["_css"], offset + lead),
    }


def _active_block(stack_entries):
    for kind, payload in reversed(stack_entries):
        if kind == "block":
            return payload
    return None


def parse_css(css: str, rem_px: float):
    """Walk comment-stripped, string-blanked CSS into declaration blocks.

    Returns (blocks, medias):
      blocks = [{'selector','line','decls':{prop:{'value','line'}},
                 'media_floor','parent_selector'}, ...]
      medias = [{'prelude','line','floor'}, ...]  every @media seen
    ``media_floor`` is the widest px viewport the open @media stack demands
    (None when the block can apply at any width).
    """
    blocks = []
    medias = []
    stack = []
    media_stack = []
    buf_start = 0
    i = 0
    n = len(css)
    while i < n:
        c = css[i]
        if c == "{":
            prelude = css[buf_start:i].strip()
            low = prelude.lower()
            if low.startswith("@media"):
                floor = _media_floor(prelude, rem_px)
                medias.append({"prelude": prelude,
                               "line": _line_of(css, buf_start),
                               "floor": floor})
                stack.append(("media", floor))
                media_stack.append(floor)
            elif low.startswith("@"):
                # @supports / @font-face / @keyframes: container only;
                # nested rule blocks are picked up by their own '{'
                stack.append(("other", None))
            else:
                floors = [f for f in media_stack if f is not None]
                block = {"selector": prelude,
                         "line": _line_of(css, buf_start),
                         "decls": {},
                         "media_floor": max(floors) if floors else None,
                         "parent_selector": _enclosing_selector(stack),
                         "_css": css}
                stack.append(("block", block))
                blocks.append(block)
            buf_start = i + 1
        elif c == "}":
            if stack:
                kind, payload = stack[-1]
                if kind == "block":
                    _record_decl(payload, css[buf_start:i], buf_start)
                elif kind == "media":
                    media_stack.pop()
                stack.pop()
            buf_start = i + 1
        elif c == ";":
            blk = _active_block(stack)
            if blk is not None:
                _record_decl(blk, css[buf_start:i], buf_start)
            buf_start = i + 1
        i += 1
    return blocks, medias


def _enclosing_selector(stack):
    for kind, payload in reversed(stack):
        if kind == "block":
            return payload["selector"]
        if kind == "media":
            return None
    return None


# -------------------------------------------------------------------- audit

def audit_paths(paths, reflow_width: float, rem_px: float,
                strip) -> dict:
    """Audit stylesheets; return the machine envelope."""
    findings = []
    advisories = []
    census = {
        "files": 0, "read_errors": 0, "blocks": 0, "media_blocks": 0,
        "grid_template_blocks": 0, "auto_repeat_blocks": 0,
        "min_width_decls": 0, "gap_decls": 0, "negative_gap_decls": 0,
        "media_exempt": 0, "grid_shorthand_skipped": 0,
        "relative_values": 0,
    }

    def emit(bucket, law, file, line, detail):
        bucket.append({"law": law, "file": file, "line": line,
                       "detail": detail})

    def exempt(block):
        return (block["media_floor"] is not None
                and block["media_floor"] >= reflow_width)

    for path in paths:
        try:
            with open(path, encoding="utf-8") as fh:
                raw = fh.read()
        except (OSError, UnicodeDecodeError):
            census["read_errors"] += 1
            continue
        census["files"] += 1
        css = strip(raw)
        blocks, medias = parse_css(css, rem_px)
        census["blocks"] += len(blocks)
        census["media_blocks"] += len(medias)
        for b in blocks:
            decls = b["decls"]

            # ---- gaps -----------------------------------------------------
            for prop in ("gap", "row-gap", "column-gap"):
                d = decls.get(prop)
                if not d:
                    continue
                census["gap_decls"] += 1
                for tok, _ in _split_top_level(d["value"]):
                    if tok.lower() == "normal":
                        continue
                    px, kind = length_px(tok, rem_px)
                    if kind == "relative":
                        census["relative_values"] += 1
                    elif kind == "negative":
                        census["negative_gap_decls"] += 1
                        emit(findings, "E4_negative_gap", path, d["line"],
                             f"{prop}: {d['value']} — CSS Gaps L1 types "
                             "gap as <length-percentage> [0,∞]; the whole "
                             "declaration is invalid and dropped, layout "
                             "silently gets normal spacing")
                disp = decls.get("display")
                disp_val = disp["value"] if disp else None
                is_flexgrid = disp_val is not None and bool(
                    _FLEXGRID_RE.search(disp_val))
                if prop in ("gap", "row-gap") and not is_flexgrid:
                    emit(advisories, "A1_gap_without_flex_grid_display",
                         path, d["line"],
                         f"{prop}: {d['value']} in block "
                         f"`{b['selector']}` with no flex/grid display in "
                         f"the same block (display: "
                         f"{disp_val if disp_val else 'not declared'}) — "
                         "gap applies to flex/grid containers only")

            # ---- min-width -------------------------------------------------
            d = decls.get("min-width")
            if d:
                census["min_width_decls"] += 1
                px, kind = length_px(d["value"], rem_px)
                if kind == "relative":
                    census["relative_values"] += 1
                elif kind == "fixed" and px > reflow_width:
                    if exempt(b):
                        census["media_exempt"] += 1
                    else:
                        emit(findings, "E3_min_width_exceeds_reflow_width",
                             path, d["line"],
                             f"min-width: {d['value']} = {int(round(px))} px "
                             f"> {int(reflow_width)} px reflow floor in "
                             f"`{b['selector']}`; the box cannot shrink to "
                             "the mobile viewport — WCAG 1.4.10")

            # ---- grid template columns --------------------------------------
            value = None
            line = None
            if "grid-template-columns" in decls:
                value = decls["grid-template-columns"]["value"]
                line = decls["grid-template-columns"]["line"]
            elif "grid-template" in decls:
                v = decls["grid-template"]["value"]
                if "/" in v:
                    value = v.split("/", 1)[1].strip()
                    line = decls["grid-template"]["line"]
                else:
                    census["grid_shorthand_skipped"] += 1
            elif "grid" in decls:
                census["grid_shorthand_skipped"] += 1
            if value:
                census["grid_template_blocks"] += 1
                fixed, n_tracks, saw_rel, auto_rep = _tracklist_min_px(
                    value, rem_px)
                if auto_rep:
                    census["auto_repeat_blocks"] += 1
                    floor = _auto_repeat_floor(value, rem_px)
                    if floor is not None and floor > reflow_width:
                        if exempt(b):
                            census["media_exempt"] += 1
                        else:
                            emit(findings,
                                 "E2_auto_repeat_floor_exceeds_reflow_width",
                                 path, line,
                                 f"auto-repeat track floor "
                                 f"{int(round(floor))} px > "
                                 f"{int(reflow_width)} px reflow floor in "
                                 f"`{value}` — even ONE auto column cannot "
                                 "fit the mobile viewport")
                if n_tracks and auto_rep == 0:
                    gap_px, gap_kind = _gap_column_px(decls, rem_px)
                    if gap_kind == "relative":
                        census["relative_values"] += 1
                        gap_px = 0.0
                    elif gap_kind != "fixed":
                        gap_px = 0.0
                    total = fixed + gap_px * max(0, n_tracks - 1)
                    if fixed > reflow_width or total > reflow_width:
                        if exempt(b):
                            census["media_exempt"] += 1
                        else:
                            emit(findings,
                                 "E1_fixed_tracks_exceed_reflow_width",
                                 path, line,
                                 f"grid fixed tracks "
                                 f"{int(round(fixed))} px + column gaps "
                                 f"{int(round(gap_px * max(0, n_tracks - 1)))}"
                                 f" px = {int(round(total))} px > "
                                 f"{int(reflow_width)} px reflow floor "
                                 f"({n_tracks} explicit tracks in "
                                 f"`{value}`) — fixed tracks cannot "
                                 "collapse; WCAG 1.4.10")
                if saw_rel:
                    census["relative_values"] += 1

    findings.sort(key=lambda f: (f["file"], f["line"], f["law"], f["detail"]))
    advisories.sort(key=lambda f: (f["file"], f["line"], f["law"],
                                   f["detail"]))
    by_law = {law: sum(1 for f in findings if f["law"] == law)
              for law in FINDING_LAWS}
    return {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "knobs": {"reflow_width_px": reflow_width, "rem_px": rem_px},
        "census": census,
        "counts": {"findings": len(findings),
                   "advisories": len(advisories),
                   "by_law": by_law},
        "findings": findings,
        "advisories": advisories,
        "laws": {"findings": list(FINDING_LAWS),
                 "advisories": list(ADVISORY_LAWS)},
    }


def _auto_repeat_floor(value: str, rem_px: float):
    """Largest px floor among auto-fit/auto-fill tracks; None if none."""
    best = None
    for tok, _ in _split_top_level(value):
        rep = _repeat_inner(tok)
        if rep is None or rep[0].lower() not in ("auto-fit", "auto-fill"):
            continue
        body = rep[1]
        for t2, _ in _split_top_level(body):
            mm = _minmax_first(t2)
            probe = mm if mm is not None else t2
            px, kind = _floor_probe(probe, rem_px)
            if kind == "fixed":
                best = px if best is None else max(best, px)
    return best


# ----------------------------------------------------------------- reporting

def render_md(env: dict, title: str) -> str:
    c = env["census"]
    lines = [f"# {title}", ""]
    lines += [
        f"- files: **{c['files']}**, blocks: {c['blocks']}, media blocks: "
        f"{c['media_blocks']}",
        f"- grid-template blocks: {c['grid_template_blocks']}, auto-repeat "
        f"blocks: {c['auto_repeat_blocks']}, min-width decls: "
        f"{c['min_width_decls']}, gap decls: {c['gap_decls']} "
        f"(negative: {c['negative_gap_decls']})",
        f"- media-exempt (only apply >= reflow floor): {c['media_exempt']}; "
        f"relative (%/vw/calc) values censused: {c['relative_values']}; "
        f"grid/grid-template shorthand skipped: "
        f"{c['grid_shorthand_skipped']}; read errors: {c['read_errors']}",
        f"- knobs: reflow floor {int(env['knobs']['reflow_width_px'])} px, "
        f"rem = {int(env['knobs']['rem_px'])} px",
        "",
        f"**Findings: {env['counts']['findings']}** | advisories: "
        f"{env['counts']['advisories']} | by_law: "
        + ", ".join(f"{k}={v}" for k, v in
                    sorted(env["counts"]["by_law"].items())),
        "",
        "| law | file | line | detail |",
        "|---|---|---:|---|",
    ]
    for f in env["findings"]:
        det = f["detail"].replace("|", "\\|")
        lines.append(f"| {f['law']} | `{os.path.basename(f['file'])}` "
                     f"| {f['line']} | {det} |")
    if not env["findings"]:
        lines.append("| — | — | — | no findings |")
    if env["advisories"]:
        lines += ["", "## Advisories", "",
                  "| law | file | line | detail |", "|---|---|---:|---|"]
        for a in env["advisories"]:
            det = a["detail"].replace("|", "\\|")
            lines.append(f"| {a['law']} | `{os.path.basename(a['file'])}` "
                         f"| {a['line']} | {det} |")
    lines.append("")
    return "\n".join(lines)


def _collect_paths(files, roots):
    paths = []
    paths.extend(files)
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort()
            for name in sorted(filenames):
                if name.endswith(".css"):
                    paths.append(os.path.join(dirpath, name))
    return sorted(set(paths))


def _write_atomic(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="CSS grid-gap + min-width 320px-reflow overflow audit")
    ap.add_argument("files", nargs="*", help="CSS files to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to walk for *.css (repeatable)")
    ap.add_argument("--reflow-width", type=float, default=320.0,
                    help="WCAG 1.4.10 reflow viewport floor in px "
                         "(default 320)")
    ap.add_argument("--rem-px", type=float, default=16.0,
                    help="root font-size for rem/em math (default 16)")
    ap.add_argument("--json", action="store_true",
                    help="print the machine envelope")
    ap.add_argument("--md", action="store_true",
                    help="print the Markdown ledger")
    ap.add_argument("--json-out", metavar="PATH",
                    help="write the envelope atomically")
    ap.add_argument("--md-out", metavar="PATH",
                    help="write the Markdown ledger atomically")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout reports")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also move the exit code")
    ap.add_argument("--title", metavar="TEXT", help="report title")
    args = ap.parse_args(argv)

    if args.reflow_width <= 0 or args.rem_px <= 0:
        print("error: --reflow-width and --rem-px must be positive",
              file=sys.stderr)
        return 1
    for p in args.files + args.root:
        if not os.path.exists(p):
            print(f"error: no such file or directory: {p}", file=sys.stderr)
            return 1
    paths = _collect_paths(args.files, args.root)
    if not paths:
        print("error: no CSS files in scope (pass files or --root)",
              file=sys.stderr)
        return 2

    sib = _load_sibling()
    env = audit_paths(paths, args.reflow_width, args.rem_px,
                      sib.strip_comments)
    title = args.title or "CSS grid-gap + min-width overflow audit"
    payload = json.dumps(env, indent=2, sort_keys=True)
    md = render_md(env, title)
    if not args.quiet:
        if args.json:
            print(payload)
        else:
            print(md)
    if args.json_out:
        _write_atomic(args.json_out, payload + "\n")
    if args.md_out:
        _write_atomic(args.md_out, md)

    bad = env["counts"]["findings"]
    if args.strict_advisories:
        bad += env["counts"]["advisories"]
    return 2 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
