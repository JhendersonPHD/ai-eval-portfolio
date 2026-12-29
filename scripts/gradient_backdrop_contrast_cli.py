#!/usr/bin/env python3
"""gradient_backdrop_contrast_cli.py — W353 (mm2): GRADIENT-BACKDROP contrast sweep.

Schema ``l3-portfolio/gradient-backdrop-contrast/v1``. Pure stdlib, offline,
read-only except ``--out`` / ``--json-out``. No clock, no network, no RNG,
byte-deterministic.

THE QUESTION
------------
A pair auditor that reads a flat background answers "does this foreground pass
on ``#0b0f14``?".  A card whose backdrop is ``linear-gradient(155deg,
rgba(19,26,37,.96), rgba(14,19,28,.98))`` has no single background colour: the
contrast against the text CHANGES ALONG THE GRADIENT LINE, and the worst point
is not necessarily at a declared stop.  This CLI sweeps the line and reports the
WORST ratio, WHERE it happens, and the best/worst interval.

WHY THIS IS NOT ANOTHER COPY (census measured 2026-12-29, before writing)
------------------------------------------------------------------------
Every gradient-aware contrast tool in this repo SKIPS a gradient backdrop
instead of measuring it:

  scripts/check_color_token_contrast.py:430-434   returns ``None, "gradient"``
  scripts/check_style_dark_contrast.py:513,588    ``gradient_backdrop`` / "not measured"
  scripts/css_contrast_rule_site_sc_cli.py:318    "gradient/image values are counted, not guessed"
  scripts/portfolio_dark_contrast_tokens_cli.py:376  ``(None, "gradient")``
  scripts/ui_contrast_fontsize_audit.py:57        C5 ``value_unresolved``
  tools/check_css_contrast_pairs.py:127,246       census only, "no ratio"
  tools/check_sparkline_contrast.py:16            A1 ``unresolvable_paint``
  scripts/check_svg_contrast.py:32-33             "a gradient cannot be judged"

The flat-colour auditors each own a different axis and are left alone:
``wcag_palette_contrast_cli.py`` (W312, token tree, no theme, grades a pair
once), ``theme_token_contrast_matrix_cli.py`` (W323, theme-keyed fg x bg
Cartesian matrix + cross-theme verdict), ``design_token_contrast_pairs_cli.py``
(W471, CSS + ``--pairs`` manifest, ``color-mix``, alpha composited source-over
on a FLAT background), ``state_token_contrast_cli.py`` (W348, state-aware,
composites alpha over a flat bg only — see its own comment at line 343),
``check_contrast_pairs.py`` (W181, Markdown-declared pairs),
``check_color_contrast.py`` (FT5 W359, flat CSS rule blocks),
``dark_contrast_remediation_cli.py`` (C1/C2 repair), and the SVG matrix
renderers ``palette_contrast_repair_svg.py`` / ``theme_contrast_matrix_svg.py``.
``chart_palette_cvd_cli.py`` (W329) simulates colour-vision deficiency, which
is a different question.

WHAT IS MODELLED
----------------
* ``linear-gradient()`` / ``repeating-linear-gradient()`` colour stops with
  ``%`` or ``px`` positions (two positions = a hard stop), default positions
  filled per CSS Images 3, non-monotonic positions clamped to their predecessor.
* Interpolation in PREMULTIPLIED RGBA, as CSS Images 3 requires — so an
  opaque-to-transparent segment really does sweep through alpha.
* Source-over compositing of each sampled backdrop pixel over the declared
  ``base`` layer, then of a translucent foreground over that backdrop.
* WCAG 2.x relative luminance with the 0.05 flare offset, and the SC 1.4.3 /
  1.4.11 thresholds applied to the UNROUNDED ratio (4.499:1 does not pass).

WHAT IS NOT MODELLED (reported as A4 ``paint_unresolved``, never as a ratio)
----------------------------------------------------------------------------
``radial-gradient`` / ``conic-gradient`` (a 1-D line sweep does not describe a
2-D field), ``var()`` / ``url()`` / named colours / ``color-mix`` /
``oklch`` and friends, ``calc()`` stop positions.  The gradient ANGLE is
recorded but does not change the swept colour SET, only where on the box each
colour lands — the worst-case ratio is angle-invariant.  A translucent backdrop
with no declared ``base`` is an INPUT LAW (rc 2): this tool refuses to invent
the layer underneath.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any, Optional

TOOL = "gradient_backdrop_contrast_cli"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/gradient-backdrop-contrast/v1"

SOURCES = (
    "https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html",
    "https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html",
    "https://www.w3.org/TR/2024/REC-WCAG22-20241212/",
    "https://drafts.csswg.org/css-images-3/#color-stop-syntax",
)

# WCAG 2.2 SC 1.4.3 (text 4.5:1, large-scale 3:1) and SC 1.4.11 (non-text 3:1).
THRESHOLDS = {
    "text": 4.5,
    "large_text": 3.0,
    "nontext": 3.0,
}
# SC 1.4.6 (AAA) exists for text only; SC 1.4.11 has no AAA level.
AAA_THRESHOLDS = {
    "text": 7.0,
    "large_text": 4.5,
}
ROLES = tuple(THRESHOLDS)
# 1pt = 1.333px (SC 1.4.3 note) -> 18pt = 24px, 14pt bold ~= 18.66px.
LARGE_PX = 24.0
LARGE_BOLD_PX = 18.66
BOLD_WEIGHT = 700

DEFAULT_SAMPLES = 64
DEFAULT_SWING = 2.0
DEFAULT_NEAR = 0.3

ERROR_LAWS = ("E1",)
ADVISORY_LAWS = ("A1", "A2", "A3", "A4", "A5", "A6")

LAW_TEXT = {
    "E1": "below_aa — the WORST ratio along the backdrop misses the role's AA threshold",
    "A1": "aaa_miss — the worst ratio misses the AAA threshold (text roles only)",
    "A2": "worst_point_off_stop — the minimum is between declared stops, so a "
          "stops-only audit would have reported a different (better) ratio",
    "A3": "contrast_swing — best/worst ratio spread across the backdrop is large",
    "A4": "paint_unresolved — a paint this tool cannot sweep; no ratio is claimed",
    "A5": "threshold_margin_thin — passes, but the worst ratio sits inside the "
          "margin band above the threshold",
    "A6": "large_text_claim_unsupported — role large_text but the declared "
          "font metrics are below the 18pt / 14pt-bold large-scale definition",
}

PROTECTED_PREFIXES = (
    "/home/jonathon/ZWork",
    "/home/jonathon/Probate",
    "koopa:/mnt/backup",
)
# Strict RFC1918 only; loopback is legal documentation content in this corpus.
LAN_RE = re.compile(
    r"\b(?:10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})\b"
)

RGBA = tuple  # (r, g, b, a) with channels 0-1, alpha 0-1


class InputLaw(Exception):
    """rc 2 — the input is malformed or under-specified."""


class Boundary(Exception):
    """rc 3 — fail closed, name only."""


class Unresolved(Exception):
    """A paint this tool cannot sweep (A4)."""


# --------------------------------------------------------------------------- colour


def _chan(tok: str, scale: float) -> float:
    tok = tok.strip()
    if tok.endswith("%"):
        return float(tok[:-1]) / 100.0
    return float(tok) / scale


def parse_color(raw: Any) -> tuple:
    """Parse ``#rgb``/``#rgba``/``#rrggbb``/``#rrggbbaa``/``rgb()``/``rgba()``
    into sRGB 0-1 channels plus alpha.  Anything else raises ``Unresolved``."""
    if not isinstance(raw, str):
        raise Unresolved("not a string")
    s = raw.strip()
    if not s:
        raise Unresolved("empty paint")
    if s.startswith("#"):
        d = s[1:]
        if not re.fullmatch(r"[0-9a-fA-F]+", d):
            raise Unresolved(f"bad hex {s!r}")
        if len(d) in (3, 4):
            d = "".join(ch * 2 for ch in d)
        if len(d) == 6:
            d += "ff"
        if len(d) != 8:
            raise Unresolved(f"bad hex length {s!r}")
        r, g, b, a = (int(d[i:i + 2], 16) / 255.0 for i in (0, 2, 4, 6))
        return (r, g, b, a)
    m = re.fullmatch(r"rgba?\((.*)\)", s, re.I)
    if m:
        body = m.group(1)
        if "/" in body:
            body, alpha_tok = body.split("/", 1)
            alpha_tok = alpha_tok.strip()
        else:
            alpha_tok = None
        parts = [p for p in re.split(r"[,\s]+", body.strip()) if p]
        if len(parts) == 4 and alpha_tok is None:
            alpha_tok = parts.pop()
        if len(parts) != 3:
            raise Unresolved(f"bad rgb() arity {s!r}")
        try:
            r, g, b = (_chan(p, 255.0) for p in parts)
        except ValueError:
            raise Unresolved(f"bad rgb() channel {s!r}") from None
        if alpha_tok is None:
            a = 1.0
        else:
            try:
                a = _chan(alpha_tok, 1.0)
            except ValueError:
                raise Unresolved(f"bad alpha {s!r}") from None
        for v in (r, g, b, a):
            if v < 0.0 or v > 1.0:
                raise Unresolved(f"channel out of range {s!r}")
        return (r, g, b, a)
    raise Unresolved(f"unsupported paint {s!r}")


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def rel_lum(col: tuple) -> float:
    r, g, b = (_lin(col[0]), _lin(col[1]), _lin(col[2]))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: tuple, b: tuple) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return (hi + 0.05) / (lo + 0.05)


def composite(fg: tuple, bg: tuple) -> tuple:
    """Source-over: ``fg`` over ``bg``."""
    fa, ba = fg[3], bg[3]
    out_a = fa + ba * (1.0 - fa)
    if out_a <= 0.0:
        return (0.0, 0.0, 0.0, 0.0)
    chans = tuple(
        (fg[i] * fa + bg[i] * ba * (1.0 - fa)) / out_a for i in range(3)
    )
    return (chans[0], chans[1], chans[2], out_a)


def lerp_premultiplied(c1: tuple, c2: tuple, t: float) -> tuple:
    """CSS Images 3: interpolate in premultiplied RGBA space."""
    a = c1[3] + (c2[3] - c1[3]) * t
    if a <= 0.0:
        return (0.0, 0.0, 0.0, 0.0)
    out = []
    for i in range(3):
        p1 = c1[i] * c1[3]
        p2 = c2[i] * c2[3]
        out.append((p1 + (p2 - p1) * t) / a)
    return (out[0], out[1], out[2], a)


# --------------------------------------------------------------------------- gradient

DIRECTION_RE = re.compile(
    r"^(?:to\s+(?:top|bottom|left|right)(?:\s+(?:top|bottom|left|right))?"
    r"|[-+]?\d*\.?\d+(?:deg|grad|rad|turn))$",
    re.I,
)
POS_RE = re.compile(r"^(?:([-+]?\d*\.?\d+)(%|px)|0)$", re.I)
GRADIENT_RE = re.compile(
    r"^(repeating-)?(linear|radial|conic)-gradient\((.*)\)$", re.I | re.S
)


def split_top_level(text: str) -> list:
    """Split on commas that are not inside parentheses."""
    out, depth, buf = [], 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise Unresolved("unbalanced parentheses")
        if ch == "," and depth == 0:
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if depth != 0:
        raise Unresolved("unbalanced parentheses")
    out.append("".join(buf).strip())
    return out


def split_stop(tok: str) -> tuple:
    """Return ``(colour_text, [position_text, ...])`` for one stop token."""
    s = tok.strip()
    if not s:
        raise Unresolved("empty stop")
    if s.startswith("#"):
        head = re.match(r"#[0-9a-fA-F]+", s)
        if not head:
            raise Unresolved(f"bad hex stop {s!r}")
        return s[: head.end()], s[head.end():].split()
    m = re.match(r"[A-Za-z_-][\w-]*\(", s)
    if m:
        depth = 0
        for i, ch in enumerate(s):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return s[: i + 1], s[i + 1:].split()
        raise Unresolved("unbalanced parentheses")
    parts = s.split()
    return parts[0], parts[1:]


def parse_gradient(raw: str, line_px: Optional[float]) -> dict:
    """Parse a ``linear-gradient()`` into ordered ``(position, rgba)`` stops.

    Positions are normalised to 0-1 along the gradient line.  Raises
    ``Unresolved`` for anything this tool cannot sweep.
    """
    m = GRADIENT_RE.match(raw.strip())
    if not m:
        raise Unresolved(f"not a gradient {raw.strip()[:48]!r}")
    kind = m.group(2).lower()
    if kind != "linear":
        raise Unresolved(f"{kind}-gradient is not a 1-D line sweep")
    args = split_top_level(m.group(3))
    args = [a for a in args if a]
    if not args:
        raise Unresolved("no gradient arguments")
    direction = None
    first = args[0]
    try:
        parse_color(first)
    except Unresolved:
        if DIRECTION_RE.match(first.strip()):
            direction = first.strip()
            args = args[1:]
        # else: an unresolvable first token is a stop; the loop below reports it
    raw_stops = []
    for tok in args:
        colour_text, pos_texts = split_stop(tok)
        try:
            col = parse_color(colour_text)
        except Unresolved as exc:
            raise Unresolved(f"stop paint {colour_text[:40]!r}: {exc}") from None
        positions = []
        for pt in pos_texts:
            pm = POS_RE.match(pt)
            if not pm:
                raise Unresolved(f"unparsed stop position {pt[:24]!r}")
            unit = pm.group(2)
            if unit is None:
                positions.append(0.0)
            elif unit.lower() == "px":
                if line_px is None:
                    raise Unresolved("px stop needs --line-px")
                positions.append(float(pm.group(1)) / line_px)
            else:
                positions.append(float(pm.group(1)) / 100.0)
        if not positions:
            positions = [None]
        if len(positions) > 2:
            raise Unresolved("more than two positions on one stop")
        for p in positions:
            raw_stops.append([p, col])
    if not raw_stops:
        raise Unresolved("no colour stops")
    if all(p is None for p, _ in raw_stops) and len(raw_stops) == 1:
        raise Unresolved("single stop is not a gradient")
    _fill_positions(raw_stops)
    for i, (p, _) in enumerate(raw_stops):
        if p < 0.0 or p > 1.0:
            raw_stops[i][0] = min(1.0, max(0.0, p))
    run = 0.0
    for i, (p, _) in enumerate(raw_stops):
        run = max(run, p)
        raw_stops[i][0] = run
    stops = [(p, c) for p, c in raw_stops]
    if len(stops) < 2:
        raise Unresolved("fewer than two stops after normalisation")
    return {
        "repeating": bool(m.group(1)),
        "direction": direction,
        "stops": stops,
    }


def _fill_positions(raw_stops: list) -> None:
    """CSS Images 3 default positions: 0, 1, and evenly between known anchors."""
    n = len(raw_stops)
    known = [i for i, (p, _) in enumerate(raw_stops) if p is not None]
    if not known:
        for i in range(n):
            raw_stops[i][0] = 0.0 if n == 1 else i / (n - 1)
        return
    for i, (p, _) in enumerate(raw_stops):
        if p is None and i < known[0]:
            raw_stops[i][0] = 0.0
    for i, (p, _) in enumerate(raw_stops):
        if p is None and i > known[-1]:
            raw_stops[i][0] = 1.0
    idx = 0
    while idx < n:
        if raw_stops[idx][0] is not None:
            idx += 1
            continue
        start = idx - 1
        end = idx
        while end < n and raw_stops[end][0] is None:
            end += 1
        a = raw_stops[start][0]
        b = raw_stops[end][0]
        span = end - start
        for k in range(1, span):
            raw_stops[start + k][0] = a + (b - a) * (k / span)
        idx = end


def sample_backdrop(stops: list, samples: int) -> list:
    """Return ``[(position, rgba, at_declared_stop)]`` across the gradient line."""
    out = []
    grid = sorted({i / (samples - 1) for i in range(samples)} | {p for p, _ in stops})
    for p in grid:
        idx = 0
        for i, (sp, _) in enumerate(stops):
            if sp <= p:
                idx = i
        if idx >= len(stops) - 1:
            col = stops[-1][1]
            at_stop = p == stops[-1][0]
        else:
            p0, c0 = stops[idx]
            p1, c1 = stops[idx + 1]
            if p1 <= p0:
                col = c1
                at_stop = True
            else:
                t = (p - p0) / (p1 - p0)
                col = lerp_premultiplied(c0, c1, t)
                at_stop = any(abs(p - sp) < 1e-12 for sp, _ in stops)
        out.append((p, col, at_stop))
    return out


# --------------------------------------------------------------------------- input


def guard(text: str, label: str) -> None:
    for prefix in PROTECTED_PREFIXES:
        if prefix in text:
            raise Boundary(f"protected tree named in {label}: {prefix}")
    if LAN_RE.search(text):
        raise Boundary(f"RFC1918 literal in {label}")


def load_themes(paths: list) -> list:
    themes = []
    for path in paths:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            raise InputLaw(f"unreadable theme file {path}: {exc.strerror}") from None
        guard(text, path)
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise InputLaw(f"{path}: bad JSON at line {exc.lineno}") from None
        if isinstance(data, list):
            data = {"theme": path, "pairs": data}
        if not isinstance(data, dict):
            raise InputLaw(f"{path}: top level must be an object or a list")
        pairs = data.get("pairs")
        if not isinstance(pairs, list) or not pairs:
            raise InputLaw(f"{path}: 'pairs' must be a non-empty list")
        themes.append(
            {
                "source": path,
                "theme": str(data.get("theme", path)),
                "base": data.get("base"),
                "pairs": pairs,
            }
        )
    return themes


def is_large_text(font_px: Optional[float], weight: Optional[float]) -> bool:
    if font_px is None:
        return False
    if font_px >= LARGE_PX:
        return True
    return font_px >= LARGE_BOLD_PX and (weight or 400) >= BOLD_WEIGHT


# --------------------------------------------------------------------------- audit


def audit_pair(theme: dict, pair: Any, args: argparse.Namespace) -> dict:
    if not isinstance(pair, dict):
        raise InputLaw(f"{theme['source']}: a pair is not an object")
    pid = pair.get("id")
    if not isinstance(pid, str) or not pid.strip():
        raise InputLaw(f"{theme['source']}: pair is missing a non-empty 'id'")
    role = pair.get("role", "text")
    if role not in ROLES:
        raise InputLaw(f"{theme['source']}: {pid}: unknown role {role!r}")
    fg_raw = pair.get("fg")
    if fg_raw is None:
        raise InputLaw(f"{theme['source']}: {pid}: missing 'fg'")
    bg_raw = pair.get("bg", pair.get("backdrop"))
    if bg_raw is None:
        raise InputLaw(f"{theme['source']}: {pid}: missing 'bg'/'backdrop'")
    font_px = pair.get("font_px")
    if font_px is not None:
        if not isinstance(font_px, (int, float)) or isinstance(font_px, bool) or font_px <= 0:
            raise InputLaw(f"{theme['source']}: {pid}: font_px must be a positive number")
        font_px = float(font_px)
    weight = pair.get("font_weight")
    if weight is not None:
        if not isinstance(weight, (int, float)) or isinstance(weight, bool) or weight <= 0:
            raise InputLaw(f"{theme['source']}: {pid}: font_weight must be a positive number")
        weight = float(weight)
    base_raw = pair.get("base")
    if base_raw is None:
        base_raw = theme.get("base")
    if base_raw is None:
        base_raw = args.base

    findings = []
    eff_role = role
    derived = False
    if role == "text" and is_large_text(font_px, weight):
        eff_role = "large_text"
        derived = True
    threshold = THRESHOLDS[eff_role]

    try:
        fg = parse_color(fg_raw)
    except Unresolved as exc:
        findings.append(_finding(pid, "A4", "fg", {"reason": str(exc), "paint": _clip(fg_raw)}))
        fg = None

    kind = "flat"
    gradient = None
    samples = []
    bg_col = None
    if isinstance(bg_raw, str) and GRADIENT_RE.match(bg_raw.strip()):
        kind = "gradient"
        try:
            gradient = parse_gradient(bg_raw, args.line_px)
        except Unresolved as exc:
            findings.append(_finding(pid, "A4", "bg", {"reason": str(exc), "paint": _clip(bg_raw)}))
            gradient = None
        if gradient is not None:
            base = None
            if base_raw is not None:
                try:
                    base = parse_color(base_raw)
                except Unresolved as exc:
                    raise InputLaw(
                        f"{theme['source']}: {pid}: unparseable base: {exc}"
                    ) from None
            needs_base = any(c[3] < 1.0 for _, c in gradient["stops"])
            if needs_base and base is None:
                raise InputLaw(
                    f"{theme['source']}: {pid}: translucent backdrop needs a 'base' layer "
                    "(pair 'base', theme 'base' or --base)"
                )
            for pos, col, at_stop in sample_backdrop(gradient["stops"], args.samples):
                eff = composite(col, base) if base is not None else col
                samples.append((pos, eff, at_stop))
    else:
        try:
            bg_col = parse_color(bg_raw)
        except Unresolved as exc:
            findings.append(_finding(pid, "A4", "bg", {"reason": str(exc), "paint": _clip(bg_raw)}))
            bg_col = None
        if bg_col is not None:
            if bg_col[3] < 1.0 and base_raw is None:
                raise InputLaw(
                    f"{theme['source']}: {pid}: translucent backdrop needs a 'base' layer"
                )
            base = None
            if base_raw is not None:
                try:
                    base = parse_color(base_raw)
                except Unresolved as exc:
                    raise InputLaw(
                        f"{theme['source']}: {pid}: unparseable base: {exc}"
                    ) from None
            eff = composite(bg_col, base) if base is not None else bg_col
            samples.append((0.0, eff, True))

    worst = None
    best = None
    if fg is not None and samples:
        rows = []
        for pos, col, at_stop in samples:
            eff_fg = composite(fg, col) if fg[3] < 1.0 else fg
            ratio = contrast(eff_fg, col)
            rows.append((ratio, pos, at_stop))
        rows.sort(key=lambda r: (r[0], r[1]))
        worst = rows[0]
        best = rows[-1]
        w_ratio, w_pos, w_at_stop = worst
        stop_rows = [r for r in rows if r[2]]
        stops_only_worst = stop_rows[0][0] if stop_rows else None
        if w_ratio < threshold:
            findings.append(
                _finding(
                    pid,
                    "E1",
                    "pair",
                    {
                        "worst_ratio": round(w_ratio, 4),
                        "threshold": threshold,
                        "role": eff_role,
                        "at": round(w_pos, 6),
                        "at_declared_stop": w_at_stop,
                        "shortfall": round(threshold - w_ratio, 4),
                        "backdrop": kind,
                    },
                )
            )
        elif w_ratio < threshold + args.near:
            findings.append(
                _finding(
                    pid,
                    "A5",
                    "pair",
                    {
                        "worst_ratio": round(w_ratio, 4),
                        "threshold": threshold,
                        "margin": round(w_ratio - threshold, 4),
                        "backdrop": kind,
                    },
                )
            )
        aaa = AAA_THRESHOLDS.get(eff_role)
        if aaa is not None and w_ratio < aaa:
            findings.append(
                _finding(
                    pid,
                    "A1",
                    "pair",
                    {"worst_ratio": round(w_ratio, 4), "aaa": aaa, "role": eff_role},
                )
            )
        if (
            kind == "gradient"
            and not w_at_stop
            and stops_only_worst is not None
            and stops_only_worst >= threshold > w_ratio
        ):
            findings.append(
                _finding(
                    pid,
                    "A2",
                    "pair",
                    {
                        "worst_ratio": round(w_ratio, 4),
                        "at": round(w_pos, 6),
                        "stops_only_worst": round(stops_only_worst, 4),
                        "threshold": threshold,
                        "false_pass": True,
                        "stop_positions": [round(p, 6) for p, _ in gradient["stops"]],
                    },
                )
            )
        spread = best[0] / worst[0] if worst[0] > 0 else float("inf")
        if kind == "gradient" and spread >= args.swing:
            findings.append(
                _finding(
                    pid,
                    "A3",
                    "pair",
                    {
                        "best_ratio": round(best[0], 4),
                        "worst_ratio": round(w_ratio, 4),
                        "swing": round(spread, 4),
                        "knob": args.swing,
                    },
                )
            )
    if role == "large_text" and font_px is not None and not is_large_text(font_px, weight):
        findings.append(
            _finding(
                pid,
                "A6",
                "pair",
                {"font_px": font_px, "font_weight": weight,
                 "needs_px": LARGE_PX, "needs_bold_px": LARGE_BOLD_PX},
            )
        )

    record = {
        "id": pid,
        "theme": theme["theme"],
        "role": role,
        "effective_role": eff_role,
        "large_text_derived": derived,
        "threshold": threshold,
        "backdrop": kind,
        "direction": gradient["direction"] if gradient else None,
        "stop_count": len(gradient["stops"]) if gradient else (1 if bg_col is not None else 0),
        "sample_count": len(samples),
        "worst_ratio": round(worst[0], 4) if worst else None,
        "worst_at": round(worst[1], 6) if worst else None,
        "worst_at_declared_stop": worst[2] if worst else None,
        "best_ratio": round(best[0], 4) if best else None,
        "passes_aa": (worst[0] >= threshold) if worst else None,
        "findings": len(findings),
    }
    return {"record": record, "findings": findings}


def _clip(value: Any) -> str:
    text = value if isinstance(value, str) else repr(value)
    return text[:60]


def _finding(pid: str, law: str, surface: str, detail: dict) -> dict:
    return {
        "id": pid,
        "law": law,
        "kind": "error" if law in ERROR_LAWS else "advisory",
        "surface": surface,
        "detail": detail,
    }


def build_payload(themes: list, args: argparse.Namespace) -> dict:
    records = []
    findings = []
    seen = set()
    for theme in themes:
        for pair in theme["pairs"]:
            pid = pair.get("id") if isinstance(pair, dict) else None
            key = (theme["source"], pid)
            if pid is not None and key in seen:
                raise InputLaw(f"{theme['source']}: duplicate pair id {pid!r}")
            if pid is not None:
                seen.add(key)
            res = audit_pair(theme, pair, args)
            records.append(res["record"])
            findings.extend(res["findings"])
    findings.sort(key=lambda f: (f["id"], f["law"], f["surface"]))
    records.sort(key=lambda r: (r["theme"], r["id"]))
    by_law = {law: 0 for law in ERROR_LAWS + ADVISORY_LAWS}
    for f in findings:
        by_law[f["law"]] += 1
    errors = sum(1 for f in findings if f["kind"] == "error")
    advisories = len(findings) - errors
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "version": VERSION,
        "knobs": {
            "samples": args.samples,
            "swing": args.swing,
            "near": args.near,
            "line_px": args.line_px,
            "base": args.base,
        },
        "thresholds": THRESHOLDS,
        "sources": list(SOURCES),
        "records": records,
        "findings": findings,
        "totals": {
            "records": len(records),
            "errors": errors,
            "advisories": advisories,
            "by_law": by_law,
        },
    }


def render_markdown(payload: dict, top: int) -> str:
    t = payload["totals"]
    lines = [
        "# Gradient-backdrop contrast audit",
        "",
        f"Schema `{payload['schema']}` · tool {payload['version']} · deterministic (no clock).",
        "",
        f"**{t['records']} pairs · {t['errors']} errors · {t['advisories']} advisories** · "
        f"by_law `{json.dumps(t['by_law'], sort_keys=True)}`",
        "",
        "## Pairs",
        "",
        "| id | role | backdrop | stops | worst | at | best | AA |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in payload["records"]:
        worst = "—" if r["worst_ratio"] is None else f"{r['worst_ratio']:.4f}"
        best = "—" if r["best_ratio"] is None else f"{r['best_ratio']:.4f}"
        at = "—" if r["worst_at"] is None else f"{r['worst_at']:.4f}"
        verdict = "—" if r["passes_aa"] is None else ("pass" if r["passes_aa"] else "FAIL")
        lines.append(
            f"| `{r['id']}` | {r['effective_role']} | {r['backdrop']} | {r['stop_count']} "
            f"| {worst} | {at} | {best} | {verdict} |"
        )
    shown = payload["findings"] if top <= 0 else payload["findings"][:top]
    lines += ["", "## Findings", ""]
    if not shown:
        lines.append("None.")
    for f in shown:
        lines.append(
            f"- **{f['law']}** `{f['id']}` ({f['surface']}) — {LAW_TEXT[f['law']]} · "
            f"`{json.dumps(f['detail'], sort_keys=True)}`"
        )
    if top > 0 and len(payload["findings"]) > top:
        lines.append("")
        lines.append(
            f"_Showing {top} of {len(payload['findings'])} findings; totals above are complete._"
        )
    lines += ["", "## Sources", ""]
    lines += [f"- {s}" for s in payload["sources"]]
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog=TOOL,
        description="Sweep a gradient backdrop and report the worst WCAG AA contrast along it.",
    )
    p.add_argument("--theme", action="append", required=True, metavar="FILE",
                   help="theme JSON declaring fg/bg pairs (repeatable)")
    p.add_argument("--base", metavar="COLOR",
                   help="layer under a translucent backdrop when the theme declares none")
    p.add_argument("--line-px", type=float, default=None,
                   help="gradient line length, required for px stop positions")
    p.add_argument("--samples", type=int, default=DEFAULT_SAMPLES,
                   help=f"interior samples per gradient line (default {DEFAULT_SAMPLES})")
    p.add_argument("--swing", type=float, default=DEFAULT_SWING,
                   help=f"best/worst spread that raises A3 (default {DEFAULT_SWING})")
    p.add_argument("--near", type=float, default=DEFAULT_NEAR,
                   help=f"margin band above the threshold that raises A5 (default {DEFAULT_NEAR})")
    p.add_argument("--top", type=int, default=0,
                   help="show only the first N findings (0 = all)")
    p.add_argument("--strict", action="store_true", help="advisories move the exit code too")
    p.add_argument("--json", action="store_true", help="print the JSON payload instead of Markdown")
    p.add_argument("--json-out", metavar="FILE", help="also write the JSON payload to FILE")
    p.add_argument("--out", metavar="FILE", help="also write the Markdown report to FILE")
    return p


def validate_knobs(args: argparse.Namespace) -> None:
    if args.samples < 2:
        raise InputLaw("--samples must be >= 2")
    if args.top < 0:
        raise InputLaw("--top must be >= 0")
    if args.swing <= 1.0:
        raise InputLaw("--swing must be > 1.0")
    if args.near < 0.0:
        raise InputLaw("--near must be >= 0")
    if args.line_px is not None and args.line_px <= 0:
        raise InputLaw("--line-px must be > 0")
    if args.base is not None:
        try:
            parse_color(args.base)
        except Unresolved as exc:
            raise InputLaw(f"--base: {exc}") from None


def main(argv: Optional[list] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        validate_knobs(args)
        themes = load_themes(args.theme)
        payload = build_payload(themes, args)
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    except Boundary as exc:
        print(f"boundary: {exc}", file=sys.stderr)
        return 3
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    md = render_markdown(payload, args.top)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            fh.write(text)
    sys.stdout.write(text if args.json else md)
    t = payload["totals"]
    if t["errors"] or (args.strict and t["advisories"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
