#!/usr/bin/env python3
"""Recovery action taxonomy report (JSONL -> Markdown).

Wave 275 (wt4_cua_grounding_v2): categorize synthetic browser-agent
retry / scroll / re-click recovery sequences and success-after-retry
rates. Pure stdlib, strict L2/L3 air-gap, deterministic (same input ->
same bytes; no timestamps).

Grounded in the error-recovery definition (finding a failure, returning
to a safe state, choosing the next useful step):
https://agentmode.ai/glossary/error-recovery

Laws (pinned in test_recovery_action_taxonomy_report.py):
  TAXONOMY   kind = action_type if action_type in RECOVERY_KINDS else "other"
  ORDER      census/sequence rows in fixed KIND_ORDER (other last)
  RATE       success_rate = eventual-success sessions containing the kind /
             sessions containing the kind (0.0 when the denominator is 0)
  SEQUENCE   run-length census of consecutive same-kind recovery events
             ("other" never joins or extends a run)
  GATE       --fail-on-min-recovery-rate N: rc 4 when the worst non-empty
             kind rate < N; N < 0 -> rc 3
  rc 3       malformed JSONL line or missing file.

Exit codes: 0 ok, 3 validation, 4 gate fired.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

RECOVERY_KINDS = ("retry", "scroll", "re_click", "back", "wait")
KIND_ORDER = RECOVERY_KINDS + ("other",)
SCHEMA = "recovery-action-taxonomy-report/v1"
GENERATOR = "recovery_action_taxonomy_report.py (wave 275, wt4_cua_grounding_v2)"
DEFAULT_TITLE = "Browser-Agent Recovery Action Taxonomy"
DEFAULT_OUT = Path("runs/recovery-action-taxonomy/report.md")


def classify(action_type: str) -> str:
    """TAXONOMY LAW: known recovery kind, else "other" (never crashes)."""
    return action_type if action_type in RECOVERY_KINDS else "other"


def fail(msg: str) -> "int":
    print(f"rc3: {msg}", file=sys.stderr)
    return 3


def load_rows(path: Path):
    rows = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"rc3: cannot read {path}: {exc}", file=sys.stderr)
        return None
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            print(f"rc3: {path}:{lineno}: malformed JSON: {exc}", file=sys.stderr)
            return None
    if not rows:
        print(f"rc3: {path}: no rows", file=sys.stderr)
        return None
    return rows


def analyse(rows):
    """Census + sequences + rates over session rows."""
    kinds = {k: {"sessions_with": 0, "occurrences": 0, "successes": 0, "rate": 0.0}
             for k in KIND_ORDER}
    seqs = {k: {"count": 0, "lengths": []} for k in RECOVERY_KINDS}
    n_events = 0
    trace_ids = set()
    for row in rows:
        trace_ids.add(str(row.get("trace_id", "?")))
        ok = bool(row.get("eventual_success"))
        seen = set()
        cur_kind, cur_len = None, 0
        for ev in row.get("events", []):
            n_events += 1
            k = classify(str(ev.get("action_type", "")))
            kinds[k]["occurrences"] += 1
            if k not in seen:
                seen.add(k)
            # SEQUENCE LAW: consecutive same-kind recovery events only.
            if k in RECOVERY_KINDS:
                if k == cur_kind:
                    cur_len += 1
                else:
                    if cur_kind is not None:
                        seqs[cur_kind]["count"] += 1
                        seqs[cur_kind]["lengths"].append(cur_len)
                    cur_kind, cur_len = k, 1
            else:
                if cur_kind is not None:
                    seqs[cur_kind]["count"] += 1
                    seqs[cur_kind]["lengths"].append(cur_len)
                cur_kind, cur_len = None, 0
        if cur_kind is not None:
            seqs[cur_kind]["count"] += 1
            seqs[cur_kind]["lengths"].append(cur_len)
        for k in seen:
            kinds[k]["sessions_with"] += 1
            if ok:
                kinds[k]["successes"] += 1
    for k in KIND_ORDER:
        c = kinds[k]
        c["rate"] = (c["successes"] / c["sessions_with"]) if c["sessions_with"] else 0.0
    seq_summary = {}
    for k in RECOVERY_KINDS:
        s = seqs[k]
        lengths = s["lengths"]
        seq_summary[k] = {
            "count": s["count"],
            "max_len": max(lengths) if lengths else 0,
            "mean_len": (sum(lengths) / len(lengths)) if lengths else 0.0,
        }
    nonempty = [kinds[k]["rate"] for k in KIND_ORDER if kinds[k]["sessions_with"]]
    worst = min(nonempty) if nonempty else 0.0
    worst_kind = next((k for k in KIND_ORDER
                       if kinds[k]["sessions_with"] and kinds[k]["rate"] == worst), "?")
    return {
        "trace_ids": sorted(trace_ids),
        "sessions": len(rows),
        "events": n_events,
        "kinds": kinds,
        "sequences": seq_summary,
        "worst_rate": worst,
        "worst_kind": worst_kind,
    }


def pct(rate: float) -> str:
    return f"{rate * 100:.1f}%"


def render_md(title: str, src: Path, a: dict) -> str:
    lines = [
        f"# {title}",
        "",
        f"Trace: {', '.join(a['trace_ids'])} · schema: {SCHEMA} · "
        f"sessions: {a['sessions']} · events: {a['events']}",
        "",
        "## Recovery kind census",
        "",
        "| kind | sessions with | occurrences | eventual success | success rate |",
        "|---|---:|---:|---:|---:|",
    ]
    for k in KIND_ORDER:
        c = a["kinds"][k]
        lines.append(
            f"| {k} | {c['sessions_with']} | {c['occurrences']} "
            f"| {c['successes']} | {pct(c['rate'])} |")
    lines += [
        "",
        "## Recovery sequences (consecutive same-kind runs)",
        "",
        "| kind | sequences | max length | mean length |",
        "|---|---:|---:|---:|",
    ]
    for k in RECOVERY_KINDS:
        s = a["sequences"][k]
        lines.append(
            f"| {k} | {s['count']} | {s['max_len']} | {s['mean_len']:.2f} |")
    lines += [
        "",
        "## Laws",
        "",
        "- **TAXONOMY** — `kind = action_type` when it is one of "
        + ", ".join(f"`{k}`" for k in RECOVERY_KINDS) +
        ", else `other`. Unknown action types never crash the report.",
        "- **ORDER** — census and sequence rows render in fixed taxonomy "
        "order (`other` last), independent of fixture row order.",
        "- **RATE** — success rate = eventual-success sessions containing "
        "the kind / sessions containing the kind; 0.0% when the "
        "denominator is zero.",
        "- **SEQUENCE** — a sequence is a run of consecutive same-kind "
        "recovery events; `other` never joins or extends a run.",
        "- **GATE** — `--fail-on-min-recovery-rate N` exits rc 4 when the "
        "worst non-empty kind rate is below N; N < 0 is rc 3.",
        "",
        "## Provenance",
        "",
        f"- fixture: `{src}`",
        f"- schema: `{SCHEMA}`",
        f"- sessions: {a['sessions']} · events: {a['events']} · "
        f"worst kind rate: {a['worst_kind']} {pct(a['worst_rate'])}",
        f"- generator: {GENERATOR}",
        "- deterministic: same input bytes -> same output bytes (no "
        "timestamps, no randomness).",
        "- definition source: agentmode.ai/glossary/error-recovery "
        "(failure -> safe state -> next useful step).",
        "- taxonomy reference: agentsuse.com/guides/agent-error-recovery "
        "(failure taxonomy and recovery patterns).",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("jsonl", help="recovery-trace JSONL fixture")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="Markdown report path")
    ap.add_argument("--json", type=Path, default=None,
                    help="write the summary envelope here")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--fail-on-min-recovery-rate", type=float, default=None,
                    dest="gate",
                    help="rc 4 when the worst non-empty kind rate < N")
    args = ap.parse_args(argv)

    rows = load_rows(Path(args.jsonl))
    if rows is None:
        return 3
    if args.gate is not None and args.gate < 0:
        print("rc3: --fail-on-min-recovery-rate must be >= 0", file=sys.stderr)
        return 3

    a = analyse(rows)
    src = Path(args.jsonl)
    try:
        src_disp = src.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        src_disp = src.resolve()
    md = render_md(args.title, src_disp, a)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")

    env = {
        "schema": SCHEMA,
        "trace_ids": a["trace_ids"],
        "sessions": a["sessions"],
        "events": a["events"],
        "kind_census": a["kinds"],
        "sequences": a["sequences"],
        "worst_rate": a["worst_rate"],
        "worst_kind": a["worst_kind"],
        "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        "generator": GENERATOR,
    }
    if args.json is not None:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(
            json.dumps(env, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if args.gate is not None and a["worst_rate"] < args.gate:
        if not args.quiet:
            print(f"rc4: worst kind rate {pct(a['worst_rate'])} ({a['worst_kind']})"
                  f" < {args.gate:.1f}", file=sys.stderr)
        return 4
    if not args.quiet:
        print(f"wrote {out} (sessions={a['sessions']} events={a['events']} "
              f"worst={a['worst_kind']} {pct(a['worst_rate'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
