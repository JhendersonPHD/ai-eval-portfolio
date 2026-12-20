# CS 27 — JEPA World-Model Latent Prediction vs. Pixel Reconstruction Eval

Offline, CPU-only, deterministic NumPy benchmark (`seed=20261218`) comparing
five matched-encoder self-supervised world-model objectives on a controlled
synthetic visual-dynamics testbed (`8×8` frames, `6D` causal state, `32D`
orthogonal background distractor subspace, `6` dynamical modes, `n=720` train /
`n=360` test):

1. `jepa_vicreg_ema` — Latent-space EMA target predictor + VICReg variance-covariance guard.
2. `jepa_no_ema_vicreg` — Latent-space online self-predictor with VICReg (no EMA / stop-grad).
3. `jepa_no_reg_ema` — Latent-space EMA target predictor without VICReg.
4. `jepa_naive_collapse` — Online self-predictor with neither VICReg nor EMA (collapse negative control).
5. `pixel_recon` — Next-frame pixel reconstruction autoencoder baseline.

## Reproduce

```bash
python3 eval_jepa_world_model.py
pytest -q test_jepa_world_model.py
```

## Artifacts

- `eval_jepa_world_model.py` — Benchmark harness, analytical backprop, metrics, and chart generator.
- `results.json` — Raw measured sweep outputs (`iid_noise_sweep`, `correlated_sweep`, `occ_sweep`, `ema_ablation`, `headline`, and `raw_sha256`).
- `chart_jepa_vs_recon.svg` / `chart_jepa_vs_recon.png` — 4-panel primary benchmark figure.
- `chart_occlusion_and_flops.svg` / `chart_occlusion_and_flops.png` — 2-panel occlusion robustness & FLOPs figure.
- `test_jepa_world_model.py` — Offline determinism, gradient-check, and metric-invariant tests.
