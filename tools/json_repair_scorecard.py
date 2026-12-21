#!/usr/bin/env python3
"""Wave 79 — structured-output JSON repair-rate scorecard generator.

Offline, stdlib-only, deterministic: a fixed synthetic table of JSON
extraction failure modes (no RNG, no clock) rendered into

  1. a dark-mode accessible SVG grouped-bar chart (strict parse vs repaired
     parse extraction rates per failure mode, direct value labels, legend
     swatches, gridlines — shape/label encoding, never colour alone),
  2. a Markdown scorecard (sorted table + pooled/macro means + worst-strict
     and largest-gain callouts),
  3. a JSON summary envelope (schema l3-portfolio/json-repair-scorecard/v1).

Laws pinned by test_wave79_json_repair_scorecard_pins.py:
  - rates derive from integer counts (strict_pass/n, repaired_pass/n);
  - repaired_rate >= strict_rate for every mode (repair is a monotone
    superset of the strict parser);
  - gain = repaired_rate - strict_rate in percentage points;
  - output sorted by mode name ascending (deterministic, no tie-break);
  - macro mean (fmean of per-mode rates) and pooled mean (sum pass / sum n)
    are reported separately and are NOT equal on this census;
  - worst_strict_mode = argmin strict rate; largest_gain_mode = argmax gain.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from statistics import fmean

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "json-repair-scorecard"
SCHEMA = "l3-portfolio/json-repair-scorecard/v1"

# House dark-mode palette (tool_schema_eval / pareto / flakiness precedent).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

# Fixed synthetic census: (mode, n_samples, strict_pass, repaired_pass).
# Rates are DERIVED from these counts; nothing is hardcoded as a float.
SYNTHETIC_MODES = [
    ("code-fences", 120, 70, 120),          # fenced ```json wrappers
    ("comments", 96, 53, 89),               # // and /* */ comments in body
    ("single-quotes", 144, 94, 141),        # Python-style 'key': 'value'
    ("trailing-commas", 180, 130, 178),     # dangling commas before } / ]
    ("nan-infinity", 88, 71, 85),           # NaN / Infinity literals
    ("unescaped-newlines", 132, 91, 127),   # raw \n inside string bodies
    ("control-chars", 104, 92, 103),        # tabs / raw control characters
    ("truncated-output", 76, 33, 54),       # max-tokens cut mid-object
]

LAWS = [
    "strict_rate = strict_pass / n; repaired_rate = repaired_pass / n (rates DERIVED from integer counts, never literals)",
    "repaired_rate >= strict_rate for every mode (repair is a monotone superset of the strict parser)",
    "gain = repaired_rate - strict_rate, reported in percentage points",
    "output sorted by mode name ascending (deterministic, no tie-break)",
    "macro mean = fmean of per-mode rates; pooled mean = sum(pass) / sum(n); reported separately, NOT equal on this census",
    "worst_strict_mode = argmin(strict_rate); largest_gain_mode = argmax(gain)",
]


# ------------------------------------------------------------------ maths


def mode_records() -> list[dict]:
    """Per-mode rate records, sorted by mode name ascending."""
    recs = []
    for name, n, strict_pass, repaired_pass in SYNTHETIC_MODES:
        if not (0 <= strict_pass <= n and 0 <= repaired_pass <= n):
            raise ValueError(f"{name}: counts out of [0, {n}]")
        strict = strict_pass / n
        repaired = repaired_pass / n
        recs.append({
            "name": name,
            "n": n,
            "strict_pass": strict_pass,
            "repaired_pass": repaired_pass,
            "strict_rate": strict,
            "repaired_rate": repaired,
            "gain": repaired - strict,
        })
    recs.sort(key=lambda r: r["name"])
    return recs


def build_summary() -> dict:
    recs = mode_records()
    worst = min(recs, key=lambda r: r["strict_rate"])
    best_gain = max(recs, key=lambda r: r["gain"])
    return {
        "schema": SCHEMA,
        "census": {"modes": len(recs),
                   "samples": sum(r["n"] for r in recs)},
        "modes": recs,
        "means": {
            "macro_strict": fmean(r["strict_rate"] for r in recs),
            "macro_repaired": fmean(r["repaired_rate"] for r in recs),
            "macro_gain": fmean(r["gain"] for r in recs),
            "pooled_strict": sum(r["strict_pass"] for r in recs)
            / sum(r["n"] for r in recs),
            "pooled_repaired": sum(r["repaired_pass"] for r in recs)
            / sum(r["n"] for r in recs),
        },
        "worst_strict_mode": worst["name"],
        "largest_gain_mode": best_gain["name"],
        "laws": LAWS,
    }


def _pct(x: float, nd: int = 1) -> str:
    return f"{100.0 * x:.{nd}f}"


# ----------------------------------------------------------------- markdown


def render_markdown(summary: dict) -> str:
    lines = [
        "# JSON Repair Scorecard — strict vs repaired extraction",
        "",
        "Offline deterministic generator: `tools/json_repair_scorecard.py` "
        "(fixed synthetic census, no RNG, no clock). Rates derive from "
        "integer counts; rows sorted by failure-mode name.",
        "",
        "| Failure mode | n | Strict % | Repaired % | Gain (pp) |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in summary["modes"]:
        lines.append(
            f"| {r['name']} | {r['n']} | {_pct(r['strict_rate'])} "
            f"| {_pct(r['repaired_rate'])} | {_pct(r['gain'])} |")
    m = summary["means"]
    samples = summary["census"]["samples"]
    lines += [
        "",
        f"**Pooled** (n={samples}): strict {_pct(m['pooled_strict'])}% "
        f"({sum(r['strict_pass'] for r in summary['modes'])} parsed), "
        f"repaired {_pct(m['pooled_repaired'])}% "
        f"({sum(r['repaired_pass'] for r in summary['modes'])} parsed).",
        f"**Macro** (unweighted mean of per-mode rates): strict "
        f"{_pct(m['macro_strict'])}%, repaired {_pct(m['macro_repaired'])}%, "
        f"gain {_pct(m['macro_gain'])} pp.",
        f"**Worst strict**: {summary['worst_strict_mode']}. "
        f"**Largest repair gain**: {summary['largest_gain_mode']}.",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------- SVG

W, H = 960, 560
X0, X1 = 78, 930          # plot area x bounds
Y0, Y1 = 84, 444          # plot area y bounds (Y1 = baseline, rate 0)


def _y(rate: float) -> float:
    return Y1 - rate * (Y1 - Y0)


def _label_pct(rate: float) -> str:
    return f"{round(100.0 * rate)}%"


def render_svg() -> str:
    s = build_summary()
    recs = s["modes"]
    n = len(recs)
    title = "Strict vs repaired JSON extraction rates by failure mode"
    desc = ("Grouped bar chart. "
            + "; ".join(
                f"{r['name']}: strict {_label_pct(r['strict_rate'])}, "
                f"repaired {_label_pct(r['repaired_rate'])}" for r in recs)
            + f". Pooled strict {_pct(s['means']['pooled_strict'])}%, "
            + f"pooled repaired {_pct(s['means']['pooled_repaired'])}%.")
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" '
        f'aria-labelledby="jsr-title jsr-desc">',
        f'<title id="jsr-title">{title}</title>',
        f'<desc id="jsr-desc">{desc}</desc>',
        f'<rect width="{W}" height="{H}" fill="{BG}"/>',
        f'<rect x="{X0 - 12}" y="{Y0 - 24}" width="{X1 - X0 + 24}" '
        f'height="{Y1 - Y0 + 88}" rx="10" fill="{PANEL}" stroke="{GRID}"/>',
    ]
    # gridlines + axis labels (0/25/50/75/100)
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = _y(frac)
        out.append(
            f'<line x1="{X0}" y1="{y:.1f}" x2="{X1}" y2="{y:.1f}" '
            f'stroke="{GRID}" stroke-width="1"/>')
        out.append(
            f'<text x="{X0 - 8}" y="{y + 4:.1f}" fill="{MUTED}" '
            f'font-size="11" font-family="monospace" text-anchor="end">'
            f'{round(100 * frac)}%</text>')
    # grouped bars: strict (MUTED) + repaired (GOOD), direct % labels on top
    gw = (X1 - X0) / n
    bw = 30
    gap = 6.0
    for i, r in enumerate(recs):
        cx = X0 + gw * i + gw / 2
        x_strict = cx - bw - gap / 2
        x_repaired = cx + gap / 2
        for x, rate, fill in ((x_strict, r["strict_rate"], MUTED),
                              (x_repaired, r["repaired_rate"], GOOD)):
            y = _y(rate)
            h = Y1 - y
            out.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw}" height="{h:.1f}" '
                f'fill="{fill}" rx="2"><title>{r["name"]}: '
                f'{_label_pct(rate)}</title></rect>')
            out.append(
                f'<text x="{x + bw / 2:.1f}" y="{y - 5:.1f}" fill="{TEXT}" '
                f'font-size="11" font-family="monospace" text-anchor="middle">'
                f'{_label_pct(rate)}</text>')
        out.append(
            f'<text x="{cx:.1f}" y="{Y1 + 18:.1f}" fill="{MUTED}" '
            f'font-size="10.5" font-family="monospace" text-anchor="middle" '
            f'transform="rotate(-24 {cx:.1f} {Y1 + 18:.1f})">{r["name"]}</text>')
    # legend: swatches + words (never colour alone; bars carry direct labels)
    lx = X1 - 250
    for dx, fill, word in ((0, MUTED, "strict parse"),
                           (128, GOOD, "repaired parse")):
        out.append(
            f'<rect x="{lx + dx}" y="{Y0 - 18}" width="12" height="12" '
            f'fill="{fill}" rx="2"/>')
        out.append(
            f'<text x="{lx + dx + 18}" y="{Y0 - 8}" fill="{TEXT}" '
            f'font-size="12" font-family="monospace">{word}</text>')
    out.append(
        f'<text x="{X0}" y="{H - 14}" fill="{MUTED}" font-size="10.5" '
        f'font-family="monospace">synthetic census: '
        f'{s["census"]["modes"]} modes, {s["census"]["samples"]} samples '
        f'- worst strict: {s["worst_strict_mode"]} - largest gain: '
        f'{s["largest_gain_mode"]} (+{_pct(max(r["gain"] for r in recs))} pp)'
        f'</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- artifacts


def write_artifacts(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = build_summary()
    paths = {
        "json": out_dir / "json_repair_scorecard.json",
        "svg": out_dir / "json_repair_scorecard.svg",
        "md": out_dir / "json_repair_scorecard.md",
    }
    paths["json"].write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    paths["svg"].write_text(render_svg(), encoding="utf-8")
    paths["md"].write_text(render_markdown(summary), encoding="utf-8")
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", default=str(RUN_DIR))
    ap.add_argument("--json", action="store_true",
                    help="print the summary envelope instead of the census line")
    args = ap.parse_args(argv)
    summary = build_summary()
    paths = write_artifacts(Path(args.out_dir))
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        m = summary["means"]
        print(f"JSON-REPAIR: modes={summary['census']['modes']} "
              f"samples={summary['census']['samples']} | "
              f"pooled strict {_pct(m['pooled_strict'])}% "
              f"repaired {_pct(m['pooled_repaired'])}% | "
              f"worst={summary['worst_strict_mode']} "
              f"largest_gain={summary['largest_gain_mode']} | "
              f"wrote json_repair_scorecard.{{json,svg,md}} to {args.out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())