#!/usr/bin/env python3
"""pass_rate_ci_table.py — eval pass-rate confidence-interval table CLI (CSV -> MD).

Pure stdlib. Reads synthetic per-suite benchmark rows

    suite,passes,trials

(binary pass/fail counts) and renders a Markdown table of Wilson score 95%
confidence intervals for each suite's pass rate, plus a pooled row computed
from the summed counts.

Wilson 95% score interval (z = 1.96 fixed; Brown/Cao/DasGupta 2001):

    denom = 1 + z^2/n
    center = (p + z^2/(2n)) / denom
    half   = z/denom * sqrt(p(1-p)/n + z^2/(4n^2))
    lo, hi = center - half, center + half        (algebraically in [0,1])

Boundary law: p = 0 -> lo == 0 exactly; p = 1 -> hi == 1 exactly.
Sibling: tools/wilson_bootstrap_ci.py (JSONL single-corpus Wilson+bootstrap);
this tool is the per-suite CSV -> MD table companion with the pooled law.

LAWS:
- WILSON LAW: the formula above with Z = 1.96; percentages are
  lo/hi x 100 rounded to 1 decimal.
- ZERO-N LAW: trials == 0 -> pass rate and CI null (MD renders ``n/a``),
  disclosed in census.zero_trials; the row still counts in the suite census.
- POOLED LAW: pooled pass rate = SUM(passes) / SUM(trials) over ALL rows
  (never the mean of rates); pooled CI = Wilson on the pooled counts;
  the pooled MD row is bold and last.
- ORDER LAW: suite rows in document order; unique suites.
- ROUNDING LAW: every rendered percentage and width_pp to 1 decimal.
- WIDTH LAW: width_pp = round((hi - lo) x 100, 1) from RAW bounds; at equal
  p-hat a larger n gives a strictly narrower interval.
- CSV LAW: exact header, 3 fields, non-negative ints, passes <= trials,
  unique suites (codes ``bad_header`` / ``empty`` / ``bad_field_count_line_N``
  / ``bad_row_line_N`` / ``bad_number_line_N`` / ``bad_passes_line_N`` /
  ``dup_suite_line_N``, line numbers 1-based, header = line 1 -> rc 3,
  ``pci:`` prefix).
- DETERMINISM LAW: byte-identical Markdown; ``markdown_sha256`` in envelope.

CLI:

    python3 pass_rate_ci_table.py bench.csv \
        [--title TITLE] [--out FILE] [--json] [--quiet]

Exit codes: 0 success, 3 validation failure (messages prefixed ``pci:``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys

SCHEMA = "l3-portfolio/pass-rate-ci-table/v1"
HEADER = "suite,passes,trials"
DEFAULT_TITLE = "Synthetic benchmark suites"
Z = 1.96


def _fail(code: str) -> None:
    print(f"pci: {code}", file=sys.stderr)
    raise SystemExit(3)


def parse(text: str) -> list[dict]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != HEADER:
        _fail("bad_header")
    rows: list[dict] = []
    seen: set[str] = set()
    for i, raw in enumerate(lines[1:], start=2):
        if not raw.strip():
            _fail("empty")
        fields = [f.strip() for f in raw.split(",")]
        if len(fields) != 3:
            _fail(f"bad_field_count_line_{i}")
        suite, p_s, n_s = fields
        if not suite:
            _fail(f"bad_row_line_{i}")
        if suite in seen:
            _fail(f"dup_suite_line_{i}")
        seen.add(suite)
        if not p_s.isdigit() or not n_s.isdigit():
            _fail(f"bad_number_line_{i}")
        passes, trials = int(p_s), int(n_s)
        if passes > trials:
            _fail(f"bad_passes_line_{i}")
        rows.append({"suite": suite, "passes": passes, "trials": trials})
    if not rows:
        _fail("empty")
    return rows


def wilson(passes: int, trials: int):
    """Wilson 95% bounds as (lo, hi) floats in [0,1]; None when trials==0."""
    if trials == 0:
        return None
    n = float(trials)
    p = passes / n
    denom = 1.0 + Z * Z / n
    center = (p + Z * Z / (2.0 * n)) / denom
    half = Z / denom * math.sqrt(p * (1.0 - p) / n + Z * Z / (4.0 * n * n))
    return max(0.0, center - half), min(1.0, center + half)


def _pct1(x: float) -> float:
    return round(x * 100, 1)


def build(rows: list[dict], title: str) -> dict:
    out_rows = []
    sum_p = sum_n = 0
    zero_trials = 0
    for row in rows:
        sum_p += row["passes"]
        sum_n += row["trials"]
        if row["trials"] == 0:
            zero_trials += 1
        bounds = wilson(row["passes"], row["trials"])
        if bounds is None:
            rec = {
                "suite": row["suite"],
                "passes": row["passes"],
                "trials": row["trials"],
                "pass_rate_pct": None,
                "ci_low_pct": None,
                "ci_high_pct": None,
                "width_pp": None,
            }
        else:
            lo, hi = bounds
            rec = {
                "suite": row["suite"],
                "passes": row["passes"],
                "trials": row["trials"],
                "pass_rate_pct": _pct1(row["passes"] / row["trials"]),
                "ci_low_pct": _pct1(lo),
                "ci_high_pct": _pct1(hi),
                "width_pp": round((hi - lo) * 100, 1),
            }
        out_rows.append(rec)
    pooled_bounds = wilson(sum_p, sum_n)
    if pooled_bounds is None:
        pooled = {
            "passes": sum_p, "trials": sum_n, "pass_rate_pct": None,
            "ci_low_pct": None, "ci_high_pct": None, "width_pp": None,
        }
    else:
        lo, hi = pooled_bounds
        pooled = {
            "passes": sum_p, "trials": sum_n,
            "pass_rate_pct": _pct1(sum_p / sum_n),
            "ci_low_pct": _pct1(lo), "ci_high_pct": _pct1(hi),
            "width_pp": round((hi - lo) * 100, 1),
        }
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": {"suites": len(rows), "zero_trials": zero_trials},
        "rows": out_rows,
        "pooled": pooled,
    }
    md = _render(title, env)
    env["markdown_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return env, md


def _cell_pct(v) -> str:
    return "n/a" if v is None else f"{v}%"


def _render(title, env) -> str:
    c = env["census"]
    pl = env["pooled"]
    lines = [
        f"# Pass-rate confidence intervals — {title}",
        "",
        f"- suites: {c['suites']} (zero-trials: {c['zero_trials']}) · "
        f"pooled: {pl['passes']}/{pl['trials']} "
        f"({_cell_pct(pl['pass_rate_pct'])})",
        "",
        "## Wilson 95% CI table",
        "",
        "| suite | passes/trials | pass rate | CI low | CI high | width pp |",
        "|---|---|---|---|---|---|",
    ]
    for r in env["rows"]:
        rate = "n/a" if r["pass_rate_pct"] is None else f"{r['pass_rate_pct']}%"
        width = "n/a" if r["width_pp"] is None else f"{r['width_pp']}"
        lines.append(
            f"| {r['suite']} | {r['passes']}/{r['trials']} | {rate} | "
            f"{_cell_pct(r['ci_low_pct'])} | {_cell_pct(r['ci_high_pct'])} | "
            f"{width} |"
        )
    prate = "n/a" if pl["pass_rate_pct"] is None else f"{pl['pass_rate_pct']}%"
    pwidth = "n/a" if pl["width_pp"] is None else f"{pl['width_pp']}"
    lines.append(
        f"| **pooled** | {pl['passes']}/{pl['trials']} | {prate} | "
        f"{_cell_pct(pl['ci_low_pct'])} | {_cell_pct(pl['ci_high_pct'])} | "
        f"{pwidth} |"
    )
    lines.append("")
    return "\n".join(lines)


def run(text: str, title: str = DEFAULT_TITLE):
    rows = parse(text)
    return build(rows, title)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV input (suite,passes,trials)")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", help="write the Markdown table to this path")
    ap.add_argument("--json", action="store_true", help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout report")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"pci: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, md = run(text, args.title)
    except SystemExit as exc:  # _fail already printed the code
        return int(exc.code)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(md, end="")
    if args.out and not args.quiet:
        print(
            f"pci: wrote {args.out} (sha256 {env['markdown_sha256'][:12]})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
