#!/usr/bin/env python3
"""latency_accuracy_ci_frontier_html.py — CSV rows -> accessible dark-theme
HTML scatter snippet of model latency vs task accuracy with a
CONFIDENCE-INTERVAL-AWARE Pareto frontier.

Pure stdlib (argparse, csv, html, io, json, math, sys, pathlib); no external
deps, no CDN: the snippet is a self-contained <figure> with an inline <svg>
(class-prefixed lcf-*, <style> inside the svg, no <script>, no <link>, no
fetched resources, and NO xmlns — inline SVG in an HTML5 host does not need
one, which keeps the artefact free of any URL). Wave 113
(neon_1_ci_portfolio).

WHY THIS IS NOT THE SIBLING
  tools/csv_pareto_scatter_html.py (wave 94) already plots latency vs accuracy
  with a Pareto frontier, and it is a good tool. This one differs on the AXIS OF
  DECISION, not on styling: the sibling decides dominance from POINT ESTIMATES,
  so a 0.3-point accuracy gap between two models on a noisy benchmark marks one
  of them dominated. This tool requires the gap to be SIGNIFICANT before it will
  call anything dominated, and it introduces a third class for the models whose
  apparent inferiority is inside the noise.

    sibling (wave 94)        point-estimate dominance, 2 classes
    this tool  (wave 113)    interval-aware dominance, 3 classes + error bars
    with every accuracy_se = 0 this tool reduces EXACTLY to the sibling's law
    (pinned as an equivalence, so this is a generalisation, not a fork)

  Adjacent siblings that are NOT this either: runtime_accuracy_scatter.py
  (wave 91, JSON -> standalone .svg, latency vs PASS RATE), pareto_svg.py
  (wave 301, cost vs accuracy), latency_cost_scatter.py (three-objective
  throughput/cost/accuracy with a tier filter).

LAWS
  Input CSV: UTF-8 (utf-8-sig; BOM tolerated). First row is the header and must
    contain EXACTLY {model, latency_ms, accuracy_pct, accuracy_se} —
    order-insensitive, case-insensitive, whitespace-stripped, no duplicate
    columns. Data rows: model = non-empty string (exact-duplicate model names
    rejected); latency_ms = plain float >= 0 AND finite (inf/nan rejected);
    accuracy_pct = plain float in [0, 100]; accuracy_se = plain float >= 0 AND
    finite (a negative or non-finite standard error is rejected). Any
    violation -> rc 1 with a stderr reason carrying the 1-based DATA row
    number. Header-only CSV is VALID: empty scatter, rc 0. A free tier
    (latency_ms == 0) is legal.
  Interval law: for each row lo = accuracy_pct - Z * accuracy_se and
    hi = accuracy_pct + Z * accuracy_se with Z = 1.96 (95 %). The interval is
    deliberately NOT clamped to [0, 100]: it is an arithmetic bound used by the
    dominance test, and clamping would make that test asymmetric and
    order-dependent.
  SIGNIFICANT dominance law: B dominates A iff B.latency_ms <= A.latency_ms
    AND B.lo >= A.hi AND (B.latency_ms < A.latency_ms OR B.lo > A.hi). The
    accuracy clause is the non-overlap rule: per the cited Cornell Statistical
    Consulting Unit note, two estimates whose confidence intervals do NOT
    overlap are necessarily significantly different, so crediting B with
    dominance only when B's worst plausible accuracy still beats A's best
    plausible accuracy is sound. The converse (overlap => no difference) is NOT
    claimed — that is why the undecided class exists rather than a verdict.
  NOMINAL dominance law: B nominally dominates A iff B.latency_ms <=
    A.latency_ms AND B.accuracy_pct >= A.accuracy_pct AND
    (B.latency_ms < A.latency_ms OR B.accuracy_pct > A.accuracy_pct). This is
    the classic point-estimate law, used only to DETECT a gap that is inside
    the noise.
  Classification law (three classes, mutually exclusive and exhaustive):
    dominated  — at least one model significantly dominates it
    undecided  — nothing significantly dominates it, but at least one model
                 nominally dominates it: the gap is real on the chart and
                 inside the noise in the data
    frontier   — nothing even nominally dominates it
  Invariant: significant dominance IMPLIES nominal dominance (because
    B.lo >= A.hi forces B.accuracy_pct >= A.accuracy_pct when both standard
    errors are >= 0), so the three classes partition the census and no model
    can be both dominated and frontier. With every accuracy_se = 0 the two laws
    coincide, so the undecided class is empty.
    Geometry: x = latency_ms, y = accuracy_pct. The y-axis span covers the
    INTERVAL extremes (min lo, max hi), not just the point estimates, so no
    whisker is ever clipped by the plot box; the x-axis span covers the point
    estimates. Both spans are padded 5 % per side; a degenerate span (max ==
    min) gets +-0.5 then 5 % of the new span (net +-0.55). The padded x lower
    bound is then clamped to 0: latency_ms >= 0 is an input law, so a negative
    x tick would assert a value the CSV cannot contain. The y span is NOT
    clamped — an interval may legitimately exceed 100, and hiding that would
    understate the uncertainty. Plot box 800x500
    default (--width/--height), margins L70 R24 T36 B56. Five x-ticks then
    five y-ticks; axis labels "latency (ms)" and "accuracy (%)" (y rotated).
    Every point is a circle r=6 with a per-point <title> naming the model, its
    latency, accuracy, interval and CLASS. Each point with accuracy_se > 0
    carries a vertical error bar from lo to hi with a 4px cap at each end; a
    point with accuracy_se == 0 carries no error bar. Points render dominated
    first (muted), then undecided, then frontier (accent) — muted before
    accent. A polyline through frontier points sorted by latency ascending
    (lcf-line, accent, stroke-width 2, fill none, stroke-linejoin round)
    renders only when >= 2 frontier points.
  Snippet document: <figure class="lcf-wrap"> with <figcaption>
    "{title} — N models · frontier: a, b · undecided: u · dominated: D" and an
    <svg role="img" aria-label="..."> carrying an OPAQUE BACKGROUND RECT, so
    the artefact's own contrast is measurable without guessing the host page's
    colour. Class names are prefixed lcf- so an embedding page is not restyled
    by accident. All text XML/HTML-escaped.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered (stdout snippet, or --out FILE); rc 1 usage/IO/CSV-law
    violations; rc 2 argparse. --json prints the payload {csv, z, n_models,
    n_frontier, n_undecided, n_dominated, frontier[], undecided[],
    dominated[], models[{model, latency_ms, accuracy_pct, accuracy_se, ci_low,
    ci_high, class, significant_dominators[], nominal_dominators[]}]}.
    --title overrides the figure title.

Usage:
  latency_accuracy_ci_frontier_html.py data.csv [--out snippet.html]
      [--title T] [--width 800] [--height 500] [--json]
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/latency-accuracy-ci-frontier/v1"
DEFAULT_TITLE = "Model latency vs accuracy — interval-aware Pareto frontier"

# 95 % normal critical value. The interval is lo/hi = acc -/+ Z * se.
Z = 1.96

REQUIRED_COLS = {"model", "latency_ms", "accuracy_pct", "accuracy_se"}
CLASSES = ("frontier", "undecided", "dominated")
ML, MR, MT, MB = 70, 24, 36, 56          # plot margins
CAP = 4                                   # error-bar cap half-width (px)

# Palette, chosen for the opaque #101418 background this snippet paints.
C_BG = "#101418"
C_AXIS = "#30363d"
C_TICK = "#8b949e"
C_LABEL = "#c9d1d9"
C_FRONT = "#58a6ff"      # accent  — frontier
C_UND = "#e3b341"         # caution — undecided
C_DOM = "#8b949e"         # muted   — dominated
CLASS_INK = {"frontier": C_FRONT, "undecided": C_UND, "dominated": C_DOM}

# Every (ink, surface) pair the snippet can render, for the contrast pins.
TEXT_PAIRS = (
    (C_TICK, C_BG), (C_LABEL, C_BG),
    (C_FRONT, C_BG), (C_UND, C_BG), (C_DOM, C_BG),
)


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _fmt(v: float) -> str:
    return f"{v:g}"


# ----------------------------------------------------------------- input
def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    """-> (rows, errors). rows: [{model, latency_ms, accuracy_pct,
    accuracy_se}] in file order; errors: rc-1 reasons (CSV-law violations)."""
    if not path.is_file():
        return [], [f"{path}: not a file"]
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        return [], [f"{path}: non-UTF-8 ({exc})"]
    rows_iter = iter(csv.reader(io.StringIO(raw)))
    try:
        header = next(rows_iter)
    except StopIteration:
        return [], [f"{path}: empty CSV (no header row)"]
    norm = [h.strip().lower() for h in header]
    if set(norm) != REQUIRED_COLS or len(norm) != len(set(norm)):
        return [], [f"{path}: header must contain exactly "
                    f"{sorted(REQUIRED_COLS)} (got {header})"]
    idx = {name: norm.index(name) for name in REQUIRED_COLS}
    rows: list[dict] = []
    errors: list[str] = []
    seen: set[str] = set()
    for n, data_row in enumerate(rows_iter, start=1):
        def cell(col: str) -> str:
            i = idx[col]
            return data_row[i].strip() if i < len(data_row) else ""

        model = cell("model")
        if not model:
            errors.append(f"row {n}: empty model name")
            continue
        if model in seen:
            errors.append(f"row {n}: duplicate model {model!r}")
            continue
        lat: float | None = None
        acc: float | None = None
        se: float | None = None

        def num(col: str) -> float | None:
            """-> parsed float, or None after recording the reason."""
            text = cell(col)
            try:
                v = float(text)
            except ValueError:
                errors.append(f"row {n}: {col} {text!r} not a plain float")
                return None
            if not math.isfinite(v):
                errors.append(f"row {n}: {col} {text!r} not finite")
                return None
            return v

        lat = num("latency_ms")
        if lat is not None and lat < 0:
            errors.append(f"row {n}: latency_ms {lat:g} < 0")
            lat = None
        if lat is not None:
            acc = num("accuracy_pct")
        if acc is not None and not (0.0 <= acc <= 100.0):
            errors.append(f"row {n}: accuracy_pct {acc:g} outside [0, 100]")
            acc = None
        if acc is not None:
            se = num("accuracy_se")
        if se is not None and se < 0:
            errors.append(f"row {n}: accuracy_se {se:g} < 0")
            se = None
        if lat is None or acc is None or se is None:
            continue
        seen.add(model)
        rows.append({"model": model, "latency_ms": lat,
                     "accuracy_pct": acc, "accuracy_se": se})
    return rows, errors


# ------------------------------------------------------------- interval law
def interval(row: dict, z: float = Z) -> tuple[float, float]:
    """-> (lo, hi) for a row. Unclamped by design (see LAWS)."""
    lo = row["accuracy_pct"] - z * row["accuracy_se"]
    hi = row["accuracy_pct"] + z * row["accuracy_se"]
    return lo, hi


def _annotate(rows: list[dict], z: float = Z) -> list[dict]:
    """Attach ci_low / ci_high to every row (returns new dicts)."""
    out = []
    for r in rows:
        lo, hi = interval(r, z)
        d = dict(r)
        d["ci_low"] = lo
        d["ci_high"] = hi
        out.append(d)
    return out


# --------------------------------------------------------- dominance laws
def significantly_dominates(b: dict, a: dict) -> bool:
    """B significantly dominates A (interval non-overlap on accuracy)."""
    if b is a:
        return False
    if b["latency_ms"] > a["latency_ms"]:
        return False
    if b["ci_low"] < a["ci_high"]:
        return False
    return (b["latency_ms"] < a["latency_ms"]
            or b["ci_low"] > a["ci_high"])


def nominally_dominates(b: dict, a: dict) -> bool:
    """B nominally dominates A (classic point-estimate law)."""
    if b is a:
        return False
    if b["latency_ms"] > a["latency_ms"]:
        return False
    if b["accuracy_pct"] < a["accuracy_pct"]:
        return False
    return (b["latency_ms"] < a["latency_ms"]
            or b["accuracy_pct"] > a["accuracy_pct"])


def classify(rows: list[dict], z: float = Z) -> list[dict]:
    """-> rows annotated with class, significant_dominators and
    nominal_dominators (model names, sorted)."""
    pts = _annotate(rows, z)
    out = []
    for a in pts:
        sig = sorted(b["model"] for b in pts
                     if significantly_dominates(b, a))
        nom = sorted(b["model"] for b in pts
                     if nominally_dominates(b, a))
        if sig:
            cls = "dominated"
        elif nom:
            cls = "undecided"
        else:
            cls = "frontier"
        d = dict(a)
        d["class"] = cls
        d["significant_dominators"] = sig
        d["nominal_dominators"] = nom
        out.append(d)
    return out


def classic_frontier(rows: list[dict]) -> set[str]:
    """The point-estimate Pareto frontier, for the se=0 equivalence pin."""
    return {a["model"] for a in rows
            if not any(nominally_dominates(b, a) for b in rows)}


# ------------------------------------------------------------- geometry
def _padded(lo: float, hi: float) -> tuple[float, float]:
    if hi > lo:
        pad = 0.05 * (hi - lo)
        return lo - pad, hi + pad
    lo, hi = lo - 0.5, hi + 0.5
    pad = 0.05 * (hi - lo)
    return lo - pad, hi + pad


def geometry(points: list[dict], width: int, height: int) -> dict:
    """-> the plot geometry for a set of annotated points. Exposed so the
    no-clipping law can be pinned without re-parsing the SVG."""
    plot_w = width - ML - MR
    plot_h = height - MT - MB
    if points:
        xs = [p["latency_ms"] for p in points]
        ys = ([p["ci_low"] for p in points]
              + [p["ci_high"] for p in points])
        xmin, xmax = _padded(min(xs), max(xs))
        # latency_ms >= 0 is an INPUT LAW, so a negative x tick would be a
        # false statement about the data. The y span is deliberately NOT
        # clamped: the interval may exceed 100 (see LAWS) and hiding that
        # would misrepresent the uncertainty.
        xmin = max(0.0, xmin)
        ymin, ymax = _padded(min(ys), max(ys))
    else:
        xmin, xmax, ymin, ymax = 0.0, 1.0, 0.0, 1.0

    def cx(v: float) -> float:
        return ML + (v - xmin) / (xmax - xmin) * plot_w

    def cy(v: float) -> float:
        return MT + (ymax - v) / (ymax - ymin) * plot_h

    return {"plot_w": plot_w, "plot_h": plot_h,
            "xmin": xmin, "xmax": xmax, "ymin": ymin, "ymax": ymax,
            "cx": cx, "cy": cy}


def render(points: list[dict], title: str, width: int, height: int) -> str:
    g = geometry(points, width, height)
    plot_w, plot_h = g["plot_w"], g["plot_h"]
    cx, cy = g["cx"], g["cy"]
    xmin, xmax, ymin, ymax = g["xmin"], g["xmax"], g["ymin"], g["ymax"]

    def tick_vals(lo: float, hi: float) -> list[float]:
        return [lo + i * (hi - lo) / 4 for i in range(5)]

    def names(cls: str) -> list[str]:
        return sorted(p["model"] for p in points if p["class"] == cls)

    fr, un, do = names("frontier"), names("undecided"), names("dominated")
    cap_tail = (f" — {len(points)} models · frontier: "
                f"{', '.join(fr) if fr else 'none'} · undecided: "
                f"{', '.join(un) if un else 'none'} · dominated: "
                f"{len(do)}")
    aria = (f"{_esc(title)}.{_esc(cap_tail)}. Scatter plot: latency in "
            f"milliseconds on the x axis, accuracy percent on the y axis "
            f"with a 95% confidence interval whisker per model. Frontier "
            f"models are accent circles joined by a line, models whose "
            f"apparent inferiority is inside the noise are caution-coloured, "
            f"dominated models are muted.")
    out: list[str] = []
    out.append('<figure class="lcf-wrap">')
    # The caption is OUTSIDE the <svg>, so the svg's own <style> cannot reach
    # it: without this block the caption inherits the host page's ink and is
    # unreadable on the dark background this snippet paints.
    out.append(
        "<style>"
        f".lcf-wrap{{margin:0;padding:12px;background:{C_BG}}}"
        f".lcf-cap{{color:{C_LABEL};font:13px sans-serif;"
        f"padding:0 0 8px 0}}"
        "</style>")
    out.append(f'<figcaption class="lcf-cap">'
               f"{_esc(title)}{_esc(cap_tail)}</figcaption>")
    out.append(f'<svg viewBox="0 0 {width} {height}" width="{width}" '
               f'height="{height}" role="img" aria-label="{aria}">')
    out.append(f"<title>{_esc(title)}</title>")
    out.append(
        "<style>"
        f".lcf-bg{{fill:{C_BG}}}"
        f".lcf-tick{{fill:{C_TICK};font:11px sans-serif}}"
        f".lcf-axis{{stroke:{C_AXIS};stroke-width:1}}"
        f".lcf-alabel{{fill:{C_LABEL};font:12px sans-serif}}"
        f".lcf-pt-frontier{{fill:{C_FRONT}}}"
        f".lcf-pt-undecided{{fill:{C_UND}}}"
        f".lcf-pt-dominated{{fill:{C_DOM}}}"
        f".lcf-eb-frontier{{stroke:{C_FRONT};stroke-width:1.5}}"
        f".lcf-eb-undecided{{stroke:{C_UND};stroke-width:1.5}}"
        f".lcf-eb-dominated{{stroke:{C_DOM};stroke-width:1.5}}"
        f".lcf-line{{fill:none;stroke:{C_FRONT};stroke-width:2;"
        f"stroke-linejoin:round}}"
        "</style>")
    # Opaque background so the snippet's own contrast is measurable.
    out.append(f'<rect class="lcf-bg" x="0" y="0" width="{width}" '
               f'height="{height}"/>')
    out.append(f'<line class="lcf-axis" x1="{ML}" y1="{MT + plot_h}" '
               f'x2="{ML + plot_w}" y2="{MT + plot_h}"/>')
    out.append(f'<line class="lcf-axis" x1="{ML}" y1="{MT}" '
               f'x2="{ML}" y2="{MT + plot_h}"/>')
    for v in tick_vals(xmin, xmax):        # x ticks FIRST (law)
        x = cx(v)
        out.append(f'<line class="lcf-axis" x1="{x:.2f}" '
                   f'y1="{MT + plot_h}" x2="{x:.2f}" '
                   f'y2="{MT + plot_h + 5}"/>')
        out.append(f'<text class="lcf-tick" x="{x:.2f}" '
                   f'y="{MT + plot_h + 18}" text-anchor="middle">'
                   f"{_esc(_fmt(v))}</text>")
    for v in tick_vals(ymin, ymax):        # then y ticks
        y = cy(v)
        out.append(f'<line class="lcf-axis" x1="{ML - 5}" y1="{y:.2f}" '
                   f'x2="{ML}" y2="{y:.2f}"/>')
        out.append(f'<text class="lcf-tick" x="{ML - 9}" y="{y + 4:.2f}" '
                   f'text-anchor="end">{_esc(_fmt(v))}</text>')
    out.append(f'<text class="lcf-alabel" x="{ML + plot_w / 2:.2f}" '
               f'y="{height - 12}" text-anchor="middle">latency (ms)</text>')
    out.append(f'<text class="lcf-alabel" transform="rotate(-90 16 '
               f'{MT + plot_h / 2:.2f})" x="16" y="{MT + plot_h / 2:.2f}" '
               f'text-anchor="middle">accuracy (%)</text>')

    def point_svg(p: dict) -> str:
        cls = p["class"]
        x = cx(p["latency_ms"])
        y = cy(p["accuracy_pct"])
        parts: list[str] = []
        if p["accuracy_se"] > 0:           # error bar only when se > 0 (law)
            ylo, yhi = cy(p["ci_low"]), cy(p["ci_high"])
            parts.append(f'<line class="lcf-eb-{cls}" x1="{x:.2f}" '
                         f'y1="{ylo:.2f}" x2="{x:.2f}" y2="{yhi:.2f}"/>')
            for yy in (ylo, yhi):
                parts.append(f'<line class="lcf-eb-{cls}" '
                             f'x1="{x - CAP:.2f}" y1="{yy:.2f}" '
                             f'x2="{x + CAP:.2f}" y2="{yy:.2f}"/>')
        tip = (f"{_esc(p['model'])}: {_fmt(p['latency_ms'])} ms, "
               f"{_fmt(p['accuracy_pct'])}% acc (95% CI "
               f"{_fmt(p['ci_low'])}–{_fmt(p['ci_high'])}) — {cls}")
        parts.append(f'<circle class="lcf-pt-{cls}" cx="{x:.2f}" '
                     f'cy="{y:.2f}" r="6"><title>{tip}</title></circle>')
        return "".join(parts)

    ordered = []
    for cls in ("dominated", "undecided", "frontier"):   # muted -> accent
        ordered.extend(sorted((p for p in points if p["class"] == cls),
                              key=lambda p: (p["latency_ms"], p["model"])))
    front_rows = sorted((p for p in points if p["class"] == "frontier"),
                        key=lambda p: (p["latency_ms"], p["model"]))
    for p in ordered:
        out.append(point_svg(p))
    if len(front_rows) >= 2:               # polyline only with >= 2
        pts = " ".join(
            f"{cx(p['latency_ms']):.2f},{cy(p['accuracy_pct']):.2f}"
            for p in front_rows)           # latency-ascending (law)
        out.append(f'<polyline class="lcf-line" points="{pts}"/>')
    out.append("</svg>")
    out.append("</figure>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv_file", type=Path)
    ap.add_argument("--out", type=Path, default=None,
                    help="write the snippet here instead of stdout")
    ap.add_argument("--title", default=None,
                    help=f"figure title (default: {DEFAULT_TITLE!r})")
    ap.add_argument("--width", type=int, default=800)
    ap.add_argument("--height", type=int, default=500)
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the snippet")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    title = args.title if args.title is not None else DEFAULT_TITLE
    rows, errors = read_csv(args.csv_file)
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    points = classify(rows)
    if args.json:
        payload = {
            "schema": SCHEMA,
            "csv": str(args.csv_file),
            "z": Z,
            "n_models": len(points),
            "n_frontier": sum(1 for p in points if p["class"] == "frontier"),
            "n_undecided": sum(1 for p in points if p["class"] == "undecided"),
            "n_dominated": sum(1 for p in points if p["class"] == "dominated"),
            "frontier": sorted(p["model"] for p in points
                               if p["class"] == "frontier"),
            "undecided": sorted(p["model"] for p in points
                                if p["class"] == "undecided"),
            "dominated": sorted(p["model"] for p in points
                                if p["class"] == "dominated"),
            "models": [
                {"model": p["model"], "latency_ms": p["latency_ms"],
                 "accuracy_pct": p["accuracy_pct"],
                 "accuracy_se": p["accuracy_se"],
                 "ci_low": p["ci_low"], "ci_high": p["ci_high"],
                 "class": p["class"],
                 "significant_dominators": p["significant_dominators"],
                 "nominal_dominators": p["nominal_dominators"]}
                for p in points
            ],
        }
        text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(points, title, args.width, args.height)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
