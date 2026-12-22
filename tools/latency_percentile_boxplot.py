#!/usr/bin/env python3
"""latency_percentile_boxplot.py — wave 244 (wt4_cua_grounding_v2).

Pure-Python stdlib CLI: synthetic eval latency JSON (runs x p10/p25/p50/
p75/p90) -> standalone ACCESSIBLE dark-theme horizontal box-plot SVG
(<title>/<desc>, role=img, aria-labelledby, per-run <title>, clear ticks
with unit labels; zero CDN, zero external refs, strict L2/L3 air-gap).
Box = p25..p75, median line = p50, whiskers = p10..p90. Verdict gate:
fastest run's p50 <= max_p50 INCLUSIVE (default 500, CLI --max-p50).
Fastest-tie law: ties -> first in sorted id order. Deterministic: no
timestamps.

Schema: l3-portfolio/latency-percentile-boxplot/v1   (prefix lpb:)
rc: 0 PASS / 3 FAIL / 4 FAIL+--fail-on-verdict / 2 invalid or missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from html import escape as hesc

PREFIX = "lpb"
SCHEMA = "l3-portfolio/latency-percentile-boxplot/v1"

PCT_KEYS = ("p10", "p25", "p50", "p75", "p90")
DEFAULT_UNIT = "ms"
DEFAULT_MAX_P50 = 500.0

RC_PASS = 0
RC_FAIL = 3
RC_FAIL_FLAG = 4
RC_INVALID = 2

#: SVG geometry law (pinned): horizontal box plots, fixed margins.
SVG_W = 720.0
ML, MT, MR = 140.0, 70.0, 30.0
PLOT_W = SVG_W - ML - MR          # 550.0
ROW_H = 64.0
AXIS_H = 60.0


class LpbError(Exception):
    """Violation with a stable code (printed as '<code>: <message>')."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__("%s: %s" % (code, message))
        self.code = code


def x_of(v: float, vmax: float) -> float:
    """Law: value -> canvas px, rounded 1dp. Degenerate vmax<=0 -> ML."""
    if vmax <= 0.0:
        return round(ML, 1)
    return round(ML + (float(v) / vmax) * PLOT_W, 1)


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def parse_doc(doc) -> dict:
    """Validate the JSON document -> normalized run list."""
    if not isinstance(doc, dict):
        raise LpbError("bad_json",
                       "document must be an object, got %r" % (doc,))
    name = doc.get("name")
    if not isinstance(name, str) or not name.strip():
        raise LpbError("bad_name", "name must be a non-empty string")
    unit = doc.get("unit", DEFAULT_UNIT)
    if not isinstance(unit, str) or not unit.strip():
        raise LpbError("bad_unit",
                       "unit must be a non-empty string, got %r" % (unit,))
    raw_runs = doc.get("runs")
    if not isinstance(raw_runs, list) or not raw_runs:
        raise LpbError("bad_runs",
                       "runs must be a non-empty list, got %r" % (raw_runs,))
    runs = []
    seen = set()
    for r in raw_runs:
        if not isinstance(r, dict):
            raise LpbError("bad_run", "run must be an object, got %r" % (r,))
        rid = r.get("id")
        if not isinstance(rid, str) or not rid.strip():
            raise LpbError("bad_run_id",
                           "run id must be a non-empty string, got %r"
                           % (rid,))
        if rid in seen:
            raise LpbError("bad_run_id", "duplicate run id %r" % (rid,))
        seen.add(rid)
        p = r.get("percentiles")
        if not isinstance(p, dict):
            raise LpbError("bad_percentiles",
                           "percentiles must be an object, got %r" % (p,))
        vals = {}
        for k in PCT_KEYS:
            if k not in p:
                raise LpbError("bad_percentiles",
                               "percentiles missing %r" % (k,))
            v = p[k]
            if not _num(v) or v != v or v < 0.0:
                raise LpbError("bad_percentile_value",
                               "%s must be a number >= 0, got %r" % (k, v))
            vals[k] = float(v)
        if not (vals["p10"] <= vals["p25"] <= vals["p50"]
                <= vals["p75"] <= vals["p90"]):
            raise LpbError("bad_order",
                           "run %s breaks p10<=p25<=p50<=p75<=p90: %r"
                           % (rid, vals))
        runs.append({"id": rid, "percentiles": vals})
    return {"name": name, "unit": unit, "runs": runs}


def compute(norm: dict) -> dict:
    """Sorted runs + vmax + fastest-run law (ties -> sorted-id first)."""
    runs = sorted(norm["runs"], key=lambda r: r["id"])
    vmax = max(r["percentiles"]["p90"] for r in runs)
    fastest = None
    for r in runs:                     # sorted order -> tie law: first
        if fastest is None or r["percentiles"]["p50"] < fastest[1]:
            fastest = (r["id"], r["percentiles"]["p50"])
    return {"census": {"n_runs": len(runs)},
            "runs": runs,
            "vmax": vmax,
            "fastest_run": {"id": fastest[0], "p50": fastest[1]}}


_CSS_HEAD = ('<text x="%s" y="30" fill="#e6e6e6" font-size="16" '
             'font-family="system-ui, sans-serif">%s</text>'
             '<text x="%s" y="50" fill="#9aa0ae" font-size="12" '
             'font-family="system-ui, sans-serif">%s</text>')


def render_svg(env: dict, title: str | None = None) -> str:
    """Standalone accessible dark-theme horizontal box-plot SVG."""
    name = env["benchmark"]
    unit = env["unit"]
    n = env["census"]["n_runs"]
    vmax = env["vmax"]
    h = MT + n * ROW_H + AXIS_H
    t = title or ("Eval latency percentiles — %s" % name)
    eff = env["thresholds"]["max_p50"]
    vclass = "#9ece6a" if env["verdict"] == "PASS" else "#f7768e"

    summary = "; ".join(
        "%s p50=%s %s" % (r["id"], r["percentiles"]["p50"], unit)
        for r in env["runs"])
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" '
        'width="%s" height="%s" role="img" '
        'aria-labelledby="lpb-title lpb-desc">'
        % (_fmt(SVG_W), _fmt(h), _fmt(SVG_W), _fmt(h)),
        '<title id="lpb-title">%s</title>' % hesc(t),
        "<desc id=\"lpb-desc\">Horizontal box plots of p10/p25/p50/p75/p90 "
        "latency (%s) for %d runs: %s. Verdict %s: fastest p50 %s %s &lt;= "
        "max %s %s.</desc>" % (unit, n, hesc(summary), env["verdict"],
                               env["fastest_run"]["p50"], unit, eff, unit),
        '<rect x="0" y="0" width="%s" height="%s" fill="#11131a"></rect>'
        % (_fmt(SVG_W), _fmt(h)),
        _CSS_HEAD % (ML, hesc(name), ML,
                     hesc("box = p25..p75 · median = p50 · whiskers = "
                          "p10..p90 · %s" % unit)),
    ]

    # rows
    for i, r in enumerate(env["runs"]):
        p = r["percentiles"]
        yc = MT + i * ROW_H + ROW_H / 2.0
        ptitle = "run %s: %s" % (
            r["id"],
            " · ".join("%s=%s" % (k, p[k]) for k in PCT_KEYS) + " " + unit)
        row = ['<g><title>%s</title>' % hesc(ptitle)]
        row.append('<text x="%s" y="%s" fill="#c0caf5" font-size="13" '
                   'text-anchor="end" font-family="system-ui, '
                   'sans-serif">%s</text>' % (_fmt(ML - 8.0), _fmt(yc + 4.0),
                                              hesc(r["id"])))
        row.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#565f89" '
                   'stroke-width="2"></line>'
                   % (_fmt(x_of(p["p10"], vmax)), _fmt(yc),
                      _fmt(x_of(p["p90"], vmax)), _fmt(yc)))
        for v in (p["p10"], p["p90"]):
            row.append('<line x1="%s" y1="%s" x2="%s" y2="%s" '
                       'stroke="#565f89" stroke-width="2"></line>'
                       % (_fmt(x_of(v, vmax)), _fmt(yc - 8.0),
                          _fmt(x_of(v, vmax)), _fmt(yc + 8.0)))
        bx = x_of(p["p25"], vmax)
        bw = round(x_of(p["p75"], vmax) - bx, 1)
        row.append('<rect x="%s" y="%s" width="%s" height="28" '
                   'fill="#7aa2f7" fill-opacity="0.85" stroke="#11131a" '
                   'stroke-width="1"></rect>'
                   % (_fmt(bx), _fmt(yc - 14.0), _fmt(bw)))
        row.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#f7768e" '
                   'stroke-width="3"></line>'
                   % (_fmt(x_of(p["p50"], vmax)), _fmt(yc - 14.0),
                      _fmt(x_of(p["p50"], vmax)), _fmt(yc + 14.0)))
        row.append("</g>")
        parts.append("".join(row))

    # axis: baseline + 5 ticks at 0, vmax/4, vmax/2, 3vmax/4, vmax
    ay = MT + n * ROW_H + 10.0
    parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#2a2e3d" '
                 'stroke-width="1"></line>' % (_fmt(ML), _fmt(ay),
                                              _fmt(ML + PLOT_W), _fmt(ay)))
    for i in range(5):
        tv = vmax * i / 4.0
        tx = x_of(tv, vmax)
        parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" '
                     'stroke="#2a2e3d" stroke-width="1"></line>'
                     % (_fmt(tx), _fmt(ay), _fmt(tx), _fmt(ay + 6.0)))
        parts.append('<text x="%s" y="%s" fill="#9aa0ae" font-size="11" '
                     'text-anchor="middle" font-family="system-ui, '
                     'sans-serif">%s</text>'
                     % (_fmt(tx), _fmt(ay + 20.0), hesc("%.4g" % tv)))
    parts.append('<text x="%s" y="%s" fill="#9aa0ae" font-size="12" '
                 'text-anchor="middle" font-family="system-ui, '
                 'sans-serif">latency (%s)</text>'
                 % (_fmt(ML + PLOT_W / 2.0), _fmt(h - 10.0), hesc(unit)))
    parts.append('<text x="%s" y="%s" fill="%s" font-size="12" '
                 'font-family="system-ui, sans-serif">VERDICT: %s — fastest '
                 'p50 %s %s &lt;= max %s %s</text>'
                 % (ML, _fmt(h - 10.0), vclass, env["verdict"],
                    env["fastest_run"]["p50"], unit, eff, unit))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _fmt(v: float) -> str:
    """Law: geometry numbers render without trailing '.0' noise."""
    s = "%.1f" % v
    return s[:-2] if s.endswith(".0") else s


def run(text: str, name: str | None = None,
        max_p50: float | None = None) -> tuple:
    """(env, svg) for one JSON text. Raises LpbError on violations."""
    try:
        doc = json.loads(text)
    except ValueError:
        raise LpbError("bad_json", "input is not valid JSON") from None
    norm = parse_doc(doc)
    if max_p50 is None:
        eff = DEFAULT_MAX_P50
    else:
        eff = float(max_p50)
        if eff < 0.0:
            raise LpbError("bad_max_p50",
                           "max_p50 must be >= 0, got %r" % (eff,))
    nm = norm["name"] if name is None else name
    if not nm.strip():
        raise LpbError("bad_name", "benchmark name must be non-empty")
    core = compute(norm)
    env = {
        "schema": SCHEMA,
        "prefix": PREFIX,
        "benchmark": nm,
        "unit": norm["unit"],
        "thresholds": {"max_p50": eff},
        "verdict": "PASS" if core["fastest_run"]["p50"] <= eff else "FAIL",
        "census": core["census"],
        "runs": core["runs"],
        "vmax": core["vmax"],
        "fastest_run": core["fastest_run"],
    }
    svg = render_svg(env)
    env["svg_sha256"] = hashlib.sha256(svg.encode("utf-8")).hexdigest()
    return env, svg


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Eval latency-percentile box-plot SVG generator "
                    "(JSON -> SVG).")
    ap.add_argument("json_path", help="input latency JSON")
    ap.add_argument("--max-p50", type=float, default=None,
                    help="verdict gate (default %.0f)" % DEFAULT_MAX_P50)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 on FAIL")
    ap.add_argument("--name", default=None, help="benchmark name override")
    ap.add_argument("--out", default=None, help="write the SVG here")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of the SVG")
    a = ap.parse_args(argv)
    try:
        with open(a.json_path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        print("%s: cannot read %s" % (PREFIX, a.json_path), file=sys.stderr)
        return RC_INVALID
    try:
        env, svg = run(text, name=a.name, max_p50=a.max_p50)
    except LpbError as exc:
        print(exc, file=sys.stderr)
        return RC_INVALID
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(svg)
    if a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        sys.stdout.write(svg)
    if env["verdict"] == "FAIL":
        return RC_FAIL_FLAG if a.fail_on_verdict else RC_FAIL
    return RC_PASS


if __name__ == "__main__":
    sys.exit(main())
