# Eval Monitor Studio — Deterministic Telemetry Artifacts

Offline, deterministic multi-agent AI evaluation telemetry backing
[`site/eval-monitor-studio.html`](../../site/eval-monitor-studio.html).

## Artifacts

- `telemetry.json` — full 5-scenario telemetry payload across 9 evaluation metrics,
  6 eval suites, incidents/bounties, trace streams, and 5 MemeOps card specs.
- `results.json` — summary schema declaring `"study": "eval-monitor-studio"` with
  canonical config and telemetry SHA-256 digests.
- `telemetry_health_chart.svg` — hand-written dark-mode accessible SVG grouped
  bar chart across all 5 scenarios.
- `test_eval_monitor_telemetry.py` — offline regression and hygiene tests.

## Reproducibility

```bash
python3 ../../tools/eval_monitor_telemetry.py --check
pytest test_eval_monitor_telemetry.py
```

Zero network calls, zero API keys, zero wall-clock fields, zero RNG state.
Two consecutive builds are byte-identical.
