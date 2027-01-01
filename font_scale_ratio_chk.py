"""font_scale_ratio_chk — heading-to-body type-scale steps, monotonic and
readable ACROSS breakpoints.

Pure stdlib (``re`` only), offline, deterministic, no I/O, no CLI wrapper.
A declared fluid scale is a FUNCTION of viewport, not a number:
``clamp(1.5rem, 1.2rem + 1.5vw, 3rem)`` means h1 sits 30px above body on a
1440 screen and possibly BELOW it on a narrow one if the clamp minimum is
too small. A checker that only sees one resolved viewport (the sibling
``typography_scale_chk.py``) or only the distinct declared sizes in a
stylesheet (``tools/css_font_step_ratio_cli.py``) cannot see that the
LADDER CROSSOVER happens between breakpoints. This module evaluates every
role's size at every breakpoint width, and grades the scale where it
actually lives: the whole curve.

Laws this module guarantees (and the tests assert):
  * FSR001_body_floor — the body size stays >= ``min_body_px`` (16 default)
    at every breakpoint: readability is the baseline the whole ladder is
    measured against (MDN line-height/font-size guidance; a 16px base is
    the reference used by modularscale.com tables);
  * FSR002_ladder_inversion — every heading is STRICTLY LARGER than body
    at every breakpoint: a heading equal to or smaller than the text it
    heads destroys the hierarchy (Smashing Magazine, fluid typography:
    https://www.smashingmagazine.com/2022/01/modern-fluid-typography-css-clamp/);
  * FSR003_ladder_disorder — size descends strictly as heading level
    deepens (h1 >= h2 >= ... >= body); a child larger than its parent is
    a hierarchy inversion regardless of ratio;
  * FSR004_indistinct_step — each adjacent ladder pair (including
    last-heading→body) differs by at least ``min_step_ratio``
    (default 1.10): design guides put the smallest useful hierarchy
    step at a minor third+ (adjacent headings "at least 20-25%" per
    the DeveloperUX typographic-hierarchy checklist,
    https://developerux.com/2026-08-18/typographic-hierarchies-checklist/
    ; the knob is deliberately configurable);
  * FSR005_negative_slope — no role SHRINKS as the viewport grows:
    a negative slope means the clamp preferred-value was authored
    backwards (e.g. ``1.2rem - 1.5vw``) and the ladder crossings
    happen mid-resize (fluid-type guides are unanimous that the
    preferred term's viewport coefficient must be non-negative);
  * FSR006_flattened_hierarchy — the TOP heading stays at least
    ``min_heading_ratio`` (default 1.25, a major third) above body at
    every breakpoint: a scale whose extremes converge at desktop
    reads as one size;
  * fail-closed: unparseable lengths, unsupported units/functions
    (``em``/``vh``/``vmin``/``calc``/``round``/nested clamp), missing
    body role, empty/duplicated/non-increasing breakpoints, bad ladder
    names all raise ``FontScaleRatioError`` — never a silent pass;
  * reports are deterministic: findings sorted by (breakpoint, role,
    code), the resolved matrix included, caller input never mutated.

IS THIS WCAG? Only FSR001 leans on guidance (base readability); WCAG 2.2
sets no type-scale criterion — SC 1.4.4 Resize Text
(https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html) is about
zoomability, not ladder shape. Codes are named FSR### so they can never
be mistaken for SC numbers.
"""
from __future__ import annotations

import re

SCHEMA = "l3-portfolio/font-scale-ratio/v1"

FSR_BODY_FLOOR = "FSR001_body_floor"
FSR_INVERSION = "FSR002_ladder_inversion"
FSR_DISORDER = "FSR003_ladder_disorder"
FSR_INDISTINCT = "FSR004_indistinct_step"
FSR_NEG_SLOPE = "FSR005_negative_slope"
FSR_FLAT = "FSR006_flattened_hierarchy"

DEFAULT_LADDER = ("h1", "h2", "h3", "h4", "h5", "h6")
DEFAULT_BREAKPOINTS = (360, 768, 1440)

_TERM_RE = re.compile(r"^[+-]?([0-9]*\.?[0-9]+)(px|rem|vw)$")


class FontScaleRatioError(ValueError):
    """Input is malformed: unparseable size, bad breakpoints or ladder."""


def _split_top_level(expr, sep):
    """Split on `sep` ignoring parentheses depth."""
    parts, depth, cur = [], 0, ""
    for ch in expr:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == sep and depth == 0 and cur:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if depth != 0:
        raise FontScaleRatioError(f"size: unbalanced parentheses in {expr!r}")
    parts.append(cur)
    return parts


def _parse_term(token):
    token = (token.strip().lower().replace("+ ", "+").replace("- ", "-")
             .replace(" ", ""))
    if not token:
        raise FontScaleRatioError("size: empty term in expression")
    sign = 1.0
    if token[0] in "+-":
        if token[0] == "-":
            sign = -1.0
        token = token[1:]
    match = _TERM_RE.match("+" + token)
    if not match:
        if "(" in token or ")" in token:
            raise FontScaleRatioError(
                f"size {token!r}: nested functions unsupported in terms")
        raise FontScaleRatioError(f"size {token!r}: not a +-/px/rem/vw term")
    return sign * float(match.group(1)), match.group(2)


def eval_size(spec, viewport, *, root_px=16.0):
    """Resolve one size spec (number/px/rem/vw/clamp, vw+length sums) to px."""
    if isinstance(spec, (int, float)) and not isinstance(spec, bool):
        value = float(spec)
        if not value > 0:
            raise FontScaleRatioError(f"size {spec!r}: must be > 0")
        return value
    if not isinstance(spec, str):
        raise FontScaleRatioError(
            f"size: must be a number or string, got {type(spec).__name__}")
    text = spec.strip()
    lowered = text.lower()
    for func in ("calc(", "min(", "max(", "round("):
        if func in lowered:
            raise FontScaleRatioError(
                f"size {spec!r}: unsupported function {func[:-1]}()")
    if "clamp(" in lowered and not lowered.startswith("clamp("):
        raise FontScaleRatioError(
                f"size {spec!r}: unsupported function clamp()")
    if isinstance(viewport, bool) or not isinstance(viewport, (int, float)) \
            or not viewport > 0:
        raise FontScaleRatioError(f"viewport: must be > 0, got {viewport!r}")
    if not isinstance(root_px, (int, float)) or isinstance(root_px, bool) \
            or not root_px > 0:
        raise FontScaleRatioError(f"root_px: must be > 0, got {root_px!r}")

    def unit_px(amount, unit):
        if unit == "px":
            return amount
        if unit == "rem":
            return amount * root_px
        return amount * viewport / 100.0

    def eval_expr(expr):
        total = 0.0
        pieces = []
        rest = expr.strip()
        if rest[:1] in ("+", "-"):
            rest = rest[:1] + rest[1:].lstrip()
        else:
            rest = rest.lstrip()
        while True:
            cut = None
            depth = 0
            for idx in range(1, len(rest)):
                ch = rest[idx]
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                elif ch in "+-" and depth == 0:
                    cut = idx
                    break
            piece = rest if cut is None else rest[:cut]
            pieces.append(piece)
            if cut is None:
                break
            rest = rest[cut:]
        for piece in pieces:
            amount, unit = _parse_term(piece)
            total += unit_px(abs(amount), unit) * (1 if amount >= 0 else -1)
        return total

    if lowered.startswith("clamp(") and text.endswith(")"):
        inner = text[len("clamp("):-1]
        args = [a.strip() for a in _split_top_level(inner, ",")]
        if len(args) != 3:
            raise FontScaleRatioError(
                f"size {spec!r}: clamp needs exactly 3 args, got {len(args)}")
        low = eval_expr(args[0])
        pref = eval_expr(args[1])
        high = eval_expr(args[2])
        # CSS clamp(MIN, VAL, MAX) == max(MIN, min(VAL, MAX))
        result = max(low, min(pref, high))
    else:
        result = eval_expr(text)
    if not result > 0:
        raise FontScaleRatioError(
            f"size {spec!r}: resolves to {result:g}px at {viewport:g}px "
            f"viewport (must be > 0)")
    return result


def _check_ladder(scale, breakpoints, *, body_role, ladder,
                  min_step_ratio, min_heading_ratio, min_body_px):
    if not isinstance(scale, dict) or not scale:
        raise FontScaleRatioError(
            f"scale: must be a non-empty dict of role→size, got "
            f"{type(scale).__name__}")
    if not isinstance(body_role, str):
        raise FontScaleRatioError(
            f"body_role: must be a string, got {body_role!r}")
    if body_role not in scale:
        raise FontScaleRatioError(f"scale: missing body role {body_role!r}")
    if isinstance(ladder, str) or not isinstance(ladder, (tuple, list)):
        raise FontScaleRatioError(
            f"ladder: must be a sequence of role names, got {ladder!r}")
    rungs = []
    for role in ladder:
        if not isinstance(role, str):
            raise FontScaleRatioError(
                f"ladder: role names must be strings, got {role!r}")
        if role == body_role:
            raise FontScaleRatioError(
                f"ladder: {role!r} cannot also be the body role")
        if role in scale and role not in rungs:
            rungs.append(role)
    if not rungs:
        raise FontScaleRatioError("ladder: no scale roles matched the ladder")
    rungs.append(body_role)
    if not breakpoints or isinstance(breakpoints, (int, float, str)):
        raise FontScaleRatioError(
            f"breakpoints: need a sequence of widths, got {breakpoints!r}")
    widths = list(breakpoints)
    for width in widths:
        if isinstance(width, bool) or not isinstance(width, (int, float)) \
                or not width > 0:
            raise FontScaleRatioError(
                f"breakpoints: widths must be numbers > 0, got {width!r}")
    if any(widths[i] >= widths[i + 1] for i in range(len(widths) - 1)):
        raise FontScaleRatioError(
            f"breakpoints: must be strictly increasing, got {widths!r}")
    for name, lo in (("min_step_ratio", min_step_ratio),
                     ("min_heading_ratio", min_heading_ratio)):
        if isinstance(lo, bool) or not isinstance(lo, (int, float)) \
                or not lo > 1.0:
            raise FontScaleRatioError(f"{name}: must be > 1.0, got {lo!r}")
    if isinstance(min_body_px, bool) or not isinstance(min_body_px, (int, float)) \
            or not min_body_px > 0:
        raise FontScaleRatioError(
            f"min_body_px: must be > 0, got {min_body_px!r}")
    return rungs, widths


def check_scale(scale, breakpoints=None, *, body_role="body",
                ladder=DEFAULT_LADDER, min_step_ratio=1.10,
                min_heading_ratio=1.25, min_body_px=16.0, root_px=16.0):
    """Grade a declared role→size scale at every breakpoint; standard report."""
    rungs, widths = _check_ladder(
        scale, breakpoints if breakpoints is not None else DEFAULT_BREAKPOINTS,
        body_role=body_role, ladder=ladder, min_step_ratio=min_step_ratio,
        min_heading_ratio=min_heading_ratio, min_body_px=min_body_px)
    matrix = {}
    for width in widths:
        matrix[width] = {role: round(eval_size(scale[role], width,
                                               root_px=root_px), 4)
                         for role in rungs}

    def finding(code, *, role, width, severity, message, **extra):
        return {"code": code, "severity": severity, "role": role,
                "breakpoint": width, "message": message, **extra}

    findings = []
    for width in widths:
        sizes = matrix[width]
        body = sizes[body_role]
        if body < min_body_px:
            findings.append(finding(
                FSR_BODY_FLOOR, role=body_role, width=width,
                severity="warning",
                message=f"body {body:g}px below floor {min_body_px:g}px"))
        for child in rungs[:-1]:
            if sizes[child] <= body:
                findings.append(finding(
                    FSR_INVERSION, role=child, width=width, severity="error",
                    message=f"{child} {sizes[child]:g}px <= body {body:g}px"))
        top = rungs[0]
        top_ratio = sizes[top] / body
        if top_ratio < min_heading_ratio:
            findings.append(finding(
                FSR_FLAT, role=top, width=width, severity="warning",
                ratio=round(top_ratio, 4),
                message=f"top heading {top} only {top_ratio:.3f}x body "
                        f"(floor {min_heading_ratio:g})"))
        for idx in range(len(rungs) - 1, 0, -1):
            child, parent = rungs[idx], rungs[idx - 1]
            ratio = sizes[parent] / sizes[child]
            if sizes[child] > sizes[parent] + 1e-9:
                findings.append(finding(
                    FSR_DISORDER, role=child, width=width, severity="error",
                    from_role=parent, to_role=child,
                    message=f"{child} {sizes[child]:g}px larger than "
                            f"{parent} {sizes[parent]:g}px"))
            if ratio < min_step_ratio:
                findings.append(finding(
                    FSR_INDISTINCT, role=child, width=width,
                    severity="error", from_role=parent, to_role=child,
                    ratio=round(ratio, 4),
                    message=f"{parent}->{child} step {ratio:.3f} below "
                            f"min_step_ratio {min_step_ratio:g}"))
    for role in rungs:
        for prev, width in zip(widths, widths[1:]):
            if matrix[width][role] < matrix[prev][role] - 1e-9:
                findings.append(finding(
                    FSR_NEG_SLOPE, role=role, width=width, severity="error",
                    message=f"{role} shrinks from {prev}px ({matrix[prev][role]:g}) "
                            f"to {width}px ({matrix[width][role]:g}): "
                            f"negative fluid slope"))
    errors = [f for f in findings if f["severity"] == "error"]
    return {
        "schema": SCHEMA,
        "ok": not errors,
        "breakpoints": widths,
        "rungs": list(rungs),
        "matrix": {str(w): dict(m) for w, m in matrix.items()},
        "findings": sorted(findings, key=lambda f: (f["breakpoint"],
                                                    f["role"], f["code"])),
        "counts": {"breakpoints": len(widths), "roles": len(rungs),
                   "errors": len(errors),
                   "warnings": len(findings) - len(errors)},
    }


def format_findings(report):
    """One stable line per finding: ``@<bp>px ROLE CODE [sev] message``."""
    lines = []
    for f in report["findings"]:
        lines.append(f"@{f['breakpoint']:g}px {f['role']} {f['code']} "
                     f"[{f['severity']}] {f['message']}")
    return lines
