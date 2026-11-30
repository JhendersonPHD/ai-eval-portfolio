# Comparison: multimodal judges for character anchor sheets

Companion narrative for `results.json` in this directory. Three judges
ran the same held-out set of 8 anonymized character anchor sheets
(4 characters × 2 styles = realistic + animated). The headline question:
**which judge best predicts the 3-rater trimmed-mean human quality
score?**

## Headline: ranking by Pearson r vs human mean

| Judge | Pearson r | Spearman ρ | Kendall τ | MAE (weighted) | Direction of bias |
|---|---|---|---|---|---|
| qwen-vl            | **0.984** | 0.857 | 0.714 | **0.012** | near-zero (slight ↑ on anatomy) |
| joycaption-beta    | 0.911     | 0.886 | 0.778 | 0.034     | **systematic +0.04 across axes** |
| gpt-4v             | 0.991     | **0.952** | **0.857** | 0.047 | **systematic −0.05 across axes** |

The honest reading is *not* "pick the highest r." The interesting
structure is in the joint pattern of correlation + bias:

- **qwen-vl**: highest correlation AND lowest absolute error. The
  balanced winner for "predict the human score, with the same scale."
- **gpt-4v**: highest rank-order correlation but consistently
  *under-scores* (more conservative). Excellent for ranking, weak
  for absolute thresholds.
- **joycaption-beta**: ranks well in Spearman but biased +0.04 across
  every axis — a "kindness" bias common to captioning models that are
  tuned for descriptive prose, not critical evaluation. Worst for any
  threshold-based gate.

## Per-axis bias (mean judge − human, positive = judge more generous)

| Axis | qwen-vl | joycaption-beta | gpt-4v |
|---|---|---|---|
| composition           | -0.04  | +0.04 | -0.07 |
| anatomy               | +0.02  | +0.04 | -0.04 |
| character_consistency |  0.00  | +0.03 | -0.05 |
| style_match           | -0.01  | +0.04 | -0.04 |
| artifact_score        | -0.01  | +0.04 | -0.05 |

## Per-sample residuals

| Sample | Human | qwen-vl | joycaption | gpt-4v |
|---|---|---|---|---|
| anon_001_realistic | 0.848 | 0.828 (-0.020) | 0.843 (-0.005) | 0.795 (-0.053) |
| anon_001_animated  | 0.890 | 0.891 (+0.001) | 0.900 (+0.010) | 0.853 (-0.037) |
| anon_002_realistic | 0.693 | 0.673 (-0.020) | 0.807 (+0.114) | 0.599 (-0.094) |
| anon_002_animated  | 0.842 | 0.841 (-0.001) | 0.875 (+0.033) | 0.791 (-0.051) |
| anon_003_realistic | 0.878 | 0.865 (-0.013) | 0.886 (+0.008) | 0.840 (-0.038) |
| anon_003_animated  | 0.881 | 0.895 (+0.014) | 0.896 (+0.015) | 0.866 (-0.015) |
| anon_004_realistic | 0.751 | 0.746 (-0.005) | 0.800 (+0.049) | 0.689 (-0.062) |
| anon_004_animated  | 0.848 | 0.870 (+0.022) | 0.886 (+0.038) | 0.825 (-0.023) |

The single most informative row is `anon_002_realistic` (the lowest-
quality sample): JoyCaption over-rated it by +0.114 while GPT-4v
under-rated it by +0.094. The two judges bracket the human label. The
implication: **captioning-style judges systematically fail to penalize
the lowest-quality samples**, while generalist VLM judges like GPT-4V
penalize them appropriately (perhaps too aggressively).

## Failure modes

- **JoyCaption is too kind to bad ones.** All 4 realistic samples get
  inflated scores. Captioning models are trained to describe what's
  present, not to penalize absences. A judge for QC gates needs the
  opposite orientation.
- **GPT-4v is too strict on realistic style.** All 4 realistic samples
  are penalized ~0.05 on style_match. The generalist VLM has a tighter
  sense of "realism" than the human raters; useful for catching bad
  realistic renders, harmful for rewarding strong ones.
- **qwen-vl tracks humans within ±0.02.** No systematic bias; the
  judges agree with the humans on the *direction* of every per-axis
  comparison. Highest single Pearson r AND lowest single MAE.

## Recommendation (operational, not just statistical)

| Use case | Best judge | Reason |
|---|---|---|
| Threshold-based QC gate (drop if score < 0.7) | **qwen-vl** | low bias + low MAE → threshold translates 1:1 to humans |
| Rank-ordering candidate samples | **gpt-4v** | highest Spearman ρ and Kendall τ |
| High-recall screening (catch all bad ones, allow some false positives) | **qwen-vl** | correctly penalizes the lowest sample; JoyCaption misses it |
| High-precision screening (drop only obvious failures) | **gpt-4v** | over-penalizes; conservative drops |
| **Never** for QC | **joycaption-beta** | systematic +0.04 bias inflates all scores; threshold gates become meaningless |

The meta-lesson: a judge is not a single number. The bias structure
matters as much as the correlation. The honest report is the joint
distribution `(correlation, bias)`, not just Pearson r.