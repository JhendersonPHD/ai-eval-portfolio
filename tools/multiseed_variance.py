#!/usr/bin/env python3
"""Multi-seed variance reporter: mean / std / IQR / bootstrap CI over repeated seed runs.

One record per (model, task, seed) run. Every group of repeated seeds is
summarised with n, mean, sample standard deviation (ddof=1), the Hyndman &
Fan type-7 quartiles and IQR, min/max, the coefficient of variation, and a
seeded percentile bootstrap confidence interval for a chosen statistic
(mean / median / std). Text table, markdown, or machine-readable JSON.

Stdlib only, offline, deterministic: no clock, no network, no subprocess.

Collision map (read before this tool was written, 2026-12-31):
  * tools/csv_seed_variance_boxplot_html.py - CSV (model, seed, score) to an
    HTML boxplot with min/max whiskers; no mean CI, no std, no bootstrap, and
    it REFUSES a model with fewer than 2 seeds instead of reporting it.
  * tools/flakiness_variance.py - a FIXED synthetic pass/fail census; no CLI
    over caller data, no continuous scores.
  * scripts/paraphrase_variance.py - per-item std/range/MAD over prompt
    paraphrases; no seed dimension, no IQR, no bootstrap CI.
  * tools/wilson_bootstrap_ci.py - one pass/fail vector; Wilson + bootstrap on
    a pass RATE, never a continuous score.
  * tools/bootstrap_ci.py - PAIRED two-vector delta bootstrap; no per-group
    repeated-seed summary.
Nothing in the repo computes mean/std/IQR plus a bootstrap CI across repeated
seed runs of a continuous score.

Laws (all pinned by tools/test_multiseed_variance.py):
  L1 a record is a JSON object with a model (model|model_id|name|system), an
     optional task (task|benchmark|bench|dataset|suite, default "-"), a seed
     (seed|seed_id|run_seed|rep; int or non-empty string, never bool/float)
     and a score (score|value|metric|result; finite int/float, never bool or
     string). Any violation is an InputLaw -> rc 3, never a traceback.
  L2 (group, seed) is unique: a repeated seed inside one group is an InputLaw.
  L3 quartiles are type 7 (numpy method="linear"): the q-quantile of n sorted
     values sits at position q*(n-1), linearly interpolated.
  L4 std is the SAMPLE deviation (ddof=1) and is null below 2 seeds; IQR is
     always defined (0.0 for a single seed).
  L5 the bootstrap resamples the group's seeds with replacement B times from
     its OWN random.Random(seed), so a group's interval does not depend on how
     many groups precede it, and the interval is nearest-rank percentile
     (lo index ceil(alpha/2*B)-1, hi index ceil((1-alpha/2)*B)-1) - the same
     rank law as tools/wilson_bootstrap_ci.py.
  L6 a group with n < --min-seeds is flagged insufficient: its statistics are
     still reported, but gates skip it and an advisory is printed.
  L7 rc 0 clean | 1 gate failure (or an insufficient group under
     --fail-on-insufficient) | 2 usage / bad knob | 3 input law (bad record,
     duplicate seed, empty input, unreadable source, protected archive).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys

SCHEMA = "l3-portfolio/multiseed-variance/v1"
VERSION = "1.0.0"

DEFAULT_CONFIDENCE = 0.95
DEFAULT_ITERS = 2000
DEFAULT_SEED = 0
DEFAULT_MIN_SEEDS = 2
MAX_RECORDS = 200_000

_MODEL_KEYS = ("model", "model_id", "name", "system")
_TASK_KEYS = ("task", "benchmark", "bench", "dataset", "suite")
_SEED_KEYS = ("seed", "seed_id", "run_seed", "rep")
_SCORE_KEYS = ("score", "value", "metric", "result")
_LIST_KEYS = ("runs", "records", "rows")

_PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

NO_TASK = "-"


class InputLaw(Exception):
    """Any record/input violation; main() maps it to rc 3."""


# ---------------------------------------------------------------- statistics

def quantile(sorted_vals: list[float], q: float) -> float:
    """Hyndman & Fan type 7 quantile of an ascending list (numpy "linear").

    >>> quantile([1.0, 2.0, 3.0, 4.0], 0.25)
    1.75
    >>> quantile([1.0, 2.0, 3.0], 0.5)
    2.0
    """
    n = len(sorted_vals)
    if n == 0:
        raise ValueError("quantile of an empty sequence")
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (pos - lo) * (sorted_vals[hi] - sorted_vals[lo])


def _mean(vals: list[float]) -> float:
    return math.fsum(vals) / len(vals)


def _median(vals: list[float]) -> float:
    return quantile(sorted(vals), 0.5)


def _std(vals: list[float]) -> float | None:
    n = len(vals)
    if n < 2:
        return None
    m = _mean(vals)
    return math.sqrt(math.fsum((v - m) ** 2 for v in vals) / (n - 1))


STATISTICS = {"mean": _mean, "median": _median, "std": _std}


def bootstrap_ci(values: list[float], statistic, iters: int, confidence: float,
                 seed: int) -> tuple[float | None, float | None]:
    """Nearest-rank percentile bootstrap CI of `statistic` over `values`."""
    n = len(values)
    if n == 0:
        return (None, None)
    rng = random.Random(seed)
    reps: list[float] = []
    for _ in range(iters):
        stat = statistic(rng.choices(values, k=n))
        if stat is not None:
            reps.append(stat)
    if not reps:
        return (None, None)
    reps.sort()
    m = len(reps)
    alpha = 1.0 - confidence
    lo_i = min(m - 1, max(0, math.ceil(alpha / 2.0 * m) - 1))
    hi_i = min(m - 1, max(0, math.ceil((1.0 - alpha / 2.0) * m) - 1))
    return (reps[lo_i], reps[hi_i])


# --------------------------------------------------------------------- input

def _pick(obj: dict, keys, lineno: int, what: str, required: bool = True):
    for key in keys:
        if key in obj:
            return obj[key]
    if required:
        raise InputLaw(f"line {lineno}: missing {what} (one of {list(keys)})")
    return None


def parse_record(obj, lineno: int) -> tuple[str, str, str, float]:
    """One JSON value -> (model, task, seed_key, score)."""
    if not isinstance(obj, dict):
        raise InputLaw(f"line {lineno}: record must be a JSON object")
    model = _pick(obj, _MODEL_KEYS, lineno, "model")
    if not isinstance(model, str) or not model.strip():
        raise InputLaw(f"line {lineno}: model must be a non-empty string")
    model = model.strip()
    task = _pick(obj, _TASK_KEYS, lineno, "task", required=False)
    if task is None:
        task = NO_TASK
    elif not isinstance(task, str) or not task.strip():
        raise InputLaw(f"line {lineno}: task must be a non-empty string")
    else:
        task = task.strip()
    seed = _pick(obj, _SEED_KEYS, lineno, "seed")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise InputLaw(f"line {lineno}: seed must be an int or a non-empty string")
    if isinstance(seed, str):
        if not seed.strip():
            raise InputLaw(f"line {lineno}: seed must be a non-empty string")
        seed_key = seed.strip()
    else:
        seed_key = str(seed)
    score = _pick(obj, _SCORE_KEYS, lineno, "score")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise InputLaw(f"line {lineno}: score must be a finite number")
    score = float(score)
    if not math.isfinite(score):
        raise InputLaw(f"line {lineno}: score must be finite")
    return model, task, seed_key, score


def _guard_path(path: str) -> None:
    """Refuse a protected archive without echoing the path (air-gap law)."""
    try:
        real = os.path.realpath(path)
    except OSError:
        real = path
    for root in _PROTECTED:
        if real == root or real.startswith(root + os.sep):
            raise InputLaw("input path is inside a protected archive")


def _records_from_payload(payload, source: str) -> list:
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        records = None
        for key in _LIST_KEYS:
            if isinstance(payload.get(key), list):
                records = payload[key]
                break
        if records is None:
            # a one-line JSONL file parses as a whole-document object
            if any(k in payload for k in _MODEL_KEYS):
                records = [payload]
            else:
                raise InputLaw(f"{source}: object must carry a list under one "
                               f"of {list(_LIST_KEYS)}")
    else:
        raise InputLaw(f"{source}: expected a JSON array, an object with a "
                       f"{_LIST_KEYS[0]!r} list, or JSONL records")
    if len(records) > MAX_RECORDS:
        raise InputLaw(f"{source}: {len(records)} records exceeds the "
                       f"{MAX_RECORDS} ceiling")
    return records


def parse_text(text: str, source: str = "input") -> list:
    """Whole-document JSON (array / {runs: [...]}) else per-line JSONL."""
    stripped = text.strip()
    if not stripped:
        raise InputLaw(f"{source}: no records")
    if stripped[0] in "[{":
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            payload = None
        if payload is not None:
            records = _records_from_payload(payload, source)
            return [parse_record(obj, i + 1) for i, obj in enumerate(records)]
    rows = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InputLaw(f"line {lineno}: invalid JSON ({exc.msg})") from None
        rows.append(parse_record(obj, lineno))
    if not rows:
        raise InputLaw(f"{source}: no records")
    if len(rows) > MAX_RECORDS:
        raise InputLaw(f"{source}: {len(rows)} records exceeds the "
                       f"{MAX_RECORDS} ceiling")
    return rows


def load_rows(path: str) -> list:
    """Read records from a path or '-' (stdin)."""
    if path == "-":
        return parse_text(sys.stdin.read(), "stdin")
    _guard_path(path)
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    return parse_text(text, "input")


# ---------------------------------------------------------------- aggregation

def _label(model: str, task: str) -> str:
    return model if task == NO_TASK else f"{model} @ {task}"


def analyze(rows, *, confidence: float = DEFAULT_CONFIDENCE,
            iters: int = DEFAULT_ITERS, seed: int = DEFAULT_SEED,
            min_seeds: int = DEFAULT_MIN_SEEDS,
            ci_statistic: str = "mean") -> dict:
    """Parsed rows -> the l3-portfolio/multiseed-variance/v1 payload."""
    if ci_statistic not in STATISTICS:
        raise InputLaw(f"unknown ci statistic {ci_statistic!r}")
    stat_fn = STATISTICS[ci_statistic]
    groups: dict[tuple[str, str], dict] = {}
    for model, task, seed_key, score in rows:
        key = (model, task)
        bucket = groups.setdefault(key, {"seeds": {}, "values": []})
        if seed_key in bucket["seeds"]:
            raise InputLaw(f"duplicate seed {seed_key!r} for group "
                           f"{_label(model, task)!r}")
        bucket["seeds"][seed_key] = len(bucket["values"])
        bucket["values"].append(score)

    out_groups = []
    for (model, task), bucket in groups.items():
        vals = sorted(bucket["values"])
        n = len(vals)
        mean = _mean(vals)
        std = _std(vals)
        q1 = quantile(vals, 0.25)
        med = quantile(vals, 0.5)
        q3 = quantile(vals, 0.75)
        iqr = q3 - q1
        ci_lo, ci_hi = ((None, None) if n < 2
                        else bootstrap_ci(vals, stat_fn, iters, confidence, seed))
        cv = None if (std is None or mean == 0.0) else std / abs(mean)
        out_groups.append({
            "group": _label(model, task),
            "model": model,
            "task": task,
            "n_seeds": n,
            "insufficient": n < min_seeds,
            "mean": mean,
            "std": std,
            "cv": cv,
            "min": vals[0],
            "q1": q1,
            "median": med,
            "q3": q3,
            "max": vals[-1],
            "iqr": iqr,
            "range": vals[-1] - vals[0],
            "ci_statistic": ci_statistic,
            "ci_low": ci_lo,
            "ci_high": ci_hi,
            "ci_width": None if ci_lo is None else ci_hi - ci_lo,
            "seeds": list(bucket["seeds"]),
        })
    out_groups.sort(key=lambda g: (-g["mean"], g["group"]))
    insufficient = [g["group"] for g in out_groups if g["insufficient"]]
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "n_records": len(rows),
        "n_groups": len(out_groups),
        "confidence": confidence,
        "bootstrap_iters": iters,
        "bootstrap_seed": seed,
        "ci_statistic": ci_statistic,
        "min_seeds": min_seeds,
        "groups": out_groups,
        "insufficient": insufficient,
    }


def check_gates(res: dict, *, max_std=None, max_iqr=None, min_mean=None,
                max_ci_width=None) -> list[str]:
    """Return one failure line per breached gate (insufficient groups skip)."""
    fails: list[str] = []
    for g in res["groups"]:
        if g["insufficient"]:
            continue
        name = g["group"]
        if max_std is not None and g["std"] is not None and g["std"] > max_std:
            fails.append(f"GATE FAIL {name}: std {g['std']:.4f} > {max_std:.4f}")
        if max_iqr is not None and g["iqr"] > max_iqr:
            fails.append(f"GATE FAIL {name}: iqr {g['iqr']:.4f} > {max_iqr:.4f}")
        if min_mean is not None and g["mean"] < min_mean:
            fails.append(f"GATE FAIL {name}: mean {g['mean']:.4f} < {min_mean:.4f}")
        if (max_ci_width is not None and g["ci_width"] is not None
                and g["ci_width"] > max_ci_width):
            fails.append(f"GATE FAIL {name}: ci width {g['ci_width']:.4f} > "
                         f"{max_ci_width:.4f}")
    return fails


# -------------------------------------------------------------------- render

def _fmt(v, nd: int = 4) -> str:
    return "n/a" if v is None else f"{v:.{nd}f}"


def _ci_cell(g: dict, nd: int = 4) -> str:
    if g["ci_low"] is None:
        return "n/a"
    return f"[{g['ci_low']:.{nd}f}, {g['ci_high']:.{nd}f}]"


def render_table(res: dict) -> str:
    head = f"{'group':<28}{'n':>4}{'mean':>10}{'std':>10}{'iqr':>10}" \
           f"{'median':>10}{'min':>10}{'max':>10}  ci({res['ci_statistic']})"
    lines = [head, "-" * len(head)]
    for g in res["groups"]:
        flag = " !" if g["insufficient"] else ""
        lines.append(
            f"{(g['group'] + flag):<28}{g['n_seeds']:>4}{_fmt(g['mean']):>10}"
            f"{_fmt(g['std']):>10}{_fmt(g['iqr']):>10}{_fmt(g['median']):>10}"
            f"{_fmt(g['min']):>10}{_fmt(g['max']):>10}  {_ci_cell(g)}")
    lines.append("")
    lines.append(f"records={res['n_records']} groups={res['n_groups']} "
                 f"confidence={res['confidence']} "
                 f"iters={res['bootstrap_iters']} seed={res['bootstrap_seed']} "
                 f"min_seeds={res['min_seeds']}")
    if res["insufficient"]:
        lines.append("insufficient (< min_seeds): "
                     + ", ".join(res["insufficient"]))
    return "\n".join(lines)


def render_markdown(res: dict) -> str:
    out = [
        f"# Multi-seed variance ({res['schema']})",
        "",
        f"records={res['n_records']} groups={res['n_groups']} "
        f"confidence={res['confidence']} iters={res['bootstrap_iters']} "
        f"seed={res['bootstrap_seed']} min_seeds={res['min_seeds']}",
        "",
        f"| group | n | mean | std | iqr | median | min | max | "
        f"ci({res['ci_statistic']}) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for g in res["groups"]:
        flag = " (!)" if g["insufficient"] else ""
        out.append(
            f"| {g['group']}{flag} | {g['n_seeds']} | {_fmt(g['mean'])} | "
            f"{_fmt(g['std'])} | {_fmt(g['iqr'])} | {_fmt(g['median'])} | "
            f"{_fmt(g['min'])} | {_fmt(g['max'])} | {_ci_cell(g)} |")
    if res["insufficient"]:
        out += ["", "Insufficient (< min_seeds): "
                + ", ".join(res["insufficient"])]
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------- generator

def generate_rows(groups: int, seeds: int, seed: int, spread: float = 0.05,
                  task: str = NO_TASK) -> list[dict]:
    """Seeded synthetic runs: group i has base 0.90 - 0.05*i, clipped."""
    rng = random.Random(seed)
    rows: list[dict] = []
    for gi in range(groups):
        model = f"model-{gi + 1:02d}"
        base = max(0.20, min(0.95, 0.90 - 0.05 * gi))
        for si in range(seeds):
            score = base + rng.gauss(0.0, spread)
            score = max(0.0, min(1.0, score))
            row = {"model": model, "seed": si, "score": round(score, 6)}
            if task != NO_TASK:
                row["task"] = task
            rows.append(row)
    return rows


def render_jsonl(rows: list[dict]) -> str:
    return "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n"


# ----------------------------------------------------------------------- CLI

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Mean / std / IQR / bootstrap CI across repeated eval "
                    "seed runs (JSONL, JSON array, or {runs: [...]})")
    p.add_argument("input", nargs="?", default="-",
                   help="JSONL/JSON path, '-' or omitted for stdin")
    p.add_argument("--confidence", type=float, default=DEFAULT_CONFIDENCE)
    p.add_argument("--bootstrap-iters", type=int, default=DEFAULT_ITERS)
    p.add_argument("--seed", type=int, default=DEFAULT_SEED,
                   help="bootstrap RNG seed (generator seed with --generate)")
    p.add_argument("--min-seeds", type=int, default=DEFAULT_MIN_SEEDS)
    p.add_argument("--ci-statistic", default="mean", choices=sorted(STATISTICS))
    p.add_argument("--max-std", type=float)
    p.add_argument("--max-iqr", type=float)
    p.add_argument("--min-mean", type=float)
    p.add_argument("--max-ci-width", type=float)
    p.add_argument("--fail-on-insufficient", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--json-out", metavar="PATH")
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--generate", type=int, metavar="GROUPS",
                   help="emit synthetic JSONL for GROUPS models and exit")
    p.add_argument("--seeds", type=int, default=5,
                   help="seeds per generated group (default %(default)s)")
    p.add_argument("--spread", type=float, default=0.05,
                   help="generated per-seed noise sd (default %(default)s)")
    p.add_argument("--task", default=NO_TASK,
                   help="task label for generated rows (default none)")
    p.add_argument("--version", action="version", version=VERSION)
    return p


def main(argv=None) -> int:
    p = build_parser()
    args = p.parse_args(argv)

    if not 0.0 < args.confidence < 1.0:
        p.error("--confidence must be in (0, 1)")
    if args.bootstrap_iters < 1:
        p.error("--bootstrap-iters must be >= 1")
    if args.min_seeds < 1:
        p.error("--min-seeds must be >= 1")
    if args.seeds < 1:
        p.error("--seeds must be >= 1")
    if args.spread < 0.0 or not math.isfinite(args.spread):
        p.error("--spread must be a finite number >= 0")
    if args.generate is not None and args.generate < 1:
        p.error("--generate must be >= 1")
    for knob in ("max_std", "max_iqr", "min_mean", "max_ci_width"):
        value = getattr(args, knob)
        if value is not None and not math.isfinite(value):
            p.error(f"--{knob.replace('_', '-')} must be finite")

    try:
        if args.generate is not None:
            sys.stdout.write(render_jsonl(generate_rows(
                args.generate, args.seeds, args.seed, args.spread, args.task)))
            return 0
        rows = load_rows(args.input)
        res = analyze(rows, confidence=args.confidence, iters=args.bootstrap_iters,
                      seed=args.seed, min_seeds=args.min_seeds,
                      ci_statistic=args.ci_statistic)
        fails = check_gates(res, max_std=args.max_std, max_iqr=args.max_iqr,
                            min_mean=args.min_mean,
                            max_ci_width=args.max_ci_width)
    except InputLaw as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3

    payload = json.dumps(res, sort_keys=True, indent=1)
    if args.json_out:
        try:
            with open(args.json_out, "w", encoding="utf-8") as handle:
                handle.write(payload + "\n")
        except OSError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 3

    for msg in fails:
        print(msg, file=sys.stderr)
    for name in res["insufficient"]:
        print(f"ADVISORY {name}: fewer than --min-seeds {res['min_seeds']}",
              file=sys.stderr)

    rc = 1 if (fails or (args.fail_on_insufficient and res["insufficient"])) else 0
    if args.quiet:
        state = "GATE" if rc else "CLEAN"
        print(f"MULTISEED {state} rc={rc} records={res['n_records']} "
              f"groups={res['n_groups']} insufficient={len(res['insufficient'])}")
    elif args.json:
        sys.stdout.write(payload + "\n")
    elif args.markdown:
        sys.stdout.write(render_markdown(res))
    else:
        print(render_table(res))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
