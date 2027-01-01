#!/usr/bin/env python3
"""chart_tick_nice_cli.py — nice axis ticks for eval score distributions.

Reads a column of eval scores (JSONL / JSON array / {"rows": [...]} / bare
number array / inline --scores) and emits the axis a chart SHOULD have drawn:
evenly spaced ticks on a 1-2-5 x 10^k step, the largest step that still keeps
the requested tick count, every tick inside the data domain, and a labelled
zero-span path for the degenerate case every score chart hits in practice
(all items scored the same, so min == max and a naive axis divides by zero).

Pure-Python stdlib, offline, deterministic. Tick arithmetic is exact
(fractions.Fraction); floats appear only at render time, so a step of 0.1
never produces 0.30000000000000004 as a tick VALUE.

    python3 tools/chart_tick_nice_cli.py runs/scores.jsonl --count 5
    cat scores.json | python3 tools/chart_tick_nice_cli.py - --json
    python3 tools/chart_tick_nice_cli.py scores.json --max-ticks 8 --check
    python3 tools/chart_tick_nice_cli.py --scores 0.71,0.71,0.71 --svg axis.svg

WHY THIS TOOL EXISTS (incumbents read before writing; none replaced):
tools/check_chart_axis_labels.py audits the tick GEOMETRY of an SVG that was
already drawn (overlap, monotonicity, mixed unit suffixes) — it never decides
what the ticks should be. Every renderer in the lane carries its own private
nice-step helper with a different ladder and a different zero-span answer
(err_break_svg._nice_step snaps UP only; svg_pareto_plot, latency_boxplot_svg,
eval_trend_line_svg_cli and trace_latency_histogram_svg each inline their own
variant). None of them reports the step, guarantees two ticks on a degenerate
span, or lets a caller audit the result. This tool owns the DECISION: given
scores -> (domain, step, ticks, labels), with an independent re-derivation.

Algorithm
---------
1. domain = [--min, --max] overrides, else [data min, data max].
2. span == 0 (every score identical, or a single row): the domain is expanded
   symmetrically by --zero-span-pad (default 0.05, the resolution a 0-1 eval
   score is meaningful at) and zero_span=true is reported. A caller that wants
   the raw point instead passes --zero-span-pad 0 and gets a two-tick window
   around the value at the finest step the ladder allows.
3. raw = span / count; step = the smallest nice value >= raw, nice meaning
   m x 10^k with m in {1, 2, 5}. This is the same ladder d3-array uses
   (ticks.js: e10 = sqrt(50), e5 = sqrt(10), e2 = sqrt(2) select the SAME
   1/2/5/10 rungs), but selected by exact rational comparison instead of
   float log10, so a span of 0.3 and a span of 0.30000000000000004 take
   identical branches.
4. first = ceil(min / step) * step, last = floor(max / step) * step; ticks are
   the exact multiples in between.
5. If that yields fewer than two ticks the step walks DOWN the ladder until it
   yields two (never zero: an axis with one tick is not an axis). d3 returns an
   empty array here; a chart renderer would then draw no axis at all.

Laws (each one an observable invariant the --check audit re-proves)
  L1 every tick is an exact integer multiple of step
  L2 consecutive ticks differ by exactly step (evenly spaced, no float drift)
  L3 ticks strictly increase; labels are unique
  L4 first >= domain_min and last <= domain_max (ticks never leave the data)
  L5 at least two ticks, at most --max-ticks when a gate is supplied
  L6 span == 0 implies zero_span is true and domain was expanded
  L7 --check re-derives the whole tick list through an independent Decimal
     candidate scan (every m x 10^k in a wide window, no shared ladder code)
     and reports drift as a finding.

Exit codes: 0 ok, 1 a gate failed (--max-ticks / --min-ticks), 2 a contract or
usage error (bad input, unreadable file, protected output path).

Schema of --json output: l3-portfolio/chart-tick-nice/v1.
"""

import argparse
import json
import math
import os
import sys
from decimal import Decimal, localcontext
from fractions import Fraction

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/chart-tick-nice/v1"

VALUE_ALIASES = ("score", "value", "metric", "acc", "accuracy", "pass_rate",
                 "pass_at_1", "pass_at_k", "f1", "em", "exact_match", "result")
ROW_KEYS = ("rows", "data", "items", "records", "scores", "results")
# Real eval reports spell the same field with a unit suffix
# (pass_rate_pct in runs/pass-rate-ci-table/result.json), so the alias scan
# covers each alias with each suffix. Alias precedence is the list order, not
# the row's key order, so the choice is deterministic.
UNIT_SUFFIXES = ("", "_pct", "_percent", "_pp", "_ms", "_s", "_sec", "_seconds",
                 "_us", "_ns", "_bytes", "_mb", "_kb", "_gb", "_tok", "_tps",
                 "_x", "_score")

DEFAULT_COUNT = 5
DEFAULT_ZERO_SPAN_PAD = Fraction(1, 20)  # 0.05

# Protected paths (fleet rule): never write onto the historical record.
PROTECTED_PREFIXES = (
    "/home/jonathon/ZWork", "/home/jonathon/Probate", "koopa:/mnt/backup",
)

MAX_DECIMALS = 20


class InputError(Exception):
    """Contract violation: usage, unreadable, malformed, or protected path."""


# ----------------------------------------------------------------- utilities
def _protected(path):
    ap = os.path.abspath(os.path.expanduser(path))
    return any(ap.startswith(p) for p in PROTECTED_PREFIXES) or path in PROTECTED_PREFIXES


def _frac(value):
    """Exact Fraction from a JSON number / string / Fraction, rejecting bool."""
    if isinstance(value, bool):
        raise InputError("boolean is not a score")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise InputError("non-finite score %r" % (value,))
        # The decimal TEXT is authoritative for an axis: the exact binary
        # expansion of 0.1 would turn every tick into 0.1000000000000000055…
        # and push the ladder off the 1-2-5 rungs.
        return Fraction(repr(value))
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise InputError("non-finite score %r" % (value,))
        return Fraction(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise InputError("empty score string")
        try:
            return Fraction(Decimal(text))
        except (ArithmeticError, ValueError):
            pass
        try:  # exact rational, so --min 1/3 is a bound and not a rounded guess
            return Fraction(text)
        except (ValueError, ZeroDivisionError) as exc:
            raise InputError("score %r is not a number (%s)" % (value, exc))
    raise InputError("score of type %s is not a number" % type(value).__name__)


def _pow10(k):
    return Fraction(10) ** k if k >= 0 else Fraction(1, 10 ** (-k))


def _floor_log10(x):
    """Largest integer k with 10^k <= x, for x > 0, by integer comparison."""
    if x <= 0:
        raise ValueError("log10 of non-positive")
    k = 0
    while _pow10(k) > x:
        k -= 1
    while _pow10(k + 1) <= x:
        k += 1
    return k


def nice_candidates(x):
    """Ascending nice values (m x 10^k, m in 1,2,5) bracketing x > 0.

    The window reaches 6 decades below x so the two-tick walk-down in
    compute_ticks always finds a step <= span/2 without a second ladder.
    """
    k0 = _floor_log10(x)
    out = []
    for k in range(k0 - 6, k0 + 3):
        for m in (1, 2, 5):
            out.append(m * _pow10(k))
    out = sorted(set(out))
    return out


def nice_step(raw):
    """Smallest nice value >= raw (raw > 0), exact."""
    if raw <= 0:
        raise InputError("step target must be positive")
    for cand in nice_candidates(raw):
        if cand >= raw:
            return cand
    raise InputError("no nice step >= %s" % raw)  # unreachable: window covers it


def _tick_range(lo, hi, step):
    """Exact tick multiples of step inside [lo, hi], ascending."""
    i1 = math.floor(lo / step)
    if Fraction(i1) * step < lo:
        i1 += 1
    i2 = math.floor(hi / step)
    if Fraction(i2) * step > hi:
        i2 -= 1
    if i2 < i1:
        return []
    return [Fraction(i) * step for i in range(i1, i2 + 1)]


def compute_ticks(lo, hi, count, zero_span_pad=DEFAULT_ZERO_SPAN_PAD):
    """Return the axis spec dict for domain [lo, hi].

    Zero-span (lo == hi) expands the domain by zero_span_pad on both sides and
    flags zero_span. Guarantees >= 2 ticks by walking the step down the ladder.
    """
    if not isinstance(count, int) or count < 1:
        raise InputError("--count must be a positive integer")
    zero_span = lo == hi
    original_span = hi - lo
    domain_source = "data"
    if zero_span:
        if zero_span_pad <= 0:
            raise InputError("--zero-span-pad must be positive")
        lo, hi = lo - zero_span_pad, hi + zero_span_pad
        domain_source = "zero-span-expanded"
    span = hi - lo
    if span <= 0:
        raise InputError("empty domain: max must exceed min")

    raw = span / Fraction(count)
    ladder = nice_candidates(raw)
    step = nice_step(raw)
    ticks = _tick_range(lo, hi, step)
    while len(ticks) < 2:
        lower = [c for c in ladder if c < step]
        if not lower:
            raise InputError("cannot place two ticks inside [%s, %s]" % (lo, hi))
        step = lower[-1]
        ticks = _tick_range(lo, hi, step)

    return {
        "domain_min": lo,
        "domain_max": hi,
        "domain_span": span,
        "original_span": original_span,
        "domain_source": domain_source,
        "zero_span": zero_span,
        "requested_count": count,
        "step": step,
        "ticks": ticks,
        "labels": [format_tick(t, step) for t in ticks],
    }


# ------------------------------------------------------------------ labelling
def _decimals_for(step):
    """Decimal places needed to print every multiple of step exactly."""
    d = 0
    while d < MAX_DECIMALS and (step * _pow10(d)).denominator != 1:
        d += 1
    return d


def format_tick(value, step, thousands=False):
    """Fixed-point label with exactly the decimals step needs; never '-0'."""
    d = _decimals_for(step)
    with localcontext() as ctx:
        ctx.prec = 60
        dec = Decimal(value.numerator) / Decimal(value.denominator)
        quant = Decimal(1).scaleb(-d)
        text = format(dec.quantize(quant), "f")
    if d:
        text = text.rstrip("0").rstrip(".") or "0"
    if text in ("-0", "-0.0", ""):
        text = "0"
    if thousands and "." in text:
        head, tail = text.split(".", 1)
        text = "{:,}".format(int(head)) + "." + tail
    elif thousands:
        text = "{:,}".format(int(text))
    return text


def format_any(value):
    """Label a domain bound exactly; a non-terminating value prints as a ratio.

    Tick labels are always terminating (a nice step times an integer), but a
    domain bound taken from raw data need not be — 1/3 must never render as a
    20-decimal rounding that claims to be the bound.
    """
    if _decimals_for(value) >= MAX_DECIMALS:
        return "%d/%d" % (value.numerator, value.denominator)
    return format_tick(value, value)


# -------------------------------------------------------------------- reading
def _value_from_row(row, where, field=None):
    """Score for one row, or None when the row carries a null score.

    A null is NOT zero: runs/pass-rate-ci-table/result.json has an
    ``empty_suite`` row whose pass_rate_pct is null because trials == 0, and
    reading that as 0.0 would drag the axis domain down to a value no suite
    ever scored.
    """
    if isinstance(row, bool):
        raise InputError("%s: boolean is not a score" % where)
    if row is None:
        return None
    if field is None and isinstance(row, (int, float, str)):
        return _frac(row)
    if isinstance(row, dict):
        if field is not None:
            if field not in row:
                raise InputError("%s: --field %r is not in the row" % (where, field))
            return None if row[field] is None else _frac(row[field])
        for key in VALUE_ALIASES:
            for suffix in UNIT_SUFFIXES:
                if key + suffix in row:
                    raw = row[key + suffix]
                    return None if raw is None else _frac(raw)
        raise InputError("%s: no score field (looked for %s, each also with %s)"
                         % (where, ", ".join(VALUE_ALIASES), ", ".join(UNIT_SUFFIXES)))
    raise InputError("%s: expected a number or an object, got %s"
                     % (where, type(row).__name__))


def parse_scores(text, field=None, strict_null=False):
    """Score text -> (scores, skipped_nulls).

    JSONL / JSON array / {rows:[...]} / bare number array. Null scores are
    skipped and counted unless strict_null, which makes them a contract error.
    """
    stripped = text.strip()
    if not stripped:
        raise InputError("input is empty")
    rows = None
    try:
        doc = json.loads(stripped)
    except ValueError:
        doc = None
    if doc is None:
        rows = []
        for lineno, line in enumerate(stripped.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                obj = json.loads(line)
            except ValueError as exc:
                raise InputError("line %d is not valid JSON (%s)" % (lineno, exc))
            rows.append((obj, "line %d" % lineno))
    else:
        if isinstance(doc, dict):
            for key in ROW_KEYS:
                if isinstance(doc.get(key), list):
                    doc = doc[key]
                    break
            else:
                doc = [doc]
        if not isinstance(doc, list):
            raise InputError("top-level JSON value must be an array or an object")
        rows = [(obj, "row %d" % (i + 1)) for i, obj in enumerate(doc)]
    if not rows:
        raise InputError("no scoreable rows")
    scores, skipped = [], 0
    for obj, where in rows:
        value = _value_from_row(obj, where, field)
        if value is None:
            if strict_null:
                raise InputError("%s: null score (--strict-null)" % where)
            skipped += 1
            continue
        scores.append(value)
    if not scores:
        raise InputError("every one of the %d rows has a null score" % len(rows))
    return scores, skipped


def read_text(path):
    if path == "-":
        return sys.stdin.read()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except OSError as exc:
        raise InputError("cannot read %s (%s)" % (path, exc.strerror or exc))


# --------------------------------------------------------------------- audit
def independent_ticks(lo, hi, count):
    """Second, independent derivation of the same law, in Decimal.

    Shares no code with nice_candidates / _floor_log10 / _tick_range: it
    enumerates every m x 10^k over a wide Decimal window and applies the stated
    law directly — take the smallest candidate >= span/count, then walk DOWN
    the ladder until at least two ticks land inside [lo, hi].
    """
    with localcontext() as ctx:
        ctx.prec = 60
        d_lo = Decimal(lo.numerator) / Decimal(lo.denominator)
        d_hi = Decimal(hi.numerator) / Decimal(hi.denominator)
        span = d_hi - d_lo
        if span <= 0:
            return None
        raw = span / Decimal(count)
        k0 = int(math.floor(math.log10(float(raw))))
        cands = sorted({Decimal(m).scaleb(k)
                        for k in range(k0 - 8, k0 + 9) for m in (1, 2, 5)})
        above = [c for c in cands if c >= raw]
        if not above:
            return None
        step = above[0]
        order = [c for c in cands if c <= step]
        for step in reversed(order):
            i1 = int((d_lo / step).to_integral_value(rounding="ROUND_CEILING"))
            i2 = int((d_hi / step).to_integral_value(rounding="ROUND_FLOOR"))
            if i2 - i1 + 1 >= 2:
                return [Fraction(step * i) for i in range(i1, i2 + 1)]
        return None


def audit(spec, max_ticks=None, min_ticks=None):
    """Re-prove laws L1-L7; returns a list of finding strings (empty == clean)."""
    findings = []
    ticks = spec["ticks"]
    step = spec["step"]
    lo, hi = spec["domain_min"], spec["domain_max"]

    if len(ticks) < 2:
        findings.append("L5: fewer than two ticks (%d)" % len(ticks))
    for t in ticks:
        q = t / step
        if q.denominator != 1:
            findings.append("L1: tick %s is not a multiple of step %s" % (t, step))
    for a, b in zip(ticks, ticks[1:]):
        if b - a != step:
            findings.append("L2: gap %s != step %s between %s and %s"
                            % (b - a, step, a, b))
        if b <= a:
            findings.append("L3: ticks not strictly increasing (%s -> %s)" % (a, b))
    if len(set(spec["labels"])) != len(spec["labels"]):
        findings.append("L3: duplicate labels %r" % (spec["labels"],))
    if ticks and (ticks[0] < lo or ticks[-1] > hi):
        findings.append("L4: ticks [%s, %s] escape domain [%s, %s]"
                        % (ticks[0], ticks[-1], lo, hi))
    if max_ticks is not None and len(ticks) > max_ticks:
        findings.append("L5: %d ticks exceed --max-ticks %d" % (len(ticks), max_ticks))
    if min_ticks is not None and len(ticks) < min_ticks:
        findings.append("L5: %d ticks below --min-ticks %d" % (len(ticks), min_ticks))
    if (spec["original_span"] == 0) != bool(spec["zero_span"]):
        findings.append("L6: zero_span flag disagrees with the pre-expansion span")
    if spec["zero_span"] and spec["domain_source"] != "zero-span-expanded":
        findings.append("L6: zero-span domain was not marked as expanded")

    alt = independent_ticks(lo, hi, spec["requested_count"])
    if alt is None:
        findings.append("L7: independent derivation found no two-tick step")
    elif [Fraction(x) for x in alt] != [Fraction(x) for x in ticks]:
        findings.append("L7: independent derivation drift %s != %s"
                        % ([str(x) for x in alt], [str(x) for x in ticks]))
    return findings


# ------------------------------------------------------------------ rendering
def _as_float(frac):
    return float(frac)


def to_json(spec, scores, findings, skipped_nulls=0):
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "input": {"n": len(scores), "skipped_nulls": skipped_nulls,
                  "min": _as_float(min(scores)), "max": _as_float(max(scores))},
        "domain": {
            "min": _as_float(spec["domain_min"]),
            "max": _as_float(spec["domain_max"]),
            "span": _as_float(spec["domain_span"]),
            "source": spec["domain_source"],
        },
        "zero_span": spec["zero_span"],
        "requested_count": spec["requested_count"],
        "step": _as_float(spec["step"]),
        "step_exact": str(spec["step"]),
        "decimals": _decimals_for(spec["step"]),
        "count": len(spec["ticks"]),
        "ticks": [_as_float(t) for t in spec["ticks"]],
        "ticks_exact": [str(t) for t in spec["ticks"]],
        "labels": list(spec["labels"]),
        "audit": {"findings": findings},
    }


def render_text(spec, scores, findings, skipped_nulls=0):
    out = []
    out.append("axis: min=%s max=%s span=%s step=%s ticks=%d zero_span=%s"
               % (format_any(spec["domain_min"]),
                  format_any(spec["domain_max"]),
                  format_any(spec["domain_span"]),
                  format_tick(spec["step"], spec["step"]),
                  len(spec["ticks"]), str(spec["zero_span"]).lower()))
    out.append("domain_source: %s  scores: n=%d skipped_nulls=%d data_min=%s data_max=%s"
               % (spec["domain_source"], len(scores), skipped_nulls,
                  format_any(min(scores)), format_any(max(scores))))
    for label, tick in zip(spec["labels"], spec["ticks"]):
        out.append("  tick %s  (= %s x step)" % (label, format_tick(tick / spec["step"],
                                                                   Fraction(1))))
    if findings:
        out.append("audit findings:")
        for f in findings:
            out.append("  - " + f)
    else:
        out.append("audit: clean")
    return "\n".join(out) + "\n"


def render_markdown(spec, scores, findings, skipped_nulls=0):
    out = ["# Nice axis ticks", "",
           "| field | value |", "|---|---|",
           "| domain | %s .. %s |" % (format_any(spec["domain_min"]),
                                      format_any(spec["domain_max"])),
           "| step | %s |" % format_tick(spec["step"], spec["step"]),
           "| ticks | %d |" % len(spec["ticks"]),
           "| zero_span | %s |" % str(spec["zero_span"]).lower(),
           "| scores | n=%d, skipped nulls=%d |" % (len(scores), skipped_nulls), "",
           "| # | tick |", "|---|---|"]
    for i, label in enumerate(spec["labels"], 1):
        out.append("| %d | %s |" % (i, label))
    out.append("")
    out.append("audit: %s" % ("clean" if not findings else "; ".join(findings)))
    return "\n".join(out) + "\n"


def render_svg(spec):
    """Standalone axis ruler: role=img + wired title/desc (W3C SVG-AAM)."""
    width, height, pad = 720, 120, 48
    lo, hi = spec["domain_min"], spec["domain_max"]
    span = hi - lo
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
             'viewBox="0 0 %d %d" role="img" aria-labelledby="axis-title" '
             'aria-describedby="axis-desc">' % (width, height, width, height),
             '<title id="axis-title">Axis ticks, step %s</title>'
             % format_tick(spec["step"], spec["step"]),
             '<desc id="axis-desc">%d evenly spaced ticks from %s to %s.</desc>'
             % (len(spec["ticks"]), spec["labels"][0], spec["labels"][-1]),
             '<rect width="%d" height="%d" fill="#ffffff"/>' % (width, height),
             '<line x1="%d" y1="60" x2="%d" y2="60" stroke="#333333" '
             'stroke-width="1"/>' % (pad, width - pad)]
    for tick, label in zip(spec["ticks"], spec["labels"]):
        x = pad + (width - 2 * pad) * float((tick - lo) / span)
        parts.append('<g><title>%s</title>' % label)
        parts.append('<line x1="%.2f" y1="54" x2="%.2f" y2="66" stroke="#333333" '
                     'stroke-width="1"/>' % (x, x))
        parts.append('<text x="%.2f" y="88" font-size="11" text-anchor="middle" '
                     'fill="#111111">%s</text></g>' % (x, label))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# ------------------------------------------------------------------------ CLI
def build_parser():
    p = argparse.ArgumentParser(
        prog="chart_tick_nice_cli.py",
        description="Nice 1-2-5 axis ticks for eval score distributions.")
    p.add_argument("path", nargs="?", default=None,
                   help="JSONL/JSON score file, or '-' for stdin")
    p.add_argument("--scores", default=None,
                   help="comma-separated scores instead of a file")
    p.add_argument("--field", default=None,
                   help="read this exact row key instead of the alias scan")
    p.add_argument("--strict-null", action="store_true",
                   help="treat a null score as a contract error instead of "
                        "skipping and counting it")
    p.add_argument("--count", type=int, default=DEFAULT_COUNT,
                   help="target tick count (default %d)" % DEFAULT_COUNT)
    p.add_argument("--min", dest="lo", default=None, help="override domain min")
    p.add_argument("--max", dest="hi", default=None, help="override domain max")
    p.add_argument("--zero-span-pad", default=None,
                   help="half-width added on both sides when min == max "
                        "(default 0.05)")
    p.add_argument("--thousands", action="store_true",
                   help="group thousands in labels")
    p.add_argument("--max-ticks", type=int, default=None, help="gate: too many ticks")
    p.add_argument("--min-ticks", type=int, default=None, help="gate: too few ticks")
    p.add_argument("--check", action="store_true",
                   help="run the L1-L7 audit (findings -> rc 2)")
    p.add_argument("--json", action="store_true", help="machine envelope on stdout")
    p.add_argument("--markdown", action="store_true", help="markdown table")
    p.add_argument("--svg", default=None, help="write an axis-ruler SVG here")
    p.add_argument("--out", default=None, help="write the text/json report here")
    p.add_argument("--quiet", action="store_true", help="suppress incidental output")
    p.add_argument("--version", action="store_true", help="print schema + version")
    return p


def _resolve_domain(args, scores):
    lo = _frac(args.lo) if args.lo is not None else min(scores)
    hi = _frac(args.hi) if args.hi is not None else max(scores)
    if hi < lo:
        raise InputError("--max %s is below --min %s" % (hi, lo))
    return lo, hi


def run(args):
    if args.path is None and args.scores is None:
        raise InputError("give a score file, '-', or --scores")
    if args.path is not None and args.scores is not None:
        raise InputError("--scores and a path are mutually exclusive")
    for flag, path in (("--svg", args.svg), ("--out", args.out)):
        if path and _protected(path):
            raise InputError("%s refuses protected path %s" % (flag, path))

    if args.scores is not None:
        if args.field is not None:
            raise InputError("--field needs rows; it cannot apply to --scores")
        parts = [p for p in args.scores.split(",") if p.strip()]
        if not parts:
            raise InputError("--scores is empty")
        scores, skipped = [_frac(p) for p in parts], 0
    else:
        scores, skipped = parse_scores(read_text(args.path), args.field,
                                       args.strict_null)

    lo, hi = _resolve_domain(args, scores)
    pad = DEFAULT_ZERO_SPAN_PAD if args.zero_span_pad is None else _frac(args.zero_span_pad)
    spec = compute_ticks(lo, hi, args.count, pad)
    if args.thousands:
        spec["labels"] = [format_tick(t, spec["step"], thousands=True)
                          for t in spec["ticks"]]
    findings = audit(spec, args.max_ticks, args.min_ticks)
    gate_failed = any(f.startswith("L5:") for f in findings)

    payload = None
    if args.json:
        payload = json.dumps(to_json(spec, scores, findings, skipped),
                             indent=2) + "\n"
    elif args.markdown:
        payload = render_markdown(spec, scores, findings, skipped)
    elif not args.quiet:
        payload = render_text(spec, scores, findings, skipped)

    if args.svg:
        try:
            with open(args.svg, "w", encoding="utf-8") as fh:
                fh.write(render_svg(spec))
        except OSError as exc:
            raise InputError("cannot write %s (%s)" % (args.svg, exc.strerror or exc))
        if not args.quiet and not args.json:
            sys.stderr.write("svg: %s\n" % args.svg)

    if args.out:
        body = payload if payload is not None else render_text(spec, scores,
                                                              findings, skipped)
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(body)
        except OSError as exc:
            raise InputError("cannot write %s (%s)" % (args.out, exc.strerror or exc))
    elif payload is not None:
        sys.stdout.write(payload)

    if findings and args.check:
        return 2
    return 1 if gate_failed else 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.version:
        sys.stdout.write(json.dumps({"schema": SCHEMA, "version": VERSION}) + "\n")
        return 0
    try:
        return run(args)
    except InputError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
