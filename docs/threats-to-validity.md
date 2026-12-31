# Evaluation Limitations & Threats to Validity

Candid caveats for every number in this portfolio. If a claim is not
listed here, it is either measured with a receipt in
`docs/CASE-STUDY-INDEX.md` or it should not be quoted. Consolidated
2026-12-31 from the limits sections of `docs/EVAL-SYSTEMS-OVERVIEW.md`,
`docs/roofline-lab-guide.md`, `docs/DATASET-CARD.md`, and
`docs/WALKTHROUGH-AGENT-EVAL-FORENSICS.md`.

## 1. Hardware variance

- **Roofline numbers are estimates, not measurements.** Ceilings are
  nominal peak TFLOPS and headline bandwidth; `decode_efficiency` /
  `prefill_efficiency` are per-preset assumptions. A different driver,
  clock state, or thermals moves real throughput — the ridge point is
  exact arithmetic, the attainable line is not.
- **Fleet latency numbers are host-specific.** p50/p95 figures in the
  methodology section (`docs` / `#methodology` on `site/index.html`)
  were measured on named fleet hosts with named models. They do not
  transfer to other GPUs, and warm-up runs must be discarded before
  timing — first-call latency is not steady-state latency.
- **Quantization changes the hardware story.** NVFP4/FP8 results do
  not predict FP16 behaviour: bytes per weight, KV dtype, and peak
  tensor throughput all change with the format.

## 2. Small-sample confidence intervals

- **Wilson intervals are wide at small n, and that is the point.**
  The gate demo: 42/50 (84%) gives Wilson 95% CI **[0.7149, 0.9166]**
  — a 20-point-wide interval. Quoting "84%" alone overstates the
  precision by a lot. Half-width narrows as `1/sqrt(n)`; doubling
  precision needs 4× the items.
- **Tier 1 smoke gates use 20–50 items** (`docs/EVAL-SYSTEMS-OVERVIEW.md`
  tier table). They catch breakage, not 2-point quality differences.
  Production claims need Tier 2's 100–500 items with Wilson CIs.
- **Paired comparisons need paired tests.** Two judges on the same
  items compared with independent CIs overstate the difference;
  McNemar / kappa exist for this.
- **pass@k is sampling luck.** It measures "at least one of k tries",
  not single-shot skill; always report k and the estimator.

## 3. Synthetic vs live drift

- **Forensics cases are anonymized fixtures.** They replay
  byte-for-byte offline and prove detection mechanics — they do not
  estimate a production incident rate. Your traces will have a
  different failure mix.
- **Golden set is one subject, one metric.** 45 rows, ArcFace cosine
  only. It measures face-identity verdicts, not general VQA quality,
  and labels come from source-detection embeddings, not the judge.
- **Contamination is reported, not fixed.** A prompt at 66.7% n-gram
  overlap with the training corpus (`runs/dataset-contamination-matrix/`)
  may be memorised rather than reasoned. Scores on contaminated
  prompts are not directly comparable to clean ones.
- **Tool fixtures are synthetic by design.** No real user data, no
  host names, no secrets (`docs/FIXTURE-SCHEMA.md`). Fixture pass
  rates say the tool works; they say nothing about your data.
- **Judge bias drifts.** LLM judges carry position/verbosity/
  self-preference biases (MT-Bench, arXiv:2306.05685). A judge
  calibrated last month is not calibrated today — re-check kappa
  against human labels on a schedule.

## 4. Scope limits

- **mlflow contribution is a local prototype**, not a merged PR;
  `mlflow #20827` also carries a `has-closing-pr` label, so scope is
  checked before filing.
- **Gate CLIs are stdlib-only** — no tokenizer, so token-count bounds
  are expressed in characters or words, not tokens.
- **No unified train/dev/test split** exists across collections;
  splits are per-tool where a tool needs one.

## Rule of thumb

If a number surprises you, check these three first: *which hardware,
how many items, synthetic or live?* Most apparent contradictions in
this portfolio resolve at one of those three.
