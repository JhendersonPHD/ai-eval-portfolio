# text-judge-consistency — local Qwen3.8 5-rubric inter-run consistency

**Date:** 2026-10-09 · **Endpoint:** local OpenAI-compatible server (`:8082/v1/chat/completions`) · **Model:** Qwen3.8 (local open-weights deployment) · **Temperature:** 0.2

- Corpus: 50 short character descriptions (10 characters × 5 variants: 3 verbatim + 2 paraphrase)
- Harness: `judge_run.py` — 150 judge calls (3 runs × 50 items, threaded 4-way); loose/strict/hosted variants in `judge_run_loose.py`, `judge_hosted_loose.py`, `judge_hosted_strict.py`
- Results: `results.json` (+ `results_loose.json`, `results_hosted_loose.json`, `results_hosted_strict.json`)
- Robustness: `robustness.py`, `sensitivity.py`, `compute_matrix.py`, `ROBUSTNESS.txt`
- Writeups: `REPORT.md`, `HIRING-MANAGER-WRITEUP.md`, `DEEPENING.md`

Schema-checked by `scripts/validate_eval_runs.py` (wave 283): non-empty
IDs, numeric bounds, README presence.
