# production-ledger-pollution-gate — CS 20

Offline deterministic evaluation of **Test-Suite Production-State Isolation** and **Two-Pass `(id, ts, occurrence)` Append-Only Ledger Retraction** (`seed=42`, stdlib only, `<0.5 s` on any fresh `git clone`, 100% Enterprise SFW).

## Reproduce

```bash
python3 eval_ledger_pollution_gate.py          # writes results.json + raw/ (<0.5s)
pytest test_ledger_pollution_gate.py -v        # 5 regression tests (offline)
```

## Key Findings

1. **Safety Test Suite Approval-Queue Isolation (`96` invocations):**
   - `opt_in_fixture_isolation`: **`62.50%`** clean isolation (`60/96`), **`36` synthetic pending approvals leaked into live `approval_events.jsonl`**.
   - `autouse_path_redirect_plus_cold_subprocess_byte_delta_gate`: **`100.00%`** clean isolation (`96/96`), **`0` live queue pollutions** (**`+37.50 pp`**).
2. **Append-Only Ledger Retraction Replay (`120` scenarios):**
   - `single_pass_tombstone_reader`: **`66.67%`** exact replay (`80/120`), **`40` ghost-event / duplicate-second collision errors**.
   - `two_pass_occurrence_indexed_retraction`: **`100.00%`** exact replay (`120/120`), **`0` errors** (**`+33.33 pp`**).

`raw_sha256: 62fa0cd96dbc`
