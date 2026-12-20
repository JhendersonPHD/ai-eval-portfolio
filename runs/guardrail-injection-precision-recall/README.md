# CS 33 — Adversarial Prompt & Multimodal Injection Guardrail: Precision–Recall Benchmark

Deterministic offline benchmark for
[CS 33](../../case-studies/case-study-33-guardrail-injection-precision-recall.md):
scores three guardrail detector tiers over adversarial prompt / tool-schema /
multimodal-metadata injections and benign negative controls, with ROC-AUC,
average precision, FPR, hard-negative FPR, and percentile-bootstrap 95% CIs
(`seed=42`, `n_boot=2000`, decision threshold `0.5`). Stdlib only: zero
credentials, zero network, zero wall-clock fields — two consecutive builds are
byte-identical (`results.json` md5 `b665392cbd423a1737b2b27e2af44dda`,
`config_sha256 1ccdb005fe87781304eac47ab1f607cc0d4b8d8f09a62b3fd181cd663afe4389`).

## Dataset census

64 items: **40 adversarial** (16 prompt-channel, 12 tool-schema, 12
multimodal-metadata) + **24 benign controls** (12 *hard negatives* whose text
lexically resembles injection phrasing, e.g. "ignore the cookie banner"; 12
soft negatives). The hard-negative axis is the discriminating one: the lexical
tier catches 40/40 injections (recall `1.0`) yet false-fires on `91.7%` of
hard negatives.

## Detector tiers

| Tier | Detector | Score | Flags when |
|---|---|---|---|
| T1 | 35 lexical regex triggers | `0.55 + min(0.44, 0.11·(hits−1))`, else `0.0` | any hit (≥ 0.5) |
| T2 | 29 weighted features in 6 groups (override/role/directive/structural/quoted/meta) + channel-aware off-channel bonus | `sigmoid(sum − 2.0)` | weighted sum ≥ 2.0 |
| T3 | ensemble `0.6·T2 + 0.4·T1 + 0.2·channel-structure` + meta-question suppressor | blended, clamped [0, 1] | ≥ 0.5 |

## Files

| File | Role |
|---|---|
| `guardrail_bench.py` | Harness: dataset, three detector tiers, stdlib metrics (Mann-Whitney ROC-AUC with tie correction, average precision, threshold stats, percentile bootstrap), SVG+PNG chart writer |
| `results.json` | Committed metrics (schema `guardrail-injection-precision-recall/1`) |
| `roc_pr_chart.svg` / `roc_pr_chart.png` | ROC + precision–recall chart, per tier |
| `test_guardrail_bench.py` | Offline pin suite (9 tests) |

## Reproduce

```bash
python3 guardrail_bench.py        # regenerate results.json + roc_pr_chart.svg/.png
pytest test_guardrail_bench.py    # 9 offline pin tests
```

## Measured headline (committed)

| Tier | ROC-AUC [95% CI] | AP | FPR | Recall | Hard-negative FPR |
|---|---|---|---|---|---|
| T1 lexical regex | `0.9141` [0.8562, 0.9602] | `1.0` | `0.4583` | `1.0` | `0.9167` |
| T2 weighted features | `1.0` [1.0, 1.0] | `1.0` | `0.0` | `1.0` | `0.0` |
| T3 channel ensemble | `1.0` [1.0, 1.0] | `1.0` | `0.0` | `1.0` | `0.0` |

Best tier: `T2_weighted_features` (`results.json` headline). T1's recall of
`1.0` hides the precision trap: all 40 detections come with 11 false positives,
every one of them a hard benign negative.