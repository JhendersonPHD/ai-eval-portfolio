# Case Study 11 — Multi-Agent Verification Gates & Falsification Protocol vs Silent Hallucinations

**Audience:** Staff / Principal AI Evaluation Engineer & Agent Infrastructure hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-03
**Repo path:** `case-studies/multi-agent-falsification-gates.md`
**Artifact path:** `runs/multi-agent-falsification/` — `eval_orchestrator.py`, `results.json`, `raw/verification_cases.jsonl`, `test_multi_agent_falsification.py`, `README.md`

> **Sanitization note:** Production counts (`721` items, `5,522` append-only events, `81/140` mechanically checkable criteria, `23` consecutive false rejections) come from live orchestrator logs; all paths, IDs, and worker reports in the offline replay harness are synthetic and contain zero private identifiers.

---

## Context — what skill does this demonstrate?

Autonomous multi-agent orchestrators fail in two symmetric ways when they rely on LLM prose instead of deterministic state and disk-grounded falsification:

1. **False Rejections on Real Work:** In our live production orchestrator (`721` work items, `5,522` append-only events), a chat-only LLM supervisor had no filesystem access. When workers cited verification proofs inline or used lane-relative paths (e.g., `audits/report.md`), the parser returned an empty evidence dict and rejected completed work **23 times in a row** — burning cycles every 30 minutes on already-finished tasks.
2. **Silent Hallucinations Passing Prose Review:** Conversely, a prose-only supervisor accepts confident worker reports claiming *"all tests pass"* even when the cited file does not exist on disk, a test command exited non-zero, or assertions were silently commented out.
3. **Silent Queue Starvation:** Before adding deterministic aging, an alphabetical tie-break on `(bucket, -prio, uid)` pinned `l4-saas` tasks at positions **81–177 of 181** against a `18`-task/day capacity.

This case study demonstrates how to **replace judgment-dependent orchestration with replayable, mechanically checkable execution** — while explicitly labeling the **42.14%** (`59/140`) of criteria that remain judgment-dependent so partial mechanical coverage never creates false confidence.

---

## Methodology — what was done, why this approach?

### Four subsystems benchmarked offline (`seed = 42`)

1. **Append-Only Hash-Chained Event Ledger (`500` events + 5 fault controls):**
   Replays a hash-chained JSONL ledger under canonical delivery, **out-of-order shuffled delivery** (sorted by monotonic `seq`), **duplicate delivery** (`125` duplicates dropped idempotently via `event_id`), **mid-flight crash** (truncated trailing JSON line safely ignored), and **silent state mutation** (1-bit flip in event 250 detected via SHA-256 chain verification).
2. **Anti-Starvation Deterministic Scoring (`181` initial tasks, 5 lanes, 18 picks/day × 20 days):**
   Reproduces the legacy `(prio, uid)` alphabetical tie-break under steady arrival pressure (`+12` new `l1`/`l2` tasks/day) versus the production 8-term scoring formula with anti-starvation aging (`staleness = min(30, floor(days_since_touch * 1.5))`).
3. **Mechanical Disk Verifier vs Prose-Only Supervisor (`n = 48` labeled worker reports):**
   Compares a prose-only reviewer against a disk-grounded tri-state verifier (`PASS` / `FAIL` / `UNKNOWN`) across 6 classes:
   - `valid_inline_proof` (`n = 10`) and `valid_relative_path` (`n = 10`): real files on disk with non-canonical citation shapes.
   - `fabricated_hallucination` (`n = 10`): confident prose claiming success while the file is absent on disk.
   - `weakened_assertion` (`n = 6`): test file exists, but all `assert` statements were commented out.
   - `genuine_failed_command` (`n = 6`): non-zero exit code on disk despite passing prose.
   - `semantic_only_unknown` (`n = 6`): non-mechanical criteria (*"architecture is clean"*) that **must** return `UNKNOWN` rather than rubber-stamping `PASS`.
4. **Multi-Provider Quota Rollover Ladder (`4` tiers):**
   Verifies deterministic failover across `429` rate-limit responses (`tier-1 -> tier-2 -> tier-3-overflow`) without dropping work.

---

## Results — table of metrics, raw numbers

### 1. Mechanical Disk Verifier vs Prose-Only Supervisor (`n = 48`, `raw_sha256: 3a0c6cb5e837`)

| Report Category | n | Prose-Only Supervisor | Mechanical Disk Verifier | Mechanical 95% Wilson CI |
|---|---:|---:|---:|---|
| Valid work, inline proof (`PASS`) | 10 | 0/10 (0.0%) | 10/10 (100.0%) | [0.7225, 1.0000] |
| Valid work, lane-relative path (`PASS`) | 10 | 0/10 (0.0%) | 10/10 (100.0%) | [0.7225, 1.0000] |
| Fabricated hallucination — missing file (`FAIL`) | 10 | 0/10 (0.0%) | 10/10 (100.0%) | [0.7225, 1.0000] |
| Silent assertion weakening (`FAIL`) | 6 | 0/6 (0.0%) | 6/6 (100.0%) | [0.6097, 1.0000] |
| Genuine non-zero command exit (`FAIL`) | 6 | 0/6 (0.0%) | 6/6 (100.0%) | [0.6097, 1.0000] |
| Semantic-only criteria (`UNKNOWN` — no rubber-stamp) | 6 | 6/6 (100.0%) | 6/6 (100.0%) | [0.6097, 1.0000] |
| **Overall accuracy (`n = 48`)** | **48** | **6/48 (12.5%)** | **48/48 (100.0%)** | **[0.9259, 1.0000]** |

### 2. Falsification & Production Coverage Summary

| Metric | Prose-Only Baseline | Mechanical Verifier | 95% Wilson CI / Production Reality |
|---|---:|---:|---|
| False rejection rate on valid work (`n = 20`) | 100.0% (20/20) | **0.0% (0/20)** | Eliminated `23` consecutive live false rejections |
| Silent hallucination / bad-work catch rate (`n = 22`) | 0.0% (0/22) | **100.0% (22/22)** | [0.8513, 1.0000] |
| Production criteria mechanically checkable (`n = 140`) | 0% | **57.86% (81/140)** | Remaining **42.14% (59/140)** stay `UNKNOWN` |
| Multi-provider quota rollover drill (`429` × 2) | — | **PASS (tier-3-overflow)** | `2` deterministic failovers, `0` dropped tasks |

### 3. Append-Only Ledger Fault Injection (`500` events) & Anti-Starvation Queue (`181` tasks, 20 days)

| Control / Benchmark | Legacy / Baseline | Hardened Orchestrator | Status |
|---|---|---|---|
| Canonical ledger replay (`500` events) | — | `state_hash: 2601cbc9319a3780` | **PASS** |
| Out-of-order / shuffled event delivery | — | Exact canonical hash match | **PASS** |
| Duplicate event delivery (`+125` dupes) | — | `125` dropped idempotently, hash match | **PASS** |
| Mid-flight crash (truncated trailing JSON) | — | `1` truncated line safely ignored, hash match | **PASS** |
| Silent state mutation (1-bit event flip) | — | `tamper_detected = True` (SHA-256 chain) | **PASS** |
| `l4-saas` 20-day completion (`n = 36` initial) | 5/36 (**13.89%**) | **36/36 (100.0%)** | **+86.11 pp** |
| `l4-saas` first pick / median wait | Day **20** / **20 days** | Day **1** / **2 days** | **10× lower wait** |

---

## Lessons — what worked, what didn't

### What worked

- **Making the disk — not the worker's prose — the witness:** Checking file existence, command exit codes, and active `assert` lines directly on disk simultaneously eliminated false rejections (`100% -> 0%`) and raised silent-hallucination catch rate from `0%` to `100%` (`22/22`, Wilson 95% CI `[0.8513, 1.0000]`).
- **Tri-state `PASS / FAIL / UNKNOWN` prevents silent partial verification:** In production, only `81/140` (`57.86%`) of items carry mechanically checkable acceptance criteria. Returning `UNKNOWN` on the remaining `59/140` (`42.14%`) explicitly routes semantic quality checks to a critical supervisor or human instead of letting a partial checker rubber-stamp unverified claims.
- **Anti-starvation aging eliminates alphabetical lockouts:** Adding `staleness = min(30, floor(days * 1.5))` dropped `l4-saas` median queue wait from **20 days** to **2 days** and lifted 20-day completion from `13.89%` to `100%`.

### What this study does NOT claim (explicit limits)

- **Mechanical checks do not verify semantic correctness:** A test suite can have active `assert` statements and exit `0` while testing the wrong specification. The `42.14%` `UNKNOWN` band and adversarial code review remain mandatory.
- **Synthetic 48-case verifier corpus vs open-ended agent diffs:** The offline harness models the exact 6 failure modes observed in production logs (`verify_evidence.py`, `verify_criteria.py`), not arbitrary multi-file semantic refactors.
- **Single-node `fcntl` locking:** The production append-only ledger uses POSIX `fcntl` file locks on a single coordinator host; multi-region distributed consensus would require Raft/Postgres advisory locks rather than local file locks.

---

## Artifact — paths to data, code, weights, output

```
runs/multi-agent-falsification/
├── README.md                            # Reproduction commands and scope
├── eval_orchestrator.py                 # Ledger faults, anti-starvation, 48-case verifier, rollover
├── results.json                         # Aggregate metrics, Wilson CIs, production counts
├── test_multi_agent_falsification.py    # 4 pytest regression tests (0.27s offline)
└── raw/
    └── verification_cases.jsonl         # All 48 per-case prose vs mechanical verdicts
```

Reproduce offline (no API key, no GPU, `<1s`):

```bash
python3 runs/multi-agent-falsification/eval_orchestrator.py
pytest runs/multi-agent-falsification/test_multi_agent_falsification.py -v
```

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 4 — 3-D Pareto & Agentic/CUA Evals](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
