# Case Study 27 — JEPA World Models & Latent-Space Prediction: Collapse Guards, Distractor Factorization & EMA Ablation vs. Pixel Reconstruction

**Audience:** Principal AI Research Engineers, Embodied-AI & World-Model Leads, Evaluation Systems Architects  
**Author:** Jonathon Henderson, PhD (sanitized for portfolio publication)  
**Date:** 2026-12-18  
**Repo path:** `case-studies/case-study-27-jepa-world-model-latent-prediction-eval.md`  
**Artifact path:** `runs/jepa-world-model-eval/`

---

## Executive Summary

Joint-Embedding Predictive Architectures (**JEPA**) and latent world models (**I-JEPA**, **V-JEPA**, **V-JEPA 2**, **V-JEPA 2.1**, **LeWorldModel**) replace pixel-level reconstruction with prediction in an abstract representation space. In production evaluation, two claims are repeated loosely without controlled measurement: (1) that latent prediction always beats pixel reconstruction under distractor noise, and (2) that dropping reconstruction automatically prevents background leakage.

To pressure-test those claims deterministically offline (`seed=20261218`, `n=720` train / `n=360` test transitions, matched `64 → 32 (tanh) → 16` encoder across all five models, pure NumPy, `raw_sha256: 802060cbbd5c`), this study pairs a verified **2021–2026 arXiv literature synthesis** (13 primary papers) with a controlled **5-model × 4-sweep offline benchmark** measuring linear-probe accuracy (95% Wilson CI), RankMe effective rank, VICReg variance/covariance collapse diagnostics, causal vs. distractor ridge decoding `R²`, EMA momentum ablation, and analytical FLOPs.

**Key measured findings:**

1. **Collapse is silent under standardized probes:** Naive JEPA (`no VICReg, no EMA`) triggers the collapse gate in **6/6** i.i.d. noise conditions — `var_std_mean` drops from `1.0917` to **`0.0155`** at `σ=1.0` (`0.001` at `σ=1.5`, `0.000` at `σ=2.0`) and `RankMe` falls from **`15.83` → `5.88`** — yet a z-scored linear probe still reports **`52.5%`** at `σ=0.5` (`39×` scale collapse hidden by standardization).
2. **Without VICReg, scale drifts unboundedly:** EMA-only JEPA (`jepa_no_reg_ema`) avoids constant collapse (`RankMe 11.0–15.0`) but drifts `var_std_mean` monotonically from **`0.751` → `2.110`** as noise rises, whereas `JEPA + VICReg + EMA` holds `var_std_mean` tightly in **`1.028–1.092`** around `γ = 1.0`.
3. **Without EMA, heavy spatial occlusion destabilizes online self-prediction:** At `55%` context masking (`σ=1.0`), `JEPA + VICReg + EMA` holds **`55.83%`** vs. **`27.50%`** without EMA (**`+28.33 pp`** stability gain; **`+33.9 pp`** at `40%` occlusion).
4. **Honest trade-off — i.i.d. noise vs. correlated background clutter:** Under **zero-mean i.i.d. distractors (`ρ=0.0`)**, pixel reconstruction *matches or beats* JEPA (`79.4%` vs. `74.7%` at `σ=1.0`), because pixel MSE is Bayes-unbiased on zero-mean unpredictable noise while isotropic VICReg allocates excess latent capacity (`d_z=16 > d_causal=6`) to noise. Under **temporally correlated irrelevant clutter (`AR(1) ρ=0.90`)**, pixel reconstruction collapses sharply: at `σ=1.5`, `pixel_recon` drops to **`23.33%`** (`causal R² = 0.06`, `distractor R² = 0.24`), vs. **`33.06%`** (`+9.73 pp`) for `JEPA + VICReg + EMA` and **`47.50%`** (`+24.17 pp`) for `JEPA + VICReg (no EMA)`. Crucially, **all JEPA variants still leak `distractor R² ≈ 0.18–0.22`** — empirically mirroring **CF-JEPA** (`arXiv:2610.00727v1`, Sep 2026).
5. **Compute accounting (head vs. total FLOPs):** The JEPA latent predictor head requires **`2,048` forward FLOPs/sample** vs. **`5,120`** for the pixel decoder (**`0.4000×`**, 60% cheaper head). At this small `64→32→16` MLP scale, adding the EMA target-encoder forward pass lifts *total* forward FLOPs to **`12,288` vs. `10,240` (`+20.0%`)** — disclosing transparently that total-FLOPs savings only dominate when observation dimension `d_obs >> d_latent` (e.g., high-resolution video patches).

---

## 1. Verified Literature Synthesis (2021–2026 arXiv Corpus)

Every citation below was verified directly against `export.arxiv.org` metadata during this study. No unverified papers, synthetic numbers, or inferred claims are included. Because this repository enforces relative-only markdown links in case studies, arXiv identifiers are listed as plain text rather than external hyperlinks.

| Year / Date | Work & Exact Authors | arXiv ID | Core Mechanism & Verified Reported Metric |
|---|---|---|---|
| **2021-05-11** | **VICReg** — Adrien Bardes, Jean Ponce, Yann LeCun | `arXiv:2105.04906v3` | Explicit Variance-Invariance-Covariance regularization prevents trivial constant collapse by penalizing per-dimension std below `γ` and off-diagonal embedding covariances. |
| **2022-10-05** | **RankMe** — Quentin Garrido, Randall Balestriero, Laurent Najman, Yann LeCun | `arXiv:2210.02885v3` | Label-free effective-rank diagnostic `exp(H(p))` over normalized singular values of embeddings; predicts downstream JE-SSL quality without labels or hyperparameters. |
| **2023-01-19** | **I-JEPA** — Mahmoud Assran, Quentin Duval, Ishan Misra, Piotr Bojanowski, Pascal Vincent, Michael Rabbat, Yann LeCun, Nicolas Ballas | `arXiv:2301.08243v3` | Non-generative image SSL: predicts latent representations of masked target blocks from a single context block via EMA target encoder; ViT-Huge/14 trained on ImageNet in `<72 h` on `16` A100 GPUs. |
| **2023-03-01** | **VICReg Information-Theoretic** — Ravid Shwartz-Ziv, Randall Balestriero, Kenji Kawaguchi, Tim G. J. Rudner, Yann LeCun | `arXiv:2303.00633v4` | Relates deterministic-network VICReg optimization to mutual-information bounds and derives downstream generalization guarantees. |
| **2024-02-15** | **V-JEPA** — Adrien Bardes, Quentin Garrido, Jean Ponce, Xinlei Chen, Michael Rabbat, Yann LeCun, Mahmoud Assran, Nicolas Ballas | `arXiv:2404.08471v1` | Pure video feature prediction on `2M` public videos (no text, negatives, or pixel reconstruction); frozen ViT-H/16 achieves `81.9%` Kinetics-400, `72.2%` SSv2, `77.9%` ImageNet-1K. |
| **2024-11-07** | **DINO-WM** — Gaoyue Zhou, Hengkai Pan, Yann LeCun, Lerrel Pinto | `arXiv:2411.04983v2` | Offline world models over pre-trained visual features enabling zero-shot test-time trajectory planning without online policy training. |
| **2025-06-11** | **V-JEPA 2** — Mido Assran, Adrien Bardes, David Fan, Quentin Garrido, Russell Howes, et al. (incl. Yann LeCun, Michael Rabbat, Nicolas Ballas) | `arXiv:2506.09985v1` | Pre-trained on `>1M` hours of internet video: `77.3` top-1 SSv2, `39.7` R@5 EPIC-KITCHENS-100; 8B LLM-aligned hits `84.0` PerceptionTest & `76.9` TempCompass; **V-JEPA 2-AC** post-trained on `<62 h` unlabeled DROID robot videos for zero-shot Franka pick-and-place. |
| **2026-03-13** | **LeWorldModel (LeWM)** — Lucas Maes, Quentin Le Lidec, Damien Scieur, Yann LeCun, Randall Balestriero | `arXiv:2603.19312v3` | First end-to-end JEPA world model from raw pixels using 2 loss terms (prediction + SIGReg isotropic Gaussian regularizer; hyperparams `6 → 1`); `~15M` params, plans up to `48×` faster than foundation-model world models. |
| **2026-03-15** | **V-JEPA 2.1** — Lorenzo Mur-Labadia, Matthew Muckley, Amir Bar, Mido Assran, Koustuv Sinha, Mike Rabbat, Yann LeCun, Nicolas Ballas, Adrien Bardes | `arXiv:2603.14482v3` | Dense predictive loss (visible + masked tokens), deep intermediate self-supervision, multi-modal tokenizers; `7.71` mAP Ego4D, `40.8` R@5 EPIC-KITCHENS, `+20 pts` real-robot grasping over V-JEPA 2-AC, `5.687` ATE TartanDrive, `0.307` RMSE NYUv2 linear probe, `77.7` SSv2. |
| **2026-07-29** | **Temporally Centered SIGReg** — Chang Liu, Fei Suo, Yanzhou Jin, Zeyu Ping, Yusuke Iwasawa, Yutaka Matsuo, Yaonan Zhu | `arXiv:2607.26924v3` | Diagnoses Raw LeWM's variance-allocation bias toward persistent features; applying SIGReg to temporally centered residuals lifts LIBERO mean success **`63.6% → 83.8%`** (`1.66×` on Goal suite). |
| **2026-09-30** | **JEPA-TTT** — Zheyuan Zhang, Suyu Ye, Nakul Agarwal, Hossein Nourkhiz Mahjoub, Ehsan Moradi Pari, Daniel Khashabi, Tianmin Shu, Vaishnav Tadiparthi | `arXiv:2610.00722v2` | Persistent test-time training of the latent dynamics predictor via dense replay under dynamics shifts; **`+153%`** best held-out planning score over frozen JEPA world model and **`83%`** lower autoregressive latent prediction error across 8 shifts. |
| **2026-09-30** | **CF-JEPA** — Morgan Byrd, Robert Wright, Sehoon Ha | `arXiv:2610.00727v1` | Shows JEPA world models still suffer distractor sensitivity and latent collapse; splits latent space into controllable vs. uncontrollable subspaces to isolate background distractors. |
| **2026-12-11** | **Topology Governs Steerability (V-JEPA 2)** — Vishal Das, Vivek Khetan | `arXiv:2612.18975v1` | Studies frozen V-JEPA 2 on synthetic single-disk physics videos, showing linear decodability of physical variables does not automatically guarantee causal steerability. |

---

## 2. Experimental Design & Anti-Leakage Controls

All training, probing, diagnostics, and charting run offline in [`eval_jepa_world_model.py`](../runs/jepa-world-model-eval/eval_jepa_world_model.py) using pure NumPy (`float64`) with fixed seed `20261218` and analytical backpropagation verified by finite-difference gradient checks in [`test_jepa_world_model.py`](../runs/jepa-world-model-eval/test_jepa_world_model.py).

- **Synthetic Physical-Dynamics Testbed:**
  - Observation space: `8 × 8` patch (`d_obs = 64`).
  - Strictly orthogonal subspace split (`P_causal^T P_dist = 0`, verified in pytest): `d_causal = 6` true physical state coordinates evolving via `6` distinct Givens-rotation dynamical modes (`s_{t+1} = 0.94 R_k s_t + σ_dyn η`, `σ_dyn = 0.06`), plus `d_dist = 32` uncontrollable background distractor coordinates evolving as AR(1) `d_{t+1} = ρ d_t + sqrt(1 - ρ²) ε`.
  - Context frame masking: contiguous `2 × 2` spatial block occlusion applied to `x_t` (mimicking I-JEPA / V-JEPA block masking); future frame `x_{t+1}` remains unmasked as target.
  - Sample size: `n_train = 720`, `n_test = 360`, balanced across `K = 6` modes (`chance = 16.67%`).
- **Matched-Capacity Models (`64 → 32 tanh → 16` encoder, `40` epochs, batch `72`, Adam `lr=0.018`):**
  1. `jepa_vicreg_ema`: latent predictor `16 → 32 → 16`, EMA target encoder (`m = 0.95`, stop-grad), VICReg variance hinge (`λ_var = 1.0`, `γ = 1.0`) + off-diagonal covariance penalty (`λ_cov = 0.25`).
  2. `jepa_no_ema_vicreg`: identical VICReg loss, but online target encoder without EMA or stop-grad.
  3. `jepa_no_reg_ema`: identical EMA target encoder, `λ_var = λ_cov = 0`.
  4. `jepa_naive_collapse`: online self-predictor with neither VICReg nor EMA (classic collapse negative control).
  5. `pixel_recon`: next-frame pixel decoder `16 → 32 → 64` predicting raw `x_{t+1}` under pixel MSE.
- **Metrics & Failure Gates:**
  - Closed-form ridge linear-probe accuracy (standardized on `Z_train`, 95% Wilson CI).
  - Ridge state-recovery `R²` on ground-truth causal future state `s_{t+1}` vs. distractor leakage `R²` on `d_{t+1}`.
  - **RankMe** effective rank (`exp(-∑ p_i log p_i)` over normalized SVD singular values) + `var_std_mean` + `var_hinge_loss` + `cov_offdiag_rms`.
  - Collapse gate: `collapsed = (RankMe < 2.5) OR (var_std_mean < 0.05)`.

---

## 3. Measured Benchmark Results

![CS 27 primary benchmark: IID noise accuracy, variance collapse diagnostic, correlated clutter sweep, and EMA momentum ablation](../runs/jepa-world-model-eval/chart_jepa_vs_recon.svg)

### 3.1 IID Stochastic Distractor Sweep (`ρ = 0.0`, `occ = 0.25`, `n_test = 360`)

| `σ_dist` | `JEPA+VICReg+EMA` Acc (`RankMe`, `std`) | `JEPA (no EMA)` Acc (`std`) | `JEPA (no VICReg)` Acc (`RankMe`, `std`) | `Naive JEPA` Acc (`RankMe`, `std`, Gate) | `Pixel Recon` Acc (`RankMe`, `std`) |
|---:|---|---|---|---|---|
| `0.00` | **96.4%** (`15.8`, `1.028`) | `92.5%` (`0.978`) | `96.9%` (`11.0`, `0.751`) | `48.1%` (`10.9`, `0.041`, **COLLAPSED**) | `96.7%` (`9.6`, `0.380`) |
| `0.25` | `92.5%` (`15.8`, `1.035`) | `90.0%` (`0.982`) | `95.3%` (`12.3`, `0.756`) | `48.6%` (`8.6`, `0.026`, **COLLAPSED**) | `95.6%` (`13.2`, `0.372`) |
| `0.50` | `88.9%` (`15.8`, `1.063`) | `89.4%` (`0.987`) | `91.7%` (`12.9`, `0.971`) | `52.5%` (`8.8`, `0.027`, **COLLAPSED**) | `91.7%` (`15.1`, `0.463`) |
| `1.00` | `74.7%` (`15.8`, `1.092`) | `73.9%` (`0.971`) | `77.8%` (`14.5`, `1.641`) | `29.4%` (`5.9`, `0.015`, **COLLAPSED**) | `79.4%` (`15.6`, `0.817`) |
| `1.50` | `57.5%` (`15.9`, `1.084`) | `34.7%` (`1.000`) | `53.9%` (`15.0`, `1.866`) | `31.4%` (`5.1`, `0.001`, **COLLAPSED**) | `64.4%` (`15.5`, `1.296`) |
| `2.00` | `41.7%` (`15.8`, `1.085`) | `24.2%` (`0.975`) | `37.2%` (`15.0`, `2.110`) | `24.7%` (`13.1`, `0.000`, **COLLAPSED**) | `41.7%` (`15.7`, `1.571`) |

**Diagnostic insight (mirrors CS 07's degenerate-metric discipline):** Across all `6/6` noise levels, `Naive JEPA` collapsed (`var_std_mean` `0.041 → 0.000`), yet at `σ = 0.50` a standardized ridge probe still read `52.5%` because z-scoring re-inflated near-zero residuals. Evaluating linear probes *without* checking `var_std_mean` and `RankMe` hides severe representation collapse.

### 3.2 Temporally Correlated Background Clutter (`AR(1) ρ = 0.90`, `occ = 0.25`)

| `σ_dist` | `JEPA+VICReg+EMA` Acc (`cR²` / `dR²`) | `JEPA (no EMA)` Acc (`cR²` / `dR²`) | `JEPA (no VICReg)` Acc (`cR²` / `dR²`) | `Naive JEPA` Acc (`cR²` / `dR²`) | `Pixel Recon` Acc (`cR²` / `dR²`) |
|---:|---|---|---|---|---|
| `0.00` | `96.4%` (`0.90` / `0.00`) | `92.5%` (`0.81` / `0.00`) | `96.9%` (`0.93` / `0.00`) | `48.1%` (`0.19` / `0.00`) | `96.7%` (`0.94` / `0.00`) |
| `0.50` | `83.3%` (`0.68` / `0.16`) | `85.8%` (`0.73` / `0.10`) | `81.7%` (`0.63` / `0.13`) | `45.8%` (`0.25` / `0.07`) | `87.5%` (`0.80` / `0.21`) |
| `1.00` | `53.1%` (`0.36` / `0.20`) | `65.0%` (`0.51` / `0.18`) | `41.9%` (`0.23` / `0.18`) | `39.2%` (`0.20` / `0.13`) | `56.7%` (`0.51` / `0.23`) |
| `1.50` | **`33.1%`** (`0.15` / `0.21`) | **`47.5%`** (`0.36` / `0.21`) | `37.2%` (`0.17` / `0.19`) | `34.7%` (`0.11` / `0.17`) | **`23.3%`** (`0.06` / `0.24`) |
| `2.00` | **`29.4%`** (`0.13` / `0.21`) | **`31.1%`** (`0.14` / `0.22`) | `30.0%` (`0.09` / `0.20`) | `32.2%` (`0.07` / `0.18`) | **`19.2%`** (`0.00` / `0.23`) |

At high correlated background clutter (`σ = 1.50–2.00`), pixel reconstruction's causal state decodability collapses to **`0.06 → 0.00`** (accuracy `23.3% → 19.2%`, near the `16.7%` chance floor) while spending `dR² = 0.23–0.24` on the 32D clutter subspace. Every JEPA variant retains higher causal signal (`+9.73 pp` for `JEPA+VICReg+EMA`, `+24.17 pp` for `JEPA+VICReg no-EMA` at `σ=1.50`) — yet **also leaks `dR² = 0.18–0.22`**, validating **CF-JEPA**'s (`arXiv:2610.00727v1`) thesis that eliminating pixel MSE alone is insufficient without explicit controllability factorization.

### 3.3 Partial Spatial Occlusion Robustness & Forward FLOPs Breakdown

![CS 27 secondary benchmark: partial spatial occlusion sweep and analytical forward FLOPs breakdown](../runs/jepa-world-model-eval/chart_occlusion_and_flops.svg)

| Occlusion (`σ=1.0`, `ρ=0.0`) | `JEPA+VICReg+EMA` | `JEPA (no EMA)` | `JEPA (no VICReg)` | `Naive JEPA` | `Pixel Recon` |
|---:|---:|---:|---:|---:|---:|
| `0%` | `86.1%` | **`96.9%`** | `90.3%` | `51.9%` | `88.6%` |
| `20%` | `80.8%` | `76.1%` | `82.2%` | `35.8%` | `79.4%` |
| `40%` | **`69.7%`** | `35.8%` | `70.0%` | `38.1%` | `72.2%` |
| `55%` | **`55.8%`** | **`27.5%`** | `59.4%` | `27.8%` | `61.7%` |

Online self-prediction without EMA (`jepa_no_ema_vicreg`) actually leads at `0%` occlusion (`96.9%`), but **drops `-69.4 pp`** when half the context frame is masked (`96.9% → 27.5%`), whereas EMA target stabilization keeps degradation smooth (**`+28.33 pp`** advantage at `55%` masking).

### 3.4 EMA Momentum Ablation (`JEPA + VICReg + EMA`, `σ=1.0`, `occ=0.25`, `ρ=0.0`)

| EMA `m` | Linear-Probe Acc | 95% Wilson CI | Causal `R²` | `RankMe` | `var_std_mean` | `cov_offdiag_rms` | One-Step Cosine Sim |
|---:|---:|---|---:|---:|---:|---:|---:|
| `0.000` | `77.50%` | `[0.7291, 0.8151]` | `0.615` | `15.81` | `1.085` | `0.087` | `0.291` |
| `0.500` | `72.78%` | `[0.6796, 0.7712]` | `0.583` | `15.87` | `1.107` | `0.076` | `0.252` |
| `0.850` | `76.11%` | `[0.7145, 0.8023]` | `0.581` | `15.79` | `1.092` | `0.091` | `0.261` |
| `0.950` | `74.72%` | `[0.6999, 0.7893]` | **`0.623`** | `15.83` | `1.092` | `0.082` | `0.266` |
| `0.990` | `70.83%` | `[0.6594, 0.7529]` | `0.570` | `15.86` | `1.069` | `0.071` | `0.213` |
| `0.999` | `62.22%` | `[0.5711, 0.6708]` | `0.454` | `15.86` | `1.065` | `0.072` | `0.126` |
| `1.000` | **`60.00%`** | `[0.5486, 0.6493]` | **`0.426`** | `15.83` | `1.076` | `0.077` | **`0.021`** |

Freezing the target encoder (`m = 1.000`) collapses one-step latent cosine alignment **`12.7×`** (`0.266 → 0.021`) and drops linear-probe accuracy **`-14.72 pp`** relative to `m = 0.950`, confirming that target-encoder tracking speed sets the trade-off between target stability and semantic richness.

---

## 4. Failure Modes & Production Eval Gate Takeaways

1. **Silent standardized-probe blind spot:** Always gate self-supervised embeddings on *both* raw scale (`var_std_mean >= 0.05`) and spectral diversity (`RankMe >= 2.5`) before trusting any z-scored linear probe.
2. **Over-broad isotropic regularization under noise:** Forcing `std ≈ 1.0` on all `16` dims when only `6` are causal forces excess dims to absorb input distractors — matching the variance-allocation bias identified in **Temporally Centered SIGReg** (`arXiv:2607.26924v3`).
3. **Correlated background leakage persists in JEPA:** Latent prediction beat pixel reconstruction by `+9.73 pp` to `+24.17 pp` at `ρ=0.90, σ=1.50`, but still leaked `dR² ≈ 0.21`. Embodied-AI world models operating in cluttered scenes require explicit controllability factorization (**CF-JEPA**, `arXiv:2610.00727v1`) or residual-centered regularization.
4. **Compute accounting honesty:** Report **head FLOPs** (`0.4000×`) *and* **total forward FLOPs including the EMA target encoder** (`1.20×` on this tiny MLP) separately so architecture claims do not hide target-branch compute.

---

## 5. What This Case Study Does NOT Claim

- **Toy linear-plus-tanh dynamics ≠ internet-scale video ViTs:** This benchmark isolates the mathematical interaction between EMA targets, VICReg regularization, stochastic vs. correlated distractors, and masking in a deterministic `64`-dim testbed. It does *not* claim to reproduce ViT-H/16 Kinetics-400 or Franka-arm grasping results from V-JEPA 2 / V-JEPA 2.1.
- **Linear decodability ≠ causal steerability:** Mirroring Das & Khetan (`arXiv:2612.18975v1`), ridge `R²` and linear-probe accuracy measure passive decodability, not closed-loop planning safety or counterfactual action accuracy.
- **Single fixed seed:** All tables report deterministic single-seed (`20261218`) measurements with exact SHA-256 reproduction; multi-seed variance sweeps are left as follow-on work.
- **Head FLOPs ≠ GPU wall-clock speedup:** Measured wall-clock times (`total_wall_ms`) cover CPU NumPy execution and are excluded from the deterministic SHA-256 digest.

---

## 6. Reproduce & Verify

```bash
cd runs/jepa-world-model-eval
python3 eval_jepa_world_model.py
pytest -q test_jepa_world_model.py
```

Raw outputs: [`results.json`](../runs/jepa-world-model-eval/results.json) (`raw_sha256: 802060cbbd5c`) · Charts: [`chart_jepa_vs_recon.svg`](../runs/jepa-world-model-eval/chart_jepa_vs_recon.svg) · [`chart_jepa_vs_recon.png`](../runs/jepa-world-model-eval/chart_jepa_vs_recon.png) · [`chart_occlusion_and_flops.svg`](../runs/jepa-world-model-eval/chart_occlusion_and_flops.svg) · [`chart_occlusion_and_flops.png`](../runs/jepa-world-model-eval/chart_occlusion_and_flops.png) · HTML Companion: [`site/jepa-world-model-latent-prediction-eval.html`](../site/jepa-world-model-latent-prediction-eval.html)

---

## Cross-Links & Traceability

- **Standalone Playbook Template:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Harness Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 4 — Pareto, Agentic & CUA](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
