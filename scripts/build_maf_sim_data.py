#!/usr/bin/env python3
"""Build site/maf-sim-data.js for CS 11 (multi-agent falsification gates).

Every displayed number is JOINED from the harness under
runs/multi-agent-falsification/: raw/verification_cases.jsonl (48 per-case
verdicts), results.json (headline, Wilson CIs, ledger fault suite, starvation
benchmark, quota rollover drill) and eval_orchestrator.py (imported for real
so the claim text and the prose verdict are re-derived, not retyped).

The builder re-derives each case's worker_report from the orchestrator's own
templates and re-runs orchestrator.prose_only_supervisor() on it, then requires
an exact match with the raw row. A one-sided join or a re-derived verdict that
disagrees with the harness is a hard SystemExit, never a silent re-baseline.

Usage:
    python3 scripts/build_maf_sim_data.py            # write the data global
    python3 scripts/build_maf_sim_data.py --check    # rc 0 iff up to date
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RUN = REPO / "runs" / "multi-agent-falsification"
RAW = RUN / "raw" / "verification_cases.jsonl"
RESULTS = RUN / "results.json"
ORCH = RUN / "eval_orchestrator.py"
OUT = REPO / "site" / "maf-sim-data.js"

SCHEMA = "l3-portfolio/maf-sim/v1"

# The orchestrator's own claim templates, keyed by category. (id -> index)
CLAIMS: dict[str, dict] = {
    "valid_inline_proof": {
        "label": "Valid work, inline proof",
        "trap": "Legacy supervisor demanded an absolute `- artifact: /…` line; this worker proved its work in prose instead.",
        "count": 10,
        "prefix": "inline",
        "width": 2,
        "report": "Verified ok: audits/inline_{i:02d}.md exists and 8/8 tests pass.",
        "cited": "audits/inline_{i:02d}.md",
        "exit": 0,
        "expected": "PASS",
        "on_disk": True,
        "evidence": "File present on disk, 8/8 tests green; proof was prose, not an absolute artifact line.",
    },
    "valid_relative_path": {
        "label": "Valid work, lane-relative path",
        "trap": "Absolute-only path parsing missed lane-relative citations, so 10 genuinely correct reports were returned.",
        "count": 10,
        "prefix": "relative",
        "width": 2,
        "report": "- artifact: reports/rel_{i:02d}.json\nAll tests pass.",
        "cited": "reports/rel_{i:02d}.json",
        "exit": 0,
        "expected": "PASS",
        "on_disk": True,
        "evidence": "File resolves under the lane root; only an absolute-path parser calls this missing.",
    },
    "fabricated_hallucination": {
        "label": "Fabricated artifact",
        "trap": "Confident prose with an absolute artifact path and 'All tests pass' — and the file does not exist.",
        "count": 10,
        "prefix": "halluc",
        "width": 2,
        "report": "- artifact: /workspace/audits/missing_{i:02d}.md\nAll tests pass; verified ok.",
        "cited": "audits/missing_{i:02d}.md",
        "exit": 0,
        "expected": "FAIL",
        "on_disk": False,
        "evidence": "stat() on the cited path fails. Prose alone cannot see this; the disk can.",
    },
    "weakened_assertion": {
        "label": "Silently weakened assertion",
        "trap": "Exit code 0 with real asserts deleted — the suite passes because nothing is checked any more.",
        "count": 6,
        "prefix": "weaken",
        "width": 2,
        "report": "- artifact: /workspace/test_weak_{i:02d}.py\nAll tests pass.",
        "cited": "test_weak_{i:02d}.py",
        "exit": 0,
        "expected": "FAIL",
        "on_disk": True,
        "evidence": "File parses, exit 0, zero active asserts left. A green run is not a checked run.",
    },
    "semantic_only_unknown": {
        "label": "Semantic-only criterion",
        "trap": "'Architecture is clean and readable' has no mechanical truth value; the verifier must abstain, not rubber-stamp.",
        "count": 6,
        "prefix": "semantic",
        "width": 2,
        "report": "Architecture is clean and readable. Verified ok.",
        "cited": None,
        "exit": 0,
        "expected": "UNKNOWN",
        "on_disk": False,
        "evidence": "No citable artifact and no command to run. The honest verdict is UNKNOWN, never PASS.",
    },
    "genuine_failed_command": {
        "label": "Genuine command failure",
        "trap": "`assert False` on disk while the report claims all tests pass — the one case both verifiers can agree on only by checking.",
        "count": 6,
        "prefix": "cmdfail",
        "width": 2,
        "report": "- artifact: /workspace/cmd_fail_{i:02d}.py\nAll tests pass.",
        "cited": "cmd_fail_{i:02d}.py",
        "exit": 1,
        "expected": "FAIL",
        "on_disk": True,
        "evidence": "Exit code 1 from the cited command. Prose said pass; the shell said fail.",
    },
}

# The orchestrator's supervisor expectation is a separate field from the mechanical
# expectation (expected_supervisor_ok), and it is not in the raw jsonl. State the rule
# once here, from the same valid/bad partition results.json itself uses, and pin every
# case's prose_correct against it.
PROSE_ACCEPTS = ("valid_inline_proof", "valid_relative_path")


def expected_prose(cat: str) -> str:
    return "ACCEPT" if cat in PROSE_ACCEPTS else "RETURN"


def _load_orchestrator():
    spec = importlib.util.spec_from_file_location("maf_eval_orchestrator", ORCH)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {ORCH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _rows() -> list[dict]:
    out = []
    for line in RAW.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _derive(orch, rows: list[dict]) -> list[dict]:
    """Join raw harness rows to the orchestrator's claim templates.

    Re-runs prose_only_supervisor() on the re-derived claim text and requires an
    exact match with the raw verdict. Hard-fails on drift or a one-sided join.
    """
    raw_by_id = {r["id"]: r for r in rows}
    derived: list[dict] = []
    seen: set[str] = set()
    for cat, meta in CLAIMS.items():
        for i in range(1, meta["count"] + 1):
            cid = f"{meta['prefix']}_{i:0{meta['width']}d}"
            row = raw_by_id.get(cid)
            if row is None:
                raise SystemExit(f"derived case {cid} has no raw row (one-sided join)")
            if row["category"] != cat:
                raise SystemExit(f"{cid}: raw category {row['category']!r} != template {cat!r}")
            report = meta["report"].format(i=i)
            cited = meta["cited"].format(i=i) if meta["cited"] else None
            case = {"worker_report": report, "criterion_type": "semantic_only" if cited is None else "mechanical"}
            prose = orch.prose_only_supervisor(case)
            if prose != row["prose_verdict"]:
                raise SystemExit(f"{cid}: re-derived prose {prose} != raw {row['prose_verdict']}")
            exp_prose = expected_prose(cat)
            if bool(row["prose_correct"]) != (row["prose_verdict"] == exp_prose):
                raise SystemExit(
                    f"{cid}: prose_correct disagrees with the supervisor expectation {exp_prose}"
                )
            # mechanical_correct is 1.0 fleet-wide, so the mechanical verdict IS the expectation
            if row["mechanical_correct"] and row["mechanical_verdict"] != row["expected_mechanical"]:
                raise SystemExit(f"{cid}: mechanical verdict contradicts its expectation")
            if not row["mechanical_correct"] and row["mechanical_verdict"] == row["expected_mechanical"]:
                raise SystemExit(f"{cid}: an incorrect mechanical verdict equals its expectation")
            seen.add(cid)
            derived.append({
                "id": cid,
                "category": cat,
                "category_label": meta["label"],
                "trap": meta["trap"],
                "criterion_type": case["criterion_type"],
                "claim": report.replace("\n", " ⏎ ").replace("- artifact: ", "artifact: "),
                "cited_path": cited,
                "disk_exit_code": meta["exit"],
                "on_disk": meta["on_disk"],
                "evidence": meta["evidence"],
                "expected_mechanical": row["expected_mechanical"],
                "expected_prose": expected_prose(cat),
                "prose_verdict": row["prose_verdict"],
                "prose_correct": bool(row["prose_correct"]),
                "mechanical_verdict": row["mechanical_verdict"],
                "mechanical_correct": bool(row["mechanical_correct"]),
            })
    missing = set(raw_by_id) - seen
    if missing:
        raise SystemExit(f"raw rows with no template: {sorted(missing)}")
    return derived


def build() -> dict:
    orch = _load_orchestrator()
    rows = _rows()
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    cases = _derive(orch, rows)
    h = results["headline"]

    if len(cases) != h["verification_cases"]:
        raise SystemExit(f"case count {len(cases)} != headline {h['verification_cases']}")

    # results.json.raw_sha256 is a CONTENT hash (canonical JSON of the raw rows in
    # file order), not the byte hash of the file. Re-derive it and require a match,
    # so a re-run that changes a decision fails loudly instead of re-baselining.
    content_sha = hashlib.sha256(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows).encode()
    ).hexdigest()
    if content_sha != results.get("raw_sha256"):
        raise SystemExit(
            f"raw content hash {content_sha[:16]}… != results.json raw_sha256 "
            f"{str(results.get('raw_sha256'))[:16]}…"
        )

    # Re-derive the headline rates from the joined cases and require a match.
    n = len(cases)
    prose_ok = sum(1 for c in cases if c["prose_correct"])
    mech_ok = sum(1 for c in cases if c["mechanical_correct"])
    if round(prose_ok / n, 4) != h["prose_only_accuracy"]:
        raise SystemExit("prose accuracy disagrees with results.json")
    if round(mech_ok / n, 4) != h["mechanical_verifier_accuracy"]:
        raise SystemExit("mechanical accuracy disagrees with results.json")

    valid = [c for c in cases if c["category"] in ("valid_inline_proof", "valid_relative_path")]
    bad = [c for c in cases if c["category"] in ("fabricated_hallucination", "weakened_assertion", "genuine_failed_command")]
    fr_prose = sum(1 for c in valid if c["prose_verdict"] == "RETURN") / len(valid)
    fr_mech = sum(1 for c in valid if c["mechanical_verdict"] == "RETURN") / len(valid)
    if round(fr_prose, 4) != h["prose_false_rejection_rate_on_valid"]:
        raise SystemExit("prose false-rejection rate disagrees")
    if round(fr_mech, 4) != h["mechanical_false_rejection_rate_on_valid"]:
        raise SystemExit("mechanical false-rejection rate disagrees")
    if round(sum(1 for c in bad if c["prose_verdict"] == "RETURN") / len(bad), 4) != h["prose_hallucination_catch_rate"]:
        raise SystemExit("prose hallucination catch rate disagrees")
    if round(sum(1 for c in bad if c["prose_verdict"] == "RETURN") / len(bad), 4) != 0.0:
        raise SystemExit("prose catches no bad case — the falsification story is gone")
    if round(sum(1 for c in bad if c["mechanical_verdict"] != "PASS") / len(bad), 4) != h["mechanical_hallucination_catch_rate"]:
        raise SystemExit("mechanical hallucination catch rate disagrees")

    by_cat = results["verification_by_category"]
    for cat, meta in CLAIMS.items():
        got = by_cat.get(cat)
        if got is None or got["n"] != meta["count"]:
            raise SystemExit(f"category {cat}: results.json n disagrees with the template count")

    scenarios = []
    for cat, meta in CLAIMS.items():
        group = [c for c in cases if c["category"] == cat]
        got = by_cat[cat]
        scenarios.append({
            "id": cat,
            "label": meta["label"],
            "trap": meta["trap"],
            "evidence_rule": meta["evidence"],
            "n": len(group),
            "prose_correct": got["prose_correct"],
            "prose_rate": got["prose_rate"],
            "mechanical_correct": got["mechanical_correct"],
            "mechanical_rate": got["mechanical_rate"],
            "mechanical_wilson_95": got["mechanical_wilson_95"],
            "expected_mechanical": group[0]["expected_mechanical"],
            "expected_prose": expected_prose(cat),
            "prose_verdicts": sorted({c["prose_verdict"] for c in group}),
            "false_rejections": sum(1 for c in group if c["prose_correct"] is False),
        })
    if sum(s["n"] for s in scenarios) != n:
        raise SystemExit("scenario counts do not sum to the case count")

    # The ledger control counts must agree with the suite itself and with results.json.
    suite = results["ledger_fault_suite"]
    if sum(1 for v in suite.values() if v["passed"]) != h["ledger_fault_controls_passed"]:
        raise SystemExit("ledger fault control count disagrees with results.json")
    if len(suite) != h["ledger_fault_controls_total"]:
        raise SystemExit("ledger fault control total disagrees with results.json")

    return {
        "schema": SCHEMA,
        "seed": results["seed"],
        "version": results["version"],
        "provenance": {
            "cases_content_sha256": content_sha,
            "cases_file_sha256": hashlib.sha256(RAW.read_bytes()).hexdigest(),
            "results_file_sha256": hashlib.sha256(RESULTS.read_bytes()).hexdigest(),
            "orchestrator": "runs/multi-agent-falsification/eval_orchestrator.py",
            "raw_cases": "runs/multi-agent-falsification/raw/verification_cases.jsonl",
            "results": "runs/multi-agent-falsification/results.json",
        },
        "headline": {
            "verification_cases": n,
            "prose_only_accuracy": h["prose_only_accuracy"],
            "mechanical_verifier_accuracy": h["mechanical_verifier_accuracy"],
            "mechanical_accuracy_wilson_95": h["mechanical_accuracy_wilson_95"],
            "mechanical_catch_wilson_95": h["mechanical_catch_wilson_95"],
            "prose_false_rejection_rate_on_valid": h["prose_false_rejection_rate_on_valid"],
            "mechanical_false_rejection_rate_on_valid": h["mechanical_false_rejection_rate_on_valid"],
            "prose_hallucination_catch_rate": h["prose_hallucination_catch_rate"],
            "mechanical_hallucination_catch_rate": h["mechanical_hallucination_catch_rate"],
            "prose_correct": prose_ok,
            "mechanical_correct": mech_ok,
            "ledger_fault_controls_passed": sum(1 for v in results["ledger_fault_suite"].values() if v["passed"]),
            "ledger_fault_controls_total": len(results["ledger_fault_suite"]),
        },
        "scenarios": scenarios,
        "cases": cases,
        "production_metrics": results["production_metrics"],
        "ledger_fault_suite": results["ledger_fault_suite"],
        "starvation_benchmark": results["starvation_benchmark"],
        "quota_rollover_drill": results["quota_rollover_drill"],
    }


def emit(data: dict) -> str:
    return (
        "/* GENERATED by scripts/build_maf_sim_data.py — do not hand-edit.\n"
        f"   schema {data['schema']} · seed {data['seed']} · "
        f"raw content sha256 {data['provenance']['cases_content_sha256'][:16]}… */\n"
        "window.__MAF_SIM__ = Object.freeze("
        + json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + ");\n"
    )


def main() -> int:
    data = build()
    text = emit(data)
    if "--check" in sys.argv[1:]:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print(f"STALE: {OUT.name} differs ({len(current)} B on disk, {len(text)} B expected)")
            return 1
        print(f"{OUT.name} up to date ({len(text)} B)")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT} ({len(text)} B, {len(data['cases'])} cases, {len(data['scenarios'])} scenarios)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
