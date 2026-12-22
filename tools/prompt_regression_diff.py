#!/usr/bin/env python3
"""Wave 82 — prompt-regression diff report generator (baseline vs candidate).

Pure-Python, stdlib-only, offline, deterministic. Reads two eval JSON files
(one per prompt/model version) and emits, for the task ids they share:

  1. ``regression_report.md``   — Markdown: summary, 2x2 concordance table,
     per-task flip tables (regressions, then fixes), scope-change table, laws;
  2. ``index.html``             — standalone offline page carrying the same
     tables as real text (inline CSS, zero external resources, zero script);
  3. ``regression_summary.json``— envelope ``l3-portfolio/prompt-regression/v1``.

Input shape (both files, same shape)::

    {"run_id": "baseline-2026-12-20",
     "tasks": [{"id": "t01", "passed": true, "score": 0.91}]}

``score`` is optional; when BOTH sides carry a finite number the report emits
a per-task ``score_delta``.

Cell taxonomy over the PAIRED tasks (ids present in both files):

    pass_pass  a   baseline passed, candidate passed   (concordant)
    pass_fail  b   baseline passed, candidate FAILED   -> REGRESSION
    fail_pass  c   baseline failed, candidate passed   -> FIX
    fail_fail  d   baseline failed, candidate failed   (concordant)

Laws (all disclosed in the emitted artefacts, none hidden):

  - ids are aligned by exact string match; a task present in only one file is
    ``added`` (candidate only) or ``removed`` (baseline only) and NEVER enters
    any rate, the 2x2 table or the flip tables;
  - only the DISCORDANT pairs (b and c) carry information about change; the
    concordant cells a and d are reported but never used to decide a verdict;
  - the paired significance test is McNemar's EXACT two-sided test: under the
    null of equal marginals, b ~ Binomial(b + c, 0.5), and
    ``p = min(1, 2 * sum_{k=0..min(b,c)} C(n,k) / 2**n)`` with ``n = b + c``;
    with n == 0 there is no evidence and p is 1.0 by definition;
  - verdict: ``stable`` (n == 0) > ``unresolved`` (p >= alpha) >
    ``regressed`` (b > c) / ``improved`` (c > b). A tie b == c can never be
    significant, because min(b,c) = n/2 puts at least half the mass in the
    tail, so p == 1.0;
  - the EXIT CODE is a CI gate, not the verdict: rc 2 iff at least one
    regression exists, rc 1 on a validation defect, rc 0 otherwise. A prompt
    change that breaks a previously-passing task fails the gate even when the
    net move is not statistically significant;
  - ``alpha`` is a declared input (default 0.05); it is never tuned to make a
    diff look resolved.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "prompt-regression-diff"
SCHEMA = "l3-portfolio/prompt-regression/v1"
DEFAULT_ALPHA = 0.05

CELLS = ("pass_pass", "pass_fail", "fail_pass", "fail_fail")

LAWS = [
    "ids are aligned by exact string match; a task present in only one file is added (candidate only) or removed (baseline only) and NEVER enters any rate, the 2x2 table or the flip tables",
    "only the DISCORDANT pairs (b = pass->fail, c = fail->pass) carry information about change; concordant cells a and d are reported but never decide a verdict",
    "McNemar EXACT two-sided test: under equal marginals b ~ Binomial(b+c, 0.5); p = min(1, 2 * sum_{k=0..min(b,c)} C(n,k) / 2**n); n == 0 => p == 1.0 (no evidence)",
    "verdict precedence: stable (n == 0) > unresolved (p >= alpha) > regressed (b > c) / improved (c > b)",
    "a tie b == c can never be significant: min(b,c) = n/2 puts at least half the binomial mass in the tail, so p == 1.0",
    "the exit code is a CI GATE, not the verdict: rc 2 iff at least one regression exists, rc 1 on a validation defect, rc 0 otherwise",
    "alpha is a declared input (default 0.05) and is never tuned to make a diff look resolved",
    "score_delta is emitted only when BOTH sides carry a finite numeric score; booleans are rejected as scores",
]

# Fixed synthetic pair. 12 paired tasks + 1 added + 1 removed. Designed so the
# headline looks alarming and is NOT significant: 3 regressions against 1 fix
# gives n = 4 discordant pairs and p = 0.625.
SYNTHETIC_BASELINE = {
    "run_id": "baseline-prompt-v7",
    "tasks": [
        {"id": "t01", "passed": True, "score": 0.91},
        {"id": "t02", "passed": True, "score": 0.88},
        {"id": "t03", "passed": True},
        {"id": "t04", "passed": False, "score": 0.21},
        {"id": "t05", "passed": False, "score": 0.34},
        {"id": "t06", "passed": True, "score": 0.77},
        {"id": "t07", "passed": True},
        {"id": "t08", "passed": True, "score": 0.95},
        {"id": "t09", "passed": False},
        {"id": "t10", "passed": True, "score": 0.63},
        {"id": "t11", "passed": True},
        {"id": "t12", "passed": True, "score": 0.80},
        {"id": "t14", "passed": True, "score": 0.72},
    ],
}

SYNTHETIC_CANDIDATE = {
    "run_id": "candidate-prompt-v8",
    "tasks": [
        {"id": "t01", "passed": True, "score": 0.93},
        {"id": "t02", "passed": False, "score": 0.41},
        {"id": "t03", "passed": True},
        {"id": "t04", "passed": False, "score": 0.19},
        {"id": "t05", "passed": True, "score": 0.58},
        {"id": "t06", "passed": True, "score": 0.77},
        {"id": "t07", "passed": False},
        {"id": "t08", "passed": True, "score": 0.94},
        {"id": "t09", "passed": False},
        {"id": "t10", "passed": False, "score": 0.30},
        {"id": "t11", "passed": True},
        {"id": "t12", "passed": True, "score": 0.80},
        {"id": "t13", "passed": True, "score": 0.66},
    ],
}


# ------------------------------------------------------------------- input


def validate_run(payload: object, label: str) -> dict:
    """Return ``{"run_id", "tasks"}`` or raise ValueError naming the defect.

    ``label`` ("baseline" / "candidate") prefixes every message so a caller
    knows which file is wrong.
    """
    if not isinstance(payload, dict):
        raise ValueError(f"{label}: payload must be an object")
    if "tasks" not in payload:
        raise ValueError(f"{label}: missing required key 'tasks'")
    tasks = payload["tasks"]
    if not isinstance(tasks, list) or not tasks:
        raise ValueError(f"{label}: 'tasks' must be a non-empty list")
    run_id = payload.get("run_id", f"{label}-unnamed")
    if not isinstance(run_id, str) or not run_id:
        raise ValueError(f"{label}: 'run_id' must be a non-empty string")
    seen: set[str] = set()
    for i, task in enumerate(tasks):
        if not isinstance(task, dict):
            raise ValueError(f"{label}: tasks[{i}] must be an object")
        for key in ("id", "passed"):
            if key not in task:
                raise ValueError(
                    f"{label}: tasks[{i}] missing required key '{key}'")
        tid = task["id"]
        if not isinstance(tid, str) or not tid:
            raise ValueError(
                f"{label}: tasks[{i}].id must be a non-empty string")
        if tid in seen:
            raise ValueError(f"{label}: duplicate task id {tid!r}")
        seen.add(tid)
        if type(task["passed"]) is not bool:
            raise ValueError(
                f"{label}: task {tid}: 'passed' must be a boolean, got "
                f"{type(task['passed']).__name__}")
        if "score" in task and task["score"] is not None:
            score = task["score"]
            if type(score) is bool or not isinstance(score, (int, float)):
                raise ValueError(
                    f"{label}: task {tid}: 'score' must be a number, got "
                    f"{type(score).__name__}")
            if not math.isfinite(score):
                raise ValueError(
                    f"{label}: task {tid}: 'score' must be finite")
    return {"run_id": run_id, "tasks": tasks}


def load_run(path: Path, label: str) -> dict:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"{label}: cannot read {path}: {exc}") from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label}: {path} is not valid JSON: {exc}") from exc
    return validate_run(payload, label)


# ------------------------------------------------------------------- maths


def mcnemar_exact(regressions: int, fixes: int) -> float:
    """Two-sided exact McNemar p-value over the discordant pairs."""
    n = regressions + fixes
    if n == 0:
        return 1.0
    k = min(regressions, fixes)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def _score(task: dict) -> float | None:
    value = task.get("score")
    return None if value is None else float(value)


def _cell(base: bool, cand: bool) -> str:
    if base and cand:
        return "pass_pass"
    if base and not cand:
        return "pass_fail"
    if not base and cand:
        return "fail_pass"
    return "fail_fail"


def build_report(baseline: dict, candidate: dict,
                 alpha: float = DEFAULT_ALPHA,
                 source: str = "files") -> dict:
    if not isinstance(alpha, (int, float)) or type(alpha) is bool:
        raise ValueError("alpha must be a number")
    if not 0.0 < float(alpha) < 1.0:
        raise ValueError("alpha must lie strictly inside (0, 1)")
    alpha = float(alpha)

    base_by_id = {t["id"]: t for t in baseline["tasks"]}
    cand_by_id = {t["id"]: t for t in candidate["tasks"]}
    paired_ids = [t["id"] for t in baseline["tasks"] if t["id"] in cand_by_id]
    if not paired_ids:
        raise ValueError(
            "baseline and candidate share no task ids: nothing to compare "
            f"(baseline={sorted(base_by_id)}, "
            f"candidate={sorted(cand_by_id)})")

    tasks: list[dict] = []
    for tid in paired_ids:
        b, c = base_by_id[tid], cand_by_id[tid]
        cell = _cell(b["passed"], c["passed"])
        bs, cs = _score(b), _score(c)
        delta = None if bs is None or cs is None else cs - bs
        tasks.append({
            "id": tid,
            "baseline_passed": b["passed"],
            "candidate_passed": c["passed"],
            "cell": cell,
            "flipped": cell in ("pass_fail", "fail_pass"),
            "direction": {"pass_fail": "regression",
                          "fail_pass": "fix"}.get(cell),
            "baseline_score": bs,
            "candidate_score": cs,
            "score_delta": delta,
        })
    added = [{"id": t["id"], "candidate_passed": t["passed"],
              "candidate_score": _score(t)}
             for t in candidate["tasks"] if t["id"] not in base_by_id]
    removed = [{"id": t["id"], "baseline_passed": t["passed"],
                "baseline_score": _score(t)}
               for t in baseline["tasks"] if t["id"] not in cand_by_id]

    counts = {cell: sum(1 for t in tasks if t["cell"] == cell)
              for cell in CELLS}
    a, b, c, d = (counts[k] for k in CELLS)
    n = b + c
    p = mcnemar_exact(b, c)
    if n == 0:
        verdict = "stable"
    elif p >= alpha:
        verdict = "unresolved"
    elif b > c:
        verdict = "regressed"
    elif c > b:
        verdict = "improved"
    else:
        verdict = "unresolved"          # unreachable: a tie gives p == 1.0
    paired = len(tasks)
    return {
        "schema": SCHEMA,
        "source": source,
        "alpha": alpha,
        "baseline_run_id": baseline["run_id"],
        "candidate_run_id": candidate["run_id"],
        "paired": paired,
        "concordance": {
            "pass_pass": a, "pass_fail": b, "fail_pass": c, "fail_fail": d,
        },
        "discordant": n,
        "regressions": b,
        "fixes": c,
        "net_delta": c - b,
        "mcnemar_exact_p": p,
        "significant": n > 0 and p < alpha,
        "verdict": verdict,
        "baseline_pass_rate": (a + b) / paired,
        "candidate_pass_rate": (a + c) / paired,
        "pass_rate_delta": (c - b) / paired,
        "added": added,
        "removed": removed,
        "scope_changes": len(added) + len(removed),
        "regression_ids": [t["id"] for t in tasks
                           if t["direction"] == "regression"],
        "fix_ids": [t["id"] for t in tasks
                    if t["direction"] == "fix"],
        "tasks": tasks,
        "laws": LAWS,
    }


# ---------------------------------------------------------------- markdown


def _md_cell(value: object) -> str:
    """Escape a Markdown table cell: pipes and newlines must not break rows."""
    text = "—" if value is None else str(value)
    return text.replace("\\", "\\\\").replace("|", "\\|").replace(
        "\n", " ").replace("\r", " ")


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100.0 * x:.1f}%"


def _num(x: float | None) -> str:
    return "—" if x is None else f"{x:+.3f}"


def render_markdown(report: dict) -> str:
    conc = report["concordance"]
    out = [
        "# Prompt-regression diff",
        "",
        f"- baseline: `{report['baseline_run_id']}`",
        f"- candidate: `{report['candidate_run_id']}`",
        f"- paired tasks: **{report['paired']}** · added {len(report['added'])}"
        f" · removed {len(report['removed'])}",
        f"- baseline pass rate {_pct(report['baseline_pass_rate'])} → "
        f"candidate {_pct(report['candidate_pass_rate'])} "
        f"({_num(report['pass_rate_delta'] * 100)} pts)",
        f"- regressions **{report['regressions']}** · fixes "
        f"**{report['fixes']}** · discordant pairs {report['discordant']}",
        f"- McNemar exact two-sided p = **{report['mcnemar_exact_p']:.4f}** "
        f"(alpha {report['alpha']}) → **{report['verdict']}**",
        "",
        "## Concordance (paired tasks only)",
        "",
        "| | candidate pass | candidate fail |",
        "|---|---|---|",
        f"| baseline pass | {conc['pass_pass']} | {conc['pass_fail']} |",
        f"| baseline fail | {conc['fail_pass']} | {conc['fail_fail']} |",
        "",
        "## Regressions (pass → fail)",
        "",
    ]
    regressions = [t for t in report["tasks"]
                   if t["direction"] == "regression"]
    out += _md_flip_table(regressions, "regression")
    out += ["", "## Fixes (fail → pass)", ""]
    out += _md_flip_table([t for t in report["tasks"]
                           if t["direction"] == "fix"], "fix")
    out += ["", "## Scope changes (never scored)", ""]
    if report["added"] or report["removed"]:
        out += ["| task | change | side result | side score |",
                "|---|---|---|---|"]
        for row in report["added"]:
            out.append(
                f"| {_md_cell(row['id'])} | added | "
                f"{_md_cell('pass' if row['candidate_passed'] else 'fail')} | "
                f"{_md_cell(_fmt_score(row['candidate_score']))} |")
        for row in report["removed"]:
            out.append(
                f"| {_md_cell(row['id'])} | removed | "
                f"{_md_cell('pass' if row['baseline_passed'] else 'fail')} | "
                f"{_md_cell(_fmt_score(row['baseline_score']))} |")
    else:
        out.append("None — both files cover exactly the same task ids.")
    out += ["", "## Laws", ""]
    out += [f"{i}. {law}" for i, law in enumerate(report["laws"], 1)]
    out += ["", f"Schema `{SCHEMA}`. Generated by "
                "`tools/prompt_regression_diff.py` — deterministic, offline, "
                "stdlib-only.", ""]
    return "\n".join(out)


def _fmt_score(x: float | None) -> str:
    return "—" if x is None else f"{x:.3f}"


def _md_flip_table(rows: list[dict], kind: str) -> list[str]:
    if not rows:
        return [f"None — no {kind}s." if kind == "regression"
                else "None — no fixes.", ""]
    lines = ["| task | baseline | candidate | baseline score | "
             "candidate score | score delta |", "|---|---|---|---|---|---|"]
    for t in rows:
        lines.append(
            f"| {_md_cell(t['id'])} | "
            f"{'pass' if t['baseline_passed'] else 'fail'} | "
            f"{'pass' if t['candidate_passed'] else 'fail'} | "
            f"{_md_cell(_fmt_score(t['baseline_score']))} | "
            f"{_md_cell(_fmt_score(t['candidate_score']))} | "
            f"{_md_cell(_num(t['score_delta']))} |")
    return lines + [""]


# -------------------------------------------------------------------- HTML

HTML_CSS = """
:root{color-scheme:dark}
body{margin:0;background:#0f1319;color:#e9edf4;
 font:15px/1.55 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:960px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:26px;margin:0 0 8px}
h2{font-size:18px;margin:32px 0 10px}
.lede{color:#98a6bc;margin:0 0 20px}
.panel{background:#141922;border:1px solid #242c38;border-radius:10px;
 padding:16px 18px;margin:16px 0}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{border-bottom:1px solid #242c38;padding:7px 8px;text-align:left;
 vertical-align:top}
th{color:#98a6bc;font-weight:600;white-space:nowrap}
td.num,th.num{text-align:right;font-family:ui-monospace,monospace}
code{font-family:ui-monospace,monospace;font-size:13px}
.k{color:#98a6bc}
.v{font-family:ui-monospace,monospace;font-size:18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
 gap:12px}
.tag{font-family:ui-monospace,monospace;font-size:12px;color:#98a6bc}
.pass{color:#34d399}
.fail{color:#f87171}
footer{color:#98a6bc;font-size:13px;margin-top:28px}
"""


def _pf(flag: bool) -> str:
    return ('<span class="pass">pass</span>' if flag
            else '<span class="fail">fail</span>')


def _html_flip_rows(rows: list[dict]) -> str:
    return "\n".join(
        f"<tr><td><code>{html.escape(t['id'])}</code></td>"
        f"<td>{_pf(t['baseline_passed'])}</td>"
        f"<td>{_pf(t['candidate_passed'])}</td>"
        f"<td class=\"num\">{html.escape(_fmt_score(t['baseline_score']))}</td>"
        f"<td class=\"num\">{html.escape(_fmt_score(t['candidate_score']))}</td>"
        f"<td class=\"num\">{html.escape(_num(t['score_delta']))}</td></tr>"
        for t in rows)


def _html_scope_rows(report: dict) -> str:
    rows = [f"<tr><td><code>{html.escape(r['id'])}</code></td>"
            f"<td>added</td><td>{_pf(r['candidate_passed'])}</td>"
            f"<td class=\"num\">"
            f"{html.escape(_fmt_score(r['candidate_score']))}</td></tr>"
            for r in report["added"]]
    rows += [f"<tr><td><code>{html.escape(r['id'])}</code></td>"
             f"<td>removed</td><td>{_pf(r['baseline_passed'])}</td>"
             f"<td class=\"num\">"
             f"{html.escape(_fmt_score(r['baseline_score']))}</td></tr>"
             for r in report["removed"]]
    return "\n".join(rows)


def render_html(report: dict) -> str:
    conc = report["concordance"]
    regressions = [t for t in report["tasks"]
                   if t["direction"] == "regression"]
    fixes = [t for t in report["tasks"] if t["direction"] == "fix"]
    law_items = "\n".join(f"<li>{html.escape(law)}</li>"
                          for law in report["laws"])
    scope_body = (_html_scope_rows(report) if report["scope_changes"]
                  else "<tr><td colspan=\"4\">None — both files cover exactly "
                       "the same task ids.</td></tr>")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Prompt-regression diff - AI-eval portfolio</title>
<meta name="description" content="Baseline versus candidate eval diff: per-task pass/fail flips, concordance table and an exact McNemar test over the discordant pairs.">
<style>{HTML_CSS}</style>
</head>
<body>
<main>
<h1>Prompt-regression diff</h1>
<p class="lede">Baseline <code>{html.escape(report['baseline_run_id'])}</code>
versus candidate <code>{html.escape(report['candidate_run_id'])}</code>,
aligned by task id. Verdict is driven ONLY by the discordant pairs.
Schema <code>{html.escape(SCHEMA)}</code>. Zero external resources: inline CSS,
no script, no CDN.</p>

<div class="panel">
<div class="grid">
<div><span class="k">Regressions</span><br><span class="v">{report['regressions']}</span></div>
<div><span class="k">Fixes</span><br><span class="v">{report['fixes']}</span></div>
<div><span class="k">Discordant pairs</span><br><span class="v">{report['discordant']}</span></div>
<div><span class="k">McNemar exact p</span><br><span class="v">{report['mcnemar_exact_p']:.4f}</span></div>
<div><span class="k">Verdict</span><br><span class="v">{html.escape(report['verdict'])}</span></div>
<div><span class="k">Pass-rate delta</span><br><span class="v">{_num(report['pass_rate_delta'] * 100)} pts</span></div>
</div>
<p class="tag">paired {report['paired']} · added {len(report['added'])} ·
removed {len(report['removed'])} · baseline pass rate
{_pct(report['baseline_pass_rate'])} · candidate
{_pct(report['candidate_pass_rate'])} · alpha {report['alpha']} ·
significant {str(report['significant']).lower()}</p>
</div>

<h2 id="pr-concordance">Concordance (paired tasks only)</h2>
<div class="panel">
<table>
<thead><tr><th></th><th class="num">candidate pass</th>
<th class="num">candidate fail</th></tr></thead>
<tbody>
<tr><td>baseline pass</td><td class="num">{conc['pass_pass']}</td>
<td class="num">{conc['pass_fail']}</td></tr>
<tr><td>baseline fail</td><td class="num">{conc['fail_pass']}</td>
<td class="num">{conc['fail_fail']}</td></tr>
</tbody>
</table>
</div>

<h2 id="pr-regressions">Regressions, pass to fail ({len(regressions)})</h2>
<div class="panel">
<table>
<thead><tr><th>Task</th><th>Baseline</th><th>Candidate</th>
<th class="num">Baseline score</th><th class="num">Candidate score</th>
<th class="num">Score delta</th></tr></thead>
<tbody>
{_html_flip_rows(regressions) or '<tr><td colspan="6">None - no regressions.</td></tr>'}
</tbody>
</table>
</div>

<h2 id="pr-fixes">Fixes, fail to pass ({len(fixes)})</h2>
<div class="panel">
<table>
<thead><tr><th>Task</th><th>Baseline</th><th>Candidate</th>
<th class="num">Baseline score</th><th class="num">Candidate score</th>
<th class="num">Score delta</th></tr></thead>
<tbody>
{_html_flip_rows(fixes) or '<tr><td colspan="6">None - no fixes.</td></tr>'}
</tbody>
</table>
</div>

<h2 id="pr-scope">Scope changes, never scored
({report['scope_changes']})</h2>
<div class="panel">
<table>
<thead><tr><th>Task</th><th>Change</th><th>Side result</th>
<th class="num">Side score</th></tr></thead>
<tbody>
{scope_body}
</tbody>
</table>
</div>

<h2 id="pr-laws">The laws (disclosed, no hidden constants)</h2>
<div class="panel">
<ol>
{law_items}
</ol>
</div>

<footer>Generated by <code>tools/prompt_regression_diff.py</code> -
deterministic, offline, stdlib-only, zero external resources. The exit code is
a CI gate (rc 2 when any regression exists), not the statistical verdict.
Schema <code>{html.escape(SCHEMA)}</code>.</footer>
</main>
</body>
</html>
"""


# --------------------------------------------------------------- artifacts


def write_artifacts(out_dir: Path, report: dict, markdown: str,
                    page: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "json": out_dir / "regression_summary.json",
        "md": out_dir / "regression_report.md",
        "html": out_dir / "index.html",
    }
    paths["json"].write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    paths["md"].write_text(markdown, encoding="utf-8")
    paths["html"].write_text(page, encoding="utf-8")
    return paths


def write_inputs(out_dir: Path, baseline: dict, candidate: dict) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {"baseline": out_dir / "baseline.json",
             "candidate": out_dir / "candidate.json"}
    for key, payload in (("baseline", baseline), ("candidate", candidate)):
        paths[key].write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--baseline", help="baseline eval JSON (omit for the "
                                       "fixed synthetic pair)")
    ap.add_argument("--candidate", help="candidate eval JSON (omit for the "
                                        "fixed synthetic pair)")
    ap.add_argument("--alpha", type=float, default=DEFAULT_ALPHA,
                    help="significance level for the exact McNemar test")
    ap.add_argument("--out-dir", default=str(RUN_DIR))
    ap.add_argument("--json", action="store_true",
                    help="print the summary envelope instead of the digest")
    args = ap.parse_args(argv)
    if bool(args.baseline) != bool(args.candidate):
        print("prompt_regression_diff: --baseline and --candidate must be "
              "given together", file=sys.stderr)
        return 1
    out_dir = Path(args.out_dir)
    try:
        if args.baseline:
            baseline = load_run(Path(args.baseline), "baseline")
            candidate = load_run(Path(args.candidate), "candidate")
            source = "files"
        else:
            baseline = validate_run(SYNTHETIC_BASELINE, "baseline")
            candidate = validate_run(SYNTHETIC_CANDIDATE, "candidate")
            source = "synthetic"
        report = build_report(baseline, candidate, args.alpha, source)
    except ValueError as exc:
        print(f"prompt_regression_diff: {exc}", file=sys.stderr)
        return 1
    markdown = render_markdown(report)
    page = render_html(report)
    write_artifacts(out_dir, report, markdown, page)
    if not args.baseline:
        write_inputs(out_dir, baseline, candidate)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"PROMPT-REGRESSION: {report['baseline_run_id']} -> "
              f"{report['candidate_run_id']} | paired={report['paired']} "
              f"regressions={report['regressions']} "
              f"fixes={report['fixes']} "
              f"discordant={report['discordant']} | "
              f"p={report['mcnemar_exact_p']:.4f} alpha={report['alpha']} "
              f"verdict={report['verdict']} | "
              f"pass rate {_pct(report['baseline_pass_rate'])} -> "
              f"{_pct(report['candidate_pass_rate'])} | "
              f"wrote regression_report.md, index.html, "
              f"regression_summary.json to {out_dir}")
    return 2 if report["regressions"] else 0


if __name__ == "__main__":
    sys.exit(main())
