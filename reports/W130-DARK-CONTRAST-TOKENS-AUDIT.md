# Dark-mode CSS token-pair contrast audit (W130)

Schema `l3-portfolio/dark-contrast-tokens/v1` · root `site` · strict_ui `true`

25 stylesheets scanned · 6 with dark colour-role tokens · 4 carrying a light twin · 53 tokens measured over 201 token×surface pairs · 5 unresolved · **13 errors, 11 advisories**

Laws: `E1_text_pair_below_aa` (SC 1.4.3, 4.5:1) · `E2_ui_pair_below_31` (SC 1.4.11, 3:1; advisory `A3` unless `--strict-ui`) · `E3_cross_theme_drift` · `A1_aa_not_aaa` (7:1) · `A2_accent_below_aa` · `A4_pure_black_surface`. Each token is paired against EVERY opaque surface of its theme and the worst ratio is the verdict; unresolved values are never counted as passes. `ratio = (L1+0.05)/(L2+0.05)` on linearised sRGB — <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html> · non-text 3:1 <https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html>.

## Findings

| code | level | theme | file | line | token | role | worst surface | ratio | floor | note |
|---|---|---|---|---|---|---|---|---|---|---|
| `E2_ui_pair_below_31` | error | dark | site/eval-monitor-studio.css | 15 | `--s-border` | ui | `--s-bg` | 1.28:1 | 3.0:1 |  |
| `E2_ui_pair_below_31` | error | dark | site/eval-monitor-studio.css | 16 | `--s-border-strong` | ui | `--s-bg` | 2.57:1 | 3.0:1 |  |
| `A1_aa_not_aaa` | advisory | dark | site/eval-monitor-studio.css | 19 | `--s-muted` | text | `--s-panel-2` | 6.65:1 | 7.0:1 |  |
| `E1_text_pair_below_aa` | error | dark | site/eval-monitor-studio.css | 28 | `--s-btn-active-fg` | text | `--s-panel-inset` | 1.01:1 | 4.5:1 |  |
| `A1_aa_not_aaa` | advisory | dark | site/kappa-calculator.css | 9 | `--l-fg-3` | text | `--l-panel-3` | 6.54:1 | 7.0:1 |  |
| `A2_accent_below_aa` | advisory | dark | site/kappa-calculator.css | 11 | `--l-em-soft` | accent | `--l-bg` | 1.27:1 | 4.5:1 |  |
| `A2_accent_below_aa` | advisory | dark | site/kappa-calculator.css | 13 | `--l-cy-soft` | accent | `--l-bg` | 1.23:1 | 4.5:1 |  |
| `A2_accent_below_aa` | advisory | dark | site/kappa-calculator.css | 15 | `--l-am-soft` | accent | `--l-bg` | 1.26:1 | 4.5:1 |  |
| `A2_accent_below_aa` | advisory | dark | site/kappa-calculator.css | 17 | `--l-danger-soft` | accent | `--l-bg` | 1.14:1 | 4.5:1 |  |
| `E2_ui_pair_below_31` | error | dark | site/kappa-calculator.css | 18 | `--l-line` | ui | `--l-panel-3` | 1.23:1 | 3.0:1 |  |
| `E2_ui_pair_below_31` | error | dark | site/kappa-calculator.css | 19 | `--l-line-2` | ui | `--l-panel-3` | 1.61:1 | 3.0:1 |  |
| `E2_ui_pair_below_31` | error | dark | site/kv-slo-sim.css | 4 | `--kvs-line` | ui | `--kvs-panel` | 1.51:1 | 3.0:1 |  |
| `E2_ui_pair_below_31` | error | dark | site/landing.css | 7 | `--l-line` | ui | `--l-bg` | 1.14:1 | 3.0:1 |  |
| `E2_ui_pair_below_31` | error | dark | site/landing.css | 8 | `--l-line-2` | ui | `--l-bg` | 1.33:1 | 3.0:1 |  |
| `E2_ui_pair_below_31` | error | dark | site/landing.css | 9 | `--l-line-3` | ui | `--l-bg` | 1.77:1 | 3.0:1 |  |
| `A1_aa_not_aaa` | advisory | dark | site/landing.css | 13 | `--l-dim` | text | `--l-panel-3` | 6.03:1 | 7.0:1 |  |
| `A2_accent_below_aa` | advisory | dark | site/landing.css | 15 | `--l-em-soft` | accent | `--l-bg` | 1.27:1 | 4.5:1 |  |
| `A2_accent_below_aa` | advisory | dark | site/landing.css | 17 | `--l-cy-soft` | accent | `--l-bg` | 1.23:1 | 4.5:1 |  |
| `A2_accent_below_aa` | advisory | dark | site/landing.css | 19 | `--l-am-soft` | accent | `--l-bg` | 1.23:1 | 4.5:1 |  |
| `E3_cross_theme_drift` | error | light | site/landing.css | 45 | `--l-em` | accent | `--l-panel-3` | 3.51:1 | 4.5:1 | dark 9.69:1 vs light 3.51:1 |
| `E3_cross_theme_drift` | error | light | site/landing.css | 47 | `--l-cy` | accent | `--l-panel-3` | 3.98:1 | 4.5:1 | dark 9.41:1 vs light 3.98:1 |
| `E3_cross_theme_drift` | error | light | site/landing.css | 49 | `--l-am` | accent | `--l-panel-3` | 4.29:1 | 4.5:1 | dark 9.37:1 vs light 4.29:1 |
| `E2_ui_pair_below_31` | error | dark | site/style.css | 3 | `--line` | ui | `--panel` | 1.25:1 | 3.0:1 |  |
| `A1_aa_not_aaa` | advisory | dark | site/style.css | 4 | `--dim` | text | `--panel` | 6.18:1 | 7.0:1 |  |

## site/eval-monitor-studio.css

opaque surfaces: dark 4 · light 0 · tokens measured 10

| token | role | worst surface | worst ratio | light ratio | floor | verdict |
|---|---|---|---|---|---|---|
| `--s-accent` | accent | `--s-panel-2` | 8.68:1 | — | 4.5:1 | pass |
| `--s-border` | ui | `--s-bg` | 1.28:1 | — | 3.0:1 | fail |
| `--s-border-strong` | ui | `--s-bg` | 2.57:1 | — | 3.0:1 | fail |
| `--s-btn-active-fg` | text | `--s-panel-inset` | 1.01:1 | — | 4.5:1 | fail |
| `--s-crit` | accent | `--s-panel-2` | 5.54:1 | — | 4.5:1 | pass |
| `--s-fg` | text | `--s-panel-2` | 15.16:1 | — | 4.5:1 | pass |
| `--s-fg-2` | text | `--s-panel-2` | 11.04:1 | — | 4.5:1 | pass |
| `--s-muted` | text | `--s-panel-2` | 6.65:1 | — | 4.5:1 | aa_not_aaa |
| `--s-ok` | accent | `--s-panel-2` | 9.44:1 | — | 4.5:1 | pass |
| `--s-warn` | accent | `--s-panel-2` | 9.14:1 | — | 4.5:1 | pass |

## site/kappa-calculator.css

opaque surfaces: dark 5 · light 0 · tokens measured 13

| token | role | worst surface | worst ratio | light ratio | floor | verdict |
|---|---|---|---|---|---|---|
| `--l-am` | accent | `--l-panel-3` | 9.37:1 | — | 4.5:1 | pass |
| `--l-am-soft` | accent | `--l-bg` | 1.26:1 | — | 4.5:1 | fail |
| `--l-cy` | accent | `--l-panel-3` | 9.41:1 | — | 4.5:1 | pass |
| `--l-cy-soft` | accent | `--l-bg` | 1.23:1 | — | 4.5:1 | fail |
| `--l-danger` | accent | `--l-panel-3` | 7.73:1 | — | 4.5:1 | pass |
| `--l-danger-soft` | accent | `--l-bg` | 1.14:1 | — | 4.5:1 | fail |
| `--l-em` | accent | `--l-panel-3` | 9.69:1 | — | 4.5:1 | pass |
| `--l-em-soft` | accent | `--l-bg` | 1.27:1 | — | 4.5:1 | fail |
| `--l-fg` | text | `--l-panel-3` | 14.56:1 | — | 4.5:1 | pass |
| `--l-fg-2` | text | `--l-panel-3` | 9.38:1 | — | 4.5:1 | pass |
| `--l-fg-3` | text | `--l-panel-3` | 6.54:1 | — | 4.5:1 | aa_not_aaa |
| `--l-line` | ui | `--l-panel-3` | 1.23:1 | — | 3.0:1 | fail |
| `--l-line-2` | ui | `--l-panel-3` | 1.61:1 | — | 3.0:1 | fail |

## site/kv-slo-cliff.css

opaque surfaces: dark 1 · light 0 · tokens measured 3

| token | role | worst surface | worst ratio | light ratio | floor | verdict |
|---|---|---|---|---|---|---|
| `--ksl-bad` | accent | `--ksl-bg` | 9.03:1 | — | 4.5:1 | pass |
| `--ksl-ok` | accent | `--ksl-bg` | 9.66:1 | — | 4.5:1 | pass |
| `--ksl-warn` | accent | `--ksl-bg` | 11.23:1 | — | 4.5:1 | pass |

## site/kv-slo-sim.css

opaque surfaces: dark 2 · light 2 · tokens measured 7

| token | role | worst surface | worst ratio | light ratio | floor | verdict |
|---|---|---|---|---|---|---|
| `--kvs-accent` | accent | `--kvs-panel` | 6.47:1 | 6.35:1 | 4.5:1 | pass |
| `--kvs-bad` | accent | `--kvs-panel` | 7.02:1 | 6.13:1 | 4.5:1 | pass |
| `--kvs-fg` | text | `--kvs-panel` | 15.01:1 | 16.94:1 | 4.5:1 | pass |
| `--kvs-line` | ui | `--kvs-panel` | 1.51:1 | 1.33:1 | 3.0:1 | fail |
| `--kvs-muted` | text | `--kvs-panel` | 7.14:1 | 7.18:1 | 4.5:1 | pass |
| `--kvs-ok` | accent | `--kvs-panel` | 9.97:1 | 7.29:1 | 4.5:1 | pass |
| `--kvs-warn` | accent | `--kvs-panel` | 9.99:1 | 6.45:1 | 4.5:1 | pass |

## site/landing.css

opaque surfaces: dark 5 · light 5 · tokens measured 13

| token | role | worst surface | worst ratio | light ratio | floor | verdict |
|---|---|---|---|---|---|---|
| `--l-am` | accent | `--l-panel-3` | 9.37:1 | 4.29:1 | 4.5:1 | pass |
| `--l-am-soft` | accent | `--l-bg` | 1.23:1 | 1.13:1 | 4.5:1 | fail |
| `--l-cy` | accent | `--l-panel-3` | 9.41:1 | 3.98:1 | 4.5:1 | pass |
| `--l-cy-soft` | accent | `--l-bg` | 1.23:1 | 1.13:1 | 4.5:1 | fail |
| `--l-dim` | text | `--l-panel-3` | 6.03:1 | 5.49:1 | 4.5:1 | aa_not_aaa |
| `--l-em` | accent | `--l-panel-3` | 9.69:1 | 3.51:1 | 4.5:1 | pass |
| `--l-em-soft` | accent | `--l-bg` | 1.27:1 | 1.12:1 | 4.5:1 | fail |
| `--l-fg` | text | `--l-panel-3` | 14.56:1 | 16.38:1 | 4.5:1 | pass |
| `--l-fg-2` | text | `--l-panel-3` | 9.38:1 | 8.82:1 | 4.5:1 | pass |
| `--l-line` | ui | `--l-bg` | 1.14:1 | 1.27:1 | 3.0:1 | fail |
| `--l-line-2` | ui | `--l-bg` | 1.33:1 | 1.51:1 | 3.0:1 | fail |
| `--l-line-3` | ui | `--l-bg` | 1.77:1 | 1.99:1 | 3.0:1 | fail |
| `--l-muted` | text | `--l-panel-3` | 7.28:1 | 5.89:1 | 4.5:1 | pass |

## site/style.css

opaque surfaces: dark 2 · light 2 · tokens measured 7

| token | role | worst surface | worst ratio | light ratio | floor | verdict |
|---|---|---|---|---|---|---|
| `--accent` | accent | `--panel` | 6.47:1 | 6.70:1 | 4.5:1 | pass |
| `--dim` | text | `--panel` | 6.18:1 | 6.39:1 | 4.5:1 | aa_not_aaa |
| `--fg` | text | `--panel` | 15.01:1 | 17.87:1 | 4.5:1 | pass |
| `--line` | ui | `--panel` | 1.25:1 | 1.23:1 | 3.0:1 | fail |
| `--muted` | text | `--panel` | 7.14:1 | 7.58:1 | 4.5:1 | pass |
| `--ok` | accent | `--panel` | 9.97:1 | 7.68:1 | 4.5:1 | pass |
| `--warn` | accent | `--panel` | 9.99:1 | 6.80:1 | 4.5:1 | pass |

## Unresolved (never counted as a pass)

| file | theme | token | role | reason | declared value |
|---|---|---|---|---|---|
| site/azt-card.css | dark | `--azt-bad` | accent | no_opaque_surface | `#ef9a9a` |
| site/kvsb-card.css | dark | `--kvsb-bad` | accent | no_opaque_surface | `#ef9a9a` |
| site/kvsb-card.css | dark | `--kvsb-ok` | accent | no_opaque_surface | `#81c784` |
| site/kvsb-card.css | dark | `--kvsb-warn` | accent | no_opaque_surface | `#ffb74d` |
| site/landing.css | dark | `--l-glow-em` | accent | not_a_color | `0 0 0 1px rgba(62,224,168,.28),0 18px 48px -26px rgba(62,224` |

