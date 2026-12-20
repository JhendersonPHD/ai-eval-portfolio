# CS 12 Artifact — Identity Consistency & Temporal Drift Evaluation for Generative Video Pipelines

Offline, deterministic (seed `42`, `numpy` + stdlib, `$0` API spend, 100% synthetic SFW fixtures) evaluation harness covering concurrency race isolation, multi-frame embedding roster with decoy negative controls, hue-shift judge calibration, and 1px stereo parallax geometry verification.

## Reproduce

```bash
python3 runs/multimodal-temporal-qa/eval_video_qa.py
pytest runs/multimodal-temporal-qa/test_multimodal_temporal_qa.py -v
```

## Files

- `eval_video_qa.py` — TMP collision benchmark, 40-clip temporal QA + 3-decoy roster + hue-shift control, 1px vs 2px stereo parallax geometry gate.
- `results.json` — aggregate metrics, Wilson 95% CIs, and sanitized production calibration figures.
- `raw/clips.jsonl` — all 40 per-clip legacy vs calibrated verdicts and per-clip embedding/motion/color measurements.
- `test_multimodal_temporal_qa.py` — 4 pytest regression tests.
