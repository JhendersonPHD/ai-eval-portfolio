#!/usr/bin/env python3
"""Eval pass@k calculator: unbiased pass@k AND strict pass^k over trial results.

Zero-dep (stdlib only), offline, deterministic, air-gap safe. This is the
NUMBERS tool of the pass-family in ``tools/``: ``pass_at_k_curve_svg.py`` and
``pass_at_k_confidence_svg.py`` RENDER curves but cannot be imported to read
estimates; ``scripts/pass_at_k.py`` estimates relaxed pass@k only, and only
from pre-counted ``{n, c}`` JSONL. Nothing here duplicates them: this CLI
accepts raw per-task outcome vectors (what a harness actually dumps) and
reports BOTH estimators side by side plus the reliability gap:

  relaxed pass@k  (Chen et al. 2021, HumanEval) — probability AT LEAST ONE of
  k draws passes, unbiased estimator over finite n:

      pass@k = 1 - C(n-c, k) / C(n, k)          (exact integer math.comb)

  strict pass^k  (tau-bench style agent reliability) — probability ALL k
  independent draws pass, treating per-attempt success as i.i.d. Bernoulli
  with rate p = c/n:

      pass^k = (c/n) ** k

Both need ``1 <= k <= n``. A task with ``n < k`` cannot inform that k, so it
is SKIPPED for that k (counted in ``n_ge_k``), never silently zeroed. With no
task left at some k the run is an input-law error (rc 3) — an empty mean is
not a result. Key identities (pinned by the doctests below and by
``test_pass_at_k_calculator.py``): at ``k = 1`` both estimators collapse to
``c/n``; ``pass^k`` is non-increasing in k, ``pass@k`` non-decreasing; and
always ``pass^k <= c/n <= pass@k``, so the reliability gap
``pass@k - pass^k`` is never negative. That gap is the whole point: a model
that gets a task right once in ten tries (c/n = 0.1) shows pass@100 ~ 1 but
pass^10 = 1e-10 — "can do it" versus "can do it every time".

INPUT (JSON file, or '-' / omitted for stdin):
    {"tasks": [{"name": "login-flow", "outcomes": [1, 0, 1, 0]},
               {"name": "regex", "n": 10, "c": 3}, ...]}
  - a bare LIST of task objects is accepted, as is a SINGLE task object;
  - each task supplies either ``outcomes`` (list of 0/1 or true/false, the
    raw per-attempt verdicts; n = len, c = sum) or integer counts ``n``/``c``
    with ``0 <= c <= n``; if both are given they must AGREE;
  - ``name`` is optional and defaults to ``task 1``, ``task 2``, ...

OUTPUT: by default a human-readable table (per-task rows, aggregate means,
reliability gap). ``--json`` dumps the full report as JSON (schema
``l3-portfolio/pass-at-k-reliability/v1``); ``--markdown`` renders a GitHub
table; ``--json-out PATH`` also writes the JSON report to a file.

EXIT CODES:
    0  success, no gate flags
    1  success, but a --min-pass-at-k / --min-pass-hat-k threshold failed
    2  argparse usage error (bad --ks format, unknown flag)
    3  input law: unreadable file, invalid JSON, empty task list, bad task
       (non-binary outcome, negative/bool counts, c > n, contradictory
       outcomes vs n/c), or a k with zero participating tasks

DOC EXAMPLES (quickstart):

    $ python3 tools/pass_at_k_calculator.py --ks 1,2,3 \\
        tools/pass_at_k_calculator_example.json
    $ echo '[{"outcomes": [1,0,0,1]}]' | \\
        python3 tools/pass_at_k_calculator.py --ks 1,2 --json

    >>> pass_at_k(4, 1, 2)          # 1 - C(3,2)/C(4,2) = 1 - 3/6
    0.5
    >>> pass_at_k(5, 4, 2)          # C(1,2) = 0 -> exactly 1.0
    1.0
    >>> pass_hat_k(4, 2, 3)         # (2/4)**3
    0.125
    >>> pass_hat_k(5, 0, 3)         # never solved it -> never reliable
    0.0

REFERENCES:
    - Chen et al. 2021, "Evaluating Large Language Models Trained on Code"
      (Codex/HumanEval), arXiv:2107.03374 — unbiased pass@k estimator
      1 - C(n-c,k)/C(n,k) and the k==1 collapse to the empirical rate.
    - Yao et al. 2024, "tau-bench: A Benchmark for Tool-Agent-User
      Interaction in Real-World Domains", arXiv:2406.12045 (Sierra,
      https://taubench.com/) — pass^k reliability: k independent runs must
      ALL pass; pass^k = (c/n)^k under i.i.d. trials.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "l3-portfolio/pass-at-k-reliability/v1"
_OUTCOME_KEYS = ("outcomes", "results", "verdicts")
_N_KEYS = ("n", "total", "attempts")
_C_KEYS = ("c", "correct", "passed", "num_correct")


class InputLawError(ValueError):
    """Data-level violation: malformed or impossible task record."""


def _binom(a: int, k: int) -> int:
    return 0 if k > a else math.comb(a, k)


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased relaxed pass@k: P(at least one pass in k draws) (Chen et al.).

    Raises ValueError when k falls outside ``1 <= k <= n``; the caller's
    participation rule (skip tasks with ``n < k``) makes that unreachable in
    aggregate runs.
    """
    if not 1 <= k <= n:
        raise ValueError(f"k ({k}) must satisfy 1 <= k <= n ({n})")
    return 1.0 - _binom(n - c, k) / _binom(n, k)


def pass_hat_k(n: int, c: int, k: int) -> float:
    """Strict pass^k: P(all k independent draws pass) = (c/n)**k (tau-bench).

    Same ``1 <= k <= n`` domain law as :func:`pass_at_k`.
    """
    if not 1 <= k <= n:
        raise ValueError(f"k ({k}) must satisfy 1 <= k <= n ({n})")
    return (c / n) ** k


def _pick(obj: dict, field: str, aliases: tuple[str, ...], where: str) -> object:
    for key in (field, *aliases):
        if key in obj:
            return obj[key]
    raise InputLawError(f"{where}: missing {field!r} (or aliases {aliases})")


def _task_from_record(rec: dict, where: str) -> tuple[str, int, int]:
    """Normalise one task record to (name, n, c)."""
    name = rec.get("name")
    if name is None:
        name = where
    elif not isinstance(name, str) or not name.strip():
        raise InputLawError(f"{where}: name must be a non-empty string")
    else:
        name = name.strip()

    outcomes = None
    for key in _OUTCOME_KEYS:
        if key in rec:
            outcomes = rec[key]
            break
    counts = None
    for key in _N_KEYS:
        if key in rec:
            counts = (key, rec[key])
            break

    if outcomes is None and counts is None:
        raise InputLawError(
            f"{where}: needs '{_OUTCOME_KEYS[0]}' (list of 0/1) or a count pair "
            f"('{_N_KEYS[0]}' + '{_C_KEYS[0]}')"
        )

    n = c = None
    if outcomes is not None:
        if not isinstance(outcomes, list) or not outcomes:
            raise InputLawError(f"{where}: outcomes must be a non-empty list")
        for i, v in enumerate(outcomes):
            if isinstance(v, bool):
                continue
            if not isinstance(v, int) or v not in (0, 1):
                raise InputLawError(f"{where}: outcomes[{i}] = {v!r} is not 0/1/true/false")
        n = len(outcomes)
        c = sum(int(bool(v)) for v in outcomes)

    if counts is not None:
        n_key, n_val = counts
        c_val = _pick(rec, "c", _C_KEYS[1:], where)
        for label, val in ((n_key, n_val), ("c", c_val)):
            if isinstance(val, bool) or not isinstance(val, int) or val < 0:
                raise InputLawError(f"{where}: {label} must be a non-negative integer")
        if outcomes is not None and (n_val != n or c_val != c):
            raise InputLawError(
                f"{where}: outcomes ({n} trials, {c} passes) contradict "
                f"{n_key}/c ({n_val}/{c_val})"
            )
        if outcomes is None:
            n, c = n_val, c_val
        if n < 1:
            raise InputLawError(f"{where}: n must be >= 1")
        if c > n:
            raise InputLawError(f"{where}: c ({c}) must be <= n ({n})")
    elif any(k in rec for k in _C_KEYS):
        raise InputLawError(f"{where}: a pass count was given but no trial count "
                            f"('{_N_KEYS[0]}')")
    return name, n, c


def load_tasks(source: str) -> list[tuple[str, int, int]]:
    """Parse the input document into [(name, n, c), ...]; '-' is stdin."""
    handle = sys.stdin if source == "-" else open(source, encoding="utf-8")
    try:
        raw = handle.read()
    finally:
        if handle is not sys.stdin:
            handle.close()
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise InputLawError(f"invalid JSON: {exc.msg} (line {exc.lineno})") from exc

    if isinstance(doc, dict) and "tasks" in doc:
        doc = doc["tasks"]
    if isinstance(doc, dict):
        doc = [doc]
    if not isinstance(doc, list) or not doc:
        raise InputLawError("input must be a non-empty list of task objects")

    tasks: list[tuple[str, int, int]] = []
    for i, rec in enumerate(doc, 1):
        where = f"task {i}"
        if not isinstance(rec, dict):
            raise InputLawError(f"{where}: record must be an object")
        tasks.append(_task_from_record(rec, where))
    return tasks


def compute(tasks: list[tuple[str, int, int]], ks: list[int]) -> dict:
    """Build the full report: per-task estimators + aggregate means + gap."""
    if not tasks:
        raise InputLawError("no tasks")
    if not ks or any(not isinstance(k, int) or k < 1 for k in ks):
        raise InputLawError("ks must be a non-empty list of positive integers")

    per_task = []
    for name, n, c in tasks:
        skipped = [k for k in ks if k > n]
        per_task.append({
            "name": name,
            "n": n,
            "c": c,
            "pass_at_k": {str(k): pass_at_k(n, c, k) for k in ks if k <= n},
            "pass_hat_k": {str(k): pass_hat_k(n, c, k) for k in ks if k <= n},
            "skipped_ks": skipped,
        })

    aggregate = {}
    for k in ks:
        contributors = [t for t in per_task if k not in t["skipped_ks"]]
        if not contributors:
            raise InputLawError(f"no task has n >= {k}; that k cannot be estimated")
        relaxed = sum(t["pass_at_k"][str(k)] for t in contributors) / len(contributors)
        strict = sum(t["pass_hat_k"][str(k)] for t in contributors) / len(contributors)
        aggregate[str(k)] = {
            "n_ge_k": len(contributors),
            "pass_at_k_mean": relaxed,
            "pass_hat_k_mean": strict,
            "reliability_gap": relaxed - strict,
        }

    return {
        "schema": SCHEMA,
        "tasks": len(per_task),
        "ks": list(ks),
        "per_task": per_task,
        "aggregate": aggregate,
    }


def check_gates(report: dict, min_pass_at_k: float | None,
                min_pass_hat_k: float | None) -> list[str]:
    """Return human-readable gate failures against aggregate means."""
    failures: list[str] = []
    for k_str, agg in report["aggregate"].items():
        if min_pass_at_k is not None and agg["pass_at_k_mean"] < min_pass_at_k:
            failures.append(
                f"pass@{k_str} mean {agg['pass_at_k_mean']:.4f} < {min_pass_at_k}")
        if min_pass_hat_k is not None and agg["pass_hat_k_mean"] < min_pass_hat_k:
            failures.append(
                f"pass^{k_str} mean {agg['pass_hat_k_mean']:.4f} < {min_pass_hat_k}")
    return failures


def _fmt(v: float) -> str:
    return f"{v:.4f}"


def render_table(report: dict) -> str:
    """Human-readable columns: relaxed block, strict block, then the gap row."""
    col = 11
    ks = report["ks"]
    head = f"{'task':<24} {'n':>4} {'c':>4}"
    head += "".join(f"pass@{k}".rjust(col) for k in ks)
    head += "".join(f"pass^{k}".rjust(col) for k in ks)
    lines = [head, "-" * len(head)]
    for t in report["per_task"]:
        row = f"{t['name'][:24]:<24} {t['n']:>4} {t['c']:>4}"
        for k in ks:
            v = t["pass_at_k"].get(str(k))
            row += ("(skip)" if v is None else _fmt(v)).rjust(col)
        for k in ks:
            v = t["pass_hat_k"].get(str(k))
            row += ("(skip)" if v is None else _fmt(v)).rjust(col)
        lines.append(row)
    agg = report["aggregate"]
    row = f"{'MEAN':<24} {'':>4} {'':>4}"
    for k in ks:
        row += _fmt(agg[str(k)]["pass_at_k_mean"]).rjust(col)
    for k in ks:
        row += _fmt(agg[str(k)]["pass_hat_k_mean"]).rjust(col)
    lines.append(row)
    row = f"{'GAP pass@k-pass^k':<24} {'':>4} {'':>4}"
    for k in ks:
        row += _fmt(agg[str(k)]["reliability_gap"]).rjust(col)
    row += " " * (col * len(ks))
    lines.append(row)
    return "\n".join(lines)


def render_markdown(report: dict) -> str:
    """GitHub-markdown table with one relaxed/strict pair of columns per k."""
    ks = report["ks"]
    head = "| task | n | c |"
    sep = "|---|---:|---:|"
    for k in ks:
        head += f" pass@{k} | pass^{k} |"
        sep += "---:|---:|"
    rows = [head, sep]
    for t in report["per_task"]:
        row = f"| {t['name']} | {t['n']} | {t['c']} |"
        for k in ks:
            a = t["pass_at_k"].get(str(k))
            s = t["pass_hat_k"].get(str(k))
            row += f" {'skip' if a is None else _fmt(a)} | {'skip' if s is None else _fmt(s)} |"
        rows.append(row)
    agg = report["aggregate"]
    row = "| **mean** |  |  |"
    for k in ks:
        row += f" **{_fmt(agg[str(k)]['pass_at_k_mean'])}** | {_fmt(agg[str(k)]['pass_hat_k_mean'])} |"
    rows.append(row)
    return "\n".join(rows)


def _parse_ks(text: str) -> list[int]:
    try:
        ks = [int(part) for part in text.split(",") if part.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"bad --ks {text!r}: {exc}") from exc
    if not ks or any(k < 1 for k in ks):
        raise argparse.ArgumentTypeError("--ks must be comma-separated positive integers")
    if len(set(ks)) != len(ks):
        raise argparse.ArgumentTypeError("--ks values must be unique")
    return sorted(ks)


def _parse_unit(text: str) -> float:
    try:
        value = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected a number, got {text!r}") from exc
    if not 0.0 <= value <= 1.0:
        raise argparse.ArgumentTypeError(f"threshold must be within [0, 1], got {value}")
    return value


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Zero-dep eval pass@k calculator: unbiased pass@k (at "
                    "least one pass, Chen et al. 2021) and strict pass^k "
                    "(all k pass, tau-bench) from raw trial outcomes.")
    p.add_argument("source", nargs="?", default="-",
                   help="task JSON path, or '-' for stdin (default)")
    p.add_argument("--ks", type=_parse_ks, default=[1],
                   help="comma-separated k values (default: 1)")
    p.add_argument("--json", action="store_true", dest="as_json",
                   help="print the full JSON report instead of the table")
    p.add_argument("--json-out", metavar="PATH",
                   help="also write the JSON report to PATH")
    p.add_argument("--markdown", action="store_true",
                   help="print a GitHub-markdown table instead of the plain table")
    p.add_argument("--min-pass-at-k", type=_parse_unit, default=None, metavar="F",
                   help="fail (rc 1) if any aggregate pass@k mean is below F")
    p.add_argument("--min-pass-hat-k", type=_parse_unit, default=None, metavar="F",
                   help="fail (rc 1) if any aggregate pass^k mean is below F")
    p.add_argument("--quiet", action="store_true",
                   help="suppress stdout (exit codes still apply)")
    args = p.parse_args(argv)

    try:
        tasks = load_tasks(args.source)
        report = compute(tasks, args.ks)
    except InputLawError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"ERROR: cannot read {args.source!r}: {exc.strerror}", file=sys.stderr)
        return 3

    failures = check_gates(report, args.min_pass_at_k, args.min_pass_hat_k)
    report["gate_failures"] = failures

    if args.json_out:
        try:
            with open(args.json_out, "w", encoding="utf-8") as fh:
                json.dump(report, fh, indent=2)
                fh.write("\n")
        except OSError as exc:
            print(f"ERROR: cannot write {args.json_out!r}: {exc.strerror}",
                  file=sys.stderr)
            return 3

    if not args.quiet:
        if args.as_json:
            json.dump(report, sys.stdout, indent=2)
            sys.stdout.write("\n")
        elif args.markdown:
            print(render_markdown(report))
        else:
            print(render_table(report))
        for line in failures:
            print(f"GATE FAIL: {line}", file=sys.stderr)

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
