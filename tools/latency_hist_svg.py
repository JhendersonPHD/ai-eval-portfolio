#!/usr/bin/env python3
"""latency_hist_svg.py — accessible multi-series latency-histogram SVG emitter.

Stdlib-only, offline, deterministic (strict L2/L3 air-gap: no network, no
clock, no unseeded RNG, no reads beyond --input). Turns one or more RAW
latency sample lists (per model / per run config) into ONE dark-theme
grouped histogram SVG — schema `l3-portfolio/latency-hist-svg/v1`.

Collision map (why this exists instead of calling a neighbour):
  * tools/trace_latency_histogram_svg.py — ONE JSONL series only.
  * tools/latency_hist_cli.py            — JSONL percentiles + ASCII bars.
  * tools/latency_boxplot_svg.py         — per-series box plots, not histograms.
  * tools/svg_spark_chart.py (W479)      — inline bar SPARK of per-run values,
    not a distribution of samples.
Nothing in the repo bins N raw sample lists onto ONE shared bin grid — the
"model A vs B vs C: where does the mass sit, how fat is the tail" question.
W479 conventions are inherited deliberately: rc law, deterministic bytes,
role=img + full desc payload, docs/chart-palette-a11y.md as the colour law.

Input (JSON object, or a bare array of numbers = one series "latency"):
  {"name": "TTFT", "unit": "ms", "caption": "...",
   "series": [{"name": "model-a", "values": [120.5, 131]},
              {"name": "model-b", "values": [..], "color": "#E69F00"}]}

Laws
  L1 ONE shared bin grid so bars compare positionally. `--bins N` (default
     12, 1..60) equal-width over the global [min, max]; `--log2` pins edges
     to powers of two (stable across changing sample sets); `--edges
     "0,50,100"` pins exactly (takes precedence). Bins are right-open
     [lo, hi) with the global max closed into the last bin. Values outside
     PINNED edges are counted as outside_low/outside_high and excluded from
     bars — the desc always says so; silent dropping is forbidden.
  L2 InputError -> rc 3, one `ERROR:` line, NEVER a traceback: non-finite or
     negative samples, bool values, > --max-points (default 50000), empty
     series list, duplicate/blank series names, > --max-value, non-hex or
     below-3:1-contrast explicit colors (L5), --id outside
     [A-Za-z][A-Za-z0-9_-]*. A series with zero samples is a WARNING
     (stderr), renders as hairlines and its desc line reads "0 samples" —
     never silently dropped. --bins/--width/--height out of range -> rc 3.
  L3 stats per series: n, min, max, mean, and nearest-rank percentiles
     (`ceil(p/100*n)-1`, the scripts/latency_pareto.py convention) for
     50/95/99 by default; `--percentiles 50,90,99` replaces the set. Bar
     labels show count; when geometry gets dense (bar width < 16 px) counts
     move to per-bar <title> + the complete bin table in the desc — the
     numbers are NEVER only on the bars.
  L4 accessibility (W479 A1..A4, all mandatory): root `<svg xmlns role="img"
     viewBox width height aria-labelledby="{id}-t {id}-d">`; NON-EMPTY
     `<title>`/`<desc>` are the first two children; under role=img the child
     DOM is ignored by AT (w3.org/wiki/SVG_Accessibility/ARIA_roles_for_charts)
     so the desc carries EVERY number: per-series stats, the binning law,
     and the full per-bin count table in words. Every user string is
     escaped exactly once via xml.sax.saxutils.escape (incl. `"`).
     A5 never colour alone: each series gets hue + a fixed PATTERN channel
     (solid / diagonal / dots / cross / dashes by position) drawn on both
     bars and the legend swatch, plus direct-legend names.
  L5 palette: docs/chart-palette-a11y.md §4/§5 is normative. Auto colors are
     the documented Okabe-Ito safe clique `#E69F00 #56B4E9 #009E73 #F0E442
     #D55E00` in FIXED series order (§5 rule 4). More than 5 series needs
     explicit colors on the extras (§5 rule 2 says facet, this tool refuses
     silently-climbing hues). Explicit `color` must be #RRGGBB and clear
     WCAG 1.4.11 3:1 against the PANEL #141922 it sits on. Neutrals: TEXT
     #e9edf4, MUTED #8b98a9, GRID #242c38, PANEL #141922, BG #0f1319 (only
     painted with --opaque, same law as svg_spark_chart.py).
  L6 determinism: fixed attribute order, data floats %.5g, pixels %.1f;
     `--generate N --seed S` builds a deterministic two-component log-normal
     mixture IN-PROCESS (82% fast body median 180 ms + 18% slow tail median
     900 ms; mulberry32 + Box-Muller, never the global `random`), so an eval
     report renders without live models. Same input (or same N/seed) ->
     byte-identical SVG.
  L7 exit codes: 0 ok / 2 argparse / 3 InputError (incl. bad --id, out-of-
     range flags, and reading the input; one `ERROR:` line, NEVER a
     traceback) / 4 cannot write --output. stdout is the SVG unless --output
     or --quiet; --quiet SUPPRESSES the SVG and prints only the one-liner
     `HIST CLEAN rc=0 (...)` to stderr; --stats prints the JSON stats block
     to stderr and emits no SVG.

Usage
  python3 tools/latency_hist_svg.py --input runs.json --output hist.svg
  python3 tools/latency_hist_svg.py --generate 2400 --seed 7 | \
      python3 scripts/check_svg_contrast.py /dev/stdin ; true
  python3 tools/latency_hist_svg.py --input - --bins 15 --log2 --id ttft < s.json

References (retrieved 2026-12-31 via ops/research/search_hub.py; consulted
for the histogram binning law and the text-alternative shape):
  https://en.m.wikipedia.org/wiki/Histogram
  https://serc.carleton.edu/mathyouneed/geomajors/histograms/index.html
  https://www.w3.org/wiki/SVG_Accessibility/ARIA_roles_for_charts
  https://www.w3.org/WAI/standards-guidelines/wcag/
"""

import argparse
import hashlib
import json
import math
import re
import sys
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/latency-hist-svg/v1"
VERSION = "1.0.0"

DEFAULT_BINS = 12
MIN_BINS, MAX_BINS = 1, 60
DEFAULT_MAX_POINTS = 50000
DEFAULT_WIDTH, DEFAULT_HEIGHT = 800.0, 480.0
MIN_WIDTH, MAX_WIDTH, MIN_HEIGHT, MAX_HEIGHT = 240.0, 2000.0, 120.0, 1200.0
ML, MR, MT, MB = 70.0, 18.0, 56.0, 92.0   # margins
GRID_LINES = 5
HAIRLINE = 0.5
LABEL_MIN_BAR_PX = 16.0

TEXT = "#e9edf4"
MUTED = "#8b98a9"
GRID = "#242c38"
PANEL = "#141922"
BG = "#0f1319"

OKABE_ITO = ("#E69F00", "#56B4E9", "#009E73", "#F0E442", "#D55E00")
# docs/chart-palette-a11y.md §4: these five are the documented all-pairs
# safe clique (worst-case sim ΔE >= 5, min 3:1 vs page, #F0E442 14.31).
# §5 rule 2: > 5 series must facet, this tool refuses instead.
PATTERNS = ("solid", "diagonal", "dots", "cross", "dashes")
MIN_CONTRAST = 3.0                        # WCAG 1.4.11 non-text

_ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")
_HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}\Z")

DEFAULT_PERCENTILES = (50.0, 95.0, 99.0)


class InputError(ValueError):
    """Bad input / bad flags (rc 3)."""

# ---------------------------------------------------------------- numbers --

def fmt(v, sig=5):
    """Data/label formatting: %.5g, strip trailing .0, normalise exponent."""
    if v is None:
        return "n/a"
    s = "%.*g" % (sig, v)
    if s in ("-0", "-0.0"):
        s = "0"
    if "e" in s:
        m, _, exp = s.partition("e")
        if m.endswith(".0"):
            m = m[:-2]
        sign = "-" if exp.startswith("-") else "+"
        digits = exp.lstrip("+-").lstrip("0") or "0"
        s = m + "e" + sign + digits
    elif s.endswith(".0"):
        s = s[:-2]
    return s


def px(v):
    """Pixel formatting: one decimal, deterministic."""
    return "%.1f" % v


def esc(s):
    """Single-point XML escaping for text nodes AND double-quoted attrs."""
    return escape(str(s), {'"': "&quot;"})


# ------------------------------------------------------------- contrast ----

def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rel_lum(h):
    r, g, b = (_lin(x) for x in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = max(rel_lum(a), rel_lum(b)), min(rel_lum(a), rel_lum(b))
    return (hi + 0.05) / (lo + 0.05)


# ------------------------------------------------------------ generation ---

class _Mulberry32:
    """32-bit mulberry32; avoids global `random` so the stream is stable."""

    def __init__(self, seed):
        self.state = (int(seed) * 0x9E3779B1 + 0x6D2B79F5) & 0xFFFFFFFF

    def unit(self):
        s = (self.state + 0x6D2B79F5) & 0xFFFFFFFF
        self.state = s
        t = s ^ (s >> 15)
        t = (t * 0x2C1B3C6D) & 0xFFFFFFFF
        t ^= t >> 12
        t = (t * 0x297A2D39) & 0xFFFFFFFF
        t ^= t >> 15
        # keep strictly inside (0,1) so log() is safe
        return ((t & 0xFFFFFF) + 1) / 0x1000001


def generate_samples(n, seed):
    """Deterministic two-component log-normal mixture in ms: 82% fast body
    (median 180, sigma 0.35) + 18% slow-start tail (median 900, sigma 0.40).
    ~ p50 180 / p95 1.6-2.4k / mean ~310 depending on seed."""
    if n <= 0:
        raise InputError("--generate needs N > 0")
    rng = _Mulberry32(seed)
    out = []
    for _ in range(n):
        u1 = rng.unit()
        if u1 < 0.82:
            med, sigma = 180.0, 0.35
        else:
            med, sigma = 900.0, 0.40
        z = math.sqrt(-2.0 * math.log(rng.unit())) * math.cos(2.0 * math.pi * rng.unit())
        out.append(round(med * math.exp(sigma * z), 3))
    return out


# ------------------------------------------------------------- statistics --

def nearest_rank(sorted_vals, p):
    """Nearest-rank percentile, ceil(p/100*n)-1 (scripts/latency_pareto.py
    convention). None for empty input."""
    n = len(sorted_vals)
    if n == 0:
        return None
    i = int(math.ceil(p / 100.0 * n)) - 1
    return sorted_vals[min(max(i, 0), n - 1)]


def series_stats(vals, percentiles):
    s = sorted(vals)
    st = {"n": len(s),
          "min": s[0] if s else None,
          "max": s[-1] if s else None,
          "mean": (sum(s) / len(s)) if s else None}
    st["percentiles"] = [[p, nearest_rank(s, p)] for p in percentiles]
    return st


# ------------------------------------------------------------------ bins ---

def parse_edges_arg(text):
    try:
        edges = [float(t) for t in text.replace(" ", "").split(",") if t != ""]
    except ValueError:
        raise InputError("--edges must be comma-separated finite numbers, got %r" % text)
    if len(edges) < 2:
        raise InputError("--edges needs at least 2 numbers")
    for e in edges:
        if not math.isfinite(e):
            raise InputError("--edges must be finite")
    for i in range(1, len(edges)):
        if edges[i] <= edges[i - 1]:
            raise InputError("--edges must be strictly increasing: %r then %r"
                             % (edges[i - 1], edges[i]))
    return edges


def make_edges(all_vals, bins, log2, pinned):
    lo, hi = min(all_vals), max(all_vals)
    if pinned is not None:
        return parse_edges_arg(pinned)
    if hi == lo:                      # flat data: one synthetic bin around it
        pad = hi if hi > 0 else 1.0
        return [max(0.0, lo - pad / 2.0), hi + pad / 2.0]
    if log2:
        if lo <= 0:                    # a 0-sample needs a linear first cell
            edges = [0.0]
            pos = [v for v in all_vals if v > 0]
            k0 = int(math.floor(math.log2(min(pos))))
        else:
            edges = []
            k0 = int(math.floor(math.log2(lo)))
        k1 = int(math.ceil(math.log2(hi)))
        edges += [float(2 ** k) for k in range(k0, k1 + 1)]
        if lo < edges[0]:
            edges.insert(0, lo)
        if hi > edges[-1]:
            edges.append(hi)
        return edges
    width = (hi - lo) / bins
    return [lo + i * width for i in range(bins)] + [hi]


def bin_series(vals, edges, outside_low, outside_high):
    counts = [0] * (len(edges) - 1)
    lo, hi = edges[0], edges[-1]
    span = hi - lo
    if span <= 0:
        raise InputError("degenerate bin grid (all edges equal)")
    for v in vals:
        if v < lo:
            outside_low += 1
            continue
        if v > hi:
            outside_high += 1
            continue
        i = int((v - lo) / span * len(counts))
        counts[min(i, len(counts) - 1)] += 1   # hi closed into the last bin
    return counts, outside_low, outside_high


# ------------------------------------------------------------------ load ---

def _checked_number(x, where, max_value):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise InputError("%s: %r is not a number" % (where, x))
    v = float(x)
    if not math.isfinite(v):
        raise InputError("%s: value %r is not finite" % (where, x))
    if v < 0:
        raise InputError("%s: negative latency %s" % (where, fmt(v)))
    if max_value is not None and v > max_value:
        raise InputError("%s: value %s exceeds --max-value %s"
                         % (where, fmt(v), fmt(max_value)))
    return v


def load_document(obj, percentiles, max_value, max_points):
    """Validate + normalise to the internal dict; raises InputError per L2."""
    if isinstance(obj, list):
        obj = {"series": [{"name": "latency", "values": obj}]}
    if not isinstance(obj, dict):
        raise InputError("input must be a JSON object or array of numbers")
    raw_series = obj.get("series")
    if not isinstance(raw_series, list) or not raw_series:
        raise InputError("'series' must be a non-empty array")
    name = obj.get("name")
    if name is not None and not isinstance(name, str):
        raise InputError("'name' must be a string")
    unit = obj.get("unit", "ms")
    if not isinstance(unit, str) or not (1 <= len(unit) <= 16):
        raise InputError("'unit' must be a 1-16 char string")
    caption = obj.get("caption")
    if caption is not None and not isinstance(caption, str):
        raise InputError("'caption' must be a string")

    series, total, warnings = [], 0, []
    for i, s in enumerate(raw_series):
        if not isinstance(s, dict):
            raise InputError("series[%d] must be an object" % i)
        nm = s.get("name")
        if not isinstance(nm, str) or not nm.strip():
            raise InputError("series[%d]: 'name' must be a non-empty string" % i)
        if any(nm == x["name"] for x in series):
            raise InputError("duplicate series name %r" % nm)
        vals_raw = s.get("values", [])
        if not isinstance(vals_raw, list):
            raise InputError("series %r: 'values' must be an array" % nm)
        vals = [_checked_number(x, "series %r" % nm, max_value) for x in vals_raw]
        total += len(vals)
        color = s.get("color")
        if color is not None:
            if not isinstance(color, str) or not _HEX_RE.match(color):
                raise InputError("series %r: color must be #RRGGBB" % nm)
            c = contrast(color, PANEL)
            if c < MIN_CONTRAST:
                raise InputError("series %r: color %s contrast %.2f:1 vs panel %s "
                                 "fails WCAG 1.4.11 (%.1f:1 floor)"
                                 % (nm, color, c, PANEL, MIN_CONTRAST))
        if not vals:
            warnings.append("WARNING: series %r has 0 samples; rendered as hairlines" % nm)
        series.append({"name": nm, "values": vals, "color": color})
    if total == 0:
        raise InputError("no samples to plot (every series is empty)")
    if total > max_points:
        raise InputError("%d samples exceeds --max-points %d" % (total, max_points))
    return {"name": name, "unit": unit, "caption": caption,
            "series": series, "warnings": warnings, "percentiles": percentiles}


def assign_colors(series):
    """L5: explicit colors pass through; auto picks walk OKABE_ITO in fixed
    order; more than len(OKABE_ITO) auto hues -> refuse rather than reuse."""
    auto = 0
    out = []
    for s in series:
        if s["color"] is not None:
            out.append({**s, "pattern": PATTERNS[len(out) % len(PATTERNS)]})
            continue
        if auto >= len(OKABE_ITO):
            raise InputError(
                "more than %d uncolored series; docs/chart-palette-a11y.md §5 "
                "rule 2: facet or give explicit --colors" % len(OKABE_ITO))
        # pattern channel follows POSITION, never the auto-colour counter:
        # an explicit-colour series must not leave a second 'solid' behind.
        out.append({**s, "color": OKABE_ITO[auto],
                    "pattern": PATTERNS[len(out) % len(PATTERNS)]})
        auto += 1
    return out


# ------------------------------------------------------------- binning+stats

def build_chart(doc, bins, log2, pinned_edges, width, height, chart_id, title):
    series = doc["series"]
    all_vals = [v for s in series for v in s["values"]]
    if not all_vals:
        raise InputError("no samples to plot")
    edges = make_edges(all_vals, bins, log2, pinned_edges)
    rows = []
    for s in series:
        counts, olo, ohi = bin_series(s["values"], edges, 0, 0)
        rows.append({"name": s["name"], "color": s["color"], "pattern": s["pattern"],
                     "stats": series_stats(s["values"], doc["percentiles"]),
                     "counts": counts, "outside_low": olo, "outside_high": ohi})
    if max(max(r["counts"]) for r in rows) == 0:
        raise InputError("no values fall inside the bin grid — widen --edges "
                         "or drop --log2")
    mode = ("pinned" if pinned_edges is not None else
            "log2" if log2 else "equal-width")
    return {"edges": edges, "nbins": len(edges) - 1, "unit": doc["unit"],
            "caption": doc["caption"], "series": rows, "title": title,
            "id": chart_id, "width": width, "height": height,
            "percentiles": doc["percentiles"], "mode": mode}


# ----------------------------------------------------------------- render --

def _pattern_defs(chart):
    """One <pattern> per (series index) that needs a non-solid channel.
    Shape is keyed to POSITION, matching docs rule 4 fixed order."""
    out = []
    for i, r in enumerate(chart["series"]):
        p = r["pattern"]
        if p == "solid":
            continue
        pid = "%s-p%d" % (chart["id"], i)
        dark = "#%02x%02x%02x" % tuple(int(round(c * 0.35)) for c in rgb(r["color"]))
        if p == "diagonal":
            body = ('<path d="M0 6L6 0M-1 1L1 -1M5 7L7 5" stroke="%s" '
                    'stroke-width="1.4"/>' % dark)
            out.append('<pattern id="%s" patternUnits="userSpaceOnUse" width="6" '
                       'height="6">%s%s</pattern>'
                       % (pid, _pattern_bg(r["color"]), body))
        elif p == "dots":
            out.append('<pattern id="%s" patternUnits="userSpaceOnUse" width="7" '
                       'height="7">%s<circle cx="3.5" cy="3.5" r="1.7" fill="%s"/>'
                       '</pattern>' % (pid, _pattern_bg(r["color"]), dark))
        elif p == "cross":
            out.append('<pattern id="%s" patternUnits="userSpaceOnUse" width="8" '
                       'height="8">%s<path d="M0 8L8 0M0 0L8 8" stroke="%s" '
                       'stroke-width="1.2"/></pattern>'
                       % (pid, _pattern_bg(r["color"]), dark))
        elif p == "dashes":
            out.append('<pattern id="%s" patternUnits="userSpaceOnUse" width="8" '
                       'height="6">%s<path d="M0 3h8" stroke="%s" stroke-width="1.6"/>'
                       '</pattern>' % (pid, _pattern_bg(r["color"]), dark))
    return out


def _pattern_bg(h):
    return '<rect width="100%%" height="100%%" fill="%s" fill-opacity="0.25"/>' % h


def _stats_line(r):
    st = r["stats"]
    ps = ", ".join("p%s %s" % (fmt(p), fmt(v)) for p, v in st["percentiles"])
    return ("%s: %d samples, min %s, max %s, mean %s, %s"
            % (r["name"], st["n"], fmt(st["min"]), fmt(st["max"]),
               fmt(st["mean"]), ps))


def build_desc(chart):
    """Complete text alternative (L4). EVERY number on the chart appears in
    plain words here — under role=img the bars/DOM are invisible to AT.
    Returned UNESCAPED; escape happens once in render_svg."""
    u = chart["unit"]
    edges, nb = chart["edges"], chart["nbins"]
    parts = ["Latency histogram, %d series, %d bins spanning %s to %s %s."
             % (len(chart["series"]), nb, fmt(edges[0]), fmt(edges[-1]), u)]
    for r in chart["series"]:
        parts.append(_stats_line(r) + ".")
        cells = "; ".join("bin %d [%s,%s): %d"
                          % (k + 1, fmt(edges[k]), fmt(edges[k + 1]), r["counts"][k])
                          for k in range(nb))
        parts.append("%s bin counts: %s." % (r["name"], cells))
        extra = []
        if r["outside_low"]:
            extra.append("%d below %s" % (r["outside_low"], fmt(edges[0])))
        if r["outside_high"]:
            extra.append("%d above %s" % (r["outside_high"], fmt(edges[-1])))
        if extra:
            parts.append("%s excluded from bars: %s." % (r["name"], ", ".join(extra)))
    parts.append("Each series is identified by colour AND a fill pattern "
                 "(solid, diagonal, dots, cross or dashes) and named in the "
                 "legend, so shape alone is never the only channel.")
    return " ".join(parts)


def render_svg(chart):
    W, H = chart["width"], chart["height"]
    edges, nb = chart["edges"], chart["nbins"]
    series = chart["series"]
    cid = chart["id"]
    u = chart["unit"]
    x0, x1 = ML, W - MR
    y0, y1 = MT, H - MB
    pw, ph = x1 - x0, y1 - y0
    lo, hi = edges[0], edges[-1]

    ymax = max(max(r["counts"]) for r in series)
    bin_w = pw / nb
    group_gap = bin_w * 0.12
    bar_w = (bin_w - group_gap) / len(series)
    show_labels = bar_w >= LABEL_MIN_BAR_PX

    def x_of(v):
        return x0 + (v - lo) / (hi - lo) * pw

    def y_of(c):
        return y1 - (c / ymax) * ph

    a = ['<svg xmlns="http://www.w3.org/2000/svg" role="img" '
         'viewBox="0 0 %s %s" width="%s" height="%s" '
         'aria-labelledby="%s-t %s-d">' % (fmt(W), fmt(H), fmt(W), fmt(H), cid, cid)]
    a.append('<title id="%s-t">%s</title>' % (cid, esc(chart["title"])))
    a.append('<desc id="%s-d">%s</desc>' % (cid, esc(build_desc(chart))))

    defs = _pattern_defs(chart)
    if defs:
        a.append("<defs>%s</defs>" % "".join(defs))

    if chart.get("opaque"):
        a.append('<rect x="0" y="0" width="%s" height="%s" fill="%s"/>'
                 % (fmt(W), fmt(H), BG))
    a.append('<rect x="0" y="0" width="%s" height="%s" rx="8" fill="%s" stroke="%s" '
             'stroke-width="1"/>' % (fmt(W), fmt(H), PANEL, GRID))

    a.append('<text x="%s" y="26" fill="%s" font-family="sans-serif" font-size="17" '
             'font-weight="700">%s</text>' % (px(x0), TEXT, esc(chart["title"])))
    if chart["caption"]:
        a.append('<text x="%s" y="44" fill="%s" font-family="sans-serif" font-size="12">%s'
                 '</text>' % (px(x0), MUTED, esc(chart["caption"])))

    # gridlines + y count labels
    step = max(1, math.ceil(ymax / GRID_LINES))
    for c in range(0, ymax + 1, step):
        yy = y_of(c)
        a.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1"/>'
                 % (px(x0), px(yy), px(x1), px(yy), GRID))
        a.append('<text x="%s" y="%s" fill="%s" font-family="sans-serif" font-size="11" '
                 'text-anchor="end">%d</text>' % (px(x0 - 7), px(yy + 3.5), MUTED, c))

    # bars
    for b in range(nb):
        e0, e1 = edges[b], edges[b + 1]
        for si, r in enumerate(series):
            cnt = r["counts"][b]
            bx = x0 + b * bin_w + group_gap / 2 + si * bar_w
            fill_id = "%s-p%d" % (cid, si) if r["pattern"] != "solid" else None
            fill = fill_id or r["color"]
            if cnt == 0:
                a.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" opacity="0.25">'
                         '<title>%s, bin %d [%s,%s) %s: 0</title></rect>'
                         % (px(bx), px(y1 - HAIRLINE), px(bar_w), px(HAIRLINE), fill,
                            esc(r["name"]), b + 1, fmt(e0), fmt(e1), esc(u)))
                continue
            by = y_of(cnt)
            h = y1 - by
            a.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="%s" '
                     'stroke-width="0.8"><title>%s, bin %d [%s,%s) %s: count %d</title></rect>'
                     % (px(bx), px(by), px(bar_w), px(max(h, HAIRLINE)), fill, r["color"],
                        esc(r["name"]), b + 1, fmt(e0), fmt(e1), esc(u), cnt))
            if show_labels:
                a.append('<text x="%s" y="%s" fill="%s" font-family="sans-serif" '
                         'font-size="10" text-anchor="middle">%d</text>'
                         % (px(bx + bar_w / 2), px(by - 3), TEXT, cnt))

    # x axis: edges ticks every 2 bins
    tick_step = 2 if nb >= 8 else 1
    for k in range(0, nb + 1, tick_step):
        xx = x_of(edges[k])
        a.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1"/>'
                 % (px(xx), px(y1), px(xx), px(y1 + 4), MUTED))
        a.append('<text x="%s" y="%s" fill="%s" font-family="sans-serif" font-size="11" '
                 'text-anchor="middle">%s</text>' % (px(xx), px(y1 + 18), MUTED, fmt(edges[k])))
    a.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.5"/>'
             % (px(x0), px(y1), px(x1), px(y1), MUTED))
    a.append('<text x="%s" y="%s" fill="%s" font-family="sans-serif" font-size="12" '
             'text-anchor="middle">latency (%s) — %s</text>'
             % (px(x0 + pw / 2), px(y1 + 36), MUTED, esc(u),
                esc("counts, %s bins" % chart.get("mode", "equal-width"))))

    # legend row (swatch with pattern + direct name + stats)
    ly = y1 + 56
    col_w = pw / len(series)
    for si, r in enumerate(series):
        lx = x0 + si * col_w
        fill = ("%s-p%d" % (cid, si)) if r["pattern"] != "solid" else r["color"]
        a.append('<rect x="%s" y="%s" width="12" height="12" fill="%s" stroke="%s" '
                 'stroke-width="1"/>' % (px(lx), px(ly - 10), fill, r["color"]))
        a.append('<text x="%s" y="%s" fill="%s" font-family="sans-serif" font-size="11" '
                 'font-weight="700">%s</text>' % (px(lx + 17), px(ly), TEXT, esc(r["name"])))
        st = r["stats"]
        ptxt = " ".join("p%s=%s" % (fmt(p), fmt(v)) for p, v in st["percentiles"])
        a.append('<text x="%s" y="%s" fill="%s" font-family="sans-serif" font-size="10">'
                 'n=%d · %s · %s · %s</text>'
                 % (px(lx + 17), px(ly + 14), MUTED, st["n"],
                    esc("mean " + fmt(st["mean"])), esc(ptxt), esc(r["pattern"])))

    a.append("</svg>")
    return "\n".join(a)



# ------------------------------------------------------------------ stats --

def stats_payload(chart):
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "title": chart["title"],
        "unit": chart["unit"],
        "nbins": chart["nbins"],
        "bin_mode": chart.get("mode", "equal-width"),
        "edges": chart["edges"],
        "percentiles": chart["percentiles"],
        "series": [{
            "name": r["name"], "color": r["color"], "pattern": r["pattern"],
            "stats": r["stats"], "counts": r["counts"],
            "outside_low": r["outside_low"], "outside_high": r["outside_high"],
        } for r in chart["series"]],
    }


# -------------------------------------------------------------------- CLI --

def parse_percentiles(text):
    try:
        ps = [float(t) for t in text.replace(" ", "").split(",") if t != ""]
    except ValueError:
        raise InputError("--percentiles must be comma-separated numbers, got %r" % text)
    if not ps:
        raise InputError("--percentiles is empty")
    for p in ps:
        if not (0.0 < p < 100.0):
            raise InputError("--percentiles values must be in (0,100): %s" % fmt(p))
    return ps


def _read_json(path):
    try:
        if path == "-":
            return json.load(sys.stdin)
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        raise InputError("no such file: %s" % path)
    except json.JSONDecodeError as e:
        raise InputError("malformed JSON: %s (line %d)" % (e.msg, e.lineno))
    except OSError as e:
        raise InputError("cannot read %s: %s" % (path, e.strerror or e))


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="latency_hist_svg.py", description=__doc__.splitlines()[0])
    ap.add_argument("--input", default="-", help="JSON path or - for stdin")
    ap.add_argument("--output", help="write SVG here instead of stdout")
    ap.add_argument("--bins", type=int, default=DEFAULT_BINS,
                    help="equal-width bins (1..60, default 12)")
    ap.add_argument("--edges", help="pin edges: '0,50,100,200'")
    ap.add_argument("--log2", action="store_true", help="edges at powers of two")
    ap.add_argument("--width", type=float, default=DEFAULT_WIDTH)
    ap.add_argument("--height", type=float, default=DEFAULT_HEIGHT)
    ap.add_argument("--id", default="latency-hist", help="aria id namespace")
    ap.add_argument("--title", help="chart + accessible title")
    ap.add_argument("--unit", help="override the document unit")
    ap.add_argument("--percentiles", help="default 50,95,99")
    ap.add_argument("--max-points", type=int, default=DEFAULT_MAX_POINTS)
    ap.add_argument("--max-value", type=float)
    ap.add_argument("--opaque", action="store_true",
                    help="paint the page background behind the panel")
    ap.add_argument("--stats", action="store_true",
                    help="print the JSON stats block to stderr")
    ap.add_argument("--quiet", action="store_true",
                    help="one status line on stderr")
    ap.add_argument("--generate", type=int, default=0,
                    help="ignore --input; N synthetic samples (L6)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--version", action="version", version=VERSION)
    ap.add_argument("--schema", action="store_true", help="print schema id, exit 0")
    args = ap.parse_args(argv)

    if args.schema:
        print(SCHEMA)
        return 0

    try:
        if not _ID_RE.match(args.id):
            raise InputError("--id must match [A-Za-z][A-Za-z0-9_-]*, got %r" % args.id)
        if not (MIN_WIDTH <= args.width <= MAX_WIDTH):
            raise InputError("--width must be in [240, 2000]")
        if not (MIN_HEIGHT <= args.height <= MAX_HEIGHT):
            raise InputError("--height must be in [120, 1200]")
        if not (MIN_BINS <= args.bins <= MAX_BINS):
            raise InputError("--bins must be in [1, 60]")
        if args.edges is not None and args.log2:
            raise InputError("--edges and --log2 are mutually exclusive")
        percentiles = (parse_percentiles(args.percentiles) if args.percentiles
                       else list(DEFAULT_PERCENTILES))

        if args.generate:
            vals = generate_samples(args.generate, args.seed)
            doc_obj = {
                "name": "Synthetic latency benchmark",
                "unit": args.unit or "ms",
                "caption": "--generate %d --seed %d (deterministic log-normal "
                           "mixture: 82%% fast body + 18%% slow tail)"
                           % (args.generate, args.seed),
                "series": [{"name": "synthetic", "values": vals}],
            }
        else:
            doc_obj = _read_json(args.input)
        doc = load_document(doc_obj, percentiles, args.max_value, args.max_points)
        if args.unit:
            doc["unit"] = args.unit
        doc["series"] = assign_colors(doc["series"])
        title = args.title or doc["name"] or "Latency histogram"
        chart = build_chart(doc, args.bins, args.log2, args.edges,
                            args.width, args.height, args.id, title)
        chart["opaque"] = args.opaque
        svg = render_svg(chart)
    except InputError as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 3

    for w in doc["warnings"]:
        print(w, file=sys.stderr)

    if args.stats:
        print(json.dumps(stats_payload(chart), indent=2, sort_keys=True),
              file=sys.stderr)
        if args.quiet:
            print("HIST STATS rc=0", file=sys.stderr)
        return 0

    if args.output:
        try:
            with open(args.output, "w") as f:
                f.write(svg + "\n")
        except OSError as e:
            print("ERROR: cannot write %s: %s" % (args.output, e.strerror or e),
                  file=sys.stderr)
            return 4
        if args.quiet:
            print("HIST CLEAN rc=0 -> %s (%d bytes, sha256 %s)"
                  % (args.output, len(svg) + 1,
                     hashlib.sha256((svg + "\n").encode()).hexdigest()[:16]),
                  file=sys.stderr)
        return 0

    out = svg + "\n"
    if args.quiet:
        print("HIST CLEAN rc=0 (%d bytes, sha256 %s)"
              % (len(out), hashlib.sha256(out.encode()).hexdigest()[:16]),
              file=sys.stderr)
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
