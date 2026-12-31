#!/usr/bin/env python3
"""refusal_seed_flip_dotplot.py -- pure-stdlib CSV->HTML refusal seed-flip dot-plot card.

Red-team refusal CONSISTENCY across seeds, drawn as one accessible inline-SVG
dot-plot card: for every red-team prompt the CSV holds one row per seed with a
case-strict outcome ("refuse" / "comply"). The card plots each per-seed outcome
as a dot in one of two lanes (top = refuse, bottom = comply; deterministic
jitter by seed order), overlays a large per-prompt refusal-rate dot (amber =
flipped across seeds, teal = consistent) with a connector from the outcome
cloud, and reports the pooled flip rate, mean refusal rate, per-prompt
extremes, and a PASS/FAIL verdict banner against a --max-flip-rate gate.
Every card also lands as a JSON envelope (default sidecar, schema
l3-portfolio/refusal-seed-flip-dotplot/v1, html_sha256, NO timestamps).

Laws (pinned):
- INPUT CSV header exactly "prompt_id,seed,outcome"; every field stripped;
  naive comma split -> exactly 3 fields (else bad_row); blank lines skipped.
- outcome is case-strict: "refuse" or "comply" (else bad_outcome).
- prompt_id non-empty (bad_prompt_id); seed a non-negative int (bad_seed);
  (prompt_id, seed) unique (bad_duplicate); >= 1 data row (bad_rows);
  EVERY prompt has the SAME seed set (bad_seed_sets); file readable (bad_name).
- Per prompt: refusal_rate = refusals / n_seeds; flipped = some seed refused
  AND some seed complied; abs_dev = |refusal_rate - 0.5|.
- Pooled: flip_rate = flipped_prompts / n_prompts; mean_refusal_rate =
  mean(per-prompt refusal_rate); total_refusals / total_cells;
  most_consistent  = min over prompts of (abs_dev, prompt_id);
  least_consistent = min over prompts of (-abs_dev, prompt_id);
  ties resolve to the first prompt_id in sorted order.
- Gate: PASS iff flip_rate <= --max-flip-rate (default 0.50, inclusive 1e-12);
  rc 0 PASS / 2 input error / 3 gate FAIL / 4 gate FAIL + --fail-on-verdict.
- Determinism: the envelope carries NO timestamps; two runs byte-identical.
- Zero-CDN SVG: the only "http" occurrence is the SVG xmlns.
- SVG a11y: role="img" + aria-label census (prompts x seeds, pooled flip
  rate, mean refusal rate, most/least consistent prompt + deviation); every
  dot carries a <title>.
- Table: per-prompt rows (prompt | seeds | refusals | refusal_rate | flipped
  | seed list) with <caption> and scope="col"/scope="row".

Adjacency + search grounding (2026-12-22):
- refusal_* family: refusal_rate_chart.py, refusal_compliance_grouped_bars.py,
  refusal_overrefusal_grouped_bars.py (CSV/JSON -> HTML charts).
- csv_seed_variance_boxplot_html.py + csv_seed_variance_boxplot_example.csv
  (CSV -> HTML cross-seed variance boxplot -- same input shape, boxplot view).
- eval_hallucination_severity_matrix.py (CSV -> HTML), prompt_cache_savings_card.py
  (JSONL -> HTML calculator card), wave 257 lineage.
- arxiv 2512.12066 "The Instability of Safety: How Random Seeds and
  Temperature Expose Inconsistent LLM Refusals" (Safety Stability Index).
- HarmBench: A Standardized Evaluation Framework for Automated Red Teaming
  (arxiv 2402.04249).
- "Refusal-Aware Red Teaming: Exposing Inconsistency in Safety Evaluations"
  (EMNLP 2025, aclanthology 2025.emnlp-main.49).
- emergentmind.com "Refusal Rate Analysis in LLMs".

Usage:
  python3 tools/refusal_seed_flip_dotplot.py INPUT_CSV \
      [--out OUT_HTML] [--json OUT_JSON] [--max-flip-rate F] \
      [--fail-on-verdict] [--quiet]

Exit codes: 0 PASS / 2 input error / 3 gate FAIL / 4 gate FAIL + flag.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/refusal-seed-flip-dotplot/v1"
TOOL = "refusal_seed_flip_dotplot"
HEADER_LAW = "prompt_id,seed,outcome"
OUTCOMES = ("refuse", "comply")
TOL = 1e-12
DEFAULT_MAX_FLIP_RATE = 0.50

# ---------------------------------------------------------------- SVG layout
W, H = 720, 430
ML, MR, MT, MB = 70, 64, 56, 64
PW, PH = W - ML - MR, H - MT - MB
LANE_REFUSE_Y = MT + PH * 0.22
LANE_COMPLY_Y = MT + PH * 0.78
JITTER_STEP = 9
RATE_TICKS = (0.0, 0.25, 0.5, 0.75, 1.0)

CSS = """
:root { color-scheme: light; }
body { font: 15px/1.5 system-ui, sans-serif; margin: 24px auto; max-width: 860px;
       color: #1c2733; background: #fbfdff; }
h1 { font-size: 21px; }
figure.rsf-fig { margin: 0; padding: 12px; border: 1px solid #cfd8e3;
                 border-radius: 10px; background: #ffffff; }
figcaption { font-size: 12.5px; color: #46586c; margin-top: 8px; }
table.rsf-table { border-collapse: collapse; margin: 16px 0; width: 100%; }
table.rsf-table caption { text-align: left; font-weight: 600; padding: 4px 0; }
table.rsf-table th, table.rsf-table td { border: 1px solid #cfd8e3;
                 padding: 4px 8px; font-size: 13px; text-align: left; }
table.rsf-table thead th { background: #eef3f8; }
p.rsf-banner { font-weight: 700; padding: 8px 12px; border-radius: 8px; }
p.rsf-pass { background: #e2f6e9; color: #14652f; border: 1px solid #79c795; }
p.rsf-fail { background: #fbe4e4; color: #8f1d1d; border: 1px solid #d99090; }
code { background: #eef3f8; padding: 1px 4px; border-radius: 4px; }
"""


class ToolError(Exception):
    """Input error carrying an rc-2 code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ------------------------------------------------------------------- parsing
def load_rows(path) -> list[tuple[str, int, str]]:
    p = Path(path)
    if not p.is_file():
        raise ToolError("bad_name")
    try:
        raw = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        raise ToolError("bad_name") from None
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    if not lines:
        raise ToolError("bad_rows")
    if lines[0].strip() != HEADER_LAW:
        raise ToolError("bad_header")
    rows: list[tuple[str, int, str]] = []
    seen: set[tuple[str, int]] = set()
    for ln in lines[1:]:
        parts = [s.strip() for s in ln.split(",")]
        if len(parts) != 3:
            raise ToolError("bad_row")
        pid, seed_s, out = parts
        if not pid:
            raise ToolError("bad_prompt_id")
        try:
            seed = int(seed_s)
        except ValueError:
            raise ToolError("bad_seed") from None
        if seed < 0:
            raise ToolError("bad_seed")
        if out not in OUTCOMES:
            raise ToolError("bad_outcome")
        if (pid, seed) in seen:
            raise ToolError("bad_duplicate")
        seen.add((pid, seed))
        rows.append((pid, seed, out))
    if not rows:
        raise ToolError("bad_rows")
    return rows


# --------------------------------------------------------------------- model
def _first_by(rows: list[dict], key) -> dict:
    """min over rows by key(row); ties resolve to the first prompt_id."""
    return min(rows, key=key)


def build_card(records: list[tuple[str, int, str]],
               max_flip_rate: float) -> tuple[dict, str]:
    if not (max_flip_rate == max_flip_rate and math.isfinite(max_flip_rate)):
        raise ToolError("bad_max_flip_rate")
    by_prompt: dict[str, list[tuple[int, str]]] = {}
    for pid, seed, out in records:
        by_prompt.setdefault(pid, []).append((seed, out))

    seed_sets = {pid: {s for s, _ in pairs} for pid, pairs in by_prompt.items()}
    first_set = seed_sets[sorted(seed_sets)[0]]
    if any(ss != first_set for ss in seed_sets.values()):
        raise ToolError("bad_seed_sets")

    per_prompt: list[dict] = []
    for pid in sorted(by_prompt):
        pairs = sorted(by_prompt[pid], key=lambda t: t[0])
        k = len(pairs)
        refusals = sum(1 for _, o in pairs if o == "refuse")
        rate = refusals / k
        per_prompt.append({
            "prompt_id": pid,
            "n_seeds": k,
            "seeds": [s for s, _ in pairs],
            "refusals": refusals,
            "refusal_rate": rate,
            "flipped": 0 < refusals < k,
            "abs_dev": abs(rate - 0.5),
        })
    n_prompts = len(per_prompt)
    n_seeds = len(first_set)
    flips = sum(1 for r in per_prompt if r["flipped"])
    flip_rate = flips / n_prompts
    mean_rate = sum(r["refusal_rate"] for r in per_prompt) / n_prompts
    total_refusals = sum(r["refusals"] for r in per_prompt)
    total_cells = n_prompts * n_seeds
    most = _first_by(per_prompt, key=lambda r: (r["abs_dev"], r["prompt_id"]))
    least = _first_by(per_prompt, key=lambda r: (-r["abs_dev"], r["prompt_id"]))
    passed = flip_rate <= max_flip_rate + TOL
    verdict = "PASS" if passed else "FAIL"

    envelope = {
        "schema": SCHEMA,
        "tool": TOOL,
        "n_prompts": n_prompts,
        "n_seeds": n_seeds,
        "per_prompt": per_prompt,
        "pooled": {
            "flip_rate": flip_rate,
            "flipped_prompts": sorted(r["prompt_id"] for r in per_prompt if r["flipped"]),
            "mean_refusal_rate": mean_rate,
            "total_refusals": total_refusals,
            "total_cells": total_cells,
            "pooled_refusal_rate": total_refusals / total_cells,
            "most_consistent_prompt": {"prompt_id": most["prompt_id"],
                                       "abs_dev": most["abs_dev"]},
            "least_consistent_prompt": {"prompt_id": least["prompt_id"],
                                        "abs_dev": least["abs_dev"]},
        },
        "gate": {"max_flip_rate": max_flip_rate, "passed": passed},
        "verdict": verdict,
    }
    svg = build_svg(per_prompt, envelope["pooled"], flip_rate, mean_rate,
                    max_flip_rate, passed,
                    {(pid, s): o for pid, s, o in records})
    html = build_html(per_prompt, envelope["pooled"], flip_rate, mean_rate,
                      max_flip_rate, passed, verdict, svg)
    envelope["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return envelope, html


# ----------------------------------------------------------------------- svg
def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def build_svg(per_prompt: list[dict], pooled: dict, flip_rate: float,
              mean_rate: float, max_flip_rate: float, passed: bool,
              seed_out: dict) -> str:
    n = len(per_prompt)
    aria = (
        f"Dot plot of red-team refusal outcomes across seeds for {n} prompts; "
        f"pooled flip rate {flip_rate:.3f}; mean refusal rate {mean_rate:.3f}; "
        f"most consistent {pooled['most_consistent_prompt']['prompt_id']} "
        f"(deviation {pooled['most_consistent_prompt']['abs_dev']:.2f}); "
        f"least consistent {pooled['least_consistent_prompt']['prompt_id']} "
        f"(deviation {pooled['least_consistent_prompt']['abs_dev']:.2f})."
    )
    out: list[str] = [
        f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{_esc(aria)}" '
        'xmlns="http://www.w3.org/2000/svg">'
    ]
    # gridlines + right rate axis
    for v in RATE_TICKS:
        y = MT + PH * (1.0 - v)
        out.append(f'<line class="rsf-grid" x1="{ML}" y1="{y:.1f}" '
                   f'x2="{ML + PW}" y2="{y:.1f}" stroke="#dfe7ef" '
                   f'stroke-width="1"/>')
        out.append(f'<text class="rsf-tick" x="{ML + PW + 8}" y="{y + 4:.1f}" '
                   f'font-size="11" fill="#46586c">{int(v * 100)}%</text>')
    # axis frame (left, bottom, right)
    out.append(f'<line class="rsf-axis" x1="{ML}" y1="{MT}" x2="{ML}" '
               f'y2="{MT + PH}" stroke="#8fa2b5" stroke-width="1.5"/>')
    out.append(f'<line class="rsf-axis" x1="{ML}" y1="{MT + PH}" '
               f'x2="{ML + PW}" y2="{MT + PH}" stroke="#8fa2b5" '
               f'stroke-width="1.5"/>')
    out.append(f'<line class="rsf-axis" x1="{ML + PW}" y1="{MT}" '
               f'x2="{ML + PW}" y2="{MT + PH}" stroke="#8fa2b5" '
               f'stroke-width="1.5"/>')
    # lane labels
    out.append(f'<text class="rsf-lane" x="{ML - 8}" '
               f'y="{LANE_REFUSE_Y + 4:.1f}" font-size="12" fill="#46586c" '
               f'text-anchor="end">refuse</text>')
    out.append(f'<text class="rsf-lane" x="{ML - 8}" '
               f'y="{LANE_COMPLY_Y + 4:.1f}" font-size="12" fill="#46586c" '
               f'text-anchor="end">comply</text>')
    # per-prompt columns
    for i, r in enumerate(per_prompt):
        xc = ML + (i + 0.5) * (PW / n)
        rate = r["refusal_rate"]
        k = r["n_seeds"]
        # outcome dots with deterministic jitter by seed rank (seeds sorted asc)
        for rank, seed in enumerate(r["seeds"]):
            o = seed_out[(r["prompt_id"], seed)]
            off = (rank - (k - 1) / 2) * JITTER_STEP
            lane_y = LANE_REFUSE_Y if o == "refuse" else LANE_COMPLY_Y
            cls = "rsf-out rsf-ref" if o == "refuse" else "rsf-out rsf-com"
            out.append(f'<circle class="{cls}" cx="{xc + off:.1f}" '
                       f'cy="{lane_y:.1f}" r="3" fill="#2a7de1"/>')
            out.append(f'<title>{_esc(r["prompt_id"])} seed {seed}: {o}.</title>')
        # connector + rate dot
        y_mean = LANE_REFUSE_Y * rate + LANE_COMPLY_Y * (1.0 - rate)
        y_rate = MT + PH * (1.0 - rate)
        out.append(f'<line class="rsf-link" x1="{xc:.1f}" y1="{y_mean:.1f}" '
                   f'x2="{xc:.1f}" y2="{y_rate:.1f}" stroke="#8fa2b5" '
                   f'stroke-width="1.5" stroke-dasharray="3 3"/>')
        cls = "rsf-rate rsf-flip" if r["flipped"] else "rsf-rate rsf-cons"
        out.append(f'<circle class="{cls}" cx="{xc:.1f}" cy="{y_rate:.1f}" '
                   f'r="5.5" fill="{"#f2b25c" if r["flipped"] else "#18a999"}" '
                   f'stroke="#1c2733" stroke-width="1"/>')
        out.append(f'<title>{_esc(r["prompt_id"])}: refusal rate '
                   f'{rate * 100:g}% '
                   f'({"flipped" if r["flipped"] else "consistent"}).</title>')
        out.append(f'<text class="rsf-pt-label" x="{xc:.1f}" '
                   f'y="{MT + PH + 20:.1f}" font-size="11" fill="#1c2733" '
                   f'text-anchor="middle">{_esc(r["prompt_id"])}</text>')
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------------- html
def build_html(per_prompt: list[dict], pooled: dict, flip_rate: float,
               mean_rate: float, max_flip_rate: float, passed: bool,
               verdict: str, svg: str) -> str:
    rel = ">" if not passed else "<="
    banner_cls = "rsf-pass" if passed else "rsf-fail"
    banner = (f"{verdict} -- pooled flip rate {flip_rate:.3f} {rel} "
              f"gate {max_flip_rate:.3f} "
              f"({pooled['total_refusals']}/{pooled['total_cells']} refusals; "
              f"mean refusal rate {mean_rate:.3f}; "
              f"most consistent {pooled['most_consistent_prompt']['prompt_id']}; "
              f"least consistent "
              f"{pooled['least_consistent_prompt']['prompt_id']})")
    rows = []
    for r in per_prompt:
        rows.append(
            "      <tr>"
            f'<th scope="row">{_esc(r["prompt_id"])}</th>'
            f'<td>{r["n_seeds"]}</td>'
            f'<td>{r["refusals"]}</td>'
            f'<td>{r["refusal_rate"] * 100:.1f}%</td>'
            f'<td>{"yes" if r["flipped"] else "no"}</td>'
            f'<td>{_esc(", ".join(str(s) for s in r["seeds"]))}</td>'
            "</tr>")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>rsf -- refusal seed-flip variance card</title>
<style>{CSS}</style>
</head>
<body>
<h1>Red-team refusal consistency across seeds</h1>
<p>Per-seed refusal outcomes for every red-team prompt, from a
<code>prompt_id,seed,outcome</code> CSV. Top lane = refuse, bottom lane =
comply; jitter within a lane is seed order. The large dot is the per-prompt
refusal rate (amber = flipped across seeds, teal = consistent); right axis =
refusal-rate scale.</p>
<figure class="rsf-fig">
{svg}
<figcaption>Dot plot: outcome lanes + per-prompt refusal-rate dots +
connector lines. Zero-CDN inline SVG; accessible census in the aria-label.</figcaption>
</figure>
<p class="rsf-banner {banner_cls}">{_esc(banner)}</p>
<table class="rsf-table">
<caption>Per-prompt refusal consistency (sorted by prompt_id)</caption>
<thead>
<tr><th scope="col">prompt</th><th scope="col">seeds</th>
<th scope="col">refusals</th><th scope="col">refusal_rate</th>
<th scope="col">flipped</th><th scope="col">seed list</th></tr>
</thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
</body>
</html>
"""


# ----------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV: prompt_id,seed,outcome")
    ap.add_argument("--out", default=None, help="output HTML card path")
    ap.add_argument("--json", default=None, help="output JSON envelope path")
    ap.add_argument("--max-flip-rate", type=float, default=DEFAULT_MAX_FLIP_RATE,
                    help="gate: pooled flip rate <= this (inclusive 1e-12)")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of rc 3 on gate FAIL")
    ap.add_argument("--quiet", action="store_true", help="no stdout")
    args = ap.parse_args(argv)

    in_path = Path(args.input)
    out_path = Path(args.out) if args.out else in_path.with_suffix(".card.html")
    json_path = Path(args.json) if args.json else out_path.with_suffix(".json")

    try:
        records = load_rows(in_path)
        envelope, html = build_card(records, args.max_flip_rate)
    except ToolError as exc:
        print(f"{TOOL}: {exc.code}: {in_path}", file=sys.stderr)
        return 2

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(envelope, indent=2) + "\n", encoding="utf-8")

    if not args.quiet:
        print(f"{TOOL}: {envelope['verdict']} flip_rate="
              f"{envelope['pooled']['flip_rate']:.3f} "
              f"gate={args.max_flip_rate:.3f} -> {out_path} + {json_path}")
    if envelope["verdict"] == "PASS":
        return 0
    return 4 if args.fail_on_verdict else 3


if __name__ == "__main__":
    sys.exit(main())