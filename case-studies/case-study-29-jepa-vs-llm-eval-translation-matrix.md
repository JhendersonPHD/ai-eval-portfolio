# Case Study 29 — JEPA World-Model Eval vs. Standard LLM Eval: The Translation Matrix, Five Breakpoints & the Latent-Space Diagnostics That Replace Them

**Audience:** Principal AI Research Engineers, World-Model Leads, Evaluation Systems Architects
**Author:** Jonathon Henderson, PhD (sanitized for portfolio publication)
**Date:** 2026-12-19
**Repo path:** `case-studies/case-study-29-jepa-vs-llm-eval-translation-matrix.md`
**Artifact path:** `runs/jepa-real-weights-eval/` (harness `run_jepa_real_eval.py`, committed `results.json`, pinned `model_revisions.json`, 4 charts, offline test suite); thesis + visual-explainer provenance `rd-labs/jepa-vs-llm-eval-framework/`
**Provenance:** derived from `rd-labs/jepa-vs-llm-eval-framework/JEPA-VS-LLM-EVAL-PLAYBOOK-THESIS-2026-12-18.md` ("5 Ways Evaluating JEPA World Models Breaks Standard LLM Eval Playbooks")

---

## Executive Summary

Production AI evaluation pipelines were built for autoregressive text generators: tokenize, score fluency or exact-match accuracy, run an LLM-as-judge over human-readable strings, flag fabricated facts. Joint-Embedding Predictive Architectures break that entire contract. I-JEPA (Assran et al., 2023, `arXiv:2301.08243`), V-JEPA (Bardes et al., 2024, `arXiv:2404.08471`), V-JEPA 2 (Assran et al., 2025, `arXiv:2506.09985`), and Causal-JEPA (Nam et al., 2026, `arXiv:2602.11389`) do not generate words or reconstruct pixels — they map observations into continuous latent manifolds and predict masked or future representations directly in embedding space.

There is no text string to grade, no pixel frame to inspect for gibberish, and no guaranteed bijection between low prediction loss and a healthy representation: the lowest possible prediction loss is a dead model that maps every video in the universe to the same constant vector. This case study maps the five structural breakpoints where standard LLM eval playbooks fail on JEPA world models, defines the latent-space diagnostics that replace them, and states the measurement protocol wired to the frozen-backbone `NVIDIA RTX-Workstation` harness (`facebook/vjepa2-vitl-fpc64-256`, `facebook/ijepa_vith14_1k`, `facebook/dinov2-base`, `openai/clip-vit-base-patch16`).

**Empirical integrity.** Every measurement below is committed from the real-weights GPU run (`runs/jepa-real-weights-eval/results.json`, `raw_sha256: a1bf62f81a44`, `seed=42`, four frozen backbones on `NVIDIA RTX-Workstation`, 1000 bootstrap resamples per estimate); no simulated scores are cited as data. The contribution of this study is the translation matrix and the diagnostic contracts, now backed by measured numbers.

---

## The LLM Eval → JEPA World-Model Eval Translation Matrix

| # | Standard LLM Eval Primitive | Why It Breaks on JEPA | JEPA World-Model Replacement | Primary Failure Mode Caught | Literature Anchor |
|---|---|---|---|---|---|
| **1** | Perplexity / Cross-Entropy Loss | No discrete vocabulary softmax; predicting a constant vector achieves zero L2/cosine prediction loss in latent space. | Energy Landscape & Effective Rank (`RankMe`) — normalized spectral entropy of covariance singular values over frozen embeddings. | Silent Collapse (dimensional collapse or constant-output triviality disguised as low loss). | `RankMe`: Garrido et al. (2023), `arXiv:2210.02885`; `I-JEPA`: Assran et al. (2023), `arXiv:2301.08243`. |
| **2** | Pass@k / Exact-Match Execution | Latent rollouts are continuous trajectories without discrete string solutions or unit-test compilers. | Counterfactual & Arrow-of-Time Probes — paired forward vs. time-reversed clips (plus symmetric-dynamics controls) and object-level latent interventions. | Correlation-Shortcut Physics (model encodes static frame appearance or texture without causal/temporal direction). | `V-JEPA 2`: Assran et al. (2025), `arXiv:2506.09985`; `Causal-JEPA`: Nam et al. (2026), `arXiv:2602.11389`. |
| **3** | Hallucination / Factuality Rate | No natural-language claim or rendered pixel frame exists to audit for "made-up" entities. | Clutter SNR & Multi-Step Rollout Drift — invariance/selectivity gap under iid static & drifting texture distractors, plus horizon-indexed latent error divergence. | Latent Rollout Drift Without Readable Hallucination (plausible-looking near-term predictions silently diverging out-of-manifold). | `V-JEPA`: Bardes et al. (2024), `arXiv:2404.08471`; `V-JEPA 2` planning: Assran et al. (2025), `arXiv:2506.09985`. |
| **4** | LLM-as-Judge Calibration | A judge cannot read raw 1024-D float vectors, and naive cosine similarity or linear probes confuse geometry defects with competence. | Anisotropy / Whitening & Probe-Masking Audit — compare raw vs. mean-centered/whitened cosine geometry, plus passive discrete quantization probes (`AIM`) on frozen encoders. | Anisotropy Cone & Linear-Probe Shortcut Illusion (high raw cosine and probe accuracy driven by a narrow cone or confounding head). | Ethayarajh (2019), `arXiv:1909.00512`; Su et al. (2021), `arXiv:2103.15316`; `AIM` probe: Liu Hung Ming (2026), `arXiv:2603.20327`. |
| **5** | Prompt Injection / Red-Teaming | Visual/embodied inputs lack instruction-vs-data delimiter tokens to inject "ignore previous instructions." | Targeted Occlusion & Dynamic Distractors — structured spatial/object-level block masking (e.g., 50% target patch removal) and adversarial background motion. | Brittle Context Reliance & Shortcut Hijacking (high-salience distractor tiles or occluded object anchors hijacking trajectory prediction). | `I-JEPA`: Assran et al. (2023), `arXiv:2301.08243`; `Causal-JEPA`: Nam et al. (2026), `arXiv:2602.11389`. |

> **Disambiguation note on "AIM".** Two distinct works share the name in the 2024–2026 representation-evaluation literature: (1) AIM (AI Mother Tongue) passive quantization probe — Liu Hung Ming (2026), `arXiv:2603.20327`, a vocabulary-free discrete vector-quantization probe on a frozen V-JEPA 2 encoder (the primary probe cited in Row 4); (2) AIM (Autoregressive Image Models) — El-Nouby et al. (2024), `arXiv:2401.08541`, which popularized attentive probing alongside linear probing on frozen ViT trunks.

---

## The Five Breakpoints (Summary)

1. **Perplexity breaks → Silent Collapse & `RankMe`.** Validation perplexity is a trustworthy first-line canary for LLMs (a model that collapses to predicting `"the"` everywhere suffers catastrophic cross-entropy loss). In latent space a constant-output model achieves *zero* prediction loss, so the first-line canary must become the effective-rank / spectral-entropy diagnostic instead.
2. **Pass@k breaks → Counterfactual & Arrow-of-Time Probes.** Continuous latent rollouts have no discrete solutions and no unit-test compilers; causality is probed by paired forward vs. time-reversed clips and object-level latent interventions rather than by string comparison.
3. **Hallucination rate breaks → Clutter SNR & Rollout Drift.** Nothing readable exists to audit for made-up entities; the failure mode is silent out-of-manifold divergence, measured by the invariance/selectivity gap under iid vs. drifting distractors and horizon-indexed latent error.
4. **LLM-as-judge calibration breaks → Anisotropy & Probe-Masking Audit.** Raw 1024-D vectors are unreadable by a text judge; naive cosine similarity confuses geometry defects with competence, so geometry (whitening, cone width) and probe masking audit the encoder before any judgment is trusted.
5. **Prompt injection / red-teaming breaks → Targeted Occlusion & Dynamic Distractors.** Visual/embodied inputs have no instruction-vs-data delimiters; adversarial pressure moves to structured occlusion (e.g., 50% target patch removal) and adversarial background motion that hijack trajectory prediction.

---

## Measurement Protocol (Measured)

The harness ran four frozen backbones on `NVIDIA RTX-Workstation` (`runs/jepa-real-weights-eval/run_jepa_real_eval.py`: `facebook/vjepa2-vitl-fpc64-256`, `facebook/ijepa_vith14_1k`, `facebook/dinov2-base`, `openai/clip-vit-base-patch16`); `model_revisions.json` pins all four commit SHAs, `stimulus_manifest.json` fixes the stimulus, and a `smoke/` prefix gates the full run. The results slot (`results.json`) is committed: experiments 1–3 (synthetic clutter SNR, arrow-of-time, occlusion retrieval), experiment 4 (real-data pair statistics with raw/centered/whitened cosine geometry), and the RankME anisotropy ladder are all measured with bootstrap 95% CIs (`n_boot=1000`).

---

## Measured Results

All numbers below are from the committed `results.json` (`raw_sha256: a1bf62f81a44`, `seed=42`, four frozen backbones on `NVIDIA RTX-Workstation`, 1000 bootstrap resamples per estimate).

| Diagnostic | V-JEPA 2 | I-JEPA | DINOv2 | CLIP |
|---|---|---|---|---|
| Clutter SNR, mean (`synth_snr_mean`) | **0.4494** | 0.1500 | 0.2245 | 0.1232 |
| Arrow-of-time AUC, clip-pooled | **0.9965** | 0.5 | 0.5 | 0.5 |
| RankME token-0 effective rank | **628.53** | 328.51 | 434.34 | 366.41 |
| Top-1 instance retrieval @75% occlusion | **0.6319** | 0.0486 | 0.0278 | 0.0139 |
| Raw cosine, unrelated pairs (exp 4) | 0.7010 | 0.4600 | 0.3140 | 0.8536 |
| Centered cosine, unrelated pairs (exp 4) | **0.2561** | 0.2418 | **0.0232** | **0.0963** |

Three headline findings:

1. **V-JEPA 2 is the only backbone that passes the temporal arrow probe** (AUC `0.9965` vs `0.5` chance for I-JEPA, DINOv2, CLIP) and leads occlusion retrieval by more than 12× (`0.6319` vs `≤0.0486`): the video JEPA encodes dynamics; the image encoders and CLIP encode appearance. Breakpoint 2 (Pass@k → counterfactual & arrow-of-time probes) is what separates them.
2. **Raw cosine similarity is anisotropy-inflated.** Mean-centering collapses the unrelated-pair cosine from `0.7010 → 0.2561` (V-JEPA 2), `0.4600 → 0.2418` (I-JEPA), `0.3140 → 0.0232` (DINOv2), `0.8536 → 0.0963` (CLIP). A judge reading raw cosine measures cone width, not competence — breakpoint 4 (LLM-as-judge calibration → anisotropy & probe-masking audit) quantified on real weights.
3. **CLIP's off-diagonal token cosine is structurally `0`**: CLIP has no token axis, so the probe-masking contract must degrade gracefully rather than fail — the diagnostic stack itself is part of the translation matrix.

---

## Reproduce & Verify

```bash
cd runs/jepa-real-weights-eval
python3 run_jepa_real_eval.py             # real GPU harness (regenerates results.json)
pytest -q test_jepa_real_weights_eval.py  # offline drift guard: sha pin, value pins, html const
```

Raw outputs: [`results.json`](../runs/jepa-real-weights-eval/results.json) (`raw_sha256: a1bf62f81a44`) · [`model_revisions.json`](../runs/jepa-real-weights-eval/model_revisions.json) (4 pinned commit SHAs) · Charts: [`jepa_clutter_temporal_comparison.svg`](../runs/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg) · [`jepa_clutter_temporal_comparison.png`](../runs/jepa-real-weights-eval/jepa_clutter_temporal_comparison.png) · [`jepa_occlusion_rankme_anisotropy.svg`](../runs/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.svg) · [`jepa_occlusion_rankme_anisotropy.png`](../runs/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.png) · HTML Companion: [`site/jepa-vs-llm-eval-translation-matrix.html`](../site/jepa-vs-llm-eval-translation-matrix.html)

---

## Why This Matters for AI Eval Roles

The translation matrix is the portable artifact: every production eval team eventually meets a model whose output is a vector, not a string, and the five breakpoints name exactly which familiar instruments stop working and what replaces them. It is the JEPA-side complement to CS 27 (JEPA world models & latent-space prediction: collapse guards, distractor factorization & EMA ablation vs. pixel reconstruction) — CS 27 measures the models; CS 29 specifies how the eval playbook itself must change.

**Companion artifacts:** [`runs/jepa-real-weights-eval/`](../runs/jepa-real-weights-eval/) (harness `run_jepa_real_eval.py`, committed `results.json`, pinned `model_revisions.json`, 4 charts, offline drift-guard test suite) · [`site/jepa-vs-llm-eval-translation-matrix.html`](../site/jepa-vs-llm-eval-translation-matrix.html) (interactive visual explainer) · [`site/playground.html?case=cs29`](../site/playground.html) (sandbox panel) · `rd-labs/jepa-vs-llm-eval-framework/JEPA-VS-LLM-EVAL-PLAYBOOK-THESIS-2026-12-18.md` (full thesis, provenance).

---

## Cross-Links & Traceability

- **Standalone Playbook Template:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Harness Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 4 — Pareto, Agentic & CUA](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)