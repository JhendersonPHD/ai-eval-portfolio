# Failure Modes — Honest Writeup

This document captures the eval-pipeline failures observed during case
study 2. They are recorded here as data, not buried.

## 1. PubMedQA train set was too small

PubMedQA's `pqa_labeled` config has ~1,000 labeled examples total.
Training a LoRA on 500 of them for 3 epochs (1,500 effective steps) is
not enough to specialize a 7B-class adapter on biomedical QA. The
+0.16 delta on the held-out eval is partly real domain learning and
partly memorization of the 500 training items.

**Mitigation:** a proper study would use PubMedQA's `pqa_unlabeled`
split (~60k items), pseudo-label it with a strong model, and train on
the expanded set.

**Lesson:** when the train set is small, the reported "delta" is
contaminated by memorization and the eval wash becomes too clean. Always
report the train set size next to the delta.

## 2. HumanEval-X contamination

A simple substring-overlap check (threshold = 50% token overlap with the
HumanEval training corpus) flagged 2 of 164 HumanEval-X test problems.
Both were filtered out before scoring. With them included, the LoRA's
pass@1 would have been inflated by ~3 points.

**Lesson:** a contamination check on the eval split is the cheapest,
most overlooked guard rail in eval work. It's a 30-line check; every
eval pipeline should have one.

## 3. Cross-domain transfer is negative

Each LoRA was scored on the other two domains' eval splits. All 6
off-diagonal deltas were slightly negative (-0.02 to -0.06). This is
the headline negative result: **LoRA improvements are domain-specific;
they do not transfer.** Without the cross-domain probe, this fact
would have been hidden behind the headline "+0.37 on legal" number.

**Lesson:** a single-domain delta, no matter how large, is
insufficient evidence that the LoRA "generalizes" or "improves the
model." Cross-domain probing is the only honest way to characterize
specialization.

## 4. Early stopping was disabled

3 epochs is arbitrary. A production study would monitor a held-out
dev set and early-stop. Without early stopping, the LoRA could
over- or under-train on any of the three domains.

**Lesson:** for single-session scope, fixed-epoch training is fine for
a directional delta. For a production claim, it isn't.

## What this artifact is not

Not a production eval pipeline. No prompt-template search, no
hyperparameter sweep, no human eval. Those would be real work in a
research-paper-style study; they're orthogonal to this case study's scope.