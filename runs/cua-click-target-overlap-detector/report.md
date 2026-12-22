# CUA click-target overlap detector

census: nodes 11 · interactive 10 · overlapping pairs 2 · undersized 2 · inline exempt 1 · verdict **FAIL** (min target 24px)

## Overlapping click targets

| rank | id_a | role_a | id_b | role_b | overlap_px | iou | coverage | contained |
|---|---|---|---|---|---|---|---|---|
| 1 | e03 | link | e04 | link | 3000 | 0.417 | 1.000 | yes |
| 2 | e01 | button | e02 | button | 960 | 0.100 | 0.182 | no |

## Undersized hit targets

| id | role | name | w×h | shortfall |
|---|---|---|---|---|
| e04 | link | Docs deep | 200×15 | 9 |
| e07 | button | Icon button | 16×16 | 8 |

schema l3-portfolio/cua-click-target-overlap-detector/v1 · 11 node rows
