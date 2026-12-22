# Case Study 28 — Test-Time Compute Scaling: Best-of-N, Self-Consistency & Verifier Economics Under Calibration Noise

**Audience:** Principal AI Research Engineers, Inference-Scaling & Reasoning Leads, Evaluation Systems Architects  
**Author:** Jonathon Henderson, PhD (sanitized for portfolio publication)  
**Date:** 2026-12-18  
**Repo path:** `case-studies/case-study-28-test-time-compute-verifier-eval.md`  
**Artifact path:** `runs/test-time-compute-eval/`

---

## Executive Summary

Test-time compute scaling — sample more, vote, or rank with a verifier — is the dominant inference-side lever for reasoning models, but three claims are repeated loosely without controlled measurement: (1) that majority-vote self-consistency captures most of the available headroom, (2) that more samples monotonically help, and (3) that a noisy verifier is "better than nothing."

To pressure-test those claims deterministically offline (`seed=20261218`, `600` synthetic reasoning problems, `5` strategies × budgets `N=1..64` × verifier calibration noise `σ_v ∈ {0, 0.25, 0.5, 1.0, 2.0}`, pure NumPy, `raw_sha256: c794145f341b`), this study pairs a verified **2022–2026 arXiv literature synthesis** (9 primary papers) with a controlled **5-strategy budget-sweep benchmark** measuring accuracy (95% Wilson CI), easy/hard regime splits, verifier ranking AUC and ECE, iso-compute cost accounting, and a hybrid filter-then-vote strategy.

**Key measured findings:**

1. **Verifier-ranked Best-of-N dominates plurality voting at every budget:** at `N=64`, verifier rerank reaches **`84.17%`** vs **`43.83%`** pass@1 (**`+40.34 pp`**, capturing **`72.0%`** of the oracle headroom to `99.83%`), while self-consistency voting reaches only **`52.00%`** (**`+8.17 pp`**). The reranker beats voting at all `7` budgets (strictly for `N ≥ 2`; already **`57.00%` vs `43.83%`** at `N=2`) for **+14.4%** compute (`73.6` vs `64.0` cost units).
2. **The hard regime flips voting into a loser (negative result):** on hard problems (`p ~ U(0.05, 0.35)`), plurality voting collapses to **`4.00%`** — *below* the **`14.33%`** pass@1 baseline — because correlated trap answers become the mode; the same problems reach **`69.67%`** under verifier rerank (**`+55.34 pp`** over hard pass@1). On easy problems voting reaches `100.00%`. Aggregate-only reporting hides the inversion.
3. **Voting is non-monotone in N:** majority vote peaks at `N=16` (**`54.67%`**) then *declines* to **`52.00%`** at `N=64`, while oracle and verifier rerank rise monotonically (`43.83% → 99.83%` and `43.83% → 84.17%`). "Sample more" is not a monotone lever for plurality aggregation when error mass is correlated.
4. **Verifier economics are noise-bounded but never invert in-range:** pooled ranking AUC degrades `1.0 → 0.9689 → 0.8305 → 0.6858 → 0.5971` as `σ_v: 0 → 2`, and verifier-BoN accuracy at `N=64` degrades `99.83% → 59.83%`. Even at `σ_v=2` (AUC `0.5971`, near-random ranking) rerank still beats voting **`59.83%` vs `52.00%`** — but the margin shrinks from **`+47.83 pp`** to **`+7.83 pp`**. ECE explodes to **`1.4768`** at `σ_v=2` (scores are unbounded, not probabilities): gate the verifier on AUC, not ECE.
5. **Iso-compute frontier favors rerank at every affordable budget:** at equal cost `B=16` units, verifier BoN (`N=13`) hits **`76.67%`** vs majority vote (`N=16`) **`54.67%`** (**`+22.00 pp`**); at `B=64`, **`83.83%`** (`N=55`) vs **`52.00%`** (`N=64`); at `B=256` both cap at `N_MAX=64` and the reranker still leads `84.17%` vs `52.00%`. The hybrid filter-then-vote is **dominated by direct rerank at every budget** at base noise (`68.83%` vs `84.17%` at `N=64`): the top-`⌈N/2⌉` filter discards low-ranked correct candidates and the vote re-admits survivor-set plurality fragility (hard `37.67%` vs `69.67%`).

---

## 1. Verified Literature Synthesis (2022–2026 arXiv Corpus)

Every citation below was verified directly against `export.arxiv.org` metadata during this study. No unverified papers, synthetic numbers, or inferred claims are included. Because this repository enforces relative-only markdown links in case studies, arXiv identifiers are listed as plain text rather than external hyperlinks.

| Year / Date | Work & Exact Authors | arXiv ID | Core Mechanism & Verified Reported Metric |
|---|---|---|---|
| **2022-03-21** | **Self-Consistency** — Xuezhi Wang, Jason Wei, Dale Schuurmans, Quoc V. Le, Ed Chi, Sharan Narang, Aakanksha Chowdhery, Denny Zhou | `arXiv:2203.11171v4` | Samples diverse chain-of-thought paths and marginalizes by majority vote; `+17.9` pp absolute on GSM8K with PaLM-540B over greedy decoding. The baseline this study calls `majority_vote`. |
| **2022-11-25** | **Process- vs Outcome-Based Feedback** — Jonathan Uesato, Nate Kushman, Ramana Kumar, Francis Song, et al. | `arXiv:2211.14275v1` | Compares feedback granularity for math word problems: process-based (step-level) feedback yields better supervision signals than outcome-only labels, motivating PRM-style verifiers. |
| **2023-05-31** | **Let's Verify Step by Step** — Hunter Lightman, Vineet Kosaraju, Yura Burda, Harri Edwards, et al. | `arXiv:2305.20050v1` | PRM800K process-supervision dataset; a step-level verifier trained on human step labels beats outcome supervision at best-of-N solution selection on MATH. Direct ancestor of the `best_of_n_verifier` strategy here. |
| **2023-12-14** | **Math-Shepherd** — Peiyi Wang, Lei Li, Zhihong Shao, et al. | `arXiv:2312.08935v3` | Builds PRM training data automatically by estimating each step's completion probability; removes the human step-label bottleneck while keeping verifier-guided selection gains. |
| **2024-07-31** | **Large Language Monkeys** — Bradley Brown, Jordan Juravsky, Ryan Ehrlich, Ronald Clark, Quoc V. Le, Christopher Ré, Azalia Mirhoseini | `arXiv:2407.21787v3` | Coverage scaling: accuracy grows with the number of sampled attempts across tasks (best-of-n, self-refinement); establishes sampling-budget scaling laws that this study's `N=1..64` sweep mirrors. |
| **2024-08-01** | **Inference Scaling Laws** — Yangzhen Wu, Zhiqing Sun, Shanda Li, Sean Welleck, Yiming Yang | `arXiv:2408.00724v3` | Compute-optimal inference across greedy, majority voting, best-of-n, weighted voting and tree search: smaller models with advanced strategies Pareto-dominate larger greedy models (Llemma-7B + tree search > Llemma-34B on MATH). |
| **2024-08-06** | **Scaling LLM Test-Time Compute Optimally Can Be More Effective than Scaling Model Parameters** — Charlie Snell, Jaehoon Lee, Kelvin Xu, Aviral Kumar | `arXiv:2408.03314v1` | Difficulty-adaptive test-time compute: verifier-guided search outperforms revision on harder problems; derive compute-optimal allocation `F(θ, N)` across model size and sample budget. Basis of this study's easy/hard regime split and iso-compute frontier. |
| **2025-04-17** | **Sleep-time Compute: Beyond Inference Scaling at Test-time** — Kevin Lin, Charlie Snell, Yu Wang, Charles Packer, Sarah Wooders, Ion Stoica, Joseph E. Gonzalez | `arXiv:2504.13171v1` | Amortizes computation before queries arrive: `~5×` less test-time compute for equal accuracy and up to `+13%`/`+18%` accuracy on Stateful GSM-Symbolic/AIME; `2.5×` lower average cost per query when amortized across related queries. |
| **2026-11-16** | **Optimistic Verifiers Get Hacked: Reward Hacking Under an Exact Process Oracle** — Arunkumar V, Manoranjan Gandhudi, Gangadharan G. R., Arun Prakash, S. Senthilkumar | `arXiv:2611.21538v1` | Degrades verifiers along seven axes and measures the resulting gap: optimistic verifiers get hacked by padding (proxy `0.940` while true faithfulness falls `0.731 → 0.667`); "noise dilutes" and ranking-preserving gaps do no harm — the empirical justification for sweeping `σ_v` while holding the signal term fixed. |

---

## 2. Experimental Design & Anti-Leakage Controls

All generation, scoring, aggregation, calibration metrics, and charting run offline in [`eval_test_time_compute.py`](../runs/test-time-compute-eval/eval_test_time_compute.py) using pure NumPy with fixed seed `20261218`; invariants are pinned in [`test_test_time_compute_eval.py`](../runs/test-time-compute-eval/test_test_time_compute_eval.py) (16 checks).

- **Synthetic Reasoning Testbed:**
  - `600` problems: `300` easy with correctness rate `p ~ U(0.60, 0.95)`, `300` hard with `p ~ U(0.05, 0.35)` (mirroring Snell et al.'s difficulty-dependent allocation claim).
  - Each problem emits `N_MAX = 64` candidate answers from a **3-way choice** `{gold, trap_A, trap_B}`; the two traps are *correlated* wrong modes (they share mass), which is what makes plurality voting fail on hard problems.
  - Each candidate carries a quality term `u ~ U(0, 1)` and a **fixed** noise draw `ε` per (problem, slot), so the `σ_v` sweep reuses the same underlying noise stream — noise level is isolated from noise realization.
  - Verifier score: `0.75 · 1[correct] + 0.25 · u + σ_v · ε` (signal `0.75`, quality `0.25`, noise scaled by `σ_v`).
- **Strategies (5):** `pass_at_1` (first candidate only), `majority_vote` (plurality over all N), `best_of_n_oracle` (any-correct ceiling), `best_of_n_verifier` (argmax of verifier score over all N), `verify_then_vote` (verifier filters to top `⌈N/2⌉`, then plurality vote — the Snell-style hybrid).
- **Sweeps:** budgets `N ∈ {1, 2, 4, 8, 16, 32, 64}` (nested prefixes of one candidate stream, verified in pytest); verifier noise `σ_v ∈ {0, 0.25, 0.5, 1.0, 2.0}` with base `σ_v = 0.5` for the budget sweep; iso-compute budgets `B ∈ {16, 64, 256}` units.
- **Cost model:** `C_GEN = 1.00` unit per sampled candidate; `C_VER = 0.15` unit per verifier score. Majority vote and oracle cost `N`; verifier strategies cost `N · 1.15`; iso-compute picks `N_used = min(64, ⌊B / per-candidate cost⌋)`.
- **Metrics & gates:** overall/easy/hard accuracy with 95% Wilson CIs; pooled verifier AUC (correct vs incorrect candidate ranking, all `38,400` (problem, slot) pairs per noise level); ECE over 10 equal-width score bins; deterministic `raw_sha256` digest over all measured sections (wall-clock excluded).

---

## 3. Measured Benchmark Results

![CS 28 primary benchmark: budget sweep, regime split, verifier noise sweep, and calibration curves](../runs/test-time-compute-eval/chart_ttc_scaling.svg)

### 3.1 Budget Sweep at Base Noise (`σ_v = 0.5`, `n = 600` problems)

| Strategy | `N=1` | `N=2` | `N=4` | `N=8` | `N=16` | `N=32` | `N=64` | Cost @`N=64` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `pass_at_1` | `43.83%` | `43.83%` | `43.83%` | `43.83%` | `43.83%` | `43.83%` | `43.83%` | `1.00` |
| `majority_vote` | `43.83%` | `43.83%` | `52.50%` | `53.67%` | **`54.67%`** | `53.50%` | `52.00%` | `64.0` |
| `best_of_n_oracle` | `43.83%` | `61.83%` | `76.50%` | `87.33%` | `95.50%` | `99.00%` | **`99.83%`** | `64.0` |
| `best_of_n_verifier` | `43.83%` | `57.00%` | `64.67%` | `72.50%` | `77.83%` | `83.50%` | **`84.17%`** | `73.6` |
| `verify_then_vote` | `43.83%` | `57.00%` | `64.67%` | `65.83%` | `69.00%` | `69.33%` | `68.83%` | `73.6` |

Wilson 95% CIs at `N=64`: `pass_at_1 [39.91, 47.83]` · `majority_vote [48.00, 55.97]` · `oracle [99.06, 99.97]` · `verifier [81.03, 86.87]` · `verify_then_vote [65.02, 72.41]` — the verifier-vs-vote gap (`84.17` vs `52.00`) is far outside both intervals.

![CS 28 secondary benchmark: iso-compute frontier and N=64 cost decomposition](../runs/test-time-compute-eval/chart_verifier_economics.svg)

### 3.2 Regime Split at `N=64` (the finding aggregate accuracy hides)

| Strategy | Easy (`p~U(0.60,0.95)`) | Hard (`p~U(0.05,0.35)`) | Hard − pass@1 hard |
|---|---:|---:|---:|
| `pass_at_1` | `73.33%` | `14.33%` | — |
| `majority_vote` | **`100.00%`** | **`4.00%`** | **`−10.33 pp`** |
| `best_of_n_oracle` | `100.00%` | `99.67%` | `+85.34 pp` |
| `best_of_n_verifier` | `98.67%` | **`69.67%`** | **`+55.34 pp`** |
| `verify_then_vote` | `100.00%` | `37.67%` | `+23.34 pp` |

Voting *overfits the traps* on hard problems: with `p ≤ 0.35`, gold wins fewer than half the slots while the two correlated traps split the remainder — plurality then elects a trap (`4.00%`), below single-sample accuracy (`14.33%`). The verifier rerank is immune because it ranks candidates by score, not by frequency.

### 3.3 Verifier Calibration Noise Sweep (`N=64`)

| `σ_v` | Verifier-BoN | Verify-Then-Vote | Majority vote (σ-free) | Pooled AUC | ECE (10 bins) |
|---:|---:|---:|---:|---:|---:|
| `0.00` | **`99.83%`** | `73.33%` | `52.00%` | **`1.0000`** | `0.1636` |
| `0.25` | `98.17%` | `73.50%` | `52.00%` | `0.9689` | `0.1112` |
| `0.50` | `84.17%` | `68.83%` | `52.00%` | `0.8305` | `0.2332` |
| `1.00` | `68.67%` | `60.67%` | `52.00%` | `0.6858` | `0.6776` |
| `2.00` | `59.83%` | `56.50%` | `52.00%` | `0.5971` | `1.4768` |

Hard-regime accuracy under noise: verifier-BoN `99.67% → 96.33% → 69.67% → 43.67% → 30.67%`; verify-then-vote `46.67% → 47.00% → 37.67% → 21.33% → 13.33%`. At `σ_v = 2` the verifier is nearly uninformative for ranking (AUC `0.5971`) yet rerank still edges out voting — consistent with `arXiv:2611.21538v1`'s "noise dilutes" phenotype, but the `+47.83 pp → +7.83 pp` margin collapse is the quantified cost of verifier quality. ECE exceeds `1` at `σ_v = 2` because scores are unbounded affine combinations, not trained probabilities: **AUC is the gating metric; ECE only diagnoses scale**.

### 3.4 Iso-Compute Frontier (equal total cost units)

| Budget `B` | Strategy | `N_used` | Cost | Accuracy | Easy | Hard |
|---:|---|---:|---:|---:|---:|---:|
| `16` | `pass_at_1` | `1` | `1.00` | `43.83%` | `73.33%` | `14.33%` |
| `16` | `majority_vote` | `16` | `16.00` | `54.67%` | `99.67%` | `9.67%` |
| `16` | `best_of_n_oracle` | `16` | `16.00` | `95.50%` | `100.00%` | `91.00%` |
| `16` | `best_of_n_verifier` | `13` | `14.95` | **`76.67%`** | `98.00%` | `55.33%` |
| `16` | `verify_then_vote` | `13` | `14.95` | `65.67%` | `99.33%` | `32.00%` |
| `64` | `majority_vote` | `64` | `64.00` | `52.00%` | `100.00%` | `4.00%` |
| `64` | `best_of_n_verifier` | `55` | `63.25` | **`83.83%`** | `99.00%` | `68.67%` |
| `64` | `verify_then_vote` | `55` | `63.25` | `69.00%` | `100.00%` | `38.00%` |
| `256` | `majority_vote` | `64` (capped) | `64.00` | `52.00%` | `100.00%` | `4.00%` |
| `256` | `best_of_n_verifier` | `64` (capped) | `73.60` | **`84.17%`** | `98.67%` | `69.67%` |

Verifier reranking wins the equal-cost comparison at **every** feasible budget; the `N_MAX = 64` cap makes the frontier flat beyond `B ≈ 74` units — past that point, additional budget should buy a *better verifier* (higher AUC), not more samples (the sleep-time/verifier-upgrade direction of `arXiv:2504.13171v1` and `arXiv:2312.08935v3`).

---

## 4. Failure Modes & Production Eval Gate Takeaways

1. **Plurality is not difficulty-robust:** gate any voting-based aggregation on a regime split, not the aggregate — `majority_vote` averages `52.00%` while spanning `100.00%` easy and `4.00%` hard. A single aggregate number would have declared voting a success.
2. **Budget sweeps must cover the plateau and the decline:** voting peaks at `N=16` and falls at `N=64`. Monotonicity tests pin oracle and verifier curves; the voting curve is deliberately *not* pinned monotone because it genuinely isn't.
3. **Verifier quality is the binding constraint:** at AUC `0.83` (base noise) rerank captures `72.0%` of oracle headroom; at AUC `0.60` the advantage over voting nearly evaporates (`+7.83 pp`). Audit the verifier (pooled AUC + ECE) *before* scaling `N` — the `arXiv:2611.21538v1` phenotype set shows what un-audited verifiers do.
4. **Filter-then-vote is dominated when direct rerank is available:** `verify_then_vote` never beats `best_of_n_verifier` at base noise (equal at `N ∈ {1, 2, 4}`, strictly below for `N ≥ 8`); the top-`⌈N/2⌉` filter throws away low-ranked correct candidates and the surviving-set vote re-admits plurality fragility.
5. **Cost honesty:** report cost units next to accuracy — verifier rerank at `N=64` costs `73.6` units vs `64.0` for voting (`+15.0%`) for `+32.17 pp`; pass@1 costs `1.00` unit and anchors the whole comparison.

---

## 5. What This Case Study Does NOT Claim

- **Synthetic Bernoulli testbed ≠ token-level LLM sampling:** candidates are 3-way answer choices with correlated trap mass, not token trajectories; the verifier is an oracle-plus-noise model, not a learned PRM. Magnitudes (e.g., `+40.34 pp`) are properties of this testbed, not of any specific model.
- **No revision or tree-search axes:** Snell et al.'s revise-and-resample strategy and Wu et al.'s tree searches are untested; only sample-then-aggregate/rank strategies appear.
- **Single-query regime:** sleep-time amortization across related queries (`arXiv:2504.13171v1`) is not modeled.
- **Single fixed seed:** all tables report deterministic single-seed (`20261218`) measurements with exact SHA-256 reproduction; multi-seed variance sweeps are left as follow-on work.
- **ECE on an unbounded scale:** scores are affine combinations (`0.75·correct + 0.25·quality + σ_v·ε`), not trained probabilities; ECE diagnoses scale drift, AUC gates ranking quality.
- **Brier stays unmeasured:** its squared-error form assumes bounded probabilities in [0, 1], while these verifier scores are affine and unbounded; ECE over equal-width bins is the calibration diagnostic that fits the scale.

---

## 6. Reproduce & Verify

```bash
cd runs/test-time-compute-eval
python3 eval_test_time_compute.py
pytest -q test_test_time_compute_eval.py
```

Raw outputs: [`results.json`](../runs/test-time-compute-eval/results.json) (`raw_sha256: c794145f341b`) · Charts: [`chart_ttc_scaling.svg`](../runs/test-time-compute-eval/chart_ttc_scaling.svg) · [`chart_ttc_scaling.png`](../runs/test-time-compute-eval/chart_ttc_scaling.png) · [`chart_verifier_economics.svg`](../runs/test-time-compute-eval/chart_verifier_economics.svg) · [`chart_verifier_economics.png`](../runs/test-time-compute-eval/chart_verifier_economics.png) · HTML Companion: [`site/test-time-compute-verifier-eval.html`](../site/test-time-compute-verifier-eval.html)

---

## Cross-Links & Traceability

- **Standalone Playbook Template:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Harness Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 4 — Pareto, Agentic & CUA](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
