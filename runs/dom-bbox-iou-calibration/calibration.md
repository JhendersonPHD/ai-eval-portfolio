# DOM-BBox IoU Calibration

**Benchmark:** `synthetic-dom-bbox-iou-calibration-v1`  ·  **predictions:** 24  ·  **resolutions:** 3

IoU thresholds: 0.50, 0.75, 0.90 · baseline @ 0.50 · verdict PASS iff mean_iou >= 0.5500 AND pass@0.50 >= 0.6500 (inclusive).

## Overall

| metric | value |
|---|---|
| predictions | 24 |
| mean_iou | 0.5965 |
| median_iou | 0.6000 |
| pass@0.50 | 0.7083 |
| pass@0.75 | 0.3750 |
| pass@0.90 | 0.2500 |
| Δ@0.75 vs @0.50 | -0.3333 |
| Δ@0.90 vs @0.50 | -0.4583 |
| zero_iou predictions | 3 |

## Per-Resolution Calibration

| resolution | n | mean_iou | median_iou | pass@0.50 | pass@0.75 | pass@0.90 | Δ@0.75 vs @0.50 | Δ@0.90 vs @0.50 | Δ pass@0.50 vs overall |
|---|---|---|---|---|---|---|---|---|---|
| 1280x720 | 8 | 0.5647 | 0.5692 | 0.6250 | 0.3750 | 0.2500 | -0.2500 | -0.3750 | -0.0833 |
| 1920x1080 | 8 | 0.6016 | 0.6333 | 0.7500 | 0.3750 | 0.2500 | -0.3750 | -0.5000 | +0.0417 |
| 2560x1440 | 8 | 0.6231 | 0.6696 | 0.7500 | 0.3750 | 0.2500 | -0.3750 | -0.5000 | +0.0417 |

## Per-Category

| category | n | mean_iou | pass@0.50 |
|---|---|---|---|
| button | 6 | 0.8240 | 1.0000 |
| canvas | 3 | 0.3333 | 0.0000 |
| dialog | 6 | 0.8563 | 1.0000 |
| form | 3 | 0.0000 | 0.0000 |
| menu | 6 | 0.5389 | 0.8333 |

## Per-Prediction Detail

| id | resolution | category | iou | pass@0.50 |
|---|---|---|---|---|
| p01 | 1280x720 | button | 1.0000 | yes |
| p02 | 1280x720 | dialog | 0.9025 | yes |
| p03 | 1280x720 | menu | 0.6000 | yes |
| p04 | 1280x720 | canvas | 0.3333 | no |
| p05 | 1280x720 | form | 0.0000 | no |
| p06 | 1280x720 | button | 0.5385 | yes |
| p07 | 1280x720 | dialog | 0.8100 | yes |
| p08 | 1280x720 | menu | 0.3333 | no |
| p09 | 1920x1080 | button | 1.0000 | yes |
| p10 | 1920x1080 | dialog | 0.9025 | yes |
| p11 | 1920x1080 | menu | 0.6000 | yes |
| p12 | 1920x1080 | canvas | 0.3333 | no |
| p13 | 1920x1080 | form | 0.0000 | no |
| p14 | 1920x1080 | button | 0.6667 | yes |
| p15 | 1920x1080 | dialog | 0.8100 | yes |
| p16 | 1920x1080 | menu | 0.5000 | yes |
| p17 | 2560x1440 | button | 1.0000 | yes |
| p18 | 2560x1440 | dialog | 0.9025 | yes |
| p19 | 2560x1440 | menu | 0.6000 | yes |
| p20 | 2560x1440 | canvas | 0.3333 | no |
| p21 | 2560x1440 | form | 0.0000 | no |
| p22 | 2560x1440 | button | 0.7391 | yes |
| p23 | 2560x1440 | dialog | 0.8100 | yes |
| p24 | 2560x1440 | menu | 0.6000 | yes |

## Verdict

**PASS** — mean_iou 0.5965 (min 0.5500), pass@0.50 0.7083 (min 0.6500).

---

`l3-portfolio/dom-bbox-iou-calibration/v1` · dbic · deterministic (no timestamps)
