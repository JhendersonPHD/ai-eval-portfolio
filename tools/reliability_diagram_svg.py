#!/usr/bin/env python3
"""Wave 80 — calibration reliability-diagram generator (ECE / MCE / Brier).

Offline, stdlib-only, deterministic. Reads a confidence/label JSON object
(``{"confidences": [...], "labels": [...]}``) — the built-in synthetic
overconfident census unless ``--input`` is given — and writes

  1. ``reliability_diagram.svg``  — dark-mode accessible reliability diagram
     (role=img + aria-labelledby + <title>/<desc> text alternative, 45-degree
     perfect-calibration line, per-bin markers with tooltips, calibration-gap
     connectors, direct legend words — never colour alone),
  2. ``reliability_summary.json`` — envelope ``l3-portfolio/reliability-diagram/v1``,
  3. ``predictions.json``        — the exact confidence/label JSON that was scored.

Laws pinned by test_wave80_reliability_diagram_pins.py:
  - bin index = min(floor(p * M), M - 1): equal-width bins over [0, 1], the
    last bin absorbs p == 1.0;
  - per bin: accuracy = positives / n, mean_confidence = mean(p) over the bin,
    gap = accuracy - mean_confidence (positive = underconfident, negative =
    overconfident);
  - ECE = sum over non-empty bins of (n_b / N) * |gap_b|  (L1, equal-width);
  - MCE = max over non-empty bins of |gap_b|;
  - Brier = mean((p - y)^2) over all items (proper scoring rule, unweighted,
    binning-independent);
  - empty bins are carried in the envelope with n == 0 and excluded from
    ECE/MCE/worst-bin (they have no defined accuracy);
  - ECE <= MCE <= 1 and Brier in [0, 1]; ECE == 0 iff every non-empty bin has
    zero gap.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "calibration-reliability"
SCHEMA = "l3-portfolio/reliability-diagram/v1"

# House dark-mode palette (tool_schema_eval / pareto / flakiness precedent).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

# Fixed synthetic census as INTEGER GROUPS: (confidence, n_items, n_positive).
# Expanded deterministically (positives first) into flat confidence/label
# lists; no RNG, no clock. The model is deliberately overconfident: accuracy
# trails stated confidence in every populated bin.
SYNTHETIC_GROUPS = [
    (0.25, 12, 2),
    (0.45, 18, 6),
    (0.55, 20, 8),
    (0.65, 24, 12),
    (0.75, 30, 19),
    (0.85, 40, 30),
    (0.95, 60, 52),
]

DEFAULT_BINS = 10
DEFAULT_ECE_MAX = 0.10

LAWS = [
    "bin index = min(floor(p * M), M - 1): equal-width bins over [0, 1]; the last bin absorbs p == 1.0",
    "per bin: accuracy = positives / n; mean_confidence = mean(p) over the bin; gap = accuracy - mean_confidence",
    "ECE = sum over non-empty bins of (n_b / N) * abs(gap_b) (L1, equal-width)",
    "MCE = max over non-empty bins of abs(gap_b)",
    "Brier = mean((p - y)^2) over all items (proper scoring rule, binning-independent)",
    "empty bins carry n == 0 and are excluded from ECE, MCE and worst_bin",
    "worst_bin = argmax abs(gap) over non-empty bins (lowest bin index on ties)",
]


# ------------------------------------------------------------------ dataset


def synthetic_dataset() -> dict:
    """Expand SYNTHETIC_GROUPS into flat confidence/label lists."""
    confs: list[float] = []
    labels: list[int] = []
    for conf, n, pos in SYNTHETIC_GROUPS:
        confs += [conf] * n
        labels += [1] * pos + [0] * (n - pos)
    return {"confidences": confs, "labels": labels}


def validate_dataset(obj: object) -> tuple[list[float], list[int]]:
    """Return (confidences, labels) or raise ValueError naming the defect."""
    if not isinstance(obj, dict):
        raise ValueError("dataset must be a JSON object")
    for key in ("confidences", "labels"):
        if key not in obj:
            raise ValueError(f"dataset missing required key '{key}'")
        if not isinstance(obj[key], list):
            raise ValueError(f"'{key}' must be a list")
    confs, labels = obj["confidences"], obj["labels"]
    if len(confs) != len(labels):
        raise ValueError(
            f"length mismatch: {len(confs)} confidences vs {len(labels)} labels")
    if not confs:
        raise ValueError("dataset is empty")
    out_c: list[float] = []
    for i, p in enumerate(confs):
        if isinstance(p, bool) or not isinstance(p, (int, float)):
            raise ValueError(f"confidences[{i}] is not a number: {p!r}")
        if math.isnan(p) or math.isinf(p):
            raise ValueError(f"confidences[{i}] is not finite: {p!r}")
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"confidences[{i}] out of [0, 1]: {p!r}")
        out_c.append(float(p))
    out_y: list[int] = []
    for i, y in enumerate(labels):
        if isinstance(y, bool) or not isinstance(y, int) or y not in (0, 1):
            raise ValueError(f"labels[{i}] must be 0 or 1: {y!r}")
        out_y.append(int(y))
    return out_c, out_y


# -------------------------------------------------------------------- maths


def bin_index(p: float, bins: int) -> int:
    """Equal-width bin law: floor(p * M), last bin absorbs p == 1.0."""
    return min(int(math.floor(p * bins)), bins - 1)


def bin_records(confs: list[float], labels: list[int],
                bins: int) -> list[dict]:
    """Per-bin records in ascending bin order (empty bins kept, n == 0)."""
    if not isinstance(bins, int) or isinstance(bins, bool) or bins < 1:
        raise ValueError(f"bins must be a positive int: {bins!r}")
    n_b = [0] * bins
    pos_b = [0] * bins
    sum_b = [0.0] * bins
    for p, y in zip(confs, labels):
        b = bin_index(p, bins)
        n_b[b] += 1
        pos_b[b] += y
        sum_b[b] += p
    recs = []
    for b in range(bins):
        lower = b / bins
        upper = (b + 1) / bins
        if n_b[b]:
            acc = pos_b[b] / n_b[b]
            conf = sum_b[b] / n_b[b]
            gap = acc - conf
            if gap > 0:
                direction = "underconfident"
            elif gap < 0:
                direction = "overconfident"
            else:
                direction = "calibrated"
            recs.append({
                "index": b,
                "lower": lower,
                "upper": upper,
                "n": n_b[b],
                "positives": pos_b[b],
                "mean_confidence": conf,
                "accuracy": acc,
                "gap": gap,
                "abs_gap": abs(gap),
                "direction": direction,
            })
        else:
            recs.append({
                "index": b,
                "lower": lower,
                "upper": upper,
                "n": 0,
                "positives": 0,
                "mean_confidence": None,
                "accuracy": None,
                "gap": None,
                "abs_gap": None,
                "direction": "empty",
            })
    return recs


def brier_score(confs: list[float], labels: list[int]) -> float:
    return sum((p - y) ** 2 for p, y in zip(confs, labels)) / len(confs)


def build_summary(confs: list[float], labels: list[int], bins: int,
                  source: str = "synthetic") -> dict:
    recs = bin_records(confs, labels, bins)
    populated = [r for r in recs if r["n"]]
    total = len(confs)
    ece = sum(r["n"] / total * r["abs_gap"] for r in populated)
    mce = max(r["abs_gap"] for r in populated)
    worst = max(populated, key=lambda r: (r["abs_gap"], -r["index"]))
    mean_conf = sum(confs) / total
    accuracy = sum(labels) / total
    return {
        "schema": SCHEMA,
        "source": source,
        "n": total,
        "bins": bins,
        "nonempty_bins": len(populated),
        "ece": ece,
        "mce": mce,
        "brier": brier_score(confs, labels),
        "mean_confidence": mean_conf,
        "accuracy": accuracy,
        "signed_overconfidence": mean_conf - accuracy,
        "worst_bin": {"index": worst["index"], "abs_gap": worst["abs_gap"],
                      "direction": worst["direction"]},
        "bin_records": recs,
        "laws": LAWS,
    }


# ---------------------------------------------------------------------- SVG

W, H = 880, 620
X0, X1 = 96, 536          # square plot area (440 px)
Y0, Y1 = 96, 536
LEGEND_X = 574


def _f(v: float) -> str:
    """1-decimal coordinate, never '-0.0'."""
    s = f"{round(v, 1):.1f}"
    return "0.0" if s == "-0.0" else s


def _x(p: float) -> float:
    return X0 + p * (X1 - X0)


def _y(a: float) -> float:
    return Y1 - a * (Y1 - Y0)


def _pct(x: float, nd: int = 1) -> str:
    return f"{100.0 * x:.{nd}f}"


def render_svg(summary: dict) -> str:
    populated = [r for r in summary["bin_records"] if r["n"]]
    title = "Reliability diagram: empirical accuracy vs stated confidence"
    desc = (
        f"Reliability diagram over {summary['n']} predictions in "
        f"{summary['bins']} equal-width bins ({summary['nonempty_bins']} "
        f"populated). ECE {summary['ece']:.4f}, MCE {summary['mce']:.4f}, "
        f"Brier {summary['brier']:.4f}. "
        + "; ".join(
            f"bin {r['index']} [{_pct(r['lower'], 0)}-{_pct(r['upper'], 0)}%] "
            f"n={r['n']}: confidence {_pct(r['mean_confidence'])}%, "
            f"accuracy {_pct(r['accuracy'])}%, gap {_pct(r['gap'])} pp "
            f"{r['direction']}" for r in populated)
        + ". The dashed 45-degree line is perfect calibration.")
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" '
        f'aria-labelledby="rd-title rd-desc">',
        f'<title id="rd-title">{title}</title>',
        f'<desc id="rd-desc">{desc}</desc>',
        f'<rect width="{W}" height="{H}" fill="{BG}"/>',
        f'<rect x="{X0 - 48}" y="{Y0 - 34}" width="{X1 - X0 + 96}" '
        f'height="{Y1 - Y0 + 86}" rx="10" fill="{PANEL}" stroke="{GRID}"/>',
    ]
    # gridlines + axis labels at 0/25/50/75/100 on both axes
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        gx, gy = _x(frac), _y(frac)
        out.append(
            f'<line x1="{_f(gx)}" y1="{Y0}" x2="{_f(gx)}" y2="{Y1}" '
            f'stroke="{GRID}" stroke-width="1"/>')
        out.append(
            f'<line x1="{X0}" y1="{_f(gy)}" x2="{X1}" y2="{_f(gy)}" '
            f'stroke="{GRID}" stroke-width="1"/>')
        out.append(
            f'<text x="{X0 - 8}" y="{_f(gy + 4)}" fill="{MUTED}" '
            f'font-size="11" font-family="monospace" text-anchor="end">'
            f'{round(100 * frac)}%</text>')
        out.append(
            f'<text x="{_f(gx)}" y="{Y1 + 18}" fill="{MUTED}" font-size="11" '
            f'font-family="monospace" text-anchor="middle">'
            f'{round(100 * frac)}%</text>')
    # axis titles (words, not colour)
    out.append(
        f'<text x="{_f((X0 + X1) / 2)}" y="{Y1 + 40}" fill="{TEXT}" '
        f'font-size="12" font-family="monospace" text-anchor="middle">'
        f'mean stated confidence</text>')
    out.append(
        f'<text x="{X0 - 40}" y="{_f((Y0 + Y1) / 2)}" fill="{TEXT}" '
        f'font-size="12" font-family="monospace" text-anchor="middle" '
        f'transform="rotate(-90 {X0 - 40} {_f((Y0 + Y1) / 2)})">'
        f'empirical accuracy</text>')
    # 45-degree perfect-calibration reference (dashed = pattern, not colour)
    out.append(
        f'<line x1="{_f(_x(0.0))}" y1="{_f(_y(0.0))}" x2="{_f(_x(1.0))}" '
        f'y2="{_f(_y(1.0))}" stroke="{MUTED}" stroke-width="2" '
        f'stroke-dasharray="6 5"/>')
    # reliability curve through populated bins, ascending confidence
    if len(populated) > 1:
        pts = " ".join(
            f"{_f(_x(r['mean_confidence']))},{_f(_y(r['accuracy']))}"
            for r in populated)
        out.append(
            f'<polyline points="{pts}" fill="none" stroke="{ACCENT}" '
            f'stroke-width="2"/>')
    # per-bin gap connector + marker + tooltip
    for r in populated:
        cx, cy = _x(r["mean_confidence"]), _y(r["accuracy"])
        out.append(
            f'<line x1="{_f(cx)}" y1="{_f(_y(r["mean_confidence"]))}" '
            f'x2="{_f(cx)}" y2="{_f(cy)}" stroke="{GOOD}" stroke-width="3"/>')
        out.append(
            f'<circle cx="{_f(cx)}" cy="{_f(cy)}" r="6" fill="{ACCENT}" '
            f'stroke="{BG}" stroke-width="1.5"><title>bin {r["index"]} '
            f'[{_pct(r["lower"], 0)}-{_pct(r["upper"], 0)}%] n={r["n"]}: '
            f'confidence {_pct(r["mean_confidence"])}%, accuracy '
            f'{_pct(r["accuracy"])}%, gap {_pct(r["gap"])} pp '
            f'{r["direction"]}</title></circle>')
    # legend: shape + pattern + words
    out.append(
        f'<line x1="{LEGEND_X}" y1="{Y0 + 6}" x2="{LEGEND_X + 28}" '
        f'y2="{Y0 + 6}" stroke="{MUTED}" stroke-width="2" '
        f'stroke-dasharray="6 5"/>')
    out.append(
        f'<text x="{LEGEND_X + 36}" y="{Y0 + 10}" fill="{TEXT}" '
        f'font-size="12" font-family="monospace">perfect calibration</text>')
    out.append(
        f'<line x1="{LEGEND_X}" y1="{Y0 + 30}" x2="{LEGEND_X + 28}" '
        f'y2="{Y0 + 30}" stroke="{ACCENT}" stroke-width="2"/>')
    out.append(
        f'<text x="{LEGEND_X + 36}" y="{Y0 + 34}" fill="{TEXT}" '
        f'font-size="12" font-family="monospace">reliability curve</text>')
    out.append(
        f'<circle cx="{LEGEND_X + 14}" cy="{Y0 + 54}" r="6" fill="{ACCENT}" '
        f'stroke="{BG}" stroke-width="1.5"/>')
    out.append(
        f'<text x="{LEGEND_X + 36}" y="{Y0 + 58}" fill="{TEXT}" '
        f'font-size="12" font-family="monospace">bin (mean conf, acc)</text>')
    out.append(
        f'<line x1="{LEGEND_X + 14}" y1="{Y0 + 72}" x2="{LEGEND_X + 14}" '
        f'y2="{Y0 + 86}" stroke="{GOOD}" stroke-width="3"/>')
    out.append(
        f'<text x="{LEGEND_X + 36}" y="{Y0 + 84}" fill="{TEXT}" '
        f'font-size="12" font-family="monospace">calibration gap</text>')
    # metrics block (numbers as text — the accessible reading path)
    metrics = [
        f"n = {summary['n']}",
        f"bins = {summary['bins']} ({summary['nonempty_bins']} populated)",
        f"ECE = {summary['ece']:.4f}",
        f"MCE = {summary['mce']:.4f}",
        f"Brier = {summary['brier']:.4f}",
        f"mean conf = {_pct(summary['mean_confidence'])}%",
        f"accuracy = {_pct(summary['accuracy'])}%",
        f"worst bin = {summary['worst_bin']['index']} "
        f"({summary['worst_bin']['direction']})",
    ]
    for i, line in enumerate(metrics):
        out.append(
            f'<text x="{LEGEND_X}" y="{Y0 + 130 + i * 20}" fill="{TEXT}" '
            f'font-size="12" font-family="monospace">{line}</text>')
    origin = ("synthetic census" if summary["source"] == "synthetic"
              else "measured input")
    out.append(
        f'<text x="{X0 - 40}" y="{H - 14}" fill="{MUTED}" font-size="10.5" '
        f'font-family="monospace">source: {summary["source"]} - '
        f'{origin}, equal-width bins - '
        f'ECE {_pct(summary["ece"], 2)}%</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- artifacts


def load_dataset(path: Path | None) -> tuple[dict, str]:
    if path is None:
        return synthetic_dataset(), "synthetic"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc}") from exc
    return raw, f"input:{path.name}"


def write_artifacts(out_dir: Path, dataset: dict, summary: dict,
                    svg: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "json": out_dir / "reliability_summary.json",
        "svg": out_dir / "reliability_diagram.svg",
        "predictions": out_dir / "predictions.json",
    }
    paths["json"].write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    paths["svg"].write_text(svg, encoding="utf-8")
    paths["predictions"].write_text(
        json.dumps(dataset, ensure_ascii=False) + "\n", encoding="utf-8")
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", default=None,
                    help="confidence/label JSON (default: synthetic census)")
    ap.add_argument("--bins", type=int, default=DEFAULT_BINS)
    ap.add_argument("--ece-max", type=float, default=DEFAULT_ECE_MAX,
                    help="ECE threshold; above it the run exits 2")
    ap.add_argument("--out-dir", default=str(RUN_DIR))
    ap.add_argument("--json", action="store_true",
                    help="print the summary envelope instead of the census line")
    args = ap.parse_args(argv)
    try:
        dataset, source = load_dataset(
            Path(args.input) if args.input else None)
        confs, labels = validate_dataset(dataset)
        summary = build_summary(confs, labels, args.bins, source=source)
    except (ValueError, OSError) as exc:
        print(f"reliability_diagram_svg: {exc}", file=sys.stderr)
        return 1
    svg = render_svg(summary)
    write_artifacts(Path(args.out_dir), dataset, summary, svg)
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"RELIABILITY: n={summary['n']} bins={summary['bins']} "
              f"populated={summary['nonempty_bins']} | "
              f"ECE {summary['ece']:.4f} MCE {summary['mce']:.4f} "
              f"Brier {summary['brier']:.4f} | "
              f"worst_bin={summary['worst_bin']['index']} "
              f"({summary['worst_bin']['direction']}) | "
              f"wrote reliability_diagram.svg, reliability_summary.json, "
              f"predictions.json to {args.out_dir}")
    return 2 if summary["ece"] > args.ece_max else 0


if __name__ == "__main__":
    sys.exit(main())
