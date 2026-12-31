# multimodal-reference-node-parity — CS 18

Offline deterministic evaluation of **Multimodal Reference-Sheet Purity** and **Distributed GPU Worker Node-Parity Preflight Gates** (`seed=42`, stdlib only, `<0.5 s` on any fresh `git clone`, 100% Enterprise SFW).

## Reproduce

```bash
python3 eval_reference_node_parity.py          # writes results.json + raw/ (<0.5s)
pytest test_reference_node_parity.py -v        # 5 regression tests (offline)
```

## Key Findings

1. **Reference Conditioning Sheet Purity (`96` 4-panel presenter sheets: `48` pure + `48` contaminated):**
   - `naive_single_centroid`: **`25.00%`** contamination recall (`12/48`), `62.50%` overall accuracy (3 clean panels mask 1 intruder or split-alias panel).
   - `per_panel_alias_aware_embedding_gate`: **`100.00%`** contamination recall (`48/48`), **`0.00%`** pure FPR (`0/48`), **`100.00%`** overall accuracy (**`+75.00 pp`**).
2. **Distributed Worker Custom-Operator & Pack-Registry Drift (`120` render jobs across `Worker A..D`, `Presenter Pack P1..P3`):**
   - `blind_round_robin_dispatch`: **`50`** silent corrupted renders (`41.67%` silent corruption rate, `58.33%` clean yield).
   - `preflight_object_info_and_hash_parity_gate`: **`0`** silent corrupted renders (`0.00%`), **`100.00%`** clean yield (**`+41.67 pp`**).

`raw_sha256: 6456080e09ec`
