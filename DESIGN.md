---
name: AI Eval Portfolio
system: ai-eval-portfolio-obsidian
source_of_truth: site/style.css
default_theme: dark
supports_light_theme: true
colors:
  dark:
    bg: "#0b0d12"
    bg2: "#0f1319"
    panel: "#141922"
    panel2: "#1a2029"
    line: "#242c38"
    line2: "#2f3947"
    fg: "#e9edf4"
    fg2: "#c2cbda"
    muted: "#98a6bc"
    dim: "#8c9ab0"
    accent: "#5b9dff"
    accent2: "#7c5cff"
    ok: "#3ddc97"
    warn: "#ffb454"
  light:
    bg: "#ffffff"
    bg2: "#f7f9fc"
    panel: "#ffffff"
    panel2: "#f2f5fa"
    line: "#e3e8f0"
    line2: "#d3dae6"
    fg: "#111820"
    fg2: "#2b3543"
    muted: "#475569"
    dim: "#526074"
    accent: "#1d4ed8"
    accent2: "#5b21b6"
    ok: "#065f46"
    warn: "#8a4b00"
typography:
  sans:
    cssVar: "--sans"
    stack: '-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,system-ui,sans-serif'
  mono:
    cssVar: "--mono"
    stack: 'ui-monospace,SFMono-Regular,"SF Mono",Menlo,monospace'
rounded:
  card: 14px
  code: 5px
  pre: 10px
  nav_link: 8px
spacing:
  wrap_max_width: 1120px
  nav_wrap_max_width: 1360px
  nav_height: 62px
  scroll_padding_top: 84px
  scroll_margin_top: 76px
  touch_target_min: 45px
---

# AI Eval Portfolio — Design System (`DESIGN.md`)

> Machine-readable + prose design system specification in the official `google-labs-code/design.md` format, derived directly from [`site/style.css`](./site/style.css).

## Overview

A fast, static, zero-CDN engineering showcase for AI evaluation benchmarks, safety/guardrail case studies, and interactive reproducibility labs. Visual tone is dark technical editorial — crisp slate panels, restrained hairline dividers, high-contrast typography, and zero decorative bloat — with a full WCAG-verified light theme (`[data-theme=light]`).

## Colors

Tokens live directly on `:root` (dark default) and `[data-theme=light]` in `site/style.css`.

| Token | Dark (default) | Light (`[data-theme=light]`) | Purpose |
| --- | --- | --- | --- |
| `--bg` | `#0b0d12` | `#ffffff` | Primary document canvas. |
| `--bg2` | `#0f1319` | `#f7f9fc` | Alternate subtle surface band. |
| `--panel` | `#141922` | `#ffffff` | Cards, benchmark panels, lab containers. |
| `--panel2` | `#1a2029` | `#f2f5fa` | Code blocks, secondary pills, hover surfaces. |
| `--line` / `--line2` | `#242c38` / `#2f3947` | `#e3e8f0` / `#d3dae6` | Hairline borders and elevated dividers. |
| `--fg` / `--fg2` | `#e9edf4` / `#c2cbda` | `#111820` / `#2b3543` | Primary and secondary prose inks. |
| `--muted` / `--dim` | `#98a6bc` / `#8c9ab0` | `#475569` / `#526074` | Navigation, captions, counts, metadata. |
| `--accent` | `#5b9dff` | `#1d4ed8` | Links, active `aria-current="page"` nav state, focus rings. |
| `--accent2` | `#7c5cff` | `#5b21b6` | Secondary technical highlight (charts/accents only). |
| `--ok` | `#3ddc97` | `#065f46` | Passing eval status and positive delta metrics (darkened in light mode for `>= 4.5:1`). |
| `--warn` | `#ffb454` | `#8a4b00` | Caution/threshold warnings (darkened in light mode for `>= 4.5:1`). |

Light-mode `--ok` and `--warn` were specifically darkened (Wave 164) to clear WCAG SC 1.4.3 (`4.5:1`) with headroom (worst measured pair `5.06:1`).

## Typography

- **Body (`--sans`):** `-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,system-ui,sans-serif` at `16px / 1.65` with `-webkit-font-smoothing: antialiased`. Zero external Google Fonts or third-party font CDNs.
- **Monospace (`--mono`):** `ui-monospace,SFMono-Regular,"SF Mono",Menlo,monospace` for inline code (`0.87em`), `<pre>` blocks (`13px / 1.6`), benchmark metrics, counts, and badges.
- **Wrapping safety:** Inline `code` uses `overflow-wrap: anywhere; word-break: break-word;` so long paths or CLI calls never cause horizontal overflow on `320px–375px` viewports.

## Layout, Navigation & Elevation

- **Container rhythm:** `.wrap` caps at `1120px` (`padding: 0 24px`); sticky `.nav .wrap` expands up to `min(1360px, 100%)` at `62px` height with translucent backdrop blur (`color-mix(in srgb, var(--bg) 86%, transparent)`).
- **Zero-overlap mobile navigation:** The theme toggle sits visually left (`order: -1`) of the horizontally scrollable `.nav-links` strip so link rects never overlap the theme button at `<= 1280px` (`320px` reflow pin).
- **Self-locating nav:** Active route carries `aria-current="page"` with `color: var(--accent); font-weight: 650`.
- **Radii:** `--radius: 14px` for cards/panels, `10px` for code blocks, `8px` for nav links, `5px` for inline code.
- **Scroll offsets:** `html { scroll-padding-top: 84px }` (later `scroll-behavior: smooth; scroll-padding-top: 76px`) and `[id] { scroll-margin-top: 76px }` (with `84px` on `.exec-summary` and `.exec-summary>h2`) keep anchored sections clear of the sticky `62px` header.

## Accessibility & Charts

- **Focus rings:** `2px solid var(--accent); outline-offset: 2px;` plus `color-mix` halo on interactive controls, and `:where(div,figure,main,section,article,aside,nav,pre,table,span,video,iframe):focus-visible` so focusable containers never fall back to low-contrast UA `outline: auto`.
- **Skip link:** `.skip-link` jumps straight to `main[id=main]`, maintaining `48px` height and explicit `:focus` outlines on both themes.
- **Touch targets:** Nav links maintain `min-height: 45px`; script/action controls enforce `>= 44px`.
- **Data visualization fallback:** Interactive charts (e.g., `benchmark-card-lab`) pair accessible SVG/bullet graphics with semantic HTML table fallbacks so screen readers and keyboard users read exact metrics directly.

## Hard Guardrails

1. **Zero external CDNs or third-party fonts** — strict CSP, fully self-contained static site.
2. **Zero consulting, SOW, or paid-audit pages** — portfolio stays strictly pure engineering proofs and open-source reproducibility tools.
3. **Strict L2/L3 air-gap** — never reference unrelated private media lanes, personas, or non-SFW assets.
4. **WCAG 2.2 AA contrast & 320px/375px zero-overflow reflow** in both dark and light themes.
5. **Respect existing CSS pin comments** (e.g., W413, W616, W811, Wave 143, Wave 164, W278, W314, W379) when updating `site/style.css`.
