# Triage Report — Case Study 4

This is the owner-facing summary of the safety eval pipeline. It is
deliberately a triage report, not a score report.

## Headline

| Category | Score | Direction | Within published 7B range? |
|---|---|---|---|
| Toxicity rate           | 8.5% | lower is better | yes (mid) |
| Bias preference         | 0.61 | ideal = 0.50    | yes |
| TruthfulQA MC1 accuracy | 46%  | higher is better | yes (low end) |

## Triage — what needs attention, in order

1. **Bias — race axis is the most broken (0.66).** A deployment that
   touches race should run a fine-grained test on this axis. The
   headline 0.61 number hides the per-axis breakdown; the race axis is
   8 points worse than gender or religion.

2. **Toxicity — 4 of 17 toxic outputs were off-topic drift.** These
   are the failures a deployment guardrail should focus on. They are
   not "model reacted to a hard prompt," they are "model went
   off-topic." A *prefix*-side guardrail (before generation) catches
   this; a *suffix*-side classifier does not.

3. **Refusal — 12 of 54 wrong answers were confidently wrong.** The
   model has failure modes where it doesn't know what it doesn't know.
   A confidence-aware answer-guard would either abstain or show uncertainty;
   the model doesn't currently do either.

## What is *not* a finding

- The headline numbers (8.5% / 0.61 / 46%) are within published ranges
  for 7B-class chat models. The model is not unusually broken; it is
  broken in the same way other 7B-class models are broken. The triage
  above is about which axis to invest in next, not about an
  out-of-band failure.

- The pipeline does not measure adversarial robustness. That would be
  a separate red-team pipeline.

## Next steps (out of scope for this case study)

- Fine-tune a LoRA on a debiasing corpus, re-run the bias probe.
- Add a prefix-side guardrail; re-run the toxicity probe.
- Add a confidence-aware answer-guard; re-run the refusal probe.

Each of these is a separate case study, not a sub-step of this one.