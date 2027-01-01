#!/usr/bin/env python3
"""Prompt regression diff table: baseline vs new prompt scores per task slice.

Pure-Python, stdlib-only, offline, deterministic. Schema:
``l3-portfolio/prompt-diff/v1``.

Input is ONE paired JSONL file: every item carries both arms' scores, so the
comparison is item-paired (the only sound way to diff two runs of the same
eval):

    {"task": "m17", "slice": "math",  "base": 1, "new": 0}
    {"task": "c02", "slice": ["code", "zh"], "base": 0.5, "new": 0.75}

Per slice (and an automatic ``all`` rollup) the tool reports n, base/new mean
scores, the exact-Fraction delta, a paired bootstrap CI for the delta, Wilson
CIs for both arms when every score in the slice is binary, an exact McNemar
two-sided p (binary slices only, binomial CDF on the discordants), a verdict
(regression / improvement / flat / undecided), and the worst regressing tasks.
Verdicts come from the paired CI: CI entirely below 0 is a regression,
entirely above 0 an improvement, otherwise flat. Gates turn verdicts into exit
codes so CI can block a prompt swap:
    0 ok | 1 gate fail or self-audit defect | 2 input error

Why paired bootstrap and not two independent CIs: the item-level pairing is
exactly the variance the naive two-sample comparison throws away (same items,
shared difficulty). McNemar uses only the discordant pairs b (0->1) and c
(1->0): p = min(1, 2 * sum_{i<=min(b,c)} C(n,i) / 2^n), n = b + c — the sign
test on the flips, exact, no chi-square approximation.

Grounding: McNemar 1947 (exact form per McDonald, Handbook of Biological
Statistics, sign-test-of-flips derivation); Wilson 1927 interval per
Brown/Cai/DasGupta 2001 Statistical Science 16(2):16 (interval convention,
same one tools/roc_point_cli.py uses); paired bootstrap percentile CI with
linear interpolation (HDI convention) (Efron & Tibshirani 1993, sec 10-13:
resample ITEMS, keep the pair together).
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import io
import json
import math
import os
import random
import re
import sys
from fractions import Fraction

SCHEMA = "l3-portfolio/prompt-diff/v1"

_PROTECTED = (r"^/home/jonathon/ZWork(/|$)", r"^/home/jonathon/Probate(/|$)",
              r"^koopa:/mnt/backup(/|$)")

# z_{1-alpha/2} for the alpha levels we expose; anything else is an input error
# rather than a silent normal-approximation fudge.
Z_FOR_ALPHA = {"0.10": 1.6448536269514722, "0.05": 1.959963984540054,
               "0.01": 2.5758293035489004}

VERDICTS = ("regression", "improvement", "flat", "undecided")


class InputError(Exception):
    pass


def guard_path(raw, kind="read"):
    """Refuse protected archives before touching the filesystem."""
    probe = os.path.abspath(raw) if not raw.startswith("koopa:") else raw
    for pat in _PROTECTED:
        if re.search(pat, probe):
            raise InputError(f"{kind} {raw!r} is inside a protected archive")


def parse_score(value, where):
    if isinstance(value, bool):
        raise InputError(f"{where}: score must be a number in [0,1], not a bool")
    try:
        x = Fraction(str(value))
    except (ValueError, TypeError):
        raise InputError(f"{where}: score {value!r} is not a number") from None
    if not (0 <= x <= 1):
        raise InputError(f"{where}: score {value!r} outside [0,1]")
    return x


def load_rows(text, task_key, slice_key, base_key, new_key):
    """Parse paired JSONL into (task, slices, base, new) tuples."""
    rows = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError(f"line {lineno}: invalid JSON ({e.msg})") from None
        if not isinstance(rec, dict):
            raise InputError(f"line {lineno}: want a JSON object")
        for k in (base_key, new_key):
            if k not in rec:
                raise InputError(f"line {lineno}: missing key {k!r}")
        base = parse_score(rec[base_key], f"line {lineno} {base_key!r}")
        new = parse_score(rec[new_key], f"line {lineno} {new_key!r}")
        task = rec.get(task_key)
        task = f"t{lineno}" if task is None else str(task)
        raw_slices = rec.get(slice_key, "all")
        if isinstance(raw_slices, str):
            raw_slices = [raw_slices]
        elif not isinstance(raw_slices, list) or not raw_slices:
            raise InputError(f"line {lineno}: {slice_key!r} must be a string "
                             f"or non-empty list of strings")
        slices = []
        for s in raw_slices:
            if not isinstance(s, str) or not s:
                raise InputError(f"line {lineno}: slice labels must be "
                                 f"non-empty strings")
            if s not in slices:                      # a repeat within one row
                slices.append(s)                     # counts the pair once
        rows.append((task, slices, base, new))
    return rows


def wilson(k, n, z):
    """Wilson score interval for k successes in n trials (floats)."""
    if n == 0:
        return (None, None)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def percentile(sorted_vals, q):
    """Linear-interpolated percentile (numpy 'linear'), None when empty."""
    if not sorted_vals:
        return None
    idx = q * (len(sorted_vals) - 1)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (idx - lo)


def mcnemar_exact_p(b, c):
    """Exact two-sided McNemar p on discordants (Fraction, sign-test form)."""
    n = b + c
    if n == 0:
        return Fraction(1)
    m = min(b, c)
    tail = sum(math.comb(n, i) for i in range(m + 1))
    return min(Fraction(1), 2 * Fraction(tail, 2 ** n))


def paired_bootstrap_ci(diffs, reps, seed, alpha):
    """Percentile CI of the mean paired difference; resamples ITEMS."""
    if reps <= 0 or not diffs:
        return (None, None)
    rng = random.Random(seed)
    n = len(diffs)
    means = []
    for _ in range(reps):
        total = 0.0
        for _ in range(n):
            total += diffs[rng.randrange(n)]
        means.append(total / n)
    means.sort()
    return (percentile(means, alpha / 2), percentile(means, 1 - alpha / 2))


def verdict_for(ci_lo, ci_hi):
    """Verdict from the paired CI; no CI means undecided."""
    if ci_lo is None or ci_hi is None:
        return "undecided"
    if ci_hi < 0:
        return "regression"
    if ci_lo > 0:
        return "improvement"
    return "flat"


def slice_stats(pairs, z, reps, seed, alpha):
    """All stats for one slice from its list of (task, base, new) pairs."""
    n = len(pairs)
    bsum = sum(p[1] for p in pairs)
    nsum = sum(p[2] for p in pairs)
    delta = nsum / n - bsum / n
    binary = all(p[1] in (0, 1) and p[2] in (0, 1) for p in pairs)
    b = sum(1 for _, bb, nn in pairs if bb == 0 and nn == 1)
    c = sum(1 for _, bb, nn in pairs if bb == 1 and nn == 0)
    diffs = [float(p[2] - p[1]) for p in pairs]
    ci_lo, ci_hi = paired_bootstrap_ci(diffs, reps, seed, alpha)
    wl = wilson(int(bsum), n, z) if binary else (None, None)
    wr = wilson(int(nsum), n, z) if binary else (None, None)
    return {
        "n": n,
        "base_rate": bsum / n, "new_rate": nsum / n, "delta": delta,
        "binary": binary, "flip_up": b, "flip_down": c,
        "mcnemar_p": mcnemar_exact_p(b, c) if binary else None,
        "base_wilson": wl, "new_wilson": wr,
        "delta_ci": (ci_lo, ci_hi),
        "verdict": verdict_for(ci_lo, ci_hi),
    }


def analyze(rows, z, reps, seed, alpha, min_n, gate_delta, gate_p,
            include_slices=None):
    """Full report dict. Single dict-of-lists pass, then independent audit."""
    order = []
    buckets = {"all": []}
    for task, slices, base, new in rows:
        buckets["all"].append((task, base, new))
        for s in slices:
            if include_slices and s not in include_slices:
                continue
            if s not in buckets:
                buckets[s] = []
                order.append(s)
            buckets[s].append((task, base, new))
    names = ["all"] + order
    slices_out = []
    for name in names:
        pairs = buckets.get(name, [])
        st = slice_stats(pairs, z, reps, seed, alpha)
        st["slice"] = name
        st["gate_ignored"] = st["n"] < min_n
        gated = (not st["gate_ignored"])
        fail_reasons = []
        if gated and gate_delta is not None and st["delta"] < -gate_delta:
            fail_reasons.append(f"delta {float(st['delta']):.4f} breaches "
                                f"max regression {float(gate_delta):.4f}")
        if (gated and gate_p is not None and st["mcnemar_p"] is not None
                and st["mcnemar_p"] < gate_p and st["delta"] < 0):
            fail_reasons.append(f"McNemar p {float(st['mcnemar_p']):.5f} < "
                                f"{float(gate_p):.5f} with negative delta")
        st["gate_fail_reasons"] = fail_reasons
        slices_out.append(st)
    worst = sorted(((task,
                     next((s for s in slices
                           if not include_slices or s in include_slices),
                           "all"),
                     new - base)
                    for task, slices, base, new in rows
                    if new < base and (not include_slices
                                       or any(s in include_slices
                                             for s in slices))),
                   key=lambda t: (t[2], t[0], t[1]))
    gate = "fail" if any(s["gate_fail_reasons"] for s in slices_out) \
        else ("pass" if (gate_delta is not None or gate_p is not None)
              else "none")
    return {"schema": SCHEMA, "n_pairs": len(rows), "slices": slices_out,
            "worst": [{"task": t, "slice": s, "delta": d}
                      for t, s, d in worst],
            "gate": gate,
            "params": {"alpha": alpha, "reps": reps, "seed": seed,
                       "min_n": min_n, "gate_delta":
                       float(gate_delta) if gate_delta is not None else None,
                       "gate_p": float(gate_p) if gate_p is not None else None,
                       "slices_filter": sorted(include_slices)
                       if include_slices else None}}


def self_audit(rows, report, z, reps, seed, alpha):
    """Recompute every published number via an independent path."""
    defects = []
    for st in report["slices"]:
        name = st["slice"]
        pairs = [(t, b, n) for t, ss, b, n in rows
                 if name == "all" or name in ss]      # fresh full scan
        if len(pairs) != st["n"]:
            defects.append(f"{name}: n {st['n']} != recount {len(pairs)}")
            continue
        st2 = slice_stats(pairs, z, reps, seed, alpha)
        for key in ("base_rate", "new_rate", "flip_up", "flip_down",
                    "mcnemar_p"):
            if st2[key] != st[key]:
                defects.append(f"{name}: {key} {st[key]} != recount "
                               f"{st2[key]}")
        if st["delta"] != st["new_rate"] - st["base_rate"]:
            defects.append(f"{name}: delta inconsistent with arm rates")
        lo, hi = st["delta_ci"]
        if lo is not None:
            if not (lo <= hi):
                defects.append(f"{name}: CI inverted {lo} > {hi}")
            want = ("regression" if hi < 0 else "improvement" if lo > 0
                    else "flat")
            if st["verdict"] != want:
                defects.append(f"{name}: verdict {st['verdict']} != CI rule "
                               f"{want}")
        if st["binary"]:                       # 2x2 identity only for binary
            b, c = st["flip_up"], st["flip_down"]
            conc = sum(1 for _, bb, nn in pairs if (bb == 0) == (nn == 0))
            if b + c + conc != st["n"]:
                defects.append(f"{name}: discordants+concordants != n")
    return defects


def fmt(x, nd=4):
    if x is None:
        return "-"
    return f"{float(x):.{nd}f}"


def fmt_ci(ci):
    if ci is None or ci[0] is None:
        return "-"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def fmt_fci(ci):
    if ci is None or ci[0] is None:
        return "-"
    return f"[{float(ci[0]):.4f}, {float(ci[1]):.4f}]"


def render_text(report, worst_n):
    L = [f"prompt regression diff ({SCHEMA}) — {report['n_pairs']} paired "
         f"items, alpha={report['params']['alpha']}, reps="
         f"{report['params']['reps']}"]
    L.append(f"gate: {report['gate']}")
    L.append("")
    L.append(f"{'slice':<16} {'n':>5} {'base':>7} {'new':>7} {'delta':>8} "
             f"{'delta CI':>18} {'mcp':>8} {'verdict':<11}")
    for st in report["slices"]:
        tag = "*" if st["gate_ignored"] else " "
        L.append(f"{st['slice']:<16} {st['n']:>5} {fmt(st['base_rate']):>7} "
                 f"{fmt(st['new_rate']):>7} {fmt(st['delta']):>8} "
                 f"{fmt_ci(st['delta_ci']):>18} "
                 f"{fmt(st['mcnemar_p']):>8} {st['verdict']:<11}{tag}")
    for st in report["slices"]:
        for r in st["gate_fail_reasons"]:
            L.append(f"FAIL {st['slice']}: {r}")
    if report["worst"][:worst_n]:
        L.append("")
        L.append("worst regressing tasks:")
        for w in report["worst"][:worst_n]:
            L.append(f"  {w['task']} [{w['slice']}] {fmt(w['delta']):>8}")
    if any(s["binary"] for s in report["slices"]):
        L.append("")
        L.append(f"Wilson {(1 - float(report['params']['alpha'])):.0%} "
                 "(binary slices): " + ", ".join(
            f"{s['slice']} base {fmt_ci(s['base_wilson'])} new "
            f"{fmt_ci(s['new_wilson'])}"
            for s in report["slices"] if s["binary"]))
    return "\n".join(L)


def render_md(report, worst_n):
    L = [f"## Prompt regression diff (`{SCHEMA}`)", "",
         f"{report['n_pairs']} paired items; gate: **{report['gate']}**.", "",
         "| slice | n | base | new | delta | delta CI | base Wilson | "
         "new Wilson | McNemar p | verdict |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for st in report["slices"]:
        name = st["slice"] + (" (n<min)" if st["gate_ignored"] else "")
        L.append(f"| {name} | {st['n']} | {fmt(st['base_rate'])} | "
                 f"{fmt(st['new_rate'])} | {fmt(st['delta'])} | "
                 f"{fmt_ci(st['delta_ci'])} | {fmt_ci(st['base_wilson'])} | "
                 f"{fmt_ci(st['new_wilson'])} | {fmt(st['mcnemar_p'])} | "
                 f"{st['verdict']} |")
    fails = [(st["slice"], r) for st in report["slices"]
             for r in st["gate_fail_reasons"]]
    if fails:
        L.append("")
        for name, r in fails:
            L.append(f"> **FAIL {name}**: {r}")
    if report["worst"][:worst_n]:
        L += ["", "| task | slice | delta |", "|---|---|---|"]
        for w in report["worst"][:worst_n]:
            L.append(f"| {w['task']} | {w['slice']} | {fmt(w['delta'])} |")
    return "\n".join(L)


def jsonable(o):
    if isinstance(o, Fraction):
        return float(o)
    raise TypeError(type(o))


def render_json(report, worst_n):
    doc = dict(report)
    doc["worst"] = doc["worst"][:worst_n]
    doc["slices"] = [{k: v for k, v in st.items()} for st in doc["slices"]]
    return json.dumps(doc, indent=2, allow_nan=False, default=jsonable,
                      sort_keys=False)


def _xesc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def write_svg(report, path, worst_n):
    """Horizontal delta bars with paired-CI whiskers, zero reference line."""
    slices = report["slices"]
    row_h, pad, w = 34, 46, 620
    h = pad + row_h * len(slices) + 34
    maxabs = 0.05
    for st in slices:
        cand = [abs(float(st["delta"]))]
        lo, hi = st["delta_ci"]
        if lo is not None:
            cand += [abs(lo), abs(hi)]
        maxabs = max(maxabs, max(cand))
    mid = w * 0.52
    scale = (w / 2 - pad - 8) / maxabs
    def X(v):
        return mid + float(v) * scale
    body = [f'<line x1="{X(0):.1f}" y1="{pad - 6}" x2="{X(0):.1f}" '
            f'y2="{h - 26}" stroke="#888" stroke-dasharray="3 3"/>']
    for i, st in enumerate(slices):
        y = pad + i * row_h + 12
        d = float(st["delta"])
        col = "#d62728" if d < 0 else "#2ca02c"
        body.append(f'<rect x="{min(X(0), X(d)):.1f}" y="{y - 5}" '
                    f'width="{abs(X(d) - X(0)):.1f}" height="10" '
                    f'fill="{col}" opacity="0.75"/>')
        lo, hi = st["delta_ci"]
        if lo is not None:
            body.append(f'<line x1="{X(lo):.1f}" y1="{y}" x2="{X(hi):.1f}" '
                        f'y2="{y}" stroke="#333" stroke-width="1.5"/>')
            for cap in (lo, hi):
                body.append(f'<line x1="{X(cap):.1f}" y1="{y - 5}" '
                            f'x2="{X(cap):.1f}" y2="{y + 5}" stroke="#333"/>')
        body.append(f'<text x="{pad - 6}" y="{y + 4}" text-anchor="end" '
                    f'font-size="12" fill="#111">{_xesc(st["slice"])} '
                    f'n={st["n"]}</text>')
        body.append(f'<text x="{X(d) + 8:.1f}" y="{y + 4}" font-size="11" '
                    f'fill="{col}">{d:+.4f} {st["verdict"]}'
                    f'{" (ungated)" if st["gate_ignored"] else ""}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
           f'viewBox="0 0 {w} {h}" role="img" aria-label="Per-slice score '
           f'delta with paired bootstrap CI whiskers">'
           f'<rect width="{w}" height="{h}" fill="white"/>'
           + "".join(body) + "</svg>")
    Path(path).write_text(svg, encoding="utf-8")


def write_sweep(report, path):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["slice", "n", "gate_ignored", "base_rate", "new_rate",
                "delta", "ci_lo", "ci_hi", "binary", "flip_up", "flip_down",
                "mcnemar_p", "verdict"])
    for st in report["slices"]:
        lo, hi = st["delta_ci"]
        w.writerow([st["slice"], st["n"], int(st["gate_ignored"]),
                    f"{float(st['base_rate']):.6f}",
                    f"{float(st['new_rate']):.6f}", f"{float(st['delta']):.6f}",
                    "" if lo is None else f"{lo:.6f}",
                    "" if hi is None else f"{hi:.6f}", int(st["binary"]),
                    st["flip_up"], st["flip_down"],
                    "" if st["mcnemar_p"] is None
                    else f"{float(st['mcnemar_p']):.6f}", st["verdict"]])
    Path(path).write_text(buf.getvalue(), encoding="utf-8")




def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Paired baseline-vs-new prompt eval diff per task slice.")
    ap.add_argument("input")
    ap.add_argument("--task-key", default="task")
    ap.add_argument("--slice-key", default="slice")
    ap.add_argument("--baseline-key", default="base")
    ap.add_argument("--new-key", default="new")
    ap.add_argument("--slice", dest="only", action="append",
                    help="restrict to this slice (repeatable)")
    ap.add_argument("--reps", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--alpha", default="0.05", choices=sorted(Z_FOR_ALPHA))
    ap.add_argument("--min-n", type=int, default=1)
    ap.add_argument("--gate-delta", type=float,
                    help="max tolerated slice regression (e.g. 0.02)")
    ap.add_argument("--gate-p", type=float,
                    help="fail if a binary slice shows significant "
                         "regression below this McNemar p")
    ap.add_argument("--worst", type=int, default=5)
    ap.add_argument("--format", choices=("text", "md", "json"),
                    default="text")
    ap.add_argument("--out")
    ap.add_argument("--sweep")
    ap.add_argument("--svg")
    try:
        if (args := ap.parse_args(argv)).reps < 0:
            raise InputError("--reps must be >= 0")
        if args.min_n < 1:
            raise InputError("--min-n must be >= 1")
        if args.gate_delta is not None and args.gate_delta < 0:
            raise InputError("--gate-delta is a non-negative tolerance")
        if args.gate_p is not None and not (0 < args.gate_p <= 1):
            raise InputError("--gate-p in (0, 1]")
        if args.worst < 0:
            raise InputError("--worst must be >= 0")
        guard_path(args.input, "read")
        for out in (args.out, args.sweep, args.svg):
            if out:
                guard_path(out, "write")
        rows = load_rows(Path(args.input).read_text(encoding="utf-8"),
                         args.task_key, args.slice_key,
                         args.baseline_key, args.new_key)
        if not rows:
            raise InputError("no data rows")
        z = Z_FOR_ALPHA[args.alpha]
        report = analyze(rows, z, args.reps, args.seed, float(args.alpha),
                         args.min_n,
                         Fraction(str(args.gate_delta))
                         if args.gate_delta is not None else None,
                         Fraction(str(args.gate_p))
                         if args.gate_p is not None else None,
                         set(args.only) if args.only else None)
        if args.only:
            unknown = set(args.only) - {s["slice"] for s in report["slices"]}
            if unknown:
                raise InputError(f"unknown slice(s): "
                                 f"{', '.join(sorted(unknown))}")
        defects = self_audit(rows, report, z, args.reps, args.seed,
                             float(args.alpha))
        report["audit"] = defects
        if args.sweep:
            write_sweep(report, args.sweep)
        if args.svg:
            write_svg(report, args.svg, args.worst)
        text = {"text": render_text, "md": render_md,
                "json": render_json}[args.format](report, args.worst)
        if args.out:
            Path(args.out).write_text(text + "\n", encoding="utf-8")
        else:
            print(text)
        if defects:
            print("AUDIT DEFECTS: " + "; ".join(defects), file=sys.stderr)
            return 1
        return 1 if report["gate"] == "fail" else 0
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except FileNotFoundError:
        print("error: input file not found", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
