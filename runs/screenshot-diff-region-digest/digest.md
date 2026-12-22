# Checkout page visual regression — regions

census: regions 8 · canvas 1280x720 · overlapping_pairs 4 · duplicate_pairs 1 · total_changed_px 17160 · verdict **FAIL**

## Regions ranked by area

| rank | region_id | label | bbox | area | share | changed_px | changed_ratio |
|---|---|---|---|---|---|---|---|
| 1 | r02 | nav-menu | 0,90,320,630 | 172800 | 0.188 | 1800 | 0.010 |
| 2 | r03 | sidebar-panel | 960,90,1280,630 | 172800 | 0.188 | 0 | 0.000 |
| 3 | r04 | chart-widget | 340,120,940,400 | 168000 | 0.182 | 9600 | 0.057 |
| 4 | r05 | chart-widget-duplicate | 350,130,930,390 | 150800 | 0.164 | 300 | 0.002 |
| 5 | r01 | header-banner | 0,0,1280,90 | 115200 | 0.125 | 4200 | 0.036 |
| 6 | r06 | footer | 0,630,1280,720 | 115200 | 0.125 | 900 | 0.008 |
| 7 | r08 | cookie-bar | 440,600,840,660 | 24000 | 0.026 | 120 | 0.005 |
| 8 | r07 | tooltip | 700,300,860,380 | 12800 | 0.014 | 240 | 0.019 |

## Overlapping region pairs (IoU > 0)

| region_a | region_b | iou | intersection_px |
|---|---|---|---|
| r04 | r05 | 0.898 | 150800 |
| r06 | r08 | 0.094 | 12000 |
| r05 | r07 | 0.085 | 12800 |
| r04 | r07 | 0.076 | 12800 |

## Near-duplicate findings (IoU >= 0.5)

| region_a | region_b | iou |
|---|---|---|
| r04 | r05 | 0.898 |

schema l3-portfolio/screenshot-diff-region-digest/v1 · 8 regions
