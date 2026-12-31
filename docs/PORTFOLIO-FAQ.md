# AI-Eval Portfolio — Recruiter FAQ

Neutral technical Q&A. Answers state what the artifacts do and how to
check them; they do not claim results that are not on the pages.

## Benchmarks

**What is benchmarked here?**
Deterministic, offline evaluation systems for LLM and multi-agent
workflows: Tier-1 structural gates (schema, empty/malformed output),
statistical gates (bootstrap CI, McNemar, Cohen's kappa, ECE/Brier),
and failure forensics. See `docs/EVAL-SYSTEMS-OVERVIEW.md`.

**What is the headline measured result?**
The Forensics Lab catches 8/8 anonymized multi-agent failure cases
with mechanical invariants in under 5 ms per case; naive HTTP-200 /
smoke-check monitors catch 0/8. Traces are anonymized, synthetic
engineering artifacts — not production logs.

**Are the Roofline Lab numbers measurements?**
No. They are model-based estimates from stated hardware ceilings
(NVFP4, DFlash-2, R9700-class, DGX-class) for KV-cache footprint,
roofline regime, throughput, and TTFT. Use them to compare operating
points, not as live hardware readings.

**Which numbers should I trust first?**
Any number with a runnable check next to it. The overview table pairs
each claim with a `python3 -m pytest … -q` command.

## Reproducibility

**Can I re-run the checks?**
Yes, offline, with no API keys:

```bash
python3 -m pytest tests/test_agent_eval_forensics.py -q
python3 -m pytest tests/test_release_notes_v1_w1040.py -q
```

**Are results deterministic?**
The Tier-1 scorers and gate CLIs are deterministic and stdlib-only;
the same input gives the same output. Continuous-regression work
(Tier 3) uses multi-seed items by design, so seed is part of the
reported setup, not a hidden variable.

**What does "offline" mean here?**
No network calls in the gate CLIs and labs. The site is static and
zero-CDN; the labs run in the browser from local files.

**What is not reproducible yet?**
Video explainers, VideoObject JSON-LD parity, and Core Web Vitals QA
for remaining projects are tracked under
`PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md` and are not finished.

## Licenses

**What license is the portfolio under?**
MIT. Root `LICENSE` (Copyright (c) 2026 Jonathon) covers the
portfolio; `site/oss-tools/LICENSE` (Copyright (c) 2026 Jonathon
Henderson) covers the single-file gate CLIs.

**Are the staged upstream prototypes the same license?**
No — they follow their upstream projects: Apache-2.0 for the staged
mlflow #20827 Tier-1 scorers and hamilton #1246 import profiler.
Check each staged directory's own `LICENSE` before reusing code.

**Can I use a gate CLI in my own project?**
Yes, under MIT: copy it, keep the copyright/permission notice, and
credit the source. The CLIs are single-file and stdlib-only, so
there are no dependency or build requirements.

## Scope

- This portfolio shows evaluation and inference-physics work. It is
  not a consulting offer, a hiring page, or a product launch.
- Applications and PRs are owner-gated: drafts are staged locally
  until sign-off.
