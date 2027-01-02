"""mm2_svg_chart_ticks.py — pixel-exact linear axis ticks + label offsets (W563).

Pure stdlib (``fractions`` + ``decimal`` + ``math``), offline, no clock,
byte-deterministic. Given a data domain and the **pixel track** an SVG axis
occupies, it returns the tick values, the pixel position of every tick mark,
and the *box* every tick label occupies — a layout that provably does not
collide, or an explicit error.

Why this is not a re-run of the neighbours (all read before writing):

* ``chart_axis_ticks.py`` (W?) decides tick **values** from a domain alone:
  nice step, padded bounds, decimal labels. It never sees a pixel track, so
  it cannot know whether its own labels fit.
* ``tools/chart_tick_nice_cli.py`` decides values from a score column and can
  render one standalone ruler (``render_svg``) with a hard-coded 720px width
  and 48px padding. It emits ``<text>`` at ``%.2f`` with no width model and
  no collision check.
* ``tools/check_chart_axis_labels.py`` (T1/M1/U1) **audits** geometry after
  the fact: it estimates a label box as ``0.6 * font-size * len(text)`` and
  reports overlapping neighbours. It never proposes a layout.
* ``ft7_chart_tick_nice.py`` is a third value ladder.

So the values question is owned three times over and the *pixel* question is
owned by nobody: nobody decides where a label goes, and nothing stops a
renderer from emitting the overlapping axis the auditor then flags. This
module owns the decision, and it adopts the auditor's own box model so a plan
it emits cannot be flagged T1 by that auditor (pinned by tests that import
it and re-audit the emitted layout).

Scope boundary: values are **not** padded outward to nice bounds. The domain
you pass is mapped onto the track you pass, linearly and exactly, so
``position`` is the honest pixel of the value; padding is
``chart_axis_ticks``' contract, not this one. A zero-width domain has no
linear map and is rejected rather than silently expanded.

Laws
----
Errors (move the CLI exit code):

  CT01_label_collision     no layout on the 1/2/5 ladder satisfies the
                           auditor's box model within ``max_rungs`` coarsening
                           steps — every candidate either overlaps or labels
                           fewer than two ticks, so the axis cannot be
                           labelled as requested.
  CT02_position_not_linear a tick's reported pixel position deviates from the
                           exact linear map of its value (self-audit; guards
                           rounding bugs, not user input).

Advisories (never move the exit code):

  A1_label_overhang        a label box crosses the track end (normal when a
                           chart has side margins; reported so a caller can
                           decide).
  A3_odd_stroke_unsnapped  ``snap`` was not requested while ``stroke_width``
                           is odd, so tick marks land on a device-pixel
                           boundary and render blurred over two pixels.
  A4_strategy_escalated    the default layout (every tick, 0 deg, requested
                           step) did not fit and the plan had to escalate.
  A5_axis_census           one row per plan: orientation, ticks, labelled,
                           step, angle, anchor, font size, strategy.

Escalation order (deterministic, first fit wins):

  1. every tick labelled, ``angle = 0``;
  2. ``angle = rotate_deg`` (horizontal only — rotating a vertical axis
     label widens its extent along the axis, so it is never tried);
  3. label thinning by 2, 3, 4 (tick marks are kept; the first and last tick
     are always labelled);
  4. one rung coarser on the 1/2/5 ladder, repeating 1-3, up to ``max_rungs``.

Label box model (identical to ``tools/check_chart_axis_labels.py``)::

    w    = 0.6 * font_size * max(1, len(text.strip()))
    a    = radians(abs(angle))
    horizontal: span = w*cos(a) + font_size*sin(a)
                 middle -> [pos - span/2, pos + span/2]
                 end    -> [pos - span,   pos]
                 start  -> [pos,          pos + span]
    vertical:   span = w*sin(a) + font_size*cos(a)
                 middle -> [pos - span/2, pos + span/2]
                 else   -> [pos - span,   pos]

Step ladder: the d3-array family (1/2/5 x 10^k) selected by an **exact**
rational comparison of ``error^2`` against 50 / 10 / 2 (d3's
``e10 = sqrt(50)``, ``e5 = sqrt(10)``, ``e2 = sqrt(2)``,
https://d3js.org/d3-array/ticks). The float ``floor(log10(x))`` path picks
the wrong decade on inputs such as ``0.3 / 3`` (it reports ``-1`` where the
exact answer is ``-2``), but the factor then compensates, so both paths
agree on the emitted step; what the exact path actually buys is a step with
no 1-ulp noise (``5e-15``, not ``5.000000000000001e-15``) and tick values
that are exact multiples of it, so consecutive labels differ by exactly one
step in decimal text. Both claims are pinned in the tests.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction
from typing import List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/mm2-svg-chart-ticks/v1"
TOOL_NAME = "mm2_svg_chart_ticks.py"

#: Audited empirically by ``tools/check_chart_axis_labels.py``; kept equal so a
#: plan this module emits cannot be flagged T1 by that auditor.
ADVANCE_PER_EM = 0.6

ERROR_LAWS = ("CT01_label_collision", "CT02_position_not_linear")
ADVISORY_LAWS = ("A1_label_overhang", "A3_odd_stroke_unsnapped",
                 "A4_strategy_escalated", "A5_axis_census")

_MAX_RUNGS = 8
_MAX_THIN = 4
#: half an ulp of the 3-decimal position rounding, plus slack for the double
#: round-trip; CT02 tolerance.
_POSITION_TOL = 5.1e-4
_DEFAULT_TOLERANCE = 1.0
_DEFAULT_FONT_SIZE = 10.0
_DEFAULT_ROTATE_DEG = 45.0

__all__ = [
    "TickError", "Tick", "AxisPlan", "ERROR_LAWS", "ADVISORY_LAWS", "SCHEMA",
    "TOOL_NAME", "ADVANCE_PER_EM", "nice_step", "tick_values", "format_label",
    "label_box", "crisp_offset", "crisp_mark", "plan_axis", "plan_to_dict", "main",
]


class TickError(ValueError):
    """Raised for input no linear axis plan can be built from."""


# --------------------------------------------------------------------- steps
def _floor_log10(value: Fraction) -> int:
    """Exact ``floor(log10(value))`` for a positive rational."""
    k = 0
    ten = Fraction(10)
    while ten ** (k + 1) <= value:
        k += 1
    while ten ** k > value:
        k -= 1
    return k


def nice_step(span: float, target_count: int) -> Fraction:
    """Smallest ``m * 10^k`` (m in 1/2/5) step with error^2 >= d3 thresholds.

    ``span / target_count`` is compared as an exact rational against
    ``sqrt(2)``, ``sqrt(10)``, ``sqrt(50)`` (squared: 2, 10, 50), so a ratio
    sitting exactly on a threshold always rounds *up* and a ratio of
    ``0.30000000000000004`` takes the same branch as ``0.3``.
    """
    if isinstance(target_count, bool) or not isinstance(target_count, int):
        raise TickError("target_count must be an int")
    if target_count < 1:
        raise TickError("target_count must be >= 1")
    if isinstance(span, bool) or not isinstance(span, (int, float)):
        raise TickError("span must be int or float")
    if not math.isfinite(span) or span <= 0:
        raise TickError("span must be finite and > 0, got %r" % (span,))
    raw = Fraction(span) / target_count
    base = Fraction(10) ** _floor_log10(raw)
    err2 = (raw / base) ** 2
    if err2 >= 50:
        factor = 10
    elif err2 >= 10:
        factor = 5
    elif err2 >= 2:
        factor = 2
    else:
        factor = 1
    return base * factor


def _coarsen(step: Fraction) -> Fraction:
    """Next rung up the 1/2/5 ladder (1 -> 2 -> 5 -> 10 -> 20 ...)."""
    k = _floor_log10(step)
    base = Fraction(10) ** k
    m = step / base
    if m == 1:
        return base * 2
    if m == 2:
        return base * 5
    return base * 10


def tick_values(lo: float, hi: float, step: Fraction) -> List[Fraction]:
    """Exact multiples of ``step`` inside ``[lo, hi]``, ascending."""
    lo_f, hi_f = Fraction(lo), Fraction(hi)
    k_start = math.ceil(lo_f / step)
    k_end = math.floor(hi_f / step)
    return [step * k for k in range(k_start, k_end + 1)]


# -------------------------------------------------------------------- labels
def _decimals_for(step: Fraction) -> int:
    """Decimal places needed to print every multiple of ``step`` exactly."""
    k = _floor_log10(step)
    if k >= 0:
        return 0
    return -k


def format_label(value: Fraction, decimals: int, unit: str = "",
                 thousands: bool = False) -> str:
    """Fixed-decimal label for an exact rational; never prints ``-0``."""
    q = Decimal(10) ** -decimals if decimals else Decimal(1)
    d = (Decimal(value.numerator) / Decimal(value.denominator)).quantize(
        q, rounding=ROUND_HALF_EVEN)
    if d == 0:
        d = Decimal(0).quantize(q)          # kill the sign of "-0.00"
    text = format(d, "f")
    if thousands and decimals == 0:
        sign = "-" if text.startswith("-") else ""
        digits = text.lstrip("-")
        if len(digits) > 3:
            groups = []
            while len(digits) > 3:
                groups.insert(0, digits[-3:])
                digits = digits[:-3]
            groups.insert(0, digits)
            text = sign + ",".join(groups)
    return text + unit


def label_box(text: str, font_size: float, angle: float, anchor: str,
              position: float, orientation: str) -> Tuple[float, float]:
    """``(lo, hi)`` of the estimated label box along the axis.

    Byte-for-byte the model ``tools/check_chart_axis_labels.py`` audits with,
    including its vertical convention that a non-``middle`` anchor hangs the
    box *before* the position (SVG text sits on its baseline).
    """
    if orientation not in ("horizontal", "vertical"):
        raise TickError("orientation must be 'horizontal' or 'vertical'")
    width = ADVANCE_PER_EM * font_size * max(1, len(text.strip()))
    a = math.radians(abs(angle))
    if orientation == "horizontal":
        span = width * math.cos(a) + font_size * math.sin(a)
        if anchor == "middle":
            return position - span / 2, position + span / 2
        if anchor == "end":
            return position - span, position
        return position, position + span
    span = width * math.sin(a) + font_size * math.cos(a)
    if anchor == "middle":
        return position - span / 2, position + span / 2
    return position - span, position


def crisp_offset(stroke_width: float) -> float:
    """Fractional part a rule centre must have to land on the device grid.

    A stroke of width ``w`` centred at ``c`` covers ``[c - w/2, c + w/2]``. It
    is crisp only when both edges fall on device-pixel boundaries, i.e. when
    ``c - w/2`` is an integer: ``0.0`` for an even ``w``, ``0.5`` for an odd
    one.
    """
    _check_stroke(stroke_width)
    return 0.0 if int(stroke_width) % 2 == 0 else 0.5


def crisp_mark(position: float, stroke_width: float) -> float:
    """Nearest coordinate whose ``stroke_width`` rule renders crisp.

    Returns ``position`` unchanged when it already satisfies the grid law, so
    an axis laid out on whole pixels with an even stroke is never moved. The
    move is at most half a pixel and applies to the tick MARK only — the label
    anchor keeps the exact linear position.
    """
    _check_stroke(stroke_width)
    _check_number("position", position)
    half = stroke_width / 2.0
    target = round(position - half) + half
    return round(target, 3)


def _check_stroke(stroke_width) -> None:
    if isinstance(stroke_width, bool) or not isinstance(
            stroke_width, (int, float)):
        raise TickError("stroke_width must be int or float")
    if not math.isfinite(stroke_width) or stroke_width <= 0:
        raise TickError("stroke_width must be finite and > 0")


# ---------------------------------------------------------------------- plan
@dataclass(frozen=True)
class Tick:
    """One axis tick: exact value, text, and where it lands in pixels."""

    index: int
    value: float
    label: str
    position: float          # label anchor, 3-decimal rounded linear map
    mark: float              # tick-mark coordinate (crisp-snapped if asked)
    box_lo: float
    box_hi: float
    labelled: bool


@dataclass(frozen=True)
class AxisPlan:
    orientation: str
    domain_lo: float
    domain_hi: float
    track_start: float
    track_end: float
    step: float
    decimals: int
    angle: float
    anchor: str
    font_size: float
    stroke_width: float
    thin: int
    rung: int
    strategy: str
    ticks: Tuple[Tick, ...]
    findings: Tuple[dict, ...]
    advisories: Tuple[dict, ...]

    @property
    def ok(self) -> bool:
        return not self.findings

    @property
    def labelled_count(self) -> int:
        return sum(1 for t in self.ticks if t.labelled)


def _check_number(name: str, value) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TickError("%s must be int or float" % name)
    if not math.isfinite(value):
        raise TickError("%s must be finite" % name)


def _build(lo, hi, step, track, orientation, font_size, anchor, unit,
           thousands, angle, thin, stroke_width, snap):
    lo_f, hi_f = Fraction(lo), Fraction(hi)
    t0_f, t1_f = Fraction(track[0]), Fraction(track[1])
    span_f = hi_f - lo_f
    track_span_f = t1_f - t0_f
    decimals = _decimals_for(step)
    values = tick_values(lo, hi, step)
    ticks: List[Tick] = []
    for i, v in enumerate(values):
        exact = t0_f + (v - lo_f) * track_span_f / span_f
        position = round(float(exact), 3)
        label = format_label(v, decimals, unit, thousands)
        box_lo, box_hi = label_box(label, font_size, angle, anchor, position,
                                   orientation)
        labelled = (thin == 1) or (i % thin == 0) or (i == len(values) - 1)
        mark = crisp_mark(position, stroke_width) if snap else position
        ticks.append(Tick(index=i, value=float(v), label=label,
                          position=position, mark=mark,
                          box_lo=box_lo, box_hi=box_hi, labelled=labelled))
    return ticks, decimals


def _collisions(ticks: Sequence[Tick], tolerance: float,
                axis_kind: str = "axis") -> List[dict]:
    labelled = sorted((t for t in ticks if t.labelled),
                      key=lambda t: t.position)
    out = []
    for a, b in zip(labelled, labelled[1:]):
        overlap = min(a.box_hi, b.box_hi) - max(a.box_lo, b.box_lo)
        if overlap > tolerance:
            out.append({"law": "CT01_label_collision", "line": b.index,
                        "detail": "%s axis: %r and %r overlap by ~%.1fpx "
                                  "(> %gpx)" % (axis_kind, a.label, b.label,
                                                overlap, tolerance)})
    return out


def _self_audit(ticks: Sequence[Tick], lo, hi, track) -> List[dict]:
    out = []
    span = hi - lo
    track_span = track[1] - track[0]
    for t in ticks:
        expected = track[0] + (t.value - lo) * track_span / span
        if abs(t.position - expected) > _POSITION_TOL:
            out.append({"law": "CT02_position_not_linear", "line": t.index,
                        "detail": "tick %r at %.6f, linear map says %.6f"
                                  % (t.label, t.position, expected)})
    return out


def _fits(ticks: Sequence[Tick], tolerance: float) -> bool:
    """No two labelled boxes overlap by more than ``tolerance``.

    A one-tick or zero-tick candidate can satisfy this, so ``plan_axis``
    reports CT01 for it instead of pretending the axis is usable; measured
    over 3000 random domains/tracks, requiring two labels here instead would
    not change a single plan's ``ok``.
    """
    return not _collisions(ticks, tolerance)


def plan_axis(lo: float, hi: float, track: Sequence[float],
              orientation: str = "horizontal", target_count: int = 5,
              font_size: float = _DEFAULT_FONT_SIZE,
              anchor: Optional[str] = None, unit: str = "",
              thousands: bool = False,
              rotate_deg: float = _DEFAULT_ROTATE_DEG,
              tolerance: float = _DEFAULT_TOLERANCE,
              stroke_width: float = 1.0, snap: bool = False,
              max_rungs: int = _MAX_RUNGS,
              max_ticks: Optional[int] = None) -> AxisPlan:
    """Plan a linear axis: tick values, pixel positions, label boxes.

    ``track`` is ``(start, end)`` in SVG user units along the axis; it may run
    in either direction. ``lo``/``hi`` are mapped onto it linearly and
    exactly, so a caller that wants padded nice bounds should pass the padded
    bounds it intends to draw.
    """
    _check_number("lo", lo)
    _check_number("hi", hi)
    if lo >= hi:
        raise TickError("domain must be lo < hi (got %r >= %r); a zero-width "
                        "domain has no linear pixel map" % (lo, hi))
    if not isinstance(track, (list, tuple)) or len(track) != 2:
        raise TickError("track must be a (start, end) pair")
    _check_number("track[0]", track[0])
    _check_number("track[1]", track[1])
    if track[0] == track[1]:
        raise TickError("track must have non-zero length")
    if orientation not in ("horizontal", "vertical"):
        raise TickError("orientation must be 'horizontal' or 'vertical'")
    if not isinstance(unit, str):
        raise TickError("unit must be a str")
    if not isinstance(thousands, bool) or not isinstance(snap, bool):
        raise TickError("thousands and snap must be bools")
    _check_number("font_size", font_size)
    if font_size <= 0:
        raise TickError("font_size must be > 0")
    _check_number("rotate_deg", rotate_deg)
    _check_number("tolerance", tolerance)
    if tolerance < 0:
        raise TickError("tolerance must be >= 0")
    if isinstance(max_rungs, bool) or not isinstance(max_rungs, int) \
            or max_rungs < 0:
        raise TickError("max_rungs must be an int >= 0")
    if max_ticks is not None and (isinstance(max_ticks, bool)
                                  or not isinstance(max_ticks, int)
                                  or max_ticks < 2):
        raise TickError("max_ticks must be an int >= 2")
    if anchor is None:
        anchor = "middle" if orientation == "horizontal" else "end"
    if anchor not in ("start", "middle", "end"):
        raise TickError("anchor must be start, middle or end")

    step = nice_step(hi - lo, target_count)
    angles = [0.0] if orientation == "vertical" else [0.0, rotate_deg]
    thins = [1] + list(range(2, _MAX_THIN + 1))

    best = None
    for rung in range(max_rungs + 1):
        for angle in angles:
            for thin in thins:
                ticks, decimals = _build(
                    lo, hi, step, track, orientation, font_size, anchor, unit,
                    thousands, angle, thin, stroke_width, snap)
                if max_ticks is not None and len(ticks) > max_ticks:
                    continue
                if _fits(ticks, tolerance):
                    best = (rung, step, angle, thin, ticks, decimals)
                    break
            if best:
                break
        if best:
            break
        step = _coarsen(step)
    if best is None:
        # Report the coarsest, thinnest, most-rotated attempt we made.
        rung, angle, thin = max_rungs, angles[-1], thins[-1]
        ticks, decimals = _build(lo, hi, step, track, orientation, font_size,
                                 anchor, unit, thousands, angle, thin,
                                 stroke_width, snap)
    else:
        rung, step, angle, thin, ticks, decimals = best

    parts = []
    if angle:
        parts.append("rotate")
    if thin > 1:
        parts.append("thin%d" % thin)
    if rung:
        parts.append("coarsen%d" % rung)
    strategy = "+".join(parts) if parts else "all"

    findings = _collisions(ticks, tolerance, orientation)
    labelled = sum(1 for t in ticks if t.labelled)
    if labelled < 2:
        findings.append({
            "law": "CT01_label_collision", "line": 0,
            "detail": "%s axis: no candidate labels two ticks (best attempt "
                      "labels %d)" % (orientation, labelled)})
    findings += _self_audit(ticks, lo, hi, track)

    advisories: List[dict] = []
    lo_edge, hi_edge = min(track), max(track)
    for t in ticks:
        if not t.labelled:
            continue
        if t.box_lo < lo_edge - tolerance or t.box_hi > hi_edge + tolerance:
            advisories.append({
                "law": "A1_label_overhang", "line": t.index,
                "detail": "label %r box [%.1f, %.1f] crosses track [%.1f, %.1f]"
                          % (t.label, t.box_lo, t.box_hi, lo_edge, hi_edge)})
    if not snap and crisp_offset(stroke_width):
        advisories.append({
            "law": "A3_odd_stroke_unsnapped", "line": 0,
            "detail": "stroke_width=%g is odd and snap was not requested; "
                      "tick marks render across two device pixels" % stroke_width})
    if strategy != "all":
        advisories.append({
            "law": "A4_strategy_escalated", "line": 0,
            "detail": "default layout did not fit; escalated to %s" % strategy})
    advisories.append({
        "law": "A5_axis_census", "line": 0,
        "detail": "%s axis ticks=%d labelled=%d step=%s angle=%g anchor=%s "
                  "fs=%g strategy=%s" % (orientation, len(ticks), labelled,
                                         format_label(step, _decimals_for(step)),
                                         angle, anchor, font_size, strategy)})

    findings.sort(key=lambda f: (f["law"], f["line"], f["detail"]))
    advisories.sort(key=lambda f: (f["law"], f["line"], f["detail"]))
    return AxisPlan(
        orientation=orientation, domain_lo=float(lo), domain_hi=float(hi),
        track_start=float(track[0]), track_end=float(track[1]),
        step=float(step), decimals=decimals, angle=float(angle), anchor=anchor,
        font_size=float(font_size), stroke_width=float(stroke_width),
        thin=thin, rung=rung, strategy=strategy, ticks=tuple(ticks),
        findings=tuple(findings), advisories=tuple(advisories))


# ----------------------------------------------------------------- reporting
def plan_to_dict(plan: AxisPlan) -> dict:
    return {
        "schema": SCHEMA, "tool": TOOL_NAME,
        "orientation": plan.orientation,
        "domain": [plan.domain_lo, plan.domain_hi],
        "track": [plan.track_start, plan.track_end],
        "step": plan.step, "decimals": plan.decimals, "angle": plan.angle,
        "anchor": plan.anchor, "font_size": plan.font_size,
        "stroke_width": plan.stroke_width, "thin": plan.thin,
        "rung": plan.rung, "strategy": plan.strategy,
        "ok": plan.ok,
        "ticks": [{"index": t.index, "value": t.value, "label": t.label,
                   "position": t.position, "mark": t.mark,
                   "box": [round(t.box_lo, 3), round(t.box_hi, 3)],
                   "labelled": t.labelled} for t in plan.ticks],
        "findings": list(plan.findings),
        "advisories": list(plan.advisories),
    }


def _render_text(plan: AxisPlan) -> str:
    lines = ["%s axis  domain [%g, %g]  track [%g, %g]" % (
        plan.orientation, plan.domain_lo, plan.domain_hi,
        plan.track_start, plan.track_end),
        "step %s  angle %g  anchor %s  fs %g  strategy %s" % (
            format_label(Fraction(plan.step), plan.decimals), plan.angle,
            plan.anchor, plan.font_size, plan.strategy)]
    for t in plan.ticks:
        lines.append("  %-10s pos %8.3f  box [%9.2f, %9.2f]%s" % (
            t.label, t.position, t.box_lo, t.box_hi,
            "" if t.labelled else "  (mark only)"))
    for f in plan.findings:
        lines.append("ERROR  %s: %s" % (f["law"], f["detail"]))
    for a in plan.advisories:
        lines.append("advisory %s: %s" % (a["law"], a["detail"]))
    lines.append("PASS" if plan.ok else "FAIL")
    return "\n".join(lines)


def _build_argp() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Plan a linear SVG chart axis: clean rounded ticks plus "
                    "pixel-exact label offsets that provably do not collide.")
    ap.add_argument("--domain", nargs=2, type=float, required=True,
                    metavar=("LO", "HI"), help="data domain, lo < hi")
    ap.add_argument("--track", nargs=2, type=float, required=True,
                    metavar=("START", "END"),
                    help="pixel track the axis occupies")
    ap.add_argument("--orientation", choices=("horizontal", "vertical"),
                    default="horizontal")
    ap.add_argument("--count", type=int, default=5, dest="target_count",
                    help="target tick count (default 5)")
    ap.add_argument("--font-size", type=float, default=_DEFAULT_FONT_SIZE)
    ap.add_argument("--anchor", choices=("start", "middle", "end"),
                    default=None)
    ap.add_argument("--unit", default="", help="suffix appended to each label")
    ap.add_argument("--thousands", action="store_true",
                    help="group integer labels with commas")
    ap.add_argument("--rotate-deg", type=float, default=_DEFAULT_ROTATE_DEG)
    ap.add_argument("--tolerance", type=float, default=_DEFAULT_TOLERANCE,
                    help="allowed label overlap in px (default 1.0)")
    ap.add_argument("--stroke-width", type=float, default=1.0)
    ap.add_argument("--snap", action="store_true",
                    help="offset tick marks onto the device-pixel grid")
    ap.add_argument("--max-rungs", type=int, default=_MAX_RUNGS)
    ap.add_argument("--max-ticks", type=int, default=None)
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--quiet", action="store_true")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_argp().parse_args(argv)
    try:
        plan = plan_axis(
            args.domain[0], args.domain[1], tuple(args.track),
            orientation=args.orientation, target_count=args.target_count,
            font_size=args.font_size, anchor=args.anchor, unit=args.unit,
            thousands=args.thousands, rotate_deg=args.rotate_deg,
            tolerance=args.tolerance, stroke_width=args.stroke_width,
            snap=args.snap, max_rungs=args.max_rungs,
            max_ticks=args.max_ticks)
    except TickError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    if args.as_json:
        sys.stdout.write(json.dumps(plan_to_dict(plan), indent=2,
                                    sort_keys=False) + "\n")
    elif not args.quiet:
        sys.stdout.write(_render_text(plan) + "\n")
    else:
        sys.stdout.write("%d tick(s), %d labelled, strategy %s — %s\n" % (
            len(plan.ticks), plan.labelled_count, plan.strategy,
            "PASS" if plan.ok else "FAIL"))
    return 0 if plan.ok else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
