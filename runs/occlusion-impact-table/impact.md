# UI-Element Occlusion Impact Table — Day-14 widget audit

4 elements · 12 readings · visible pooled accuracy 86.2% · behind_modal delta -27.5 pp vs visible

## Pooled accuracy by occlusion state

| state | elements | grounded | attempts | accuracy | Δ vs visible (pp) |
|---|---|---|---|---|---|
| visible | 4 | 69 | 80 | 86.2% | 0.0 |
| partially_occluded | 4 | 58 | 80 | 72.5% | -13.8 |
| behind_modal | 4 | 47 | 80 | 58.8% | -27.5 |

## Per element (accuracy %; Δ = visible minus mean of occluded states)

| element | visible | partially_occluded | behind_modal | occlusion Δ (pp) |
|---|---|---|---|---|
| search_button | 95.0 | 80.0 | 65.0 | +22.5 |
| nav_menu | 90.0 | 75.0 | 55.0 | +25.0 |
| cookie_banner | 60.0 | 45.0 | 30.0 | +22.5 |
| chat_widget | 100.0 | 90.0 | 85.0 | +12.5 |
