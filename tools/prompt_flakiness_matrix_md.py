#!/usr/bin/env python3
"""prompt_flakiness_matrix_md.py — CSV rows -> Markdown multi-seed flakiness
matrix for eval prompts, with per-prompt pass rate, Bernoulli flakiness score
and the Chen et al. 2021 unbiased pass@k estimator.

Pure-Python stdlib (argparse, csv, json, math, re, sys, fractions, pathlib);
no third-party imports, no network, no clock, no RNG. Wave 127
(neon_1_ci_portfolio).

INPUT CSV (header required, exactly the columns prompt, seed, passed —
order-, case- and whitespace-insensitive)::

    prompt,seed,passed
    summarise-contract,0,1
    summarise-contract,1,0

``passed`` is ASCII ``0`` or ``1`` only. A seed is one run of the suite; a
prompt may be absent from a seed, which is NOT a failure.

WHY THIS IS NOT THE SIBLINGS
  tools/flakiness_variance.py (wave 78) scores a FIXED embedded literal census
  and renders an SVG report. Its ``passed`` column is a literal "P"/"F" string
  baked into the module, so it cannot read a real run log.
  tools/csv_seed_variance_boxplot_html.py (wave 115) plots the DISTRIBUTION of
  a numeric score per model with numpy quartiles — it answers "how wide is the
  spread", not "which prompt flips".
  This tool is CSV-in, Markdown-out, and its unit of analysis is the (prompt,
  seed) CELL: the artefact is a matrix a reviewer can read cell by cell, and
  the question it answers is "which prompt must I fix first".

LAWS
  HEADER: exactly {prompt, seed, passed}; an extra or missing column is a main
    failure (rc 1). Header-only CSV is VALID: empty matrix, rc 0.
  ROW: prompt non-blank; seed non-blank; passed is ASCII "0" or "1". Any
    violation is FATAL (rc 1), and ALL violations are reported with their
    1-based DATA row number, never just the first.
  FAIL-CLOSED law (the divergence from wave 125): a malformed row is fatal
    rather than skipped. Wave 125 emits a RANKING, so dropping a bad row only
    loses a candidate; here a dropped row silently changes n, and n enters
    pass@k through a binomial coefficient. A statistic computed on an
    unannounced subset is worse than no statistic.
  DUPLICATE (prompt, seed) is FATAL — the cell would be ambiguous.
  ORDER law: prompts keep INPUT order and seeds keep FIRST-APPEARANCE order.
    Nothing in this tool sorts the matrix; a census must not reshuffle under
    the reader. Ranking lives in the envelope only.
  RAGGED law: a (prompt, seed) pair absent from the CSV renders "—" and is
    excluded from that prompt's n. ABSENCE IS NOT FAILURE — the single most
    dangerous default in a flakiness tool, because zero-filling it would
    manufacture flakiness that was never observed.
  EXACT law: every statistic is computed in integers or fractions.Fraction, so
    no rate is 0.30000000000000004 and no comparison is moved by float noise.
  PASS RATE: p = c / n as an exact Fraction over that prompt's OWN seeds.
  FLAKINESS score: F = 4 * p * (1 - p) = 4c(n-c)/n^2, the Bernoulli variance
    normalised by its maximum 0.25, so F is 0 for an always-pass or always-fail
    prompt and exactly 1 at p = 0.5. F is monotone in instability, which is why
    it ranks better than a bare pass rate.
  VERDICT (three-way, on the exact rationals):
      stable    c == 0 or c == n          (never flips; F == 0)
      volatile  1/4 <= p <= 3/4           (inclusive band, F >= 0.75)
      flaky     otherwise                 (flips, but off the coin-flip peak)
    The volatile band reuses wave 78's inclusive [0.25, 0.75] high-variance
    band rather than inventing a second convention.
  PASS@K: the Chen et al. 2021 unbiased estimator 1 - C(n-c, k) / C(n, k),
    evaluated with exact integer binomials. k > n renders "n/a" — you cannot
    draw k samples from n, and reporting 0 or 1 there would be a fabricated
    verdict.
  SUITE SEED VARIANCE: for each seed, the pass rate over the prompts that seed
    actually ran; then the SAMPLE variance (ddof=1) across seeds, in exact
    rationals. Fewer than 2 seeds -> undefined, reported null, never 0.
  DISPLAY: rates and scores print as a percentage rounded HALF-UP to 1 dp from
    the exact rational; pass@k to 3 dp; suite variance to 6 dp. A cell escapes
    "|" and flattens newlines.
  MARKDOWN: "# <title> Prompt Flakiness Matrix"; summary bullets; the matrix
    table | Prompt | <seed...> | Runs | Pass | Rate | Flakiness | pass@k |
    Verdict |; a per-seed suite line; a violations section (never reached on a
    clean run, since violations are fatal); generator line. NO wall clock by
    default (--date opts in).
  DETERMINISM: no clock, no hostname, no RNG -> byte-identical re-renders.
  ENVELOPE: schema l3-portfolio/prompt-flakiness-matrix-md/v1.
  CLI rc: 0 rendered / 1 main failure (unreadable file, bad header, bad row,
    bad --k, write failure) / 2 argparse.

Usage:
  prompt_flakiness_matrix_md.py runs.csv --out matrix.md
  prompt_flakiness_matrix_md.py runs.csv --k 3 --json
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from fractions import Fraction
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "prompt-flakiness-matrix"
SCHEMA = "l3-portfolio/prompt-flakiness-matrix-md/v1"
DEFAULT_TITLE = "Eval prompt"
DEFAULT_K = 2
GENERATOR_LINE = "- Generated by tools/prompt_flakiness_matrix_md.py"

#: Exactly "0" or "1"; str.isdigit would accept "²" and "٣" and a bare
#: isdigit check would accept "10", which is not a pass/fail outcome.
_OUTCOME = re.compile(r"[01]")

#: Wave 78's inclusive high-variance band, reused rather than reinvented.
BAND_LO = Fraction(1, 4)
BAND_HI = Fraction(3, 4)


class InputError(ValueError):
    """Main-failure condition (rc 1)."""


def esc(text: object) -> str:
    return (str(text).replace("|", "\\|")
            .replace("\n", " ").replace("\r", " "))


def _round_half_up(value: Fraction, places: int) -> str:
    """Exact rational -> fixed-point string, HALF-UP, no float involved."""
    scale = 10 ** places
    num = value.numerator * scale
    den = value.denominator
    q, r = divmod(num, den)
    if 2 * r >= den:
        q += 1
    sign = "-" if q < 0 else ""
    q = abs(q)
    if places == 0:
        return f"{sign}{q}"
    return f"{sign}{q // scale}.{q % scale:0{places}d}"


def pct(value: Fraction) -> str:
    return _round_half_up(value * 100, 1)


def parse_csv(text: str) -> tuple[list[str], list[str], dict]:
    """Return (prompt_order, seed_order, cells). Raises InputError."""
    # io.StringIO, NOT text.splitlines(): splitting first would tear a quoted
    # field containing a newline into two bogus rows.
    rows = list(csv.reader(io.StringIO(text, newline="")))
    header = None
    start = 0
    for idx, row in enumerate(rows):
        if any(c.strip() for c in row):
            header = [c.strip().lower() for c in row]
            start = idx + 1
            break
    if header is None:
        raise InputError("empty input: no header row")
    want = {"prompt", "seed", "passed"}
    got = set(header)
    if got != want:
        parts = []
        if want - got:
            parts.append("missing column(s) " + ", ".join(sorted(want - got)))
        if got - want:
            parts.append("unexpected column(s) "
                         + ", ".join(sorted(got - want)))
        raise InputError("bad header: " + "; ".join(parts))
    ci = {c: header.index(c) for c in want}

    prompts: list[str] = []
    seeds: list[str] = []
    cells: dict[tuple[str, str], int] = {}
    bad: list[str] = []
    for n, row in enumerate(rows[start:], 1):
        if not any(c.strip() for c in row):
            continue
        if len(row) != len(header):
            bad.append(f"row {n}: expected {len(header)} fields, "
                       f"got {len(row)}")
            continue
        prompt = row[ci["prompt"]].strip()
        seed = row[ci["seed"]].strip()
        raw = row[ci["passed"]].strip()
        if not prompt:
            bad.append(f"row {n}: blank prompt")
            continue
        if not seed:
            bad.append(f"row {n}: blank seed")
            continue
        if not _OUTCOME.fullmatch(raw):
            bad.append(f"row {n}: passed {raw or '(blank)'} is not 0 or 1")
            continue
        if (prompt, seed) in cells:
            bad.append(f"row {n}: duplicate (prompt, seed) pair "
                       f"({prompt}, {seed})")
            continue
        cells[(prompt, seed)] = int(raw)
        if prompt not in prompts:
            prompts.append(prompt)
        if seed not in seeds:
            seeds.append(seed)
    if bad:
        raise InputError("CSV law violations: " + "; ".join(bad))
    return prompts, seeds, cells


def pass_at_k(n: int, c: int, k: int) -> Fraction | None:
    """Chen et al. 2021 unbiased estimator 1 - C(n-c,k)/C(n,k), exact.

    None when k > n: the quantity is undefined, not zero and not one.
    """
    if k < 1:
        raise InputError("--k must be >= 1")
    if k > n:
        return None
    return Fraction(1) - Fraction(math.comb(n - c, k), math.comb(n, k))


def analyse(prompts: list[str], seeds: list[str], cells: dict,
            k: int) -> dict:
    prompt_rows = []
    for prompt in prompts:
        present = [s for s in seeds if (prompt, s) in cells]
        n = len(present)
        c = sum(cells[(prompt, s)] for s in present)
        if n == 0:  # unreachable: a prompt exists only because a row named it
            continue
        p = Fraction(c, n)
        flakiness = Fraction(4 * c * (n - c), n * n)
        if c == 0 or c == n:
            verdict = "stable"
        elif BAND_LO <= p <= BAND_HI:
            verdict = "volatile"
        else:
            verdict = "flaky"
        pak = pass_at_k(n, c, k)
        prompt_rows.append({
            "prompt": prompt,
            "runs": n,
            "passes": c,
            "rate": pct(p),
            "flakiness": pct(flakiness),
            "pass_at_k": None if pak is None else _round_half_up(pak, 3),
            "verdict": verdict,
            "cells": {s: ("P" if cells[(prompt, s)] else "F")
                      for s in present},
            "_f": flakiness,
        })

    # Ranked view lives in the envelope only; the matrix never reorders.
    ranked = sorted(prompt_rows, key=lambda r: (-r["_f"], r["prompt"]))
    rank = 0
    prev = None
    for i, r in enumerate(ranked, 1):
        if prev is None or r["_f"] != prev:
            rank = i
            prev = r["_f"]
        r["rank"] = rank
    for r in prompt_rows:
        r.pop("_f", None)

    seed_rates = {}
    for seed in seeds:
        ran = [p for p in prompts if (p, seed) in cells]
        if ran:
            seed_rates[seed] = Fraction(
                sum(cells[(p, seed)] for p in ran), len(ran))
    var = None
    if len(seed_rates) >= 2:
        vals = list(seed_rates.values())
        mean = sum(vals, Fraction(0)) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)

    return {
        "schema": SCHEMA,
        "k": k,
        "n_prompts": len(prompt_rows),
        "n_seeds": len(seeds),
        "n_cells": len(cells),
        "n_ragged": sum(1 for p in prompts for s in seeds
                        if (p, s) not in cells),
        "prompts": prompt_rows,
        "seeds": list(seeds),
        "seed_rates": {s: pct(v) for s, v in seed_rates.items()},
        "suite_seed_variance": (None if var is None
                                else _round_half_up(var, 6)),
        "verdict_counts": {
            v: sum(1 for r in prompt_rows if r["verdict"] == v)
            for v in ("stable", "flaky", "volatile")},
    }


def render_md(env: dict, title: str) -> str:
    seeds = env["seeds"]
    vc = env["verdict_counts"]
    var = env["suite_seed_variance"]
    out = [f"# {esc(title)} Prompt Flakiness Matrix", ""]
    out.append(f"- Prompts: {env['n_prompts']}  ·  Seeds: {env['n_seeds']}  "
               f"·  Cells: {env['n_cells']}  ·  "
               f"Unobserved cells: {env['n_ragged']}  ·  k: {env['k']}")
    out.append(f"- Verdicts: stable {vc['stable']}  ·  "
               f"flaky {vc['flaky']}  ·  volatile {vc['volatile']}  ·  "
               f"Suite seed variance: "
               f"{'n/a (fewer than 2 seeds)' if var is None else var}")
    out.append("")

    if not env["prompts"]:
        out.append("_No prompts in the census._")
        out.append("")
    else:
        head = ("| Prompt | " + " | ".join(esc(s) for s in seeds)
                + " | Runs | Pass | Rate | Flakiness | pass@k | Verdict |")
        out.append(head)
        # Prompt + one column per seed + 6 trailing columns => len(seeds)+7
        out.append("|---" * (len(seeds) + 7) + "|")
        for r in env["prompts"]:
            cells = " | ".join(r["cells"].get(s, "—") for s in seeds)
            verdict = ("**volatile**" if r["verdict"] == "volatile"
                       else r["verdict"])
            pak = r["pass_at_k"] if r["pass_at_k"] is not None else "n/a"
            out.append(f"| {esc(r['prompt'])} | {cells} | {r['runs']} | "
                       f"{r['passes']} | {r['rate']}% | "
                       f"{r['flakiness']}% | {pak} | {verdict} |")
        out.append("")
        out.append("`P` pass · `F` fail · `—` not run in that seed "
                   "(excluded from Runs, never counted as a failure). "
                   "Flakiness = 4p(1−p), 0 when a prompt never flips and 100 "
                   "at a coin flip. `volatile` = rate in [25%, 75%] "
                   "inclusive. pass@k is the unbiased 1 − C(n−c,k)/C(n,k); "
                   "`n/a` when k exceeds that prompt's runs.")
        out.append("")
        if env["seed_rates"]:
            out.append("Per-seed suite pass rate: "
                       + " · ".join(f"{esc(s)} {v}%"
                                    for s, v in env["seed_rates"].items()))
            out.append("")

    out.append(GENERATOR_LINE)
    out.append("")
    return "\n".join(out)


def build(text: str, title: str, k: int) -> tuple[str, dict]:
    if k < 1:
        raise InputError("--k must be >= 1")
    prompts, seeds, cells = parse_csv(text)
    env = analyse(prompts, seeds, cells, k)
    env["title"] = title
    return render_md(env, title), env


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", type=Path, help="long-format run CSV")
    ap.add_argument("--out", type=Path,
                    default=RUN_DIR / "flakiness_matrix.md")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--k", type=int, default=DEFAULT_K,
                    help="pass@k column (default 2)")
    ap.add_argument("--date", default=None,
                    help="insert '- Generated: STR' (no wall clock default)")
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON to stdout")
    args = ap.parse_args(argv)
    try:
        text = args.input.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        md, env = build(text, args.title, args.k)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.date:
        md = md.replace(GENERATOR_LINE,
                        f"- Generated: {args.date}\n{GENERATOR_LINE}")
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md, encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(env, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
