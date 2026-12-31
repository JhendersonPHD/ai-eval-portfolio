# Dark-mode token parity audit

- base selector: `:root` · base scheme: `light` · alt scheme: `dark`
- invariant keywords: `@invariant`, `@dark-invariant`
- files: 4
- findings: 3 · advisories: 1 · read errors: 0

## Findings

| file | line | token | kind | detail |
|---|---|---|---|---|
| `site/eval-monitor-studio.css` | 0 |  | alt_scope_missing | the base plane declares 23 custom properties but no @media block reaches dark on screen, so the alt theme is never applied |
| `site/landing.css` | 0 |  | alt_scope_missing | the base plane declares 28 custom properties but no @media block reaches dark on screen, so the alt theme is never applied |
| `site/style.css` | 0 |  | alt_scope_missing | the base plane declares 17 custom properties but no @media block reaches dark on screen, so the alt theme is never applied |

## Advisories

| file | line | token | kind | detail |
|---|---|---|---|---|
| `site/style.css` | 587 |  | neutral_scope_token | a scheme-free @media block redefines a token on the base selector, so it overrides the theme value at that breakpoint in both planes; it is not a theme override |

## Token parity

| file | line | token | base | alt | status |
|---|---|---|---|---|---|
| `site/eval-monitor-studio.css` | 15 | `--ems-ease` | `cubic-bezier(0.22, 1, 0.36, 1)` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 14 | `--ems-font-mono` | `ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 12 | `--ems-font-sans` | `system-ui, -apple-system, "Segoe UI", "Helvetica Neue", Arial, sans-serif` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 13 | `--ems-font-serif` | `"Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 29 | `--s-accent` | `#38c9e8` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 18 | `--s-bg` | `#070a10` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 19 | `--s-bg-pattern` | `radial-gradient(960px 440px at 85% -12%, rgba(56, 201, 232, 0.08), transparent 62%),
    radial-gradient(880px 420px at 8% 0%, rgba(56, 217, 163, 0.07), transparent 60%)` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 24 | `--s-border` | `rgba(148, 176, 216, 0.16)` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 25 | `--s-border-strong` | `rgba(56, 201, 232, 0.42)` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 37 | `--s-btn-active-fg` | `#071219` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 36 | `--s-card-border-w` | `1px` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 32 | `--s-crit` | `#f06575` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 35 | `--s-display` | `var(--ems-font-sans)` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 26 | `--s-fg` | `#edf2f8` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 27 | `--s-fg-2` | `#c5d1e2` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 28 | `--s-muted` | `#93a3ba` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 30 | `--s-ok` | `#38d9a3` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 21 | `--s-panel` | `#0e141f` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 22 | `--s-panel-2` | `#141c2b` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 23 | `--s-panel-inset` | `#0a0f18` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 33 | `--s-radius` | `14px` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 34 | `--s-shadow` | `0 18px 44px -26px rgba(0, 0, 0, 0.85)` | `—` | unpaired |
| `site/eval-monitor-studio.css` | 31 | `--s-warn` | `#f2b24c` | `—` | unpaired |
| `site/landing.css` | 28 | `--l-am` | `#f7b955` | `—` | unpaired |
| `site/landing.css` | 29 | `--l-am-soft` | `rgba(247,185,85,.13)` | `—` | unpaired |
| `site/landing.css` | 12 | `--l-bg` | `#07090e` | `—` | unpaired |
| `site/landing.css` | 13 | `--l-bg-2` | `#0a0e15` | `—` | unpaired |
| `site/landing.css` | 26 | `--l-cy` | `#3ad6f2` | `—` | unpaired |
| `site/landing.css` | 27 | `--l-cy-soft` | `rgba(58,214,242,.13)` | `—` | unpaired |
| `site/landing.css` | 23 | `--l-dim` | `#7e8ba3` | `—` | unpaired |
| `site/landing.css` | 31 | `--l-display` | `"Iowan Old Style","Source Serif 4","Charter","Bitstream Charter",Georgia,"Times New Roman",serif` | `—` | unpaired |
| `site/landing.css` | 37 | `--l-ease` | `cubic-bezier(.22,1,.36,1)` | `—` | unpaired |
| `site/landing.css` | 24 | `--l-em` | `#3ee0a8` | `—` | unpaired |
| `site/landing.css` | 25 | `--l-em-soft` | `rgba(62,224,168,.14)` | `—` | unpaired |
| `site/landing.css` | 20 | `--l-fg` | `#eef2f8` | `—` | unpaired |
| `site/landing.css` | 21 | `--l-fg-2` | `#b9c5d8` | `—` | unpaired |
| `site/landing.css` | 39 | `--l-glow-em` | `0 0 0 1px rgba(62,224,168,.28),0 18px 48px -26px rgba(62,224,168,.55)` | `—` | unpaired |
| `site/landing.css` | 17 | `--l-line` | `rgba(150,176,215,.10)` | `—` | unpaired |
| `site/landing.css` | 18 | `--l-line-2` | `rgba(150,176,215,.18)` | `—` | unpaired |
| `site/landing.css` | 19 | `--l-line-3` | `rgba(150,176,215,.30)` | `—` | unpaired |
| `site/landing.css` | 33 | `--l-mono` | `ui-monospace,"SF Mono","JetBrains Mono","Cascadia Code",Menlo,Consolas,monospace` | `—` | unpaired |
| `site/landing.css` | 22 | `--l-muted` | `#94a1b6` | `—` | unpaired |
| `site/landing.css` | 14 | `--l-panel` | `#0e131c` | `—` | unpaired |
| `site/landing.css` | 15 | `--l-panel-2` | `#131a25` | `—` | unpaired |
| `site/landing.css` | 16 | `--l-panel-3` | `#18202d` | `—` | unpaired |
| `site/landing.css` | 35 | `--l-r` | `14px` | `—` | unpaired |
| `site/landing.css` | 34 | `--l-r-lg` | `20px` | `—` | unpaired |
| `site/landing.css` | 36 | `--l-r-sm` | `10px` | `—` | unpaired |
| `site/landing.css` | 30 | `--l-ro` | `#ff7a8a` | `—` | unpaired |
| `site/landing.css` | 32 | `--l-sans` | `system-ui,-apple-system,"Segoe UI",Inter,Roboto,"Helvetica Neue",Arial,sans-serif` | `—` | unpaired |
| `site/landing.css` | 38 | `--l-shadow` | `0 26px 60px -28px rgba(0,0,0,.92),0 2px 10px -4px rgba(0,0,0,.6)` | `—` | unpaired |
| `site/style.css` | 6 | `--accent` | `#5b9dff` | `—` | unpaired |
| `site/style.css` | 6 | `--accent2` | `#7c5cff` | `—` | unpaired |
| `site/style.css` | 3 | `--bg` | `#0b0d12` | `—` | unpaired |
| `site/style.css` | 3 | `--bg2` | `#0f1319` | `—` | unpaired |
| `site/style.css` | 5 | `--dim` | `#8c9ab0` | `—` | unpaired |
| `site/style.css` | 5 | `--fg` | `#e9edf4` | `—` | unpaired |
| `site/style.css` | 5 | `--fg2` | `#c2cbda` | `—` | unpaired |
| `site/style.css` | 4 | `--line` | `#242c38` | `—` | unpaired |
| `site/style.css` | 4 | `--line2` | `#2f3947` | `—` | unpaired |
| `site/style.css` | 7 | `--mono` | `ui-monospace,SFMono-Regular,"SF Mono",Menlo,monospace` | `—` | unpaired |
| `site/style.css` | 5 | `--muted` | `#98a6bc` | `—` | unpaired |
| `site/style.css` | 6 | `--ok` | `#3ddc97` | `—` | unpaired |
| `site/style.css` | 3 | `--panel` | `#141922` | `—` | unpaired |
| `site/style.css` | 3 | `--panel2` | `#1a2029` | `—` | unpaired |
| `site/style.css` | 7 | `--radius` | `14px` | `—` | unpaired |
| `site/style.css` | 8 | `--sans` | `-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,system-ui,sans-serif` | `—` | unpaired |
| `site/style.css` | 6 | `--warn` | `#ffb454` | `—` | unpaired |

## Files

| file | base tokens | alt tokens | media blocks | alt blocks | invariant tags |
|---|---|---|---|---|---|
| `site/eval-monitor-studio.css` | 23 | 0 | 4 | 0 | 0 |
| `site/landing.css` | 28 | 0 | 24 | 0 | 0 |
| `site/playground.css` | 0 | 0 | 5 | 0 | 0 |
| `site/style.css` | 17 | 0 | 32 | 0 | 0 |
