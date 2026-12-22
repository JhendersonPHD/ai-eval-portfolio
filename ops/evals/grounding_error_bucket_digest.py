#!/usr/bin/env python3
"""grounding_error_bucket_digest.py — CUA grounding error-bucket fix digest CLI (CSV -> MD).

Pure stdlib. Reads synthetic per-task grounding failure rows

    task_id,error_kind,viewport,retry_count

buckets them by ``(error_kind, viewport)`` and renders a PRIORITIZED
Markdown fix table: the buckets whose failures cost the most (task count +
retry burden) first, each carrying a deterministic fix hint drawn from the
fleet CUA grounding taxonomy (the same failure vocabulary the
``ops.computer_use`` regression runner uses).

LAWS:
- BUCKET LAW: a bucket is the ``(error_kind, viewport)`` pair; every CSV row
  contributes its task_id to exactly one bucket. Envelope ``task_ids`` are
  the bucket's task ids sorted lexicographically.
- FIX-PRIORITY LAW: ``priority = tasks + retries`` where tasks is the
  bucket row count and retries the SUM of retry_count over its rows (exact
  integer arithmetic; equivalently ``tasks x (1 + mean_retry)`` before
  rounding). Fix-table rows sort by priority DESC; ties keep bucket
  first-appearance (document) order via a stable sort.
- MEAN LAW: ``mean_retry = round(retries / tasks, 1)`` (tasks >= 1 always).
- HINT LAW: ``fix_hint`` is a deterministic error_kind -> hint map covering
  off_target / guessed_vlm / timeout / miss / ambiguous / stale; an unknown
  kind falls back to the generic hint. The map never depends on input rows.
- CENSUS LAW: census = {buckets, tasks, total_retries, error_kinds,
  viewports}; the last three are distinct counts over all rows. With
  ``--top-n`` the census additionally carries kept/dropped (kept +
  dropped == buckets).
- TRUNCATION LAW (``--top-n N``): N >= 1 (enforced in ``build``, so every
  entry point rejects ``N < 1`` with rc 3 ``gbd: bad_top_n``); the fix
  table keeps the HEAD N buckets of the priority order and drops the tail.
  The ``- truncation:`` banner renders ONLY when ``dropped >= 1``, and its
  numbers come from the same census (antigravity-cli #1212: a truncation
  banner must report what was ACTUALLY discarded, not the raw cut).
- GATE LAW (``--fail-on-priority N``): N >= 0; rc 4 when the TOP bucket's
  priority >= N (inclusive; the gate reads rank 1, which ``--top-n`` never
  cuts), else rc 0. Validation (rc 3) always precedes the gate (rc 4);
  the envelope still prints under ``--json`` and discloses the knob.
- CSV LAW: exact header, 4 fields, retry_count a non-negative int, task_id /
  error_kind / viewport non-empty, task_id unique (codes ``bad_header`` /
  ``empty`` / ``bad_field_count_line_N`` / ``bad_row_line_N`` /
  ``dup_task_line_N`` / ``bad_number_line_N``, line numbers 1-based with the
  header as line 1 -> rc 3 ``gbd:`` prefix).
- MIRROR LAW: every number in the MD fix table comes from the same envelope
  row (rank, tasks, retries, mean_retry, priority, fix_hint) -- the MD row
  is rendered verbatim from the envelope record.
- DETERMINISM LAW: byte-identical Markdown; ``markdown_sha256`` in envelope.

CLI:

    python3 grounding_error_bucket_digest.py failures.csv \
        [--title TITLE] [--out FILE] [--json] [--quiet] \
        [--top-n N] [--fail-on-priority N]

Exit codes: 0 success, 3 validation failure (messages prefixed ``gbd:``),
4 --fail-on-priority gate fired.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/grounding-error-bucket-digest/v1"
HEADER = "task_id,error_kind,viewport,retry_count"
DEFAULT_TITLE = "Synthetic CUA grounding failures"

GENERIC_HINT = "inspect the bucket rows in the eval trace"
# Fleet CUA grounding taxonomy (ops.computer_use failure vocabulary).
FIX_HINTS = {
    "off_target": "snap clicks to the element box center; check the strip-height floor",
    "guessed_vlm": "merge label+placeholder names before falling back to the VLM",
    "timeout": "raise the settle cap; retry after scroll-into-view",
    "miss": "extend corpus targets; merge label+placeholder names",
    "ambiguous": "disambiguate by role and ancestor scope before matching",
    "stale": "re-inspect after the hydration settle poll",
}


def _fail(code: str) -> None:
    print(f"gbd: {code}", file=sys.stderr)
    raise SystemExit(3)


def parse(text: str) -> list[dict]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != HEADER:
        _fail("bad_header")
    rows: list[dict] = []
    seen: set[str] = set()
    for i, raw in enumerate(lines[1:], start=2):
        if not raw.strip():
            _fail("empty")
        fields = [f.strip() for f in raw.split(",")]
        if len(fields) != 4:
            _fail(f"bad_field_count_line_{i}")
        task_id, error_kind, viewport, rc_s = fields
        if not task_id or not error_kind or not viewport:
            _fail(f"bad_row_line_{i}")
        if task_id in seen:
            _fail(f"dup_task_line_{i}")
        seen.add(task_id)
        if not rc_s.isdigit():
            _fail(f"bad_number_line_{i}")
        rows.append({
            "task_id": task_id,
            "error_kind": error_kind,
            "viewport": viewport,
            "retry_count": int(rc_s),
        })
    if not rows:
        _fail("empty")
    return rows


def build(rows: list[dict], title: str, top_n: int | None = None) -> tuple[dict, str]:
    # TRUNCATION LAW: N >= 1, single enforcement point for run/build/CLI.
    if top_n is not None and top_n < 1:
        _fail("bad_top_n")
    # BUCKET LAW: first-appearance insertion order over (error_kind, viewport).
    buckets: dict[tuple[str, str], dict] = {}
    order: list[tuple[str, str]] = []
    for row in rows:
        key = (row["error_kind"], row["viewport"])
        if key not in buckets:
            buckets[key] = {"error_kind": key[0], "viewport": key[1],
                            "tasks": 0, "retries": 0, "task_ids": []}
            order.append(key)
        b = buckets[key]
        b["tasks"] += 1
        b["retries"] += row["retry_count"]
        b["task_ids"].append(row["task_id"])

    records = []
    for key in order:
        b = buckets[key]
        records.append({
            "error_kind": b["error_kind"],
            "viewport": b["viewport"],
            "tasks": b["tasks"],
            "retries": b["retries"],
            "mean_retry": round(b["retries"] / b["tasks"], 1),
            "priority": b["tasks"] + b["retries"],
            "fix_hint": FIX_HINTS.get(b["error_kind"], GENERIC_HINT),
            "task_ids": sorted(b["task_ids"]),
        })
    # FIX-PRIORITY LAW: priority DESC; stable sort keeps first-appearance
    # order among ties.
    records.sort(key=lambda r: -r["priority"])
    ranked = []
    for rank, r in enumerate(records, start=1):
        ranked.append({"rank": rank, **r})

    census = {
        "buckets": len(order),
        "tasks": len(rows),
        "total_retries": sum(r["retry_count"] for r in rows),
        "error_kinds": len({r["error_kind"] for r in rows}),
        "viewports": len({r["viewport"] for r in rows}),
    }
    # TRUNCATION LAW: keep the head N buckets; census discloses kept/dropped.
    kept = ranked
    if top_n is not None:
        kept = ranked[:top_n]
        census["kept"] = len(kept)
        census["dropped"] = len(ranked) - len(kept)
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": census,
        "rows": kept,
    }
    if top_n is not None:
        env["top_n"] = top_n
    md = _render(title, env)
    env["markdown_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return env, md


def _render(title: str, env: dict) -> str:
    c = env["census"]
    lines = [
        f"# Grounding error-bucket fix digest — {title}",
        "",
        f"- buckets: {c['buckets']} · tasks: {c['tasks']} · "
        f"total retries: {c['total_retries']} · "
        f"error kinds: {c['error_kinds']} · viewports: {c['viewports']}",
    ]
    # TRUNCATION BANNER: rendered only when buckets were actually dropped.
    if c.get("dropped", 0) >= 1:
        lines.append(
            f"- truncation: kept {c['kept']} of {c['buckets']} buckets · "
            f"dropped {c['dropped']} (ranks {c['kept'] + 1}-{c['buckets']} "
            f"fall below the cut)"
        )
    lines += [
        "",
        "## Prioritized fix table",
        "",
        "| rank | error_kind | viewport | tasks | retries | mean retry | priority | fix hint |",
        "|---|---|---|---|---|---|---|---|",
    ]
    # MIRROR LAW: rows rendered verbatim from the envelope records.
    for r in env["rows"]:
        lines.append(
            f"| {r['rank']} | {r['error_kind']} | {r['viewport']} | "
            f"{r['tasks']} | {r['retries']} | {r['mean_retry']} | "
            f"{r['priority']} | {r['fix_hint']} |"
        )
    lines.append("")
    return "\n".join(lines)


def run(text: str, title: str = DEFAULT_TITLE, top_n: int | None = None):
    rows = parse(text)
    return build(rows, title, top_n)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV input (task_id,error_kind,viewport,retry_count)")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", help="write the Markdown fix table to this path")
    ap.add_argument("--json", action="store_true", help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout report")
    ap.add_argument("--top-n", type=int, default=None,
                    help="keep only the top N buckets in the fix table")
    ap.add_argument("--fail-on-priority", type=int, default=None,
                    help="exit 4 when the top bucket priority >= N")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"gbd: bad_input ({exc})", file=sys.stderr)
        return 3
    if args.fail_on_priority is not None and args.fail_on_priority < 0:
        print("gbd: bad_fail_on_priority", file=sys.stderr)
        return 3
    try:
        env, md = run(text, args.title, args.top_n)
    except SystemExit as exc:  # _fail already printed the code
        return int(exc.code)
    if args.fail_on_priority is not None:
        env["fail_on_priority"] = args.fail_on_priority
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(md, end="")
    if args.out and not args.quiet:
        print(
            f"gbd: wrote {args.out} (sha256 {env['markdown_sha256'][:12]})",
            file=sys.stderr,
        )
    # GATE LAW: rc 4 when the top bucket priority >= N. Rank 1 survives
    # truncation by construction, so the gate always reads the true top.
    if (args.fail_on_priority is not None and env["rows"]
            and env["rows"][0]["priority"] >= args.fail_on_priority):
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
