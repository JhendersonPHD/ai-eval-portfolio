#!/usr/bin/env python3
"""ci_workflow_duration_budget_cli.py — GitHub Actions duration vs budget summarizer.

W259 (2026-12-24, mm4_ci_portfolio). Read-only, pure stdlib, offline, no
clock, deterministic: takes a LOCAL timing JSON (already saved by
``gh api ... > file.json`` or the CI artifact step) and answers one question —
**does every step / job / run fit its target duration budget, and which step
ate the minute?** Markdown out, optional JSON sidecar.

Why this exists (video-overhaul mission): the lane now owns two GitHub
Actions workflows (``.github/workflows/pages.yml``,
``eval-regression-ci.yml``) and every new explainer/poster page makes CI
slower. Nobody had a budget gate: the repo's other ``*_budget`` CLIs
(``check_asset_byte_budget.py`` W237, ``check_case_study_word_budget.py``,
``check_poster_budgets.py``) all measure BYTES/WORDS on disk, never runtime.

Accepted input shapes (both GitHub REST; docs.github.com/rest/actions/
workflow-runs + workflow-jobs):
  T1 timings export — ``GET /repos/{o}/{r}/actions/runs/{run_id}/timing`` and
     the workflow-level export: ``{"total_ms": N, "run_duration_ms": N,
     "job_ms": [{"name": J, "duration_ms": N,
                 "steps_ms": [{"step": S, "duration_ms": N}]}],
     "critical": {...}, "workflow_name": W}``. The per-run endpoint is on the
     GitHub changelog 2025-02-02 closing-down list, so T2 is the durable
     source; ``total_ms`` EXCLUDES queue time (community #134857).
  T2 jobs list — ``GET /repos/{o}/{r}/actions/runs/{id}/jobs``:
     ``{"jobs": [{"name": J, "started_at": ISO, "completed_at": ISO,
                 "steps": [{"name": S, "started_at": ISO,
                            "completed_at": ISO}]}]}``
     Durations come from the ISO pairs (UTC, also parsed with a trailing Z);
     whole-second precision, and an empty ``completed_at`` means the step
     never ran -> skipped, never counted as 0 s.

Budget file (``--budgets``): JSON mapping a GLOB pattern to ``{"max_s": N}`` or
a bare number of seconds. Keys are matched against ``"<job>"`` for job-level
budgets and ``"<job>/<step>"`` for step-level budgets (fnmatch, ``*`` crosses
``/`` so ``"Deploy */upload-artifact"`` works; a bare ``"Set up Python"`` also
matches any job's step of that name). MOST-SPECIFIC WINS: the longest matching
pattern (by pattern length) is the budget; ties resolve alphabetically. A key
that matches nothing is a finding (B4) — stale budgets silently hide drift.

Laws (findings move rc to 1)
----------------------------
B1 ``step_over_budget``   step duration exceeds its matched budget.
B2 ``job_over_budget``    job duration exceeds its matched budget.
B3 ``run_over_budget``    run/total duration exceeds the ``"$run"`` budget.
B4 ``budget_unmatched``   a budget key matched no step or job (typo/renamed
                          step -> the old step is now unbudgeted).
B5 ``duration_unparseable`` a job/step carries neither ms nor usable ISO pair.

Advisories (rc 0 unless ``--strict-advisories``)
------------------------------------------------
A1 ``dominant_step``      one step eats >= ``--dominant-pct`` (default 40%) of
                          the run: the only cheap wins are here.
A2 ``job_without_steps``  timing entry has no step breakdown (T2 job with no
                          steps, or T1 without ``steps_ms``) — budget can only
                          be enforced at job level.
A3 ``step_unbudgeted``    step ran but matched no budget key: coverage gap.
A4 ``skipped_step``       a step never completed (no ``completed_at``); it is
                          excluded from totals, worth seeing.

Output: Markdown (``--md``) with run header, per-job table (step, seconds,
budget, verdict) sorted by job then duration desc, then the findings list.
Deterministic: no clock, no network; ties broken by name. Rows sorted by
``(job, -duration_s, step)``; findings by ``(law, kind, target)``.

Exit codes: 0 within budget · 1 findings · 2 usage/IO/fail-closed (missing
input file, neither accepted shape present, zero jobs).
Schema: l3-portfolio/ci-duration-budget/v1.
"""
from __future__ import annotations

import argparse
import datetime
import fnmatch
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/ci-duration-budget/v1"


def parse_iso(value: str) -> Optional[float]:
    """ISO-8601 -> POSIX seconds; None when unparseable."""
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.timestamp()


def load_entries(doc: Any) -> Tuple[List[Dict[str, Any]], str, Optional[float]]:
    """Both accepted shapes -> [(job, step, duration_s, skipped)] + run label +
    declared run total seconds (T1 total_ms; T2 has none)."""
    rows: List[Dict[str, Any]] = []
    label = ""
    total: Optional[float] = None
    if isinstance(doc, dict) and isinstance(doc.get("job_ms"), list):
        label = str(doc.get("workflow_name") or doc.get("name") or "(timings)")
        if isinstance(doc.get("total_ms"), (int, float)):
            total = doc["total_ms"] / 1000.0
        for job in doc["job_ms"]:
            name = str(job.get("name") or "(unnamed job)")
            steps = job.get("steps_ms")
            if not steps:
                rows.append({"job": name, "step": None,
                             "dur": _num(job.get("duration_ms")),
                             "advisory": "A2"})
                continue
            for st in steps:
                rows.append({"job": name, "step": _step_key(st),
                             "dur": _num(st.get("duration_ms")),
                             "advisory": ""})
        return rows, label, total
    if isinstance(doc, dict) and isinstance(doc.get("jobs"), list):
        label = str(doc.get("name") or "(jobs)")
        for job in doc["jobs"]:
            name = str(job.get("name") or "(unnamed job)")
            jstart, jend = parse_iso(job.get("started_at", "")), \
                parse_iso(job.get("completed_at", ""))
            steps = job.get("steps") or []
            if not steps:
                rows.append({"job": name, "step": None,
                             "dur": (jend - jstart) if (jstart is not None and
                                                        jend is not None) else None,
                             "advisory": "A2"})
                continue
            for st in steps:
                s0, s1 = parse_iso(st.get("started_at", "")), \
                    parse_iso(st.get("completed_at", ""))
                if st.get("completed_at") in (None, "") and \
                        st.get("conclusion") in (None, "skipped"):
                    rows.append({"job": name, "step": _step_key(st),
                                 "dur": None, "advisory": "A4"})
                    continue
                dur = (s1 - s0) if (s0 is not None and s1 is not None) else None
                rows.append({"job": name, "step": _step_key(st),
                             "dur": dur, "advisory": ""})
        return rows, label, total
    raise ValueError("neither job_ms (timings) nor jobs (jobs-list) array found")


def _num(value: Any) -> Optional[float]:
    if isinstance(value, (int, float)) and value >= 0:
        return value / 1000.0
    return None


def _step_key(st: Dict[str, Any]) -> str:
    """Timing rows key the step by ``name`` (jobs API) or ``step`` (timings
    endpoint; may be a bare number when the step has no name)."""
    for key in ("name", "step"):
        val = st.get(key)
        if isinstance(val, str) and val.strip():
            return val
    if st.get("step") is not None:
        return f"step {st['step']}"
    return "(unnamed step)"


def load_budgets(path: Path) -> Dict[str, float]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError("budget file must be a JSON object")
    out: Dict[str, float] = {}
    for key, val in doc.items():
        secs = val.get("max_s") if isinstance(val, dict) else val
        if isinstance(val, dict) and "max" in val and secs is None:
            secs = val["max"]
        try:
            f = float(secs)
        except (TypeError, ValueError):
            raise ValueError(f"budget '{key}' needs max_s (seconds)")
        if f <= 0:
            raise ValueError(f"budget '{key}' must be > 0 seconds")
        out[str(key)] = f
    return out


def match(patterns: Dict[str, float], target: str) -> Tuple[str, float]:
    """Longest-matching glob wins, ties alphabetically; ('', inf) if none."""
    hits = sorted(((-len(p), p) for p in patterns if fnmatch.fnmatchcase(target, p)))
    if not hits:
        return "", float("inf")
    return hits[0][1], patterns[hits[0][1]]


def audit(rows: List[Dict[str, Any]], budgets: Dict[str, float],
          total: Optional[float], dominant_pct: float) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    names: set = set()
    for r in rows:
        names.add(r["job"])
        if r["step"] is not None:
            names.add(f"{r['job']}/{r['step']}")
            names.add(r["step"])

    def hit(law: str, kind: str, target: str, detail: str,
            where: str = "finding") -> None:
        (findings if where == "finding" else advisories).append(
            {"law": law, "kind": kind, "target": target, "detail": detail})

    step_rows = [r for r in rows if r["step"] is not None and r["dur"] is not None]
    run_total = total if total is not None else \
        sum(r["dur"] for r in step_rows) if step_rows else None

    for r in rows:
        if r["advisory"] == "A2":
            hit("A2", "job_without_steps", r["job"],
                "job-level timing only; step budgets cannot be enforced",
                "advisory")
        if r["advisory"] == "A4":
            hit("A4", "skipped_step", f"{r['job']}/{r['step']}",
                "step never completed; excluded from totals", "advisory")
            continue
        if r["dur"] is None and r["advisory"] != "A4":
            hit("B5", "duration_unparseable",
                f"{r['job']}/{r['step'] if r['step'] else '(job-level)'}",
                "no ms value and no usable ISO pair", "finding")
            continue
        if r["step"] is None:
            continue

    for r in sorted(step_rows, key=lambda x: (x["job"], -x["dur"], x["step"])):
        target = f"{r['job']}/{r['step']}"
        pat, cap = match(budgets, target)
        if not pat:
            pat2, cap2 = match(budgets, r["step"])
            if pat2:
                pat, cap = pat2, cap2
                target = r["step"]
        if not pat:
            hit("A3", "step_unbudgeted", f"{r['job']}/{r['step']}",
                f"{r['dur']:.1f}s ran with no matching budget key", "advisory")
            continue
        if r["dur"] > cap:
            hit("B1", "step_over_budget", f"{r['job']}/{r['step']}",
                f"{r['dur']:.1f}s > {cap:.1f}s budget ({pat})")
        if run_total and r["dur"] / run_total * 100.0 >= dominant_pct:
            hit("A1", "dominant_step", f"{r['job']}/{r['step']}",
                f"{r['dur']:.1f}s = {r['dur'] / run_total * 100:.0f}% of the "
                f"{run_total:.0f}s run", "advisory")

    for job in sorted({r["job"] for r in rows}):
        jrows = [r for r in rows if r["job"] == job and r["dur"] is not None]
        jdur = sum(r["dur"] for r in jrows)
        pat, cap = match(budgets, job)
        if pat:
            if jdur > cap:
                hit("B2", "job_over_budget", job,
                    f"{jdur:.1f}s > {cap:.1f}s budget ({pat})")

    for key in sorted(budgets):
        if key != "$run" and not any(fnmatch.fnmatchcase(n, key) for n in names):
            hit("B4", "budget_unmatched", key,
                "budget pattern matched no step or job in this timing file")

    if run_total is not None:
        pat, cap = match(budgets, "$run")
        if pat:
            if run_total > cap:
                hit("B3", "run_over_budget", "$run",
                    f"run total {run_total:.1f}s > {cap:.1f}s budget")

    for f in findings:
        f["severity"] = "finding"
    for a in advisories:
        a["severity"] = "advisory"
    return {"findings": findings, "advisories": advisories,
            "run_total_s": (round(run_total, 3) if run_total is not None
                            else None)}


def render_md(label: str, rows: List[Dict[str, Any]], res: Dict[str, Any],
              budgets: Dict[str, float]) -> str:
    lines = [f"# CI duration budget — `{label}`", "",
             f"Verdict: **{'FAIL' if res['findings'] else 'PASS'}** · "
             f"steps {sum(1 for r in rows if r['step'])} · budgets "
             f"{len(budgets)} · findings {len(res['findings'])} · advisories "
             f"{len(res['advisories'])}", ""]
    for job in sorted({r["job"] for r in rows}):
        jr = [r for r in rows if r["job"] == job]
        lines += [f"## Job: `{job}`", "",
                  "| step | seconds | budget (pattern) | verdict |", "|---|---|---|---|"]
        for r in sorted(jr, key=lambda x: (-(x["dur"] or 0), x["step"] or "")):
            if r["step"] is None:
                lines.append(f"| (job-level only) | {_fmt(r['dur'])} | — | see B5/A2 |")
                continue
            tgt = f"{r['job']}/{r['step']}"
            pat, cap = match(budgets, tgt)
            if not pat:
                pat, cap = match(budgets, r["step"])
            if not pat:
                lines.append(f"| {r['step']} | {_fmt(r['dur'])} | unbudgeted | A3 |")
                continue
            ok = r["dur"] is not None and r["dur"] <= cap
            lines.append(f"| {r['step']} | {_fmt(r['dur'])} | {cap:.0f}s (`{pat}`) | "
                         f"{'ok' if ok else 'OVER'} |")
        lines.append("")
    lines += ["## Findings", "", "| law | kind | target | detail |", "|---|---|---|---|"]
    for f in sorted(res["findings"], key=lambda x: (x["law"], x["kind"], x["target"])):
        lines.append(f"| {f['law']} | {f['kind']} | `{f['target']}` | {f['detail']} |")
    if not res["findings"]:
        lines.append("| — | clean | | every step and job inside budget |")
    lines += ["", "## Advisories", "", "| law | kind | target | detail |",
              "|---|---|---|---|"]
    for a in sorted(res["advisories"], key=lambda x: (x["law"], x["kind"], x["target"])):
        lines.append(f"| {a['law']} | {a['kind']} | `{a['target']}` | {a['detail']} |")
    if not res["advisories"]:
        lines.append("| — | none | | |")
    return "\n".join(lines) + "\n"


def _fmt(dur: Optional[float]) -> str:
    return "—" if dur is None else f"{dur:.1f}"


def build(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="GitHub Actions step-duration vs budget summarizer")
    ap.add_argument("--timings", required=True, nargs="+",
                    help="local timing JSON(s): gh api timings or run-jobs "
                         "dumps; several files are judged as one run set")
    ap.add_argument("--budgets", default=None,
                    help="JSON glob -> {max_s} budget table")
    ap.add_argument("--md", default=None, help="write Markdown report here")
    ap.add_argument("--out-json", default=None, help="write schema JSON here")
    ap.add_argument("--dominant-pct", type=float, default=40.0,
                    help="A1 threshold, %% of run (default 40)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories move rc to 1")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    rows: List[Dict[str, Any]] = []
    labels: List[str] = []
    total: Optional[float] = None
    for name in sorted(args.timings):
        src = Path(name)
        if not src.is_file():
            print(f"ERROR timings not found: {src}", file=sys.stderr)
            return 2
        try:
            doc = json.loads(src.read_text(encoding="utf-8"))
            frows, label, ftotal = load_entries(doc)
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"ERROR timings {src.name}: {exc}", file=sys.stderr)
            return 2
        if not frows:
            print(f"ERROR timings {src.name}: no jobs/steps to judge",
                  file=sys.stderr)
            return 2
        rows += frows
        labels.append(label)
        total = (total or 0.0) + ftotal if ftotal is not None else total
    label = " · ".join(sorted(set(labels)))
    if not rows:
        print("ERROR timings: no jobs/steps to judge", file=sys.stderr)
        return 2
    budgets: Dict[str, float] = {}
    if args.budgets:
        try:
            budgets = load_budgets(Path(args.budgets))
        except (ValueError, json.JSONDecodeError, OSError) as exc:
            print(f"ERROR budgets: {exc}", file=sys.stderr)
            return 2

    res = audit(rows, budgets, total, args.dominant_pct)
    rc = 1 if (res["findings"] or (args.strict_advisories and res["advisories"])) else 0
    payload = {"schema": SCHEMA, "version": "1.0",
               "sources": [Path(n).name for n in sorted(args.timings)],
               "workflow": label, "rc": rc,
               "verdict": "FAIL" if rc else "PASS",
               "stats": {"steps": sum(1 for r in rows if r["step"]),
                         "jobs": len({r["job"] for r in rows}),
                         "budgets": len(budgets),
                         "run_total_s": res["run_total_s"]},
               "findings": res["findings"], "advisories": res["advisories"],
               "rows": [{"job": r["job"], "step": r["step"],
                         "duration_s": (round(r["dur"], 3) if r["dur"]
                                        is not None else None),
                         "note": r["advisory"]} for r in
                        sorted(rows, key=lambda x: (x["job"], x["step"] or ""))]}
    if args.md:
        Path(args.md).write_text(render_md(label, rows, res, budgets),
                                 encoding="utf-8")
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(payload, indent=1,
                                                  sort_keys=True) + "\n",
                                       encoding="utf-8")
    if not args.quiet:
        print(f"ci_duration_budget: {payload['verdict']} "
              f"(jobs={payload['stats']['jobs']} "
              f"steps={payload['stats']['steps']} "
              f"total={res['run_total_s']}s findings={len(res['findings'])} "
              f"advisories={len(res['advisories'])})")
        for f in sorted(res["findings"], key=lambda x: (x["law"], x["target"])):
            print(f"  {f['law']} {f['kind']} {f['target']} — {f['detail']}")
    return rc


def main(argv: Optional[List[str]] = None) -> int:
    try:
        return build(argv)
    except OSError as exc:
        print(f"ERROR io: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
