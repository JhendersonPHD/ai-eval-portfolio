#!/usr/bin/env python3
"""motion_pipeline_cost_cli.py — mm2 W356: WHICH properties the motion moves.

Schema: l3-portfolio/motion-pipeline-cost/v1

Pure stdlib, fully offline, read-only except --json-out/--md-out. Audits `.css`
sheets and `<style>` blocks in `.html`/`.htm` for the render-pipeline cost of
animated properties, and for reduce scopes that still reflow.

WHY THIS IS NOT ANOTHER COPY OF AN EXISTING LAW
-----------------------------------------------
The lane owns five motion auditors. Every one of them asks *whether* motion is
stopped, *how long* it runs, or *whether the stop can win* — none asks **what
the motion moves**:

* ``scripts/portfolio_motion_pref_cli.py`` (W254) — M1 guard existence, M2 dead
  query, M3 clamp-without-stop, M4 dead block. Selector equality.
* ``tools/check_reduced_motion_rules.py`` (W221) — query recognition + reset
  EFFECT. Reads ``transition-property`` only to decide the rule *has* motion.
* ``scripts/motion_guard_cascade_cli.py`` (W326) — whether a matched guard can
  WIN the cascade (P1-P3, A1).
* ``scripts/motion_uncontainable_cli.py`` (W313) — SMIL/WAAPI/inline motion no
  query can reach.
* ``scripts/css_motion_duration_budget_cli.py`` (W323) — D1/D2/D3 ms budgets.
  Its own header (lines 69-70, 382-383) declares ``@keyframes`` bodies
  ``keyframes_scope_skipped`` ("durations inside @keyframes ... have no
  effect") and its reduce scopes are SKIPPED for D1/W1/A1 on purpose.

So three questions are unowned, and all three are the ones that decide whether a
60fps animation is possible at all:

  1. **Which property animates.** ``transition: width .3s`` is a layout
     animation: it re-enters the pixel pipeline at layout and runs every later
     stage on every frame. W323's A3 notices ``all`` only when the duration also
     exceeds ``--warn-duration``; a 150ms ``all`` passes every incumbent clean.
  2. **What an ``@keyframes`` body moves.** W323 skips those bodies by design.
     ``@keyframes grow { to { width: 100% } }`` is invisible to all five.
  3. **Whether a reduce scope still reflows.** W323 skips reduce scopes on
     purpose ("a deliberately slowed reduced-motion transition is a legitimate
     choice"). Length is not the axis: a reduce block that keeps a layout
     property in motion still moves geometry for the user who asked for less of
     it, and no incumbent can see it.

THE LAWS
--------
M1 layout_property_animated   ERROR   a transition/animation with a non-zero
     duration moves a LAYOUT property (geometry: the pipeline re-enters at
     layout, so paint and composite run too, every frame).
M2 keyframes_layout_property  ERROR   an ``@keyframes`` step animates a LAYOUT
     property. The body is where keyframe motion is actually declared.
M3 transition_all             ERROR   ``transition-property`` resolves to
     ``all`` with a non-zero duration: every animatable property, layout
     included, is in motion. W323 A3 fires only above --warn-duration; this
     fires at any duration.
M4 reduce_scope_still_reflows ERROR   a recognized ``prefers-reduced-motion:
     reduce`` scope still animates a LAYOUT property. The user asked for less
     motion and still gets geometry moving.
A1 paint_property_animated     ADVISORY  a non-zero-duration transition moves a
     PAINT property (skips layout, still repaints every frame).
A2 will_change_layout_hint    ADVISORY  ``will-change`` names a LAYOUT property:
     it cannot be promoted to the compositor, so the hint buys nothing and
     costs a layer.
A3 property_unresolved        ADVISORY  the animated property is written as
     ``var(--x)`` with no resolvable registered default; no cost is claimed
     either way.
A4 will_change_sprawl         ADVISORY  more than --max-will-change selectors
     carry ``will-change`` (default 8): each one is a permanent layer.

PROPERTY CLASSES (grounded, cited below; unknown properties are NEVER
convicted — they are censused as ``unclassified``)
------------------------------------------------------------------------------
COMPOSITOR  transform, opacity, translate, scale, rotate. The only properties
            that skip layout AND paint.
PAINT       color, background-color, background-position, background-size,
            border-color, border-radius, box-shadow, text-shadow, outline-color,
            filter, backdrop-filter, clip-path, mask, visibility.
            ``filter``/``backdrop-filter`` are compositor-accelerated in some
            engines and paint in others, so they are graded PAINT: the
            conservative direction for a linter.
LAYOUT      width, height, min-width, max-width, min-height, max-height,
            top, right, bottom, left, inset, margin*, padding*, font-size,
            line-height, letter-spacing, word-spacing, border-width*,
            flex-basis, flex-grow, flex-shrink, gap, row-gap, column-gap,
            grid-template-columns, grid-template-rows, order, vertical-align.

A declared ``ch``/``%``/``calc()`` VALUE never changes the class: the class is a
property-name fact, not a value fact.

NOT AUDITED (disclosed): the cascade — which of two competing declarations
actually applies (W326 owns win-ability); whether a guard exists at all (W254,
W221); durations in ms (W323); SMIL/WAAPI/scroll (W313, W275); whether a
layout animation is *perceived* as jank on a given device. A LAYOUT verdict is
a pipeline fact, not a frame-rate measurement.

CENSUS (never findings): rules, motion_rules, keyframes_blocks, keyframe_steps,
reduce_scopes, no_preference_scopes, transition_shorthands, will_change_decls,
compositor_props, paint_props, layout_props, unclassified_props,
zero_duration_skipped, unresolved_props, max_will_change_selectors.

EXIT CODES: 0 clean · 1 findings (errors, or +advisories under --strict) ·
2 input law (no files, bad extension, directory argument, unreadable file, bad
knob, vacuous run = zero motion declarations in the corpus) ·
3 boundary law (protected ZWork/Probate//mnt/backup path or a raw RFC1918
literal in an argument; the path is never echoed).

GROUNDING (live, 2026-12-29):
  csstriggers.com — per-property layout/paint/composite table.
  web.dev/articles/stick-to-compositor-only-properties-and-manage-layer-count —
    "the best-performing version of the pixel pipeline avoids both layout and
    paint"; transform and opacity only.
  web.dev/articles/animations-guide — "Avoid properties that trigger layout or
    paint" before using any property other than transform and opacity.
  web.dev/articles/animations-and-performance — animating width/height "changes
    its geometry and may cause other elements on the page to move".
  w3.org/WAI/WCAG22/Techniques/css/C39 — prefers-reduced-motion as the
    technique for SC 2.3.3 Animation from Interactions.
  w3.org/WAI/WCAG21/Understanding/animation-from-interactions.html — SC 2.3.3.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/motion-pipeline-cost/v1"
TOOL = "motion_pipeline_cost_cli"

COMPOSITOR = frozenset({"transform", "opacity", "translate", "scale", "rotate"})
PAINT = frozenset({
    "color", "background-color", "background-position", "background-size",
    "border-color", "border-radius", "box-shadow", "text-shadow",
    "outline-color", "filter", "backdrop-filter", "clip-path", "mask",
    "visibility",
})
LAYOUT_EXACT = frozenset({
    "width", "height", "min-width", "max-width", "min-height", "max-height",
    "top", "right", "bottom", "left", "inset", "font-size", "line-height",
    "letter-spacing", "word-spacing", "flex-basis", "flex-grow", "flex-shrink",
    "gap", "row-gap", "column-gap", "grid-template-columns",
    "grid-template-rows", "order", "vertical-align",
})
LAYOUT_PREFIX = ("margin", "padding", "border-width")

REDUCE_RE = re.compile(r"\(\s*-?(?:webkit-)?prefers-reduced-motion\s*:\s*reduce\s*\)", re.I)
NO_PREF_RE = re.compile(r"\(\s*-?(?:webkit-)?prefers-reduced-motion\s*:\s*no-preference\s*\)", re.I)
TIME_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:ms|s)$", re.I)
IMPORTANT_RE = re.compile(r"\s*!\s*important\s*$", re.I)
VAR_RE = re.compile(r"^var\(\s*(--[\w-]+)\s*(?:,\s*(.*))?\)$", re.I)

PROTECTED = ("/zwork", "/probate", "/mnt/backup")
RFC1918 = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)

LAW_TEXT = {
    "M1": "layout_property_animated — a non-zero-duration transition moves a layout property",
    "M2": "keyframes_layout_property — an @keyframes step animates a layout property",
    "M3": "transition_all — transition-property resolves to all with a non-zero duration",
    "M4": "reduce_scope_still_reflows — a prefers-reduced-motion: reduce scope still animates a layout property",
    "A1": "paint_property_animated — a non-zero-duration transition moves a paint property",
    "A2": "will_change_layout_hint — will-change names a layout property it cannot promote",
    "A3": "property_unresolved — the animated property is a var() with no resolvable default",
    "A4": "will_change_sprawl — more than --max-will-change selectors carry will-change",
}


class BoundaryLaw(Exception):
    """Protected path or raw private literal in an argument (rc 3)."""


class InputLaw(Exception):
    """Bad knob, unreadable file, vacuous run (rc 2)."""


def classify(prop: str) -> str:
    """COMPOSITOR | PAINT | LAYOUT | UNCLASSIFIED for a property name."""
    p = prop.strip().lower()
    if p in COMPOSITOR:
        return "COMPOSITOR"
    if p in LAYOUT_EXACT or p.startswith(LAYOUT_PREFIX):
        return "LAYOUT"
    if p in PAINT:
        return "PAINT"
    return "UNCLASSIFIED"


def _blank_comments(text: str) -> str:
    """Replace comment bodies with spaces, preserving newlines (line numbers)."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        if text[i] == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
            continue
        if text[i] in "\"'":
            q = text[i]
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == q:
                    i += 1
                    break
                i += 1
            continue
        i += 1
    return "".join(out)


def _line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def _split_top(body: str, sep: str = ";") -> List[Tuple[int, str]]:
    """Split a declaration body on `sep` at depth 0; returns (offset, chunk)."""
    out: List[Tuple[int, str]] = []
    depth, start, i, n = 0, 0, 0, len(body)
    while i < n:
        c = body[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c in "\"'":
            q = c
            i += 1
            while i < n:
                if body[i] == "\\":
                    i += 2
                    continue
                if body[i] == q:
                    break
                i += 1
        elif c == sep and depth == 0:
            out.append((start, body[start:i]))
            start = i + 1
        i += 1
    if body[start:].strip():
        out.append((start, body[start:]))
    return out


def _declarations(body: str) -> List[Tuple[int, str, str]]:
    """(offset, prop, value) for each declaration in a rule body."""
    decls: List[Tuple[int, str, str]] = []
    for off, chunk in _split_top(body, ";"):
        if not chunk.strip() or ":" not in chunk:
            continue
        prop, _, val = chunk.partition(":")
        prop = prop.strip().lower()
        if not prop or prop.startswith("--"):
            continue
        decls.append((off, prop, IMPORTANT_RE.sub("", val.strip())))
    return decls


def _tokens(value: str) -> List[str]:
    return [t for t in re.split(r"[\s,]+", value.strip()) if t]


def _is_time(tok: str) -> bool:
    return bool(TIME_RE.match(tok))


def _time_ms(tok: str) -> float:
    return float(tok[:-2]) if tok.lower().endswith("ms") else float(tok[:-1]) * 1000.0


def _nonzero_times(tokens: List[str], instant_ms: float = 0.0) -> List[float]:
    """Durations that actually move something.

    A duration at or below ``instant_ms`` is the documented "instant" idiom
    (``transition-duration: 0.01ms`` is the canonical reduce reset — W221 owns
    its reset EFFECT; here it simply is not motion).
    """
    return [_time_ms(t) for t in tokens
            if _is_time(t) and _time_ms(t) > instant_ms]


class Rule:
    __slots__ = ("selector", "line", "decls", "scope", "in_keyframes", "kf_name")

    def __init__(self, selector: str, line: int, decls: List[Tuple[int, str, str]],
                 scope: str, in_keyframes: bool = False, kf_name: str = "") -> None:
        self.selector = selector
        self.line = line
        self.decls = decls
        self.scope = scope
        self.in_keyframes = in_keyframes
        self.kf_name = kf_name

    def get(self, prop: str) -> Optional[str]:
        for _off, p, v in self.decls:
            if p == prop:
                return v
        return None


def parse_rules(text: str) -> List[Rule]:
    """Walk a stylesheet into Rules, carrying the full at-rule scope stack."""
    clean = _blank_comments(text)
    rules: List[Rule] = []
    stack: List[Tuple[str, int]] = []  # (prelude, body_start_offset)
    n = len(clean)
    i = 0
    prelude_start = 0
    while i < n:
        c = clean[i]
        if c == "{":
            prelude = clean[prelude_start:i].strip()
            if prelude.lower().startswith("@keyframes"):
                depth, j = 1, i + 1
                while j < n and depth:
                    if clean[j] == "{":
                        depth += 1
                    elif clean[j] == "}":
                        depth -= 1
                    j += 1
                body = clean[i + 1:j - 1]
                body_off = i + 1
                toks = _tokens(prelude)
                kf_name = toks[1] if len(toks) > 1 else ""
                scope = " | ".join(p for p, _ in stack)
                k = 0
                while k < len(body):
                    brace = body.find("{", k)
                    if brace < 0:
                        break
                    close = body.find("}", brace)
                    if close < 0:
                        break
                    step = body[k:brace].strip() or "0%"
                    step_body = body[brace + 1:close]
                    step_off = k + (len(body[k:brace]) - len(body[k:brace].lstrip()))
                    for doff, prop, val in _declarations(step_body):
                        rules.append(Rule(
                            step, _line_of(clean, body_off + step_off),
                            [(doff, prop, val)], scope, True, kf_name))
                    k = close + 1
                i = j
                prelude_start = i
                continue
            if prelude.startswith("@"):
                stack.append((prelude, i + 1))
            else:
                depth = 1
                j = i + 1
                while j < n and depth:
                    if clean[j] == "{":
                        depth += 1
                    elif clean[j] == "}":
                        depth -= 1
                    j += 1
                body = clean[i + 1:j - 1]
                body_off = i + 1
                scope = " | ".join(p for p, _ in stack)
                raw_prelude = clean[prelude_start:i]
                lead = len(raw_prelude) - len(raw_prelude.lstrip())
                rules.append(Rule(
                    prelude, _line_of(clean, prelude_start + lead),
                    _declarations(body), scope))
                i = j
                prelude_start = i
                continue
            i += 1
            prelude_start = i
            continue
        if c == "}":
            if stack:
                stack.pop()
            i += 1
            prelude_start = i
            continue
        if c == ";" and not stack:
            i += 1
            prelude_start = i
            continue
        i += 1
    return rules


def _style_blocks(html: str) -> str:
    """Concatenate <style> bodies with newlines preserved for line fidelity."""
    out: List[str] = []
    for m in re.finditer(r"<style\b[^>]*>(.*?)</style>", html, re.I | re.S):
        out.append(m.group(1))
    return "\n".join(out)


FAMILY_PROPS = frozenset({
    "transition", "transition-property", "transition-duration", "animation",
    "animation-name", "animation-duration",
})


def _animated_props(rule: Rule, census: Dict[str, int],
                    opts: Dict[str, Any]) -> Tuple[List[Tuple[str, str]], bool]:
    """Return ([(prop, how)], moves) for a non-keyframe rule.

    `moves` is True when a non-zero duration applies to the returned props.
    """
    found: List[Tuple[str, str]] = []
    moves = False

    instant = float(opts.get("instant_ms", 0.0))
    if any(p in FAMILY_PROPS for _o, p, _v in rule.decls):
        census["motion_family_decls"] += 1
    dur_t = rule.get("transition-duration")
    dur_a = rule.get("animation-duration")
    dur_tokens = (_nonzero_times(_tokens(dur_t or ""), instant)
                  + _nonzero_times(_tokens(dur_a or ""), instant))

    shorthand = rule.get("transition")
    if shorthand:
        census["transition_shorthands"] += 1
        toks = _tokens(shorthand)
        times = [t for t in toks if _is_time(t)]
        if any(_time_ms(t) > instant for t in times):
            moves = True
        for t in toks:
            if _is_time(t) or t.lower() in ("ease", "linear", "ease-in", "ease-out",
                                            "ease-in-out", "step-start", "step-end",
                                            "allow-discrete", "normal"):
                continue
            if re.match(r"^cubic-bezier\(", t, re.I) or re.match(r"^steps\(", t, re.I):
                continue
            if re.match(r"^\d+$", t):
                continue
            found.append((t, "transition"))
    tprop = rule.get("transition-property")
    if tprop:
        for t in _tokens(tprop):
            if t.lower() in ("none",):
                continue
            found.append((t, "transition-property"))
    if dur_tokens:
        moves = True
    if not moves and dur_t is not None:
        census["zero_duration_skipped"] += 1
    return found, moves


def audit_file(label: str, text: str, opts: Dict[str, Any],
               findings: List[Dict[str, Any]], census: Dict[str, int]) -> None:
    rules = parse_rules(text)
    census["rules"] += len(rules)
    census["keyframes_blocks"] += len({r.kf_name for r in rules if r.in_keyframes})
    will_change_selectors: set = set()

    def emit(law: str, line: int, selector: str, detail: str, prop: str = "",
             value: str = "", scope: str = "") -> None:
        findings.append({
            "law": law,
            "severity": "error" if law.startswith("M") else "advisory",
            "file": label,
            "line": line,
            "selector": selector,
            "prop": prop,
            "value": value,
            "scope": scope,
            "detail": detail,
        })

    for rule in rules:
        is_reduce = bool(REDUCE_RE.search(rule.scope))
        is_no_pref = bool(NO_PREF_RE.search(rule.scope))
        if is_reduce:
            census["reduce_scopes"] += 1
        if is_no_pref:
            census["no_preference_scopes"] += 1

        if rule.in_keyframes:
            census["keyframe_steps"] += 1
            for _off, prop, val in rule.decls:
                cls = classify(prop)
                census_key = {"COMPOSITOR": "compositor_props", "PAINT": "paint_props",
                              "LAYOUT": "layout_props"}.get(cls, "unclassified_props")
                census[census_key] += 1
                if cls == "LAYOUT":
                    emit("M2", rule.line, rule.kf_name or rule.selector,
                         "@keyframes %s step %s animates layout property %s"
                         % (rule.kf_name or "?", rule.selector, prop),
                         prop, val, rule.scope)
            continue

        props, moves = _animated_props(rule, census, opts)
        wc = rule.get("will-change")
        if wc:
            census["will_change_decls"] += 1
            will_change_selectors.add(rule.selector)
            for t in _tokens(wc):
                if classify(t) == "LAYOUT":
                    emit("A2", rule.line, rule.selector,
                         "will-change names layout property %s; it cannot be promoted "
                         "to the compositor" % t, "will-change", wc, rule.scope)

        if not props:
            continue
        census["motion_rules"] += 1
        for raw, how in props:
            low = raw.strip().lower()
            m = VAR_RE.match(low)
            if m:
                census["unresolved_props"] += 1
                emit("A3", rule.line, rule.selector,
                     "animated property written as %s with no resolvable default; "
                     "no pipeline cost claimed" % raw, raw, how, rule.scope)
                continue
            cls = classify(low)
            census_key = {"COMPOSITOR": "compositor_props", "PAINT": "paint_props",
                          "LAYOUT": "layout_props"}.get(cls, "unclassified_props")
            census[census_key] += 1
            if low == "all":
                if moves:
                    emit("M3", rule.line, rule.selector,
                         "transition-property resolves to all with a non-zero duration: "
                         "every animatable property, layout included, is in motion",
                         raw, how, rule.scope)
                continue
            if cls != "LAYOUT":
                if cls == "PAINT" and moves:
                    emit("A1", rule.line, rule.selector,
                         "%s animates paint property %s: layout is skipped, pixels "
                         "repaint every frame" % (how, low), raw, how, rule.scope)
                continue
            if not moves:
                census["zero_duration_skipped"] += 1
                continue
            if is_reduce:
                emit("M4", rule.line, rule.selector,
                     "reduce scope still animates layout property %s: the user asked "
                     "for less motion and still gets geometry moving" % low,
                     raw, how, rule.scope)
            else:
                emit("M1", rule.line, rule.selector,
                     "%s animates layout property %s: the pipeline re-enters at layout "
                     "and runs paint and composite every frame" % (how, low),
                     raw, how, rule.scope)

    census["max_will_change_selectors"] = max(
        census["max_will_change_selectors"], len(will_change_selectors))
    if len(will_change_selectors) > opts["max_will_change"]:
        emit("A4", 1, "(run)",
             "%d selectors carry will-change (> --max-will-change %d); each is a "
             "permanent compositor layer"
             % (len(will_change_selectors), opts["max_will_change"]))


def load_files(paths: List[str]) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    for p in sorted(paths):
        path = Path(p)
        if path.is_dir():
            raise InputLaw("directory argument not accepted: pass files")
        suffix = path.suffix.lower()
        if suffix not in (".css", ".html", ".htm"):
            raise InputLaw("unsupported extension %r (want .css/.html/.htm)" % suffix)
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw("unreadable file: %s" % exc.strerror)
        if suffix == ".css":
            out.append((p, raw))
        else:
            body = _style_blocks(raw)
            if body.strip():
                out.append((p, body))
    return out


def check_boundaries(argv: List[str]) -> None:
    for arg in argv:
        low = arg.lower()
        for token in PROTECTED:
            if token in low:
                raise BoundaryLaw("protected path in argument")
        if RFC1918.search(arg):
            raise BoundaryLaw("raw private-network literal in argument")


def run(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    check_boundaries(argv)

    ap = argparse.ArgumentParser(prog=TOOL, add_help=True)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--max-will-change", type=int, default=8)
    ap.add_argument("--instant-ms", type=float, default=0.05,
                    help="durations at or below this are instant, not motion "
                         "(default 0.05 covers the canonical 0.01ms reduce reset)")
    ap.add_argument("--max-findings", type=int, default=200)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    opts_ns = ap.parse_args(argv)

    if opts_ns.max_will_change < 0:
        raise InputLaw("--max-will-change must be >= 0")
    if opts_ns.max_findings < 1:
        raise InputLaw("--max-findings must be >= 1")
    if opts_ns.instant_ms < 0:
        raise InputLaw("--instant-ms must be >= 0")
    opts = {"max_will_change": opts_ns.max_will_change,
            "instant_ms": opts_ns.instant_ms}

    files = load_files(opts_ns.files)
    if not files:
        raise InputLaw("no readable style surfaces")

    census: Dict[str, int] = {
        k: 0 for k in (
            "rules", "motion_rules", "keyframes_blocks", "keyframe_steps",
            "reduce_scopes", "no_preference_scopes", "transition_shorthands",
            "will_change_decls", "compositor_props", "paint_props",
            "layout_props", "unclassified_props", "zero_duration_skipped",
            "unresolved_props", "max_will_change_selectors", "files",
            "motion_family_decls",
        )
    }
    census["files"] = len(files)
    findings: List[Dict[str, Any]] = []
    for label, text in files:
        audit_file(label, text, opts, findings, census)

    if (census["motion_rules"] == 0 and census["keyframe_steps"] == 0
            and census["will_change_decls"] == 0
            and census["motion_family_decls"] == 0):
        raise InputLaw("vacuous run: zero motion declarations in the corpus")

    findings.sort(key=lambda f: (f["file"], f["line"], f["law"], f["selector"], f["prop"]))
    totals = {"errors": 0, "advisories": 0, "by_law": {}}
    for f in findings:
        key = "errors" if f["severity"] == "error" else "advisories"
        totals[key] += 1
        totals["by_law"][f["law"]] = totals["by_law"].get(f["law"], 0) + 1
    emitted = findings[:opts_ns.max_findings]

    payload = {
        "schema": SCHEMA,
        "tool": TOOL,
        "totals": totals,
        "census": census,
        "law_text": LAW_TEXT,
        "findings": emitted,
        "findings_truncated": len(findings) - len(emitted),
    }
    blob = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if opts_ns.json_out:
        Path(opts_ns.json_out).write_text(blob, encoding="utf-8")
    if opts_ns.md_out:
        Path(opts_ns.md_out).write_text(render_md(payload), encoding="utf-8")
    if opts_ns.json:
        sys.stdout.write(blob)
    else:
        sys.stdout.write(render_text(payload))

    if totals["errors"]:
        return 1
    if opts_ns.strict and totals["advisories"]:
        return 1
    return 0


def render_text(p: Dict[str, Any]) -> str:
    t, c = p["totals"], p["census"]
    lines = ["%s: %d errors, %d advisories over %d rules (%d files)"
             % (TOOL, t["errors"], t["advisories"], c["rules"], c["files"])]
    for f in p["findings"]:
        lines.append("  %s %s:%d %s -> %s"
                     % (f["law"], f["file"], f["line"], f["selector"], f["detail"]))
    if p["findings_truncated"]:
        lines.append("  ... %d more (totals unchanged)" % p["findings_truncated"])
    return "\n".join(lines) + "\n"


def render_md(p: Dict[str, Any]) -> str:
    t, c = p["totals"], p["census"]
    out = ["# Motion pipeline cost audit", "", "Schema `%s`" % p["schema"], "",
           "**%d errors / %d advisories** over %d rules in %d files."
           % (t["errors"], t["advisories"], c["rules"], c["files"]), "",
           "| law | count |", "|---|---|"]
    for law in sorted(t["by_law"]):
        out.append("| %s | %d |" % (law, t["by_law"][law]))
    out += ["", "## Census", "", "| key | value |", "|---|---|"]
    for k in sorted(c):
        out.append("| %s | %d |" % (k, c[k]))
    out += ["", "## Findings", "", "| law | file:line | selector | detail |", "|---|---|---|---|"]
    for f in p["findings"]:
        out.append("| %s | `%s:%d` | `%s` | %s |"
                   % (f["law"], f["file"], f["line"], f["selector"], f["detail"]))
    if p["findings_truncated"]:
        out.append("\n... %d more findings (totals unchanged)." % p["findings_truncated"])
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    try:
        return run(argv)
    except BoundaryLaw as exc:
        sys.stderr.write("boundary law: %s\n" % exc)
        return 3
    except InputLaw as exc:
        sys.stderr.write("input law: %s\n" % exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
