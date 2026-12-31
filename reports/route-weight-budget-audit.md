# Static route weight & JS-bundle budget audit (W192)

- schema: `l3-portfolio/route-weight-budget/v1`
- manifest: `tools/route_weight_budget_example.json`
- routes checked: 4 · assets checked: 22
- **findings: 4** (asset_over_ceiling x1, route_over_budget x1, transfer_exceeds_raw x1, unknown_kind x1)
- advisories (rc-neutral): 2

Measured size = `transfer_bytes` when declared, else `bytes`; ceilings are TRANSFER budgets. A ceiling is inclusive — landing exactly on it is on budget. Resolution chain: asset `ceiling_bytes` > route `ceilings` > manifest `defaults` > built-in.

## Budgets in force

| kind | ceiling (bytes) | ceiling (human) |
|---|---|---|
| `html` | 65536 | 64.0 KiB |
| `css` | 61440 | 60.0 KiB |
| `js` | 153600 | 150.0 KiB |
| `image` | 307200 | 300.0 KiB |
| `font` | 153600 | 150.0 KiB |
| `media` | 512000 | 500.0 KiB |

- default route budget: **1048576 bytes (1.0 MiB)**
- default JS-share advisory threshold: **40%** of route weight

## Route weight

| route | path | assets | `html` | `css` | `js` | `image` | `font` | `media` | total measured | budget | headroom | JS share |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `home` | / | 6 | 7168 | 9216 | 38912 | 186368 | 61440 | 430080 | 733184 | 1048576 | 315392 | 5.3% |
| `case-studies` | /case-studies/ | 6 | 9472 | 9216 | 21504 | 184320 | 61440 | — | 285952 | 1048576 | 762624 | 7.5% |
| `contact` | /contact/ | 3 | 3840 | 9216 | 6144 | — | — | — | 19200 | 1048576 | 1029376 | 32.0% |
| `video-explainer` | /case-studies/cua-grounding/ | 7 | 8448 | 9216 | 31744 | 148480 | — | 1258291 ⚠ | 1476659 | 900000 | **-576659** | 2.1% |

⚠ marks a kind with at least one asset over its ceiling. `—` marks a kind the route does not load. An asset whose `kind` is outside the budgeted six still counts toward `assets` and `total measured`, but has no kind column — B4 names it.

## JS share

| route | JS measured | route measured | share | threshold | source | verdict |
|---|---|---|---|---|---|---|
| `home` | 38912 | 733184 | 5.3% | 40 | manifest.defaults | ok |
| `case-studies` | 21504 | 285952 | 7.5% | 40 | manifest.defaults | ok |
| `contact` | 6144 | 19200 | 32.0% | 40 | manifest.defaults | ok |
| `video-explainer` | 31744 | 1476659 | 2.1% | 40 | manifest.defaults | ok |

## Findings

| route | law | kind | detail |
|---|---|---|---|
| `video-explainer` | B1 | `asset_over_ceiling` | asset explainer-30s.mp4 (media): 1258291 bytes measured > ceiling 1048576 (1.0 MiB, from asset.ceiling_bytes); over by 204.8 KiB |
| `video-explainer` | B2 | `route_over_budget` | route video-explainer measures 1476659 bytes (1.4 MiB) > budget 900000 (878.9 KiB, from route.route_total); over by 563.1 KiB |
| `video-explainer` | B3 | `transfer_exceeds_raw` | asset beacon.png: transfer_bytes 5120 > bytes 4096 (delta +1024); inline base64, double encoding or a mis-declared raw size |
| `video-explainer` | B4 | `unknown_kind` | asset analytics-worker.js: kind 'worker' is outside html/css/js/image/font/media, so it has no ceiling |

## Advisories (rc-neutral)

- `inter-var.woff2` [A3] asset_shared_across_routes: asset inter-var.woff2 appears on 2 routes (case-studies, home); per-route totals double-count it for a visitor who navigates — the browser caches it after the first load
- `site.css` [A3] asset_shared_across_routes: asset site.css appears on 4 routes (case-studies, contact, home, video-explainer); per-route totals double-count it for a visitor who navigates — the browser caches it after the first load
