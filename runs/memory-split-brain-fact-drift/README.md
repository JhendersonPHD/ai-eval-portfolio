# memory-split-brain-fact-drift — CS 17

Offline deterministic evaluation of **Multi-Agent Memory Namespace Split-Brain** and **Cross-Lane Numeric/Policy Fact-Drift Gates** (`seed=42`, stdlib only, `<0.5 s` on any fresh `git clone`).

## Reproduce

```bash
python3 eval_memory_drift.py                  # writes results.json + raw/ (<0.5s)
pytest test_memory_drift.py -v                # 5 regression tests (offline)
```

## Key Findings

1. **Memory Namespace Split-Brain (`120` retrieval queries across `legacy_bank` + `v2_bank`):**
   - `v2_only_naive`: **`41.67%`** `recall@5` (`50/120`, **`70` silent misses**).
   - `legacy_only`: **`38.33%`** `recall@5` (`46/120`, `74` silent misses).
   - `dual_recall_canonical` (dual-bank deduplicated recall + canonical write routing): **`100.00%`** `recall@5` (`120/120`, **`0` silent misses**, **`+58.33 pp`**).
2. **Cross-Lane Fact-Drift Gate (`96` handoff packets: `48` clean + `48` drifted):**
   - `prose_only_review`: **`16.67%`** drift recall (`8/48`), `58.33%` overall accuracy.
   - `deterministic_invariant_gate`: **`100.00%`** drift recall (`48/48`), **`0.00%`** clean FPR (`0/48`), **`100.00%`** overall accuracy (**`+83.33 pp`**).

`raw_sha256: 64ff121394b4`
