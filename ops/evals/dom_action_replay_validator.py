#!/usr/bin/env python3
"""dom_action_replay_validator.py — synthetic DOM action replay validator (JSON -> MD).

Pure stdlib. Reads a synthetic recorded browser action sequence

    {"trace_id": "synthetic-replay-001", "steps": [
       {"step_id": "s2", "timestamp": 100, "action": "click",
        "target": "#btn-a", "depends_on": ["s1"]}, ...]}

and validates it against three defect classes — MISSING TARGETS
(step ``target`` empty/absent on a targeted action), DUPLICATE
TIMESTAMPS (steps sharing one ``timestamp``), and UNREACHABLE STEPS
(dependency-graph reachability: dangling refs, cascades, cycles) —
then renders a Markdown validation report: a findings table (order,
step_id, timestamp, defect, detail) plus a defect census (always all
three defect rows, even when zero) and a PASS/FAIL verdict.

Sibling: ops/evals/grounding_error_bucket_digest.py +
error_taxonomy_matrix.py (same envelope + determinism laws); this
tool adds the JSON action-trace input and the defect-class laws.

LAWS:
- SCHEMA LAW: top level a dict with non-empty str ``trace_id`` and a
  non-empty list ``steps``; every step a dict with a unique non-empty
  str ``step_id``, int ``timestamp`` >= 0 (bools rejected), non-empty
  str ``action``, optional str ``target`` (absent -> ""), optional
  ``depends_on`` str | list[str] (empty strings rejected); codes
  ``bad_json`` / ``bad_trace_id`` / ``bad_steps`` / ``bad_step_N`` /
  ``bad_step_id_N`` / ``dup_step_id_N`` / ``bad_timestamp_N`` /
  ``bad_action_N`` / ``bad_target_N`` / ``bad_depends_on_N``,
  N = 1-BASED step index -> rc 3, ``darv:`` prefix.
- TARGET LAW: the targeted actions are exactly click, type, hover,
  select; each must carry a non-empty (whitespace-stripped) target or
  it yields a ``missing_target`` finding. Every other action (navigate,
  wait, scroll, keypress, unknown ones) is untargated.
- DUPLICATE-TIMESTAMPS LAW: every step whose timestamp appears >= 2
  times yields a finding; detail lists the other sharers sorted.
- UNREACHABLE LAW: a step is unreachable when, transitively, it
  depends on an unknown step id (``depends on unknown step X``), on an
  unreachable step (``depends on unreachable X``), or participates in
  a dependency cycle (``dependency cycle via Y`` — the back-edge path
  member points at its own cycle successor). Three-colour DFS in
  document + dependency order; FIRST cause wins (setdefault).
- FINDINGS ORDER LAW: findings sorted by step document order, then by
  defect class order missing_target < duplicate_timestamp <
  unreachable; ``order`` is 1-based over the sorted list.
- CENSUS/VERDICT LAW: census = {steps, defects, missing_target,
  duplicate_timestamp, unreachable, verdict}; verdict PASS iff
  defects == 0.
- MIRROR LAW: every Markdown findings row is rendered verbatim from
  its envelope finding (order/step_id/timestamp/defect/detail).
- DETERMINISM LAW: byte-identical Markdown for identical input;
  ``markdown_sha256`` in the envelope equals the ``--out`` bytes.
- TRUNCATION LAW: ``--top-n N`` renders only the first N findings in
  the MD table; the envelope keeps the FULL record plus ``top_n`` /
  ``findings_kept`` / ``findings_dropped``; a ``> findings truncated:
  top N of T shown, D dropped`` banner appears iff D > 0. Non-int or
  negative N -> ``bad_top_n`` rc 3.
- VERDICT-GATE LAW: ``--fail-on-verdict`` exits 4 when the verdict is
  FAIL; PASS exits 0; validation errors stay rc 3.

CLI:

    python3 dom_action_replay_validator.py trace.json \
        [--title TITLE] [--out FILE] [--json] [--quiet] \
        [--top-n N] [--fail-on-verdict]

Exit codes: 0 success, 3 validation failure (messages prefixed
``darv:``), 4 FAIL verdict under ``--fail-on-verdict``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/dom-action-replay-validator/v2"
DEFAULT_TITLE = "Synthetic DOM action replay"
TARGETED_ACTIONS = ("click", "type", "hover", "select")
DEFECTS = ("missing_target", "duplicate_timestamp", "unreachable")


def _fail(code: str) -> None:
    print(f"darv: {code}", file=sys.stderr)
    raise SystemExit(3)


def parse(text: str) -> tuple[str, list[dict]]:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        _fail("bad_json")
    if not isinstance(doc, dict):
        _fail("bad_json")
    trace_id = doc.get("trace_id")
    if not isinstance(trace_id, str) or not trace_id.strip():
        _fail("bad_trace_id")
    steps = doc.get("steps")
    if not isinstance(steps, list) or not steps:
        _fail("bad_steps")
    out: list[dict] = []
    seen: set[str] = set()
    for i, st in enumerate(steps, start=1):
        if not isinstance(st, dict):
            _fail(f"bad_step_{i}")
        sid = st.get("step_id")
        if not isinstance(sid, str) or not sid.strip():
            _fail(f"bad_step_id_{i}")
        if sid in seen:
            _fail(f"dup_step_id_{i}")
        seen.add(sid)
        ts = st.get("timestamp")
        if not isinstance(ts, int) or isinstance(ts, bool) or ts < 0:
            _fail(f"bad_timestamp_{i}")
        act = st.get("action")
        if not isinstance(act, str) or not act.strip():
            _fail(f"bad_action_{i}")
        target = st.get("target", "")
        if not isinstance(target, str):
            _fail(f"bad_target_{i}")
        dep = st.get("depends_on")
        deps: list[str] = []
        if dep is not None:
            if isinstance(dep, str):
                if not dep.strip():
                    _fail(f"bad_depends_on_{i}")
                deps = [dep]
            elif isinstance(dep, list) and all(
                isinstance(d, str) and d.strip() for d in dep
            ):
                deps = list(dep)
            else:
                _fail(f"bad_depends_on_{i}")
        out.append(
            {"step_id": sid, "timestamp": ts, "action": act,
             "target": target, "deps": deps}
        )
    return trace_id, out


def _unreachable(steps: list[dict]) -> dict[str, str]:
    """step_id -> first unreachable cause (three-colour DFS, doc order)."""
    by_id = {s["step_id"]: s for s in steps}
    state: dict[str, int] = {}  # 0/absent white, 1 grey, 2 black
    stack: list[str] = []
    unreachable: dict[str, str] = {}

    def visit(sid: str) -> None:
        state[sid] = 1
        stack.append(sid)
        for dep in by_id[sid]["deps"]:
            if dep not in by_id:
                unreachable.setdefault(sid, f"depends on unknown step {dep}")
                continue
            st = state.get(dep, 0)
            if st == 1:  # grey -> back edge: cycle
                idx = stack.index(dep)
                path = stack[idx:]
                for k, m in enumerate(path):
                    via = path[k + 1] if k + 1 < len(path) else dep
                    unreachable.setdefault(
                        m, f"dependency cycle via {via}")
            elif st == 2:
                if dep in unreachable:
                    unreachable.setdefault(
                        sid, f"depends on unreachable {dep}")
            else:
                visit(dep)
                if dep in unreachable and sid not in unreachable:
                    unreachable.setdefault(
                        sid, f"depends on unreachable {dep}")
        state[sid] = 2
        stack.pop()

    for s in steps:
        if state.get(s["step_id"], 0) == 0:
            visit(s["step_id"])
    return unreachable


def build_report(trace_id: str, steps: list[dict],
                 top_n: int | None = None) -> dict:
    findings: list[tuple[int, int, dict]] = []

    def add(i: int, defect: str, detail: str) -> None:
        findings.append((i, DEFECTS.index(defect), {
            "step_id": steps[i]["step_id"],
            "timestamp": steps[i]["timestamp"],
            "defect": defect,
            "detail": detail,
        }))

    for i, s in enumerate(steps):
        if s["action"] in TARGETED_ACTIONS and not s["target"].strip():
            add(i, "missing_target",
                f"targeted action `{s['action']}` has no target")

    by_ts: dict[int, list[int]] = {}
    for i, s in enumerate(steps):
        by_ts.setdefault(s["timestamp"], []).append(i)
    for i, s in enumerate(steps):
        others = sorted(
            steps[j]["step_id"] for j in by_ts[s["timestamp"]] if j != i)
        if others:
            add(i, "duplicate_timestamp",
                f"shares timestamp {s['timestamp']} with " + ", ".join(others))

    idx_of = {s["step_id"]: i for i, s in enumerate(steps)}
    for sid, detail in _unreachable(steps).items():
        add(idx_of[sid], "unreachable", detail)

    findings.sort(key=lambda t: (t[0], t[1]))
    recs = [{"order": order, **f} for order, (_, _, f)
            in enumerate(findings, start=1)]
    census = {
        "steps": len(steps),
        "defects": len(recs),
        "missing_target": sum(
            1 for r in recs if r["defect"] == "missing_target"),
        "duplicate_timestamp": sum(
            1 for r in recs if r["defect"] == "duplicate_timestamp"),
        "unreachable": sum(
            1 for r in recs if r["defect"] == "unreachable"),
        "verdict": "PASS" if not recs else "FAIL",
    }
    total = len(recs)
    kept = total if top_n is None else min(top_n, total)
    return {"schema": SCHEMA, "trace_id": trace_id,
            "census": census, "findings": recs,
            "top_n": top_n, "findings_kept": kept,
            "findings_dropped": total - kept}


def render_md(env: dict, title: str) -> str:
    c = env["census"]
    lines = [
        f"# DOM action replay validation — {title}",
        "",
        f"- trace: {env['trace_id']} · steps: {c['steps']}"
        f" · defects: {c['defects']}"
        f" (missing-target: {c['missing_target']},"
        f" duplicate-timestamps: {c['duplicate_timestamp']},"
        f" unreachable: {c['unreachable']})",
        f"- verdict: **{c['verdict']}**",
        "",
        "## Findings",
        "",
        "| order | step_id | timestamp | defect | detail |",
        "|---|---|---|---|---|",
    ]
    for f in env["findings"][:env["findings_kept"]]:
        lines.append(
            f"| {f['order']} | {f['step_id']} | {f['timestamp']}"
            f" | {f['defect']} | {f['detail']} |")
    if env["findings_dropped"]:
        lines += ["", f"> findings truncated: top {env['top_n']} of"
                  f" {c['defects']} shown, {env['findings_dropped']} dropped"]
    lines += ["", "## Defect census", "",
              "| defect | count | steps |", "|---|---|---|"]
    for d in DEFECTS:
        sids = [f["step_id"] for f in env["findings"] if f["defect"] == d]
        lines.append(f"| {d} | {c[d]} | {', '.join(sids) if sids else '—'} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="path to the synthetic trace JSON")
    ap.add_argument("--title", default=DEFAULT_TITLE, help="report title")
    ap.add_argument("--out", help="write the Markdown report to FILE")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of Markdown")
    ap.add_argument("--quiet", action="store_true",
                    help="print nothing to stdout (pair with --out)")
    ap.add_argument("--top-n", default=None,
                    help="render only the top N findings in the table")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="exit 4 when the verdict is FAIL")
    a = ap.parse_args(argv)

    path = Path(a.input)
    if not path.is_file():
        _fail(f"bad_input {a.input}")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        _fail(f"bad_input {a.input} ({exc})")

    top_n = None
    if a.top_n is not None:
        try:
            top_n = int(a.top_n)
        except ValueError:
            _fail("bad_top_n")
        if top_n < 0:
            _fail("bad_top_n")
    trace_id, steps = parse(text)
    env = build_report(trace_id, steps, top_n=top_n)
    md = render_md(env, a.title)
    env["markdown_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()

    if a.out:
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
    if a.json:
        print(json.dumps(env, indent=2))
    elif not a.quiet:
        sys.stdout.write(md)
    return 4 if (a.fail_on_verdict
                 and env["census"]["verdict"] == "FAIL") else 0


if __name__ == "__main__":
    raise SystemExit(main())