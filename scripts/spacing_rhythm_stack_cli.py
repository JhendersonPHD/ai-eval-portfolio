#!/usr/bin/env python3
"""spacing_rhythm_stack_cli — vertical-rhythm composition auditor.

W354 (spacing_scale_audit_cli) grades each margin/padding/gap value against a
grid ONE VALUE AT A TIME. W343 (typography_scale_lineheight_sc_cli) grades the
leading RATIO (SC 1.4.12). Neither composes a text box, and neither quantizes
line-height to a base unit. A box whose padding is on-grid and whose leading
ratio is legal can still drift the baseline of every element stacked below it,
because the baseline grid quantizes TEXT RHYTHM while the 8pt grid quantizes
SPACE (scalecomposer.com/learn/spacing/baseline-grid-vs-8pt-grid/).

This CLI resolves, per rule, the BLOCK stack of a text box:

    stack = line-height + padding-block-start + padding-block-end
                      + border-block-start-width + border-block-end-width

measured in px at a declared root font-size, and asks whether that stack lands
on a whole multiple of --unit (default 8). The signed distance from the nearest
unit multiple is the rule's RESIDUAL; residual x N is how far the Nth stacked
instance sits off the baseline.

Laws:

  R1 off_unit_line_height  (error)    resolved line-height px is not a multiple
                                      of --unit
  R2 half_unit_line_height (advisory) line-height is a multiple of --unit/2 but
                                      not of --unit (the half-step escape hatch)
  R3 block_stack_off_unit  (error)    the composed block stack residual exceeds
                                      --tol-px from the nearest unit multiple
  R4 block_stack_near_miss (advisory) the stack residual is non-zero but within
                                      --tol-px (sub-pixel / rounding near miss)
  A1 unresolved_rhythm     (advisory) line-height or a block contributor could
                                      not be measured; NO rhythm claim is made
  A2 font_size_inherited   (advisory) a unitless/em line-height was resolved
                                      against --base-font-px, not an own size
  A3 fractional_contributor(advisory) a stack contributor carries fractional px

Exit codes: 0 clean or advisory-only | 1 >=1 error (R1/R3), or any finding
under --strict | 2 input law (bad path, bad extension, bad knob, vacuous run) |
3 boundary law (protected tree or raw RFC1918 literal in an argument; the path
is never echoed).

Stdlib only, offline, no clock, byte-deterministic.
Schema: l3-portfolio/spacing-rhythm-stack/v1
Sources:
  https://scalecomposer.com/learn/spacing/baseline-grid-vs-8pt-grid/
  https://scalecomposer.com/learn/type-scale/line-height-baseline-grid/
  https://uiuxatlas.com/lessons/visual-design/spacing-rhythm-and-the-8pt-grid/
  https://www.w3.org/TR/css-values-4/
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from bisect import bisect_right

TOOL = "spacing_rhythm_stack_cli"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/spacing-rhythm-stack/v1"
SOURCES = [
    "https://scalecomposer.com/learn/spacing/baseline-grid-vs-8pt-grid/",
    "https://scalecomposer.com/learn/type-scale/line-height-baseline-grid/",
    "https://uiuxatlas.com/lessons/visual-design/spacing-rhythm-and-the-8pt-grid/",
    "https://www.w3.org/TR/css-values-4/",
]

ERROR_LAWS = {"R1", "R3"}
ADVISORY_LAWS = {"R2", "R4", "A1", "A2", "A3"}

LAW_TEXT = {
    "R1": "off_unit_line_height — resolved line-height is not a multiple of the unit",
    "R2": "half_unit_line_height — line-height is a half-unit multiple, not a whole one",
    "R3": "block_stack_off_unit — the composed block stack misses the unit grid",
    "R4": "block_stack_near_miss — the block stack misses the grid by under --tol-px",
    "A1": "unresolved_rhythm — a rhythm contributor could not be measured",
    "A2": "font_size_inherited — leading resolved against --base-font-px",
    "A3": "fractional_contributor — a stack contributor carries fractional px",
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
LENGTH = re.compile(r"^(-?\d*\.?\d+)(px|rem|em|%|pt|ch|vw|vh)?$", re.IGNORECASE)

SKIP_VALUE = {"auto", "inherit", "initial", "unset", "revert", "revert-layer",
              "normal", "none", "thin", "medium", "thick", "currentcolor"}

BLOCK_PADDING = {"padding-top", "padding-bottom"}
BLOCK_BORDER = {"border-top-width", "border-bottom-width"}
# shorthand -> (block-start prop, block-end prop)
BLOCK_SHORTHAND = {
    "padding": ("padding-top", "padding-bottom"),
    "padding-block": ("padding-top", "padding-bottom"),
    "border-width": ("border-top-width", "border-bottom-width"),
    "border-block-width": ("border-top-width", "border-bottom-width"),
}


def die(msg: str, code: int = 2) -> int:
    print(f"{TOOL}: {msg}", file=sys.stderr)
    return code


def _clip(text: str, limit: int = 80) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "\u2026"


def strip_comments(text: str) -> str:
    """blank every comment char but keep newlines, so line numbers survive."""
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
    """offset -> 1-based line, via a sorted newline index."""

    def __init__(self, text: str) -> None:
        self._nl = [i for i, ch in enumerate(text) if ch == "\n"]

    def at(self, offset: int) -> int:
        return bisect_right(self._nl, offset - 1) + 1


def walk_rules(text: str):
    """yield (selector, scope, decls, line).

    decls is a list of (prop, value, line). scope is the tuple of ancestor
    at-rule preludes. @keyframes bodies are skipped entirely: an animation
    step has no rhythm stack. Nested rules are emitted with their ancestor
    selectors folded into scope.
    """
    lines = Lines(text)
    frames: list[dict] = []
    buf: list[str] = []
    quote = ""
    i, n = 0, len(text)
    start = 0  # offset where the current prelude/declaration began

    def flush_decl(frame: dict, raw: str, offset: int) -> None:
        m = DECL.match(raw)
        if m:
            frame["decls"].append((m.group(1).strip().lower(), m.group(2).strip(),
                                   lines.at(offset)))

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
            low = prelude.lower()
            frames.append({"kind": kind, "prelude": prelude, "decls": [],
                           "start": start,
                           "skip": (kind == "at" and "keyframes" in low)
                           or any(f["skip"] for f in frames)})
            buf = []
            i += 1
            start = i
            continue
        if ch == "}":
            if frames:
                frame = frames.pop()
                if not frame["skip"]:
                    flush_decl(frame, "".join(buf), start)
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
            if frames and frames[-1]["kind"] == "rule" and not frames[-1]["skip"]:
                flush_decl(frames[-1], "".join(buf), start)
            elif frames and frames[-1]["kind"] == "at" and not frames[-1]["skip"]:
                flush_decl(frames[-1], "".join(buf), start)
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


def load_tokens(files: dict[str, str]) -> dict[str, str]:
    tokens: dict[str, str] = {}
    for _path, text in files.items():
        for m in TOKEN_DEF.finditer(strip_comments(text)):
            tokens[m.group(1)] = m.group(2).strip()
    return tokens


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


def measure(slot: str, root_px: float, em_px: float, tokens: dict[str, str],
            seen: frozenset[str] = frozenset()):
    """(px, kind) with kind in {ok, unresolved, skip}."""
    s = slot.strip()
    if not s:
        return 0.0, "unresolved"
    low = s.lower()
    if low in SKIP_VALUE:
        return 0.0, "skip"
    if low == "0":
        return 0.0, "ok"
    m = LENGTH.match(s)
    if m:
        num, unit = float(m.group(1)), (m.group(2) or "").lower()
        if unit in ("", "px"):
            return num, "ok"
        if unit == "rem":
            return num * root_px, "ok"
        if unit == "em":
            return num * em_px, "ok"
        if unit == "pt":
            return num * 4.0 / 3.0, "ok"
        return 0.0, "unresolved"  # %, ch, vw, vh: no absolute claim
    vm = VAR_REF.match(s)
    if vm:
        name, fallback = vm.group(1), vm.group(2)
        if name not in seen and name in tokens:
            inner = split_slots(tokens[name])
            if len(inner) == 1:
                px, kind = measure(inner[0], root_px, em_px, tokens,
                                   seen | {name})
                if kind == "ok":
                    return px, "ok"
        if fallback:
            return measure(fallback.strip(), root_px, em_px, tokens,
                           seen | {name})
        return 0.0, "unresolved"
    if low.startswith("calc(") and s.endswith(")"):
        return _measure_calc(s[5:-1], root_px, em_px, tokens, seen)
    return 0.0, "unresolved"


def _measure_calc(expr: str, root_px: float, em_px: float,
                  tokens: dict[str, str], seen: frozenset[str]):
    """additive/subtractive calc over measurable terms; else unresolved."""
    total, sign, i = 0.0, 1.0, 0
    expr = expr.strip()
    while i < len(expr):
        if expr[i].isspace():
            i += 1
            continue
        if expr[i] in "+-" and i > 0:
            sign = 1.0 if expr[i] == "+" else -1.0
            i += 1
            continue
        if expr[i] == "-" and i == 0:
            sign = -1.0
            i += 1
            continue
        depth, k = 0, i
        while k < len(expr):
            c = expr[k]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            elif depth == 0 and c in " \t" and k > i:
                break
            k += 1
        term = expr[i:k].strip()
        if not term:
            return 0.0, "unresolved"
        if term.startswith("calc(") and term.endswith(")"):
            px, kind = _measure_calc(term[5:-1], root_px, em_px, tokens, seen)
            if kind != "ok":
                return 0.0, "unresolved"
            total += sign * px
        elif term.startswith("var("):
            vm = VAR_REF.match(term)
            if not vm or vm.group(1) not in tokens or vm.group(1) in seen:
                return 0.0, "unresolved"
            px, kind = measure(tokens[vm.group(1)].strip(), root_px, em_px,
                               tokens, seen | {vm.group(1)})
            if kind != "ok":
                return 0.0, "unresolved"
            total += sign * px
        else:
            lm = LENGTH.match(term)
            if not lm:
                return 0.0, "unresolved"
            unit = (lm.group(2) or "px").lower()
            if unit not in ("px", "rem", "em", "pt"):
                return 0.0, "unresolved"
            scale = {"px": 1.0, "rem": root_px, "em": em_px, "pt": 4.0 / 3.0}[unit]
            total += sign * float(lm.group(1)) * scale
        i = k
        sign = 1.0
    return total, "ok"


def resolve_leading(raw: str, root_px: float, own_px: float,
                    tokens: dict[str, str]):
    """(px, kind) for a line-height value.

    A unitless line-height is a RATIO of the element's own font-size, not a
    length (https://www.w3.org/TR/css-values-4/ + CSS 2.2 line-height). It is
    multiplied by own_px here; every other form goes through measure() with
    own_px as the em basis.
    """
    flat = raw.strip()
    m = LENGTH.match(flat)
    if m and not m.group(2):
        return float(m.group(1)) * own_px, "ok"
    vm = VAR_REF.match(flat)
    if vm:
        name, fallback = vm.group(1), vm.group(2)
        if name in tokens:
            inner = split_slots(tokens[name])
            if len(inner) == 1:
                return resolve_leading(inner[0], root_px, own_px, tokens)
        if fallback:
            return resolve_leading(fallback.strip(), root_px, own_px, tokens)
        return 0.0, "unresolved"
    return measure(flat, root_px, own_px, tokens)


def residual(value: float, unit: float) -> float:
    """signed distance from the nearest unit multiple.

    Ties break away from zero. Python's round() would break them to even
    (round(2.5) == 2), which makes a half-unit value report the WRONG sign
    depending on which multiple it lands between: 20px on an 8px unit would
    resolve to 16 (+4) instead of 24 (-4).
    """
    quotient = value / unit
    steps = math.floor(quotient + 0.5) if quotient >= 0 else math.ceil(quotient - 0.5)
    return round(value - steps * unit, 6)


def _finding(law: str, where: str, detail: dict) -> dict:
    return {"law": law, "where": where, "severity":
            "error" if law in ERROR_LAWS else "advisory", "detail": detail}


def expand_block(decls: dict[str, tuple[str, int]]):
    """prop -> (value, line) for the block-direction contributors of a rule.

    Later declarations win (last-wins within a rule); a block shorthand is
    expanded to its two block sides, and a full 4-slot shorthand to top/bottom.
    """
    out: dict[str, tuple[str, int]] = {}
    for prop, (value, line) in decls.items():
        if prop in BLOCK_PADDING or prop in BLOCK_BORDER:
            out[prop] = (value, line)
        elif prop in BLOCK_SHORTHAND:
            a, b = BLOCK_SHORTHAND[prop]
            slots = split_slots(value)
            if prop in ("padding", "border-width"):
                if len(slots) == 1:
                    top = bottom = slots[0]
                elif len(slots) == 2:
                    top = bottom = slots[0]
                elif len(slots) == 3:
                    top, bottom = slots[0], slots[2]
                elif len(slots) == 4:
                    top, bottom = slots[0], slots[2]
                else:
                    continue
            else:  # padding-block / border-block-width: 1 or 2 slots
                if len(slots) == 1:
                    top = bottom = slots[0]
                elif len(slots) == 2:
                    top, bottom = slots[0], slots[1]
                else:
                    continue
            out[a] = (top, line)
            out[b] = (bottom, line)
    return out


def audit(files: dict[str, str], opts: dict) -> tuple[list[dict], dict]:
    unit: float = opts["unit"]
    root_px: float = opts["root_px"]
    base_font_px: float = opts["base_font_px"]
    tol: float = opts["tol_px"]
    tokens = load_tokens(files)
    findings: list[dict] = []
    census = {"files": len(files), "rules": 0, "decls": 0, "text_rules": 0,
              "on_unit_stacks": 0, "off_unit_stacks": 0, "near_miss_stacks": 0,
              "unresolved_rules": 0, "line_heights_measured": 0,
              "contributors_measured": 0, "fractional_contributors": 0,
              "keyframes_skipped": 0, "inherited_font_size_rules": 0}
    residual_hist: dict[str, int] = {}
    drifts: list[tuple[float, str]] = []

    for path, raw in sorted(files.items()):
        text = strip_comments(raw)
        census["keyframes_skipped"] += len(
            re.findall(r"@(?:-[a-z]+-)?keyframes\b", text, re.IGNORECASE))
        for selector, scope, decls, line in walk_rules(text):
            census["rules"] += 1
            census["decls"] += len(decls)
            table: dict[str, tuple[str, int]] = {}
            for prop, value, dline in decls:
                table[prop] = (value, dline)
            if "line-height" not in table:
                continue
            census["text_rules"] += 1
            where = f"{path}:{line} {selector}"

            # own font-size (needed to normalize unitless / em leading)
            own_px, own_kind = base_font_px, "inherited"
            if "font-size" in table:
                px, kind = measure(table["font-size"][0], root_px, base_font_px,
                                   tokens)
                if kind == "ok":
                    own_px, own_kind = px, "own"
            if own_kind == "inherited":
                census["inherited_font_size_rules"] += 1

            lh_raw, lh_line = table["line-height"]
            lh_px, lh_kind = resolve_leading(lh_raw, root_px, own_px, tokens)
            if lh_kind != "ok":
                census["unresolved_rules"] += 1
                findings.append(_finding("A1", where, {
                    "selector": selector, "scope": list(scope),
                    "prop": "line-height", "paint": _clip(lh_raw),
                    "line": lh_line,
                    "reason": "line-height is not measurable in px; no rhythm claim"}))
                continue
            census["line_heights_measured"] += 1
            lh_flat = lh_raw.strip().lower()
            lh_unit = LENGTH.match(lh_flat)
            if own_kind == "inherited" and lh_unit is not None and (
                    lh_unit.group(2) or "").lower() in ("", "em"):
                findings.append(_finding("A2", where, {
                    "selector": selector, "scope": list(scope),
                    "paint": _clip(lh_raw), "assumed_font_px": own_px,
                    "line": lh_line,
                    "reason": "leading normalized against --base-font-px"}))

            lh_res = residual(lh_px, unit)
            half_res = residual(lh_px, unit / 2.0)
            if abs(lh_res) <= 1e-9:
                pass  # whole unit multiple: silent
            elif abs(half_res) <= 1e-9:
                findings.append(_finding("R2", where, {
                    "selector": selector, "scope": list(scope),
                    "paint": _clip(lh_raw), "px": lh_px, "unit": unit,
                    "residual_px": lh_res, "line": lh_line,
                    "drift_per_10_instances_px": round(abs(lh_res) * 10, 4),
                    "reason": "line-height is a half-unit multiple, not a whole one"}))
            elif abs(lh_res) <= tol:
                findings.append(_finding("R4", where, {
                    "selector": selector, "scope": list(scope),
                    "prop": "line-height", "paint": _clip(lh_raw), "px": lh_px,
                    "unit": unit, "residual_px": lh_res, "line": lh_line,
                    "drift_per_10_instances_px": round(abs(lh_res) * 10, 4),
                    "reason": "line-height misses the unit grid by under --tol-px"}))
            else:
                findings.append(_finding("R1", where, {
                    "selector": selector, "scope": list(scope),
                    "paint": _clip(lh_raw), "px": lh_px, "unit": unit,
                    "residual_px": lh_res, "line": lh_line,
                    "drift_per_10_instances_px": round(abs(lh_res) * 10, 4),
                    "reason": "line-height does not land on the base unit"}))

            contributors = [("line-height", lh_px, lh_line)]
            unresolved: list[dict] = []
            for prop, (value, dline) in sorted(expand_block(table).items()):
                px, kind = measure(value, root_px, own_px, tokens)
                if kind == "ok":
                    contributors.append((prop, px, dline))
                    census["contributors_measured"] += 1
                    if abs(px - round(px)) > 1e-6:
                        census["fractional_contributors"] += 1
                        findings.append(_finding("A3", where, {
                            "selector": selector, "scope": list(scope),
                            "prop": prop, "paint": _clip(value), "px": px,
                            "line": dline,
                            "reason": "fractional px contributor makes the stack "
                                      "arithmetic sub-pixel"}))
                elif kind == "unresolved":
                    unresolved.append({"prop": prop, "paint": _clip(value),
                                       "line": dline})
            if unresolved:
                census["unresolved_rules"] += 1
                findings.append(_finding("A1", where, {
                    "selector": selector, "scope": list(scope),
                    "prop": "block stack", "contributors": unresolved,
                    "line": line,
                    "reason": "a block contributor is not measurable in px; "
                              "no stack claim"}))
                continue

            stack = round(sum(px for _p, px, _l in contributors), 6)
            res = residual(stack, unit)
            key = f"{res:+.2f}"
            residual_hist[key] = residual_hist.get(key, 0) + 1
            if abs(res) <= 1e-9:
                census["on_unit_stacks"] += 1
                continue
            near = abs(res) <= tol
            if near:
                census["near_miss_stacks"] += 1
            else:
                census["off_unit_stacks"] += 1
                drifts.append((abs(res) * 10, where))
            # With no block contributor beyond the leading, the stack IS the
            # leading and R1/R2/R4 already reported that miss. Emitting R3 as
            # well would double-count one fact.
            if len(contributors) == 1:
                continue
            findings.append(_finding("R4" if near else "R3", where, {
                "selector": selector, "scope": list(scope), "unit": unit,
                "stack_px": stack, "residual_px": res,
                "drift_per_10_instances_px": round(abs(res) * 10, 4),
                "contributors": [{"prop": p, "px": px, "line": l}
                                 for p, px, l in contributors],
                "line": line,
                "reason": "composed block stack misses the unit grid"}))

    census["residual_histogram"] = dict(sorted(residual_hist.items()))
    census["max_drift_per_10_instances_px"] = (
        round(max(drifts)[0], 4) if drifts else 0.0)
    census["max_drift_where"] = max(drifts)[1] if drifts else None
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
    c, t = doc["census"], doc["totals"]
    out = [f"# spacing rhythm stack audit — {doc['schema']}", "",
           f"- unit: {doc['opts']['unit']}px | root: {doc['opts']['root_px']}px "
           f"| base font: {doc['opts']['base_font_px']}px | tol: "
           f"{doc['opts']['tol_px']}px",
           f"- files {c['files']} | rules {c['rules']} | text rules "
           f"{c['text_rules']} | on-unit stacks {c['on_unit_stacks']} | "
           f"off-unit {c['off_unit_stacks']} | unresolved {c['unresolved_rules']}",
           f"- errors {t['errors']} | advisories {t['advisories']} | "
           f"max drift per 10 stacked instances "
           f"{c['max_drift_per_10_instances_px']}px "
           f"({c['max_drift_where']})", "",
           "| law | where | stack px | residual | drift/10 | detail |",
           "| --- | --- | --- | --- | --- | --- |"]
    shown = doc["findings"] if top == 0 else doc["findings"][:top]
    for f in shown:
        d = f["detail"]
        out.append(
            f"| {f['law']} | {f['where']} | {d.get('stack_px', d.get('px', ''))} "
            f"| {d.get('residual_px', '')} "
            f"| {d.get('drift_per_10_instances_px', '')} "
            f"| {d.get('reason', '')} |")
    if top and len(doc["findings"]) > top:
        out.append(f"\n_… {len(doc['findings']) - top} more_")
    out.append("")
    out.append("Sources: " + " · ".join(doc["sources"]))
    return "\n".join(out) + "\n"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=TOOL, description=__doc__.split("\n")[0])
    p.add_argument("paths", nargs="*", help="CSS or HTML files")
    p.add_argument("--file", action="append", default=[], dest="more",
                   help="additional input file (repeatable)")
    p.add_argument("--unit", type=float, default=8.0,
                   help="base rhythm unit in px (default 8)")
    p.add_argument("--root-px", type=float, default=16.0, dest="root_px",
                   help="1rem in px (default 16)")
    p.add_argument("--base-font-px", type=float, default=16.0, dest="base_font_px",
                   help="inherited font-size for unitless leading (default 16)")
    p.add_argument("--tol-px", type=float, default=1.0, dest="tol_px",
                   help="residual tolerated before a miss (default 1)")
    p.add_argument("--top", type=int, default=40, help="print first N findings")
    p.add_argument("--max-findings", type=int, default=0, dest="max_findings",
                   help="cap findings in the payload (0 = all)")
    p.add_argument("--strict", action="store_true",
                   help="advisories move the exit code")
    p.add_argument("--json", action="store_true", help="print JSON not Markdown")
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
    if args.unit <= 0:
        return die(f"--unit must be > 0, got {args.unit}")
    if args.root_px <= 0:
        return die(f"--root-px must be > 0, got {args.root_px}")
    if args.base_font_px <= 0:
        return die(f"--base-font-px must be > 0, got {args.base_font_px}")
    if args.tol_px < 0:
        return die(f"--tol-px must be >= 0, got {args.tol_px}")
    if args.max_findings < 0:
        return die("--max-findings must be >= 0")
    for path in paths:
        if not path.lower().endswith((".css", ".html", ".htm")):
            return die("inputs must be .css, .html or .htm")
        try:
            open(path, "rb").close()
        except OSError as exc:
            return die(f"unreadable input: {exc.strerror}")

    files = css_sources(paths)
    opts = {"unit": args.unit, "root_px": args.root_px,
            "base_font_px": args.base_font_px, "tol_px": args.tol_px}
    findings, census = audit(files, opts)
    if census["text_rules"] == 0:
        return die("vacuous run: no rule declares line-height")
    if args.max_findings:
        findings = findings[: args.max_findings]
    doc = {"tool": TOOL, "version": VERSION, "schema": SCHEMA,
           "sources": SOURCES, "opts": opts, "census": census,
           "totals": totals(findings), "findings": findings}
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
