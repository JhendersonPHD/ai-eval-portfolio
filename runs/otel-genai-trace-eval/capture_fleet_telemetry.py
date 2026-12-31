#!/usr/bin/env python3
"""Capture real Work2027 fleet telemetry into a hermetic JSON snapshot.

CS 32 (OpenTelemetry GenAI Trace, Span-Correlation & Silent-Zombie Stall
Detector) is grounded in REAL fleet telemetry, not synthetic numbers. This
capture is the reproducibility anchor: it snapshots the five read-only state
sources that the profiler replays, so the committed ``results.json`` can be
regenerated from the repo alone (no live host, no network, no Archive-corpus writes).

Sources (all read-only, all under the Work2027 root):
  1. ``state/continuous-24x7/consumed_ids.jsonl``
     Every dispatch-item consumption, one JSON object per line, with the
     correlation key ``consumed_wave`` + ``recorded_at`` timestamp. This is
     the real span-child corpus.
  2. ``state/continuous-24x7/queues/<slot>.json``
     The live dispatch queue for this lane: head item, depth, dispatched
     count. The real "pending head" / loop-retry signal source.
  3. ``state/continuous-24x7/waves/wt4_cua_grounding_v2.json`` (REG)
     The wave registry: wave number, started/finished stamps, completed
     history. The real root-span windows.
  4. ``state/overnight-20261210/waves/wt4_cua_browser_control.json`` (DISP)
     The dispatch record: mirrors REG plus artifacts + metrics.
  5. ``git log -n <depth>`` over the Work2027 repo
     Commit hash + committer timestamp + subject: the real wave-root span
     evidence (``waveNNN:`` pins, ``wave-NNN records roll``, ``feat(csNN)``
     portfolio commits, sibling lane commits).

Determinism contract
--------------------
The snapshot is canonically serialized (sorted keys, ``ensure_ascii=False``,
one space of indent) and every entry is sorted by a stable key, so two runs
against the same repo state produce byte-identical files. The per-source
sha256 is recorded so the profiler can prove WHICH bytes it replayed.

Usage
-----
    python3 capture_fleet_telemetry.py [--root /path/to/Work2027]
        [--depth 400] [--out telemetry/fleet-capture-YYYY-MM-DD.json]

Default ``--root`` is resolved from this script's location (parents[4]);
default ``--out`` is ``telemetry/fleet-capture-<capture-date>.json`` next to
this script. Exit 0 on success, 2 on usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve()
DEFAULT_ROOT = SCRIPT.parents[4]  # runs/otel-genai-trace-eval -> Work2027
SLOT = "wt4_cua_grounding_v2"

CONSUMED_REL = "state/continuous-24x7/consumed_ids.jsonl"
QUEUE_REL = f"state/continuous-24x7/queues/{SLOT}.json"
REG_REL = f"state/continuous-24x7/waves/{SLOT}.json"
DISP_REL = "state/overnight-20261210/waves/wt4_cua_browser_control.json"
PORTFOLIO_REL = "l3-portfolio/ai-eval-portfolio"
REPO_OUTER = "work2027"

# Canonical serialization knobs (shared with the profiler's RFC 8785-ish
# canonical encoder; kept explicit here so the capture is self-describing).
CANON_KW = dict(sort_keys=True, ensure_ascii=False, indent=1)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical(obj) -> str:
    return json.dumps(obj, **CANON_KW)


def capture_consumed(root: Path) -> list[dict]:
    """Parse consumed_ids.jsonl; keep only well-formed objects, stable order.

    Order is (consumed_wave, recorded_at, id) so the snapshot is deterministic
    even if the live append-only file grows between captures.
    """
    path = root / CONSUMED_REL
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue  # malformed lines are excluded, not fatal
        if not isinstance(obj, dict):
            continue
        rows.append(obj)
    rows.sort(key=lambda r: (
        str(r.get("queue", "")),
        int(r.get("consumed_wave", 0)) if isinstance(r.get("consumed_wave"), int) else 0,
        str(r.get("recorded_at", "")),
        str(r.get("id", "")),
    ))
    return rows


def capture_json(root: Path, rel: str) -> dict:
    """Read a JSON state file and re-serialize canonically."""
    path = root / rel
    return json.loads(path.read_text(encoding="utf-8"))


def capture_git_log(root: Path, depth: int, cwd_rel: str = "",
                    repo: str = "") -> list[dict]:
    """Real commit telemetry: hash, committer timestamp, subject, repo.

    repo defaults to REPO_OUTER; pass cwd_rel=PORTFOLIO_REL with
    repo=PORTFOLIO_REL to capture the nested portfolio repo, where the
    feat(csNN) portfolio-build spans live.
    """
    proc = subprocess.run(
        ["git", "log", f"-n{depth}", "--format=%H|%cI|%s"],
        cwd=(root / cwd_rel) if cwd_rel else root,
        capture_output=True, text=True, check=True,
    )
    entries: list[dict] = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("|", 2)
        if len(parts) != 3:
            continue
        h, ts, subj = parts
        entries.append({"hash": h, "ts": ts, "subject": subj,
                        "repo": repo or REPO_OUTER})
    # Stable order: newest committer timestamp first, repo+hash tiebreak.
    entries.sort(key=lambda e: (e["ts"], e["repo"], e["hash"]), reverse=True)
    return entries


def build_capture(root: Path, depth: int, captured_at: str) -> dict:
    consumed = capture_consumed(root)
    queue = capture_json(root, QUEUE_REL)
    reg = capture_json(root, REG_REL)
    disp = capture_json(root, DISP_REL)
    git_log = sorted(
        capture_git_log(root, depth)
        + capture_git_log(root, depth, cwd_rel=PORTFOLIO_REL,
                          repo=PORTFOLIO_REL),
        key=lambda e: (e["ts"], e["repo"], e["hash"]), reverse=True)
    sources = {
        "consumed_ids": {"rel": CONSUMED_REL, "sha256": _sha256_file(root / CONSUMED_REL),
                         "rows": len(consumed)},
        "queue": {"rel": QUEUE_REL, "sha256": _sha256_file(root / QUEUE_REL)},
        "registry": {"rel": REG_REL, "sha256": _sha256_file(root / REG_REL)},
        "dispatch": {"rel": DISP_REL, "sha256": _sha256_file(root / DISP_REL)},
        "git_log": {"depth": depth, "commits": len(git_log),
                    "repos": [REPO_OUTER, PORTFOLIO_REL]},
    }
    return {
        "schema_version": 1,
        "study": "otel-genai-trace-silent-zombie",
        "captured_at": captured_at,
        "root": str(root),
        "slot": SLOT,
        "sources": sources,
        "consumed_ids": consumed,
        "queue": queue,
        "registry": reg,
        "dispatch": disp,
        "git_log": git_log,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(DEFAULT_ROOT),
                    help="Work2027 root (default: resolved from script location)")
    ap.add_argument("--depth", type=int, default=400,
                    help="git log depth (default 400)")
    ap.add_argument("--out", default="",
                    help="output path (default: telemetry/fleet-capture-<date>.json next to script)")
    ap.add_argument("--captured-at", default="",
                    help="override captured_at stamp (ISO-8601 UTC; default now)")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not (root / CONSUMED_REL).is_file():
        print(f"SETUP_FAILURE: missing {root / CONSUMED_REL}", file=sys.stderr)
        return 2
    if args.depth < 1:
        print("SETUP_FAILURE: depth must be >= 1", file=sys.stderr)
        return 2

    captured_at = args.captured_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    capture = build_capture(root, args.depth, captured_at)

    out = Path(args.out) if args.out else SCRIPT.parent / "telemetry" / (
        f"fleet-capture-{captured_at[:10]}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_canonical(capture) + "\n", encoding="utf-8")

    print(json.dumps({
        "wrote": str(out),
        "bytes": out.stat().st_size,
        "sha256": _sha256_file(out),
        "consumed_rows": len(capture["consumed_ids"]),
        "git_commits": len(capture["git_log"]),
        "queue_head": (capture["queue"].get("items") or [{}])[0].get("id"),
        "queue_depth": capture["queue"].get("queue_depth"),
    }, **CANON_KW))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
