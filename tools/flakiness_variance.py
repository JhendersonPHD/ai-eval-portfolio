#!/usr/bin/env python3
"""Wave 78 (2026-12-21) — eval-suite flakiness & variance detector.

Standalone, stdlib-only, offline, deterministic: scores a FIXED synthetic
repeated-run eval census (10 cases x 6 runs, literal "P"/"F" outcome strings
— no RNG, no clock), computes per-case pass@k variance (the Codex-paper
unbiased estimator ``1 - C(n-c, k) / C(n, k)``, Chen et al. 2021), flags
UNSTABLE cases, and writes a dark-mode accessible SVG report plus a JSON
summary to ``runs/flakiness-variance/`` (house RUN_DIR convention).

Laws (all pinned, section 81 of the report):
  - pass@k is the UNBIASED estimator 1 - C(n-c,k)/C(n,k); pass@1 == c/n.
  - a case is UNSTABLE iff 0 < c < n (it flips at least once across runs);
    flips = transitions between CONSECUTIVE runs.
  - HIGH-VARIANCE band is inclusive [0.25, 0.75] on the empirical pass rate
    (Bernoulli variance rate*(1-rate) >= 0.1875 at the band edges).
  - suite variance of per-run pass rates is the SAMPLE variance (ddof=1,
    statistics.variance); means are statistics.fmean.
  - SVG accessibility follows the wave-77 law set: role=img +
    aria-labelledby over real <title>/<desc> ids; shape encodes outcome
    (pass = GOOD circle, fail = MUTED square) so colour alone never carries
    the series; unstable rows get DIRECT text annotations.

Synthetic data: the outcome table below is a fixed literal — every byte of
every artifact is reproducible.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "flakiness-variance"

# Dark-mode palette — the tool_schema_eval.py / wave-77 house tokens.
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"
WARN = "#fbbf24"

SCHEMA = "l3-portfolio/flakiness-variance/v1"
PASS_AT_K = 3
VAR_BAND = (0.25, 0.75)  # inclusive high-variance band on the pass rate

# Synthetic repeated-run census: (case name, outcome per run, P=fail).
# 10 cases x 6 runs. Designed to exercise every law: two always-pass, one
# always-fail, borderline, mid-band, single-flip near-stable, multi-flip.
SYNTHETIC_CASES = [
    ("golden-harness",  "PPPPPP"),
    ("edge-unicode",    "PPPPPP"),
    ("always-fail",     "FFFFFF"),
    ("cold-start",      "FFPPPP"),
    ("flaky-regex",     "PFPFPF"),
    ("timeout-judge",   "FFFFFP"),
    ("nearly-stable",   "PPPPPF"),
    ("latency-budget",  "PPFPPF"),
    ("schema-drift",    "FPPPPF"),
    ("judge-degenerate", "PPPPPF"),
]

LAWS = [
    "pass@k = 1 - C(n-c,k)/C(n,k) (Codex paper unbiased estimator); pass@1 == c/n; k>n -> 1 if c>0 else 0; mean pass@1 over cases == mean per-run pass rate (full grid)",
    "UNSTABLE iff 0 < c < n; flips = transitions between consecutive runs",
    "HIGH-VARIANCE band is inclusive [0.25, 0.75] on the empirical pass rate",
    "suite variance = SAMPLE variance (ddof=1) of per-run pass rates; means via fmean",
]


# ------------------------------------------------------------------ maths


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimator (Chen et al. 2021): 1 - C(n-c,k)/C(n,k)."""
    if n <= 0:
        return 0.0
    if k <= 0:
        return 0.0
    if c > n:
        c = n
    if k > n:
        # comb(n-c, k) == 0 == comb(n, k); by convention the estimator is 1
        # when any sample passed, else 0.
        return 1.0 if c > 0 else 0.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def flip_count(outcomes: str) -> int:
    """Transitions between consecutive runs (P<->F)."""
    return sum(1 for a, b in zip(outcomes, outcomes[1:]) if a != b)


def case_stats(name: str, outcomes: str, k: int = PASS_AT_K) -> dict:
    n = len(outcomes)
    c = outcomes.count("P")
    rate = c / n if n else 0.0
    lo, hi = VAR_BAND
    return {
        "name": name,
        "n": n,
        "c": c,
        "pass_rate": rate,
        "pass_at_1": rate,
        "pass_at_k": pass_at_k(n, c, k),
        "k": k,
        "bernoulli_variance": rate * (1.0 - rate),
        "flips": flip_count(outcomes),
        "unstable": 0 < c < n,
        "high_variance": lo <= rate <= hi,
        "outcomes": outcomes,
    }


def build_summary(cases: list[tuple[str, str]] | None = None) -> dict:
    """The JSON summary envelope — deterministic (no clock, no RNG)."""
    cases = cases if cases is not None else SYNTHETIC_CASES
    rows = [case_stats(name, outcomes) for name, outcomes in cases]
    runs = len(cases[0][1]) if cases else 0
    run_rates = []
    for r in range(runs):
        col = [row["outcomes"][r] for row in rows]
        run_rates.append(col.count("P") / len(col) if col else 0.0)
    unstable = [row["name"] for row in rows if row["unstable"]]
    high_var = [row["name"] for row in rows if row["high_variance"]]
    return {
        "schema": SCHEMA,
        "tool": "tools/flakiness_variance.py",
        "data_kind": "synthetic — fixed literal outcome table, no RNG, no clock",
        "k": PASS_AT_K,
        "variance_band": list(VAR_BAND),
        "census": {"cases": len(rows), "runs": runs},
        "counts": {
            "unstable": len(unstable),
            "high_variance": len(high_var),
            "stable": len(rows) - len(unstable),
        },
        "unstable_cases": unstable,
        "high_variance_cases": high_var,
        "cases": rows,
        "suite": {
            "run_pass_rates": run_rates,
            "mean_run_pass_rate": statistics.fmean(run_rates) if run_rates else 0.0,
            "variance_run_pass_rate": (statistics.variance(run_rates)
                                       if len(run_rates) > 1 else 0.0),
            "mean_pass_at_1": statistics.fmean([r["pass_at_1"] for r in rows]) if rows else 0.0,
            "mean_pass_at_k": statistics.fmean([r["pass_at_k"] for r in rows]) if rows else 0.0,
        },
        "palette": {"bg": BG, "panel": PANEL, "grid": GRID, "text": TEXT,
                    "muted": MUTED, "accent": ACCENT, "good": GOOD, "warn": WARN},
        "laws": LAWS,
    }


# -------------------------------------------------------------------- SVG


def render_svg(cases: list[tuple[str, str]] | None = None) -> str:
    """Dark-mode accessible flakiness report. Deterministic bytes."""
    summary = build_summary(cases)
    rows = summary["cases"]
    runs = summary["census"]["runs"]
    unstable = summary["unstable_cases"]
    high_var = summary["high_variance_cases"]

    W = 980
    row_h = 34
    label_x = 190
    cell_w = 46
    grid_x = label_x + 8
    grid_top = 132
    grid_h = row_h * len(rows)
    p2_top = grid_top + grid_h + 84
    H = p2_top + 210

    title = "Eval-suite flakiness: repeated-run outcome grid and per-run pass rate"
    desc = (f"{summary['census']['cases']} eval cases over {runs} repeated runs "
            f"(synthetic fixed table). {summary['counts']['unstable']} cases are "
            f"UNSTABLE ({', '.join(unstable)}); "
            f"{summary['counts']['high_variance']} sit in the high-variance band "
            f"[0.25, 0.75] ({', '.join(high_var)}). Marks: circle = pass, square = "
            f"fail — shape, not colour, carries the outcome. Mean pass@{summary['k']} "
            f"{summary['suite']['mean_pass_at_k']:.3f} vs mean pass@1 "
            f"{summary['suite']['mean_pass_at_1']:.3f}.")
    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" role="img" '
        f'aria-labelledby="flakiness-title flakiness-desc">',
        f' <title id="flakiness-title">{title}</title>',
        f' <desc id="flakiness-desc">{desc}</desc>',
        f' <rect width="{W}" height="{H}" fill="{BG}"/>',
        f' <text x="40" y="42" fill="{TEXT}" font-family="sans-serif" '
        f'font-size="20" font-weight="600">Flakiness &amp; variance — '
        f'{summary["census"]["cases"]} cases x {runs} runs</text>',
        f' <text x="40" y="66" fill="{MUTED}" font-family="sans-serif" '
        f'font-size="13">unstable {summary["counts"]["unstable"]} · high-variance '
        f'{summary["counts"]["high_variance"]} · mean pass@1 '
        f'{summary["suite"]["mean_pass_at_1"]:.3f} · mean pass@{summary["k"]} '
        f'{summary["suite"]["mean_pass_at_k"]:.3f} · suite run-rate variance '
        f'{summary["suite"]["variance_run_pass_rate"]:.4f}</text>',
    ]

    # Column headers (run numbers).
    for r in range(runs):
        cx = grid_x + r * cell_w + cell_w / 2
        out.append(f' <text x="{cx:.1f}" y="{grid_top - 10}" fill="{MUTED}" '
                   f'font-family="sans-serif" font-size="11" '
                   f'text-anchor="middle">run {r + 1}</text>')

    # Panel 1 — case x run outcome grid, shape-encoded.
    for i, row in enumerate(rows):
        y = grid_top + i * row_h
        out.append(f' <text x="{label_x}" y="{y + 17}" fill="{TEXT}" '
                   f'font-family="sans-serif" font-size="12" '
                   f'text-anchor="end">{row["name"]}</text>')
        if row["unstable"]:
            tag = "UNSTABLE"
            if row["high_variance"]:
                tag += " HIGH-VAR"
            note = (f'{tag} — {row["c"]}/{row["n"]} pass, '
                    f'{row["flips"]} flip{"s" if row["flips"] != 1 else ""}')
            out.append(f' <text x="{grid_x + runs * cell_w + 12}" y="{y + 17}" '
                       f'fill="{WARN}" font-family="sans-serif" font-size="11">'
                       f'{note}</text>')
        for r, ch in enumerate(row["outcomes"]):
            cx = grid_x + r * cell_w + cell_w / 2
            cy = y + row_h / 2 - 3
            if ch == "P":
                out.append(f' <circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" '
                           f'fill="{GOOD}"><title>{row["name"]} run {r + 1}: '
                           f'pass</title></circle>')
            else:
                out.append(f' <rect x="{cx - 5.5:.1f}" y="{cy - 5.5:.1f}" '
                           f'width="11" height="11" fill="{MUTED}">'
                           f'<title>{row["name"]} run {r + 1}: fail</title></rect>')

    # Panel 2 — per-run suite pass rate line + mean reference.
    p2_left, p2_right = 90, 900
    rates = summary["suite"]["run_pass_rates"]
    mean = summary["suite"]["mean_run_pass_rate"]
    out.append(f' <text x="{p2_left}" y="{p2_top - 8}" fill="{TEXT}" '
               f'font-family="sans-serif" font-size="13">per-run suite pass '
               f'rate (mean {mean:.3f}, dashed)</text>')
    out.append(f' <rect x="{p2_left}" y="{p2_top}" width="{p2_right - p2_left}" '
               f'height="150" fill="{PANEL}" stroke="{GRID}"/>')

    def sx(r: int) -> float:
        return p2_left + 20 + (r / max(runs - 1, 1)) * (p2_right - p2_left - 40)

    def sy(rate: float) -> float:
        return p2_top + 140 - rate * 130

    mean_y = sy(mean)
    out.append(f' <line x1="{p2_left}" y1="{mean_y:.1f}" x2="{p2_right}" '
               f'y2="{mean_y:.1f}" stroke="{MUTED}" stroke-width="1" '
               f'stroke-dasharray="6 4"/>')
    pts = [(sx(r), sy(v), v, r) for r, v in enumerate(rates)]
    path = " ".join(f'{"M" if i == 0 else "L"}{x:.1f},{y:.1f}'
                    for i, (x, y, _, _) in enumerate(pts))
    out.append(f' <path d="{path}" fill="none" stroke="{ACCENT}" '
               f'stroke-width="2"/>')
    for x, y, v, r in pts:
        out.append(f' <circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{ACCENT}">'
                   f'<title>run {r + 1}: pass rate {v:.2f}</title></circle>')
        out.append(f' <text x="{x:.1f}" y="{y - 9:.1f}" fill="{TEXT}" '
                   f'font-family="sans-serif" font-size="10" '
                   f'text-anchor="middle">{v:.2f}</text>')
    out.append(f' <text x="{p2_left}" y="{p2_top + 168}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="11">run 1 → run '
               f'{runs} · vertical: suite pass rate 0 → 1</text>')

    # Legend (wave-77 swatch law: 9px squares, r=6 circles).
    ly = H - 26
    out.append(f' <circle cx="{p2_left + 6}" cy="{ly}" r="6" fill="{GOOD}"/>')
    out.append(f' <text x="{p2_left + 22}" y="{ly + 4}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12">pass (circle)</text>')
    out.append(f' <rect x="{p2_left + 140}" y="{ly - 4.5}" width="9" '
               f'height="9" fill="{MUTED}"/>')
    out.append(f' <text x="{p2_left + 158}" y="{ly + 4}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12">fail (square)</text>')
    out.append(f' <text x="{p2_left + 300}" y="{ly + 4}" fill="{WARN}" '
               f'font-family="sans-serif" font-size="12">UNSTABLE / HIGH-VAR '
               f'direct annotation</text>')
    out.append(f' <line x1="{p2_left + 560}" y1="{ly}" x2="{p2_left + 600}" '
               f'y2="{ly}" stroke="{MUTED}" stroke-width="1" '
               f'stroke-dasharray="6 4"/>')
    out.append(f' <text x="{p2_left + 610}" y="{ly + 4}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12">mean run pass rate</text>')
    out.append("</svg>\n")
    return "\n".join(out)


# ------------------------------------------------------------------- CLI


def write_artifacts(out_dir: Path,
                    cases: list[tuple[str, str]] | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = build_summary(cases)
    json_path = out_dir / "flakiness_summary.json"
    svg_path = out_dir / "flakiness_report.svg"
    json_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    svg_path.write_text(render_svg(cases), encoding="utf-8")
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
        print(f'FLAKINESS: cases={summary["census"]["cases"]} '
              f'runs={summary["census"]["runs"]} k={summary["k"]} | '
              f'unstable={summary["counts"]["unstable"]} '
              f'high_variance={summary["counts"]["high_variance"]} | '
              f'unstable_cases={", ".join(summary["unstable_cases"])} | '
              f'wrote {paths["svg"].name} + {paths["json"].name} to {args.out_dir}')
    return 0


if __name__ == "__main__":
    sys.exit(main())