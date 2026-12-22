#!/usr/bin/env python3
"""trajectory_step_budget_report.py — multi-step CUA trajectory truncation &
step-budget report CLI (JSONL -> MD).

Analyzes synthetic multi-step browser-agent runs for budget exhaustion,
redundant navigations, and completion depth, rendering a Markdown report
with a per-run step-budget table, redundant-navigation findings, completion
depth, laws, and provenance. Grounded in the agent-loop literature on step
budgets and stopping criteria (banzailabs.fr "The AI agent loop: step
budget, stopping and handing back") and loop-termination patterns
(agentnative.dev "Agent Loop Termination Pattern: Stop Conditions That
Work" — iteration caps, budgets, and no-progress detection).

JSONL input law (one run record per line; blank lines skipped):

    {"run_id": ..., "task_id": ..., "step_budget": N,
     "steps": [{"action": ..., "url": ...}, ...]}

  * run_id      unique per run (duplicates -> dup_run_line_N)
  * task_id     non-empty task label
  * step_budget int >= 1 (the intended step cap)
  * steps       non-empty list; action in closed ACTIONS vocabulary;
                url a string ("" for non-navigate actions)

Laws:

- TRAJ LAW: run record schema above; closed action vocabulary
  navigate/click/type/scroll/submit/wait/done.
- COMPLETION LAW: a run is completed iff its LAST step's action is
  ``done``; otherwise truncated.
- EXHAUSTION LAW: exhausted = steps_used >= step_budget and not completed.
- UTILIZATION LAW: utilization = round(steps_used / step_budget, 3).
- REDUNDANCY LAW: a navigate step whose url was already visited by an
  earlier navigate in the same run is redundant; repeated_urls is the
  sorted set of repeated urls.
- DEPTH LAW: depth = len(steps) (completed runs end at ``done``, so depth
  is steps-until-done for completed runs and steps-reached otherwise).
- RUNS ORDER LAW: per-run rows render sorted by run_id; input order is
  irrelevant.
- VERDICT LAW: overall verdict PASS iff truncated == 0 and exhausted == 0.
- GATE LAW: ``--fail-on-max-redundant N`` (int >= 0; N < 0 -> rc 3
  bad_fail_on_max_redundant) exits 4 when any run's redundant_navigations
  > N; rc 3 precedes rc 4; default exit 3 on FAIL / 0 on PASS; validation
  errors exit 3 (messages prefixed ``tsb:``).
- FINDINGS LAW: runs with redundant_navigations > 0, sorted by run_id,
  each carrying its repeated urls.
- MIRROR LAW: per-run/finding rows render verbatim from envelope records.
- DETERMINISM: no clock, no randomness; markdown_sha256 pins the render;
  the provenance JSONL path is cwd-normalized so invocation style cannot
  change output bytes.

Usage:

    trajectory_step_budget_report.py INPUT.jsonl [--title T] [--out MD]
                                    [--json] [--quiet]
                                    [--fail-on-max-redundant N]

Exit codes: 0 PASS, 3 FAIL verdict (default) or validation failure,
4 gate fired with --fail-on-max-redundant.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

SCHEMA = "l3-portfolio/trajectory-step-budget-report/v1"
DEFAULT_TITLE = "Synthetic multi-step browser-agent runs"
GENERATOR = "trajectory_step_budget_report.py (wave 277, wt4_cua_grounding_v2)"

# TRAJ LAW: closed action vocabulary.
ACTIONS = ("navigate", "click", "type", "scroll", "submit", "wait", "done")

CITED_DOCS = (
    "https://banzailabs.fr/en/guides/ai-agent-loop-step-budget"
    " — The AI agent loop: step budget, stopping and handing back",
    "https://www.agentnative.dev/patterns/agent-loop-termination-pattern"
    " — Agent Loop Termination Pattern: stop conditions that work "
    "(iteration caps, budgets, no-progress detection)",
)

LAWS = (
    "TRAJ LAW: run = {run_id, task_id, step_budget >= 1, steps[]}; step = "
    "{action in closed vocabulary, url}; blank lines skipped; run_id unique.",
    "COMPLETION LAW: completed iff the last step's action is done; else "
    "truncated.",
    "EXHAUSTION LAW: exhausted = steps_used >= step_budget and not "
    "completed.",
    "UTILIZATION LAW: utilization = round(steps_used / step_budget, 3).",
    "REDUNDANCY LAW: a navigate step whose url was already visited by an "
    "earlier navigate in the same run is redundant; repeated_urls sorted.",
    "DEPTH LAW: depth = len(steps) (steps-until-done for completed runs).",
    "RUNS ORDER LAW: per-run rows sorted by run_id; input order "
    "irrelevant.",
    "VERDICT LAW: PASS iff truncated == 0 and exhausted == 0.",
    "GATE LAW: --fail-on-max-redundant N (int >= 0) exits 4 when any run's "
    "redundant_navigations > N; N < 0 exits 3; rc 3 precedes rc 4.",
    "FINDINGS LAW: runs with redundant_navigations > 0 sorted by run_id "
    "with repeated urls.",
    "MIRROR LAW: per-run/finding rows render verbatim from envelope "
    "records.",
    "DETERMINISM: no clock, no randomness; markdown_sha256 pins the "
    "render; provenance path cwd-normalized.",
)


def _fail(code: str) -> None:
    print(f"tsb: {code}", file=sys.stderr)
    raise SystemExit(3)


def parse(text: str) -> list[dict]:
    runs: list[dict] = []
    seen: set[str] = set()
    for i, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            _fail(f"bad_json_line_{i}")
        if not isinstance(rec, dict):
            _fail(f"bad_json_line_{i}")
        run_id = rec.get("run_id")
        task_id = rec.get("task_id")
        budget = rec.get("step_budget")
        steps = rec.get("steps")
        if (not isinstance(run_id, str) or not run_id
                or not isinstance(task_id, str) or not task_id
                or not isinstance(budget, int) or isinstance(budget, bool)
                or budget < 1
                or not isinstance(steps, list) or not steps):
            _fail(f"bad_run_line_{i}")
        if run_id in seen:
            _fail(f"dup_run_line_{i}")
        seen.add(run_id)
        clean_steps = []
        for st in steps:
            if (not isinstance(st, dict)
                    or st.get("action") not in ACTIONS
                    or not isinstance(st.get("url", ""), str)):
                _fail(f"bad_action_line_{i}")
            clean_steps.append({"action": st["action"],
                                "url": st.get("url", "")})
        runs.append({"run_id": run_id, "task_id": task_id,
                     "step_budget": budget, "steps": clean_steps})
    if not runs:
        _fail("empty")
    return runs


def build(rows: list[dict], title: str, source_jsonl=None) -> tuple[dict, str]:
    run_rows = []
    findings = []
    for rec in sorted(rows, key=lambda r: r["run_id"]):  # RUNS ORDER LAW
        steps = rec["steps"]
        budget = rec["step_budget"]
        steps_used = len(steps)
        nav_seen: set[str] = set()
        redundant = 0
        repeated: set[str] = set()
        # REDUNDANCY LAW: revisits of an earlier navigate url within the run.
        for st in steps:
            if st["action"] == "navigate":
                url = st["url"]
                if url in nav_seen:
                    redundant += 1
                    repeated.add(url)
                else:
                    nav_seen.add(url)
        completed = steps[-1]["action"] == "done"  # COMPLETION LAW
        exhausted = (steps_used >= budget) and not completed  # EXHAUSTION LAW
        row = {
            "run_id": rec["run_id"],
            "task_id": rec["task_id"],
            "steps_used": steps_used,
            "step_budget": budget,
            "utilization": round(steps_used / budget, 3),  # UTILIZATION LAW
            "exhausted": exhausted,
            "redundant_navigations": redundant,
            "completed": completed,
            "depth": steps_used,  # DEPTH LAW
            "repeated_urls": sorted(repeated),
        }
        run_rows.append(row)
        if redundant:  # FINDINGS LAW
            findings.append({
                "run_id": row["run_id"],
                "task_id": row["task_id"],
                "redundant_navigations": redundant,
                "repeated_urls": row["repeated_urls"],
            })
    completed_runs = [r for r in run_rows if r["completed"]]
    truncated_runs = [r for r in run_rows if not r["completed"]]
    exhausted_runs = [r for r in run_rows if r["exhausted"]]
    steps_total = sum(r["steps_used"] for r in run_rows)
    env = {
        "schema": SCHEMA,
        "title": title,
        "source_jsonl": source_jsonl,
        "census": {
            "runs": len(run_rows),
            "completed": len(completed_runs),
            "truncated": len(truncated_runs),
            "exhausted": len(exhausted_runs),
            "steps_total": steps_total,
            "redundant_total": sum(r["redundant_navigations"]
                                   for r in run_rows),
            "worst_utilization": max(r["utilization"] for r in run_rows),
            "mean_depth": round(steps_total / len(run_rows), 2),
        },
        "verdict": ("PASS" if not truncated_runs and not exhausted_runs
                    else "FAIL"),  # VERDICT LAW
        "runs": run_rows,
        "findings": findings,
    }
    md = _render(title, env)
    env["markdown_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return env, md


def _render(title: str, env: dict) -> str:
    c = env["census"]
    lines = [
        f"# Multi-step CUA trajectory truncation & step-budget report — "
        f"{title}",
        "",
        f"- runs: {c['runs']} · completed: {c['completed']} · "
        f"truncated: {c['truncated']} · budget-exhausted: {c['exhausted']} · "
        f"steps: {c['steps_total']} · "
        f"redundant navigations: {c['redundant_total']} · "
        f"worst utilization: {c['worst_utilization']} · "
        f"mean depth: {c['mean_depth']} · verdict: {env['verdict']}",
        "",
        "## Per-run step budget",
        "",
        "| run_id | task_id | steps | budget | utilization | "
        "exhausted | redundant navs | completed | depth |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    # MIRROR LAW: rows render verbatim from the envelope records.
    for r in env["runs"]:
        lines.append(
            f"| {r['run_id']} | {r['task_id']} | {r['steps_used']} | "
            f"{r['step_budget']} | {r['utilization']} | "
            f"{'yes' if r['exhausted'] else 'no'} | "
            f"{r['redundant_navigations']} | "
            f"{'yes' if r['completed'] else 'no'} | {r['depth']} |"
        )
    lines += ["", "## Redundant navigation findings", ""]
    if not env["findings"]:
        lines.append(
            "_No redundant navigations — every navigate targeted a fresh "
            "URL._")
    else:
        lines += [
            "| run_id | task_id | redundant navs | repeated urls |",
            "|---|---|---|---|",
        ]
        for f in env["findings"]:
            lines.append(
                f"| {f['run_id']} | {f['task_id']} | "
                f"{f['redundant_navigations']} | "
                f"{', '.join(f['repeated_urls'])} |"
            )
    done = [r for r in env["runs"] if r["completed"]]
    trunc = [r for r in env["runs"] if not r["completed"]]
    lines += ["", "## Completion depth", ""]
    if done:
        lines.append("- completed (depth = steps until done): "
                     + " · ".join(f"{r['run_id']} {r['depth']}"
                                  for r in done))
    else:
        lines.append("- completed: none")
    if trunc:
        lines.append("- truncated (depth = steps reached): "
                     + " · ".join(f"{r['run_id']} {r['depth']}"
                                  for r in trunc))
    else:
        lines.append("- truncated: none")
    lines.append("")
    lines += ["## Laws", ""]
    for law in LAWS:
        lines.append(f"- {law}")
    lines += ["", "## Provenance", "",
              f"- source JSONL: {env['source_jsonl'] or '(in-memory)'}",
              f"- generator: {GENERATOR}"]
    for doc in CITED_DOCS:
        lines.append(f"- cited: {doc}")
    return "\n".join(lines) + "\n"


def run(text: str, title: str = DEFAULT_TITLE, source_jsonl=None):
    rows = parse(text)
    return build(rows, title, source_jsonl)


def _source_label(path: str) -> str:
    """cwd-normalize so absolute-vs-relative invocation cannot change bytes."""
    p = os.path.realpath(path)
    try:
        return os.path.relpath(p, os.path.realpath(os.getcwd()))
    except ValueError:
        return p


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input",
                    help="JSONL input (one run record per line: run_id, "
                         "task_id, step_budget, steps[{action,url}])")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", help="write the Markdown report to this path")
    ap.add_argument("--json", action="store_true",
                    help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout report")
    ap.add_argument("--fail-on-max-redundant", type=int, default=None,
                    metavar="N",
                    help="exit 4 when any run's redundant_navigations > N "
                         "(int >= 0)")
    args = ap.parse_args(argv)
    # GATE LAW: validation (rc 3) precedes the rc 4 gate.
    if (args.fail_on_max_redundant is not None
            and args.fail_on_max_redundant < 0):
        print("tsb: bad_fail_on_max_redundant", file=sys.stderr)
        return 3
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"tsb: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, md = run(text, args.title, _source_label(args.input))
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
            f"tsb: wrote {args.out} "
            f"(sha256 {env['markdown_sha256'][:12]}) verdict {env['verdict']}",
            file=sys.stderr,
        )
    rc = 0 if env["verdict"] == "PASS" else 3
    if (args.fail_on_max_redundant is not None and any(
            r["redundant_navigations"] > args.fail_on_max_redundant
            for r in env["runs"])):
        rc = 4
    return rc


if __name__ == "__main__":
    sys.exit(main())