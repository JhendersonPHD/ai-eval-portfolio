# AI-Eval Portfolio — Release Notes v1

Date: 2026-12-31. Status: draft for owner review; not yet published.

## Highlights

- **Roofline Lab** — interactive, zero-CDN LLM serving simulator
  (`site/llm-serving-roofline-lab.html`). Sliders for context,
  concurrency, prefix-cache, output length, and decode share compute
  KV-cache footprint, roofline regime, steady-state throughput,
  turn capacity, and TTFT curves against four hardware ceilings
  (NVFP4, DFlash-2, R9700-class, and DGX-class presets).
- **Forensics Lab** — interactive multi-agent failure inspector
  (`site/agent-eval-forensics-lab.html`). Eight anonymized incident
  cases (tool-call tag leaks, FP8 scale drift, Goodhart busywork
  churn, queue deadlock / counter-reset) with rubric scoring and
  one-click pytest export. Mechanical invariants catch 8/8 cases
  offline in under 5 ms; naive HTTP-200 / smoke-check monitors
  catch 0/8.

## Scope

- Static site only: no server, no CDN dependencies, no build step
  required to view the labs.
- Claims in this release are the measured values shown on the lab
  pages and in `docs/EVAL-SYSTEMS-OVERVIEW.md`; no benchmark
  numbers were added for this release.

## Verification

- `python3 -m pytest tests/test_release_notes_v1_w1040.py -q`
- `python3 -m pytest tests/test_agent_eval_forensics.py -q`

## Known limits

- Forensics traces are anonymized, synthetic engineering artifacts,
  not production logs.
- Roofline outputs are model-based estimates from the stated
  hardware ceilings, not live hardware measurements.
- Video explainers, VideoObject JSON-LD parity, and Core Web Vitals
  QA for remaining projects are tracked under
  `PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md` and are not part
  of this release.
