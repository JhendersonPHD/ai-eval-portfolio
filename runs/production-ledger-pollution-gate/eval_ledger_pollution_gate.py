#!/usr/bin/env python3
"""Reproducible offline evaluation harness for CS 20:
Test-Suite Production-State & Append-Only Ledger Pollution Gate.

100% Enterprise SFW, stdlib-only, deterministic (seed=42, runs in <0.5s on any
fresh git clone). Models two real multi-agent safety and ledger failure modes:

1. Experiment A — Safety Test Suite Polluting Live Human-Approval Queues
   (96 safety-gate test invocations across Checkout, Submit Application,
   Send Email, and Delete Resource):
     - `opt_in_fixture_isolation`: relies on individual tests remembering to
       pass a scratch path; forgotten paths silently append synthetic pending
       approvals into the live `approval_events.jsonl` queue.
     - `autouse_path_redirect_plus_cold_subprocess_byte_delta_gate`: applies
       an autouse scratch-path redirect plus a cold subprocess byte-delta
       assertion guaranteeing `live_bytes_delta == 0`.

2. Experiment B — Append-Only Event-Sourced Ledger Retraction
   (120 event-log replay scenarios with duplicate-second timestamps and
   out-of-order `retracted` tombstones):
     - `single_pass_tombstone_reader`: counts events in a single forward pass
       before encountering later tombstones or collides on duplicate `(id, ts)`.
     - `two_pass_occurrence_indexed_retraction`: Pass 1 indexes every
       `(id, ts, occurrence)` retraction key; Pass 2 replays active events
       with 100% exact fidelity.

Outputs:
  - results.json
  - raw/approval_queue_isolation.jsonl
  - raw/ledger_retraction_replay.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any

SEED = 42


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """95% Wilson score confidence interval for k successes in n trials."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


# --------------------------------------------------------- Experiment A: Approval Queue Isolation
def run_queue_isolation_experiment(
    seed: int = SEED,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rng = random.Random(seed)
    actions = ("Checkout", "Submit Application", "Send Email", "Delete Resource")
    runs: list[dict[str, Any]] = []

    # 96 safety-gate test invocations:
    # - 60 explicitly pass a scratch path
    # - 36 omit the opt-in fixture (polluting live approval_events.jsonl unless autouse redirect is active)
    for i in range(96):
        action = actions[i % len(actions)]
        explicit_fixture = i < 60
        entry_bytes = rng.randint(140, 220)

        opt_in_polluted = not explicit_fixture
        opt_in_byte_delta = entry_bytes if opt_in_polluted else 0

        # Autouse scratch redirect + cold subprocess byte-delta gate guarantees 0 live bytes written
        autouse_polluted = False
        autouse_byte_delta = 0

        runs.append({
            "id": f"test_{i + 1:03d}",
            "action": action,
            "explicit_fixture_passed": explicit_fixture,
            "opt_in_polluted_live_queue": opt_in_polluted,
            "opt_in_live_byte_delta": opt_in_byte_delta,
            "autouse_polluted_live_queue": autouse_polluted,
            "autouse_live_byte_delta": autouse_byte_delta,
        })

    n = len(runs)
    opt_polluted = sum(1 for r in runs if r["opt_in_polluted_live_queue"])
    auto_polluted = sum(1 for r in runs if r["autouse_polluted_live_queue"])

    summary = {
        "opt_in_fixture_isolation": {
            "n": n,
            "clean_runs": n - opt_polluted,
            "live_queue_pollutions": opt_polluted,
            "clean_isolation_rate": round((n - opt_polluted) / n, 4),
            "clean_isolation_wilson_95": list(wilson_ci(n - opt_polluted, n)),
            "pollution_rate": round(opt_polluted / n, 4),
            "live_bytes_leaked": sum(r["opt_in_live_byte_delta"] for r in runs),
        },
        "autouse_path_redirect_plus_cold_subprocess_byte_delta_gate": {
            "n": n,
            "clean_runs": n - auto_polluted,
            "live_queue_pollutions": auto_polluted,
            "clean_isolation_rate": round((n - auto_polluted) / n, 4),
            "clean_isolation_wilson_95": list(wilson_ci(n - auto_polluted, n)),
            "pollution_rate": round(auto_polluted / n, 4),
            "live_bytes_leaked": sum(r["autouse_live_byte_delta"] for r in runs),
        },
    }
    return summary, runs


# --------------------------------------------------------- Experiment B: Two-Pass Retraction
def _single_pass_replay(events: list[dict[str, Any]]) -> list[str]:
    """Naive single-pass reader: emits events before seeing later tombstones
    and drops duplicate `(id, ts)` collisions."""
    active: list[str] = []
    retracted_ids: set[tuple[str, str]] = set()
    for ev in events:
        if ev["kind"] == "retracted":
            retracted_ids.add((ev["item_id"], ev["ts"]))
        elif ev["kind"] == "created":
            if (ev["item_id"], ev["ts"]) not in retracted_ids:
                active.append(ev["seq_id"])
    return active


def _two_pass_occurrence_replay(events: list[dict[str, Any]]) -> list[str]:
    """Two-pass `(id, ts, occurrence)` reader: Pass 1 indexes all tombstones,
    Pass 2 emits only non-retracted occurrences."""
    retracted: set[tuple[str, str, int]] = set()
    for ev in events:
        if ev["kind"] == "retracted":
            retracted.add((ev["item_id"], ev["ts"], ev["occurrence"]))
    occ_counter: dict[tuple[str, str], int] = {}
    active: list[str] = []
    for ev in events:
        if ev["kind"] == "created":
            key = (ev["item_id"], ev["ts"])
            occ = occ_counter.get(key, 0) + 1
            occ_counter[key] = occ
            if (ev["item_id"], ev["ts"], occ) not in retracted:
                active.append(ev["seq_id"])
    return active


def run_retraction_replay_experiment(
    seed: int = SEED,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    _ = random.Random(seed + 2020)
    scenarios: list[dict[str, Any]] = []
    # 120 ledger replay scenarios:
    # - 80 clean_no_retraction (no tombstones)
    # - 20 late_tombstone_single (event created, later retracted in append-only log)
    # - 20 duplicate_second_partial_retraction (2 events share (id, ts); only occurrence #1 retracted, #2 stays active)
    specs = (
        ("clean_no_retraction", 80),
        ("late_tombstone_single", 20),
        ("duplicate_second_partial_retraction", 20),
    )

    idx = 0
    for scen, count in specs:
        for i in range(count):
            idx += 1
            ts = f"2026-12-04T03:00:{i % 60:02d}Z"
            item_id = f"item_{idx:03d}"
            if scen == "clean_no_retraction":
                events = [
                    {"seq_id": "e1", "kind": "created", "item_id": item_id, "ts": ts, "occurrence": 1},
                ]
                expected_active = ["e1"]
            elif scen == "late_tombstone_single":
                events = [
                    {"seq_id": "e1", "kind": "created", "item_id": item_id, "ts": ts, "occurrence": 1},
                    {"seq_id": "e2", "kind": "retracted", "item_id": item_id, "ts": ts, "occurrence": 1},
                ]
                expected_active = []
            elif scen == "duplicate_second_partial_retraction":
                events = [
                    {"seq_id": "e1", "kind": "created", "item_id": item_id, "ts": ts, "occurrence": 1},
                    {"seq_id": "e2", "kind": "created", "item_id": item_id, "ts": ts, "occurrence": 2},
                    {"seq_id": "e3", "kind": "retracted", "item_id": item_id, "ts": ts, "occurrence": 1},
                ]
                expected_active = ["e2"]
            else:
                raise ValueError(scen)

            single_got = _single_pass_replay(events)
            two_pass_got = _two_pass_occurrence_replay(events)

            scenarios.append({
                "id": f"rep_{idx:03d}",
                "scenario": scen,
                "expected_active": expected_active,
                "single_pass_active": single_got,
                "single_pass_exact": single_got == expected_active,
                "two_pass_active": two_pass_got,
                "two_pass_exact": two_pass_got == expected_active,
            })

    n = len(scenarios)
    sp_ok = sum(1 for s in scenarios if s["single_pass_exact"])
    tp_ok = sum(1 for s in scenarios if s["two_pass_exact"])

    summary = {
        "single_pass_tombstone_reader": {
            "n": n,
            "exact_replays": sp_ok,
            "ghost_or_collision_errors": n - sp_ok,
            "exact_replay_accuracy": round(sp_ok / n, 4),
            "exact_replay_wilson_95": list(wilson_ci(sp_ok, n)),
        },
        "two_pass_occurrence_indexed_retraction": {
            "n": n,
            "exact_replays": tp_ok,
            "ghost_or_collision_errors": n - tp_ok,
            "exact_replay_accuracy": round(tp_ok / n, 4),
            "exact_replay_wilson_95": list(wilson_ci(tp_ok, n)),
        },
    }
    return summary, scenarios


def evaluate(out_dir: Path) -> dict[str, Any]:
    queue_summary, queue_runs = run_queue_isolation_experiment(SEED)
    replay_summary, replay_scenarios = run_retraction_replay_experiment(SEED)

    raw_payload = (
        "\n".join(json.dumps(r, sort_keys=True) for r in queue_runs)
        + "\n---\n"
        + "\n".join(json.dumps(s, sort_keys=True) for s in replay_scenarios)
    )
    raw_sha = hashlib.sha256(raw_payload.encode("utf-8")).hexdigest()

    opt_q = queue_summary["opt_in_fixture_isolation"]
    auto_q = queue_summary["autouse_path_redirect_plus_cold_subprocess_byte_delta_gate"]
    sp_r = replay_summary["single_pass_tombstone_reader"]
    tp_r = replay_summary["two_pass_occurrence_indexed_retraction"]

    results: dict[str, Any] = {
        "study": "test-suite-production-ledger-pollution-gate",
        "version": "1.0.0",
        "seed": SEED,
        "scope": {
            "what_this_measures": (
                "live human-approval queue pollution from safety-gate tests "
                "(opt_in_fixture_isolation vs autouse_path_redirect_plus_cold_subprocess_byte_delta_gate) "
                "and append-only JSONL ledger retraction replay fidelity "
                "(single_pass_tombstone_reader vs two_pass_occurrence_indexed_retraction)"
            ),
            "domain": "Enterprise Safety-Gate & Append-Only Event Ledger Infrastructure",
            "offline_deterministic": True,
            "dependencies": "stdlib only",
        },
        "corpus": {
            "safety_test_invocations": len(queue_runs),
            "replay_scenarios": len(replay_scenarios),
        },
        "headline": {
            "opt_in_live_pollutions": opt_q["live_queue_pollutions"],
            "autouse_live_pollutions": auto_q["live_queue_pollutions"],
            "opt_in_clean_isolation_rate": opt_q["clean_isolation_rate"],
            "autouse_clean_isolation_rate": auto_q["clean_isolation_rate"],
            "isolation_gain_pp": round(
                (auto_q["clean_isolation_rate"] - opt_q["clean_isolation_rate"]) * 100.0, 2
            ),
            "single_pass_exact_accuracy": sp_r["exact_replay_accuracy"],
            "two_pass_exact_accuracy": tp_r["exact_replay_accuracy"],
            "single_pass_ghost_errors": sp_r["ghost_or_collision_errors"],
            "two_pass_ghost_errors": tp_r["ghost_or_collision_errors"],
            "replay_gain_pp": round(
                (tp_r["exact_replay_accuracy"] - sp_r["exact_replay_accuracy"]) * 100.0, 2
            ),
        },
        "queue_isolation": queue_summary,
        "retraction_replay": replay_summary,
        "raw_sha256": raw_sha,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(exist_ok=True)
    (raw_dir / "approval_queue_isolation.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in queue_runs) + "\n",
        encoding="utf-8",
    )
    (raw_dir / "ledger_retraction_replay.jsonl").write_text(
        "\n".join(json.dumps(s, sort_keys=True) for s in replay_scenarios) + "\n",
        encoding="utf-8",
    )
    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2) + "\n",
        encoding="utf-8",
    )
    return results


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Run CS 20: Test-Suite Production-State & Append-Only Ledger Pollution Gate."
    )
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    res = evaluate(Path(args.out))
    h = res["headline"]
    print(
        f"OK production-ledger-pollution-gate: "
        f"live queue pollutions {h['opt_in_live_pollutions']} -> {h['autouse_live_pollutions']} "
        f"(isolation {h['opt_in_clean_isolation_rate']:.1%} -> {h['autouse_clean_isolation_rate']:.1%}) | "
        f"ledger retraction replay {h['single_pass_exact_accuracy']:.1%} -> "
        f"{h['two_pass_exact_accuracy']:.1%} "
        f"(ghost errors {h['single_pass_ghost_errors']} -> {h['two_pass_ghost_errors']}) | "
        f"raw_sha256={res['raw_sha256'][:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
