# judge-consistency — 3-run × 12-video judge stability gate

**Date:** 2026-10-05 · **Status:** complete (3 runs × 12 videos × 5 questions, 0 errors)
**Model under test:** `qwen3-vl-8b-abliterated` · 12 videos (A1–A4, B1–B4, C1–C4), 3 frames/video (0/15/30s, base64 data URLs)

- Harness: `judge_run.py` (+ `metrics.py`, `discrimination_check.py`)
- Results: `results.json` — per-video judge agreement across the 3 runs
- Findings: `findings.md`

Schema-checked by `scripts/validate_eval_runs.py` (wave 283): non-empty
IDs, numeric bounds, README presence.
