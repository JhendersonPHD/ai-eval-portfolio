# Case Study 20 — Test-Suite Production-State & Append-Only Ledger Pollution Gate

**Audience:** AI Evaluation Engineer / Agent Safety & Governance / Distributed Ledger Infrastructure hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-04
**Repo path:** `case-studies/test-suite-production-ledger-pollution-gate.md`
**Artifact path:** `runs/production-ledger-pollution-gate/` — `eval_ledger_pollution_gate.py`, `results.json`, `raw/approval_queue_isolation.jsonl`, `raw/ledger_retraction_replay.jsonl`, 5 pytest tests

> **Sanitization note:** 100% Enterprise SFW, stdlib-only, deterministic (`seed=42`). Zero internal hostnames, private account names, or credentials appear anywhere in the repository.

---

## Context — when the safety tests themselves pollute production state

In production agentic governance stacks, two subtle bugs corrupt the very human-approval and audit ledgers meant to keep the system safe:

1. **Safety test suites polluting live human-approval queues:** Integration tests exercising high-risk action gates (`Checkout`, `Submit Application`, `Send Email`, `Delete Resource`) pass when the gate blocks the action — **but** if a test forgets an opt-in `tmp_path` fixture, the gate still appends a synthetic `pending` approval request into the live production `approval_events.jsonl` queue! Over time, synthetic test noise floods the human operator's real approval inbox.
2. **Single-pass append-only ledger retraction bugs:** Because production audit logs are strictly append-only, retracting a synthetic or erroneous event appends a later `retracted` tombstone. A naive single-pass forward reader emits the original event before reading the later tombstone — and when concurrent writers share a second-granularity timestamp `(id, ts)`, naive set-based retraction either misses the tombstone or deletes the wrong sibling event.

---

## Methodology — two controlled offline experiments

`eval_ledger_pollution_gate.py` executes both experiments deterministically (`seed=42`, stdlib only, `<0.5 s` on any fresh `git clone`):

| Experiment | Corpus | Baseline vs Shipped Gate |
|---|---|---|
| **A. Approval-Queue Test Isolation** | `96` safety-gate test invocations (`Checkout`, `Submit Application`, `Send Email`, `Delete Resource`) | `opt_in_fixture_isolation` vs `autouse_path_redirect_plus_cold_subprocess_byte_delta_gate` (`autouse` scratch-path redirect + cold subprocess byte-delta assertion proving `live_bytes_delta == 0`) |
| **B. Append-Only Ledger Retraction Replay** | `120` replay scenarios (`80` clean, `20` late single tombstones, `20` duplicate-second `(id, ts)` partial retractions) | `single_pass_tombstone_reader` vs `two_pass_occurrence_indexed_retraction` (Pass 1 indexes `(id, ts, occurrence)` tombstones; Pass 2 filters active events) |

---

## Results — measured numbers from committed artifacts

### 1. Safety Test Suite Approval-Queue Isolation (`96` invocations)

| Isolation Strategy | Clean Isolation Rate | 95% Wilson CI | Live Queue Pollutions | Live Bytes Leaked |
|---|---:|---|---:|---:|
| **`opt_in_fixture_isolation`** | **62.50%** (`60/96`) | `[0.5251, 0.7153]` | **36** | `6,359 B` |
| **`autouse_path_redirect_plus_cold_subprocess_byte_delta_gate`** | **100.00%** (`96/96`) | `[0.9615, 1.0000]` | **0** | **`0 B`** |

- **Measured delta:** **`36 → 0`** live approval-queue pollutions (**`+37.50 pp`** clean isolation, `0` bytes leaked to production state).

### 2. Append-Only Ledger Retraction Replay (`120` scenarios)

| Ledger Reader | Exact Replay Accuracy | 95% Wilson CI | Ghost / Collision Errors |
|---|---:|---|---:|
| **`single_pass_tombstone_reader`** | **66.67%** (`80/120`) | `[0.5783, 0.7447]` | **40** |
| **`two_pass_occurrence_indexed_retraction`** | **100.00%** (`120/120`) | `[0.9690, 1.0000]` | **0** |

- **Measured delta:** **`66.67% → 100.00%`** exact replay fidelity (**`+33.33 pp`**), eliminating **`40/40`** ghost-event and duplicate-second collision errors.

---

## Artifact — paths and reproduction

```
runs/production-ledger-pollution-gate/
├── README.md
├── eval_ledger_pollution_gate.py     # stdlib-only deterministic harness (<0.5s)
├── results.json                      # isolation + retraction replay tables
├── test_ledger_pollution_gate.py     # 5 offline pytest tests
└── raw/
    ├── approval_queue_isolation.jsonl # 96 safety-gate test invocations
    └── ledger_retraction_replay.jsonl # 120 append-only retraction replays
```

Reproduce offline (no key, no network, no GPU, `< 0.5 s`):

```bash
python3 runs/production-ledger-pollution-gate/eval_ledger_pollution_gate.py
pytest runs/production-ledger-pollution-gate/test_ledger_pollution_gate.py -v
```

`raw_sha256: 62fa0cd96dbc`

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 01 — Day-1 VPC Intake & OTel Schema](../docs/templates/01-day1-vpc-intake-and-otel-schema.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 1 — Day-1 Security, Access & Telemetry Intake](../docs/onsite-enterprise-ai-eval-practice.md#part-1-intake)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
