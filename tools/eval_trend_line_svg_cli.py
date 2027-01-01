#!/usr/bin/env python3
"""eval_trend_line_svg_cli.py — benchmark score history -> accessible
multi-series trend-line SVG (schema l3-portfolio/eval-trend-line-svg/v1).

Benchmark history JSON/JSONL/stdin in, one deterministic axis-bearing SVG out:
every series (model / benchmark / metric) gets its own polyline over nice
1-2-5 ticks, DIRECT END LABELS, per-series DASH PATTERN + POINT MARKER in
addition to colour (Okabe-Ito), and a numeric <desc> that enumerates every
series' first/last/min/max, per the W3C complex-image guidance (a two-part
text alternative: short name + full numeric long description,
https://www.w3.org/WAI/tutorials/images/complex) and the SVG-AAM img-role
rules (https://www.w3.org/TR/svg-aam-1.0/, role="img" + aria-labelledby +
aria-describedby; WAI-ARIA requires an accessible name on img-role elements,
https://www.w3.org/TR/wai-aria-1.3/). The data.europa.eu visualisation guide
(https://data.europa.eu/apps/data-visualisation-guide/accessible-svg-and-aria)
pins the role/aria wiring; WCAG 1.4.1 means the trend NEVER reads from colour
alone (dash + marker + end label carry it).

Why this axis: svg_line_spark.py (W-sibling) is a single-series spark with no
axes; pass_rate_trend_sparkline_card_html.py takes a rigid 3-column CSV of one
metric; multi_turn_degradation_sparkline.py renders FIXED synthetic data;
eval_failure_trend_explorer.py emits an HTML explorer, not an SVG. Nothing in
tools/ turns a generic per-series benchmark HISTORY (runs x scores, any
metrics, mixed run sets) into a publication SVG that a site gate can verify:
the render embeds a gzip+base64 CENSUS comment of every plotted (run, value)
pair, and --check on a published chart re-reads the input and diffs the
census, so a chart that was rendered against last quarter's scores — or had a
point value edited in the markup — exits 2 instead of silently shipping.

Accepted inputs (auto-detected):
  1. {"title","axis_x","axis_y","note","better_is":1|-1,"series":[...]} object;
  2. a bare list of series {"name","points":[{"run","value"},...]};
  3. a bare list of records {"run","<series-field>","<value-field>"} reshaped
     by --records / auto-detect (grouped by series field, run order = first
     appearance);
  4. a bare list of point dicts for ONE implicit series (name = input stem);
  5. JSONL: one object per line; an {"audit"/"title"}/"series" line merges
     config; '#' comments and blank lines skipped.
Aliases — run: run|label|x|step|week|date|ts; value: value|score|y|val;
name: name|series|model|label; points: points|data|scores.

Laws (violation => exit 2):
  L1 input parses as JSON/JSONL in one of the accepted shapes;
  L2 series names are unique non-empty strings; <= --max-series (default 8);
  L3 each series has >= 1 point; runs unique within a series (an omitted run
     is filled as "p{k}" positionally); across series runs may differ — the
     shared run ORDER (first-appearance) is used, gaps simply break the line;
  L4 every value is a finite number (NaN/Infinity/strings rejected);
  L5 --out refuses protected archives (ZWork, Probate, koopa backup);
  L6 --ymin/--ymax, when given, are finite with ymin < ymax;
  L7 --check on a published chart: embedded census decodes, and every series
     matches the freshly-read input (missing/extra series or run, value
     drift) and the SVG root keeps role="img" + wired title/desc.
Gates (violation => exit 1, chart still rendered):
  --min-last V   every series' LAST value >= V;
  --max-drop P   no consecutive drop larger than P (direction honours
                 better_is: -1 means a RISE of P is the regression).
--json prints the machine envelope (exclusive with --markdown); --markdown
prints a per-series summary table; --demo DIR writes a passing demo input +
chart; --table embeds a visually-hidden HTML data table in a <foreignObject>;
--width/--height/--title/--note tune the render. Deterministic: no clock, no
RNG, no hostname, no network; pure stdlib. Exit 0 ok / 1 gate / 2 input.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import io
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/eval-trend-line-svg/v1"
CENSUS_SCHEMA = "l3-portfolio/eval-trend-line-census/v1"
CENSUS_RE = re.compile(
    r"<!--\s*census:v1:([A-Za-z0-9+/=]+)\s*-->")

RUN_ALIASES = ("run", "label", "x", "step", "week", "date", "ts")
VALUE_ALIASES = ("value", "score", "y", "val")
NAME_ALIASES = ("name", "series", "model", "label")
POINTS_ALIASES = ("points", "data", "scores")
TOP_KEYS = {"title", "axis_x", "axis_y", "note", "better_is", "series",
            "audit", "schema"}

# Okabe-Ito colour-blind-safe cycle — the same set W511's cvd_palette_chk audits.
OKABE_ITO = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00",
             "#56B4E9", "#803E75", "#C8565C")
DASHES = ("", "6 4", "2 3", "10 3 2 3", "6 3 2 3 2 3", "1 5")
MARKERS = ("circle", "square", "diamond", "triangle")

PROTECTED_PREFIXES = (
    "/home/jonathon/ZWork", "/home/jonathon/Probate", "koopa:/mnt/backup",
)

SVG_NS = "http://www.w3.org/2000/svg"


class InputError(Exception):
    """Contract violation: usage, unreadable, malformed, or protected path."""


def _esc(text):
    """XML-escape text nodes, quotes included."""
    return escape(str(text), {'"': "&quot;", "'": "&apos;"})


def _protected(path):
    ap = os.path.abspath(os.path.expanduser(path))
    return any(ap.startswith(p) for p in PROTECTED_PREFIXES) or path in PROTECTED_PREFIXES


def _pick(d, aliases, source):
    """First present alias key of d (in alias order); None if absent."""
    for a in aliases:
        if a in d:
            return d[a]
    return None


def _num(v, source):
    """Finite float or InputError. bools and strings are rejected."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise InputError("%s: value must be a number, got %r" % (source, v))
    f = float(v)
    if not math.isfinite(f):
        raise InputError("%s: value must be finite, got %r" % (source, v))
    return f


def load_text_stream(text, source):
    """Parse JSON document or JSONL stream (with '#' comments) into objects.

    Returns (objects, merge_names); merge_names is True only for a JSONL
    stream, where same-name lines intentionally MERGE into one series.
    '#' comments and blank lines are skipped. Raises InputError on any
    malformed unit.
    """
    text = text.strip()
    if not text:
        raise InputError("%s: empty input" % source)
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        objs = []
        for lineno, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                objs.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise InputError("%s:%d: bad JSONL line: %s" % (source, lineno, exc))
        if not objs:
            raise InputError("%s: no JSON objects found" % source)
        return objs, True
    if isinstance(obj, list):
        return (obj if obj else []), False
    return [obj], False


def _point_from_obj(o, source):
    """(run_or_None, value) from one point dict; InputError on bad value."""
    val = _pick(o, VALUE_ALIASES, source)
    if val is None:
        raise InputError("%s: point has no value key %s: %r" % (source, list(VALUE_ALIASES), o))
    run = _pick(o, RUN_ALIASES, source)
    if run is not None and not isinstance(run, str):
        run = str(run)
    return run, _num(val, source)


def _series_from_obj(o, source, default_name):
    """Normalise one series-ish object -> (name, [(run, value), ...])."""
    name = _pick(o, NAME_ALIASES, source)
    if name is None:
        name = default_name
    if not isinstance(name, str) or not name.strip():
        raise InputError("%s: series name must be a non-empty string, got %r" % (source, name))
    pts_raw = _pick(o, POINTS_ALIASES, source)
    if pts_raw is None:
        # bare point dict (no name, no points): a record for the implicit series
        run, val = _point_from_obj(o, source)
        return default_name, [(run, val)]
    if not isinstance(pts_raw, list) or not pts_raw:
        raise InputError("%s: series %r has empty/invalid points" % (source, name))
    pts = []
    for i, p in enumerate(pts_raw):
        src = "%s[%s].points[%d]" % (source, name, i)
        if isinstance(p, dict):
            pts.append(_point_from_obj(p, src))
        elif isinstance(p, (list, tuple)) and len(p) == 2:
            run = p[0] if p[0] is None or isinstance(p[0], str) else str(p[0])
            pts.append((run, _num(p[1], src)))
        else:
            pts.append((None, _num(p, src)))
    return name, pts


def _looks_like_records(objs, series_field, value_field, run_field):
    """True if a list of dicts is a flat run/series/value record stream."""
    if not objs or not isinstance(objs[0], dict):
        return False
    first = objs[0]
    if _pick(first, POINTS_ALIASES, "r") is not None:
        return False
    has_series = series_field in first or _pick(first, NAME_ALIASES, "r") is not None
    has_val = value_field in first or _pick(first, VALUE_ALIASES, "r") is not None
    has_run = run_field in first or _pick(first, RUN_ALIASES, "r") is not None
    return has_val and has_run and has_series


def _records_to_series(objs, series_field, value_field, run_field, source):
    """Group flat records by series_field, preserving first-appearance order."""
    order = []
    buckets = {}
    run_order = []
    for i, o in enumerate(objs):
        src = "%s[%d]" % (source, i)
        if not isinstance(o, dict):
            raise InputError("%s: record must be an object, got %r" % (src, o))
        val = _pick(o, (series_field,) + tuple(n for n in NAME_ALIASES if n != series_field), src)
        run = _pick(o, (run_field,) + tuple(n for n in RUN_ALIASES if n != run_field), src)
        v = _pick(o, (value_field,) + tuple(n for n in VALUE_ALIASES if n != value_field), src)
        if val is None:
            raise InputError("%s: record missing series field %r" % (src, series_field))
        if v is None:
            raise InputError("%s: record missing value field %r" % (src, value_field))
        name = str(val)
        run = str(run) if run is not None else "p%d" % (len(buckets.get(name, [])),)
        if run not in run_order:
            run_order.append(run)
        if name not in buckets:
            buckets[name] = []
            order.append(name)
        buckets[name].append((run, _num(v, src)))
    return [(n, buckets[n], True) for n in order]


def parse_input(text, source, series_field, value_field, run_field, stem,
                force_records=False):
    """Full input contract: -> dict {title, axis_x, axis_y, note, better_is,
    series:[{name, points:[(run, value)...]}]}. Raises InputError."""
    objs, merge_names = load_text_stream(text, source)
    cfg = {"title": None, "axis_x": None, "axis_y": None, "note": None,
           "better_is": 1}
    series = []  # list of [name, points]
    records = None

    if isinstance(objs, list) and objs and isinstance(objs[0], dict):
        only_records = force_records or _looks_like_records(
            objs, series_field, value_field, run_field)
        if only_records and len(objs) > 1:
            records = objs
        elif only_records and len(objs) == 1:
            # a single {"title","series":[...]} object arrived as [obj]
            objs = objs[0]

    if isinstance(objs, dict):
        objs = [objs]
    if records is not None:
        series = _records_to_series(records, series_field, value_field, run_field, source)
    else:
        for i, o in enumerate(objs):
            src = "%s[%d]" % (source, i)
            if not isinstance(o, dict):
                raise InputError("%s: expected object, got %r" % (src, o))
            if "series" in o or "title" in o or "audit" in o:
                for k in ("title", "axis_x", "axis_y", "note"):
                    if o.get(k) is not None:
                        cfg[k] = str(o[k])
                if o.get("better_is") in (1, -1, 1.0, -1.0):
                    cfg["better_is"] = int(o["better_is"])
                elif "better_is" in o:
                    raise InputError("%s: better_is must be 1 or -1" % src)
                if "series" in o:
                    sl = o["series"]
                    if not isinstance(sl, list) or not sl:
                        raise InputError("%s: series must be a non-empty list" % src)
                    for j, s in enumerate(sl):
                        if not isinstance(s, dict):
                            raise InputError("%s.series[%d]: expected object" % (src, j))
                        name, pts = _series_from_obj(s, src, stem or "series")
                        series.append([name, pts,
                                       _pick(s, NAME_ALIASES, src) is not None])
            else:
                name, pts = _series_from_obj(o, src, stem or "score")
                series.append([name, pts,
                               _pick(o, NAME_ALIASES, src) is not None])

    # L2: within a single JSON document, explicit duplicate names are an
    # error; in a JSONL stream, same-name lines intentionally merge.
    if not merge_names:
        seen = set()
        for name, _pts, explicit in series:
            if explicit:
                if name in seen:
                    raise InputError("%s: duplicate series names: %r" % (source, name))
                seen.add(name)
    # merge same-name series from multiple JSONL lines
    merged = {}
    order = []
    for name, pts, explicit in series:
        if name not in merged:
            merged[name] = []
            order.append(name)
        merged[name].extend(pts)
    out_series = []
    for name in order:
        runs_seen = {}
        pts = merged[name]
        filled = []
        for k, (run, v) in enumerate(pts):
            run = "p%d" % k if run is None else run
            if run in runs_seen:
                raise InputError("%s: duplicate run %r in series %r" % (source, run, name))
            runs_seen[run] = v
            filled.append((run, v))
        if not filled:
            raise InputError("%s: series %r has no points" % (source, name))
        out_series.append({"name": name, "points": filled})
    if not out_series:
        raise InputError("%s: no series found" % source)
    if cfg["title"] is None:
        cfg["title"] = stem or "Eval score trend"
    return {"title": cfg["title"], "axis_x": cfg["axis_x"], "axis_y": cfg["axis_y"],
            "note": cfg["note"], "better_is": cfg["better_is"], "series": out_series}


def check_contract(doc, max_series, ymin, ymax):
    """Post-parse laws L2/L3/L6; InputError on violation."""
    names = [s["name"] for s in doc["series"]]
    if len(names) != len(set(names)):
        raise InputError("duplicate series names: %s" % names)
    if len(names) > max_series:
        raise InputError("%d series exceeds --max-series %d" % (len(names), max_series))
    for s in doc["series"]:
        if not s["points"]:
            raise InputError("series %r has no points" % s["name"])
    if ymin is not None and ymax is not None and not (ymin < ymax):
        raise InputError("--ymin (%r) must be < --ymax (%r)" % (ymin, ymax))


def run_order(doc):
    """Shared x-axis run order: first-appearance across all series."""
    order = []
    for s in doc["series"]:
        for run, _ in s["points"]:
            if run not in order:
                order.append(run)
    return order


def nice_ticks(lo, hi, target=5):
    """1-2-5 nice ticks covering [lo, hi]; returns (ticks, new_lo, new_hi)."""
    if hi <= lo:
        hi = lo + 1.0
    raw = (hi - lo) / max(target - 1, 1)
    mag = 10.0 ** math.floor(math.log10(raw)) if raw > 0 else 1.0
    norm = raw / mag
    step = (1 if norm < 1.5 else 2 if norm < 3 else 5 if norm < 7 else 10) * mag
    new_lo = math.floor(lo / step) * step
    new_hi = math.ceil(hi / step) * step
    n = int(round((new_hi - new_lo) / step))
    ticks = [new_lo + i * step for i in range(n + 1)]
    return ticks, new_lo, new_hi


def _fmt(v):
    if abs(v) >= 1e6 or (0 < abs(v) < 1e-4):
        return "%.3g" % v
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return ("%.4f" % v).rstrip("0").rstrip(".")


def _census_encode(doc):
    """gzip+base64 census of every plotted (run, value) pair."""
    payload = {"schema": CENSUS_SCHEMA,
               "series": [{"name": s["name"],
                           "runs": [r for r, _ in s["points"]],
                           "values": [round(v, 6) for _, v in s["points"]]}
                          for s in doc["series"]]}
    blob = base64.b64encode(gzip.compress(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"),
        9, mtime=0)).decode("ascii")
    return blob


def _census_decode(svg_text):
    """Extract + decode the embedded census; InputError if absent/broken."""
    m = CENSUS_RE.search(svg_text)
    if not m:
        raise InputError("chart has no embedded census comment")
    try:
        payload = json.loads(gzip.decompress(base64.b64decode(m.group(1))).decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - any decode failure is drift
        raise InputError("embedded census unreadable: %s" % exc)
    if payload.get("schema") != CENSUS_SCHEMA:
        raise InputError("embedded census schema %r != %r" % (payload.get("schema"), CENSUS_SCHEMA))
    return payload


def series_style(idx):
    """Deterministic style per series index."""
    dash = DASHES[idx % len(DASHES)]
    marker = None if idx < 3 else MARKERS[(idx - 3) % len(MARKERS)]
    return {"color": OKABE_ITO[idx % len(OKABE_ITO)], "dash": dash, "marker": marker}


def _marker_path(kind, x, y, r=3.4):
    if kind == "square":
        return "M%.2f %.2f h%.2f v%.2f h%.2f Z" % (x - r, y - r, 2 * r, 2 * r, -2 * r)
    if kind == "diamond":
        return "M%.2f %.2f L%.2f %.2f L%.2f %.2f L%.2f %.2f Z" % (
            x, y - r * 1.2, x + r, y, x, y + r * 1.2, x - r, y)
    if kind == "triangle":
        return "M%.2f %.2f L%.2f %.2f L%.2f %.2f Z" % (
            x - r, y + r * 0.8, x + r, y + r * 0.8, x, y - r * 1.1)
    return "circle"


def render_svg(doc, order, width=860, height=480, table=False,
               ymin=None, ymax=None, baseline=None):
    """Deterministic publication SVG. Returns svg text."""
    pts_all = [v for s in doc["series"] for _, v in s["points"]]
    lo, hi = min(pts_all), max(pts_all)
    if baseline is not None:
        lo, hi = min(lo, baseline), max(hi, baseline)
    if ymin is not None:
        lo = ymin
    if ymax is not None:
        hi = ymax
    pad = (hi - lo) * 0.04 if hi > lo else 0.5
    ticks, ylo, yhi = nice_ticks(lo - pad, hi + pad)
    ml, mr, mt, mb = 64, 108, 20, 84
    pw, ph = width - ml - mr, height - mt - mb

    def X(i):
        if len(order) == 1:
            return ml + pw / 2.0
        return ml + pw * i / (len(order) - 1)

    def Y(v):
        return mt + ph * (1 - (v - ylo) / (yhi - ylo))

    n_x = max(1, min(len(order), pw // 110 or 1))
    x_idx = sorted({round(i * (len(order) - 1) / max(n_x - 1, 1)) for i in range(n_x)})

    title = doc["title"] or "Eval score trend"
    desc_parts = []
    for s in doc["series"]:
        vals = [v for _, v in s["points"]]
        desc_parts.append("%s: %d runs, first %s, last %s, min %s, max %s" % (
            s["name"], len(vals), _fmt(vals[0]), _fmt(vals[-1]),
            _fmt(min(vals)), _fmt(max(vals))))
    desc = ("; ".join(desc_parts) + (". " + doc["note"] if doc.get("note") else ""))

    out = io.StringIO()
    out.write('<?xml version="1.0" encoding="UTF-8"?>\n')
    out.write('<svg xmlns="%s" width="%d" height="%d" viewBox="0 0 %d %d" '
              'role="img" aria-labelledby="tl" aria-describedby="ds">\n'
              % (SVG_NS, width, height, width, height))
    out.write('<title id="tl">%s</title>\n' % _esc(title))
    out.write('<desc id="ds">%s</desc>\n' % _esc(desc))
    out.write('<g stroke="#d0d7de" stroke-width="1">\n')
    for t in ticks:
        out.write('  <line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f"/>\n'
                  % (ml, Y(t), ml + pw, Y(t)))
    out.write('</g>\n')
    # axes
    out.write('<g stroke="#57606a" stroke-width="1.5">'
              '<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f"/>'
              '<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f"/></g>\n'
              % (ml, mt, ml, mt + ph, ml, mt + ph, ml + pw, mt + ph))
    for t in ticks:
        out.write('<text x="%.2f" y="%.2f" text-anchor="end" font-size="12" '
                  'fill="#57606a" font-family="sans-serif">%s</text>\n'
                  % (ml - 8, Y(t) + 4, _esc(_fmt(t))))
    for i in x_idx:
        out.write('<text x="%.2f" y="%.2f" text-anchor="middle" font-size="12" '
                  'fill="#57606a" font-family="sans-serif">%s</text>\n'
                  % (X(i), mt + ph + 18, _esc(order[i])))
    if doc.get("axis_x"):
        out.write('<text x="%.2f" y="%.2f" text-anchor="middle" font-size="13" '
                  'fill="#24292f" font-family="sans-serif">%s</text>\n'
                  % (ml + pw / 2, mt + ph + 44, _esc(doc["axis_x"])))
    if doc.get("axis_y"):
        out.write('<text x="%.2f" y="%.2f" text-anchor="middle" font-size="13" '
                  'fill="#24292f" font-family="sans-serif" '
                  'transform="rotate(-90 %.2f %.2f)">%s</text>\n'
                  % (18, mt + ph / 2, 18, mt + ph / 2, _esc(doc["axis_y"])))
    if baseline is not None:
        out.write('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#57606a" '
                  'stroke-width="1.5" stroke-dasharray="4 4"/>\n'
                  '<text x="%.2f" y="%.2f" font-size="11" fill="#57606a" '
                  'font-family="sans-serif">baseline %s</text>\n'
                  % (ml, Y(baseline), ml + pw, Y(baseline), ml + 4, Y(baseline) - 5,
                     _esc(_fmt(baseline))))
    # series
    idx_of = {r: i for i, r in enumerate(order)}
    for si, s in enumerate(doc["series"]):
        st = series_style(si)
        coords = [(X(idx_of[r]), Y(v), r, v) for r, v in s["points"]]
        out.write('<g class="series" stroke="%s" fill="none" stroke-width="2.2"'
                  '%s>\n' % (st["color"], (' stroke-dasharray="%s"' % st["dash"]) if st["dash"] else ""))
        out.write('<title>%s</title>\n' % _esc(s["name"]))
        if len(coords) > 1:
            out.write('  <polyline points="%s"/>\n' % " ".join(
                "%.2f,%.2f" % (x, y) for x, y, _, _ in coords))
        for x, y, _, _v in coords:
            if st["marker"]:
                d = _marker_path(st["marker"], x, y)
                if d == "circle":
                    out.write('  <circle cx="%.2f" cy="%.2f" r="3.4" fill="%s" stroke="none"/>\n'
                              % (x, y, st["color"]))
                else:
                    out.write('  <path d="%s" fill="%s" stroke="none"/>\n' % (d, st["color"]))
            else:
                out.write('  <circle cx="%.2f" cy="%.2f" r="3.4" fill="%s" stroke="none"/>\n'
                          % (x, y, st["color"]))
        lx, ly = coords[-1][0], coords[-1][1]
        vals = [v for _, v in s["points"]]
        out.write('  <text x="%.2f" y="%.2f" font-size="12" fill="%s" '
                  'font-family="sans-serif" font-weight="bold">%s %s</text>\n'
                  % (lx + 8, ly + 4, st["color"], _esc(s["name"]), _esc(_fmt(vals[-1]))))
        out.write('</g>\n')
    # legend (colour swatch + dash sample + name + last value)
    ly0 = height - 24
    out.write('<g font-family="sans-serif" font-size="12">\n')
    lx = ml
    for si, s in enumerate(doc["series"]):
        st = series_style(si)
        vals = [v for _, v in s["points"]]
        out.write('  <line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" '
                  'stroke-width="2.5"%s/>\n'
                  % (lx, ly0, lx + 18, ly0, st["color"],
                     (' stroke-dasharray="%s"' % st["dash"]) if st["dash"] else ""))
        label = "%s %s" % (s["name"], _fmt(vals[-1]))
        out.write('  <text x="%.2f" y="%.2f" fill="#24292f">%s</text>\n'
                  % (lx + 23, ly0 + 4, _esc(label)))
        lx += 30 + 8 * len(label)
    out.write('</g>\n')
    if table:
        tables = [dict(s["points"]) for s in doc["series"]]
        rows = "".join(
            "<tr><th scope=\"row\">%s</th>%s</tr>" % (
                _esc(run),
                "".join("<td>%s</td>" % (_esc(_fmt(t[run])) if run in t else "")
                        for t in tables))
            for run in order)
        head = "".join("<th scope=\"col\">%s</th>" % _esc(s["name"]) for s in doc["series"])
        tbl = ('<table><caption>%s</caption><thead><tr><th scope="col">%s</th>%s</tr>'
               '</thead><tbody>%s</tbody></table>') % (
            _esc(title), _esc(doc.get("axis_x") or "run"), head, rows)
        out.write('<foreignObject x="%d" y="0" width="0" height="0" aria-hidden="true">'
                  '<div xmlns="http://www.w3.org/1999/xhtml">%s</div></foreignObject>\n'
                  % (width, tbl))
    blob = _census_encode(doc)
    out.write('<!-- census:v1:%s -->\n' % blob)
    out.write('</svg>\n')
    return out.getvalue()


def gates(doc, min_last, max_drop):
    """Gate law: returns list of violations (empty = pass)."""
    probs = []
    for s in doc["series"]:
        vals = [v for _, v in s["points"]]
        if min_last is not None and vals[-1] < min_last:
            probs.append("series %r last %s < --min-last %s" % (s["name"], _fmt(vals[-1]), _fmt(min_last)))
        if max_drop is not None:
            for (r0, v0), (r1, v1) in zip(s["points"], s["points"][1:]):
                delta = (v0 - v1) * doc["better_is"]
                if delta > max_drop:
                    probs.append("series %r drop %s between %r and %r exceeds --max-drop %s"
                                 % (s["name"], _fmt(delta), r0, r1, _fmt(max_drop)))
    return probs


def verify_chart(svg_text, doc):
    """L7: published chart vs freshly-parsed input + a11y structure."""
    problems = []
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as exc:
        return ["chart SVG is not well-formed: %s" % exc]
    if root.get("role") != "img":
        problems.append("root lost role=img")
    for a in ("aria-labelledby", "aria-describedby"):
        if not root.get(a):
            problems.append("root missing %s" % a)
    if root.find("{%s}title" % SVG_NS) is None:
        problems.append("missing wired <title>")
    if root.find("{%s}desc" % SVG_NS) is None:
        problems.append("missing wired <desc>")
    try:
        census = _census_decode(svg_text)
    except InputError as exc:
        problems.append(str(exc))
        return problems
    cs = {c["name"]: dict(zip(c["runs"], c["values"])) for c in census["series"]}
    if len(cs) != len(census["series"]):
        problems.append("census has duplicate series names")
    want = {s["name"]: {r: round(v, 6) for r, v in s["points"]} for s in doc["series"]}
    for name in want:
        if name not in cs:
            problems.append("series %r in input but not in chart census" % name)
            continue
        for run, v in want[name].items():
            if run not in cs[name]:
                problems.append("run %r of series %r missing from census" % (run, name))
            elif abs(cs[name][run] - v) > 1e-9:
                problems.append("series %r run %r: chart %s != input %s"
                                % (name, run, _fmt(cs[name][run]), _fmt(v)))
        for run in cs[name]:
            if run not in want[name]:
                problems.append("census run %r of series %r not in current input" % (run, name))
    for name in cs:
        if name not in want:
            problems.append("series %r in chart census but not in input" % name)
    return problems


def summarize(doc, order, gates_probs):
    """Machine envelope."""
    return {
        "schema": SCHEMA, "version": VERSION,
        "title": doc["title"], "axis_x": doc["axis_x"], "axis_y": doc["axis_y"],
        "better_is": doc["better_is"], "runs": order,
        "series": [{"name": s["name"], "n": len(s["points"]),
                    "runs": [r for r, _ in s["points"]],
                    "values": [v for _, v in s["points"]],
                    "first": s["points"][0][1], "last": s["points"][-1][1],
                    "min": min(v for _, v in s["points"]),
                    "max": max(v for _, v in s["points"]),
                    "style": series_style(i)}
                   for i, s in enumerate(doc["series"])],
        "gate_violations": gates_probs,
        "gate_ok": not gates_probs,
    }


def render_markdown(doc, order):
    lines = ["# %s" % doc["title"], ""]
    header = "| run | " + " | ".join(s["name"] for s in doc["series"]) + " |"
    lines.append(header)
    lines.append("|" + "---|" * (len(doc["series"]) + 1))
    for run in order:
        cells = []
        for s in doc["series"]:
            d = dict(s["points"])
            cells.append(_fmt(d[run]) if run in d else "")
        lines.append("| %s | %s |" % (run, " | ".join(cells)))
    return "\n".join(lines) + "\n"


DEMO_INPUT = {
    "title": "MMLU-style accuracy by eval run",
    "axis_x": "eval week",
    "axis_y": "accuracy",
    "note": "synthetic demo history for eval_trend_line_svg_cli",
    "better_is": 1,
    "series": [
        {"name": "model-A", "points": [
            {"run": "w1", "value": 0.61}, {"run": "w2", "value": 0.66},
            {"run": "w3", "value": 0.64}, {"run": "w4", "value": 0.71}]},
        {"name": "model-B", "points": [
            {"run": "w1", "value": 0.58}, {"run": "w2", "value": 0.60},
            {"run": "w3", "value": 0.69}, {"run": "w4", "value": 0.70}]},
    ],
}


def _read_source(path):
    if path == "-":
        return sys.stdin.read(), "stdin"
    if _protected(path):
        raise InputError("refusing to touch protected path: %s" % path)
    if not os.path.isfile(path):
        raise InputError("no such file: %s" % path)
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return fh.read(), path


def is_svg_chart(text):
    t = text.lstrip()
    return t.startswith("<svg") or t.startswith("<?xml") or t.startswith("<!-- census")


def run(argv=None):
    ap = argparse.ArgumentParser(
        prog="eval_trend_line_svg_cli.py",
        description="Benchmark score history JSON -> accessible multi-series "
                    "trend-line SVG with an embedded, checkable census.")
    ap.add_argument("input", nargs="?", help="history JSON/JSONL path, published .svg, or '-'")
    ap.add_argument("--out", help="write SVG here (default: stdout)")
    ap.add_argument("--title", help="override chart title")
    ap.add_argument("--note", help="methodology note appended to <desc>")
    ap.add_argument("--axis-x", dest="axis_x", help="x-axis title")
    ap.add_argument("--axis-y", dest="axis_y", help="y-axis title")
    ap.add_argument("--ymin", type=float, help="force y lower bound")
    ap.add_argument("--ymax", type=float, help="force y upper bound")
    ap.add_argument("--baseline", type=float, help="dashed reference line value")
    ap.add_argument("--width", type=int, default=860)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--max-series", type=int, default=8, dest="max_series")
    ap.add_argument("--records", action="store_true", help="force record-stream mode")
    ap.add_argument("--series-field", default="model", dest="series_field")
    ap.add_argument("--value-field", default="score", dest="value_field")
    ap.add_argument("--run-field", default="run", dest="run_field")
    ap.add_argument("--table", action="store_true",
                    help="embed an aria-hidden HTML data table (foreignObject)")
    ap.add_argument("--min-last", type=float, dest="min_last", metavar="V",
                    help="gate: rc1 if any series' last value < V")
    ap.add_argument("--max-drop", type=float, dest="max_drop", metavar="P",
                    help="gate: rc1 on consecutive regression worse than P")
    ap.add_argument("--json", action="store_true", help="machine envelope to stdout")
    ap.add_argument("--markdown", action="store_true", help="summary table to stdout")
    ap.add_argument("--check", action="store_true",
                    help="verify a published chart against current input; rc2 on drift")
    ap.add_argument("--demo", metavar="DIR", help="write demo input+chart into DIR")
    ap.add_argument("--version", action="version", version=SCHEMA + " " + VERSION)
    args = ap.parse_args(argv)
    if args.json and args.markdown:
        sys.stderr.write("error: --json and --markdown are exclusive\n")
        return 2
    if args.out and _protected(args.out):
        sys.stderr.write("error: refusing to touch protected path: %s\n" % args.out)
        return 2
    if args.demo:
        return demo(args.demo)
    if not args.input:
        sys.stderr.write("error: input file (or --demo DIR) required\n")
        return 2

    if args.width < 240 or args.height < 200:
        sys.stderr.write("error: --width >= 240 and --height >= 200 required\n")
        return 2
    chart_mode = False
    svg_on_disk = ""
    try:
        text, source = _read_source(args.input)
        stem = os.path.splitext(os.path.basename(args.input))[0] if args.input != "-" else "score"
        if args.records and is_svg_chart(text):
            sys.stderr.write("error: --records cannot apply to an SVG chart\n")
            return 2
        chart_mode = is_svg_chart(text) and not args.records
        if chart_mode:
            svg_on_disk = text
            stem_in = args.input[:-4] if args.input.endswith(".svg") else args.input
            fresh_path = stem_in + ".json"
            if not os.path.isfile(fresh_path):
                sys.stderr.write("error: chart input needs its history JSON next to it "
                                 "for --check (%s missing)\n" % fresh_path)
                return 2
            text, source = _read_source(fresh_path)
        doc = parse_input(text, source, args.series_field, args.value_field,
                          args.run_field, stem, force_records=args.records)
        if args.title:
            doc["title"] = args.title
        if args.note:
            doc["note"] = args.note
        if args.axis_x:
            doc["axis_x"] = args.axis_x
        if args.axis_y:
            doc["axis_y"] = args.axis_y
        check_contract(doc, args.max_series, args.ymin, args.ymax)
    except InputError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2

    if args.check and not chart_mode:
        sys.stderr.write("error: --check needs a published .svg chart, not raw history\n")
        return 2

    order = run_order(doc)

    if chart_mode and args.check:
        problems = verify_chart(svg_on_disk, doc)
        if problems:
            for p in problems:
                sys.stderr.write("check: %s\n" % p)
            return 2
        if not args.json:
            sys.stdout.write("chart check ok: census matches %d series / %d runs\n"
                             % (len(doc["series"]), len(order)))
        if args.json:
            env = summarize(doc, order, [])
            env["check_ok"] = True
            sys.stdout.write(json.dumps(env, indent=2) + "\n")
        return 0

    svg = render_svg(doc, order, width=args.width, height=args.height,
                     table=args.table, ymin=args.ymin, ymax=args.ymax,
                     baseline=args.baseline)
    gprobs = gates(doc, args.min_last, args.max_drop)

    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(svg)
        except OSError as exc:
            sys.stderr.write("error: cannot write %s: %s\n" % (args.out, exc))
            return 2
    elif not (args.json or args.markdown):
        sys.stdout.write(svg)

    if args.json:
        env = summarize(doc, order, gprobs)
        env["check_ok"] = None
        sys.stdout.write(json.dumps(env, indent=2) + "\n")
    elif args.markdown:
        sys.stdout.write(render_markdown(doc, order))

    if gprobs:
        for p in gprobs:
            sys.stderr.write("gate: %s\n" % p)
        return 1
    return 0


def demo(directory):
    """Write a passing demo input + rendered chart into DIR; rc 0/2."""
    if _protected(directory):
        sys.stderr.write("error: refusing to write into protected path: %s\n" % directory)
        return 2
    try:
        os.makedirs(directory, exist_ok=True)
        jpath = os.path.join(directory, "trend-chart.json")
        spath = os.path.join(directory, "trend-chart.svg")
        with open(jpath, "w", encoding="utf-8") as fh:
            json.dump(DEMO_INPUT, fh, indent=2)
            fh.write("\n")
        doc = parse_input(json.dumps(DEMO_INPUT), jpath, "model", "score", "run", "demo")
        svg = render_svg(doc, run_order(doc))
        with open(spath, "w", encoding="utf-8") as fh:
            fh.write(svg)
    except (InputError, OSError) as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    sys.stdout.write("demo written: %s %s\n" % (jpath, spath))
    return 0


if __name__ == "__main__":
    sys.exit(run())
