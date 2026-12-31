#!/usr/bin/env python3
"""pareto_svg.py — LLM eval-cost vs accuracy Pareto frontier SVG chart CLI.

Wave-301 et6 l7 repo hygiene (HARD PIVOT deliverable): pure-Python stdlib
(json/argparse), zero deps, read-only on the input — renders an ACCESSIBLE
DARK-THEME Pareto frontier SVG from a synthetic model benchmark JSON
({"models": [{model, cost_usd_per_mtok, accuracy_pct}, ...]}). Research
anchor: en.wikipedia.org/wiki/Pareto_principle (search_hub --mode web,
2026-12-21).

Laws (pinned by test_pareto_svg.py):
  * dominance law — A dominates B iff cost_A <= cost_B and acc_A >= acc_B
    with at least one strict; frontier = all non-dominated points ordered
    (cost asc, name asc for ties). IDENTICAL duplicates never dominate
    each other → both stay on the frontier (simple documented law).
  * record validation — top level must be an object with a "models" list;
    every record needs model/cost_usd_per_mtok/accuracy_pct, numeric
    (bool rejected), cost >= 0; any break → rc 1 + stderr message.
  * dark-theme law — bg rect #101418 (width/height 100%), text #e5e7eb,
    frontier accent #4ade80, dominated muted #94a3b8.
  * accessibility law — root <title> (default "Pareto frontier: eval cost
    vs accuracy — N models" or --title override), role="img", aria-label,
    per-point <title> "NAME: $C/Mtok, A% acc" (floats via %g).
  * axis law — exactly 5 x-ticks + 5 y-ticks (class="tick", x-block first
    in document order), labels ascending, span padded 5% each side
    (degenerate range → ±0.5 pad, span 1.0); axis titles "cost (USD / 1M
    tokens)" and "accuracy (%)".
  * coordinate law — cx maps cost ascending (left→right), cy maps accuracy
    INVERTED (higher accuracy = smaller cy); fixed margins ML/MT/MB/MR.
  * size law — default 800x500 viewBox + width/height; --width/--height
    override all three.
  * determinism — same input → byte-identical SVG.
  * rc law — 0 rendered / 1 usage-IO-validation / 2 empty models list
    (axes-only chart + "no models" text still emitted).
  * --json payload {input, models, frontier, dominated}; --json suppresses
    the SVG-to-stdout dump (SVG goes to --out or nowhere).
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
DEFAULT_TITLE = "Pareto frontier: eval cost vs accuracy"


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
        for key in ("model", "cost_usd_per_mtok", "accuracy_pct"):
            if key not in rec:
                raise ValueError("record %d missing key %r" % (i, key))
        for key in ("cost_usd_per_mtok", "accuracy_pct"):
            v = rec[key]
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError("record %d key %r not numeric" % (i, key))
        if rec["cost_usd_per_mtok"] < 0:
            raise ValueError("record %d negative cost" % i)
        out.append({"name": str(rec["model"]),
                    "cost": float(rec["cost_usd_per_mtok"]),
                    "acc": float(rec["accuracy_pct"])})
    return out


def _dominates(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """True iff a dominates b (cost <=, acc >=, one strict)."""
    return (a["cost"] <= b["cost"] and a["acc"] >= b["acc"]
            and (a["cost"] < b["cost"] or a["acc"] > b["acc"]))


def pareto(records: List[Dict[str, Any]]) -> List[int]:
    """Indices of non-dominated records, ordered (cost asc, name asc)."""
    n = len(records)
    front = [i for i in range(n)
             if not any(_dominates(records[j], records[i])
                        for j in range(n) if j != i)]
    front.sort(key=lambda i: (records[i]["cost"], records[i]["name"]))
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
            "<title>%s: $%s/Mtok, %s%% acc</title></circle>"
            % (px(r["cost"]), py(r["acc"]), fill, _esc(r["name"]),
               "%g" % r["cost"], "%g" % r["acc"]))


def render(records: List[Dict[str, Any]], width: int = WIDTH,
           height: int = HEIGHT, title: str | None = None) -> str:
    """Build the dark-theme Pareto SVG string (deterministic)."""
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

    xlo, xhi = _span([r["cost"] for r in records])
    ylo, yhi = _span([r["acc"] for r in records])

    def px(cost: float) -> float:
        return ML + (cost - xlo) / (xhi - xlo) * plot_w

    def py(acc: float) -> float:
        return MT + plot_h - (acc - ylo) / (yhi - ylo) * plot_h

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
                     'font-size="11" text-anchor="middle">%.2f</text>'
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
                 'text-anchor="middle">cost (USD / 1M tokens)</text>'
                 % (ML + plot_w // 2, height - 8, TEXT))
    parts.append('<text x="14" y="%d" fill="%s" font-size="12" '
                 'text-anchor="middle" transform="rotate(-90 14 %d)">'
                 'accuracy (%%)</text>'
                 % (MT + plot_h // 2, TEXT, MT + plot_h // 2))
    # points — dominated (muted) first, frontier (accent) on top
    front = pareto(records)
    front_set = set(front)
    for i in range(len(records)):
        if i not in front_set:
            parts.append(_point_svg(records[i], px, py, DOMINATED))
    for i in front:
        parts.append(_point_svg(records[i], px, py, FRONTIER))
    # frontier polyline in cost-ascending order
    pts = " ".join("%.2f,%.2f" % (px(records[i]["cost"]),
                                  py(records[i]["acc"])) for i in front)
    parts.append('<polyline class="frontier" points="%s" fill="none" '
                 'stroke="%s" stroke-width="2.5"/>' % (pts, FRONTIER))
    # legend
    parts.append('<text x="%d" y="%d" fill="%s" font-size="11">'
                 "&#9632; frontier</text>" % (ML + 8, MT + 14, FRONTIER))
    parts.append('<text x="%d" y="%d" fill="%s" font-size="11">'
                 "&#9632; dominated</text>" % (ML + 90, MT + 14, DOMINATED))
    parts.append("</svg>")
    return "\n".join(parts)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="pareto_svg",
        description="Render an accessible dark-theme Pareto frontier SVG "
                    "(eval cost vs accuracy) from a synthetic model "
                    "benchmark JSON. rc 0/1/2.")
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
        print("pareto_svg: %s" % e, file=sys.stderr)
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
            print("pareto_svg: %s" % e, file=sys.stderr)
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