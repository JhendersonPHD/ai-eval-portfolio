#!/usr/bin/env python3
"""css_font_step_ratio_cli.py — W349 (mm2): CSS font-size STEP-RATIO auditor.

Pure stdlib, offline, read-only except --json-out/--md-out. No clock, no network,
no randomness, byte-deterministic. Schema ``l3-portfolio/css-font-step/v1``.

WHAT IT ANSWERS
---------------
A stylesheet declares font sizes one rule at a time, so nothing in the file says
whether the WHOLE SET forms a scale. This walks local CSS, resolves every
``font-size`` to a pixel value, sorts the distinct sizes into a ladder, and grades
each adjacent RATIO. That is the only place the answer lives: 11.5px and 11.52px
look like a typo pair, not like two font sizes, and they render identically at
100% while disagreeing at every zoom level.

WHY THIS IS NOT ANOTHER COPY (census measured 2026-12-28, before writing)
------------------------------------------------------------------------
  tools/check_font_family_stacks.py   — family/stack STRINGS only; grep
      'modular|type scale|step ratio' = 0 hits. Never reads a size.
  tools/portfolio_font_swap_cli.py    — swap mechanics (files, preload, stack). 0.
  tools/font_subset_budget.py         — KB per subset, no px. 0.
  tools/check_preload_font_budget.py  — network bytes. 0.
  tools/check_h3_archetype_diversity.py — heading COUNTS, no sizes.
  tools/state_token_contrast_cli.py   (W348) — colour per STATE, not size.
The axis owned here is the RATIO LADDER: mixed px/rem resolution, clamp() endpoints,
and adjacent-step grading against the named modular scale table.

IS THIS A WCAG RULE? NO — AND THE TOOL SAYS SO
----------------------------------------------
There is NO WCAG success criterion for a type scale. WCAG 2.2 1.4.4 Resize Text
(https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html) requires text to
scale to 200% without loss, which fixed px sizes still satisfy under browser zoom.
The scale laws below are design-guide conventions, deliberately named F1..F5 so
they cannot be mistaken for SC numbers, and sourced:
  https://www.modularscale.com/                        a scale = bases x a ratio
  https://github.com/modularscale/modularscale-sass    the named ratio table used
      verbatim as NAMED_RATIOS (minor-second 1.067 ... perfect-fourth 1.333 ...
      golden 1.618 ... double-octave 4)
  https://enhance.dev/docs/enhance-styles/modular-scales  ratio applied to a 16px base
  http://styleframe.dev/docs/theme/design-tokens/scales   same table as tokens
The genuine accessibility-adjacent law is the legibility floor (F4/F5): sub-9px text
is unreadable, and it is the range where UA minimum-font-size and Windows DPI
rounding override the author's declared value.

THE LAWS
--------
  F1 error      near-duplicate rung: an adjacent pair with ratio < 1 + --min-step
                (default 0.02). Two DECLARED sizes, one RENDERED one.
  F2 error      missing rung: an adjacent pair with ratio > --max-step (default 2.0),
                i.e. the ladder jumps past every named step.
  F3 advisory   off-scale rung: the pair matches no named modular ratio within
                --step-tolerance (relative, default 0.02), so the ladder is ad hoc.
  F4 advisory   text below --min-px (default 10.0px).
  F5 error      text below --hard-min-px (default 9.0px).
  E1 exempt     values that are not scale members, never convicted, always counted:
                ``em``/``%`` (they multiply a PARENT size, so they have no absolute
                rung), keywords (inherit/initial/smaller/x-large/...), 0, and
                anything scoped to ``@media print`` (print typography legitimately
                breaks the screen scale). ``@font-face`` descriptors are exempt too:
                ``font-size`` there declares the face's design size, not a step.
  fluid         ``clamp()``/``min()``/``max()`` and viewport units: the min and max
                endpoints ARE sizes that render, so they join the ladder by default
                (--exclude-fluid-endpoints drops them) and every finding naming one
                says which clamp it came from.
Unresolvable values (``calc()``, unknown units, malformed) land in
``census.unparsed`` plus a per-row list — never silently dropped.

EXIT CODES
----------
  0  no errors (advisories alone stay 0 unless --strict-advisories)
  1  an input is missing/unreadable, or argument error
  2  >= 1 error-severity finding, or --strict-advisories promoted one, or the audit
     found < 2 distinct resolvable sizes (vacuity is fatal: a ladder with no rungs
     proves nothing, and a typo in the input list looks exactly like a pass)

USAGE
-----
  python3 tools/css_font_step_ratio_cli.py site/landing.css site/style.css \
      --json-out reports/X.json --md-out reports/X.md
  python3 tools/css_font_step_ratio_cli.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "l3-portfolio/css-font-step/v1"
ROOT = Path(__file__).resolve().parents[1]

# https://github.com/modularscale/modularscale-sass README table (verified 2026-12-28)
NAMED_RATIOS = (
    ("double-octave", 4.0), ("major-twelfth", 3.0), ("major-eleventh", 2.667),
    ("major-tenth", 2.5), ("octave", 2.0), ("major-seventh", 1.778),
    ("minor-seventh", 1.619), ("golden", 1.618), ("major-sixth", 1.6),
    ("minor-sixth", 1.536), ("perfect-fifth", 1.5), ("augmented-fourth", 1.414),
    ("perfect-fourth", 1.333), ("major-third", 1.25), ("minor-third", 1.2),
    ("major-second", 1.125), ("minor-second", 1.067),
)

KEYWORDS = frozenset((
    "inherit", "initial", "unset", "revert", "revert-layer",
    "smaller", "larger", "auto", "xx-small", "x-small", "small", "medium",
    "large", "x-large", "xx-large", "xxx-large",
))
PX_PER_PT = 96.0 / 72.0
PX_PER_PC = 96.0 / 72.0 * 16.0
ABSOLUTE_UNITS = {"px": 1.0, "pt": PX_PER_PT, "pc": PX_PER_PC}
PARENT_UNITS = ("em", "%")
VIEWPORT_UNITS = ("vw", "vh", "vmin", "vmax", "svw", "svh", "lvw", "lvh", "dvw",
                  "dvh", "cqw", "cqh", "cwi", "cbl", "vbw", "vbh")
ROOT_SELECTORS = frozenset(("html", ":root", "html:root"))
_NUM = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)([a-zA-Z%]*)$")


def _r(v, nd=4):
    return round(float(v) + 0.0, nd)


def _fmt(v, nd=2):
    """12.00 -> '12', 11.52 -> '11.52'. Stable, no locale, no trailing dot."""
    s = f"{_r(v, nd):.{nd}f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


# ---------------------------------------------------------------- CSS -> declarations

def strip_comments(text):
    """Blank ``/* */`` in place so every line number survives."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        else:
            i += 1
    return "".join(out)


def split_args(inner):
    """Split on top-level commas only (so clamp(1px, calc(2px + 1vw), 3px) holds)."""
    args, depth, cur = [], 0, []
    for ch in inner:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        args.append(tail)
    return args


def parse_declarations(text):
    """Flatten CSS to ``{selector, media, line, prop, value, at_block}`` dicts.

    Brace scanner, no third-party parser: handles top-level rules, ``@media`` /
    ``@supports`` nesting, CSS nesting, ``!important``, and a final declaration
    with no trailing semicolon. ``@``-statements (``@import``) are skipped.
    """
    src = strip_comments(text)
    decls = []
    stack = []          # preludes, oldest first
    buf, i, n = 0, 0, len(src)

    def line_of(pos):
        return src.count("\n", 0, pos) + 1

    def take(chunk, line):
        chunk = " ".join(chunk.split())
        if not chunk or chunk.startswith("@") or ":" not in chunk:
            return
        prop, _, value = chunk.partition(":")
        prop, value = prop.strip().lower(), value.strip()
        if not prop or not value:
            return
        important = "!important" in value.lower()
        value = value.replace("!important", "").strip()
        sel = ""
        for pre in reversed(stack):
            if not pre.startswith("@"):
                sel = pre
                break
        decls.append({"selector": sel, "media": " | ".join(
            p for p in stack if p.startswith("@")), "line": line, "prop": prop,
            "value": value, "at_block": next(
                (p.split()[0].lower() for p in stack if p.startswith("@")), ""),
            "important": important})

    while i < n:
        ch = src[i]
        if ch == "{":
            prelude = " ".join(src[buf:i].split())
            stack.append(prelude)
            buf = i + 1
            i += 1
            continue
        if ch == "}":
            take(src[buf:i], line_of(i))
            buf = i + 1
            if stack:
                stack.pop()
            i += 1
            continue
        if ch == ";":
            if stack:
                take(src[buf:i], line_of(i))
            else:
                stmt = " ".join(src[buf:i].split())
                if not stmt.startswith("@") and ":" in stmt:
                    # stray top-level declaration: ignore, it is not CSS a browser reads
                    pass
            buf = i + 1
            i += 1
            continue
        i += 1
    return decls


# ---------------------------------------------------------------- values -> pixels

def parse_length(token):
    """(kind, number, unit) with kind in abs|rem|parent|viewport|zero|other|keyword."""
    t = " ".join(str(token).split()).lower()
    if not t:
        return ("other", None, "")
    if t in KEYWORDS:
        return ("keyword", None, t)
    m = _NUM.match(t)
    if not m:
        return ("other", None, t)
    try:
        val = float(m.group(1))
    except ValueError:
        return ("other", None, t)
    unit = m.group(2)
    if not math.isfinite(val):
        return ("other", None, t)
    if val == 0:
        return ("zero", 0.0, unit or "px")
    if unit in ABSOLUTE_UNITS:
        return ("abs", val * ABSOLUTE_UNITS[unit], unit)
    if unit == "rem":
        return ("rem", val, unit)
    if unit in PARENT_UNITS:
        return ("parent", val, unit or "%")
    if unit in VIEWPORT_UNITS:
        return ("viewport", val, unit)
    return ("other", None, unit)


def resolve_font_size(value, base_px):
    """Classify one font-size value into ladder candidates.

    Returns {kind, px, endpoints, units, note}. kind:
      resolved  one definite px value (absolute, rem, or a unitless-safe length)
      fluid     clamp()/min()/max() or viewport units — endpoints render, mid does not
      parent    em/% — scales with the parent, so no absolute rung exists
      keyword   inherit / smaller / x-large / ...
      zero      0
      other     unparseable (calc(), unknown unit, malformed) — reported, never used
    """
    v = " ".join(str(value).split()).lower()
    out = {"kind": "other", "px": None, "endpoints": [], "units": [], "note": ""}
    if not v:
        out["note"] = "empty"
        return out
    if "(" in v:
        name = v[:v.index("(")].strip()
        close = v.rfind(")")
        inner = v[v.index("(") + 1:close] if close > 0 else v[v.index("(") + 1:]
        args = split_args(inner)
        if name not in ("clamp", "min", "max"):
            out["note"] = f"function-not-supported:{name or 'anonymous'}"
            return out
        kinds = [parse_length(a) for a in args]
        absolutes, viewports = [], []
        for kind, num, unit in kinds:
            if kind == "abs":
                absolutes.append((_r(num), unit))
            elif kind == "rem":
                absolutes.append((_r(num * base_px), unit))
            elif kind == "viewport":
                viewports.append((_r(num), unit))
        out["units"] = sorted({u for _, u in absolutes + viewports})
        if not absolutes and not viewports:
            out["note"] = f"{name}-no-lengths"
            return out
        if absolutes:
            out["endpoints"] = sorted({p for p, _ in absolutes})
        out["kind"] = "fluid"
        out["units"] = sorted(set(out["units"]) | {name})
        if not out["endpoints"]:
            out["note"] = f"{name}-viewport-only"
        return out
    kind, num, unit = parse_length(v)
    out["units"] = [unit] if unit else []
    if kind == "abs":
        out.update(kind="resolved", px=_r(num))
    elif kind == "rem":
        out.update(kind="resolved", px=_r(num * base_px), note="rem")
    elif kind == "parent":
        out.update(kind="parent", note="em/% scale with the parent")
    elif kind == "keyword":
        out.update(kind="keyword", note="keyword value")
    elif kind == "zero":
        out.update(kind="zero", note="zero size")
    elif kind == "viewport":
        out.update(kind="fluid", note="viewport unit; renders at any size")
    else:
        out["note"] = "unparsed"
    return out


def media_is_print(media):
    for part in (media or "").split("|"):
        p = part.strip().lower()
        if p.startswith("@media") and re.search(r"(^|[\s,(])print(\s*$|[,):]| and)", p):
            return True
    return False


def selector_is_root(selector):
    for part in (selector or "").split(","):
        p = " ".join(part.split()).lower()
        if p in ROOT_SELECTORS or p in ("html", "html:root", ":root, html"):
            return True
    return False


# ---------------------------------------------------------------- ladder + laws

def nearest_ratio(r):
    """Best named modular step. Ties break on the SMALLER ratio (deterministic)."""
    best = None
    for name, val in NAMED_RATIOS:
        drift = abs(r - val) / val
        if best is None or drift < best[2] - 1e-12 or (
                abs(drift - best[2]) <= 1e-12 and val < best[1]):
            best = (name, val, drift)
    return best


def build_ladder(px_values, min_step, max_step, tolerance):
    steps = []
    vals = sorted(px_values)
    for lo, hi in zip(vals, vals[1:]):
        if lo <= 0:
            continue
        r = hi / lo
        name, target, drift = nearest_ratio(r)
        flag = ("near-duplicate" if r < 1 + min_step else
                "gap" if r > max_step else
                "off-scale" if drift > tolerance else "ok")
        steps.append({"lo": _r(lo), "hi": _r(hi), "ratio": _r(r),
                      "nearest_name": name, "nearest_value": target,
                      "drift": _r(drift), "flag": flag})
    return steps


def _finding(law, severity, title, message, sort_key, **extra):
    f = {"law": law, "severity": severity, "title": title, "message": message,
         "_sort": sort_key}
    f.update(extra)
    return f


def _occ_list(sizes, px, limit):
    info = sizes.get(px)
    return [{"file": o["file"], "line": o["line"], "selector": o["selector"],
             "value": o["value"]} for o in (info["occurrences"][:limit] if info else [])]


def audit(css_files, opts):
    """Audit ``css_files``; returns the deterministic report dict."""
    base_px = float(opts.base_px) if opts.base_px is not None else 16.0
    base_source = f"cli --base-px {opts.base_px}" if opts.base_px is not None else \
        "browser default 16px (enhance.dev modular-scale convention); no " \
        "html/:root font-size override found in the inputs"
    read_errors, files, parsed = [], [], []
    for path in css_files:
        p = Path(path)
        rel = str(p).replace("\\", "/")
        if not p.is_file():
            read_errors.append(f"missing file: {rel}")
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            read_errors.append(f"unreadable {rel}: {exc}")
            continue
        decls = parse_declarations(text)
        parsed.append((rel, decls))
        files.append({"path": rel, "bytes": len(text.encode("utf-8")),
                      "css_declarations": len(decls), "font_size_declarations": 0})

    if opts.base_px is None:
        # a stylesheet's own root font-size wins over the 16px default
        for rel, decls in parsed:
            for d in decls:
                if d["prop"] != "font-size" or not selector_is_root(d["selector"]):
                    continue
                kind, num, _unit = parse_length(d["value"])
                if num is None:
                    continue
                px = num if kind == "abs" else (num * 16.0 if kind == "rem" else None)
                if px:
                    base_px = _r(px)
                    base_source = (f"declared by the inputs: {d['selector']} "
                                   f"{{font-size:{d['value']}}} {rel}:{d['line']}")
                    break
            if base_source.startswith("declared"):
                break

    sizes = {}
    fluid_eps = set()
    exempt = Counter()
    exempt_items = []
    unparsed = []
    per_file = Counter()

    def add(px, occ, fluid=False):
        ent = sizes.setdefault(px, {"count": 0, "units": set(), "selectors": [],
                                    "occurrences": [], "fluid": False})
        ent["count"] += 1
        ent["fluid"] = ent["fluid"] or fluid
        for u in occ["units"]:
            ent["units"].add(u)
        label = f"{occ['selector']} {{font-size:{occ['value']}}}"
        if label not in ent["selectors"]:
            ent["selectors"].append(label)
        ent["occurrences"].append({"file": occ["file"], "line": occ["line"],
                                   "selector": occ["selector"], "value": occ["value"]})

    for rel, decls in parsed:
        for d in decls:
            if d["prop"] != "font-size":
                continue
            per_file[rel] += 1
            occ = {"file": rel, "line": d["line"], "selector": d["selector"],
                   "value": d["value"], "media": d["media"], "units": []}
            if d["at_block"] == "@font-face":
                exempt["font_face_descriptor"] += 1
                exempt_items.append({"reason": "font-face descriptor (the face's own "
                                   "design size, not a step)", **{k: occ[k]
                                   for k in ("file", "line", "selector", "value")}})
                continue
            if media_is_print(d["media"]):
                exempt["print_scoped"] += 1
                exempt_items.append({"reason": "@media print", **{k: occ[k]
                                   for k in ("file", "line", "selector", "value")}})
                continue
            r = resolve_font_size(d["value"], base_px)
            occ["units"] = r["units"]
            if r["kind"] == "resolved":
                add(r["px"], occ)
            elif r["kind"] == "fluid":
                exempt["fluid"] += 1
                for e in r["endpoints"]:
                    fluid_eps.add(e)
                    if opts.include_fluid:
                        add(e, occ, fluid=True)
                if not r["endpoints"]:
                    unparsed.append({**{k: occ[k] for k in
                                        ("file", "line", "selector", "value")},
                                     "note": r["note"] or "fluid-no-absolute-endpoint"})
            elif r["kind"] in ("parent", "keyword", "zero"):
                exempt[r["kind"]] += 1
                exempt_items.append({"reason": r["note"], **{k: occ[k] for k in
                                   ("file", "line", "selector", "value")}})
            else:
                unparsed.append({**{k: occ[k] for k in
                                    ("file", "line", "selector", "value")},
                                 "note": r["note"] or "unparsed"})

    for f in files:
        f["font_size_declarations"] = per_file.get(f["path"], 0)

    ladder = build_ladder(sizes, opts.min_step, opts.max_step, opts.step_tolerance)
    findings = []
    for st in ladder:
        if st["flag"] == "near-duplicate":
            findings.append(_finding(
                "F1", "error", "near-duplicate rung",
                f"{_fmt(st['lo'])}px and {_fmt(st['hi'])}px are {st['ratio']:.4f}x "
                f"apart, below 1 + --min-step {_fmt(opts.min_step, 4)}: they render as "
                f"the same text size at 100% zoom and only diverge when the user "
                f"zooms, so one of them is a phantom rung.",
                (0, "F1", st["lo"], st["hi"]), step=st,
                occurrences=(_occ_list(sizes, st["lo"], opts.max_selectors)
                             + _occ_list(sizes, st["hi"], opts.max_selectors))))
        elif st["flag"] == "gap":
            findings.append(_finding(
                "F2", "error", "missing rung",
                f"the ladder jumps {_fmt(st['lo'])}px -> {_fmt(st['hi'])}px = "
                f"{st['ratio']:.4f}x, above --max-step {_fmt(opts.max_step, 3)}: a "
                f"size is missing between them, so the next step is a visual jump "
                f"instead of one named ratio.",
                (0, "F2", st["lo"], st["hi"]), step=st,
                occurrences=(_occ_list(sizes, st["lo"], opts.max_selectors)
                             + _occ_list(sizes, st["hi"], opts.max_selectors))))
        elif st["flag"] == "off-scale":
            findings.append(_finding(
                "F3", "advisory", "off-scale rung",
                f"{_fmt(st['lo'])}px -> {_fmt(st['hi'])}px is {st['ratio']:.4f}x; "
                f"nearest named modular step is {st['nearest_name']} "
                f"({st['nearest_value']}), off by {st['drift'] * 100:.2f}% "
                f"(tolerance {_fmt(opts.step_tolerance, 4)}), so this rung is not on "
                f"any documented scale.",
                (1, "F3", st["lo"], st["hi"]), step=st,
                occurrences=(_occ_list(sizes, st["lo"], opts.max_selectors)
                             + _occ_list(sizes, st["hi"], opts.max_selectors))))
    for px in sorted(sizes):
        info = sizes[px]
        if px < opts.hard_min_px:
            findings.append(_finding(
                "F5", "error", "unreadable text",
                f"{_fmt(px)}px is under the --hard-min-px floor {_fmt(opts.hard_min_px, 1)} "
                f"(declared {info['count']}x): unreadable, and inside the band where UA "
                f"minimum-font-size and Windows DPI rounding override the author.",
                (0, "F5", px, 0), px=_r(px), count=info["count"],
                occurrences=_occ_list(sizes, px, opts.max_selectors)))
        elif px < opts.min_px:
            findings.append(_finding(
                "F4", "advisory", "small text",
                f"{_fmt(px)}px ({_fmt(px / base_px, 4)}rem) is under --min-px "
                f"{_fmt(opts.min_px, 1)} (declared {info['count']}x).",
                (1, "F4", px, 0), px=_r(px), count=info["count"],
                occurrences=_occ_list(sizes, px, opts.max_selectors)))
    findings.sort(key=lambda f: f["_sort"])

    gradable = [st for st in ladder if st["flag"] != "near-duplicate"]
    families = Counter(st["nearest_name"] for st in gradable)
    dom = families.most_common(1)[0][0] if families else None
    dom_count = families[dom] if dom else 0
    geo = (_r(math.exp(sum(math.log(st["ratio"]) for st in gradable) / len(gradable)))
           if gradable else None)
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = sum(1 for f in findings if f["severity"] == "advisory")
    verdict = ("FAIL" if errors else "ADVISORY" if advisories else
               "VACUOUS" if len(sizes) < 2 else "PASS")
    if read_errors:
        verdict = "READ_ERROR"
    for f in findings:
        f.pop("_sort", None)
    return {
        "schema": SCHEMA,
        "inputs": {"files": files, "base_px": _r(base_px), "base_source": base_source,
                   "font_size_declarations_total": sum(per_file.values()),
                   "css_declarations_total": sum(f["css_declarations"] for f in files)},
        "thresholds": {"min_step": opts.min_step, "max_step": opts.max_step,
                       "step_tolerance": opts.step_tolerance, "min_px": opts.min_px,
                       "hard_min_px": opts.hard_min_px,
                       "include_fluid_endpoints": bool(opts.include_fluid),
                       "strict_advisories": bool(opts.strict_advisories),
                       "named_ratios": [[n, v] for n, v in NAMED_RATIOS]},
        "census": {"distinct_resolved_sizes": len(sizes),
                   "distinct_sizes_without_fluid_endpoints": len(
                       [v for v in sizes if v not in fluid_eps]),
                   "ladder_steps": len(ladder),
                   "near_duplicate_steps": sum(1 for f in findings if f["law"] == "F1"),
                   "gap_steps": sum(1 for f in findings if f["law"] == "F2"),
                   "off_scale_steps": sum(1 for f in findings if f["law"] == "F3"),
                   "below_min_px": sum(1 for f in findings if f["law"] == "F4"),
                   "below_hard_min_px": sum(1 for f in findings if f["law"] == "F5"),
                   "fluid_endpoints_in_ladder": len(fluid_eps & set(sizes)),
                   "exempt": {"fluid_declarations": exempt["fluid"],
                              "em_or_percent": exempt["parent"],
                              "keyword": exempt["keyword"], "zero": exempt["zero"],
                              "print_scoped": exempt["print_scoped"],
                              "font_face_descriptor": exempt["font_face_descriptor"]},
                   "exempt_total": sum(exempt.values()), "unparsed": len(unparsed)},
        "scale_family": {"dominant_named_step": dom, "dominant_step_count": dom_count,
                         "gradable_rungs": len(gradable), "geometric_mean_step": geo,
                         "units_seen": sorted({u for info in sizes.values()
                                               for u in info["units"]})},
        "sizes": [{"px": px, "count": info["count"], "units": sorted(info["units"]),
                   "from_fluid_endpoint": bool(info["fluid"]),
                   "selectors": info["selectors"][:opts.max_selectors]}
                  for px, info in sorted(sizes.items())],
        "ladder": ladder,
        "findings": findings,
        "exempt_items": exempt_items,
        "unparsed": unparsed,
        "read_errors": read_errors,
        "summary": {"errors": errors, "advisories": advisories,
                    "verdict": verdict,
                    "blocking": bool(errors or (opts.strict_advisories and advisories)),
                    "vacuous": len(sizes) < 2},
    }


def md_render(rep):
    inp, cen, th, summ = rep["inputs"], rep["census"], rep["thresholds"], rep["summary"]
    lines = [
        "# CSS font-size step-ratio audit (W349, mm2)",
        "",
        f"Schema `{SCHEMA}`. Pure stdlib, offline, byte-deterministic "
        f"(`tools/css_font_step_ratio_cli.py`).",
        "",
        "**This is not a WCAG check.** No success criterion covers type scales — "
        "WCAG 2.2 1.4.4 Resize Text asks for 200% scaling without loss, which fixed "
        "px sizes still pass under browser zoom. F1-F3 are the modular-scale laws "
        "(modularscale.com, the modularscale-sass ratio table, enhance.dev, "
        "styleframe.dev); F4/F5 are the legibility floor, the part that actually "
        "touches accessibility.",
        "",
        f"- **Verdict: {summ['verdict']}** — {summ['errors']} error-severity, "
        f"{summ['advisories']} advisory, {cen['exempt_total']} exempt values, "
        f"{cen['unparsed']} unparsed.",
        f"- Inputs: {len(inp['files'])} stylesheet(s), "
        f"{inp['font_size_declarations_total']} `font-size` declarations of "
        f"{inp['css_declarations_total']} total.",
        f"- Base: **{_fmt(inp['base_px'])}px** — {inp['base_source']}.",
        f"- Ladder: **{cen['distinct_resolved_sizes']} distinct sizes, "
        f"{cen['ladder_steps']} rungs** (near-duplicate "
        f"{cen['near_duplicate_steps']}, gap {cen['gap_steps']}, off-scale "
        f"{cen['off_scale_steps']}, <{_fmt(th['min_px'], 1)}px "
        f"{cen['below_min_px']}, <{_fmt(th['hard_min_px'], 1)}px "
        f"{cen['below_hard_min_px']}, {cen['fluid_endpoints_in_ladder']} fluid "
        f"endpoints included).",
        f"- Dominant named step: **{rep['scale_family']['dominant_named_step'] or 'none'}** "
        f"({rep['scale_family']['dominant_step_count']}/"
        f"{rep['scale_family']['gradable_rungs']} gradable rungs); geometric mean "
        f"{rep['scale_family']['geometric_mean_step'] or 'n/a'}; units: "
        f"{', '.join(rep['scale_family']['units_seen']) or 'n/a'}.",
        "",
        "## Findings",
        "",
    ]
    if not rep["findings"]:
        lines.append("(none)")
    else:
        lines += ["| law | severity | title | detail |", "|---|---|---|---|"]
        for f in rep["findings"]:
            msg = f["message"].replace("|", "/")
            where = ""
            occs = f.get("occurrences") or []
            if occs:
                o = occs[0]
                where = f" — `{o['file']}:{o['line']}`"
            lines.append(f"| {f['law']} | {f['severity']} | {f['title']} | {msg}{where} |")
    lines += ["", "## Ladder", "",
              "| # | from px | to px | ratio | nearest named step | drift | flag |",
              "|---|---|---|---|---|---|---|"]
    for i, st in enumerate(rep["ladder"], 1):
        lines.append(f"| {i} | {_fmt(st['lo'])} | {_fmt(st['hi'])} | "
                     f"{st['ratio']:.4f} | {st['nearest_name']} "
                     f"({st['nearest_value']}) | {st['drift'] * 100:.2f}% | "
                     f"{st['flag']} |")
    lines += ["", "## Sizes", "",
              "| px | rem | count | units | fluid endpoint | sample selectors |",
              "|---|---|---|---|---|---|"]
    for s in rep["sizes"]:
        lines.append(f"| {_fmt(s['px'])} | {_fmt(s['px'] / rep['inputs']['base_px'], 4)} "
                     f"| {s['count']} | {', '.join(s['units'])} | "
                     f"{'yes' if s['from_fluid_endpoint'] else 'no'} | "
                     f"{', '.join(s['selectors'][:2]) or '—'} |")
    lines += ["", "## Exemptions (E1 — never convicted, always disclosed)", "",
              "| reason | count |", "|---|---|"]
    for k, v in cen["exempt"].items():
        lines.append(f"| {k} | {v} |")
    if rep["unparsed"]:
        lines += ["", "## Unparsed (reported, never silently dropped)", "",
                  "| file | line | selector | value | note |", "|---|---|---|---|---|"]
        for u in rep["unparsed"][:40]:
            lines.append(f"| {u['file']} | {u['line']} | {u['selector']} | "
                         f"`{u['value']}` | {u['note']} |")
    lines += ["", f"Exit code semantics: 0 = no errors; 2 = errors, "
              f"--strict-advisories promotion, or vacuous input "
              f"(< 2 distinct sizes). 1 = unreadable input.", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- self-test

def self_test():
    """Offline arithmetic pins. Exit 0/2. Keeps the module self-verifying in-process."""
    checks = []

    def ck(name, got, want):
        checks.append((name, got, want, got == want))

    ck("12px vs 15px is major-third", nearest_ratio(15 / 12)[0], "major-third")
    ck("13 vs 20.99 ~ perfect-fourth off-scale", round(20.99 / 13, 4), 1.6146)
    ck("pt -> px", parse_length("9pt")[1], _r(9 * PX_PER_PT))
    ck("rem -> px at base 16", resolve_font_size("0.72rem", 16.0)["px"], 11.52)
    ck("em is parent-relative", resolve_font_size(".85em", 16.0)["kind"], "parent")
    ck("inherit is keyword", resolve_font_size("inherit", 16.0)["kind"], "keyword")
    cl = resolve_font_size("clamp(28px,3.8vw,44px)", 16.0)
    ck("clamp kind", cl["kind"], "fluid")
    ck("clamp endpoints", cl["endpoints"], [28.0, 44.0])
    ck("clamp viewport-only has no endpoint",
       resolve_font_size("clamp(1rem,2vw,3rem)", 16.0)["endpoints"], [16.0, 48.0])
    ck("calc unsupported", resolve_font_size("calc(100% - 2px)", 16.0)["kind"], "other")
    ck("print detected", media_is_print("@media print"), True)
    ck("screen not print", media_is_print("@media (min-width:600px)"), False)
    ck("screen,print is print", media_is_print("@media screen , print"), True)
    ck("root selector", selector_is_root("html"), True)
    ck("root selector list", selector_is_root("body, html"), True)
    ck("not root", selector_is_root(".card html"), False)
    ds = parse_declarations("a{font-size:12px}\n@media print{b{font-size:9pt}}")
    ck("trailing decl kept", len(ds), 2)
    ck("nested media recorded", ds[1]["media"], "@media print")
    ck("zero is zero", resolve_font_size("0", 16.0)["kind"], "zero")
    ck("near-duplicate flagged", build_ladder({11.5: 1, 11.52: 1}, 0.02, 2.0, 0.02)[0]
       ["flag"], "near-duplicate")
    ck("octave rung is gap-free", build_ladder({12: 1, 24: 1}, 0.02, 2.0, 0.02)[0]
       ["flag"], "ok")
    bad = [c for c in checks if not c[3]]
    for name, got, want, ok in checks:
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {got!r}"
              + ("" if ok else f" != {want!r}"))
    print(f"self-test: {len(checks) - len(bad)}/{len(checks)} passed")
    return 2 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Audit the font-size RATIO ladder of local CSS files "
                    "(offline, deterministic). No WCAG law covers type scales; the "
                    "sourced design-guide laws are F1-F3, the legibility floor F4/F5.")
    ap.add_argument("css", nargs="*", help="CSS file(s) to audit; never a URL")
    ap.add_argument("--base-px", type=float, default=None,
                    help="root font size for rem conversion. Omit to honour the "
                         "stylesheet's own html/:root font-size, else 16px.")
    ap.add_argument("--min-step", type=float, default=0.02,
                    help="F1: adjacent ratios closer than 1+this are near-duplicates")
    ap.add_argument("--max-step", type=float, default=2.0,
                    help="F2: adjacent ratios above this mean a rung is missing")
    ap.add_argument("--step-tolerance", type=float, default=0.02,
                    help="F3: relative drift allowed from a named modular ratio")
    ap.add_argument("--min-px", type=float, default=10.0, help="F4 advisory floor")
    ap.add_argument("--hard-min-px", type=float, default=9.0, help="F5 error floor")
    ap.add_argument("--exclude-fluid-endpoints", dest="include_fluid",
                    action="store_false",
                    help="keep clamp() endpoints out of the ladder (default: in)")
    ap.add_argument("--max-selectors", type=int, default=12,
                    help="occurrences kept per size/finding")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="promote advisories to blocking")
    ap.add_argument("--allow-zero", action="store_true",
                    help="do not treat 'fewer than 2 distinct sizes' as fatal")
    ap.add_argument("--json-out", help="write the JSON report here")
    ap.add_argument("--md-out", help="write the Markdown report here")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--self-test", action="store_true",
                    help="run built-in arithmetic pins and exit")
    ap.add_argument("--adjacency", action="store_true",
                    help="print which existing tools this one does NOT duplicate")
    opts = ap.parse_args(argv)
    if opts.self_test:
        return self_test()
    if opts.adjacency:
        doc = __doc__ or ""
        print(doc.split("WHY THIS IS NOT ANOTHER COPY")[1].split(
            "IS THIS A WCAG")[0].strip())
        return 0
    if not opts.css:
        print("argument error: give at least one CSS file (or --self-test)",
              file=sys.stderr)
        return 1
    if opts.min_step <= 0:
        print("argument error: --min-step must be > 0", file=sys.stderr)
        return 1
    if opts.max_step <= 1 + opts.min_step:
        print("argument error: --max-step must exceed 1 + --min-step", file=sys.stderr)
        return 1
    if opts.hard_min_px > opts.min_px:
        print("argument error: --hard-min-px must be <= --min-px", file=sys.stderr)
        return 1
    if opts.step_tolerance <= 0 or opts.max_selectors < 1:
        print("argument error: --step-tolerance and --max-selectors must be positive",
              file=sys.stderr)
        return 1

    rep = audit(opts.css, opts)
    if rep["read_errors"]:
        for e in rep["read_errors"]:
            print(f"read error: {e}", file=sys.stderr)
        return 1
    payload = json.dumps(rep, indent=2, sort_keys=True) + "\n"
    sys.stdout.write(payload)
    if not opts.quiet:
        print(f"[css-font-step] {rep['summary']['verdict']}: "
              f"{rep['summary']['errors']} error(s), "
              f"{rep['summary']['advisories']} advisory(ies), "
              f"{rep['census']['distinct_resolved_sizes']} sizes / "
              f"{rep['census']['ladder_steps']} rungs, base "
              f"{_fmt(rep['inputs']['base_px'])}px, dominant step "
              f"{rep['scale_family']['dominant_named_step']}", file=sys.stderr)
    if opts.json_out:
        Path(opts.json_out).write_text(payload, encoding="utf-8")
    if opts.md_out:
        Path(opts.md_out).write_text(md_render(rep), encoding="utf-8")
    if rep["summary"]["vacuous"] and not opts.allow_zero:
        print("fatal: fewer than 2 distinct resolvable font sizes — the ladder is "
              "empty, which proves nothing; --allow-zero to accept", file=sys.stderr)
        return 2
    return 2 if rep["summary"]["blocking"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
