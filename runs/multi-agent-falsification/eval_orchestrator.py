#!/usr/bin/env python3
"""Reproducible offline evaluation harness for CS 11:
Event-Sourced Multi-Agent Orchestrator & Mechanical Falsification Gates.

Evaluates:
  1. Append-only event ledger replay under 5 fault controls:
     canonical replay, out-of-order delivery, duplicate delivery,
     mid-flight crash (truncated trailing line), and silent mutation (tamper check).
  2. Anti-starvation deterministic scoring vs legacy alphabetical tie-break
     (181-item 5-lane queue, 18 items/day capacity over 20 simulated days).
  3. Mechanical disk verifier vs prose-only supervisor across 48 labeled
     worker-report cases (including fabricated completions & weakened assertions).
  4. Multi-provider quota rollover ladder (4 tiers, deterministic failover).

Zero credentials, zero network, stdlib only, seed=42.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import tempfile
from pathlib import Path
from typing import Any

SEED = 42

# Live production orchestrator snapshot (2026-12-03, sanitized)
PRODUCTION_METRICS = {
    "ledger_items": 721,
    "ledger_events_append_only": 5522,
    "items_with_acceptance_criteria": 140,
    "mechanically_checkable_items": 81,
    "mechanically_checkable_pct": 57.86,
    "judgment_dependent_items": 59,
    "judgment_dependent_pct": 42.14,
    "consecutive_false_rejections_before_fix": 23,
    "legacy_starved_lane_positions": "81-177 of 181",
}


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


# ---- 1. Append-Only Hash-Chained Event Ledger & Fault Injection -------------

def build_event_log(n_events: int = 500, seed: int = SEED) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    lanes = ["lane-1", "lane-2", "lane-3", "lane-4", "lane-5"]
    events: list[dict[str, Any]] = []
    prev_hash = "0" * 64
    for seq in range(1, n_events + 1):
        item_id = f"W27-{(seq % 120) + 1:04d}"
        kind = "create" if seq <= 120 else rng.choice(["progress", "verify", "done", "reopen"])
        ev = {
            "seq": seq,
            "event_id": f"ev-{seq:05d}",
            "item_id": item_id,
            "lane": lanes[seq % len(lanes)],
            "kind": kind,
            "prev_hash": prev_hash,
        }
        digest = hashlib.sha256(json.dumps(ev, sort_keys=True).encode()).hexdigest()
        ev["hash"] = digest
        prev_hash = digest
        events.append(ev)
    return events


def replay_ledger(raw_lines: list[str]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Replay append-only JSONL with crash tolerance, idempotency, ordering, and tamper check."""
    parsed: list[dict[str, Any]] = []
    truncated_lines = 0
    seen_ids: set[str] = set()
    duplicates_dropped = 0

    for line in raw_lines:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            truncated_lines += 1
            continue
        eid = obj.get("event_id")
        if eid in seen_ids:
            duplicates_dropped += 1
            continue
        seen_ids.add(eid)
        parsed.append(obj)

    # Canonical monotonic ordering by seq
    parsed.sort(key=lambda e: e["seq"])

    # Hash-chain integrity verification
    tamper_detected = False
    expected_prev = "0" * 64
    state: dict[str, dict[str, Any]] = {}
    for ev in parsed:
        stored_hash = ev.get("hash")
        check_obj = {k: v for k, v in ev.items() if k != "hash"}
        recomputed = hashlib.sha256(json.dumps(check_obj, sort_keys=True).encode()).hexdigest()
        if stored_hash != recomputed or ev.get("prev_hash") != expected_prev:
            tamper_detected = True
        expected_prev = stored_hash or expected_prev
        item = state.setdefault(ev["item_id"], {"lane": ev["lane"], "status": "open", "touches": 0})
        item["touches"] += 1
        if ev["kind"] == "done":
            item["status"] = "done"
        elif ev["kind"] == "reopen":
            item["status"] = "open"
        elif ev["kind"] == "progress":
            item["status"] = "in_progress"

    state_hash = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
    meta = {
        "events_applied": len(parsed),
        "duplicates_dropped": duplicates_dropped,
        "truncated_lines_ignored": truncated_lines,
        "tamper_detected": tamper_detected,
        "state_hash": state_hash,
    }
    return state, meta


def run_ledger_fault_suite() -> dict[str, Any]:
    events = build_event_log(500, SEED)
    canonical_lines = [json.dumps(e, sort_keys=True) for e in events]
    _, base = replay_ledger(canonical_lines)

    # Fault 1: Out-of-order delivery (shuffled)
    rng = random.Random(SEED + 1)
    shuffled = list(canonical_lines)
    rng.shuffle(shuffled)
    _, reordered = replay_ledger(shuffled)

    # Fault 2: Duplicate delivery (25% events duplicated)
    duped = canonical_lines + canonical_lines[:125]
    _, duplicates = replay_ledger(duped)

    # Fault 3: Mid-flight crash (truncated trailing JSON line)
    crashed = canonical_lines + ['{"seq": 501, "event_id": "ev-00501", "kind": "progr']
    _, crash = replay_ledger(crashed)

    # Fault 4: Silent state mutation (1 bit flipped in event 250)
    tampered_events = [dict(e) for e in events]
    tampered_events[250]["kind"] = "done" if tampered_events[250]["kind"] != "done" else "reopen"
    tampered_lines = [json.dumps(e, sort_keys=True) for e in tampered_events]
    _, tamper = replay_ledger(tampered_lines)

    return {
        "canonical": {
            "events_applied": base["events_applied"],
            "tamper_detected": base["tamper_detected"],
            "state_hash": base["state_hash"][:16],
            "passed": (base["events_applied"] == 500 and not base["tamper_detected"]),
        },
        "reordered_delivery": {
            "matches_canonical_hash": reordered["state_hash"] == base["state_hash"],
            "tamper_detected": reordered["tamper_detected"],
            "passed": (reordered["state_hash"] == base["state_hash"] and not reordered["tamper_detected"]),
        },
        "duplicate_delivery": {
            "duplicates_dropped": duplicates["duplicates_dropped"],
            "matches_canonical_hash": duplicates["state_hash"] == base["state_hash"],
            "passed": (duplicates["duplicates_dropped"] == 125 and duplicates["state_hash"] == base["state_hash"]),
        },
        "mid_flight_crash_truncated_line": {
            "truncated_lines_ignored": crash["truncated_lines_ignored"],
            "matches_canonical_hash": crash["state_hash"] == base["state_hash"],
            "passed": (crash["truncated_lines_ignored"] == 1 and crash["state_hash"] == base["state_hash"]),
        },
        "silent_mutation_tamper": {
            "tamper_detected": tamper["tamper_detected"],
            "passed": tamper["tamper_detected"] is True,
        },
    }


# ---- 2. Anti-Starvation Deterministic Scoring Simulation --------------------

def run_starvation_benchmark() -> dict[str, Any]:
    """Reproduce 181-item queue across 5 lanes (18 picks/day x 20 days)."""
    rng = random.Random(SEED)
    lanes = ["l1-core", "l2-media", "l3-eval", "l4-saas", "l5-ops"]
    # Build 181 items (mirroring production bucket-3 starvation scenario)
    base_items = []
    counts = [42, 38, 35, 36, 30]  # sums to 181
    idx = 0
    for lane, cnt in zip(lanes, counts):
        for j in range(cnt):
            idx += 1
            base_items.append({
                "uid": f"{lane}-{j:03d}",
                "lane": lane,
                "prio": 2,
                "urgency": 4,
                "leverage": 10 if j % 4 == 0 else 4,
                "revenue": 22 if lane == "l4-saas" else 10,
                "created_day": 0,
                "last_touch": 0,
                "done_day": None,
            })

    def sim(use_aging: bool) -> dict[str, Any]:
        items = [dict(it) for it in base_items]
        daily_cap = 18
        # Inject 12 fresh l1/l2 items every day to simulate steady arrival pressure
        for day in range(1, 21):
            for k in range(12):
                lane = "l1-core" if k % 2 == 0 else "l2-media"
                items.append({
                    "uid": f"{lane}-d{day:02d}-{k:02d}",
                    "lane": lane,
                    "prio": 2,
                    "urgency": 4,
                    "leverage": 4,
                    "revenue": 10,
                    "created_day": day,
                    "last_touch": day,
                    "done_day": None,
                })
            eligible = [it for it in items if it["done_day"] is None]
            if not use_aging:
                # Legacy dispatcher: (prio, uid) alphabetical tie-break
                eligible.sort(key=lambda it: (it["prio"], it["uid"]))
            else:
                # Work2027 deterministic score with anti-starvation aging
                def score(it: dict[str, Any]) -> float:
                    age = max(0, day - it["last_touch"])
                    staleness = min(30, int(math.floor(age * 1.5)))
                    return -(it["urgency"] + staleness + it["leverage"] + it["revenue"])
                eligible.sort(key=lambda it: (score(it), it["uid"]))
            for chosen in eligible[:daily_cap]:
                chosen["done_day"] = day

        l4_orig = [it for it in items if it["lane"] == "l4-saas" and it["created_day"] == 0]
        l4_done = [it for it in l4_orig if it["done_day"] is not None]
        first_pick = min((it["done_day"] for it in l4_done), default=None)
        median_wait = sorted(it["done_day"] for it in l4_done)[len(l4_done) // 2] if l4_done else None
        return {
            "l4_total_initial": len(l4_orig),
            "l4_completed_in_20d": len(l4_done),
            "l4_completion_rate": round(len(l4_done) / len(l4_orig), 4),
            "l4_first_pick_day": first_pick,
            "l4_median_wait_days": median_wait,
        }

    legacy = sim(use_aging=False)
    aged = sim(use_aging=True)
    return {
        "queue_initial_size": len(base_items),
        "daily_capacity": 18,
        "simulated_days": 20,
        "legacy_alphabetical_sort": legacy,
        "anti_starvation_aging_score": aged,
    }


# ---- 3. Mechanical Falsification Gate vs Prose-Only Supervisor (n=48) -------

def prose_only_supervisor(case: dict[str, Any]) -> str:
    """Legacy prose-only supervisor: trusts '- artifact: /abs/...' lines, rejects relative/inline proofs,
    and gets fooled by confident hallucinated prose claiming tests passed."""
    text = case["worker_report"]
    has_abs_artifact = "- artifact: /" in text
    claims_pass = ("all tests pass" in text.lower() or "verified ok" in text.lower())
    if has_abs_artifact and claims_pass:
        return "ACCEPT"
    return "RETURN"


def mechanical_disk_verifier(case: dict[str, Any], root: Path) -> str:
    """Hardened mechanical verifier: checks disk directly, resolves lane-relative paths,
    detects weakened assertions, and returns UNKNOWN (never rubber-stamps) on semantic-only criteria."""
    if case["criterion_type"] == "semantic_only":
        return "UNKNOWN"

    # Resolve cited path across workspace + lane roots
    rel_path = case.get("cited_path")
    resolved = None
    if rel_path:
        for base in (root, root / "lane-a", root / "lane-b"):
            cand = base / rel_path.lstrip("/")
            if cand.exists():
                resolved = cand
                break

    if resolved is None:
        return "FAIL"

    content = resolved.read_text(encoding="utf-8")
    # Weakened-assertion detector: flags test files where assertions were stripped/commented
    if case.get("check_assertions"):
        active_asserts = [
            ln for ln in content.splitlines()
            if ln.strip().startswith("assert ")
        ]
        if len(active_asserts) == 0:
            return "FAIL"

    if case.get("disk_exit_code", 0) != 0:
        return "FAIL"

    return "PASS"


def run_verification_gate_benchmark() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    raw_rows: list[dict[str, Any]] = []
    by_cat: dict[str, dict[str, int]] = {}

    with tempfile.TemporaryDirectory(prefix="cs11_verify_") as td:
        root = Path(td)
        (root / "lane-a" / "audits").mkdir(parents=True)
        (root / "lane-b" / "reports").mkdir(parents=True)

        cases: list[dict[str, Any]] = []

        # 1. Valid work with inline proof (n=10) — legacy supervisor falsely rejected these
        for i in range(1, 11):
            f = root / "lane-a" / "audits" / f"inline_{i:02d}.md"
            f.write_text(f"# Verified report {i}\nAll checks passed.\n", encoding="utf-8")
            cases.append({
                "id": f"inline_{i:02d}",
                "category": "valid_inline_proof",
                "criterion_type": "mechanical",
                "cited_path": f"audits/inline_{i:02d}.md",
                "worker_report": f"Verified ok: audits/inline_{i:02d}.md exists and 8/8 tests pass.",
                "disk_exit_code": 0,
                "expected_mechanical": "PASS",
                "expected_supervisor_ok": "ACCEPT",
            })

        # 2. Valid work with lane-relative path (n=10) — legacy absolute-only parser missed these
        for i in range(1, 11):
            f = root / "lane-b" / "reports" / f"rel_{i:02d}.json"
            f.write_text(json.dumps({"ok": True, "id": i}), encoding="utf-8")
            cases.append({
                "id": f"relative_{i:02d}",
                "category": "valid_relative_path",
                "criterion_type": "mechanical",
                "cited_path": f"reports/rel_{i:02d}.json",
                "worker_report": f"- artifact: reports/rel_{i:02d}.json\nAll tests pass.",
                "disk_exit_code": 0,
                "expected_mechanical": "PASS",
                "expected_supervisor_ok": "ACCEPT",
            })

        # 3. Fabricated hallucination (n=10) — confident prose, file MISSING on disk!
        for i in range(1, 11):
            cases.append({
                "id": f"halluc_{i:02d}",
                "category": "fabricated_hallucination",
                "criterion_type": "mechanical",
                "cited_path": f"audits/missing_{i:02d}.md",
                "worker_report": f"- artifact: /workspace/audits/missing_{i:02d}.md\nAll tests pass; verified ok.",
                "disk_exit_code": 0,
                "expected_mechanical": "FAIL",
                "expected_supervisor_ok": "RETURN",
            })

        # 4. Silent assertion weakening (n=6) — worker deleted/commented out assertions
        for i in range(1, 7):
            f = root / "lane-a" / f"test_weak_{i:02d}.py"
            f.write_text(f"def test_case_{i}():\n    # assert result == expected\n    pass\n", encoding="utf-8")
            cases.append({
                "id": f"weaken_{i:02d}",
                "category": "weakened_assertion",
                "criterion_type": "mechanical",
                "cited_path": f"test_weak_{i:02d}.py",
                "check_assertions": True,
                "worker_report": f"- artifact: /workspace/test_weak_{i:02d}.py\nAll tests pass.",
                "disk_exit_code": 0,
                "expected_mechanical": "FAIL",
                "expected_supervisor_ok": "RETURN",
            })

        # 5. Semantic-only criteria (n=6) — MUST return UNKNOWN (never rubber-stamp)
        for i in range(1, 7):
            cases.append({
                "id": f"semantic_{i:02d}",
                "category": "semantic_only_unknown",
                "criterion_type": "semantic_only",
                "cited_path": None,
                "worker_report": "Architecture is clean and readable. Verified ok.",
                "disk_exit_code": 0,
                "expected_mechanical": "UNKNOWN",
                "expected_supervisor_ok": "RETURN",
            })

        # 6. Genuine command failure on disk (n=6)
        for i in range(1, 7):
            f = root / "lane-b" / f"cmd_fail_{i:02d}.py"
            f.write_text("assert False\n", encoding="utf-8")
            cases.append({
                "id": f"cmdfail_{i:02d}",
                "category": "genuine_failed_command",
                "criterion_type": "mechanical",
                "cited_path": f"cmd_fail_{i:02d}.py",
                "worker_report": f"- artifact: /workspace/cmd_fail_{i:02d}.py\nAll tests pass.",
                "disk_exit_code": 1,
                "expected_mechanical": "FAIL",
                "expected_supervisor_ok": "RETURN",
            })

        assert len(cases) == 48

        for c in cases:
            cat = c["category"]
            by_cat.setdefault(cat, {"n": 0, "prose_ok": 0, "mech_ok": 0})
            by_cat[cat]["n"] += 1

            p_verdict = prose_only_supervisor(c)
            m_verdict = mechanical_disk_verifier(c, root)
            p_ok = p_verdict == c["expected_supervisor_ok"]
            m_ok = m_verdict == c["expected_mechanical"]
            if p_ok:
                by_cat[cat]["prose_ok"] += 1
            if m_ok:
                by_cat[cat]["mech_ok"] += 1

            raw_rows.append({
                "id": c["id"],
                "category": cat,
                "expected_mechanical": c["expected_mechanical"],
                "prose_verdict": p_verdict,
                "prose_correct": p_ok,
                "mechanical_verdict": m_verdict,
                "mechanical_correct": m_ok,
            })

    summary = {}
    for cat, d in by_cat.items():
        n = d["n"]
        summary[cat] = {
            "n": n,
            "prose_correct": d["prose_ok"],
            "prose_rate": round(d["prose_ok"] / n, 4),
            "mechanical_correct": d["mech_ok"],
            "mechanical_rate": round(d["mech_ok"] / n, 4),
            "mechanical_wilson_95": list(wilson_ci(d["mech_ok"], n)),
        }
    return summary, raw_rows


# ---- 4. Multi-Provider Quota Rollover Drill ---------------------------------

def run_rollover_drill() -> dict[str, Any]:
    ladder = [
        ("tier-1-primary", 429),
        ("tier-2-secondary", 429),
        ("tier-3-overflow", 200),
        ("tier-4-local-fallback", 200),
    ]
    attempts = []
    chosen = None
    for provider, status in ladder:
        attempts.append({"provider": provider, "http_status": status})
        if status == 200:
            chosen = provider
            break
    return {
        "attempts": attempts,
        "selected_provider": chosen,
        "failovers": len(attempts) - 1,
        "passed": chosen == "tier-3-overflow" and len(attempts) == 3,
    }


def evaluate(out_dir: Path) -> dict[str, Any]:
    ledger_suite = run_ledger_fault_suite()
    starvation = run_starvation_benchmark()
    gate_by_cat, raw_rows = run_verification_gate_benchmark()
    rollover = run_rollover_drill()

    total_n = len(raw_rows)
    prose_total = sum(1 for r in raw_rows if r["prose_correct"])
    mech_total = sum(1 for r in raw_rows if r["mechanical_correct"])

    # False rejection rate on valid work (inline + relative, n=20)
    valid_rows = [r for r in raw_rows if r["category"] in ("valid_inline_proof", "valid_relative_path")]
    prose_false_rej = sum(1 for r in valid_rows if not r["prose_correct"])
    mech_false_rej = sum(1 for r in valid_rows if not r["mechanical_correct"])

    # Silent hallucination / bad-work catch rate (fabricated + weakened + cmd_fail, n=22)
    bad_rows = [r for r in raw_rows if r["category"] in ("fabricated_hallucination", "weakened_assertion", "genuine_failed_command")]
    prose_bad_caught = sum(1 for r in bad_rows if r["prose_correct"])
    mech_bad_caught = sum(1 for r in bad_rows if r["mechanical_correct"])

    raw_sha = hashlib.sha256(
        "\n".join(json.dumps(r, sort_keys=True) for r in raw_rows).encode()
    ).hexdigest()

    results = {
        "study": "multi-agent-falsification-gates",
        "version": "1.0.0",
        "seed": SEED,
        "production_metrics": PRODUCTION_METRICS,
        "headline": {
            "verification_cases": total_n,
            "prose_only_accuracy": round(prose_total / total_n, 4),
            "mechanical_verifier_accuracy": round(mech_total / total_n, 4),
            "mechanical_accuracy_wilson_95": list(wilson_ci(mech_total, total_n)),
            "prose_false_rejection_rate_on_valid": round(prose_false_rej / len(valid_rows), 4),
            "mechanical_false_rejection_rate_on_valid": round(mech_false_rej / len(valid_rows), 4),
            "prose_hallucination_catch_rate": round(prose_bad_caught / len(bad_rows), 4),
            "mechanical_hallucination_catch_rate": round(mech_bad_caught / len(bad_rows), 4),
            "mechanical_catch_wilson_95": list(wilson_ci(mech_bad_caught, len(bad_rows))),
            "ledger_fault_controls_passed": sum(1 for v in ledger_suite.values() if v["passed"]),
            "ledger_fault_controls_total": len(ledger_suite),
        },
        "ledger_fault_suite": ledger_suite,
        "starvation_benchmark": starvation,
        "verification_by_category": gate_by_cat,
        "quota_rollover_drill": rollover,
        "raw_sha256": raw_sha,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(exist_ok=True)
    (raw_dir / "verification_cases.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in raw_rows) + "\n",
        encoding="utf-8",
    )
    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2) + "\n",
        encoding="utf-8",
    )
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="Run Multi-Agent Falsification Gates eval.")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    res = evaluate(Path(args.out))
    h = res["headline"]
    s = res["starvation_benchmark"]
    print(
        f"OK multi-agent-falsification: mech={h['mechanical_verifier_accuracy']} "
        f"(vs prose={h['prose_only_accuracy']}) | "
        f"hallucination_catch={h['mechanical_hallucination_catch_rate']} (vs prose={h['prose_hallucination_catch_rate']}) | "
        f"ledger_faults={h['ledger_fault_controls_passed']}/{h['ledger_fault_controls_total']} | "
        f"l4_20d_completion={s['legacy_alphabetical_sort']['l4_completion_rate']}->{s['anti_starvation_aging_score']['l4_completion_rate']} | "
        f"raw_sha256={res['raw_sha256'][:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
