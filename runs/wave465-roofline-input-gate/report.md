# Roofline lab input gate + 375px tap floor (wave 465)

schema `mm2.roofline_input_gate/1` · lane mm4_ci_portfolio · 2026-12-31 · zero push

## Defect 1 — silent clamping (correctness)

`tools/llm_serving_roofline.py` clamped every workload input inside
`evaluate_point`, so garbage arguments exited 0 with plausible-looking JSON
for a *different* operating point: `--concurrency 0` reported the c=1 curve,
`--context -1000` the 512-token curve, `--concurrency 64` a band the help
text never advertises. For a CLI whose entire pitch is "reproducible
first-principles parity with the lab", silently answering a question nobody
asked is the defect.

**Fix:** `validate_inputs()` gate on the `build_report`/`main` boundary —
raises `ValueError` with every violation joined; `main` maps it to argparse
`exit 2`, message on stderr, empty stdout. `evaluate_point` keeps its clamp
as a library safety net for programmatic callers, and its band was corrected
to the documented one (concurrency max 64→32, decode-share floor 0.10→0.15)
so CLI help, docstring, HTML sliders and `SWEEP_CONCURRENCIES` all agree.

## Defect 2 — sub-24px inline tap targets (mobile a11y)

Playwright audit at 375×800: 29 visible interactive elements; the caveat's
case-study links **CS 21 / CS 22 / CS 31 rendered 36×19** — below even the
WCAG 2.2 inline-link 24px floor (wave 438 never measured hit boxes).

**Fix:** `.rf-caveat a { padding: 3px 2px; border-radius: 4px; }` grows the
hit box without breaking prose flow. Post-fix: 0 targets under 24×24, 0
discrete controls under 44px, `documentElement.scrollWidth == 375`.

## Verification

- New: `tests/test_roofline_inputs_gate_w465.py` (9 accept cases, 23 reject
  cases incl. NaN/inf/None/str, multi-error message, CLI exit-2 contract,
  boundary exit-0, clamp-band lock), `tests/test_roofline_tap_targets_w465.py`
  (module-scoped 375px probe: 24px inline floor, 44px control floor, no
  overflow).
- Targeted run: `pytest tests/test_roofline_inputs_gate_w465.py
  tests/test_roofline_tap_targets_w465.py tests/test_llm_serving_roofline.py
  tests/test_roofline_mobile_375_w438.py -q` → **58 passed** (4.42s).
- Red-state evidence: pre-fix probe output recorded in `results.json`
  (exit 0 on `--concurrency 0`; 36×19 link boxes).

## Air-gap

0 pushes, $0.00, no consulting/SOW copy touched, no out-of-scope personal/archive edits,
no `:4430` restarts. CSS diff contains only the W465 block (the earlier
`--rf-line-2` worktree delta was landed by wave 443 mid-session).
