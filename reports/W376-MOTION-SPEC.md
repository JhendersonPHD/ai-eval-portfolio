# Motion spec — per-role duration caps and reduced-motion equivalence

Schema `l3-portfolio/motion-spec-reduced-motion/v1` · tool `motion_spec_reduced_motion_cli.py`

- files: **1** (non-motion JSON skipped 0) · easing tokens: 8 · entries: **24**
- looping: 3 · stepped-easing exempt: 1 · reduced declared: 21
- errors: **18** · advisories: **5**
- caps ms: entrance=500.0 exit=400.0 micro=200.0 interactive=200.0 expressive=1000.0 loop=None ambient=None
- responsiveness: hard 1000.0ms (S4), advisory at 100.0ms (A4), overshoot window 200.0ms (A3), shape eps 0.02

## Entries

| file | entry | role | ms | delay ms | easing | kind | shape | progress@50% | iteration | reduced |
|---|---|---|---|---|---|---|---|---|---|---|
| motion-spec.json | card-enter | entrance | 450 | 0 | cubic-bezier(0.05, 0.7, 0.1, 1) | token | front-loaded | 0.9502 | 1 | declared |
| motion-spec.json | card-exit-backwards-curve | entrance | 350 | 0 | cubic-bezier(0.3, 0, 0.8, 0.15) | token | back-loaded | 0.1540 | 1 | declared |
| motion-spec.json | dialog-over-role-cap | entrance | 900 | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | declared |
| motion-spec.json | menu-close | exit | 700 | 0 | linear | keyword | symmetric | 0.5000 | 1 | declared |
| motion-spec.json | tooltip-open | micro | 120 | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | declared |
| motion-spec.json | save-confirmation-latency | interactive | 150 | 900 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | declared |
| motion-spec.json | bg-shimmer-unguarded | ambient | 2200 | 0 | linear | keyword | symmetric | 0.5000 | infinite | absent |
| motion-spec.json | progress-spin-keeps-loop | loop | 900 | 0 | linear | keyword | symmetric | 0.5000 | infinite | declared |
| motion-spec.json | pulse-dot-near-zero-trap | loop | 1200 | 0 | ease-in-out | keyword | symmetric | 0.5000 | infinite | declared |
| motion-spec.json | hero-rise-stops-without-end-state | entrance | 400 | 0 | cubic-bezier(0.34, 1.56, 0.64, 1) | token | front-loaded | 1.0874 | 1 | declared |
| motion-spec.json | chip-pop-hidden-end-state | micro | 150 | 0 | cubic-bezier(0.34, 1.56, 0.64, 1) | token | front-loaded | 1.0874 | 1 | declared |
| motion-spec.json | toast-in-wrong-role-word | notification | 300 | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | declared |
| motion-spec.json | fade-no-role-declared | MISSING | 250 | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | declared |
| motion-spec.json | unresolved-easing-token | entrance | 300 | 0 | — | — | — | — | 1 | declared |
| motion-spec.json | illegal-bezier-x | exit | 200 | 0 | — | — | — | — | 1 | declared |
| motion-spec.json | unparseable-duration | entrance | — | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | declared |
| motion-spec.json | zero-duration-entrance | entrance | 0 | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | declared |
| motion-spec.json | negative-iteration | expressive | 800 | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | declared |
| motion-spec.json | reduced-is-a-string | micro | 150 | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | invalid |
| motion-spec.json | missing-easing-field | expressive | 600 | 0 | — | — | — | — | 1 | declared |
| motion-spec.json | stepped-exempt | entrance | 200 | 0 | steps(4, jump-none) | token | stepped-exempt | — | 1 | declared |
| motion-spec.json | page-fade-no-fallback | expressive | 900 | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | absent |
| motion-spec.json | duplicate-name | micro | 100 | 0 | cubic-bezier(0.2, 0, 0, 1) | token | front-loaded | 0.8778 | 1 | declared |
| motion-spec.json | duplicate-name | exit | 200 | 0 | linear | keyword | symmetric | 0.5000 | 1 | declared |

## Findings

| law | severity | scope | entry | message |
|---|---|---|---|---|
| A1 duplicate_animation_name | advisory | spec entries | duplicate-name | 2 entries share the name 'duplicate-name'; a generator keyed by name emits one and drops the rest |
| A2 easing_curve_aliased | advisory | motion-spec.json | decelerate-legacy | easing tokens decelerate-legacy, emphasized-decelerate all resolve to cubic-bezier(0.05,0.7,0.1,1): the vocabulary has drifted, the motion has not |
| A3 overshoot_on_short_motion | advisory | motion-spec.json | chip-pop-hidden-end-state | cubic-bezier(0.34, 1.56, 0.64, 1) overshoots [0,1] on a 150ms entry: the bounce is not perceivable under 200ms |
| A4 sub_responsive | advisory | motion-spec.json | save-confirmation-latency | nothing moves for 900ms after the user acted (past the ~100ms instantaneous window): the response reads as lag, not as motion |
| A5 no_reduced_fallback | advisory | motion-spec.json | page-fade-no-fallback | no reduced fallback declared: reduced-motion users see the full animation |
| S1 easing_shape_role_mismatch | error | motion-spec.json | card-exit-backwards-curve | role entrance wants a front-loaded curve; cubic-bezier(0.3, 0, 0.8, 0.15) is back-loaded (output progress at 50% time = 0.1540) |
| S2 duration_role_over_cap | error | motion-spec.json | dialog-over-role-cap | 900ms for role entrance exceeds its cap of 500ms |
| S2 duration_role_over_cap | error | motion-spec.json | menu-close | 700ms for role exit exceeds its cap of 400ms |
| S3 loop_survives_reduce | error | motion-spec.json | bg-shimmer-unguarded | loops (iteration infinite) with no reduced fallback declared |
| S3 loop_survives_reduce | error | motion-spec.json | progress-spin-keeps-loop | the reduced fallback sets iteration to "infinite": the loop the fallback exists to stop still loops |
| S3 loop_survives_reduce | error | motion-spec.json | pulse-dot-near-zero-trap | the reduced fallback overrides no iteration count and declares no stop form, so "infinite" survives (the near-zero-duration trap: a 0.01ms animation that still repeats forever) |
| S4 interactive_latency_over_budget | error | motion-spec.json | save-confirmation-latency | delay 900ms + duration 150ms = 1050ms of wall clock after the user acted, over --responsive-ms 1000 |
| S5 reduced_state_loss | error | motion-spec.json | chip-pop-hidden-end-state | the fallback's declared end state keeps opacity 0: reduced-motion users are shown nothing |
| S5 reduced_state_loss | error | motion-spec.json | hero-rise-stops-without-end-state | the fallback stops the motion but declares no end state, so the element keeps its base style (opacity, transform) — for an entrance that is the hidden pre-animation state |
| S6 role_missing_or_unknown | error | motion-spec.json | fade-no-role-declared | no role declared, so no per-role duration cap applies |
| S6 role_missing_or_unknown | error | motion-spec.json | toast-in-wrong-role-word | role 'notification' is outside the graded vocabulary ['entrance', 'exit', 'micro', 'interactive', 'loop', 'ambient', 'expressive'] |
| U1 unresolvable_field | error | motion-spec.json | illegal-bezier-x | easing unresolvable: 'bogus-x' has an x control point outside [0,1], which css-easing-1 forbids |
| U1 unresolvable_field | error | motion-spec.json | missing-easing-field | no easing declared; the curve the generator will emit is unknown to this audit |
| U1 unresolvable_field | error | motion-spec.json | negative-iteration | iteration unresolvable: -2 is not a positive count |
| U1 unresolvable_field | error | motion-spec.json | reduced-is-a-string | reduced is present but is not an object of overrides |
| U1 unresolvable_field | error | motion-spec.json | unparseable-duration | duration unresolvable: 'snappy' is not a time |
| U1 unresolvable_field | error | motion-spec.json | unresolved-easing-token | easing unresolvable: token 'gentle-swoop' is not declared in this file's easings[] |
| U1 unresolvable_field | error | motion-spec.json | zero-duration-entrance | duration_ms 0 moves nothing for role entrance |

## Law census

| law | hits |
|---|---|
| S1 easing_shape_role_mismatch | 1 |
| S2 duration_role_over_cap | 2 |
| S3 loop_survives_reduce | 3 |
| S4 interactive_latency_over_budget | 1 |
| S5 reduced_state_loss | 2 |
| S6 role_missing_or_unknown | 2 |
| U1 unresolvable_field | 7 |
| A1 duplicate_animation_name | 1 |
| A2 easing_curve_aliased | 1 |
| A3 overshoot_on_short_motion | 1 |
| A4 sub_responsive | 1 |
| A5 no_reduced_fallback | 1 |

## Not audited (disclosed)

- **Cascade.** Which of two competing rules wins is W326's axis; a token file has no cascade to resolve.
- **Which properties reflow.** W356 owns pipeline cost; here `properties` is read only to decide whether a hidden base style exists (S5).
- **The generated CSS.** Nothing here proves the emitter honoured the fallback; this grades the declaration. Run W323/W367 on the output for the stylesheet-side contract.
- **Stepped easing shape.** `steps(n)` has no midpoint progress, so S1 exempts it and the exemption is counted, not hidden.
- **The essential-animation exemption** (WCAG 2.2 SC 2.3.3) is a human judgement; no law here claims an SC number.
- **Per-cycle loop budget.** loop/ambient are uncapped by default (`--cap-loop`, `--cap-ambient` open it); total wall-clock loop arithmetic is W367 RM4's axis.
