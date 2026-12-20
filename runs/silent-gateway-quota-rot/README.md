# silent-gateway-quota-rot — CS 19

Offline deterministic evaluation of **Silent `HTTP 200` Gateway Quota-Rot** and **Synthetic Tool-Call Canary Failover** (`seed=42`, stdlib only, `<0.5 s` on any fresh `git clone`, 100% Enterprise SFW).

## Reproduce

```bash
python3 eval_gateway_canary.py                 # writes results.json + raw/ (<0.5s)
pytest test_gateway_canary.py -v               # 5 regression tests (offline)
```

## Key Findings

1. **Gateway Fault Detection (`120` health-check windows: `40` healthy + `80` faulted):**
   - `liveness_port_probe_only`: **`25.00%`** fault recall (`20/80`, **`60` silent black holes** where `/health` returned `200` while upstream returned `429` quota rot, `400` alias drift `v2.5 -> v2.6`, or malformed tool XML).
   - `synthetic_tool_call_canary_and_tiered_pool_failover`: **`100.00%`** fault recall (`80/80`), **`0.00%`** healthy FPR (`0/40`), **`+75.00 pp`**.
2. **Autonomous Research Job Yield (`96` jobs across `Pool A..D`):**
   - `liveness_port_probe_only`: **`37.50%`** valid yield (`36/96`, **`60` silent zero-finding jobs**).
   - `synthetic_tool_call_canary_and_tiered_pool_failover`: **`100.00%`** valid yield (`96/96`, **`0` silent zero-finding jobs**, **`+62.50 pp`**).

`raw_sha256: 4a7d49a477c9`
