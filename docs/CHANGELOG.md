# AI-Eval Portfolio — Changelog

Neutral release log. Dates are when the entry was written; the git
history in this repository is authoritative for per-commit detail.
See `docs/RELEASE-NOTES-V1.md` for the v1 summary.

## Unreleased

- Added `docs/CASE-STUDY-INDEX.md` — scannable study → metric →
  interactive tool → verify table (W1044).
- Added `docs/PORTFOLIO-FAQ.md` — recruiter Q&A on benchmarks,
  reproducibility, and licenses (W1043).
- Added `docs/RELEASE-NOTES-V1.md` — v1 highlights for the Roofline
  and Forensics labs (W1040).
- Added this changelog.

## v1 — 2026-12-31

### Roofline Lab

- Interactive, zero-CDN LLM serving simulator
  (`site/llm-serving-roofline-lab.html`): KV-cache footprint,
  roofline regime, throughput, turn capacity, and TTFT curves
  against NVFP4, DFlash-2, R9700-class, and DGX-class ceilings.
  Outputs are model-based estimates, not live measurements.

### Forensics Lab

- Interactive multi-agent failure inspector
  (`site/agent-eval-forensics-lab.html`): 8 anonymized cases
  (tool-call tag leaks, FP8 scale drift, Goodhart busywork churn,
  queue deadlock / counter-reset), rubric scoring, one-click pytest
  export. Mechanical invariants catch 8/8 offline in 1.4–4.2 ms per
  case; naive HTTP-200 / smoke-check monitors catch 0/8.

### Eval tiers and gates

- Deterministic, offline tier system: Tier 1 smoke gate (20–50
  items, under 60 s), Tier 2 production CI (100–500 items, Wilson
  95% CIs), Tier 3 continuous regression (1,000+ multi-seed items).
  Design rule: deterministic checks first, LLM judges second.
- 18 MIT-licensed single-file statistical gate CLIs in
  `site/oss-tools/` (Wilson CI, McNemar, Fisher exact, ECE, Brier,
  kappa, MCC, F1, AUROC, pass@k, and more), stdlib only.
- 8 deterministic Tier-1 scorers staged for mlflow #20827
  (Apache-2.0, 22 tests).

### Known limits

- Video explainers, VideoObject JSON-LD parity, and Core Web Vitals
  QA for remaining projects are tracked under
  `PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md` and are not in v1.
