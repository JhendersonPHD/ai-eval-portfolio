#!/usr/bin/env python3
"""Wave 86 — structured-output schema-repair benchmark table generator.

Offline, stdlib-only, deterministic: a fixed synthetic census of
SCHEMA CLASSES (no RNG, no clock) measured under a retry-budget law
(first attempt, one repair retry, two repair retries) rendered into

  1. a Markdown table (sorted by schema name ascending + pooled/macro
     means + worst-first-pass and largest-retry-gain callouts),
  2. a dark-theme accessible HTML table (inline <style>, zero external
     CDN; rates shown as NUMBERS with aria-hidden bar glyphs, never
     colour alone),
  3. a JSON summary envelope (schema l3-portfolio/schema-repair-table/v1).

Distinct from tools/json_repair_scorecard.py (wave 79): that one is keyed
by JSON failure MODE and ships an SVG grouped-bar chart of strict vs
repaired parse rates. This one is keyed by SCHEMA CLASS and ships the
retry-depth success table (how many attempts it takes) as MD + HTML.

Laws pinned by test_schema_repair_table_pins.py:
  - rates DERIVE from integer counts (strictly, never literals):
    first_pass_rate = first_pass / n; after_retry{1,2}_rate = pass_r{1,2}/n;
  - retry monotonicity: first_pass_rate <= after_retry1_rate <=
    after_retry2_rate for every schema class (a retry can only add
    successes, never remove them);
  - retry-budget law: total_retries <= 2n and 0 <=
    mean_retries_to_success <= 2 (at most two retries per sample);
  - mean_retries_to_success = total_retries / n (retries are counted per
    sample INCLUDING retries spent on still-failing samples);
  - outputs sorted by schema name ascending (deterministic, no tie-break);
  - macro mean (fmean of per-class rates) and pooled mean (sum pass /
    sum n) are reported separately and are NOT equal on this census;
  - worst_first_pass_class = argmin first_pass_rate;
    largest_retry_gain_class = argmax (after_retry2_rate - first_pass_rate);
  - fail-closed census law: counts outside 0 <= pass <= n (or a negative
    total_retries) raise ValueError naming the schema class.

Provenance: the validate -> repair -> retry-with-feedback loop is the
outputguard convention (https://github.com/ndcorder/outputguard, 13
repair strategies + retry-with-feedback prompts); production retry-logic
framing per https://www.apargoinnovations.com/blog/llm-structured-output-reliability
(JSON Schema / Pydantic constrained decoding + retry that never breaks
the pipeline). Cited live 2026-12-21 via ops/research/search_hub.py.
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import sys
from pathlib import Path
from statistics import fmean

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "schema-repair-table"
SCHEMA = "l3-portfolio/schema-repair-table/v1"

# House dark-mode palette (wave-79 json_repair_scorecard / pareto precedent).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

# Fixed synthetic census, one row per SCHEMA CLASS:
# (schema, n_samples, first_pass, pass_after_retry1, pass_after_retry2,
#  total_retries_spent). Rates and mean retries are DERIVED from these
# integers; nothing is hardcoded as a float. total_retries counts every
# retry issued (successful or not) under a budget of 2 per sample.
SYNTHETIC_CLASSES = [
    ("flat-object", 168, 131, 158, 165, 96),
    ("array-of-objects", 150, 96, 141, 148, 121),
    ("nested-object", 144, 88, 126, 139, 158),
    ("enum-constrained", 132, 84, 118, 127, 133),
    ("nullable-fields", 120, 92, 110, 116, 87),
    ("union-type", 108, 57, 89, 101, 149),
]

LAWS = [
    "first_pass_rate = first_pass / n; after_retry{1,2}_rate = pass_after_retry{1,2} / n (rates DERIVED from integer counts, never literals)",
    "retry monotonicity: first_pass_rate <= after_retry1_rate <= after_retry2_rate for every schema class",
    "retry-budget law: total_retries <= 2n and 0 <= mean_retries_to_success <= 2",
    "mean_retries_to_success = total_retries / n (retries counted per sample, including retries spent on still-failing samples)",
    "outputs sorted by schema name ascending (deterministic, no tie-break)",
    "macro mean (fmean of per-class rates) and pooled mean (sum pass / sum n) reported separately; NOT equal on this census",
    "worst_first_pass_class = argmin first_pass_rate; largest_retry_gain_class = argmax (after_retry2_rate - first_pass_rate)",
]

PROVENANCE = [
    "https://github.com/ndcorder/outputguard — validate / repair / retry-with-feedback loop; 13 repair strategies (fetched 2026-12-21 via search_hub).",
    "https://www.apargoinnovations.com/blog/llm-structured-output-reliability — JSON Schema / Pydantic constrained decoding + retry logic that never breaks the pipeline (search result, 2026-07-27).",
]


def _pct(x: float, nd: int = 1) -> str:
    return f"{100.0 * x:.{nd}f}%"


def class_records() -> list[dict]:
    """Per-schema-class records, sorted by schema name ascending."""
    recs = []
    for name, n, first, r1, r2, retries in SYNTHETIC_CLASSES:
        for label, val in (("first_pass", first), ("pass_after_retry1", r1),
                           ("pass_after_retry2", r2)):
            if not 0 <= val <= n:
                raise ValueError(f"{name}: {label}={val} out of [0, {n}]")
        if retries < 0 or retries > 2 * n:
            raise ValueError(f"{name}: total_retries={retries} out of [0, {2 * n}]")
        first_rate = first / n
        r1_rate = r1 / n
        r2_rate = r2 / n
        if not (first_rate <= r1_rate <= r2_rate):
            raise ValueError(f"{name}: retry monotonicity violated")
        recs.append({
            "name": name,
            "n": n,
            "first_pass": first,
            "pass_after_retry1": r1,
            "pass_after_retry2": r2,
            "total_retries": retries,
            "first_pass_rate": first_rate,
            "after_retry1_rate": r1_rate,
            "after_retry2_rate": r2_rate,
            "retry_gain": r2_rate - first_rate,
            "mean_retries_to_success": retries / n,
        })
    recs.sort(key=lambda r: r["name"])
    return recs


def build_summary() -> dict:
    recs = class_records()
    worst = min(recs, key=lambda r: r["first_pass_rate"])
    best_gain = max(recs, key=lambda r: r["retry_gain"])
    total_n = sum(r["n"] for r in recs)
    return {
        "schema": SCHEMA,
        "census": {"classes": len(recs), "samples": total_n,
                   "retry_budget": 2},
        "classes": recs,
        "means": {
            "macro_first_pass": fmean(r["first_pass_rate"] for r in recs),
            "macro_after_retry2": fmean(r["after_retry2_rate"] for r in recs),
            "macro_retry_gain": fmean(r["retry_gain"] for r in recs),
            "macro_mean_retries": fmean(r["mean_retries_to_success"] for r in recs),
            "pooled_first_pass": sum(r["first_pass"] for r in recs) / total_n,
            "pooled_after_retry2": sum(r["pass_after_retry2"] for r in recs) / total_n,
            "pooled_mean_retries": sum(r["total_retries"] for r in recs) / total_n,
        },
        "worst_first_pass_class": worst["name"],
        "largest_retry_gain_class": best_gain["name"],
        "laws": LAWS,
        "provenance": PROVENANCE,
    }


# ---------------------------------------------------------------- markdown


def render_markdown(summary: dict) -> str:
    lines = [
        "# Schema-repair benchmark table (synthetic census)",
        "",
        f"Census: {summary['census']['classes']} schema classes / "
        f"{summary['census']['samples']} samples / retry budget "
        f"{summary['census']['retry_budget']} per sample. Schema "
        f"`{SCHEMA}`. Rates derive from integer counts; sorted by schema "
        "name ascending.",
        "",
        "| schema | n | first pass | +1 retry | +2 retries | retry gain (pp) | mean retries |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in summary["classes"]:
        lines.append(
            f"| {r['name']} | {r['n']} | {r['first_pass']}/{r['n']} "
            f"({_pct(r['first_pass_rate'])}) | "
            f"{r['pass_after_retry1']}/{r['n']} "
            f"({_pct(r['after_retry1_rate'])}) | "
            f"{r['pass_after_retry2']}/{r['n']} "
            f"({_pct(r['after_retry2_rate'])}) | "
            f"{100.0 * r['retry_gain']:+.1f} | "
            f"{r['mean_retries_to_success']:.3f} |")
    m = summary["means"]
    lines += [
        "",
        "## Means",
        "",
        f"- pooled first pass: **{_pct(m['pooled_first_pass'])}** "
        f"(sum pass / sum n); macro first pass: "
        f"**{_pct(m['macro_first_pass'])}** (fmean of per-class rates) — "
        "deliberately reported separately.",
        f"- pooled after +2 retries: **{_pct(m['pooled_after_retry2'])}**; "
        f"macro after +2 retries: **{_pct(m['macro_after_retry2'])}**.",
        f"- pooled mean retries/sample: **{m['pooled_mean_retries']:.3f}**; "
        f"macro mean retries/sample: **{m['macro_mean_retries']:.3f}** "
        f"(budget law: 0 <= mean <= {summary['census']['retry_budget']}).",
        "",
        "## Callouts",
        "",
        f"- worst first-pass class: **{summary['worst_first_pass_class']}** "
        "(argmin first_pass_rate) — the class where constrained decoding "
        "or a schema prompt fix pays first.",
        f"- largest retry gain: **{summary['largest_retry_gain_class']}** "
        "(argmax after_retry2_rate - first_pass_rate) — the class where "
        "retry-with-feedback recovers the most.",
        "",
        "## Laws",
        "",
    ]
    lines += [f"{i}. {law}" for i, law in enumerate(summary["laws"], 1)]
    lines += ["", "## Provenance", ""]
    lines += [f"- {p}" for p in summary["provenance"]]
    lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------------- html


def _bar(rate: float) -> str:
    """aria-hidden width glyph; the NUMBER beside it carries the value."""
    w = round(100.0 * rate)
    return (
        f'<span class="bar" aria-hidden="true" '
        f'style="width:{w:.0f}%"></span>')


def render_html(summary: dict) -> str:
    esc = html_mod.escape
    rows = []
    for r in summary["classes"]:
        rows.append(
            "<tr>"
            f'<th scope="row">{esc(r["name"])}</th>'
            f'<td class="num">{r["n"]}</td>'
            f'<td class="num">{r["first_pass"]}/{r["n"]}'
            f' <span class="pct">({_pct(r["first_pass_rate"])})</span>'
            f"{_bar(r['first_pass_rate'])}</td>"
            f'<td class="num">{r["pass_after_retry1"]}/{r["n"]}'
            f' <span class="pct">({_pct(r["after_retry1_rate"])})</span>'
            f"{_bar(r['after_retry1_rate'])}</td>"
            f'<td class="num">{r["pass_after_retry2"]}/{r["n"]}'
            f' <span class="pct">({_pct(r["after_retry2_rate"])})</span>'
            f"{_bar(r['after_retry2_rate'])}</td>"
            f'<td class="num">{100.0 * r["retry_gain"]:+.1f}</td>'
            f'<td class="num">{r["mean_retries_to_success"]:.3f}</td>'
            "</tr>")
    m = summary["means"]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Schema-repair benchmark table (synthetic census)</title>
<style>
:root {{ color-scheme: dark; }}
body {{ margin: 0; padding: 2rem 1rem; background: {BG}; color: {TEXT};
  font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }}
main {{ max-width: 60rem; margin: 0 auto; }}
h1 {{ font-size: 1.35rem; margin: 0 0 .25rem; }}
p.census {{ color: {MUTED}; margin: 0 0 1.25rem; }}
table {{ border-collapse: collapse; width: 100%; background: {PANEL};
  border: 1px solid {GRID}; }}
caption {{ caption-side: bottom; text-align: left; color: {MUTED};
  padding: .6rem .2rem 0; font-size: .85rem; }}
th, td {{ border-bottom: 1px solid {GRID}; padding: .55rem .6rem;
  text-align: left; vertical-align: middle; }}
thead th {{ color: {ACCENT}; font-size: .8rem; text-transform: uppercase;
  letter-spacing: .04em; }}
tbody th[scope="row"] {{ font-weight: 600; white-space: nowrap; }}
td.num {{ font-variant-numeric: tabular-nums; white-space: nowrap; }}
.pct {{ color: {MUTED}; }}
.bar {{ display: inline-block; height: .45rem; min-width: 2px;
  background: {GOOD}; border-radius: 2px; vertical-align: middle;
  margin-left: .5rem; }}
footer {{ color: {MUTED}; font-size: .8rem; margin-top: 1.25rem; }}
</style>
</head>
<body>
<main>
<h1>Schema-repair benchmark table</h1>
<p class="census">Synthetic census: {summary['census']['classes']} schema
classes / {summary['census']['samples']} samples / retry budget
{summary['census']['retry_budget']} per sample. Rates derive from integer
counts. Sorted by schema name ascending. Schema
<code>{esc(SCHEMA)}</code>.</p>
<table>
<caption>Success rates at retry depth 0/1/2 with retry gain in percentage
points and mean retries per sample. Bar glyphs are decorative (aria
hidden); every value is printed as a number.</caption>
<thead>
<tr><th scope="col">schema</th><th scope="col">n</th>
<th scope="col">first pass</th><th scope="col">+1 retry</th>
<th scope="col">+2 retries</th><th scope="col">retry gain (pp)</th>
<th scope="col">mean retries</th></tr>
</thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
<footer>
<p>Means — pooled first pass {_pct(m['pooled_first_pass'])} / macro
{_pct(m['macro_first_pass'])}; pooled after +2 retries
{_pct(m['pooled_after_retry2'])} / macro {_pct(m['macro_after_retry2'])};
pooled mean retries {m['pooled_mean_retries']:.3f} / macro
{m['macro_mean_retries']:.3f}.</p>
<p>Worst first-pass class: <strong>{esc(summary['worst_first_pass_class'])}</strong>;
largest retry gain: <strong>{esc(summary['largest_retry_gain_class'])}</strong>.</p>
<p>Provenance: {esc(summary['provenance'][0])} {esc(summary['provenance'][1])}</p>
</footer>
</main>
</body>
</html>
"""


# ---------------------------------------------------------------- artifacts


def write_artifacts(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = build_summary()
    paths = {
        "json": out_dir / "schema_repair_table.json",
        "md": out_dir / "schema_repair_table.md",
        "html": out_dir / "schema_repair_table.html",
    }
    paths["json"].write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    paths["md"].write_text(render_markdown(summary), encoding="utf-8")
    paths["html"].write_text(render_html(summary), encoding="utf-8")
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", default=str(RUN_DIR))
    ap.add_argument("--json", action="store_true",
                    help="print the summary envelope instead of the census line")
    args = ap.parse_args(argv)
    summary = build_summary()
    write_artifacts(Path(args.out_dir))
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        m = summary["means"]
        print(f"SCHEMA-REPAIR: classes={summary['census']['classes']} "
              f"samples={summary['census']['samples']} | "
              f"pooled first {_pct(m['pooled_first_pass'])} "
              f"after+2 {_pct(m['pooled_after_retry2'])} | "
              f"worst={summary['worst_first_pass_class']} "
              f"largest_gain={summary['largest_retry_gain_class']} | "
              f"wrote schema_repair_table.{{json,md,html}} to {args.out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
