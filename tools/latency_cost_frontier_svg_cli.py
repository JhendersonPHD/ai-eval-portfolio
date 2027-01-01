#!/usr/bin/env python3
"""Latency-cost Pareto frontier scatter SVG from model benchmark JSON.

Input JSON: a list of models, or {"models": [...]}. Each needs ``model``
(aliases name/system), ``latency_ms`` (aliases latency, p50_ms) and
``cost_per_1k`` (aliases cost, cost_per_1k_tokens, price_per_1k) — both
non-negative numbers. A model is Pareto-optimal (non-dominated) when no
other model is <= on both axes with at least one strict. Renders an
accessible inline SVG scatter (role=img, title/desc naming frontier models,
frontier polyline, per-point <title> labels, axis labels) or --json.
Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse, json, sys
from pathlib import Path
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/latency-cost-frontier/v1"
MODEL_ALIASES = ("model", "name", "system")
LAT_ALIASES = ("latency_ms", "latency", "p50_ms", "median_latency_ms")
COST_ALIASES = ("cost_per_1k", "cost", "cost_per_1k_tokens", "price_per_1k")


class InputError(ValueError):
    pass


def _num(v, where):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
        raise InputError(f"{where}: non-negative number required, got {v!r}")
    return float(v)


def load_models(data):
    if isinstance(data, dict) and isinstance(data.get("models"), list):
        rows = data["models"]
    elif isinstance(data, list):
        rows = data
    else:
        raise InputError("input must be a list of models or {models: [...]}")
    if not rows:
        raise InputError("no models")
    out = []
    for n, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            raise InputError(f"model {n}: object required")
        model = next((r[a] for a in MODEL_ALIASES if r.get(a)), None)
        if not isinstance(model, str) or not model.strip():
            raise InputError(f"model {n}: non-empty model required")
        lat = next((r[a] for a in LAT_ALIASES if a in r), None)
        cost = next((r[a] for a in COST_ALIASES if a in r), None)
        if lat is None or cost is None:
            raise InputError(f"{model}: latency and cost required")
        out.append({"model": model.strip(), "latency_ms": _num(lat, f"{model} latency"),
                    "cost_per_1k": _num(cost, f"{model} cost")})
    return out


def frontier(models):
    def dominated(m):
        return any(o is not m and o["latency_ms"] <= m["latency_ms"]
                   and o["cost_per_1k"] <= m["cost_per_1k"]
                   and (o["latency_ms"] < m["latency_ms"] or o["cost_per_1k"] < m["cost_per_1k"])
                   for o in models)
    front = sorted((m for m in models if not dominated(m)), key=lambda m: m["latency_ms"])
    return {"schema": SCHEMA, "n": len(models), "models": models,
            "frontier": front, "dominated": sorted(m["model"] for m in models if dominated(m))}


def render_svg(result, title="Latency-cost Pareto frontier"):
    width, height, margin = 800, 560, 70
    plot_w, plot_h = width - 2 * margin, height - 2 * margin - 40
    models = result["models"]
    max_lat = max((m["latency_ms"] for m in models), default=1.0) or 1.0
    max_cost = max((m["cost_per_1k"] for m in models), default=1.0) or 1.0
    def xy(lat, cost):
        return margin + (lat / max_lat) * plot_w, margin + plot_h - (cost / max_cost) * plot_h
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="lc-title lc-desc">',
             f'<title id="lc-title">{escape(title)}</title>',
             f'<desc id="lc-desc">Pareto frontier: ' + "; ".join(
                 f"{m['model']} latency {m['latency_ms']:g}ms cost {m['cost_per_1k']:g}/1k"
                 for m in result["frontier"]) + f'. Dominated: {", ".join(result["dominated"]) or "none"}.'
             + '</desc>',
             '<rect width="100%" height="100%" fill="#0d1117"/>']
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        x, y = xy(t * max_lat, 0.0), xy(0.0, t * max_cost)
        parts.append(f'<line x1="{x[0]:.1f}" y1="{margin}" x2="{x[0]:.1f}" y2="{margin + plot_h}" stroke="#30363d"/>')
        parts.append(f'<line x1="{margin}" y1="{y[1]:.1f}" x2="{margin + plot_w}" y2="{y[1]:.1f}" stroke="#30363d"/>')
        parts.append(f'<text x="{x[0]:.1f}" y="{margin + plot_h + 20}" fill="#c9d1d9" font-size="12" text-anchor="middle">{t * max_lat:g}</text>')
        parts.append(f'<text x="{margin - 8}" y="{y[1] + 4:.1f}" fill="#c9d1d9" font-size="12" text-anchor="end">{t * max_cost:g}</text>')
    if len(result["frontier"]) >= 2:
        pts = " ".join(f"{xy(m['latency_ms'], m['cost_per_1k'])[0]:.1f},{xy(m['latency_ms'], m['cost_per_1k'])[1]:.1f}"
                       for m in result["frontier"])
        parts.append(f'<polyline points="{pts}" fill="none" stroke="#ffd166" stroke-width="2.5" stroke-dasharray="6 4"/>')
    for m in models:
        x, y = xy(m["latency_ms"], m["cost_per_1k"])
        on_front = m in result["frontier"]
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{"#ffd166" if on_front else "#4cc9f0"}">'
                     f'<title>{escape(m["model"])}: {m["latency_ms"]:g}ms, {m["cost_per_1k"]:g}/1k'
                     f'{" (frontier)" if on_front else ""}</title></circle>')
        parts.append(f'<text x="{x + 9:.1f}" y="{y + 4:.1f}" fill="#c9d1d9" font-size="12">{escape(m["model"])}</text>')
    parts.append(f'<text x="{margin + plot_w / 2}" y="{height - 12}" fill="#c9d1d9" font-size="14" text-anchor="middle">Latency (ms)</text>')
    parts.append(f'<text x="18" y="{margin + plot_h / 2}" fill="#c9d1d9" font-size="14" text-anchor="middle" transform="rotate(-90 18 {margin + plot_h / 2})">Cost per 1k tokens</text>')
    parts.append("</svg>")
    return "\n".join(parts)




def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON benchmark file, or - for stdin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write SVG to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        models = load_models(json.loads(text))
        result = frontier(models)
    except (InputError, OSError, json.JSONDecodeError) as e:
        print(f"latency_cost_frontier: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        svg = render_svg(result)
        if args.out:
            Path(args.out).write_text(svg)
        else:
            print(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
