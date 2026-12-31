#!/usr/bin/env python3
"""Benchmark delta table: baseline vs candidate scores as Markdown.

Reads two eval run JSON files of the shape used by
``tools/prompt_regression_diff.py``::

    {"run_id": "baseline-...", "tasks": [{"id": "t01", "score": 0.91}]}

and emits a deterministic Markdown table: one row per task id seen
on either side, with baseline/candidate scores, signed delta, and a
status — ``gain`` (▲), ``regression`` (▼), ``unchanged`` (—) or
``missing`` (present on one side only). Rows sort regressions first,
then gains, then unchanged, then missing (by id within a group).
Deltas within ``--threshold`` of zero count as unchanged.
``--lower-is-better`` flips gain/regression for latency-style scores.

Usage: python3 tools/bench_delta_table.py --before BASE.json
        --after CANDIDATE.json [--threshold 0.0] [--lower-is-better]
        [--format md|json] [--output PATH]
Exit 0 ok, 2 bad input.
"""
import argparse
import json
import sys
from pathlib import Path

_ORDER = {"regression": 0, "gain": 1, "unchanged": 2, "missing": 3}
_MARK = {"regression": "▼", "gain": "▲", "unchanged": "—", "missing": "·"}


def load_run(path):
    """Return (run_id, {task_id: score}) for one run JSON file."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or not isinstance(doc.get("tasks"), list):
        raise ValueError(f"{path}: expected object with a 'tasks' list")
    scores = {}
    for task in doc["tasks"]:
        if not isinstance(task, dict) or "id" not in task:
            raise ValueError(f"{path}: task without 'id': {task!r}")
        score = task.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise ValueError(f"{path}: task {task['id']!r} has no numeric "
                             f"'score': {score!r}")
        scores[str(task["id"])] = float(score)
    return str(doc.get("run_id", Path(path).name)), scores


def compute_deltas(before, after, threshold=0.0, lower_is_better=False):
    """Return sorted delta rows for two {id: score} maps.

    Each row: {id, before, after, delta, status}. ``before``/``after``
    are None when the id is missing on that side; ``delta`` is None
    for missing ids.
    """
    rows = []
    for task_id in sorted(set(before) | set(after)):
        base, cand = before.get(task_id), after.get(task_id)
        if base is None or cand is None:
            rows.append({"id": task_id, "before": base, "after": cand,
                         "delta": None, "status": "missing"})
            continue
        delta = cand - base
        if abs(delta) <= threshold:
            status = "unchanged"
        elif (delta > 0) != lower_is_better:
            status = "gain"
        else:
            status = "regression"
        rows.append({"id": task_id, "before": base, "after": cand,
                     "delta": delta, "status": status})
    rows.sort(key=lambda r: (_ORDER[r["status"]], r["id"]))
    return rows


def _fmt(value):
    return "—" if value is None else f"{value:.4f}"


def render_markdown(before_id, after_id, rows, threshold=0.0,
                    lower_is_better=False):
    """Markdown report: summary line + delta table."""
    counts = {status: sum(1 for r in rows if r["status"] == status)
              for status in _ORDER}
    lines = [
        "# Benchmark delta table",
        "",
        f"- Baseline: `{before_id}`; candidate: `{after_id}`",
        f"- Threshold: {threshold:g} (deltas within it count as unchanged); "
        f"higher-is-better: {not lower_is_better}",
        f"- {counts['gain']} gain(s), {counts['regression']} "
        f"regression(s), {counts['unchanged']} unchanged, "
        f"{counts['missing']} missing",
        "",
        "| Task | Baseline | Candidate | Delta | Status |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        if row["delta"] is None:
            delta_cell = "—"
        else:
            sign = "+" if row["delta"] > 0 else ""
            delta_cell = f"**{sign}{row['delta']:.4f} {_MARK[row['status']]}**"
        lines.append(
            f"| {row['id']} | {_fmt(row['before'])} | {_fmt(row['after'])} "
            f"| {delta_cell} | {row['status']} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--before", type=Path, required=True)
    ap.add_argument("--after", type=Path, required=True)
    ap.add_argument("--threshold", type=float, default=0.0)
    ap.add_argument("--lower-is-better", action="store_true")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--output", type=Path, default=None,
                    help="write here instead of stdout")
    args = ap.parse_args(argv)
    for path in (args.before, args.after):
        if not path.is_file():
            print(f"error: not a file: {path}", file=sys.stderr)
            return 2
    if args.threshold < 0:
        print("error: --threshold must be >= 0", file=sys.stderr)
        return 2
    try:
        before_id, before = load_run(args.before)
        after_id, after = load_run(args.after)
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    rows = compute_deltas(before, after, args.threshold, args.lower_is_better)
    if args.format == "json":
        text = json.dumps({"before": before_id, "after": after_id,
                           "threshold": args.threshold,
                           "lower_is_better": args.lower_is_better,
                           "rows": rows}, indent=2) + "\n"
    else:
        text = render_markdown(before_id, after_id, rows, args.threshold,
                               args.lower_is_better)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
