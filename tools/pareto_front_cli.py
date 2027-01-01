#!/usr/bin/env python3
"""Cost-vs-accuracy Pareto frontier for model checkpoints.

Input JSON/JSONL: {"name"|"id", "cost"|"cost_usd"|"price": number >= 0,
"accuracy"|"score": number in [0,1]}. A checkpoint is Pareto-optimal
(non-dominated) when no other has cost <= and accuracy >= with at
least one strict. Prints JSON summary; --svg PATH also writes an
accessible scatter plot with the frontier highlighted and joined.
Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse, html, json, math, sys
from pathlib import Path

SCHEMA = "l3-portfolio/pareto-front/v1"
NAME_KEYS = ("name", "id", "model", "checkpoint")
COST_KEYS = ("cost", "cost_usd", "price", "cost_per_1k", "usd_per_1k")
ACC_KEYS = ("accuracy", "score", "acc", "eval_accuracy")
W, H, ML, MR, MT, MB = 900, 520, 70, 20, 50, 70


class InputError(ValueError):
    pass


def _num(row, keys, where):
    for k in keys:
        if k in row and row[k] is not None:
            try:
                v = float(row[k])
            except (TypeError, ValueError):
                raise InputError(f"{where}: {k} not numeric: {row[k]!r}")
            if not math.isfinite(v):
                raise InputError(f"{where}: {k} not finite")
            return v
    raise InputError(f"{where}: missing one of {'/'.join(keys)}")


def ingest(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        rows = []
        for ln, line in enumerate(text.splitlines(), 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise InputError(f"line {ln}: bad JSON: {e}")
    else:
        rows = data.get("checkpoints", data.get("models", data.get("rows", data))) if isinstance(data, dict) else data
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise InputError("expected a non-empty array of checkpoint objects")
    out = []
    for i, r in enumerate(rows):
        name = next((r[k] for k in NAME_KEYS if isinstance(r.get(k), str) and r[k].strip()), f"checkpoint[{i}]")
        cost = _num(r, COST_KEYS, f"record {i}")
        acc = _num(r, ACC_KEYS, f"record {i}")
        if cost < 0:
            raise InputError(f"record {i}: cost must be >= 0")
        if not 0.0 <= acc <= 1.0:
            raise InputError(f"record {i}: accuracy must be in [0,1]")
        out.append({"name": name, "cost": cost, "accuracy": acc})
    return out


def frontier(points):
    """Annotate each point with dominated_by; return (annotated, frontier sorted by cost)."""
    annotated = []
    for i, p in enumerate(points):
        dominators = [q["name"] for j, q in enumerate(points) if j != i
                      and q["cost"] <= p["cost"] and q["accuracy"] >= p["accuracy"]
                      and (q["cost"] < p["cost"] or q["accuracy"] > p["accuracy"])]
        annotated.append({**p, "pareto": not dominators, "dominated_by": dominators})
    front = sorted((p for p in annotated if p["pareto"]), key=lambda p: (p["cost"], -p["accuracy"]))
    return annotated, front


def compute(points):
    annotated, front = frontier(points)
    return {"schema": SCHEMA, "n": len(points), "n_frontier": len(front),
            "frontier": front, "all": annotated}


def build_svg(result, title="Cost vs accuracy Pareto frontier"):
    pts = result["all"]
    lo_c, hi_c = min(p["cost"] for p in pts), max(p["cost"] for p in pts)
    lo_a, hi_a = min(p["accuracy"] for p in pts), max(p["accuracy"] for p in pts)
    if hi_c == lo_c:
        hi_c = lo_c + 1.0
    if hi_a == lo_a:
        hi_a = lo_a + 1.0
    pad_c, pad_a = (hi_c - lo_c) * 0.05, (hi_a - lo_a) * 0.05
    lo_c, hi_c, lo_a, hi_a = lo_c - pad_c, hi_c + pad_c, lo_a - pad_a, hi_a + pad_a
    plot_w, plot_h = W - ML - MR, H - MT - MB
    def x(c):
        return ML + plot_w * (c - lo_c) / (hi_c - lo_c)
    def y(a):
        return MT + plot_h * (1 - (a - lo_a) / (hi_a - lo_a))
    desc = (f"{result['n_frontier']} of {result['n']} checkpoints are Pareto-optimal: "
            + ", ".join(f"{p['name']} (cost {p['cost']:g}, accuracy {p['accuracy']:g})" for p in result["frontier"]) + ".")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'role="img" aria-labelledby="pf-title pf-desc">',
           f'<title id="pf-title">{html.escape(title)}</title>',
           f'<desc id="pf-desc">{html.escape(desc)}</desc>',
           f'<text x="{ML}" y="28" font-size="16" font-weight="bold">{html.escape(title)}</text>',
           f'<line x1="{ML}" y1="{MT}" x2="{ML}" y2="{MT + plot_h}" stroke="#333"/>',
           f'<line x1="{ML}" y1="{MT + plot_h}" x2="{W - MR}" y2="{MT + plot_h}" stroke="#333"/>',
           f'<text x="{ML + plot_w / 2}" y="{H - 12}" font-size="12" text-anchor="middle">Cost</text>',
           f'<text x="16" y="{MT + plot_h / 2}" font-size="12" text-anchor="middle" transform="rotate(-90 16 {MT + plot_h / 2})">Accuracy</text>']
    if len(result["frontier"]) >= 2:
        poly = " ".join(f"{x(p['cost']):.2f},{y(p['accuracy']):.2f}" for p in result["frontier"])
        out.append(f'<polyline points="{poly}" fill="none" stroke="#dc2626" stroke-width="2"/>')
    for p in pts:
        out.append(f'<circle cx="{x(p["cost"]):.2f}" cy="{y(p["accuracy"]):.2f}" r="6" '
                   f'fill="{"#dc2626" if p["pareto"] else "#94a3b8"}">'
                   f'<title>{html.escape(p["name"])}: cost {p["cost"]:g}, accuracy {p["accuracy"]:g}'
                   f'{" (Pareto-optimal)" if p["pareto"] else ""}</title></circle>')
        out.append(f'<text x="{x(p["cost"]) + 8:.2f}" y="{y(p["accuracy"]) - 6:.2f}" font-size="11">{html.escape(p["name"])}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON/JSONL file, or '-' for stdin")
    ap.add_argument("--svg", help="write SVG scatter plot here")
    ap.add_argument("--json", action="store_true", help="print JSON (default)")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        result = compute(ingest(text))
        svg = build_svg(result) if args.svg else None
    except (InputError, OSError) as e:
        print(f"pareto_front_cli: {e}", file=sys.stderr)
        return 2
    if args.svg:
        Path(args.svg).write_text(svg, encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
