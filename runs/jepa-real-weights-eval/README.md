# CS 29 — JEPA vs LLM Eval Translation Matrix: Latent-Space Diagnostics & the Real-Weights Harness

Offline, deterministic torch/HF benchmark (`seed=42`, `raw_sha256: 17076115f522`)
comparing four frozen real-weights encoders on a translation-matrix eval that maps each
model's latent space onto LLM-eval observables:

- `vjepa2` — `facebook/vjepa2-vitl-fpc64-256` (`b3c1679b`), video JEPA, 256px.
- `ijepa` — `facebook/ijepa_vith14_1k` (`f157467e`), image JEPA, 224px.
- `dinov2` — `facebook/dinov2-base` (`f9e44c81`), self-supervised ViT, 224px.
- `clip` — `openai/clip-vit-base-patch16` (`57c21647`), contrastive ViT, 224px.

Headline observables: `synth_snr_mean` (clutter-vs-structure SNR under synthetic temporal
occlusion, levels `0/25/50/75`), `arrow_auc_clip_pooled` (temporal-arrow-of-time AUC),
`rankme_token_0_full_sample` (representational anisotropy, RankME), `top1_instance_75`
(instance retrieval at 75% occlusion), and `offdiag_cos_clip_0` (structural: CLIP has no
token axis). Experiment 4 adds real-data pair statistics: `raw_cos_unrelated` vs
`centered_cos_unrelated` — the anisotropy gap that raw cosine similarity hides
(vjepa2 `0.7010 -> 0.2561`, dinov2 `0.3140 -> 0.0232`, clip `0.8536 -> 0.0963`).

## Reproduce

```bash
python3 run_jepa_real_eval.py
pytest -q test_jepa_real_weights_eval.py
```

## Artifacts

- `results.json` — committed measurements (`raw_sha256: 17076115f522`, all four models,
  experiments 1-4 with bootstrap CIs).
- `model_revisions.json` — pinned HF commit SHAs for every encoder.
- `jepa_clutter_temporal_comparison.svg` / `.png` — clutter-vs-structure SNR and
  temporal-arrow AUC by model and occlusion level.
- `jepa_occlusion_rankme_anisotropy.svg` / `.png` — RankME anisotropy and instance
  retrieval under occlusion; raw-vs-centered cosine gap.

Case study: [`case-studies/case-study-29-jepa-vs-llm-eval-translation-matrix.md`](../../case-studies/case-study-29-jepa-vs-llm-eval-translation-matrix.md) ·
HTML companion: [`site/jepa-vs-llm-eval-translation-matrix.html`](../../site/jepa-vs-llm-eval-translation-matrix.html)
