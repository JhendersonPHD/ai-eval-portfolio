#!/usr/bin/env python3
"""runtime_accuracy_scatter.py — eval-suite runtime vs pass-rate Pareto SVG CLI.

Wave 91 (neon_1_ci_portfolio, 2026-12-21): pure-Python stdlib, zero deps,
read-only on the input — renders an ACCESSIBLE DARK-THEME SVG scatter of a
DISCLOSED SYNTHETIC model benchmark JSON
({"models": [{model, latency_ms, pass_rate_pct}, ...]}) with the Pareto
frontier polyline overlaid. Research anchor: llmcosthub.com/tools/pareto-
frontier/ (search_hub --mode web, 2026-12-21); sibling law template
tools/pareto_svg.py (wave-301 et6).

Laws (pinned by test_runtime_accuracy_scatter.py):
  * dominance law — A dominates B iff latency_A <= latency_B and
    pass_A >= pass_B with at least one strict; frontier = all non-dominated
    points ordered (latency asc, name asc for ties). IDENTICAL duplicates
    never dominate each other → both stay on the frontier (simple documented
    law, sibling parity).
  * record validation — top level must be an object with a "models" list;
    every record needs model/latency_ms/pass_rate_pct, numeric (bool
    rejected); latency_ms >= 0; pass_rate_pct within [0, 100] (the range
    law); any break → rc 1 + stderr message.
  * dark-theme law — bg rect #101418 (width/height 100%), text #e5e7eb,
    frontier accent #4ade80, dominated muted #94a3b8, grid #374151.
  * accessibility law — root <title> (default "Pareto frontier: runtime vs
    pass rate — N models" or --title override), role="img", aria-label,
    per-point <title> "NAME: L ms, P% pass" (floats via %g).
  * axis law — exactly 5 x-ticks + 5 y-ticks (class="tick", x-block first
    in document order), labels ascending, span padded 5% each side
    (degenerate range → ±0.5 pad, span 1.0); axis titles "latency (ms)"
    and "pass rate (%)".
  * coordinate law — cx maps latency ascending (left→right), cy maps pass
    rate INVERTED (higher pass rate = smaller cy); fixed margins.
  * pareto-line law — one <polyline class="frontier"> through the frontier
    points in latency-ascending order, fill="none", stroke #4ade80,
    stroke-width 2.5, stroke-linejoin="round" (MDN: sharp bends spike with
    the default miter join), drawn AFTER the point circles (on top);
    dominated (muted) circles render BEFORE frontier (accent) circles.
  * size law — default 800x500 viewBox + width/height; --width/--height
    override all three.
  * determinism — same input → byte-identical SVG.
  * rc law — 0 rendered / 1 usage-IO-validation / 2 empty models list
    (axes-only chart + "no models" text still emitted).
  * --json payload {input, models, frontier, dominated}; --json suppresses
    the SVG-to-stdout dump (SVG goes to --out or nowhere).

CLI::

    python3 tools/runtime_accuracy_scatter.py tools/runtime_accuracy_scatter_example.json --out runs/runtime-accuracy-scatter/chart.svg
    python3 tools/runtime_accuracy_scatter.py <input.json> --json
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict, List, Tuple

DARK_BG = "#101418"
TEXT = "#e5e7eb"
GRID = "#374151"
FRONTIER = "#4ade80"
DOMINATED = "#94a3b8"
WIDTH, HEIGHT = 800, 500
ML, MT, MB, MR = 64, 24, 48, 24
N_TICKS = 5
DEFAULT_TITLE = "Pareto frontier: runtime vs pass rate"


def load_records(path: str) -> List[Dict[str, Any]]:
    """Read + validate the benchmark JSON; ValueError on any law break."""
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict) or not isinstance(doc.get("models"), list):
        raise ValueError("top level must be an object with a 'models' list")
    out: List[Dict[str, Any]] = []
    for i, rec in enumerate(doc["models"]):
        if not isinstance(rec, dict):
            raise ValueError("record %d is not an object" % i)
        for key in ("model", "latency_ms", "pass_rate_pct"):
            if key not in rec:
                raise ValueError("record %d missing key %r" % (i, key))
        for key in ("latency_ms", "pass_rate_pct"):
            v = rec[key]
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError("record %d key %r not numeric" % (i, key))
        if rec["latency_ms"] < 0:
            raise ValueError("record %d negative latency" % i)
        if not (0 <= rec["pass_rate_pct"] <= 100):
            raise ValueError("record %d pass_rate_pct outside [0, 100]" % i)
        out.append({"name": str(rec["model"]),
                    "lat": float(rec["latency_ms"]),
                    "pass": float(rec["pass_rate_pct"])})
    return out


def _dominates(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """True iff a dominates b (latency <=, pass >=, one strict)."""
    return (a["lat"] <= b["lat"] and a["pass"] >= b["pass"]
            and (a["lat"] < b["lat"] or a["pass"] > b["pass"]))


def pareto(records: List[Dict[str, Any]]) -> List[int]:
    """Indices of non-dominated records, ordered (latency asc, name asc)."""
    n = len(records)
    front = [i for i in range(n)
             if not any(_dominates(records[j], records[i])
                        for j in range(n) if j != i)]
    front.sort(key=lambda i: (records[i]["lat"], records[i]["name"]))
    return front


def _esc(s: Any) -> str:
    """XML text/attribute escape (& first — order matters)."""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _span(vals: List[float]) -> Tuple[float, float]:
    """Axis span padded 5% each side; degenerate range → ±0.5, span 1.0."""
    lo, hi = min(vals), max(vals)
    r = hi - lo
    if r <= 0:
        lo, hi, r = lo - 0.5, hi + 0.5, 1.0
    return lo - 0.05 * r, hi + 0.05 * r


def _ticks(lo: float, hi: float) -> List[float]:
    """N_TICKS evenly spaced ascending tick values over [lo, hi]."""
    return [lo + (hi - lo) * i / (N_TICKS - 1) for i in range(N_TICKS)]


def _point_svg(r: Dict[str, Any], px: Any, py: Any, fill: str) -> str:
    """One data point: circle + accessible per-point <title>."""
    return ('<circle cx="%.2f" cy="%.2f" r="5" fill="%s">'
            "<title>%s: %s ms, %s%% pass</title></circle>"
            % (px(r["lat"]), py(r["pass"]), fill, _esc(r["name"]),
               "%g" % r["lat"], "%g" % r["pass"]))


def render(records: List[Dict[str, Any]], width: int = WIDTH,
           height: int = HEIGHT, title: str | None = None) -> str:
    """Build the dark-theme runtime-vs-pass-rate Pareto SVG (deterministic)."""
    plot_w = width - ML - MR
    plot_h = height - MT - MB
    parts: List[str] = []
    parts.append('<?xml version="1.0" encoding="UTF-8"?>')
    label = title or ("%s — %d models" % (DEFAULT_TITLE, len(records)))
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
        'width="%d" height="%d" role="img" aria-label="%s">'
        % (width, height, width, height, _esc(label)))
    parts.append("<title>%s</title>" % _esc(label))
    parts.append('<rect width="100%%" height="100%%" fill="%s"/>' % DARK_BG)
    if not records:
        parts.append('<text x="%d" y="%d" fill="%s" font-size="16" '
                     'text-anchor="middle">no models</text>'
                     % (width // 2, height // 2, TEXT))
        parts.append("</svg>")
        return "\n".join(parts)

    xlo, xhi = _span([r["lat"] for r in records])
    ylo, yhi = _span([r["pass"] for r in records])

    def px(lat: float) -> float:
        return ML + (lat - xlo) / (xhi - xlo) * plot_w

    def py(passed: float) -> float:
        return MT + plot_h - (passed - ylo) / (yhi - ylo) * plot_h

    # axis frame
    parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s"/>'
                 % (ML, MT + plot_h, ML + plot_w, MT + plot_h, GRID))
    parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s"/>'
                 % (ML, MT, ML, MT + plot_h, GRID))
    # ticks — x-block first, then y-block (document-order law)
    for t in _ticks(xlo, xhi):
        x = px(t)
        parts.append('<line x1="%.2f" y1="%d" x2="%.2f" y2="%d" '
                     'stroke="%s"/>' % (x, MT + plot_h, x,
                                        MT + plot_h + 5, GRID))
        parts.append('<text class="tick" x="%.2f" y="%d" fill="%s" '
                     'font-size="11" text-anchor="middle">%.1f</text>'
                     % (x, MT + plot_h + 18, TEXT, t))
    for t in _ticks(ylo, yhi):
        y = py(t)
        parts.append('<line x1="%d" y1="%.2f" x2="%d" y2="%.2f" '
                     'stroke="%s"/>' % (ML - 5, y, ML, y, GRID))
        parts.append('<text class="tick" x="%d" y="%.2f" fill="%s" '
                     'font-size="11" text-anchor="end">%.1f</text>'
                     % (ML - 8, y + 4, TEXT, t))
    # axis titles
    parts.append('<text x="%d" y="%d" fill="%s" font-size="12" '
                 'text-anchor="middle">latency (ms)</text>'
                 % (ML + plot_w // 2, height - 8, TEXT))
    parts.append('<text x="14" y="%d" fill="%s" font-size="12" '
                 'text-anchor="middle" transform="rotate(-90 14 %d)">'
                 'pass rate (%%)</text>'
                 % (MT + plot_h // 2, TEXT, MT + plot_h // 2))
    # points — dominated (muted) first, frontier (accent) on top
    front = pareto(records)
    front_set = set(front)
    for i in range(len(records)):
        if i not in front_set:
            parts.append(_point_svg(records[i], px, py, DOMINATED))
    for i in front:
        parts.append(_point_svg(records[i], px, py, FRONTIER))
    # pareto line: frontier polyline in latency-ascending order, on top
    pts = " ".join("%.2f,%.2f" % (px(records[i]["lat"]),
                                  py(records[i]["pass"])) for i in front)
    parts.append('<polyline class="frontier" points="%s" fill="none" '
                 'stroke="%s" stroke-width="2.5" '
                 'stroke-linejoin="round"/>' % (pts, FRONTIER))
    # legend
    parts.append('<text x="%d" y="%d" fill="%s" font-size="11">'
                 "&#9632; frontier</text>" % (ML + 8, MT + 14, FRONTIER))
    parts.append('<text x="%d" y="%d" fill="%s" font-size="11">'
                 "&#9632; dominated</text>" % (ML + 90, MT + 14, DOMINATED))
    parts.append("</svg>")
    return "\n".join(parts)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="runtime_accuracy_scatter",
        description="Render an accessible dark-theme SVG scatter "
                    "(latency vs pass rate) with the Pareto frontier line "
                    "from a synthetic model benchmark JSON. rc 0/1/2.")
    ap.add_argument("input", help='benchmark JSON {"models": [...]}')
    ap.add_argument("--out", help="write the SVG here (default: stdout)")
    ap.add_argument("--title", help="chart title override")
    ap.add_argument("--width", type=int, default=WIDTH,
                    help="SVG width px (default 800)")
    ap.add_argument("--height", type=int, default=HEIGHT,
                    help="SVG height px (default 500)")
    ap.add_argument("--json", action="store_true",
                    help="print the {input,models,frontier,dominated} "
                         "payload (suppresses the SVG stdout dump)")
    args = ap.parse_args(argv)

    try:
        records = load_records(args.input)
    except (OSError, ValueError) as e:
        print("runtime_accuracy_scatter: %s" % e, file=sys.stderr)
        return 1

    front = pareto(records)
    front_set = set(front)
    dominated = sorted(records[i]["name"]
                       for i in range(len(records)) if i not in front_set)
    svg = render(records, args.width, args.height, args.title)

    wrote = False
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(svg + "\n")
            wrote = True
        except OSError as e:
            print("runtime_accuracy_scatter: %s" % e, file=sys.stderr)
            return 1
    if args.json:
        print(json.dumps({"input": args.input, "models": len(records),
                          "frontier": [records[i]["name"] for i in front],
                          "dominated": dominated}, ensure_ascii=False))
    elif not wrote:
        print(svg)
    return 2 if not records else 0


if __name__ == "__main__":
    sys.exit(main())