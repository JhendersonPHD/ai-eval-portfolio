# CS 11 Artifact — Multi-Agent Verification Gates & Falsification Protocol

Offline, deterministic (seed `42`, stdlib-only, `$0` API spend) benchmark of an event-sourced multi-agent orchestrator, anti-starvation scoring engine, and mechanical disk verifier.

## Reproduce

```bash
python3 runs/multi-agent-falsification/eval_orchestrator.py
pytest runs/multi-agent-falsification/test_multi_agent_falsification.py -v
```

## Files

- `eval_orchestrator.py` — 5-control append-only ledger fault suite, 181-item anti-starvation simulation, 48-case mechanical verifier vs prose-only supervisor benchmark, 4-tier quota rollover drill.
- `results.json` — aggregate metrics, Wilson 95% CIs, and sanitized live production counts.
- `raw/verification_cases.jsonl` — all 48 per-case prose-only vs mechanical verifier verdicts.
- `test_multi_agent_falsification.py` — 4 pytest regression tests.
