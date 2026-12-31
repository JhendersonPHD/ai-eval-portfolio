#!/usr/bin/env python3
"""Wave 77 (2026-12-21) — Pareto frontier SVG generator for model eval data.

Standalone, stdlib-only, offline, deterministic: takes a FIXED synthetic
model-eval table (latency_ms vs quality), computes the 2-D Pareto frontier,
and writes a dark-mode accessible SVG plot plus a JSON summary to
``runs/pareto-frontier/`` (house RUN_DIR convention).

Accessibility laws (cited this wave, section 80.5 of the report):
  - ``role="img"`` + ``aria-labelledby`` pointing at real <title>/<desc> ids
    (accessibility.build/guides/accessible-charts);
  - series are NEVER encoded by colour alone: on-frontier marks are GOOD
    circles with direct name labels, dominated marks are MUTED squares
    (accessible-data-interfaces.com: 3:1 non-text contrast for marks);
  - text colours clear WCAG AA 4.5:1 on the panel background, marks clear
    3:1, both recomputed at pin time with the WCAG 2.2 relative-luminance
    law (0.04045 breakpoint — the wave-74/75 house cite).

Pareto law: model A dominates B iff latency_A <= latency_B AND
quality_A >= quality_B with at least one strict inequality. Identical
points therefore BOTH sit on the frontier (neither dominates the other),
and the frontier is reported sorted by latency ascending.

Synthetic data: the table below is a fixed literal — no RNG, no clock — so
every byte of every artifact is reproducible.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "pareto-frontier"

# Dark-mode palette — the tool_schema_eval.py / check_css_contrast.py house
# tokens, so the portfolio charts share one surface language.
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

SCHEMA = "l3-portfolio/pareto-frontier-svg/v1"

# Synthetic model-eval table (name, latency_ms, quality). Fixed literal.
SYNTHETIC_MODELS = [
    {"name": "edge-nano",        "latency_ms": 120,  "quality": 0.610},
    {"name": "edge-turbo",       "latency_ms": 180,  "quality": 0.610},
    {"name": "swift-3b",         "latency_ms": 240,  "quality": 0.720},
    {"name": "swift-8b",         "latency_ms": 480,  "quality": 0.810},
    {"name": "mid-13b",          "latency_ms": 900,  "quality": 0.860},
    {"name": "atlas-bench-clone", "latency_ms": 900, "quality": 0.860},
    {"name": "mid-13b-slow",     "latency_ms": 1100, "quality": 0.840},
    {"name": "mid-31b",          "latency_ms": 1600, "quality": 0.900},
    {"name": "prime-moe",        "latency_ms": 2600, "quality": 0.920},
    {"name": "cloud-ultra",      "latency_ms": 2800, "quality": 0.935},
    {"name": "prime-70b",        "latency_ms": 3200, "quality": 0.930},
    {"name": "cloud-max",        "latency_ms": 4000, "quality": 0.880},
]

LAWS = [
    "dominance: A dominates B iff latency_A <= latency_B and quality_A >= quality_B with at least one strict",
    "identical points are BOTH on the frontier (neither dominates the other)",
    "frontier is reported sorted by latency ascending",
    "dominated_by picks the best dominator: max quality, then min latency, then table order",
]


# ------------------------------------------------------------------ pareto


def dominates(a: dict, b: dict) -> bool:
    """True iff model dict `a` dominates model dict `b` (Pareto law above)."""
    at_least = (a["latency_ms"] <= b["latency_ms"]
                and a["quality"] >= b["quality"])
    strict = (a["latency_ms"] < b["latency_ms"]
              or a["quality"] > b["quality"])
    return at_least and strict


def best_dominator(model: dict, pool: list[dict]) -> str | None:
    """Name of `model`'s best dominator, or None when model is on the frontier.

    Best = max quality, then min latency, then first in table order.
    """
    doms = [m for m in pool if m is not model and dominates(m, model)]
    if not doms:
        return None
    best = min(doms, key=lambda m: (-m["quality"], m["latency_ms"]))
    return best["name"]


def pareto_frontier(models: list[dict]) -> list[str]:
    """Frontier member names, sorted by latency ascending (ties by name)."""
    front = [m for m in models if best_dominator(m, models) is None]
    front.sort(key=lambda m: (m["latency_ms"], m["name"]))
    return [m["name"] for m in front]


def build_summary(models: list[dict] | None = None) -> dict:
    """The JSON summary envelope — deterministic (no clock, no RNG)."""
    models = models if models is not None else SYNTHETIC_MODELS
    frontier = set(pareto_frontier(models))
    rows = []
    for m in models:
        rows.append({
            "name": m["name"],
            "latency_ms": m["latency_ms"],
            "quality": m["quality"],
            "on_frontier": m["name"] in frontier,
            "dominated_by": best_dominator(m, models),
        })
    max_lat = max(m["latency_ms"] for m in models) if models else 0
    return {
        "schema": SCHEMA,
        "tool": "tools/pareto_frontier_svg.py",
        "data_kind": "synthetic — fixed literal table, no RNG, no clock",
        "axes": {
            "x": {"label": "latency ms (lower is better)", "max": x_axis_max(max_lat)},
            "y": {"label": "quality (higher is better)", "max": 1.0},
        },
        "counts": {
            "models": len(models),
            "frontier": len(frontier),
            "dominated": len(models) - len(frontier),
        },
        "frontier": sorted(frontier, key=lambda n: next(
            (m["latency_ms"], n) for m in models if m["name"] == n)),
        "models": rows,
        "palette": {"bg": BG, "panel": PANEL, "grid": GRID, "text": TEXT,
                    "muted": MUTED, "accent": ACCENT, "good": GOOD},
        "laws": LAWS,
    }


# ------------------------------------------------------------- WCAG maths


def rel_luminance(hex_colour: str) -> float:
    """WCAG 2.2 relative luminance (0.04045 breakpoint — house law)."""
    h = hex_colour.lstrip("#")
    chans = []
    for i in (0, 2, 4):
        v = int(h[i:i + 2], 16) / 255.0
        chans.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    r, g, b = chans
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: str, bg: str) -> float:
    a, b = rel_luminance(fg), rel_luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def x_axis_max(max_latency: int) -> int:
    """Round the latency axis up to the next 500 ms above max*1.15."""
    return int(math.ceil(max_latency * 1.15 / 500.0) * 500)


# -------------------------------------------------------------------- SVG


def render_svg(models: list[dict] | None = None) -> str:
    """Dark-mode accessible Pareto SVG. Deterministic bytes."""
    models = models if models is not None else SYNTHETIC_MODELS
    summary = build_summary(models)
    frontier_names = set(summary["frontier"])
    dominators = {r["name"]: r["dominated_by"] for r in summary["models"]}

    W, H = 980, 680
    L, R, T, B = 110, 900, 110, 560  # plot box
    x_max = summary["axes"]["x"]["max"]

    def px(lat: float) -> float:
        return L + (lat / x_max) * (R - L)

    def py(qual: float) -> float:
        return B - qual * (B - T)

    title = "Pareto frontier: model latency vs quality (synthetic eval table)"
    desc = (f"{summary['counts']['models']} synthetic models on a latency-vs-quality "
            f"plane. {summary['counts']['frontier']} sit on the Pareto frontier "
            f"({', '.join(summary['frontier'])}); "
            f"{summary['counts']['dominated']} are dominated. Marks: circle = on "
            f"frontier, square = dominated; the accent polyline joins the frontier "
            f"in latency order.")
    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" role="img" '
        f'aria-labelledby="pareto-title pareto-desc">',
        f' <title id="pareto-title">{title}</title>',
        f' <desc id="pareto-desc">{desc}</desc>',
        f' <rect width="{W}" height="{H}" fill="{BG}"/>',
        f' <text x="40" y="42" fill="{TEXT}" font-family="sans-serif" '
        f'font-size="20" font-weight="600">Pareto frontier — latency vs quality</text>',
        f' <text x="40" y="66" fill="{MUTED}" font-family="sans-serif" '
        f'font-size="13">synthetic eval table · {summary["counts"]["models"]} models · '
        f'{summary["counts"]["frontier"]} on frontier · '
        f'{summary["counts"]["dominated"]} dominated · frontier law: no model is both '
        f'faster and better</text>',
        f' <rect x="{L}" y="{T}" width="{R - L}" height="{B - T}" '
        f'fill="{PANEL}" stroke="{GRID}"/>',
    ]

    # Grid + ticks.
    step = 1000 if x_max >= 3000 else 500
    for lat in range(0, x_max + 1, step):
        gx = px(lat)
        out.append(f' <line x1="{gx:.1f}" y1="{T}" x2="{gx:.1f}" y2="{B}" '
                   f'stroke="{GRID}" stroke-width="1"/>')
        out.append(f' <text x="{gx:.1f}" y="{B + 22}" fill="{MUTED}" '
                   f'font-family="sans-serif" font-size="11" text-anchor="middle">'
                   f'{lat}</text>')
    q = 0.0
    while q <= 1.0001:
        gy = py(q)
        out.append(f' <line x1="{L}" y1="{gy:.1f}" x2="{R}" y2="{gy:.1f}" '
                   f'stroke="{GRID}" stroke-width="1"/>')
        out.append(f' <text x="{L - 10}" y="{gy + 4:.1f}" fill="{MUTED}" '
                   f'font-family="sans-serif" font-size="11" text-anchor="end">'
                   f'{q:.1f}</text>')
        q += 0.2
    out.append(f' <text x="{(L + R) // 2}" y="{B + 46}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12" text-anchor="middle">'
               f'latency ms (lower is better) — axis 0 → {x_max}</text>')
    out.append(f' <text x="34" y="{(T + B) // 2}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12" '
               f'transform="rotate(-90 34 {(T + B) // 2})" text-anchor="middle">'
               f'quality (higher is better)</text>')

    # Frontier polyline (accent, latency order).
    front_pts = sorted((m for m in models if m["name"] in frontier_names),
                       key=lambda m: (m["latency_ms"], m["name"]))
    path = " ".join(f'{"M" if i == 0 else "L"}{px(m["latency_ms"]):.1f},'
                    f'{py(m["quality"]):.1f}' for i, m in enumerate(front_pts))
    if front_pts:
        out.append(f' <path d="{path}" fill="none" stroke="{ACCENT}" '
                   f'stroke-width="2"/>')

    # Marks: dominated squares first (under), frontier circles with direct
    # labels on top. Shape + label, never colour alone.
    for m in models:
        cx, cy = px(m["latency_ms"]), py(m["quality"])
        tip = (f'{m["name"]}: {m["latency_ms"]} ms, quality {m["quality"]:.3f} — '
               + ("on frontier" if m["name"] in frontier_names
                  else f'dominated by {dominators[m["name"]]}'))
        if m["name"] in frontier_names:
            out.append(f' <circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="{GOOD}" '
                       f'stroke="{BG}" stroke-width="1.5">'
                       f'<title>{tip}</title></circle>')
            # direct label, alternating above/below to dodge collisions
            dy = -14 if (front_pts.index(m) % 2 == 0) else 22
            out.append(f' <text x="{cx:.1f}" y="{cy + dy:.1f}" fill="{TEXT}" '
                       f'font-family="sans-serif" font-size="11" '
                       f'text-anchor="middle">{m["name"]}</text>')
        else:
            out.append(f' <rect x="{cx - 4.5:.1f}" y="{cy - 4.5:.1f}" width="9" '
                       f'height="9" fill="{MUTED}" stroke="{BG}" '
                       f'stroke-width="1"><title>{tip}</title></rect>')

    # Legend.
    ly = B + 74
    out.append(f' <circle cx="{L + 6}" cy="{ly}" r="6" fill="{GOOD}" '
               f'stroke="{BG}" stroke-width="1.5"/>')
    out.append(f' <text x="{L + 22}" y="{ly + 4}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12">on frontier '
               f'(circle + direct label)</text>')
    out.append(f' <rect x="{L + 296}" y="{ly - 4.5}" width="9" height="9" '
               f'fill="{MUTED}" stroke="{BG}" stroke-width="1"/>')
    out.append(f' <text x="{L + 314}" y="{ly + 4}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12">dominated (square; '
               f'tooltip names the dominator)</text>')
    out.append(f' <line x1="{L + 596}" y1="{ly}" x2="{L + 636}" y2="{ly}" '
               f'stroke="{ACCENT}" stroke-width="2"/>')
    out.append(f' <text x="{L + 646}" y="{ly + 4}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12">Pareto path '
               f'(latency order)</text>')
    out.append("</svg>\n")
    return "\n".join(out)


# ------------------------------------------------------------------- CLI


def write_artifacts(out_dir: Path, models: list[dict] | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = build_summary(models)
    json_path = out_dir / "pareto_summary.json"
    svg_path = out_dir / "pareto_frontier.svg"
    json_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    svg_path.write_text(render_svg(models), encoding="utf-8")
    return {"json": json_path, "svg": svg_path}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, default=RUN_DIR,
                    help=f"artifact directory (default {RUN_DIR})")
    ap.add_argument("--json", action="store_true",
                    help="print the summary JSON to stdout")
    args = ap.parse_args(argv)
    summary = build_summary()
    paths = write_artifacts(args.out_dir)
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        print(f'PARETO: models={summary["counts"]["models"]} '
              f'frontier={summary["counts"]["frontier"]} '
              f'dominated={summary["counts"]["dominated"]} | '
              f'frontier={", ".join(summary["frontier"])} | '
              f'wrote {paths["svg"].name} + {paths["json"].name} to {args.out_dir}')
    return 0


if __name__ == "__main__":
    sys.exit(main())