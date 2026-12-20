# CS 10 Artifact — Meta-MCP Tool Discovery & Context-Integrity Firewall

Offline, deterministic (seed `42`, stdlib-only, `$0` API spend) evaluation harness over a 23-server / 292-tool MCP catalog mirroring live production gateway topology.

## Reproduce

```bash
python3 runs/meta-mcp-firewall/eval_gateway.py
pytest runs/meta-mcp-firewall/test_meta_mcp_firewall.py -v
```

## Files

- `eval_gateway.py` — 60-case adversarial + discovery benchmark, `context_integrity.v1` DLP/injection scanner, naive-vs-hardened router comparison, circuit-breaker state-machine drill, Wilson 95% CIs.
- `results.json` — aggregate metrics, per-category Wilson intervals, p50/p95 latency, token economics, and production telemetry snapshot.
- `raw/cases.jsonl` — all 60 per-case execution records (naive baseline vs hardened gateway).
- `test_meta_mcp_firewall.py` — 4 pytest regression tests verifying determinism, attack recall, benign FPR, circuit breaker transitions, and committed-artifact hash parity.
