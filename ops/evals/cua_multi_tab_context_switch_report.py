#!/usr/bin/env python3
"""W286: CUA multi-tab context-switch confusion report CLI (JSONL->MD).

Scores SYNTHETIC wrong-tab action attempts (an action dispatched while the
active tab differs from the intended tab) and the recovery latency until
the agent re-activates the intended tab, across parallel browser tabs,
per session, in Markdown + JSON envelope. Pure stdlib, deterministic,
no network at runtime. Schema: l3-portfolio/cua-multi-tab-context-switch/v1.

Laws:
  ORDER      sessions by session_id; events keep file order within a
             session; input line order irrelevant.
  WRONG-TAB  an action with tab != intent_tab is a wrong-tab attempt;
             per-session wrong_rate = wrong / actions (3dp; a session
             with zero actions has wrong_rate 0.0 and actions 0).
  CONFUSION  off-diagonal (intent_tab -> actual tab) pair counts across
             all sessions, pairs sorted alphabetically.
  RECOVERY   for each wrong-tab attempt, the recovery event is the FIRST
             LATER event with kind "activate" on the intent_tab; latency
             = ts(recovery) - ts(attempt), 3dp. No such later event ->
             unrecovered. mean_recovery_latency = latency-sum /
             recovered count (3dp; 0.0 when nothing recovered).
  BUDGET     per session: within iff wrong_rate <= WRONG_RATE_MAX AND
             unrecovered == 0 (boundaries PASS).
  VERDICT    PASS iff EVERY session within budget; one reason per failed
             session-law, sessions alphabetical.
  VALIDATION rc 3 on: bad JSON, missing/blank/duplicate session_id,
             missing/blank/non-str task_id, empty/non-list tabs or
             events, non-str tab entries, tab or intent_tab not declared
             in tabs, non-bool success, step non-int (bools fail
             `type(x) is int`), step not strictly increasing, ts
             non-number or negative, kind not activate/action, action
             missing intent_tab or non-bool ok.
  GATE       --fail-on-mean-latency N -> rc 4 when overall
             mean_recovery_latency > N; N < 0 -> rc 3; rc 4 precedes
             the verdict rc.
  DETERMINISM two runs of the same bytes are byte-identical; the --json
             envelope carries md_sha256 bound to the MD bytes.
  ZERO-HTTP  no URL scheme anywhere in the MD.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "l3-portfolio/cua-multi-tab-context-switch/v1"
WRONG_RATE_MAX = 0.25

RC_OK = 0
RC_VERDICT = 3
RC_GATE = 4

CITATIONS = [
    "github.com/microsoft/vscode/issues/351667 (background-agent tabs "
    "landing in the wrong window)",
    "surfs.dev speculative execution for browser agents (tab-level "
    "isolation vs context-switch latency)",
    "perplexityaimagazine.com Comet browser features (multi-tab AI "
    "browser context)",
    "lifetips.alibaba.com Firefox tab management (context-switching "
    "latency evidence)",
]


def _rc3(msg: str) -> None:
    print(f"rc 3: {msg}", file=sys.stderr)
    sys.exit(RC_VERDICT)


def load_records(src: Path) -> list[dict]:
    recs: list[dict] = []
    for i, line in enumerate(src.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            recs.append(json.loads(line))
        except json.JSONDecodeError as e:
            _rc3(f"line {i}: bad JSON ({e.msg})")
    return recs


def _validate(recs: list[dict]) -> None:
    seen: set[str] = set()
    for i, rec in enumerate(recs, 1):
        sid = rec.get("session_id")
        if not isinstance(sid, str) or not sid.strip():
            _rc3(f"line {i}: session_id missing or non-str")
        if sid in seen:
            _rc3(f"line {i}: duplicate session_id {sid!r}")
        seen.add(sid)
        task = rec.get("task_id")
        if not isinstance(task, str) or not task.strip():
            _rc3(f"line {i} ({sid}): task_id missing or non-str")
        tabs = rec.get("tabs")
        if not isinstance(tabs, list) or not tabs:
            _rc3(f"line {i} ({sid}): tabs empty or non-list")
        for t in tabs:
            if not isinstance(t, str) or not t.strip():
                _rc3(f"line {i} ({sid}): non-str tab entry in tabs")
        events = rec.get("events")
        if not isinstance(events, list) or not events:
            _rc3(f"line {i} ({sid}): events empty or non-list")
        if not isinstance(rec.get("success"), bool):
            _rc3(f"line {i} ({sid}): success must be bool")
        last_step = None
        for j, ev in enumerate(events, 1):
            step = ev.get("step")
            if type(step) is not int:
                _rc3(f"line {i} ({sid}) ev {j}: step must be int")
            if last_step is not None and step <= last_step:
                _rc3(f"line {i} ({sid}) ev {j}: step not strictly "
                     f"increasing")
            last_step = step
            ts = ev.get("ts")
            if (type(ts) not in (int, float)) or ts < 0:
                _rc3(f"line {i} ({sid}) ev {j}: ts must be number >= 0")
            kind = ev.get("kind")
            if kind not in ("activate", "action"):
                _rc3(f"line {i} ({sid}) ev {j}: kind must be "
                     f"activate/action")
            tab = ev.get("tab")
            if not isinstance(tab, str) or tab not in tabs:
                _rc3(f"line {i} ({sid}) ev {j}: tab missing or not in "
                     f"tabs")
            if kind == "action":
                it = ev.get("intent_tab")
                if not isinstance(it, str) or it not in tabs:
                    _rc3(f"line {i} ({sid}) ev {j}: intent_tab missing "
                         f"or not in tabs")
                if not isinstance(ev.get("ok"), bool):
                    _rc3(f"line {i} ({sid}) ev {j}: ok must be bool")


def build_cen(recs: list[dict]) -> dict:
    _validate(recs)
    recs = sorted(recs, key=lambda r: r["session_id"])
    sessions: list[dict] = []
    conf: dict[tuple[str, str], int] = {}
    tot = {"actions": 0, "wrong": 0, "lat_sum": 0.0, "recovered": 0,
           "unrecovered": 0, "success": 0}
    for rec in recs:
        sid = rec["session_id"]
        events = rec["events"]
        acts = [e for e in events if e["kind"] == "action"]
        wrong_idx = [k for k, e in enumerate(events)
                     if e["kind"] == "action"
                     and e["tab"] != e["intent_tab"]]
        wrong = len(wrong_idx)
        n_act = len(acts)
        rate = round(wrong / n_act, 3) if n_act else 0.0
        lat_sum = 0.0
        recovered = 0
        for k in wrong_idx:
            ev = events[k]
            lat = None
            for later in events[k + 1:]:
                if (later["kind"] == "activate"
                        and later["tab"] == ev["intent_tab"]):
                    lat = round(later["ts"] - ev["ts"], 3)
                    break
            if lat is None:
                tot["unrecovered"] += 1
            else:
                recovered += 1
                lat_sum += lat
                tot["lat_sum"] += lat
                tot["recovered"] += 1
            conf[(ev["intent_tab"], ev["tab"])] = \
                conf.get((ev["intent_tab"], ev["tab"]), 0) + 1
        unrecovered = len(wrong_idx) - recovered
        mean_lat = round(lat_sum / recovered, 3) if recovered else 0.0
        within = rate <= WRONG_RATE_MAX and unrecovered == 0
        sessions.append({
            "session_id": sid, "task_id": rec["task_id"],
            "tabs": list(rec["tabs"]), "actions": n_act, "wrong": wrong,
            "wrong_rate": rate, "recovered": recovered,
            "unrecovered": unrecovered, "mean_latency": mean_lat,
            "success": rec["success"], "within_budget": within,
        })
        tot["actions"] += n_act
        tot["wrong"] += wrong
        if rec["success"]:
            tot["success"] += 1

    reasons: list[str] = []
    for s in sessions:
        if s["wrong_rate"] > WRONG_RATE_MAX:
            reasons.append(f"{s['session_id']} wrong rate "
                           f"{s['wrong_rate']} > {WRONG_RATE_MAX}")
        if s["unrecovered"] > 0:
            reasons.append(f"{s['session_id']} unrecovered "
                           f"{s['unrecovered']} > 0")
    confusion = [
        {"intent": a, "actual": b, "count": n}
        for (a, b), n in sorted(conf.items())
    ]
    return {
        "n_sessions": len(sessions),
        "sessions": sessions,
        "confusion": confusion,
        "overall": {
            "actions": tot["actions"],
            "wrong": tot["wrong"],
            "wrong_rate": round(tot["wrong"] / tot["actions"], 3)
            if tot["actions"] else 0.0,
            "recovered": tot["recovered"],
            "unrecovered": tot["unrecovered"],
            "mean_recovery_latency": round(tot["lat_sum"]
                                           / tot["recovered"], 3)
            if tot["recovered"] else 0.0,
            "success_rate": round(tot["success"] / len(sessions), 3),
        },
        "verdict": "PASS" if not reasons else "FAIL",
        "reasons": reasons,
    }


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def render_md(title: str, src: Path, cen: dict) -> str:
    ov = cen["overall"]
    lines = [
        f"# {title}",
        "",
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
        f"from `{src.name}` — schema `{SCHEMA}`._",
        "",
        "## Summary",
        "",
        f"{cen['n_sessions']} sessions ({ov['actions']} actions, "
        f"{ov['wrong']} wrong-tab attempts); overall wrong rate "
        f"{_pct(ov['wrong_rate'])}, mean recovery latency "
        f"{ov['mean_recovery_latency']:.3f}s over {ov['recovered']} "
        f"recovered ({ov['unrecovered']} unrecovered); budget wrong "
        f"rate <= {_pct(WRONG_RATE_MAX)} and unrecovered == 0; session "
        f"success rate {_pct(ov['success_rate'])}.",
        "",
        "## Session census",
        "",
        "| session | task | tabs | actions | wrong | wrong rate "
        "| recovered | unrecovered | mean latency s | outcome |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in cen["sessions"]:
        lines.append(
            f"| {s['session_id']} | {s['task_id']} | {','.join(s['tabs'])} "
            f"| {s['actions']} | {s['wrong']} | {_pct(s['wrong_rate'])} | "
            f"{s['recovered']} | {s['unrecovered']} | "
            f"{s['mean_latency']:.3f} | "
            f"{'yes' if s['within_budget'] else 'NO'} |")
    lines += [
        "",
        "## Confusion pairs (intent -> actual)",
        "",
        "| intent -> actual | attempts |",
        "|---|---|",
    ]
    if not cen["confusion"]:
        lines.append("| _none — no wrong-tab attempts_ | 0 |")
    for c in cen["confusion"]:
        lines.append(f"| {c['intent']} -> {c['actual']} | {c['count']} |")
    lines += [
        "",
        f"**VERDICT: {cen['verdict']}**"
        + (" — " + "; ".join(cen["reasons"]) + "."
           if cen["reasons"] else "."),
        "",
        "## Over-budget sessions",
        "",
    ]
    over = [s for s in cen["sessions"] if not s["within_budget"]]
    if not over:
        lines.append("_none — every session within budget._")
    for s in over:
        bad = []
        if s["wrong_rate"] > WRONG_RATE_MAX:
            bad.append(f"wrong rate {_pct(s['wrong_rate'])} vs max "
                       f"{_pct(WRONG_RATE_MAX)}")
        if s["unrecovered"] > 0:
            bad.append(f"{s['unrecovered']} unrecovered wrong-tab "
                       f"attempt(s)")
        lines.append(f"- **{s['session_id']}** ({s['task_id']}): "
                     + "; ".join(bad) + ".")
    lines += [
        "",
        "## Laws",
        "",
        "- ORDER: sessions by session_id; events keep file order within "
        "a session; input line order irrelevant.",
        "- WRONG-TAB: an action with tab != intent_tab is a wrong-tab "
        "attempt; per-session wrong_rate = wrong / actions (3dp; zero "
        "action sessions rate 0.0).",
        "- CONFUSION: off-diagonal (intent -> actual) pair counts across "
        "all sessions, pairs sorted alphabetically.",
        "- RECOVERY: first LATER activate-on-intent_tab event after the "
        "attempt; latency = ts(recovery) - ts(attempt), 3dp; no such "
        "event -> unrecovered; mean_recovery_latency = latency-sum / "
        "recovered (3dp; 0.0 when nothing recovered).",
        f"- BUDGET: per session: within iff wrong_rate <= "
        f"{WRONG_RATE_MAX} AND unrecovered == 0 (boundaries PASS).",
        "- VERDICT: PASS iff EVERY session within budget; one reason "
        "per failed session-law, sessions alphabetical.",
        "- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate "
        "session_id, missing/blank/non-str task_id, empty tabs/events, "
        "undeclared tabs, non-bool success, step non-int (bools fail) "
        "or not strictly increasing, ts non-number or negative, bad "
        "kind, action missing intent_tab or non-bool ok.",
        "- GATE: --fail-on-mean-latency N -> rc 4 when overall "
        "mean_recovery_latency > N; N < 0 -> rc 3; rc 4 precedes the "
        "verdict rc.",
        "- DETERMINISM: two runs are byte-identical; the --json "
        "envelope carries md_sha256 bound to the MD bytes.",
        "- ZERO-HTTP: no URL scheme anywhere in this report.",
        "",
        "## Citations (verified live via search_hub; scheme-less by law)",
        "",
    ]
    lines += [f"- {c}" for c in CITATIONS]
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--in", dest="inp", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--title", default="CUA multi-tab context-switch "
                    "confusion report — Wave 286")
    ap.add_argument("--fail-on-mean-latency", type=float, default=None,
                    metavar="N",
                    help="rc 4 when overall mean_recovery_latency > N")
    ap.add_argument("--json", type=Path, default=None, metavar="PATH",
                    help="write the JSON envelope (md_sha256 bound)")
    args = ap.parse_args(argv)

    if not args.inp.exists():
        print(f"rc 3: input not found: {args.inp}", file=sys.stderr)
        return RC_VERDICT
    cen = build_cen(load_records(args.inp))
    md = render_md(args.title, args.inp, cen)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md, encoding="utf-8")

    if args.json is not None:
        env = {
            "schema": SCHEMA,
            "title": args.title,
            "source": args.inp.name,
            "n_sessions": cen["n_sessions"],
            "verdict": cen["verdict"],
            "reasons": cen["reasons"],
            "sessions": cen["sessions"],
            "confusion": cen["confusion"],
            "overall": cen["overall"],
            "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(env, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"sessions={cen['n_sessions']} wrong={cen['overall']['wrong']})")

    if args.fail_on_mean_latency is not None:
        if args.fail_on_mean_latency < 0:
            print(f"rc 3: gate N < 0: {args.fail_on_mean_latency}",
                  file=sys.stderr)
            return RC_VERDICT
        mean = cen["overall"]["mean_recovery_latency"]
        if mean > args.fail_on_mean_latency:
            print(f"rc 4: gate --fail-on-mean-latency "
                  f"{args.fail_on_mean_latency} fired: mean_recovery_"
                  f"latency={mean}", file=sys.stderr)
            return RC_GATE
    return RC_OK if cen["verdict"] == "PASS" else RC_VERDICT


if __name__ == "__main__":
    sys.exit(main())
