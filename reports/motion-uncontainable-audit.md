# Motion a reduce query cannot stop (402 file(s))

Schema `l3-portfolio/motion-uncontainable/v1` · v1.1.0 · rc **0**

- laws: **E1** SMIL motion outside the CSS cascade · **E2** infinite non-trivial CSS transform with no reduce gate · **A1** `style=` motion (no selector to audit) · **A2** script motion, ungated

- errors: **0** | advisories: **2** | SMIL elements: 0 (motion 0, finite/one-shot 0) | trivial infinite loops counted not convicted: 0 | files carrying a reduce gate: 86

| law | count |
|---|---:|
| `E1` | 0 |
| `E2` | 0 |
| `A1` | 0 |
| `A2` | 2 |

### findings (E1 → E2 → A1 → A2, then file:line)

| law | file:line | subject | mitigation | severity |
|---|---|---|---|---|
| `A2` | site/h3-clip-showcase.js:204 | WAAPI/setInterval motion in script | `—` | advisory |
| `A2` | site/interview-mode.html:56 | WAAPI/setInterval motion in script | `—` | advisory |

### detail

- `A2` **site/h3-clip-showcase.js:204** — script starts motion without matchMedia('(prefers-reduced-motion: reduce)') in this file; no CSS reduce block can reach it.
- `A2` **site/interview-mode.html:56** — script starts motion without matchMedia('(prefers-reduced-motion: reduce)') in this file; no CSS reduce block can reach it.

### grounds

MDN `SVG/element/animate` accessibility note + `SVG/attribute/repeatCount` (`<number>|indefinite`; indefinite = "until the document ends") · MDN `@media/prefers-reduced-motion` (`reduce | no-preference`) · W3C WCAG22 technique C39 (CSS-only objective) · SC 2.2.2 pause, stop, hide · stackoverflow.com/q/78736461 (`svg.pauseAnimations()` is the working SMIL fix) · sibling auditor `l3-portfolio/scripts/portfolio_motion_pref_cli.py` W254 (declares SMIL/WAAPI out of scope, line 81; scans .css/.html/.htm only, line 767). Verified live 2026-12-28.

**Limits:** static analysis — no rendering, no timeline. A reduce gate in another file is treated as covering CSS motion (disclosed in the census line); unknown keyframe names and `calc()`/`var()` arguments are assumed to move (`assumed: true`); SMIL inside an `<img src=...svg>` reference is invisible to the host page's script — the referenced file must be scanned directly.
