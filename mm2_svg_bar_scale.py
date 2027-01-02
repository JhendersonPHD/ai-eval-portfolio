#!/usr/bin/env python3
"""mm2_svg_bar_scale.py — benchmark series -> clean bar-chart scale helper.

Wave 570 (mm2, 2027-01-01). The incumbent bar generators
(tools/pass_rate_bars.py and its ten sibling scripts) hard-code
``round(MAX_W * value)``: bar pixel length is proportional to the RAW
value, never to a rounded tick domain, and no script computes the axis the
bars should be read against. W563's mm2_svg_chart_ticks owns linear AXIS
ticks; this module owns the BAR side: mapping a benchmark series onto a
clean 1/2/5 tick domain and laying out per-bar pixel geometry (category
bands plus bar extents measured from the zero line), with laws for the
cases where the chart would silently lie, vanish or clip.

Pure stdlib. The tick machinery is REUSED, not forked: ``nice_step`` and
``label_box`` are imported from mm2_svg_chart_ticks; the tick ladder is
re-derived as exact rationals (_exact_ticks) so no ULP drift enters.
Band geometry follows d3.scaleBand exactly
(https://d3js.org/d3-scale/band, verified 2027-01-01):
    step      = (hi - lo) / max(1, n - paddingInner + 2*paddingOuter)
    bandwidth = step * (1 - paddingInner)
    band(i)   = lo + step * (paddingOuter + i)

all computed as exact Fractions; floats only appear at the report edge.

Laws
  ERROR   BS01_value_outside_domain  a manual --domain excludes a value;
                                     the bar cannot be drawn honestly.
  ERROR   BS04_bar_invisible         a value strictly away from the zero
                                     line maps to < 1 paintable px, so the
                                     chart shows an empty slot for a real
                                     (non-zero) score.
  WARNING BS03_band_invisible        bandwidth < --min-band: too many
                                     categories for the cross track.
  WARNING BS05_label_overflow        the end-label box does not fit
                                     between the bar end and the track edge.
  WARNING BS06_domain_pad            the clean domain overshoots the data by
                                     more than one whole tick step: lower
                                     --ticks or widen deliberately.

rc: 0 = plan built with no ERROR findings, 1 = plan built WITH errors,
2 = input rejected (ScaleError / bad CLI). The module IS the CLI: no
tools/*_cli.py wrapper.

CLI:
    mm2_svg_bar_scale.py --values 0.62,0.87,0.91 --labels a,b,c
        [--track LO HI] [--cross-track LO HI] [--ticks N]
        [--no-zero-base] [--domain LO HI] [--padding-inner F]
        [--padding-outer F] [--font-size F] [--min-band F]
        [--input FILE.json] [--value-key K] [--json] [--quiet]

--input accepts ``{"values": [...]}`` or ``{"rows": [{"name": str,
"score": float}]}`` (rows keep input order; --value-key selects the field).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from mm2_svg_chart_ticks import (
    TickError,
    label_box,
    nice_step,
)
__all__ = [
    "SCHEMA", "TOOL_NAME", "ERROR_LAWS", "WARNING_LAWS", "ALL_LAWS",
    "ScaleError", "Finding", "CleanDomain", "BandLayout", "BarSpec",
    "BarPlan", "clean_domain", "band_layout", "value_position",
    "plan_bars", "plan_to_dict", "format_report", "main",
]

SCHEMA = "l3-portfolio/mm2-svg-bar-scale/v1"
TOOL_NAME = "mm2_svg_bar_scale"
ERROR_LAWS = ("BS01_value_outside_domain", "BS04_bar_invisible")
WARNING_LAWS = ("BS03_band_invisible", "BS05_label_overflow",
                "BS06_domain_pad")
ALL_LAWS = ERROR_LAWS + WARNING_LAWS

Num = Union[int, float, Fraction]


class ScaleError(ValueError):
    """Raised for input no bar scale can be built from."""


def _num(value: Any, what: str) -> Fraction:
    """Exact-rational coercion; bool, NaN, inf and strings are rejected."""
    if isinstance(value, bool) or not isinstance(value, (int, float,
                                                         Fraction)):
        raise ScaleError("%s must be a number, got %r" % (what, value))
    if isinstance(value, float) and not math.isfinite(value):
        raise ScaleError("%s must be finite, got %r" % (what, value))
    if isinstance(value, float):
        # str() is the shortest round-trip DECIMAL, so 0.62 coerces to 31/50
        # instead of the binary-float ghost 0.62000000000000000444.
        return Fraction(str(value))
    return Fraction(value)


def _floor_to(x: Fraction, step: Fraction) -> Fraction:
    return (x / step).__floor__() * step


def _ceil_to(x: Fraction, step: Fraction) -> Fraction:
    return (x / step).__ceil__() * step


def _exact_ticks(lo: Fraction, hi: Fraction,
                 step: Fraction) -> Tuple[Fraction, ...]:
    """Multiples of ``step`` inside [lo, hi], plus both endpoints."""
    out: List[Fraction] = []
    t = _ceil_to(lo, step)
    while t <= hi:
        out.append(t)
        t += step
    if not out or out[0] != lo:
        out.insert(0, lo)
    if out[-1] != hi:
        out.append(hi)
    return tuple(out)


def _fmt(x: Fraction) -> str:
    """Shortest plain decimal for a rational (no ULP noise)."""
    if x.denominator == 1:
        return str(x.numerator)
    f = float(x)
    if f == int(f):
        return str(int(f))
    return ("%.6f" % f).rstrip("0").rstrip(".")


# ----------------------------------------------------------------- domain
@dataclass
class CleanDomain:
    """The rounded 1/2/5 domain the bars are measured against."""

    lo: Fraction
    hi: Fraction
    step: Fraction
    zero_base: bool
    data_min: Fraction
    data_max: Fraction
    ticks: Tuple[Fraction, ...] = ()


def clean_domain(values: Sequence[Num], target_ticks: int = 5,
                 zero_base: bool = True,
                 domain: Optional[Tuple[Num, Num]] = None) -> CleanDomain:
    """Round ``values`` onto a clean tick domain; exact rationals throughout.

    Automatic mode: the step comes from W563's ``nice_step`` over the
    (zero-extended when ``zero_base``) raw span, then the domain widens OUT
    to multiples of that step — never narrower — so every tick lands on a
    round number and no bar is clipped. A bar chart whose baseline is not
    zero exaggerates differences, so 0 is forced into the domain by
    default. Manual ``domain`` is validated and used verbatim; values
    outside it become a BS01 finding in ``plan_bars``, not an exception.
    """
    if not values:
        raise ScaleError("values must not be empty")
    fracs = [_num(v, "value") for v in values]
    if domain is not None:
        lo = _num(domain[0], "domain[0]")
        hi = _num(domain[1], "domain[1]")
        if lo >= hi:
            raise ScaleError("domain must satisfy lo < hi, got %r"
                             % ((domain[0], domain[1]),))
        step = nice_step(float(hi - lo), max(1, target_ticks))
        return CleanDomain(lo=lo, hi=hi, step=step, zero_base=zero_base,
                           data_min=min(fracs), data_max=max(fracs),
                           ticks=_exact_ticks(lo, hi, step))
    if isinstance(target_ticks, bool) or not isinstance(target_ticks, int) \
            or target_ticks < 1:
        raise ScaleError("target_ticks must be an int >= 1")
    data_min, data_max = min(fracs), max(fracs)
    lo0, hi0 = data_min, data_max
    if zero_base:
        lo0 = min(Fraction(0), data_min)
        hi0 = max(Fraction(0), data_max)
    span = hi0 - lo0
    if span == 0:
        # every value equal: with zero_base the shared value IS 0 (bars of
        # zero length are honest); without it, centre the window on the
        # datum so the chart still shows round ticks and non-degenerate bars.
        mag = max(abs(hi0), Fraction(1))
        step = nice_step(float(mag), target_ticks)
        if zero_base:
            lo, hi = Fraction(0), step
        else:
            lo = hi0 - step / 2
            hi = hi0 + step / 2
    else:
        step = nice_step(float(span), target_ticks)
        lo = _floor_to(lo0, step)
        hi = _ceil_to(hi0, step)
    return CleanDomain(lo=lo, hi=hi, step=step, zero_base=zero_base,
                       data_min=data_min, data_max=data_max,
                       ticks=_exact_ticks(lo, hi, step))


# ------------------------------------------------------------------- band
@dataclass
class BandLayout:
    """d3.scaleBand-equivalent categorical layout on exact rationals."""

    step: Fraction
    bandwidth: Fraction
    start: Fraction
    positions: Tuple[Fraction, ...]


def band_layout(n: int, lo: Num, hi: Num,
                padding_inner: Num = Fraction(1, 10),
                padding_outer: Num = Fraction(1, 10)) -> BandLayout:
    """One band per category; d3 formula verbatim (module docstring)."""
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ScaleError("category count must be an int >= 1, got %r" % (n,))
    lo_f, hi_f = _num(lo, "track lo"), _num(hi, "track hi")
    if lo_f >= hi_f:
        raise ScaleError("track must satisfy lo < hi")
    pi = _num(padding_inner, "padding_inner")
    po = _num(padding_outer, "padding_outer")
    if not 0 <= pi < 1:
        raise ScaleError("padding_inner must be in [0, 1), got %r" % (pi,))
    if po < 0:
        raise ScaleError("padding_outer must be >= 0, got %r" % (po,))
    step = (hi_f - lo_f) / max(Fraction(1), Fraction(n) - pi + 2 * po)
    bandwidth = step * (1 - pi)
    start = lo_f + step * po
    return BandLayout(step=step, bandwidth=bandwidth, start=start,
                      positions=tuple(start + step * i for i in range(n)))


def value_position(value: Num, dom: CleanDomain, track_lo: Num,
                   track_hi: Num) -> Fraction:
    """Pixel of ``value`` on [track_lo, track_hi] under the domain map."""
    tl, th = _num(track_lo, "track_lo"), _num(track_hi, "track_hi")
    if tl >= th:
        raise ScaleError("value track must satisfy lo < hi")
    v = _num(value, "value")
    return tl + (v - dom.lo) * (th - tl) / (dom.hi - dom.lo)


# ------------------------------------------------------------------- plan
@dataclass
class Finding:
    code: str
    bar: int           # 0-based input index; -1 for plan-level
    detail: str


@dataclass
class BarSpec:
    label: str
    value: Fraction
    band: Fraction     # cross-axis band start px
    bandwidth: Fraction
    origin: Fraction   # zero-line px (bars measure from here)
    end: Fraction      # value px on the value axis
    length: Fraction   # abs(end - origin) px


@dataclass
class BarPlan:
    domain: CleanDomain
    bands: BandLayout
    bars: List[BarSpec]
    track: Tuple[Fraction, Fraction]
    cross_track: Tuple[Fraction, Fraction]
    tick_px: Tuple[Tuple[Fraction, Fraction], ...]  # (tick value, px)
    findings: List[Finding] = field(default_factory=list)

    @property
    def errors(self) -> List[Finding]:
        return [f for f in self.findings if f.code in ERROR_LAWS]

    @property
    def warnings(self) -> List[Finding]:
        return [f for f in self.findings if f.code in WARNING_LAWS]


def plan_bars(values: Sequence[Num],
              labels: Optional[Sequence[str]] = None,
              *, track: Tuple[Num, Num] = (0, 600),
              cross_track: Tuple[Num, Num] = (0, 240),
              target_ticks: int = 5, zero_base: bool = True,
              domain: Optional[Tuple[Num, Num]] = None,
              padding_inner: Num = Fraction(1, 10),
              padding_outer: Num = Fraction(1, 10),
              font_size: Num = 12, min_band: Num = 1) -> BarPlan:
    """Map a benchmark series onto clean tick geometry + per-bar px."""
    if not values:
        raise ScaleError("values must not be empty")
    if labels is not None and len(labels) != len(values):
        raise ScaleError("labels count %d != values count %d"
                         % (len(labels), len(values)))
    dom = clean_domain(values, target_ticks=target_ticks,
                       zero_base=zero_base, domain=domain)
    bands = band_layout(len(values), cross_track[0], cross_track[1],
                        padding_inner, padding_outer)
    tl, th = _num(track[0], "track[0]"), _num(track[1], "track[1]")
    if tl >= th:
        raise ScaleError("track must satisfy lo < hi")
    fs = _num(font_size, "font_size")
    mb = _num(min_band, "min_band")
    if fs <= 0:
        raise ScaleError("font_size must be > 0")
    if mb < 0:
        raise ScaleError("min_band must be >= 0")

    zero_pos = value_position(Fraction(0), dom, tl, th)
    has_zero = dom.lo <= 0 <= dom.hi
    bars: List[BarSpec] = []
    findings: List[Finding] = []

    for i, raw in enumerate(values):
        v = _num(raw, "value")
        label = labels[i] if labels is not None else "v%d" % (i + 1)
        if v < dom.lo or v > dom.hi:
            findings.append(Finding(
                "BS01_value_outside_domain", i,
                "value %s outside domain [%s, %s]"
                % (_fmt(v), _fmt(dom.lo), _fmt(dom.hi))))
            continue
        end = value_position(v, dom, tl, th)
        origin = zero_pos if has_zero else tl
        length = abs(end - origin)
        bars.append(BarSpec(label=label, value=v, band=bands.positions[i],
                            bandwidth=bands.bandwidth, origin=origin,
                            end=end, length=length))
        if v != 0 and length < 1:
            findings.append(Finding(
                "BS04_bar_invisible", i,
                "value %s maps to %s px (< 1 paintable px)"
                % (_fmt(v), _fmt(length))))
        text = _fmt(v)
        box_lo, box_hi = label_box(text, float(fs), 0.0, "start",
                                   float(end), "horizontal")
        if box_hi > float(th) + 1e-9 or box_lo < float(tl) - 1e-9:
            findings.append(Finding(
                "BS05_label_overflow", i,
                "end label '%s' spans %s..%s px, off the %s..%s track"
                % (text, _fmt(Fraction(box_lo).limit_denominator(10 ** 9)),
                   _fmt(Fraction(box_hi).limit_denominator(10 ** 9)),
                   _fmt(tl), _fmt(th))))

    if bands.bandwidth < mb:
        findings.append(Finding(
            "BS03_band_invisible", -1,
            "bandwidth %s px < min_band %s px for %d categories on a %s px "
            "cross track" % (_fmt(bands.bandwidth), _fmt(mb), len(values),
                             _fmt(_num(cross_track[1], "cross hi")
                                  - _num(cross_track[0], "cross lo")))))
    if domain is None:
        # The zero baseline is deliberate (zero_base): the stretch of domain
        # between 0 and the nearer data end is honest framing, never
        # overshoot. Only the far ends beyond the data are measured.
        top = dom.hi - max(dom.data_max, Fraction(0))
        bottom = min(dom.data_min, Fraction(0)) - dom.lo
        if not zero_base:
            top = dom.hi - dom.data_max
            bottom = dom.data_min - dom.lo
        pad = max(top, bottom)
        if pad > dom.step:
            findings.append(Finding(
                "BS06_domain_pad", -1,
                "clean domain overshoots the data by %s (> one tick step "
                "%s); lower --ticks or accept the wider frame"
                % (_fmt(pad), _fmt(dom.step))))

    tick_px = tuple((t, value_position(t, dom, tl, th)) for t in dom.ticks)
    findings.sort(key=lambda f: (f.code, f.bar))
    return BarPlan(domain=dom, bands=bands, bars=bars, track=(tl, th),
                   cross_track=(_num(cross_track[0], "cross[0]"),
                                _num(cross_track[1], "cross[1]")),
                   tick_px=tick_px, findings=findings)


# ----------------------------------------------------------------- output
def plan_to_dict(plan: BarPlan) -> Dict[str, Any]:
    counts: Dict[str, int] = {}
    for f in plan.findings:
        counts[f.code] = counts.get(f.code, 0) + 1
    d = plan.domain
    return {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "domain": {"lo": float(d.lo), "hi": float(d.hi),
                   "step": float(d.step), "zero_base": d.zero_base,
                   "data_min": float(d.data_min),
                   "data_max": float(d.data_max),
                   "ticks": [float(t) for t in d.ticks]},
        "counts": counts,
        "track": [float(plan.track[0]), float(plan.track[1])],
        "cross_track": [float(plan.cross_track[0]),
                        float(plan.cross_track[1])],
        "band": {"step": float(plan.bands.step),
                 "bandwidth": float(plan.bands.bandwidth),
                 "start": float(plan.bands.start)},
        "bars": [{"label": b.label, "value": float(b.value),
                  "band": float(b.band), "bandwidth": float(b.bandwidth),
                  "origin": float(b.origin), "end": float(b.end),
                  "length": float(b.length)} for b in plan.bars],
        "tick_px": [[float(v), float(px)] for v, px in plan.tick_px],
        "findings": [{"code": f.code, "bar": f.bar, "detail": f.detail}
                     for f in plan.findings],
    }


def format_report(plan: BarPlan, quiet: bool = False) -> str:
    lines: List[str] = []
    d = plan.domain
    lines.append("domain [%s, %s] step %s ticks %d zero_base=%s" % (
        _fmt(d.lo), _fmt(d.hi), _fmt(d.step), len(d.ticks), d.zero_base))
    lines.append("band step %s width %s start %s; bars %d on track %s-%s" % (
        _fmt(plan.bands.step), _fmt(plan.bands.bandwidth),
        _fmt(plan.bands.start), len(plan.bars),
        _fmt(plan.track[0]), _fmt(plan.track[1])))
    if not quiet:
        for i, b in enumerate(plan.bars):
            lines.append("  bar %d %-18s value %s band %s width %s "
                         "length %s" % (i, b.label, _fmt(b.value),
                                         _fmt(b.band), _fmt(b.bandwidth),
                                         _fmt(b.length)))
    for f in plan.findings:
        where = "plan" if f.bar < 0 else "bar %d" % f.bar
        sev = "ERROR" if f.code in ERROR_LAWS else "WARN"
        lines.append("%s %s %s: %s" % (sev, f.code, where, f.detail))
    lines.append("TOTAL %d error(s) %d warning(s)" % (
        len(plan.errors), len(plan.warnings)))
    return "\n".join(lines)


# -------------------------------------------------------------------- cli
def _load_payload(path: str, value_key: str
                  ) -> Tuple[List[Any], Optional[List[str]]]:
    with open(path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    if not isinstance(payload, dict):
        raise ScaleError("input JSON must be an object")
    if "values" in payload:
        if not isinstance(payload["values"], list):
            raise ScaleError("'values' must be a list")
        return payload["values"], None
    rows = payload.get("rows")
    if not isinstance(rows, list):
        raise ScaleError("input needs 'values' or 'rows'")
    values: List[Any] = []
    labels: List[str] = []
    for j, row in enumerate(rows):
        if not isinstance(row, dict) or value_key not in row:
            raise ScaleError("rows[%d] missing %r" % (j, value_key))
        values.append(row[value_key])
        labels.append(str(row.get("name", "row%d" % j)))
    return values, labels


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL_NAME,
                                 description="bar scale planner (mm2 W570)")
    ap.add_argument("--values", help="comma-separated numbers")
    ap.add_argument("--labels", help="comma-separated category labels")
    ap.add_argument("--input",
                    help="JSON {values:[...]} or {rows:[{name,score}]}")
    ap.add_argument("--value-key", default="score")
    ap.add_argument("--track", nargs=2, type=float, default=[0.0, 600.0],
                    metavar=("LO", "HI"))
    ap.add_argument("--cross-track", nargs=2, type=float,
                    default=[0.0, 240.0], metavar=("LO", "HI"))
    ap.add_argument("--ticks", type=int, default=5)
    ap.add_argument("--no-zero-base", action="store_true")
    ap.add_argument("--domain", nargs=2, type=float, default=None,
                    metavar=("LO", "HI"))
    ap.add_argument("--padding-inner", type=float, default=0.1)
    ap.add_argument("--padding-outer", type=float, default=0.1)
    ap.add_argument("--font-size", type=float, default=12.0)
    ap.add_argument("--min-band", type=float, default=1.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        if args.input:
            values, labels = _load_payload(args.input, args.value_key)
        elif args.values:
            values = [float(t) for t in args.values.split(",") if t.strip()]
            labels = args.labels.split(",") if args.labels else None
        else:
            ap.error("--values or --input is required")
            return 2
        plan = plan_bars(
            values, labels,
            track=(args.track[0], args.track[1]),
            cross_track=(args.cross_track[0], args.cross_track[1]),
            target_ticks=args.ticks, zero_base=not args.no_zero_base,
            domain=tuple(args.domain) if args.domain else None,
            padding_inner=Fraction(args.padding_inner).limit_denominator(
                10 ** 6),
            padding_outer=Fraction(args.padding_outer).limit_denominator(
                10 ** 6),
            font_size=args.font_size, min_band=args.min_band)
    except (ScaleError, TickError, OSError, ValueError,
            json.JSONDecodeError) as exc:
        print("%s: input error: %s" % (TOOL_NAME, exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(plan_to_dict(plan), sort_keys=True))
    else:
        print(format_report(plan, quiet=args.quiet))
    return 1 if plan.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
